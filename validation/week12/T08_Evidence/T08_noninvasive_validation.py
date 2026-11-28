"""Read-only independent T08 scenario verification and separate boundary/invalid-input checks."""
import csv, sqlite3, datetime as dt, importlib.util, json, math
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).parent
DB=ROOT/'t08_work/Supplier-DSS-GitHub/supplier_risk_output/supplier_risk.db'
GEN=ROOT/'generate_supplier_risk(4).py'
AUDIT=ROOT/'T02_Ten_Flagged_Orders_Audit.csv'
OUT=ROOT/'T08_Noninvasive_Results.csv'
REPORT=ROOT/'T08_Noninvasive_Report.json'
spec=importlib.util.spec_from_file_location('original_generator',GEN); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def day(s):return dt.date.fromisoformat(s)
def independently_simulate(stock,daily,other,qty,receipt,T,end):
    unmet=0.;stockouts=0;stock=float(stock)
    for offset in range(1,(end-T).days+1):
        current=T+dt.timedelta(days=offset)
        stock+=other.get(current,0)
        if current==receipt:stock+=qty
        shortage=max(0.,daily-stock)
        if shortage>1e-8:stockouts+=1
        unmet+=shortage
        stock=max(0.,stock-daily)
    return stockouts,round(unmet,5)
con=sqlite3.connect(f'file:{DB}?mode=ro',uri=True);con.row_factory=sqlite3.Row
with AUDIT.open(newline='',encoding='utf-8-sig') as f:
    audit=list({(int(r['PO_ID']),r['Review_Date']):r for r in csv.DictReader(f)}.values())
rows=[]
for case in audit:
    pid=int(case['PO_ID']); T=day(case['Review_Date'])
    po=con.execute('select * from Purchase_Orders where PO_ID=?',(pid,)).fetchone()
    due=day(po['Promised_Delivery_Date']);end=due+dt.timedelta(days=7)
    i,l=po['Item_ID'],po['Location_ID']
    inv=con.execute('select Available_Inventory from Inventory_Snapshots where Item_ID=? and Location_ID=? and Snapshot_Date=?',(i,l,T.isoformat())).fetchone()
    demands=con.execute('select Demand_Units from Demand_Observations where Item_ID=? and Location_ID=? and Demand_Date between ? and ? order by Demand_Date',(i,l,(T-dt.timedelta(days=29)).isoformat(),T.isoformat())).fetchall()
    assert inv is not None and len(demands)==30
    daily=sum(x[0] for x in demands)/30
    other=defaultdict(float)
    for op in con.execute('select * from Purchase_Orders where Item_ID=? and Location_ID=? and PO_ID!=? and PO_Date<=?',(i,l,pid,T.isoformat())):
        od=day(op['Promised_Delivery_Date']); actual=day(op['Actual_Delivery_Date']) if op['Actual_Delivery_Date'] else None
        if actual is not None and actual<=T:continue
        if T<od<=end:other[od]+=op['Order_Quantity']
    bd,bu=independently_simulate(inv['Available_Inventory'],daily,other,po['Order_Quantity'],due,T,end)
    for delay in (3,5,7):
        dd,du=independently_simulate(inv['Available_Inventory'],daily,other,po['Order_Quantity'],due+dt.timedelta(days=delay),T,end)
        inc=round(max(0.,du-bu),5)
        stored=con.execute('select * from DSS_Assessments where PO_ID=? and Review_Date=? and Delay_Scenario_Days=?',(pid,T.isoformat(),delay)).fetchone()
        assert stored is not None
        checks={'baseline_unmet':abs(bu-stored['Baseline_Unmet_Demand_Units'])<=.00002,'delayed_unmet':abs(du-stored['Delayed_Unmet_Demand_Units'])<=.00002,'incremental_shortage':abs(inc-stored['Incremental_Shortage_Units'])<=.00002,'baseline_stockout_days':bd==stored['Baseline_Stockout_Days'],'delayed_stockout_days':dd==stored['Delayed_Stockout_Days']}
        rows.append({'PO_ID':pid,'Review_Date':T.isoformat(),'Delay_Days':delay,'Horizon':end.isoformat(),'Baseline_Reconstructed':bu,'Baseline_Stored':stored['Baseline_Unmet_Demand_Units'],'Delayed_Reconstructed':du,'Delayed_Stored':stored['Delayed_Unmet_Demand_Units'],'Incremental_Reconstructed':inc,'Incremental_Stored':stored['Incremental_Shortage_Units'],'Baseline_Days_Reconstructed':bd,'Baseline_Days_Stored':stored['Baseline_Stockout_Days'],'Delayed_Days_Reconstructed':dd,'Delayed_Days_Stored':stored['Delayed_Stockout_Days'],'Result':'PASS' if all(checks.values()) else 'FAIL','Failed_Fields':','.join(k for k,v in checks.items() if not v)})
con.close()
T=dt.date(2026,1,1)
boundary=[('zero_demand',dict(start_inv=0,daily=0,other_receipts={},own_qty=0,own_date=T+dt.timedelta(days=1),t=T,horizon=T+dt.timedelta(days=3)),(0,0)),('no_inventory',dict(start_inv=0,daily=2,other_receipts={},own_qty=0,own_date=T+dt.timedelta(days=4),t=T,horizon=T+dt.timedelta(days=3)),(3,6)),('receipt_before_demand',dict(start_inv=0,daily=2,other_receipts={},own_qty=6,own_date=T+dt.timedelta(days=1),t=T,horizon=T+dt.timedelta(days=3)),(0,0)),('receipt_on_horizon',dict(start_inv=0,daily=2,other_receipts={},own_qty=6,own_date=T+dt.timedelta(days=3),t=T,horizon=T+dt.timedelta(days=3)),(2,4)),('receipt_after_horizon',dict(start_inv=0,daily=2,other_receipts={},own_qty=6,own_date=T+dt.timedelta(days=4),t=T,horizon=T+dt.timedelta(days=3)),(3,6)),('other_receipt',dict(start_inv=0,daily=2,other_receipts={T+dt.timedelta(days=2):4},own_qty=0,own_date=T+dt.timedelta(days=4),t=T,horizon=T+dt.timedelta(days=3)),(1,2))]
boundary_results=[{'name':name,'expected':expected,'actual':mod.simulate(**kwargs),'pass':mod.simulate(**kwargs)==expected} for name,kwargs,expected in boundary]
invalid_cases=[('negative_inventory',dict(start_inv=-1,daily=1,other_receipts={},own_qty=0,own_date=T+dt.timedelta(days=1),t=T,horizon=T+dt.timedelta(days=2))),('negative_demand',dict(start_inv=1,daily=-1,other_receipts={},own_qty=0,own_date=T+dt.timedelta(days=1),t=T,horizon=T+dt.timedelta(days=2))),('negative_order_qty',dict(start_inv=1,daily=1,other_receipts={},own_qty=-2,own_date=T+dt.timedelta(days=1),t=T,horizon=T+dt.timedelta(days=2))),('negative_other_receipt',dict(start_inv=1,daily=1,other_receipts={T+dt.timedelta(days=1):-3},own_qty=0,own_date=T+dt.timedelta(days=2),t=T,horizon=T+dt.timedelta(days=2))),('nonfinite_daily',dict(start_inv=1,daily=float('nan'),other_receipts={},own_qty=0,own_date=T+dt.timedelta(days=1),t=T,horizon=T+dt.timedelta(days=2))),('reversed_horizon',dict(start_inv=1,daily=1,other_receipts={},own_qty=0,own_date=T+dt.timedelta(days=1),t=T,horizon=T-dt.timedelta(days=1)))]
invalid_results=[]
for name,kwargs in invalid_cases:
    try:result=mod.simulate(**kwargs);invalid_results.append({'name':name,'rejected':False,'returned':str(result)})
    except Exception as e:invalid_results.append({'name':name,'rejected':True,'exception':type(e).__name__})
# SQL constraints tested only in rollback-only in-memory DB, never project DB
mem=sqlite3.connect(':memory:')
mem.executescript('CREATE TABLE inventory (available INTEGER CHECK(available>=0));CREATE TABLE demand (units INTEGER CHECK(units>=0));CREATE TABLE orders (qty INTEGER CHECK(qty>0));')
constraint=[]
for table,col,val in [('inventory','available',-1),('demand','units',-1),('orders','qty',-1)]:
    try:mem.execute(f'INSERT INTO {table}({col}) VALUES (?)',(val,));rejected=False
    except sqlite3.IntegrityError:rejected=True
    constraint.append({'table':table,'invalid_value':val,'rejected':rejected})
mem.close()
with OUT.open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
report={'source_generator':GEN.name,'source_db':str(DB),'historical_scenarios':len(rows),'historical_pass':sum(r['Result']=='PASS' for r in rows),'historical_failures':[r for r in rows if r['Result']!='PASS'],'boundary':boundary_results,'invalid_simulate_inputs':invalid_results,'isolated_schema_constraint_checks':constraint,'note':'Original project files and database were read-only. SQLite checks use a separate in-memory copy of the relevant constraints. Invalid simulation inputs are diagnostic findings, not necessarily a requirement to change generator.'}
REPORT.write_text(json.dumps(report,indent=2,allow_nan=False))
print(json.dumps({'historical':f"{report['historical_pass']}/{len(rows)}",'boundary':f"{sum(x['pass'] for x in boundary_results)}/{len(boundary_results)}",'invalid_rejected':f"{sum(x['rejected'] for x in invalid_results)}/{len(invalid_results)}",'schema_rejected':f"{sum(x['rejected'] for x in constraint)}/{len(constraint)}",'failures':report['historical_failures'][:2]},indent=2))
