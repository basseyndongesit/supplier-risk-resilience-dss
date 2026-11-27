"""T05 wording-only remediation and live browser evidence. Run from DSS root."""
import argparse, csv, json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone

APP=Path('app/app_3screen_week12_filters.py')
OLD='Highest predicted risk'
NEW='Highest model score (uncalibrated)'
OLD2='Median predicted risk'
NEW2='Median model score (uncalibrated)'
NOTICE='Experimental model scores are uncalibrated; percentages are not validated event probabilities. Management review is a separate deterministic MR-01/MR-02 flag. Score changes are not causal effects.'
SUPPLIER='An experimental late-delivery risk score is available in Screen 2 → Predictive Ranking. The model is not calibrated or approved for operational decision-making. No validated operational late-delivery probability is currently available.'

def patch():
    s=APP.read_text(encoding='utf-8-sig'); t=s
    for old,new in [(OLD,NEW),(OLD2,NEW2)]:
        if old in t:
            if t.count(old)!=1: raise SystemExit(f'Ambiguous label: {old}')
            t=t.replace(old,new)
    # Preserve percentage formatting and all calculations; put caveat before metrics.
    if NOTICE not in t:
        marker="    c1,c2,c3=st.columns(3)\n    c1.metric('Eligible POs ranked'"
        if t.count(marker)!=1: raise SystemExit('Ranking metric anchor not unique; no file changed.')
        t=t.replace(marker, f'    st.info({NOTICE!r})\n'+marker)
    # Correct the former Supplier Details warning only if still present.
    if SUPPLIER not in t:
        lines=t.splitlines(keepends=True)
        candidates=[i for i,l in enumerate(lines) if 'st.info(' in l and ('probability' in l.lower()) and ('until' in l.lower()) and ('model' in l.lower())]
        if len(candidates)==1:
            i=candidates[0]; indent=lines[i][:len(lines[i])-len(lines[i].lstrip())]; lines[i]=indent+f'st.info({SUPPLIER!r})\n'; t=''.join(lines)
    compile(t,str(APP),'exec')
    if t!=s:
        out=Path('validation/week12/T05_Browser_Evidence')/('wording_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S')); out.mkdir(parents=True)
        (out/APP.name).write_bytes(APP.read_bytes()); APP.write_text(t,encoding='utf-8'); print('Wording-only changes applied. Backup:',out)
    else: print('No wording changes needed.')

def audit(url):
    from playwright.sync_api import sync_playwright, expect
    out=Path('validation/week12/T05_Browser_Evidence')/datetime.now().strftime('%Y%m%d_%H%M%S'); out.mkdir(parents=True)
    rows=[]
    def result(name,ok,detail):
        rows.append(dict(Check=name,Status='PASS' if ok else 'REVIEW',Evidence=detail)); print(name,rows[-1]['Status'],flush=True)
    def capture(page,name):
        main=page.get_by_test_id('stMain'); text=main.inner_text(timeout=60000); aria=main.aria_snapshot(timeout=60000)
        (out/(name+'.txt')).write_text(text+'\n\nARIA:\n'+aria,encoding='utf-8'); page.screenshot(path=str(out/(name+'.png')),full_page=True); return text,aria
    def has(text,*parts): return all(p.lower() in text.lower() for p in parts)
    sections=[('supplier','1. Overview & Risk Monitoring','Supplier Details'),('ranking','2. Predictive Analytics & What-If Scenarios','Predictive Ranking'),('management','3. Management Insights & Decision Records','Management Review'),('dashboard','1. Overview & Risk Monitoring','Integrated Dashboard'),('whatif','2. Predictive Analytics & What-If Scenarios','Interactive What-If'),('model','2. Predictive Analytics & What-If Scenarios','Model Evidence')]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(viewport={'width':1600,'height':1000}); page.set_default_timeout(25000)
        page.goto(url,wait_until='domcontentloaded'); expect(page.get_by_test_id('stSidebar').get_by_test_id('stSelectbox').filter(has_text='Historical review date')).to_be_visible(timeout=60000)
        for name,screen,section in sections:
            try:
                page.get_by_text(screen,exact=True).click(); page.wait_for_timeout(800)
                page.get_by_text(section,exact=True).click(); page.wait_for_timeout(1200)
                main=page.get_by_test_id('stMain')
                if name=='ranking': expect(main.get_by_test_id('stMetric').filter(has_text='Eligible POs ranked')).to_be_visible(timeout=60000)
                if name=='supplier': expect(main.get_by_role('heading',name='PO / Supplier Risk Detail',exact=True)).to_be_visible(timeout=60000)
                if name=='management': expect(main.get_by_role('heading',name='Management Review',exact=True)).to_be_visible(timeout=60000)
                text,aria=capture(page,name)
                errors=main.get_by_test_id('stException').count(); result(name+' runtime',not errors,name+'.txt/png')
                if name=='supplier': result('Supplier Details correction',has(text,'Predictive Ranking','not calibrated','No validated operational'),name+'.txt')
                elif name=='ranking':
                    result('Ranking not screening flag',has(text,'Rankings are not MR-01/MR-02 flags'),name+'.txt')
                    result('Adjacent calibration caveat',has(text,NOTICE,NEW,NEW2),name+'.txt')
                    result('No causal interpretation',has(text,'not causal effects','not calibrated'),name+'.txt')
                    # Streamlit grid uses canvas; screenshots plus source mapping evidence, not DOM column assertions.
                    src=APP.read_text(encoding='utf-8-sig')
                    result('Separate table labels (source + rendered grid)',has(src,"'Model_Late_Probability':'Predicted late probability'","'Management_Review_Flag':'Management review (rules)'") and main.get_by_test_id('stDataFrame').count()>0,name+'.png; source mapping; visual column check required')
                elif name=='management': result('Deterministic rules and human attention',has(text,'MR-01:','MR-02:','not an automatic intervention decision'),name+'.txt')
                elif name=='dashboard': result('Dashboard calibration and flag distinction',bool(re.search(r'not (?:a )?calibrated|uncalibrated',text,re.I)) and has(text,'flag','score'),name+'.txt')
                elif name=='whatif': result('What-if noncausal wording',bool(re.search(r'not causal|non.causal|not a causal',text,re.I)),name+'.txt')
                elif name=='model': result('Model evidence calibration caveat',bool(re.search(r'not (?:fully )?calibrated|uncalibrated',text,re.I)),name+'.txt')
            except Exception as exc:
                result(name+' navigation/check',False,str(exc));
                try: capture(page,name+'_failure')
                except Exception: pass
        browser.close()
    with (out/'T05_Browser_Results.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['Check','Status','Evidence']); w.writeheader(); w.writerows(rows)
    summary=dict(test='T05',timestamp_utc=datetime.now(timezone.utc).isoformat(),url=url,app_sha256=hashlib.sha256(APP.read_bytes()).hexdigest(),passed=sum(r['Status']=='PASS' for r in rows),review=sum(r['Status']=='REVIEW' for r in rows),status='READY_FOR_EVIDENCE_REVIEW' if all(r['Status']=='PASS' for r in rows) else 'INCOMPLETE',scope='Targeted wording checks; semantic review and visual grid confirmation still required.')
    (out/'T05_Browser_Summary.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary,indent=2)); print('Evidence:',out.resolve())

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--apply-wording',action='store_true'); p.add_argument('--url',default='http://localhost:8502'); a=p.parse_args()
    if not APP.is_file(): raise SystemExit('Run from reorganized DSS repository root.')
    if a.apply_wording: patch()
    else: audit(a.url)
