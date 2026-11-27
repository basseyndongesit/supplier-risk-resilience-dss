"""Run from DSS root against an already running Streamlit app. Read-only SQL."""
import argparse, csv, json, re, sqlite3, sys
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright, expect

SAMPLE = [
 (4,'2024-12-26','MR-01',5.33333,20.06667),
 (154,'2024-12-26','MR-01',0,12),
 (245,'2024-12-26','MR-01',9.8,16.8),
 (334,'2024-12-26','MR-01',16.5,17.5),
 (4494,'2024-12-19','MR-02',48.53333,0),
 (4894,'2024-11-14','MR-02',16.13333,0),
 (4990,'2025-03-13','MR-02',80.9,0),
 (913,'2024-11-28','MR-01 and MR-02',21,11.66667),
 (913,'2024-12-05','MR-01 and MR-02',11.73333,10.26667),
 (913,'2024-12-12','MR-01 and MR-02',1.36667,9.56666),
]

def main():
 p=argparse.ArgumentParser(); p.add_argument('--url',default='http://localhost:8501'); p.add_argument('--db',default='supplier_risk_output/supplier_risk.db'); p.add_argument('--out',default='validation/week12/T02_Browser_Evidence'); args=p.parse_args()
 db=Path(args.db).resolve(); out=Path(args.out)/datetime.now().strftime('%Y%m%d_%H%M%S'); out.mkdir(parents=True,exist_ok=False)
 if not db.is_file(): raise SystemExit(f'Database not found: {db}')
 # Retain all original assessments; add two distinct PO IDs to meet the stricter sample interpretation.
 with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as con:
  extra=con.execute('''SELECT a.PO_ID,a.Review_Date,MAX(a.Baseline_Unmet_Demand_Units),MAX(a.Incremental_Shortage_Units)
  FROM DSS_Assessments a JOIN Purchase_Orders p ON p.PO_ID=a.PO_ID JOIN Items i ON i.Item_ID=p.Item_ID
  WHERE i.Item_Criticality='High' AND a.PO_ID NOT IN (4,154,245,334,4494,4894,4990,913)
  GROUP BY a.PO_ID,a.Review_Date HAVING COUNT(*)=3 AND COUNT(DISTINCT a.Delay_Scenario_Days)=3 AND MIN(a.Management_Review_Flag)=1 AND MAX(a.Baseline_Unmet_Demand_Units)>0 AND MAX(a.Incremental_Shortage_Units)>0 ORDER BY a.PO_ID,a.Review_Date''')
  cases=[(*s,'Existing batch evidence') for s in SAMPLE]; used={s[0] for s in SAMPLE}
  for po,date,base,inc in extra:
   if po not in used:
    cases.append((po,date,'MR-01 and MR-02',base,inc,'Supplemental read-only SQL')); used.add(po)
   if len(used)>=10: break
  if len(used)<10: raise SystemExit('Could not locate two additional distinct flagged POs.')
 rows=[]
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True)
  for idx,(po,date,trigger,base,inc,source) in enumerate(cases,1):
   page=browser.new_page(viewport={'width':1600,'height':1000}); page.set_default_timeout(25000)
   row=dict(PO_ID=po,Review_Date=date,Expected_Trigger=trigger,Baseline_Unmet_Demand=base,Max_Incremental_Shortage=inc,Expected_Source=source,Status='FAIL',Issues='',Observed_Trigger='',Observed_Flag='',Observed_Review_Date='',Observed_PO='',Observed_MR01='',Observed_MR02='',Observed_Baseline='',Screenshot='')
   def select(label,value):
    box=page.get_by_test_id('stSidebar').get_by_test_id('stSelectbox').filter(has_text=label)
    combo=box.get_by_role('combobox')
    # Streamlit virtualizes long dropdowns. Search before selecting the option.
    if box.inner_text().strip().splitlines()[-1].strip()==str(value):
     return box
    combo.click()
    combo.fill(str(value))
    option=page.get_by_role('option',name=str(value),exact=True)
    try:
     option.wait_for(state='visible',timeout=5000)
    except Exception:
     # Some Streamlit/BaseWeb versions expose list entries without option roles.
     option=page.locator('[data-baseweb="popover"]').get_by_text(str(value),exact=True)
     option.wait_for(state='visible',timeout=5000)
    option.click()
    expect(box).to_contain_text(str(value))
    page.wait_for_timeout(1200)
    return box
   def radio(label):
    page.get_by_text(label,exact=True).click(); page.wait_for_timeout(800)
   try:
    page.goto(args.url,wait_until='domcontentloaded'); expect(page.get_by_test_id('stSidebar').get_by_test_id('stSelectbox').filter(has_text='Historical review date')).to_be_visible(timeout=60000)
    # Select date, then wait for the desired order to appear in the refreshed list.
    datebox=select('Historical review date',date)
    pobox=select('Purchase order',po)
    radio('3. Management Insights & Decision Records')
    main=page.get_by_test_id('stMain'); expect(main.get_by_role('heading',name='Management Review',exact=True)).to_be_visible(timeout=60000)
    # Exact rule explanation text, not the generic caption mentioning both rules.
    a=main.get_by_test_id('stMarkdownContainer').filter(has_text=re.compile(r'^MR-01\s*.*Delivery-delay exposure:'))
    b=main.get_by_test_id('stMarkdownContainer').filter(has_text=re.compile(r'^MR-02\s*.*Critical item already exposed:'))
    for rule,loc,amount,pattern in [('MR-01',a,inc,r'Up to\s+([\d,.]+)\s+additional units'),('MR-02',b,base,r'and\s+([\d,.]+)\s+baseline unmet units')]:
     if rule in trigger:
      expect(loc).to_be_visible(); observed=loc.inner_text(); row['Observed_'+rule.replace('-','')]=observed
      match=re.search(pattern,observed); assert match and abs(float(match[1].replace(',',''))-amount)<=0.00501, f'{rule} exposure mismatch: {observed}'
     else: expect(loc).to_have_count(0)
    row['Observed_Trigger']=' and '.join(rule for rule,loc in [('MR-01',a),('MR-02',b)] if loc.count())
    metric=main.get_by_test_id('stMetric').filter(has_text='Management review flag').get_by_test_id('stMetricValue'); expect(metric).to_have_text('Yes'); row['Observed_Flag']=metric.inner_text()
    expect(main.get_by_text(re.compile(r'Independent on-screen MR-01/MR-02 consistency check:.*Consistent',re.S))).to_be_visible()
    expect(datebox).to_contain_text(date); expect(pobox).to_contain_text(re.compile(r'\b'+str(po)+r'\b')); row['Observed_Review_Date']=datebox.inner_text(); row['Observed_PO']=pobox.inner_text()
    # Also confirm the baseline on Screen 2, including MR-01-only cases.
    shot=out/f'{idx:02d}_PO{po}_{date}_management.png'; page.screenshot(path=str(shot),full_page=True); row['Screenshot']=shot.name
    radio('2. Predictive Analytics & What-If Scenarios'); expect(main.get_by_role('heading',name='Scenario Comparison',exact=True)).to_be_visible(timeout=60000)
    baseline=main.get_by_test_id('stMetric').filter(has_text='Baseline unmet demand (units)').get_by_test_id('stMetricValue'); expect(baseline).to_be_visible(); value=baseline.inner_text(); row['Observed_Baseline']=value; assert abs(float(value.replace(',',''))-base)<=0.00501, f'Baseline mismatch: {value}'
    expect(datebox).to_contain_text(date); expect(pobox).to_contain_text(re.compile(r'\b'+str(po)+r'\b'))
    shot2=out/f'{idx:02d}_PO{po}_{date}_scenario.png'; page.screenshot(path=str(shot2),full_page=True); row['Screenshot']+='; '+shot2.name
    row['Status']='PASS'
   except Exception as exc:
    row['Issues']=str(exc)
    try: (out/f'{idx:02d}_browser_state.txt').write_text(page.locator('body').inner_text(timeout=5000),encoding='utf-8')
    except Exception: pass
    shot=out/f'{idx:02d}_PO{po}_{date}_failure.png'
    try: page.screenshot(path=str(shot),full_page=True); row['Screenshot']+='; '+shot.name
    except Exception: pass
   finally:
    rows.append(row); page.close(); print(f"{idx}/{len(cases)} PO {po} {date}: {row['Status']}",flush=True)
    with (out/'T02_Browser_Results.csv').open('w',newline='',encoding='utf-8-sig') as f:
     w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
   # Stop on the first failure to avoid repeating an unresolved browser issue.
   if row['Status']!='PASS': break
  browser.close()
 passed=sum(r['Status']=='PASS' for r in rows)
 summary=dict(test='T02',timestamp_utc=datetime.now(timezone.utc).isoformat(),url=args.url,database=str(db),total=len(cases),passed=passed,failed=len(rows)-passed,not_run=len(cases)-len(rows),unique_po_count=len({r['PO_ID'] for r in rows if r['Status']=='PASS'}),planned_unique_po_count=len(used),status='PASS' if passed==len(cases) and len(used)>=10 else 'INCOMPLETE',scope='Stored synthetic assessments and live browser; not independent shortage simulation or operational validation')
 (out/'T02_Browser_Summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8'); print(json.dumps(summary,indent=2)); print('Evidence:',out.resolve()); return 0 if summary['status']=='PASS' else 1

if __name__=='__main__': sys.exit(main())
