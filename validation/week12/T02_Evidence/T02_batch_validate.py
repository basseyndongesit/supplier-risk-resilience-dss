"""T02 batch validation: data and app read-path checks, NOT live-browser verification.
Usage: python T02_batch_validate.py PROJECT_ROOT AUDIT_CSV [OUTPUT_CSV]
Requires pandas and dss_core.py in PROJECT_ROOT. Source database is opened read-only.
"""
import sys, pathlib, importlib.util, pandas as pd
root=pathlib.Path(sys.argv[1]).resolve()
audit=pd.read_csv(sys.argv[2])
out=pathlib.Path(sys.argv[3]) if len(sys.argv)>3 else pathlib.Path('T02_Batch_Results.csv')
spec=importlib.util.spec_from_file_location('dss_core',root/'dss_core.py')
core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
db=root/'supplier_risk_output'/'supplier_risk.db'
results=[]
for _,sample in audit.iterrows():
 po=int(sample.PO_ID);date=str(sample.Review_Date)
 errors=[]
 try:
  queue=core.review_queue(db,date)
  matching=queue.loc[queue.PO_ID==po]
  details=core.po_details(db,po)
  rows=core.scenario_rows(db,po,date)
  if len(matching)!=1:errors.append('PO absent or duplicated in app queue')
  if details is None:errors.append('PO details missing')
  if len(rows)!=3 or set(rows.Delay_Scenario_Days)!={3,5,7}:errors.append('Scenario coverage not exactly 3/5/7')
  if details and str(details['Item_Criticality'])!=str(sample.Item_Criticality):errors.append('Criticality mismatch')
  if len(rows)==3 and details and len(matching)==1:
   inc=float(rows.Incremental_Shortage_Units.max());base=float(rows.Baseline_Unmet_Demand_Units.iloc[0]);flag=int(matching.Management_Review_Flag.iloc[0]);
   mr01=bool((rows.Incremental_Shortage_Units>0).any());mr02=bool(details['Item_Criticality']=='High' and (rows.Baseline_Unmet_Demand_Units>0).any())
   reason=('MR-01 and MR-02' if mr01 and mr02 else 'MR-01' if mr01 else 'MR-02' if mr02 else 'Neither')
   if abs(inc-float(sample.inc))>0.0001:errors.append('Max incremental shortage mismatch')
   if abs(base-float(sample.base))>0.0001:errors.append('Baseline unmet demand mismatch')
   if flag!=int(sample.Expected_Flag) or flag!=int(mr01 or mr02):errors.append('Flag mismatch')
   if reason!=str(sample.Expected_Trigger):errors.append('Rule classification mismatch')
   if not all(rows.Management_Review_Flag==flag):errors.append('Scenario flags disagree')
   if not all(rows.Priority_Reason==rows.Priority_Reason.iloc[0]):errors.append('Scenario priority reasons disagree')
   if abs(float(matching.Max_Incremental_Shortage_Units.iloc[0])-inc)>0.00001:errors.append('Queue shortage differs from scenario')
   if abs(float(matching.Max_Emergency_Premium.iloc[0])-float(rows.Estimated_Emergency_Procurement_Cost.max()))>0.00001:errors.append('Queue premium differs from scenario')
   if core.screening_check(rows,details['Item_Criticality'])!=bool(flag):errors.append('App screening check disagrees')
  else:reason='NOT EVALUATED';inc=None;base=None;flag=None
 except Exception as exc:
  errors.append(f'EXCEPTION: {type(exc).__name__}: {exc}');reason='NOT EVALUATED';inc=None;base=None;flag=None
 results.append({'PO_ID':po,'Review_Date':date,'Expected_Trigger':sample.Expected_Trigger,'Observed_Trigger':reason,'Observed_Flag':flag,'Baseline_Unmet_Demand':base,'Max_Incremental_Shortage':inc,'Data_and_App_Read_Path_Status':'PASS' if not errors else 'FAIL','Issues':'; '.join(errors),'Live_Browser_Status':'NOT TESTED BY SCRIPT'})
res=pd.DataFrame(results);res.to_csv(out,index=False)
print(f'Checked {len(res)} assessments: {(res.Data_and_App_Read_Path_Status=="PASS").sum()} PASS, {(res.Data_and_App_Read_Path_Status=="FAIL").sum()} FAIL')
print(f'Output: {out.resolve()}')
if (res.Data_and_App_Read_Path_Status=='FAIL').any():sys.exit(1)
