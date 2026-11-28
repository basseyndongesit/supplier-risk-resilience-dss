#!/usr/bin/env python3
"""Synthetic Supplier Risk DSS generator. Approved specification v1.1; no real HCA data."""
import argparse, csv, datetime as dt, hashlib, json, math, random, sqlite3, statistics, sys, time
from collections import defaultdict, Counter
from pathlib import Path
from calendar import monthrange

VERSION='1.0.0'
SCENARIOS=(3,5,7)
TABLES=['Suppliers','Items','Locations','Purchase_Orders','Inventory_Snapshots','Demand_Observations','DSS_Assessments','Decision_Records']

def month_back(d, months):
    y=d.year; m=d.month-months
    y+=(m-1)//12; m=(m-1)%12+1
    return dt.date(y,m,min(d.day,monthrange(y,m)[1]))

def dates(start,end):
    for n in range((end-start).days+1): yield start+dt.timedelta(days=n)

def screening(criticality, baseline, increments):
    """Three-valued, independently testable MR-01/MR-02 screening."""
    valid=[(d,v) for d,v in increments.items() if v is not None and math.isfinite(v) and v>=0]
    m1=[(d,v) for d,v in valid if v>1e-9]
    m2=criticality=='High' and baseline is not None and math.isfinite(baseline) and baseline>1e-9
    if m1 or m2:
        reasons=[]
        if m1: reasons.append('MR-01: '+', '.join(f'{d}d incremental unmet={v:.2f}' for d,v in m1))
        if m2: reasons.append(f'MR-02: High criticality; baseline unmet={baseline:.2f}')
        return 1, '; '.join(reasons)
    if criticality not in ('Low','Medium','High') or baseline is None or not math.isfinite(baseline) or baseline<0 or len(valid)!=3:
        return None,None
    return 0,'No MR-01/MR-02 trigger (all evidence evaluated)'

def screening_tests():
    cases=[('MR01',('Low',0,{3:0,5:2,7:3}),1),('MR02',('High',4,{3:0,5:0,7:0}),1),('both',('High',3,{3:1,5:2,7:3}),1),('neither',('Low',0,{3:0,5:0,7:0}),0),('missing',('Low',0,{3:0,5:None,7:0}),None),('positive despite missing',('Low',0,{3:1,5:None,7:None}),1),('invalid baseline',('High',None,{3:0,5:0,7:0}),None),('invalid scenario',('Low',0,{3:0,5:-1,7:0}),None)]
    return {name:screening(*args)[0]==expected for name,args,expected in cases}

def simulate(start_inv, daily, other_receipts, own_qty, own_date, t, horizon):
    stock=float(start_inv); unmet=0.; days=0
    for n in range(1,(horizon-t).days+1):
        day=t+dt.timedelta(days=n)
        stock+=other_receipts.get(day,0)
        if day==own_date: stock+=own_qty
        short=max(0.,daily-stock)
        if short>1e-8: days+=1
        unmet+=short; stock=max(0.,stock-daily)
    return days,round(unmet,5)

def build(args):
    t0=time.time(); rng=random.Random(args.seed); np=None
    try:
        import numpy as numpy
        np=numpy.random.default_rng(args.seed)
    except ImportError:
        raise RuntimeError('numpy is required (pip install numpy)')
    asof=dt.date.fromisoformat(args.as_of_date); start=month_back(asof,args.history_months)
    days=list(dates(start,asof)); n_days=len(days); dayindex={d:i for i,d in enumerate(days)}
    out=Path(args.output_dir); out.mkdir(parents=True,exist_ok=True); db=out/'supplier_risk.db'
    if db.exists(): db.unlink()
    con=sqlite3.connect(db); con.execute('PRAGMA foreign_keys=ON'); con.execute('PRAGMA journal_mode=OFF'); con.execute('PRAGMA synchronous=OFF'); con.execute('PRAGMA cache_size=-64000')
    con.executescript('''
CREATE TABLE Suppliers (Supplier_ID INTEGER PRIMARY KEY, Supplier_Name TEXT NOT NULL UNIQUE, Supplier_Type TEXT NOT NULL, Active_Flag INTEGER NOT NULL CHECK(Active_Flag IN (0,1)));
CREATE TABLE Items (Item_ID INTEGER PRIMARY KEY, Item_Name TEXT NOT NULL UNIQUE, Item_Category TEXT NOT NULL, Unit_of_Measure TEXT NOT NULL, Item_Criticality TEXT NOT NULL CHECK(Item_Criticality IN ('Low','Medium','High')), Patient_Care_Operational_Consequence TEXT NOT NULL, Suitable_Alternative_Available INTEGER NOT NULL CHECK(Suitable_Alternative_Available IN (0,1)), Time_To_Replace_Days INTEGER NOT NULL CHECK(Time_To_Replace_Days>=0));
CREATE TABLE Locations (Location_ID INTEGER PRIMARY KEY, Location_Name TEXT NOT NULL UNIQUE, Location_Type TEXT NOT NULL);
CREATE TABLE Purchase_Orders (PO_ID INTEGER PRIMARY KEY, Supplier_ID INTEGER NOT NULL REFERENCES Suppliers, Item_ID INTEGER NOT NULL REFERENCES Items, Location_ID INTEGER NOT NULL REFERENCES Locations, PO_Date TEXT NOT NULL, Promised_Delivery_Date TEXT NOT NULL, Actual_Delivery_Date TEXT, Order_Quantity INTEGER NOT NULL CHECK(Order_Quantity>0), Normal_Unit_Cost REAL NOT NULL CHECK(Normal_Unit_Cost>0), Emergency_Unit_Cost REAL NOT NULL CHECK(Emergency_Unit_Cost>=Normal_Unit_Cost), PO_Status TEXT NOT NULL CHECK(PO_Status IN ('Delivered','Open')), CHECK(Promised_Delivery_Date>=PO_Date), CHECK(Actual_Delivery_Date IS NULL OR Actual_Delivery_Date>=PO_Date), CHECK((PO_Status='Open' AND Actual_Delivery_Date IS NULL) OR (PO_Status='Delivered' AND Actual_Delivery_Date IS NOT NULL)));
CREATE TABLE Inventory_Snapshots (Inventory_Snapshot_ID INTEGER PRIMARY KEY, Item_ID INTEGER NOT NULL REFERENCES Items, Location_ID INTEGER NOT NULL REFERENCES Locations, Snapshot_Date TEXT NOT NULL, Available_Inventory INTEGER NOT NULL CHECK(Available_Inventory>=0), Safety_Stock_Level INTEGER NOT NULL CHECK(Safety_Stock_Level>=0), UNIQUE(Item_ID,Location_ID,Snapshot_Date));
CREATE TABLE Demand_Observations (Demand_ID INTEGER PRIMARY KEY, Item_ID INTEGER NOT NULL REFERENCES Items, Location_ID INTEGER NOT NULL REFERENCES Locations, Demand_Date TEXT NOT NULL, Demand_Units INTEGER NOT NULL CHECK(Demand_Units>=0), UNIQUE(Item_ID,Location_ID,Demand_Date));
CREATE TABLE DSS_Assessments (Assessment_ID INTEGER PRIMARY KEY, PO_ID INTEGER NOT NULL REFERENCES Purchase_Orders, Review_Date TEXT NOT NULL, Predicted_Late_Probability REAL CHECK(Predicted_Late_Probability BETWEEN 0 AND 1), Delay_Scenario_Days INTEGER NOT NULL CHECK(Delay_Scenario_Days IN (3,5,7)), Projected_Stockout_Days INTEGER NOT NULL CHECK(Projected_Stockout_Days>=0), Baseline_Stockout_Days INTEGER NOT NULL CHECK(Baseline_Stockout_Days>=0), Delayed_Stockout_Days INTEGER NOT NULL CHECK(Delayed_Stockout_Days>=0), Incremental_Stockout_Days INTEGER NOT NULL CHECK(Incremental_Stockout_Days>=0), Baseline_Unmet_Demand_Units REAL NOT NULL CHECK(Baseline_Unmet_Demand_Units>=0), Delayed_Unmet_Demand_Units REAL NOT NULL CHECK(Delayed_Unmet_Demand_Units>=0), Incremental_Shortage_Units REAL NOT NULL CHECK(Incremental_Shortage_Units>=0), Estimated_Emergency_Procurement_Cost REAL NOT NULL CHECK(Estimated_Emergency_Procurement_Cost>=0), Criticality_Class TEXT NOT NULL, Management_Review_Flag INTEGER CHECK(Management_Review_Flag IN (0,1)), Priority_Reason TEXT, Suggested_Mitigations TEXT, Screening_Rule_Version TEXT, Assessment_Type TEXT NOT NULL DEFAULT 'Retrospective synthetic simulation', UNIQUE(PO_ID,Review_Date,Delay_Scenario_Days));
CREATE TABLE Decision_Records (Decision_ID INTEGER PRIMARY KEY, PO_ID INTEGER NOT NULL REFERENCES Purchase_Orders, Review_Date TEXT NOT NULL, Decision_Date TEXT, Selected_Action TEXT, Decision_Rationale TEXT, Follow_Up_Date TEXT, Decision_Owner TEXT, UNIQUE(PO_ID,Review_Date));
''')
    categories=[('Medical Consumables','boxes'),('PPE','cases'),('Surgical Supplies','packs'),('Diagnostic Supplies','kits'),('Pharmacy Supplies','units'),('Facilities Supplies','cases'),('Clinical Equipment Parts','units')]
    crits={}; unitcost={}; suppliers={}; supplier_items={}; demand_params={}; safety={}
    con.executemany('INSERT INTO Suppliers VALUES (?,?,?,?)',[(s,f'Synthetic Supplier {s:03d}',rng.choice(['Manufacturer','Distributor','Specialty Supplier']),1) for s in range(1,args.suppliers+1)])
    items=[]
    for i in range(1,args.items+1):
        category,uom=categories[(i-1)%len(categories)]; critical=rng.choices(['Low','Medium','High'],[.3,.45,.25])[0]; crits[i]=critical
        consequence={'High':'Potential disruption to time-sensitive patient care','Medium':'Workflow interruption and possible care delays','Low':'Operational inconvenience with available workarounds'}[critical]
        alt=int(rng.random()<({'High':.35,'Medium':.65,'Low':.8}[critical])); replace=rng.randint(2,30) if alt else rng.randint(10,60)
        items.append((i,f'Synthetic {category} Item {i:03d}',category,uom,critical,consequence,alt,replace))
        unitcost[i]=round(math.exp(rng.uniform(math.log(2),math.log(180))),2)
        eligible=rng.sample(range(1,args.suppliers+1),k=rng.randint(1,min(4,args.suppliers)))
        supplier_items[i]=eligible
    con.executemany('INSERT INTO Items VALUES (?,?,?,?,?,?,?,?)',items)
    con.executemany('INSERT INTO Locations VALUES (?,?,?)',[(l,f'Synthetic Healthcare Location {l:02d}', 'Hospital' if l<=max(1,args.locations//2) else 'Outpatient Facility') for l in range(1,args.locations+1)])
    supplier_profiles={}
    for s in range(1,args.suppliers+1):
        supplier_profiles[s]={'late_base':rng.uniform(.035,.32),'lead':rng.randint(5,20),'disruption_start':rng.randint(40,max(41,n_days-120)),'disruption_length':rng.randint(20,65),'recovery_length':rng.randint(15,50)}
    for i in range(1,args.items+1):
        for l in range(1,args.locations+1):
            base=max(.12, rng.lognormvariate(1.3,1.0)*rng.uniform(.6,1.7)); demand_params[i,l]=(base,rng.uniform(-.2,.2),rng.uniform(0,6.28)); safety[i,l]=max(1,int(base*rng.uniform(5,17)))
    # Purchase orders: generated in advance so inventory can credit realized historical receipts.
    po=[]; po_id=0; receipt_map=defaultdict(list); po_by_key=defaultdict(list)
    for i in range(1,args.items+1):
        for l in range(1,args.locations+1):
            base=demand_params[i,l][0]; cursor=start+dt.timedelta(days=rng.randint(0,20))
            while cursor<=asof:
                s=rng.choice(supplier_items[i]); profile=supplier_profiles[s]; lead=max(2,int(rng.gauss(profile['lead'],2.5)))
                promised=cursor+dt.timedelta(days=lead); idx=(cursor-start).days
                disruption=profile['disruption_start']<=idx<profile['disruption_start']+profile['disruption_length']
                recovery=profile['disruption_start']+profile['disruption_length']<=idx<profile['disruption_start']+profile['disruption_length']+profile['recovery_length']
                late_p=min(.92,profile['late_base']+(.42 if disruption else .16 if recovery else 0))
                lateness=rng.randint(1,14) if rng.random()<late_p else -rng.randint(0,min(2,lead-1))
                actual=max(cursor,promised+dt.timedelta(days=lateness)); status='Delivered' if actual<=asof else 'Open'; actual_db=actual.isoformat() if status=='Delivered' else None
                qty=max(1,int(base*rng.uniform(12,35))); cost=round(unitcost[i]*rng.uniform(.85,1.2),2); premium=rng.uniform(0,.65); emerg=round(cost*(1+premium),2)
                po_id+=1; row=(po_id,s,i,l,cursor.isoformat(),promised.isoformat(),actual_db,qty,cost,emerg,status)
                po.append(row); po_by_key[i,l].append((po_id,cursor,promised,actual if status=='Delivered' else None,qty,s,cost,emerg))
                if status=='Delivered' and actual>=start: receipt_map[i,l,actual].append(qty)
                cursor+=dt.timedelta(days=rng.randint(14,34))
    con.executemany('INSERT INTO Purchase_Orders VALUES (?,?,?,?,?,?,?,?,?,?,?)',po)
    # Each item-location simulated chronologically: actual receipts, fulfilled demand, no negative inventory.
    # A date's snapshot represents end-of-day inventory AFTER that day's receipts and demand.
    # Assessments start from end-of-day T and simulate days T+1 onward.
    inventory_cache={}; demand_cache={}; ins_id=0; dem_id=0
    insert_inv='INSERT INTO Inventory_Snapshots VALUES (?,?,?,?,?,?)'; insert_dem='INSERT INTO Demand_Observations VALUES (?,?,?,?,?)'
    for i in range(1,args.items+1):
        for l in range(1,args.locations+1):
            base,trend,phase=demand_params[i,l]; stock=int(base*rng.uniform(10,28)); inv=[]; dem=[]; invrows=[]; demrows=[]
            for ix,day in enumerate(days):
                weekly=1+.17*math.sin(2*math.pi*(ix%7)/7+phase)
                seasonal=1+.12*math.sin(2*math.pi*ix/365+phase)
                trend_factor=1+trend*ix/max(1,n_days-1)
                rate=max(.02,base*weekly*seasonal*trend_factor)
                val=int(np.poisson(rate)); stock+=sum(receipt_map.get((i,l,day),()))
                stock=max(0,stock-val); inv.append(stock); dem.append(val)
                ins_id+=1; dem_id+=1
                invrows.append((ins_id,i,l,day.isoformat(),stock,safety[i,l])); demrows.append((dem_id,i,l,day.isoformat(),val))
            con.executemany(insert_inv,invrows); con.executemany(insert_dem,demrows)
            inventory_cache[i,l]=inv; demand_cache[i,l]=dem
    con.commit()
    # Review dates: first eligible weekly review starts after 30 finalized daily observations.
    reviews=[start+dt.timedelta(days=29+7*k) for k in range((n_days-30)//7+1)]
    if asof not in reviews: reviews.append(asof)
    reviews.sort()
    assessment_rows=[]; assessment_id=0; flags=Counter(); review_count=0; eval_count=0
    for T in reviews:
        ix=dayindex[T]; assert ix>=29
        eligible=[]
        for row in po:
            pid,s,i,l,pod,prom,actual_db,qty,cost,emerg,status=row
            po_date=dt.date.fromisoformat(pod); due=dt.date.fromisoformat(prom)
            if not(po_date<=T<due<=T+dt.timedelta(days=28)): continue
            if actual_db is not None and dt.date.fromisoformat(actual_db)<=T: continue
            eligible.append(row)
        if not eligible: continue
        review_count+=1
        for row in eligible:
            pid,s,i,l,pod,prom,actual_db,qty,cost,emerg,status=row
            due=dt.date.fromisoformat(prom); daily=sum(demand_cache[i,l][ix-29:ix+1])/30
            stock=inventory_cache[i,l][ix]; horizon=due+dt.timedelta(days=7)
            other=defaultdict(float)
            for other_id,other_pod,other_due,other_actual,other_qty,other_s,other_c,other_e in po_by_key[i,l]:
                if other_id==pid or other_pod>T: continue
                if other_actual is not None and other_actual<=T: continue
                # At T, other open orders are provisionally assumed to arrive on promised dates.
                # Past-due open orders have no future guaranteed receipt: exclude them.
                if other_due>T and other_due<=horizon: other[other_due]+=other_qty
            baseline_days,baseline_unmet=simulate(stock,daily,other,qty,due,T,horizon)
            results=[]; increments={}
            for d in SCENARIOS:
                delay_days,delay_unmet=simulate(stock,daily,other,qty,due+dt.timedelta(days=d),T,horizon)
                inc_units=round(max(0.,delay_unmet-baseline_unmet),5); inc_days=max(0,delay_days-baseline_days)
                increments[d]=inc_units
                results.append((d,delay_days,delay_unmet,inc_units,inc_days))
            flag,reason=screening(crits[i],baseline_unmet,increments)
            flags[str(flag)]+=1; eval_count+=1
            for d,delay_days,delay_unmet,inc_units,inc_days in results:
                assessment_id+=1
                assessment_rows.append((assessment_id,pid,T.isoformat(),None,d,delay_days,baseline_days,delay_days,inc_days,baseline_unmet,delay_unmet,inc_units,round(inc_units*(emerg-cost),2),crits[i],flag,reason,'Contact supplier; consider expediting; review alternate source or redistribution; monitor', '1.0', 'Retrospective synthetic simulation' if T<asof else 'Current synthetic scenario'))
        if len(assessment_rows)>50000:
            con.executemany('INSERT INTO DSS_Assessments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',assessment_rows); assessment_rows=[]
    if assessment_rows: con.executemany('INSERT INTO DSS_Assessments VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',assessment_rows)
    con.executescript('CREATE INDEX ix_po_dates ON Purchase_Orders(Promised_Delivery_Date,PO_Date); CREATE INDEX ix_po_itemloc ON Purchase_Orders(Item_ID,Location_ID); CREATE INDEX ix_assess_review ON DSS_Assessments(Review_Date); CREATE INDEX ix_demand_itemlocdate ON Demand_Observations(Item_ID,Location_ID,Demand_Date); CREATE INDEX ix_inventory_itemlocdate ON Inventory_Snapshots(Item_ID,Location_ID,Snapshot_Date);')
    con.commit()
    # Validation: test screening BEFORE treating generated flags as activated.
    screening_case_results=screening_tests()
    if not all(screening_case_results.values()):
        con.execute('UPDATE DSS_Assessments SET Management_Review_Flag=NULL,Priority_Reason=NULL,Screening_Rule_Version=NULL'); con.commit()
    def scalar(sql): return con.execute(sql).fetchone()[0]
    counts={t:scalar(f'SELECT COUNT(*) FROM {t}') for t in TABLES}
    checks={
        'master_counts':counts['Suppliers']==args.suppliers and counts['Items']==args.items and counts['Locations']==args.locations,
        'daily_full_coverage':counts['Inventory_Snapshots']==counts['Demand_Observations']==args.items*args.locations*n_days,
        'sqlite_foreign_keys_enabled':scalar('PRAGMA foreign_keys')==1,
        'no_foreign_key_violations':len(con.execute('PRAGMA foreign_key_check').fetchall())==0,
        'no_sqlite_integrity_violations':scalar('PRAGMA integrity_check')=='ok',
        'no_invalid_po_dates':scalar("SELECT COUNT(*) FROM Purchase_Orders WHERE PO_Date>Promised_Delivery_Date OR (Actual_Delivery_Date IS NOT NULL AND Actual_Delivery_Date<PO_Date)")==0,
        'no_invalid_open_status':scalar("SELECT COUNT(*) FROM Purchase_Orders WHERE (PO_Status='Open' AND Actual_Delivery_Date IS NOT NULL) OR (PO_Status='Delivered' AND Actual_Delivery_Date IS NULL)")==0,
        'no_negative_daily_values':scalar('SELECT COUNT(*) FROM Demand_Observations WHERE Demand_Units<0')==0 and scalar('SELECT COUNT(*) FROM Inventory_Snapshots WHERE Available_Inventory<0')==0,
        'no_fabricated_probabilities':scalar('SELECT COUNT(*) FROM DSS_Assessments WHERE Predicted_Late_Probability IS NOT NULL')==0,
        'no_fabricated_decisions':counts['Decision_Records']==0,
        'screening_unit_tests':all(screening_case_results.values()),
        'three_scenarios_per_po_review':scalar('SELECT COUNT(*) FROM (SELECT PO_ID,Review_Date,COUNT(*) n FROM DSS_Assessments GROUP BY PO_ID,Review_Date HAVING n!=3)')==0,
        'scenario_alias_consistent':scalar('SELECT COUNT(*) FROM DSS_Assessments WHERE Projected_Stockout_Days!=Delayed_Stockout_Days')==0,
        'no_negative_exposure':scalar('SELECT COUNT(*) FROM DSS_Assessments WHERE Incremental_Shortage_Units<0 OR Estimated_Emergency_Procurement_Cost<0')==0,
        'screening_consistent_across_scenarios':scalar('SELECT COUNT(*) FROM (SELECT PO_ID,Review_Date,COUNT(DISTINCT COALESCE(CAST(Management_Review_Flag AS TEXT),"NULL")) n FROM DSS_Assessments GROUP BY PO_ID,Review_Date HAVING n!=1)')==0,
        'assessment_window_valid':scalar('SELECT COUNT(*) FROM DSS_Assessments a JOIN Purchase_Orders p USING(PO_ID) WHERE p.PO_Date>a.Review_Date OR p.Promised_Delivery_Date<=a.Review_Date OR p.Promised_Delivery_Date>date(a.Review_Date,"+28 days") OR (p.Actual_Delivery_Date IS NOT NULL AND p.Actual_Delivery_Date<=a.Review_Date)')==0,
        'no_incorrect_cost':scalar('SELECT COUNT(*) FROM DSS_Assessments a JOIN Purchase_Orders p USING(PO_ID) WHERE ABS(a.Estimated_Emergency_Procurement_Cost-ROUND(a.Incremental_Shortage_Units*(p.Emergency_Unit_Cost-p.Normal_Unit_Cost),2))>0.011')==0,
    }
    # Independent sampled inventory reconciliation, using end-of-day snapshot and PO actual receipts.
    sample_pairs=rng.sample(list(inventory_cache),min(25,len(inventory_cache))); mismatches=0; sampled=0
    for i,l in sample_pairs:
        inv=inventory_cache[i,l]; dem=demand_cache[i,l]
        for ix in rng.sample(range(1,n_days),min(30,n_days-1)):
            rec=sum(receipt_map.get((i,l,days[ix]),()))
            if inv[ix]!=max(0,inv[ix-1]+rec-dem[ix]): mismatches+=1
            sampled+=1
    checks['sampled_inventory_reconciliation']=mismatches==0
    # sampled scenario recalculation and monotonicity
    sample=con.execute('SELECT a.PO_ID,a.Review_Date,COUNT(*) FROM DSS_Assessments a GROUP BY a.PO_ID,a.Review_Date LIMIT 100').fetchall()
    monotonic_bad=0; scenario_bad=0
    for pid,review,_ in sample:
        rows=con.execute('SELECT Delay_Scenario_Days,Incremental_Shortage_Units,Baseline_Unmet_Demand_Units,Delayed_Unmet_Demand_Units FROM DSS_Assessments WHERE PO_ID=? AND Review_Date=? ORDER BY Delay_Scenario_Days',(pid,review)).fetchall()
        if any(rows[k][1]>rows[k+1][1]+1e-4 for k in (0,1)): monotonic_bad+=1
        if any(abs(r[1]-max(0,r[3]-r[2]))>1e-4 for r in rows): scenario_bad+=1
    checks['sampled_scenario_algebra']=scenario_bad==0
    checks['sampled_delay_monotonicity']=monotonic_bad==0
    # CSV export authoritative from database.
    csvcounts={}
    for tab in TABLES:
        cur=con.execute(f'SELECT * FROM {tab}'); fields=[c[0] for c in cur.description]
        filename=''.join('_'+c.lower() if c.isupper() else c for c in tab).lstrip('_').lower()+'.csv'
        # canonical snake case for CamelCase table names
        import re
        filename={'Suppliers':'suppliers.csv','Items':'items.csv','Locations':'locations.csv','Purchase_Orders':'purchase_orders.csv','Inventory_Snapshots':'inventory_snapshots.csv','Demand_Observations':'demand_observations.csv','DSS_Assessments':'dss_assessments.csv','Decision_Records':'decision_records.csv'}[tab]
        with (out/filename).open('w',newline='',encoding='utf-8') as f:
            writer=csv.writer(f); writer.writerow(fields); n=0
            while True:
                batch=cur.fetchmany(10000)
                if not batch: break
                writer.writerows(batch); n+=len(batch)
        csvcounts[tab]=n
    checks['csv_row_counts_match_sqlite']=csvcounts==counts
    late=con.execute("SELECT Supplier_ID,COUNT(*),SUM(CASE WHEN Actual_Delivery_Date>Promised_Delivery_Date THEN 1 ELSE 0 END) FROM Purchase_Orders WHERE PO_Status='Delivered' GROUP BY Supplier_ID").fetchall()
    late_rates=[x[2]/x[1] for x in late if x[1]>=5]
    stats={'delivered_po_count':scalar("SELECT COUNT(*) FROM Purchase_Orders WHERE PO_Status='Delivered'"),'open_po_count':scalar("SELECT COUNT(*) FROM Purchase_Orders WHERE PO_Status='Open'"),'historical_review_dates':len(reviews),'review_dates_with_eligible_pos':review_count,'assessed_po_review_pairs':eval_count,'screening_flags_per_po_review':dict(flags),'suppliers_with_5plus_deliveries':len(late_rates),'supplier_late_rate_min':round(min(late_rates),4) if late_rates else None,'supplier_late_rate_max':round(max(late_rates),4) if late_rates else None,'zero_demand_observations':scalar('SELECT COUNT(*) FROM Demand_Observations WHERE Demand_Units=0'),'zero_inventory_observations':scalar('SELECT COUNT(*) FROM Inventory_Snapshots WHERE Available_Inventory=0'),'sampled_inventory_transitions':sampled,'sampled_inventory_mismatches':mismatches,'sampled_scenario_monotonicity_violations':monotonic_bad}
    metadata={'synthetic_data_only':True,'not_HCA_operational_data':True,'generator_version':VERSION,'specification_version':'1.1','screening_rule_version':'1.0' if all(screening_case_results.values()) else None,'screening_activation_tests':screening_case_results,'configuration':vars(args),'historical_start_inclusive':start.isoformat(),'historical_end_inclusive':asof.isoformat(),'historical_calendar_days':n_days,'review_convention':'First review at historical start +29 days, then every 7 days; final as_of_date included. End-of-day demand/inventory known at T.','inventory_convention':'Daily snapshot after receipts then fulfilled demand; receipts before consumption.','scenario_convention':'From end of review date through 7 days after assessed PO promised date, inclusive of end date; other known open POs assumed on-time if not already overdue; assessed PO timing changes only.','missing_value_convention':'SQL NULL exported as blank CSV, never interpreted as zero.','cost_convention':'Emergency prices synthetic; additional emergency cost = incremental unmet units * nonnegative premium.','model_convention':'No trained model inference; predicted probability remains NULL.','decision_convention':'No fabricated human decisions; Decision_Records empty.','dependencies':{'python':sys.version.split()[0],'numpy':np.__version__ if hasattr(np,'__version__') else __import__('numpy').__version__,'sqlite':sqlite3.sqlite_version},'supplier_latent_profiles':supplier_profiles,'supplier_item_relationships':supplier_items,'notes':['Supplier-item mapping and supplier latent profiles are generator metadata, not source-schema tables.','Validation against synthetic rules does not establish real-world fidelity or representativeness of HCA Healthcare.']}
    report={'status':'PASS' if all(checks.values()) else 'FAIL','checks':checks,'table_counts':counts,'csv_counts':csvcounts,'statistics':stats,'screening_tests':screening_case_results,'runtime_seconds':round(time.time()-t0,2),'limitations':['No real healthcare operational records were used.','Statistical plausibility is not external validation.','Supplier, demand, price, and receipt distributions are synthetic assumptions.','No trained model probabilities or human decisions are generated.']}
    (out/'generation_metadata.json').write_text(json.dumps(metadata,indent=2,default=str),encoding='utf-8')
    (out/'validation_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    con.close()
    print(json.dumps({'output_dir':str(out),'status':report['status'],'counts':counts,'checks_failed':[k for k,v in checks.items() if not v],'runtime_seconds':report['runtime_seconds']},indent=2))
    if report['status']!='PASS': sys.exit(2)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--suppliers',type=int,default=100)
    p.add_argument('--items',type=int,default=200)
    p.add_argument('--locations',type=int,default=5)
    p.add_argument('--history-months',type=int,default=24)
    p.add_argument('--as-of-date',default='2026-10-09')
    p.add_argument('--seed',type=int,default=84735)
    p.add_argument('--output-dir',default='supplier_risk_output')
    a=p.parse_args()
    if min(a.suppliers,a.items,a.locations,a.history_months)<1: p.error('All counts and history months must be positive.')
    build(a)
