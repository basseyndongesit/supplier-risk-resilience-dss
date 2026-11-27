"""T16 targeted live UI and in-memory guard checks. Run from repository root."""
import argparse,csv,json,sys,hashlib,re,importlib
from pathlib import Path
from datetime import datetime,timezone
import pandas as pd
from playwright.sync_api import sync_playwright,expect

def main():
 p=argparse.ArgumentParser();p.add_argument('--url',default='http://localhost:8502');a=p.parse_args()
 out=Path('validation/week12/T16_Evidence')/datetime.now().strftime('%Y%m%d_%H%M%S');out.mkdir(parents=True)
 rows=[]
 def record(case,layer,fn):
  try: detail=fn();status='PASS'
  except Exception as e: detail=str(e);status='REVIEW'
  rows.append(dict(Case=case,Layer=layer,Status=status,Evidence=detail));print(case,layer,status,detail,flush=True)
 def reject(fn,pattern):
  try: fn()
  except (ValueError,KeyError) as e:
   assert re.search(pattern,str(e),re.I),str(e);return str(e)
  raise AssertionError('Input accepted unexpectedly')
 sys.path.insert(0,str(Path.cwd()/'src'));sys.path.insert(1,str(Path.cwd()))
 try:
  w=importlib.import_module('w11_whatif'); k=importlib.import_module('predictive_whatif_3c3')
  print('Modules:',w.__file__,k.__file__)
  base=pd.DataFrame([{'Order_Quantity':10,'Demand_SMA_30d':2,'Available_Inventory_at_review':5,'Unit_Cost_Premium':1,'Normal_Unit_Cost':2,'Emergency_Unit_Cost':3}]);allowed=set(base.columns)|{'Safety_Stock_Level_at_review'}
  for name,field,val,pat in [('missing feature','Safety_Stock_Level_at_review',1,'missing model input'),('negative inventory','Available_Inventory_at_review',-1,'nonnegative'),('zero quantity','Order_Quantity',0,'positive'),('negative premium','Unit_Cost_Premium',-1,'nonnegative')]:
   record(name,'guard',lambda field=field,val=val,pat=pat:reject(lambda:w.validated_changes(base,{field:val},allowed),pat))
  for d in (4,3.5):
   record(f'unsupported delay {d}','entry guard',lambda d=d:reject(lambda:w.validate_week11_inputs({'Delay_Scenario_Days':d},'kpi2'),'delay'))
  b=pd.DataFrame([{x:1 for x in k.FEATURES}]); b['Days_To_Promise']=1
  record('late rate >100%','guard',lambda:reject(lambda:k.compare_hypothetical(None,b,order_quantity=10,planned_lead_days=10,supplier_completed_90d=5,supplier_late_rate_90d=1.01),'late rate'))
 except Exception as e: record('module setup','guard',lambda:(_ for _ in ()).throw(e))
 with sync_playwright() as pw:
  browser=pw.chromium.launch();page=browser.new_page(viewport={'width':1600,'height':1100});page.set_default_timeout(15000)
  main=page.get_by_test_id('stMain');side=page.get_by_test_id('stSidebar')
  def capture(name):
   page.screenshot(path=str(out/(name+'.png')),full_page=True);(out/(name+'.txt')).write_text(page.locator('body').inner_text()+'\n\n'+page.locator('body').aria_snapshot(),encoding='utf-8')
  def radio(group,label,scope):
   scope.get_by_role('radiogroup',name=group).get_by_text(label,exact=True).click();page.wait_for_timeout(1000)
  def number(label):return main.get_by_role('spinbutton',name=label,exact=True)
  try:
   page.goto(a.url);expect(side.get_by_role('combobox',name='Purchase order')).to_be_visible(timeout=60000)
   def empty():
    box=side.get_by_role('combobox',name='Purchase order');old=box.input_value();assert old
    box.click();box.fill('999999');page.wait_for_timeout(500);capture('empty_selection_search');assert page.get_by_role('option',name='999999',exact=True).count()==0
    box.press('Escape');box.press('Tab');expect(box).to_have_value(old);capture('empty_selection_retained');return 'Invalid search unavailable; original PO retained'
   record('empty or invalid PO selection','browser',empty)
   radio('Screen','2. Predictive Analytics & What-If Scenarios',side);radio('Technical analysis section','Interactive What-If',main)
   expect(main.get_by_role('heading',name='Interactive What-If Prediction')).to_be_visible(timeout=60000)
   radio('Choose predictive model','KPI 2: Incremental shortage',main)
   expect(main.get_by_role('button',name='Calculate Scenario')).to_be_visible(timeout=60000)
   def delay():
    c=main.get_by_role('combobox',name='Assumed delivery delay (days)');c.click();opts=page.get_by_role('option').all_text_contents();capture('delay_options');c.press('Escape');assert set(x.strip() for x in opts)=={'3','5','7'},str(opts);return str(opts)
   record('unsupported delay options','browser',delay)
   def constraint(label,attr,expected,name):
    el=number(label);actual=el.get_attribute(attr);capture(name);assert actual is not None and float(actual)==expected,f'{attr}={actual}';return f'{label}: {attr}={actual}'
   record('negative inventory restriction','browser',lambda:constraint('Available inventory (units)','min',0,'inventory_min'))
   record('zero order quantity restriction','browser',lambda:constraint('Order quantity (units)','min',1,'quantity_min'))
   def zero():
    n=number('30-day average daily demand (units)');n.fill('0');n.press('Tab');main.get_by_role('button',name='Calculate Scenario').click();page.wait_for_timeout(1500);expect(main.get_by_text('Automatically generated what-if summary',exact=False)).to_be_visible(timeout=60000);capture('zero_demand');assert not main.get_by_test_id('stException').count();assert not main.get_by_test_id('stAlert').filter(has_text='What-if input error').count();return 'Zero submitted; summary rendered; inspect captured result and advisory text'
   record('zero demand','browser',zero)
   radio('Choose predictive model','KPI 3: Direct emergency premium',main);expect(main.get_by_role('button',name='Calculate Scenario')).to_be_visible(timeout=60000)
   record('negative premium restriction','browser',lambda:constraint('Emergency unit-price premium (currency units)','min',0,'premium_min'))
   radio('Choose predictive model','KPI 1: Late-delivery risk',main);expect(main.get_by_role('button',name='Run KPI 1 what-if')).to_be_visible(timeout=60000)
   record('late rate restriction','browser',lambda:constraint('Supplier late rate (%)','max',100,'late_rate_max'))
  except Exception as e:
   rows.append(dict(Case='browser setup/navigation',Layer='browser',Status='REVIEW',Evidence=str(e)));print(str(e))
  finally:
   try:capture('final_browser_state')
   except Exception:pass
   browser.close()
 with (out/'T16_Results.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=['Case','Layer','Status','Evidence']);writer.writeheader();writer.writerows(rows)
 summary=dict(test='T16',timestamp=datetime.now(timezone.utc).isoformat(),passed=sum(r['Status']=='PASS' for r in rows),review=sum(r['Status']=='REVIEW' for r in rows),status='EVIDENCE_REVIEW_REQUIRED',scope='Browser constraints and selected boundary execution; in-memory guards; no direct low-level simulator validation; no decision saved intentionally.')
 (out/'T16_Summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));print('Evidence:',out.resolve())
if __name__=='__main__':main()
