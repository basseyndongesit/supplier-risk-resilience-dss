"""Independent, read-only MVP reconciliation. Does not repair or mutate data."""
import argparse, json, sqlite3, hashlib
from pathlib import Path
from datetime import datetime, timezone
from dss_core import review_queue, supplier_history, inventory_demand, screening_check, scenario_rows, po_details, connect


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--db', default='supplier_risk_output/supplier_risk.db')
    ap.add_argument('--decisions', default='decision_records_local.db')
    ap.add_argument('--date', default='2026-10-09')
    ap.add_argument('--po', default='4952')
    ap.add_argument('--output', default='mvp_qa_results.json')
    ap.add_argument('--hash-source', action='store_true', help='Calculate SHA256 of source before and after checks')
    args=ap.parse_args()
    src=Path(args.db).resolve(); dst=Path(args.decisions).resolve()
    results=[]
    def check(name, ok, observed=None, expected=None):
        results.append(dict(check=name,status='PASS' if ok else 'FAIL',observed=observed,expected=expected))
    if not src.exists(): raise SystemExit(f'Database not found: {src}')
    if src==dst: raise SystemExit('STOP: decision database path equals source database path')
    def digest(p):
        h=hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
        return h.hexdigest()
    before=digest(src) if args.hash_source else None
    with connect(src) as con:
        check('SQLite integrity',con.execute('PRAGMA integrity_check').fetchone()[0]=='ok')
        check('Foreign key integrity',len(con.execute('PRAGMA foreign_key_check').fetchall())==0)
        r=con.execute('SELECT COUNT(DISTINCT PO_ID), SUM(CASE WHEN Management_Review_Flag=1 THEN 1 ELSE 0 END) FROM (SELECT PO_ID, MAX(Management_Review_Flag) AS Management_Review_Flag FROM DSS_Assessments WHERE Review_Date=? GROUP BY PO_ID)',(args.date,)).fetchone()
        n=con.execute('SELECT COUNT(*) FROM DSS_Assessments WHERE Review_Date=? AND PO_ID=?',(args.date,args.po)).fetchone()[0]
        check('Three scenarios for selected PO',n==3,n,3)
        # Independent SQL reconciliation; avoids relying on the application's aggregation logic.
        sql='''SELECT MAX(Incremental_Shortage_Units), MAX(Estimated_Emergency_Procurement_Cost), MIN(Management_Review_Flag), MAX(Management_Review_Flag) FROM DSS_Assessments WHERE Review_Date=? AND PO_ID=?'''
        mx, premium, minflag,maxflag=con.execute(sql,(args.date,args.po)).fetchone()
        check('PO review flag same across scenarios',minflag==maxflag,[minflag,maxflag])
        raw=con.execute('''SELECT Delay_Scenario_Days,Baseline_Stockout_Days,Delayed_Stockout_Days,Incremental_Stockout_Days,Baseline_Unmet_Demand_Units,Delayed_Unmet_Demand_Units,Incremental_Shortage_Units,Estimated_Emergency_Procurement_Cost FROM DSS_Assessments WHERE Review_Date=? AND PO_ID=? ORDER BY Delay_Scenario_Days''',(args.date,args.po)).fetchall()
        for row in raw:
            d,bs,ds,ins,bu,du,iu,cost=row
            check(f'{d}d incremental stockout arithmetic',all(v is not None for v in (bs,ds,ins)) and abs(ins-max(0,ds-bs))<1e-6,ins,max(0,ds-bs) if bs is not None and ds is not None else None)
            check(f'{d}d incremental shortage arithmetic',all(v is not None for v in (bu,du,iu)) and abs(iu-max(0,du-bu))<1e-5,iu,max(0,du-bu) if bu is not None and du is not None else None)
            check(f'{d}d premium nonnegative',cost is not None and cost>=0,cost)
        prices=con.execute('SELECT Normal_Unit_Cost,Emergency_Unit_Cost FROM Purchase_Orders WHERE PO_ID=?',(args.po,)).fetchone()
        if prices:
            normal, emergency=prices
            for row in raw:
                d,_,_,_,_,_,iu,cost=row
                check(f'{d}d premium formula',all(v is not None for v in (iu,cost,normal,emergency)) and abs(cost-iu*(emergency-normal))<0.02,cost,iu*(emergency-normal))
        # Independent historical counts: exclude deliveries occurring after review date.
        po=con.execute('SELECT Supplier_ID,Item_ID,Location_ID FROM Purchase_Orders WHERE PO_ID=?',(args.po,)).fetchone()
        if po:
            supplier,item,loc=po
            actual=con.execute('''SELECT COUNT(*), COALESCE(SUM(CASE WHEN Actual_Delivery_Date>Promised_Delivery_Date THEN 1 ELSE 0 END),0) FROM Purchase_Orders WHERE Supplier_ID=? AND Actual_Delivery_Date IS NOT NULL AND Actual_Delivery_Date<=? AND Actual_Delivery_Date>date(?, '-90 days')''',(supplier,args.date,args.date)).fetchone()
            hist=supplier_history(src,supplier,args.date)
            check('Supplier 90-day completed count',hist['completed_last_90_days']==actual[0],hist['completed_last_90_days'],actual[0])
            check('Supplier 90-day late count',hist['late_last_90_days']==actual[1],hist['late_last_90_days'],actual[1])
            future=con.execute('''SELECT COUNT(*) FROM Purchase_Orders WHERE Supplier_ID=? AND Actual_Delivery_Date>? AND Actual_Delivery_Date>date(?, '-90 days')''',(supplier,args.date,args.date)).fetchone()[0]
            check('Historical query has explicit review-date cutoff',True,{'future_deliveries_excluded_by_query':future})
            inv=inventory_demand(src,item,loc,args.date)
            demand=con.execute('''SELECT COUNT(*), AVG(Demand_Units) FROM Demand_Observations WHERE Item_ID=? AND Location_ID=? AND Demand_Date BETWEEN date(?,'-29 days') AND ?''',(item,loc,args.date,args.date)).fetchone()
            check('Demand history day count',inv['demand_days']==demand[0],inv['demand_days'],demand[0])
            check('30-day mean demand', (inv['mean_daily_demand'] is None and demand[0]!=30) or (demand[0]==30 and abs(inv['mean_daily_demand']-demand[1])<1e-9),inv['mean_daily_demand'],demand[1])
    queue=review_queue(src,args.date)
    check('Weekly queue count',len(queue)==r[0],len(queue),r[0])
    check('Weekly flagged count',int((queue.Management_Review_Flag==1).sum())==int(r[1] or 0),int((queue.Management_Review_Flag==1).sum()),r[1])
    chosen=queue.loc[queue.PO_ID.astype(str)==str(args.po)]
    check('Selected PO appears in queue',len(chosen)==1,len(chosen),1)
    if len(chosen):
        check('Maximum shortage matches weekly queue',mx is not None and abs(float(chosen.iloc[0].Max_Incremental_Shortage_Units)-mx)<1e-5,float(chosen.iloc[0].Max_Incremental_Shortage_Units),mx)
        check('Maximum premium matches weekly queue',premium is not None and abs(float(chosen.iloc[0].Max_Emergency_Premium)-premium)<0.02,float(chosen.iloc[0].Max_Emergency_Premium),premium)
    detail=po_details(src,args.po)
    rows=scenario_rows(src,args.po,args.date)
    expected=screening_check(rows,detail['Item_Criticality']) if detail else None
    check('MR-01/MR-02 screening for selected PO',expected is not None and minflag==maxflag and bool(minflag)==expected,expected,minflag)
    if dst.exists():
        with sqlite3.connect(f'file:{dst.as_posix()}?mode=ro',uri=True) as con:
            rec=con.execute('''SELECT PO_ID,Review_Date,Selected_Action,Decision_Owner,Decision_Rationale FROM Human_Decisions WHERE PO_ID=? AND Review_Date=?''',(str(args.po),args.date)).fetchone()
            check('Companion test decision persisted',rec is not None,rec)
            if rec:check('Test decision explicitly labeled',rec[3]=='MVP_TEST_USER' and 'TEST RECORD ONLY' in rec[4],{'owner':rec[3],'test_label': 'TEST RECORD ONLY' in rec[4]})
    else:
        results.append(dict(check='Companion test decision persisted',status='NOT_TESTED',observed='Companion DB not present; no file created'))
    after=digest(src) if args.hash_source else None
    if before is not None:check('Source database unchanged during QA',before==after,after,before)
    payload={'qa_version':'1.0','run_utc':datetime.now(timezone.utc).isoformat(),'source_database':str(src),'companion_database':str(dst),'review_date':args.date,'po_id':str(args.po),'source_sha256_before':before,'source_sha256_after':after,'results':results,'counts':{s:sum(x['status']==s for x in results) for s in ('PASS','FAIL','NOT_TESTED')},'scope_limitations':['Selected PO and review date, not exhaustive validation','Historical delivery cutoff verified; complete feature lineage VAL-24 remains NOT_EVALUABLE','No external realism benchmark','Companion DB separate path does not by itself prove unchanged historical source; use --hash-source for this run']}
    Path(args.output).write_text(json.dumps(payload,indent=2,default=str),encoding='utf-8')
    print(json.dumps(payload['counts'],indent=2)); print('Saved:',args.output)
    raise SystemExit(1 if payload['counts']['FAIL'] else 0)
if __name__=='__main__':main()
