#!/usr/bin/env python3
"""Supplier Risk DSS: read-only SQLite validator, Deliverable 3 v1.2 (independent evidence extensions).
Standard library only. Usage: python supplier_risk_validator_v1_2.py --db supplier_risk.db
Optional: --metadata generation_metadata.json --csv-dir exports --output validation_report.json
"""
import argparse, csv, datetime as dt, json, math, sqlite3, statistics, hashlib, random
from collections import Counter, defaultdict
from pathlib import Path

TABLES = {
 'Suppliers':('Supplier_ID Supplier_Name Supplier_Type Active_Flag'.split(),'Supplier_ID',[]),
 'Items':('Item_ID Item_Name Item_Category Unit_of_Measure Item_Criticality Patient_Care_Operational_Consequence Suitable_Alternative_Available Time_To_Replace_Days'.split(),'Item_ID',[]),
 'Locations':('Location_ID Location_Name Location_Type'.split(),'Location_ID',[]),
 'Purchase_Orders':('PO_ID Supplier_ID Item_ID Location_ID PO_Date Promised_Delivery_Date Actual_Delivery_Date Order_Quantity Normal_Unit_Cost Emergency_Unit_Cost PO_Status'.split(),'PO_ID',[]),
 'Inventory_Snapshots':('Inventory_Snapshot_ID Item_ID Location_ID Snapshot_Date Available_Inventory Safety_Stock_Level'.split(),'Inventory_Snapshot_ID',['Item_ID','Location_ID','Snapshot_Date']),
 'Demand_Observations':('Demand_ID Item_ID Location_ID Demand_Date Demand_Units'.split(),'Demand_ID',['Item_ID','Location_ID','Demand_Date']),
 'DSS_Assessments':('Assessment_ID PO_ID Review_Date Predicted_Late_Probability Delay_Scenario_Days Projected_Stockout_Days Baseline_Stockout_Days Delayed_Stockout_Days Incremental_Stockout_Days Baseline_Unmet_Demand_Units Delayed_Unmet_Demand_Units Incremental_Shortage_Units Estimated_Emergency_Procurement_Cost Criticality_Class Management_Review_Flag Priority_Reason Suggested_Mitigations'.split(),'Assessment_ID',['PO_ID','Review_Date','Delay_Scenario_Days']),
 'Decision_Records':('Decision_ID PO_ID Review_Date Decision_Date Selected_Action Decision_Rationale Follow_Up_Date Decision_Owner'.split(),'Decision_ID',['PO_ID','Review_Date'])
}
FK = [('Purchase_Orders','Supplier_ID','Suppliers','Supplier_ID'),('Purchase_Orders','Item_ID','Items','Item_ID'),('Purchase_Orders','Location_ID','Locations','Location_ID'),('Inventory_Snapshots','Item_ID','Items','Item_ID'),('Inventory_Snapshots','Location_ID','Locations','Location_ID'),('Demand_Observations','Item_ID','Items','Item_ID'),('Demand_Observations','Location_ID','Locations','Location_ID'),('DSS_Assessments','PO_ID','Purchase_Orders','PO_ID'),('Decision_Records','PO_ID','Purchase_Orders','PO_ID')]
TAGS = {'VAL-%02d'%i:('Mandatory' if i not in (15,16,18,19,20,24,25,26,27,33,35,36,37,38,39,41,44,45,46,47) else 'Conditional') for i in range(1,49)}
for i in (44,45): TAGS['VAL-%02d'%i]='Diagnostic'
SOURCES={1:'Schema §2',2:'S02',3:'S03',4:'S02/S05',5:'S07',6:'S06',7:'S01/V01',8:'D01',9:'D03',10:'Decision 1',11:'T01/D07',12:'P02',13:'P02/P07',14:'P03',15:'P04/P06',16:'P08/D05',17:'D01/D03',18:'D04/V05',19:'D05',20:'D07',21:'D01/D03',22:'T01',23:'C01',24:'T03',25:'T02',26:'T04/T05',27:'C02',28:'C03/C04',29:'C03',30:'C04',31:'C08',32:'C05/C06',33:'C02/C07',34:'C07',35:'MR-01',36:'MR-02',37:'§9A',38:'§9A',39:'§9A',40:'§9A activation',41:'R01/R02',42:'R03',43:'R06/S05',44:'M01–M03/V08',45:'D02/D06/V08',46:'V09',47:'Decision 8',48:'Decision 1/V10'}

def parse_date(v):
 try: return dt.date.fromisoformat(v) if isinstance(v,str) and len(v)==10 and v[4]=='-' else None
 except ValueError: return None

def numeric(v):
 try:
  if v is None or isinstance(v,str) and not v.strip(): return None
  x=float(v); return x if math.isfinite(x) else None
 except (TypeError,ValueError,OverflowError): return None

def equal(a,b,tol=1e-6):
 x,y=numeric(a),numeric(b)
 return x is not None and y is not None and math.isclose(x,y,rel_tol=1e-9,abs_tol=tol)

class Validator:
 def __init__(self,db,meta,export_dir,limit,tol,generator_source=None):
  self.db=Path(db); self.meta_path=Path(meta) if meta else None; self.export_dir=Path(export_dir) if export_dir else None
  self.limit=limit; self.tol=tol; self.generator_source=Path(generator_source) if generator_source else None; self.results={}; self.rows={}; self.columns={}; self.metadata={}; self.conn=None
  if self.meta_path and self.meta_path.exists():
   try: self.metadata=json.loads(self.meta_path.read_text(encoding='utf-8'))
   except (ValueError,OSError): pass
 def put(self,n,status,details='',violations=0,checked=None,tables=None,examples=None):
  key=f'VAL-{n:02d}'; self.results[key]={'rule_id':key,'classification':TAGS[key],'status':status,'source':SOURCES[n], 'tables':tables or [],'records_checked':checked,'violations_count':violations if status in ('PASS','FAIL') else None,'details':details,'examples':(examples or [])[:self.limit]}
 def check(self,n,errors,detail='',checked=None,tables=None):
  self.put(n,'FAIL' if errors else 'PASS',detail,len(errors),checked,tables,errors)
 def skip(self,n,reason,na=False): self.put(n,'NOT_APPLICABLE' if na else 'NOT_EVALUABLE',reason)
 def has(self,table,*cols): return table in self.rows and all(c in self.columns[table] for c in cols)
 def run(self):
  if not self.db.is_file():
   for n in range(1,49): self.skip(n,'Database file not found')
   return self.report()
  self.conn=sqlite3.connect(f'file:{self.db.resolve()}?mode=ro',uri=True)
  self.conn.row_factory=sqlite3.Row
  for t in TABLES:
   if self.conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone():
    self.columns[t]={r['name'] for r in self.conn.execute(f'PRAGMA table_info("{t}")')}
    self.rows[t]=[dict(r) for r in self.conn.execute(f'SELECT * FROM "{t}"')]
  self.structure(); self.coverage(); self.purchase(); self.inventory(); self.temporal(); self.scenarios(); self.screening(); self.diagnostics(); self.evidence_extensions()
  for n in range(1,49):
   if f'VAL-{n:02d}' not in self.results: self.skip(n,'Rule not evaluated: necessary source evidence unavailable')
  self.conn.close(); return self.report()
 def structure(self):
  missing=[f'{t}.{c}' for t,(cols,_,_) in TABLES.items() for c in cols if c not in self.columns.get(t,set())]
  missing += [f'missing table {t}' for t in TABLES if t not in self.rows]
  self.check(1,missing,'Approved tables and columns',tables=list(TABLES))
  errors=[]; grain=[]; required=[]; bool_errors=[]; fkerrors=[]
  for t,(cols,pk,comp) in TABLES.items():
   if not self.has(t,pk): continue
   seen=set(); unique=set()
   for r in self.rows[t]:
    k=r[pk]
    if k is None or str(k).strip()=='' or k in seen: errors.append(f'{t}: invalid/duplicate PK {k}')
    seen.add(k)
    if comp and all(c in r for c in comp):
     g=tuple(r[c] for c in comp)
     if g in unique: grain.append(f'{t}: duplicate grain {g}')
     unique.add(g)
    for c in cols:
     if c not in r: continue
     nullable=(t=='Purchase_Orders' and c=='Actual_Delivery_Date') or (t=='DSS_Assessments' and c in ('Predicted_Late_Probability','Management_Review_Flag','Priority_Reason')) or (t=='Decision_Records' and c in ('Follow_Up_Date','Decision_Owner'))
     if not nullable and (r[c] is None or isinstance(r[c],str) and not r[c].strip()): required.append(f'{t} {k}: required {c} empty')
    for c in ('Active_Flag','Suitable_Alternative_Available','Management_Review_Flag'):
     if c in r and r[c] is not None and (type(r[c]) is not int or r[c] not in (0,1)): bool_errors.append(f'{t} {k}: {c}={r[c]}')
  self.check(2,errors,'PK uniqueness and non-null',tables=list(TABLES))
  self.check(4,grain,'Composite grain uniqueness')
  self.check(5,required,'Required vs nullable fields')
  for child,cc,parent,pc in FK:
   if not self.has(child,cc) or not self.has(parent,pc): continue
   ids={r[pc] for r in self.rows[parent]}
   for r in self.rows[child]:
    if r[cc] not in ids: fkerrors.append(f'{child}.{cc}: {r[cc]} absent in {parent}')
  try:
   fkerrors.extend(f'SQLite foreign_key_check: {tuple(r)}' for r in self.conn.execute('PRAGMA foreign_key_check'))
  except sqlite3.DatabaseError: pass
  self.check(3,fkerrors,'Foreign-key referential integrity')
  if bool_errors: self.check(6,bool_errors,'Boolean encoding (categorical domain needs metadata)')
  else:
   domains=self.metadata.get('allowed_values') or self.metadata.get('categorical_allowed_values')
   if not isinstance(domains,dict): self.skip(6,'Boolean values checked without errors; approved categorical vocabularies not supplied in metadata')
   else:
    bad=[]
    for t,domains_t in domains.items():
     if not isinstance(domains_t,dict) or t not in self.rows: continue
     for c,allowed in domains_t.items():
      if c in self.columns[t]: bad.extend(f'{t}.{c}={r[c]}' for r in self.rows[t] if r[c] is not None and r[c] not in allowed)
    self.check(6,bad,'Boolean and supplied category domains')
 def calendar(self):
  m=self.metadata; cfg=m.get('configuration') or {}
  end=parse_date(cfg.get('as_of_date') or m.get('as_of_date') or m.get('historical_end_inclusive'))
  start=parse_date(m.get('historical_start_inclusive') or m.get('historical_start_date') or m.get('history_start_date'))
  if not end or not start: return None,'Metadata needs configuration.as_of_date and historical_start_inclusive dates'
  if m.get('historical_start_inclusive') is False: start+=dt.timedelta(days=1)
  if start>end: return None,'Historical start is later than as_of_date'
  return [start+dt.timedelta(days=i) for i in range((end-start).days+1)],''
 def coverage(self):
  self.check(7,[f'{t}: {len(self.rows.get(t,[]))} instead of {v}' for t,v in [('Suppliers',100),('Items',200),('Locations',5)] if len(self.rows.get(t,[]))!=v], 'Master counts')
  days,err=self.calendar()
  for n,t,datecol in [(8,'Demand_Observations','Demand_Date'),(9,'Inventory_Snapshots','Snapshot_Date')]:
   if days is None or not self.has(t,'Item_ID','Location_ID',datecol): self.skip(n,err or 'Missing observation columns');continue
   pairs={(a['Item_ID'],b['Location_ID']) for a in self.rows.get('Items',[]) for b in self.rows.get('Locations',[])}
   expected=len(pairs)*len(days); observed=Counter((r['Item_ID'],r['Location_ID'],r[datecol]) for r in self.rows[t]); allowed_days=set(days); missing=expected-sum(1 for k in observed if (k[0],k[1]) in pairs and parse_date(k[2]) in allowed_days)
   bad=[f'Expected {expected} distinct daily observations; missing {missing}; actual rows {len(self.rows[t])}'] if missing or len(self.rows[t])!=expected else []
   self.check(n,bad,'Complete item-location-day coverage',checked=len(self.rows[t]),tables=[t])
  if days is None: self.skip(10,err)
  else:
   allowed=set(days); bad=[]
   for t,col in [('Demand_Observations','Demand_Date'),('Inventory_Snapshots','Snapshot_Date')]:
    for r in self.rows.get(t,[]):
     if parse_date(r.get(col)) not in allowed: bad.append(f'{t} out of calendar: {r.get(col)}')
   self.check(10,bad,'Configured inclusive historical calendar')
  dates={parse_date(r.get('Review_Date')) for r in self.rows.get('DSS_Assessments',[])}-{None}
  if not dates: self.skip(11,'No assessment review dates available')
  else:
   days,_=self.calendar()
   anchor=days[29] if days and len(days)>=30 else None
   end=parse_date((self.metadata.get('configuration') or {}).get('as_of_date') or self.metadata.get('historical_end_inclusive'))
   if not anchor or not end: self.skip(11,'Review cadence requires at least 30 historical days and configured as-of date')
   else:
    expected=set(); d=anchor
    while d<=end: expected.add(d); d+=dt.timedelta(days=7)
    expected.add(end)
    self.check(11,[f'Unexpected review dates: {sorted(dates-expected)}'] if not dates.issubset(expected) or end not in dates else ([f'Final as-of review {end} missing'] if end not in dates else []),'Weekly alignment plus final review; weekly dates with no eligible POs may have no assessments')
 def purchase(self):
  po=self.rows.get('Purchase_Orders',[]); a=[];b=[];c=[];d=[]
  for r in po:
   k=r.get('PO_ID'); p=parse_date(r.get('PO_Date')); due=parse_date(r.get('Promised_Delivery_Date')); actual=parse_date(r.get('Actual_Delivery_Date'))
   if p is None or due is None or p>due: a.append(f'{k}: invalid PO/promised dates')
   status=str(r.get('PO_Status','')).strip().lower()
   if status not in ('open','delivered') or (status=='open' and r.get('Actual_Delivery_Date') is not None) or (status=='delivered' and (actual is None or p is None or actual<p)): b.append(f'{k}: status/actual date mismatch')
   q=numeric(r.get('Order_Quantity')); normal=numeric(r.get('Normal_Unit_Cost')); emergency=numeric(r.get('Emergency_Unit_Cost'))
   if q is None or q<=0 or normal is None or normal<=0 or emergency is None or emergency<normal: c.append(f'{k}: quantity/cost bound')
   if 'Late_Flag' in r:
    expected=None if actual is None else int(actual>due) if due else None
    if r['Late_Flag']!=expected: d.append(f'{k}: Late_Flag mismatch')
   if 'Late_Days' in r and actual and due and not equal(r['Late_Days'],max(0,(actual-due).days)): d.append(f'{k}: Late_Days mismatch')
  self.check(12,a,'PO <= promised date',len(po));self.check(13,b,'Status and delivery chronology',len(po));self.check(14,c,'Quantity and cost bounds',len(po))
  if any('Late_Flag' in r or 'Late_Days' in r for r in po): self.check(15,d,'Derived delivery metrics',len(po))
  else: self.skip(15,'Derived late flags/days are not materialized in the approved eight-table schema',True)
  self.skip(16,'PO receipt identity can be checked in VAL-18; receipt double-count requires reconstructible stock flow')
 def inventory(self):
  bad=[]
  for t,cols in [('Demand_Observations',['Demand_Units']),('Inventory_Snapshots',['Available_Inventory','Safety_Stock_Level'])]:
   for r in self.rows.get(t,[]):
    for c in cols:
     v=numeric(r.get(c))
     if v is None or v<0: bad.append(f'{t} {r.get(c)} invalid {c}')
  self.check(17,bad,'Nonnegative finite daily values')
  self.check(21,[f'{t} NULL {c}' for t,c in [('Demand_Observations','Demand_Units'),('Inventory_Snapshots','Available_Inventory')] for r in self.rows.get(t,[]) if r.get(c) is None], 'Zero is valid; NULL is not')
  # Reconcile only when completed PO receipt quantity and daily demand suffice and there are no unexplained adjustments.
  if not all(self.has(t,*cols) for t,cols in [('Inventory_Snapshots',['Item_ID','Location_ID','Snapshot_Date','Available_Inventory']),('Demand_Observations',['Item_ID','Location_ID','Demand_Date','Demand_Units']),('Purchase_Orders',['Actual_Delivery_Date','Order_Quantity','Item_ID','Location_ID'])]):
   self.skip(18,'Required stock-flow columns missing');self.skip(19,'Historical receipt inputs unavailable');return
  receipts=defaultdict(float)
  for r in self.rows['Purchase_Orders']:
   if str(r.get('PO_Status','')).lower()=='delivered' and parse_date(r.get('Actual_Delivery_Date')):
    receipts[(r['Item_ID'],r['Location_ID'],r['Actual_Delivery_Date'])]+=numeric(r.get('Order_Quantity')) or 0
  demand={(r['Item_ID'],r['Location_ID'],r['Demand_Date']):numeric(r['Demand_Units']) for r in self.rows['Demand_Observations']}
  bypair=defaultdict(list)
  for r in self.rows['Inventory_Snapshots']: bypair[(r['Item_ID'],r['Location_ID'])].append(r)
  rng=random.Random(84735); pairs=sorted(bypair,key=lambda x:(str(x[0]),str(x[1]))); chosen=rng.sample(pairs,min(len(pairs),max(1,self.limit*5))) if pairs else []
  bad=[]; uncertain=0; tested=0
  for pair in chosen:
   snapshots=sorted(bypair[pair],key=lambda x:x['Snapshot_Date'])
   for prev,cur in zip(snapshots,snapshots[1:]):
    if parse_date(cur['Snapshot_Date']) != parse_date(prev['Snapshot_Date'])+dt.timedelta(days=1): continue
    key=(*pair,cur['Snapshot_Date']); opening=numeric(prev['Available_Inventory']);closing=numeric(cur['Available_Inventory']); dem=demand.get(key); rec=receipts[key]
    if None in (opening,closing,dem):continue
    # Zero-adjustment assumption cannot be imposed without documented adjustment convention.
    if self.metadata.get('inventory_adjustments') not in ('none', 'zero', 0, False): uncertain+=1;continue
    predicted=max(0,opening+rec-dem)
    tested+=1
    if not equal(predicted,closing,self.tol): bad.append(f'{pair} {cur["Snapshot_Date"]}: expected {predicted}, got {closing}')
  if tested: self.check(18,bad,f'Sampled {tested} daily transitions across {len(chosen)} item-location pairs; adjustments documented as none; {uncertain} not evaluable',tested)
  else: self.skip(18,'No documented zero-adjustment convention; cannot distinguish stock imbalance from legitimate adjustments')
  self.skip(19,'No independently stored receipt/fulfillment ledger; historical receipt timing cannot be independently established beyond conditional VAL-18')
  self.skip(20,'30-day mean is not a stored assessment field; review demand history is checked for sufficiency under VAL-22, but generator-derived mean cannot be compared',True)
 def temporal(self):
  po={r['PO_ID']:r for r in self.rows.get('Purchase_Orders',[]) if 'PO_ID' in r}; assessments=self.rows.get('DSS_Assessments',[])
  bad=[]; missing=[]; groups=defaultdict(list)
  for r in assessments:
   p=po.get(r.get('PO_ID')); t=parse_date(r.get('Review_Date'))
   if not p or not t: bad.append(f'{r.get("Assessment_ID")}: PO/review missing');continue
   ordered=parse_date(p.get('PO_Date')); due=parse_date(p.get('Promised_Delivery_Date'));actual=parse_date(p.get('Actual_Delivery_Date'))
   if not ordered or not due or not (ordered<=t<due<=t+dt.timedelta(days=28)) or (actual and actual<=t):bad.append(f'{r.get("Assessment_ID")}: not eligible as of {t}')
   groups[(r['PO_ID'],r['Review_Date'])].append(r)
  self.check(22,bad,'Point-in-time eligibility',len(assessments))
  for k,g in groups.items():
   if Counter(r.get('Delay_Scenario_Days') for r in g)!=Counter({3:1,5:1,7:1}): missing.append(f'{k}: scenarios {[r.get("Delay_Scenario_Days") for r in g]}')
  self.check(23,missing,'Exactly 3,5,7 for each assessed PO-review',len(groups))
  self.skip(24,'Point-in-time feature timestamps are not stored in the eight tables; scenario input replay not available')
  self.skip(25,'90-day rolling supplier feature values/provenance are not stored in the eight tables',True)
  self.skip(26,'Model training partitions and label maturity are outside pre-model database; no model artifacts provided',True)
 def scenarios(self):
  a=self.rows.get('DSS_Assessments',[]); errors={n:[] for n in (28,29,30,31,32,33,34)}; po={r['PO_ID']:r for r in self.rows.get('Purchase_Orders',[]) if 'PO_ID' in r}; groups=defaultdict(list)
  nums=['Projected_Stockout_Days','Baseline_Stockout_Days','Delayed_Stockout_Days','Incremental_Stockout_Days','Baseline_Unmet_Demand_Units','Delayed_Unmet_Demand_Units','Incremental_Shortage_Units','Estimated_Emergency_Procurement_Cost']
  for r in a:
   k=r.get('Assessment_ID');groups[(r.get('PO_ID'),r.get('Review_Date'))].append(r)
   for col in nums:
    v=numeric(r.get(col))
    if v is None or v<0:errors[28].append(f'{k}: {col} invalid')
   def algebra(n,col,x,y):
    if not equal(r.get(col),max(0,(numeric(r.get(x)) or 0)-(numeric(r.get(y)) or 0)),self.tol) or numeric(r.get(x)) is None or numeric(r.get(y)) is None:errors[n].append(f'{k}: {col} mismatch')
   algebra(29,'Incremental_Stockout_Days','Delayed_Stockout_Days','Baseline_Stockout_Days')
   algebra(30,'Incremental_Shortage_Units','Delayed_Unmet_Demand_Units','Baseline_Unmet_Demand_Units')
   if not equal(r.get('Projected_Stockout_Days'),r.get('Delayed_Stockout_Days'),self.tol):errors[31].append(f'{k}: alias mismatch')
   p=po.get(r.get('PO_ID'))
   if p:
    cost=numeric(p.get('Emergency_Unit_Cost')); base=numeric(p.get('Normal_Unit_Cost'));short=numeric(r.get('Incremental_Shortage_Units'))
    if None in (cost,base,short) or not equal(r.get('Estimated_Emergency_Procurement_Cost'),round(short*(cost-base),2),max(self.tol,0.011)):errors[32].append(f'{k}: premium mismatch')
  for k,g in groups.items():
   for c in ('Baseline_Unmet_Demand_Units','Baseline_Stockout_Days'):
    vals=[numeric(r.get(c)) for r in g]
    if any(v is None for v in vals) or (vals and max(v for v in vals if v is not None)-min(v for v in vals if v is not None)>self.tol):errors[33].append(f'{k}: inconsistent {c}')
   ordered=sorted(g,key=lambda r:r.get('Delay_Scenario_Days') or -1)
   if [r.get('Delay_Scenario_Days') for r in ordered]==[3,5,7]:
    v=[numeric(r.get('Incremental_Shortage_Units')) for r in ordered]
    if None not in v and (v[0]>v[1]+self.tol or v[1]>v[2]+self.tol):errors[34].append(f'{k}: shortage decreases with delay {v}')
  for n in errors:self.check(n,errors[n],f'Scenario metric check {n}',len(a) if n!=33 and n!=34 else len(groups))
  self.skip(27,'Stored scenario metrics do not prove identical starting inputs or common replay horizon')
 def screening(self):
  a=self.rows.get('DSS_Assessments',[]);groups=defaultdict(list)
  for r in a:groups[(r.get('PO_ID'),r.get('Review_Date'))].append(r)
  tests=self.metadata.get('screening_activation_tests')
  expected_tests={'MR01','MR02','both','neither','missing','positive despite missing','invalid baseline','invalid scenario'}
  activated=(isinstance(tests,dict) and expected_tests.issubset(tests) and all(tests.get(k) is True for k in expected_tests) and str(self.metadata.get('screening_rule_version'))=='1.0')
  flags=[r.get('Management_Review_Flag') for r in a]; reasons=[r.get('Priority_Reason') for r in a]
  if not activated:
   self.check(40,[f'{r.get("Assessment_ID")}: screening populated without verified activation' for r in a if r.get('Management_Review_Flag') is not None or r.get('Priority_Reason') is not None],'Screening activation requires eight passing tests and version 1.0',len(a))
   for n in range(35,40):self.skip(n,'Screening not activated',True)
  else:
   version=self.metadata.get('screening_rule_version')
   if not version and 'Screening_Rule_Version' in self.columns.get('DSS_Assessments',set()): version='1.0' if all(str(r.get('Screening_Rule_Version'))=='1.0' for r in a) else None
   self.check(40,([f'{r.get("Assessment_ID")}: incorrect row screening version' for r in a if str(r.get('Screening_Rule_Version'))!='1.0'] if 'Screening_Rule_Version' in self.columns.get('DSS_Assessments',set()) else []) + ([] if str(version)=='1.0' else ['Missing screening version 1.0']),'Screening activation and row-level version',len(a))
   po={r['PO_ID']:r for r in self.rows.get('Purchase_Orders',[]) if 'PO_ID' in r};items={r['Item_ID']:r for r in self.rows.get('Items',[]) if 'Item_ID' in r}
   bad={n:[] for n in range(35,40)}
   for k,g in groups.items():
    vals=[numeric(r.get('Incremental_Shortage_Units')) for r in g]; baseline=[numeric(r.get('Baseline_Unmet_Demand_Units')) for r in g]
    crit=items.get(po.get(k[0],{}).get('Item_ID'),{}).get('Item_Criticality')
    mr1=any(v is not None and v>0 for v in vals);mr2=crit=='High' and any(v is not None and v>0 for v in baseline)
    known=all(v is not None and v>=0 for v in vals+baseline) and len(g)==3 and crit is not None
    expected=1 if mr1 or mr2 else 0 if known else None
    for r in g:
     if r.get('Management_Review_Flag')!=expected:bad[37].append(f'{k}: flag expected {expected}')
    if len({(r.get('Management_Review_Flag'),r.get('Priority_Reason')) for r in g})!=1:bad[38].append(f'{k}: inconsistent flag/reason')
    reason=str(g[0].get('Priority_Reason') or '')
    if mr1 and 'MR-01' not in reason:bad[35].append(f'{k}: MR-01 not recorded')
    if mr2 and 'MR-02' not in reason:bad[36].append(f'{k}: MR-02 not recorded')
    if expected is not None and not reason:bad[39].append(f'{k}: reason absent')
   for n in bad:self.check(n,bad[n],f'Screening rule {n}',len(groups))
  inferred=bool(self.metadata.get('model_inference_completed'))
  if not inferred:
   self.check(41,[f'{r.get("Assessment_ID")}: fabricated probability' for r in a if r.get('Predicted_Late_Probability') is not None],'No model inference: probabilities NULL',len(a))
  else:
   self.check(41,[f'{r.get("Assessment_ID")}: invalid probability' for r in a if r.get('Predicted_Late_Probability') is not None and (numeric(r['Predicted_Late_Probability']) is None or not 0<=numeric(r['Predicted_Late_Probability'])<=1)],'Probability bounds',len(a))
  po={r['PO_ID']:r for r in self.rows.get('Purchase_Orders',[]) if 'PO_ID' in r};items={r['Item_ID']:r for r in self.rows.get('Items',[]) if 'Item_ID' in r}
  self.check(42,[f'{r.get("Assessment_ID")}: criticality mismatch' for r in a if r.get('Criticality_Class')!=items.get(po.get(r.get('PO_ID'),{}).get('Item_ID'),{}).get('Item_Criticality')],'Assessment criticality',len(a))
  decisions=self.rows.get('Decision_Records',[])
  if not self.metadata.get('human_decisions_started'):
   self.check(43,[f'{len(decisions)} human decisions in initial synthetic database'] if decisions else [],'Initial decision table must be empty',len(decisions))
  else:
   assessed=set(groups); bad=[f'{r.get("Decision_ID")}: PO-review not assessed' for r in decisions if (r.get('PO_ID'),r.get('Review_Date')) not in assessed]
   self.check(43,bad,'Real human decisions must correspond to assessed reviews',len(decisions))
 def diagnostics(self):
  po=self.rows.get('Purchase_Orders',[]);sup=defaultdict(list)
  for r in po:
   if parse_date(r.get('Actual_Delivery_Date')) and parse_date(r.get('Promised_Delivery_Date')):sup[r.get('Supplier_ID')].append(int(r['Actual_Delivery_Date']>r['Promised_Delivery_Date']))
  summary={'suppliers_with_completed_orders':len(sup),'supplier_late_rates':{str(k):round(sum(v)/len(v),4) for k,v in sup.items()}}
  self.put(44,'PASS' if sup else 'WARNING',json.dumps(summary)[:3000],checked=len(po))
  vals=[numeric(r.get('Demand_Units')) for r in self.rows.get('Demand_Observations',[])];vals=[v for v in vals if v is not None]
  inv=[numeric(r.get('Available_Inventory')) for r in self.rows.get('Inventory_Snapshots',[])];inv=[v for v in inv if v is not None]
  stats={'demand_count':len(vals),'demand_mean':statistics.fmean(vals) if vals else None,'demand_std':statistics.pstdev(vals) if len(vals)>1 else None,'zero_demand_fraction':sum(v==0 for v in vals)/len(vals) if vals else None,'zero_inventory_fraction':sum(v==0 for v in inv)/len(inv) if inv else None}
  self.put(45,'PASS' if vals and inv else 'WARNING',json.dumps(stats),checked=len(vals)+len(inv))
  self.skip(46,'A matching second generator run with identical configuration/dependencies was not supplied',True)
  if self.export_dir is None:self.skip(47,'CSV export directory not supplied; comparison cannot be performed')
  elif not self.export_dir.is_dir():self.skip(47,'CSV export directory does not exist')
  else:
   errors=[]; checked=0
   for t in TABLES:
    path=self.export_dir/({'Suppliers':'suppliers.csv','Items':'items.csv','Locations':'locations.csv','Purchase_Orders':'purchase_orders.csv','Inventory_Snapshots':'inventory_snapshots.csv','Demand_Observations':'demand_observations.csv','DSS_Assessments':'dss_assessments.csv','Decision_Records':'decision_records.csv'}[t])
    if not path.exists():errors.append(f'{t}: missing {path.name}');continue
    with path.open(newline='',encoding='utf-8-sig') as f:
     reader=csv.DictReader(f);csvrows=list(reader)
    dbrows=self.rows.get(t,[]);checked+=len(csvrows)
    if len(csvrows)!=len(dbrows):errors.append(f'{t}: CSV {len(csvrows)} vs DB {len(dbrows)}')
    if len(csvrows)==len(dbrows):
     cols=TABLES[t][0];pk=TABLES[t][1];byid={str(r.get(pk)):r for r in dbrows}
     for r in csvrows:
      ref=byid.get(r.get(pk,''))
      if ref is None:errors.append(f'{t}: missing PK in DB {r.get(pk)}');continue
      for c in cols:
       dbv=ref.get(c);csvv=r.get(c)
       if dbv is None and csvv!='' or dbv is not None and csvv is None:errors.append(f'{t}.{c}: NULL mismatch')
       elif dbv is not None and csvv is not None and str(dbv)!=csvv and not equal(dbv,csvv,self.tol):errors.append(f'{t}.{c}: value mismatch PK {r.get(pk)}')
   self.check(47,errors,'SQLite to CSV row/value agreement',checked)
  m=self.metadata; cfg=m.get('configuration') or {}; errors=[]
  if not self.meta_path or not self.meta_path.is_file(): errors.append('Generation metadata file missing')
  if not parse_date(cfg.get('as_of_date')): errors.append('metadata missing configuration.as_of_date')
  if cfg.get('seed')!=84735: errors.append('metadata seed does not match approved 84735')
  if not m.get('generator_version'): errors.append('metadata missing generator_version')
  start=parse_date(m.get('historical_start_inclusive')); end=parse_date(m.get('historical_end_inclusive'))
  if not start or not end: errors.append('metadata missing historical inclusive date boundaries')
  if end and parse_date(cfg.get('as_of_date'))!=end: errors.append('historical end differs from as-of date')
  if start and end and m.get('historical_calendar_days')!=(end-start).days+1: errors.append('historical_calendar_days inconsistent with boundaries')
  if not isinstance(m.get('dependencies'),dict) or not m['dependencies']: errors.append('metadata missing dependencies')
  for field in ('inventory_convention','scenario_convention','cost_convention','missing_value_convention','review_convention','model_convention','decision_convention'):
   if not m.get(field): errors.append(f'metadata missing {field}')
  if m.get('synthetic_data_only') is not True or m.get('not_HCA_operational_data') is not True: errors.append('synthetic provenance markers absent')
  self.check(48,errors,'Generation metadata and synthetic provenance')

 def evidence_extensions(self):
  """Independent checks on materialized data. Never silently assume absent provenance."""
  # VAL-06: Explicit generator-v1.0 vocabulary; not a claim that all labels are externally approved.
  domains={
   'Suppliers':{'Supplier_Type':{'Manufacturer','Distributor','Specialty Supplier'}},
   'Items':{'Item_Category':{'Medical Consumables','PPE','Surgical Supplies','Diagnostic Supplies','Pharmacy Supplies','Facilities Supplies','Clinical Equipment Parts'},'Unit_of_Measure':{'boxes','cases','packs','kits','units'},'Item_Criticality':{'Low','Medium','High'},'Patient_Care_Operational_Consequence':{'Potential disruption to time-sensitive patient care','Workflow interruption and possible care delays','Operational inconvenience with available workarounds'}},
   'Locations':{'Location_Type':{'Hospital','Outpatient Facility'}},
   'Purchase_Orders':{'PO_Status':{'Open','Delivered'}},
   'DSS_Assessments':{'Criticality_Class':{'Low','Medium','High'},'Assessment_Type':{'Retrospective synthetic simulation','Current synthetic scenario'}}
  }
  errors=[]; checked=0
  for t,fields in domains.items():
   if t not in self.rows: errors.append(f'{t}: missing table'); continue
   for col,allowed in fields.items():
    if col not in self.columns[t]: errors.append(f'{t}.{col}: missing column'); continue
    for row in self.rows[t]:
     checked+=1
     if row.get(col) not in allowed: errors.append(f'{t} ID {next(iter(row.values()),None)}: invalid {col}={row.get(col)!r}')
  for t,cols in [('Suppliers',['Active_Flag']),('Items',['Suitable_Alternative_Available']),('DSS_Assessments',['Management_Review_Flag'])]:
   for row in self.rows.get(t,[]):
    for col in cols:
     checked+=1
     if row.get(col) is not None and (type(row[col]) is not int or row[col] not in (0,1)):errors.append(f'{t}: invalid Boolean {col}')
  self.check(6,errors,'Generator v1.0 categorical vocabulary and Boolean domain (not external healthcare ontology)',checked)

  # Check source for *documented* no-adjustment inventory mechanism, without executing it.
  source_ok=False; source_reason='No generator source supplied to document the no-adjustment mechanism'
  if self.generator_source and self.generator_source.is_file():
   src=self.generator_source.read_text(encoding='utf-8')
   signatures=('stock+=sum(receipt_map.get((i,l,day),()))','stock=max(0,stock-val)','invrows.append((ins_id,i,l,day.isoformat(),stock,safety[i,l]))')
   source_ok=all(x in src for x in signatures)
   source_reason=('Generator source inventory transition convention verified; SHA256='+hashlib.sha256(src.encode()).hexdigest()) if source_ok else 'Generator source does not match the expected inventory transition; cannot assume zero adjustments'
  # Independent reconstruction from PO, demand and inventory; full transitions, not generator checks.
  if source_ok:
   receipts=defaultdict(float)
   for r in self.rows.get('Purchase_Orders',[]):
    if r.get('PO_Status')=='Delivered' and parse_date(r.get('Actual_Delivery_Date')):
     receipts[(r['Item_ID'],r['Location_ID'],r['Actual_Delivery_Date'])]+=r['Order_Quantity']
   demand={(r['Item_ID'],r['Location_ID'],r['Demand_Date']):r['Demand_Units'] for r in self.rows.get('Demand_Observations',[])}
   pairs=defaultdict(list)
   for r in self.rows.get('Inventory_Snapshots',[]):pairs[(r['Item_ID'],r['Location_ID'])].append(r)
   errors=[];checked=0;receipt_days=0;ambiguous_receipt_days=0
   for pair,rows in pairs.items():
    rows.sort(key=lambda r:r['Snapshot_Date'])
    for a,b in zip(rows,rows[1:]):
     date=b['Snapshot_Date']; key=(*pair,date)
     if parse_date(date)!=parse_date(a['Snapshot_Date'])+dt.timedelta(days=1):continue
     d=demand.get(key); rec=receipts.get(key,0)
     if d is None:errors.append(f'{pair} {date}: missing demand');continue
     expected=max(0,a['Available_Inventory']+rec-d)
     checked+=1
     if not equal(expected,b['Available_Inventory'],self.tol):errors.append(f'{pair} {date}: expected {expected} got {b["Available_Inventory"]}')
     if rec:
      receipt_days+=1
      if expected==0:ambiguous_receipt_days+=1
   self.check(18,errors,source_reason+f'; full transition reconciliation; receipt days {receipt_days}, stockout receipt days {ambiguous_receipt_days}',checked)
   # An exact transition check supports aggregate timing but not individual PO receipt identity when simultaneous deliveries occur.
   self.skip(16,'Aggregate PO receipts reconcile with inventory transitions under generator convention (VAL-18), but unique receipt identity/once-only attribution is not observable without movement ledger')
   self.skip(19,'Historical aggregate receipt dates checked in VAL-18, but stockout clipping and absence of a movement ledger prevent proof of every individual receipt timing')
  else:
   self.skip(18,source_reason)
   self.skip(16,'No independently verifiable receipt movement ledger; source convention not confirmed')
   self.skip(19,'No independently verifiable receipt movement ledger; source convention not confirmed')

  # VAL-27: independent replay from the stored point-in-time input tables.
  # Recompute the common baseline once, then each delayed arrival. Reconstruct other orders known as of T.
  def replay(stock, daily, other, own_qty, own_day, review, horizon):
   unmet=0.; stockout_days=0
   for i in range(1,(horizon-review).days+1):
    day=review+dt.timedelta(days=i)
    stock+=other.get(day,0)
    if day==own_day:stock+=own_qty
    shortage=max(0.,daily-stock)
    if shortage>1e-8:stockout_days+=1
    unmet+=shortage
    stock=max(0.,stock-daily)
   return stockout_days,round(unmet,5)
  pos=defaultdict(list); byid={}
  for p in self.rows.get('Purchase_Orders',[]):
   byid[p['PO_ID']]=p;pos[(p['Item_ID'],p['Location_ID'])].append(p)
  inv={(r['Item_ID'],r['Location_ID'],r['Snapshot_Date']):r['Available_Inventory'] for r in self.rows.get('Inventory_Snapshots',[])}
  demand_by_pair=defaultdict(dict)
  for r in self.rows.get('Demand_Observations',[]):demand_by_pair[(r['Item_ID'],r['Location_ID'])][r['Demand_Date']]=r['Demand_Units']
  groups=defaultdict(list)
  for r in self.rows.get('DSS_Assessments',[]):groups[(r['PO_ID'],r['Review_Date'])].append(r)
  keys=sorted(groups)
  chosen=random.Random(84735).sample(keys,min(len(keys),max(1,self.limit*5))) if keys else []
  errors=[];checked=0
  for pid,ts in chosen:
   p=byid.get(pid); T=parse_date(ts)
   if not p or not T:errors.append(f'{pid} {ts}: missing PO or review date');continue
   pair=(p['Item_ID'],p['Location_ID']);due=parse_date(p['Promised_Delivery_Date'])
   if not due:errors.append(f'{pid} {ts}: missing due date');continue
   stock=inv.get((*pair,ts));ds=demand_by_pair.get(pair,{})
   dates=[(T-dt.timedelta(days=k)).isoformat() for k in range(29,-1,-1)]
   if stock is None or any(d not in ds for d in dates):errors.append(f'{pid} {ts}: missing as-of inventory or trailing demand');continue
   daily=sum(ds[d] for d in dates)/30
   horizon=due+dt.timedelta(days=7)
   other=defaultdict(float)
   for q in pos[pair]:
    if q['PO_ID']==pid or parse_date(q['PO_Date'])>T:continue
    actual=parse_date(q.get('Actual_Delivery_Date')); qdue=parse_date(q['Promised_Delivery_Date'])
    if actual is not None and actual<=T:continue
    if qdue is not None and T<qdue<=horizon:other[qdue]+=q['Order_Quantity']
   base_days,base_unmet=replay(stock,daily,other,p['Order_Quantity'],due,T,horizon)
   for r in groups[(pid,ts)]:
    delay=r['Delay_Scenario_Days']
    delayed_days,delayed_unmet=replay(stock,daily,other,p['Order_Quantity'],due+dt.timedelta(days=delay),T,horizon)
    expected={'Baseline_Stockout_Days':base_days,'Baseline_Unmet_Demand_Units':base_unmet,'Delayed_Stockout_Days':delayed_days,'Delayed_Unmet_Demand_Units':delayed_unmet,'Incremental_Stockout_Days':max(0,delayed_days-base_days),'Incremental_Shortage_Units':round(max(0,delayed_unmet-base_unmet),5)}
    checked+=1
    for field,value in expected.items():
     if not equal(r.get(field),value,max(self.tol,1e-5)):
      errors.append(f'{pid} {ts} delay {delay}: {field}: expected {value} stored {r.get(field)}')
  if checked:self.check(27,errors,f'Independent replay of {checked} scenarios across {len(chosen)} sampled PO-review pairs; same initial inventory, 30-day demand, other known POs, and horizon',checked)
  else:self.skip(27,'No reconstructible PO-review scenario sample')
  # VAL-24 requires original feature access logs, not just ability to recreate plausible inputs.
  self.skip(24,'Independent replay uses T-day and prior input values, but the stored tables lack source feature timestamps and historical input lineage to prove the generator did not access future values')

 def report(self):
  ordered=[self.results[f'VAL-{n:02d}'] for n in range(1,49)]
  statuses=Counter(r['status'] for r in ordered)
  overall='FAIL' if statuses['FAIL'] else 'INCOMPLETE' if statuses['NOT_EVALUABLE'] else 'PASS_WITH_WARNINGS' if statuses['WARNING'] else 'PASS'
  return {'validator_version':'1.2','specification':'Supplier Risk DSS Database Validation Rules Specification v1.0 (Deliverable 2 draft pending approval)','run_timestamp_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'database':str(self.db),'metadata_path':str(self.meta_path) if self.meta_path else None,'csv_dir':str(self.export_dir) if self.export_dir else None,'overall_status':overall,'status_counts':dict(statuses),'table_counts':{t:len(self.rows.get(t,[])) for t in TABLES},'numeric_absolute_tolerance':self.tol,'sampling':'Deterministic sample of up to sample-limit * 5 item-location pairs, seed 84735; additional sampled scenario replay in VAL-27','rules':ordered,'limitations':['Reconstructed scenario replay tests consistency with stored database inputs; it does not independently establish the provenance of historical feature timestamps.','Receipt attribution in stockout days is not identifiable without a movement ledger; unprovable claims remain NOT_EVALUABLE.','Statistical summaries are diagnostics, not real-world fidelity evidence.']}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--db',required=True);p.add_argument('--metadata');p.add_argument('--csv-dir');p.add_argument('--output',default='validation_report.json');p.add_argument('--generator-source',help='Optional original generator source for documented zero-adjustment convention; no generator execution');p.add_argument('--sample-limit',type=int,default=20);p.add_argument('--tolerance',type=float,default=1e-6)
 args=p.parse_args();v=Validator(args.db,args.metadata,args.csv_dir,max(1,args.sample_limit),args.tolerance,args.generator_source)
 try: report=v.run()
 except (sqlite3.DatabaseError,OSError) as exc:
  print(f'Validation could not open/read database: {exc}');raise SystemExit(2)
 Path(args.output).write_text(json.dumps(report,indent=2,default=str,allow_nan=False),encoding='utf-8')
 print(f'{report["overall_status"]}: {report["status_counts"]} -> {args.output}')
 raise SystemExit(1 if report['overall_status']=='FAIL' else 3 if report['overall_status']=='INCOMPLETE' else 0)
if __name__=='__main__': main()
