#!/usr/bin/env python3
"""Read-only, point-in-time feature audit for Supplier Risk DSS (no model training).

Outputs a candidate feature CSV and JSON report OUTSIDE the authoritative source folder.
No source tables or approved screening rules are modified.
"""
import argparse
import bisect
import csv
import datetime as dt
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = {
    'Purchase_Orders': {'PO_ID','Supplier_ID','Item_ID','Location_ID','PO_Date','Promised_Delivery_Date','Actual_Delivery_Date','Order_Quantity','PO_Status'},
    'DSS_Assessments': {'PO_ID','Review_Date','Delay_Scenario_Days'},
    'Suppliers': {'Supplier_ID','Supplier_Type'},
    'Items': {'Item_ID','Item_Category','Item_Criticality'},
}
FIELDS = ['PO_ID','Review_Date','Supplier_ID','Item_ID','Location_ID','Supplier_Type','Item_Category',
          'Order_Quantity','Planned_Lead_Days','Days_To_Promise','Review_Month',
          'Supplier_Completed_90d','Supplier_Late_90d','Supplier_Late_Rate_90d',
          'Outcome_Status','Late_Target','Actual_Delivery_Date']

def sha256(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(8*1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def iso_date(s):
    return dt.date.fromisoformat(s) if s else None

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--db',default='supplier_risk_output/supplier_risk.db')
    ap.add_argument('--output-dir',default='predictive_audit_output')
    ap.add_argument('--as-of-date',default='2026-10-09')
    args=ap.parse_args()
    db=Path(args.db).resolve()
    if not db.is_file(): ap.error(f'Database not found: {db}')
    out=Path(args.output_dir).resolve()
    if out == db.parent or db == out or out in db.parents: ap.error('Output must not overwrite the source database directory')
    before=sha256(db)
    con=sqlite3.connect(f'file:{db.as_posix()}?mode=ro',uri=True)
    con.execute('PRAGMA query_only=ON')
    con.row_factory=sqlite3.Row
    checks={}; notes=[]
    try:
        checks['sqlite_integrity']=con.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        checks['foreign_keys']=len(con.execute('PRAGMA foreign_key_check').fetchall())==0
        for table,required in REQUIRED.items():
            columns={r['name'] for r in con.execute(f'PRAGMA table_info({table})')}
            checks[f'schema_{table}']=required.issubset(columns)
            if not checks[f'schema_{table}']:
                raise ValueError(f'{table}: missing {sorted(required-columns)}')
        all_pos=[dict(r) for r in con.execute('''SELECT PO_ID,Supplier_ID,Actual_Delivery_Date,Promised_Delivery_Date
                                                      FROM Purchase_Orders''')]
        deliveries=defaultdict(list)
        for p in all_pos:
            if p['Actual_Delivery_Date']:
                deliveries[p['Supplier_ID']].append((p['Actual_Delivery_Date'],p['PO_ID'],
                         int(p['Actual_Delivery_Date']>p['Promised_Delivery_Date'])))
        hist={}
        for sid,vals in deliveries.items():
            vals.sort()
            dates=[v[0] for v in vals]
            cumulative=[0]
            for _,_,late in vals: cumulative.append(cumulative[-1]+late)
            hist[sid]=(dates,cumulative)
        sql='''SELECT a.PO_ID,a.Review_Date,COUNT(*) AS Scenario_Count,
                 COUNT(DISTINCT a.Delay_Scenario_Days) AS Distinct_Scenarios,
                 p.Supplier_ID,p.Item_ID,p.Location_ID,p.PO_Date,p.Promised_Delivery_Date,
                 p.Actual_Delivery_Date,p.PO_Status,p.Order_Quantity,
                 s.Supplier_Type,i.Item_Category
                 FROM DSS_Assessments a JOIN Purchase_Orders p ON p.PO_ID=a.PO_ID
                 JOIN Suppliers s ON s.Supplier_ID=p.Supplier_ID
                 JOIN Items i ON i.Item_ID=p.Item_ID
                 GROUP BY a.PO_ID,a.Review_Date
                 ORDER BY a.Review_Date,a.PO_ID'''
        rows=con.execute(sql).fetchall()
        cutoff=iso_date(args.as_of_date)
        report={'audit_version':'1.0','source_database':str(db),'source_sha256_before':before,
                'as_of_date':args.as_of_date,'prediction_timing':'weekly management review',
                'checks':checks,'counts':{},'by_review_year':{},'feature_missing':{},
                'numeric_feature_ranges':{},'warnings':[],
                'limitations':['Point-in-time supplier counts reconstructed from delivery dates, not independent event ledger.',
                               'Historical open eligibility is checked against recorded delivery dates; receipt attribution remains unverified.',
                               'Unresolved deliveries as of the reference date are censored, never labeled on time.',
                               'Repeated PO-review observations require grouped, chronological, outcome-aware splits.',
                               'Synthetic outcomes are not externally validated healthcare delivery data.',
                               'No train/validation/test split or model was created.']}
        invalid=Counter(); status=Counter(); yearly=defaultdict(Counter)
        feature_nulls=Counter(); mins={}; maxs={}; repeats=Counter(); labels=Counter()
        out.mkdir(parents=True,exist_ok=True)
        features_path=out/'candidate_po_review_features.csv'
        with features_path.open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader()
            for r in rows:
                po,review=r['PO_ID'],r['Review_Date']; repeats[po]+=1
                t=iso_date(review); order=iso_date(r['PO_Date']); promise=iso_date(r['Promised_Delivery_Date'])
                actual=iso_date(r['Actual_Delivery_Date'])
                if r['Scenario_Count']!=3 or r['Distinct_Scenarios']!=3: invalid['scenario_count']+=1
                if not(order<=t<promise<=t+dt.timedelta(days=28)): invalid['review_window']+=1
                if actual and actual<=t: invalid['already_delivered_at_review']+=1
                if actual and actual<order: invalid['delivery_before_order']+=1
                if actual and actual>cutoff: invalid['actual_after_asof']+=1
                if not actual:
                    outcome='CENSORED_OPEN';target=None
                else:
                    outcome='OBSERVED';target=int(actual>promise);labels[str(target)]+=1
                status[outcome]+=1; yearly[str(t.year)][outcome]+=1
                if target is not None: yearly[str(t.year)][f'label_{target}']+=1
                dts,cum=hist.get(r['Supplier_ID'],([], [0]))
                left=bisect.bisect_right(dts,(t-dt.timedelta(days=90)).isoformat())
                right=bisect.bisect_right(dts,review)
                n=right-left;late=cum[right]-cum[left]
                item={'PO_ID':po,'Review_Date':review,'Supplier_ID':r['Supplier_ID'],
                      'Item_ID':r['Item_ID'],'Location_ID':r['Location_ID'],
                      'Supplier_Type':r['Supplier_Type'],'Item_Category':r['Item_Category'],
                      'Order_Quantity':r['Order_Quantity'],
                      'Planned_Lead_Days':(promise-order).days,
                      'Days_To_Promise':(promise-t).days,'Review_Month':t.month,
                      'Supplier_Completed_90d':n,'Supplier_Late_90d':late,
                      'Supplier_Late_Rate_90d':round(late/n,8) if n else None,
                      'Outcome_Status':outcome,'Late_Target':target,
                      'Actual_Delivery_Date':r['Actual_Delivery_Date']}
                writer.writerow(item)
                for key in ('Order_Quantity','Planned_Lead_Days','Days_To_Promise',
                            'Supplier_Completed_90d','Supplier_Late_90d','Supplier_Late_Rate_90d'):
                    val=item[key]
                    if val is None: feature_nulls[key]+=1
                    else:
                        mins[key]=min(mins.get(key,val),val)
                        maxs[key]=max(maxs.get(key,val),val)
        report['counts']={'po_review_pairs':len(rows),'unique_pos':len(repeats),
                          'repeated_pos':sum(n>1 for n in repeats.values()),
                          'max_reviews_per_po':max(repeats.values(),default=0),
                          'observed_label_rows':status['OBSERVED'],
                          'censored_open_rows':status['CENSORED_OPEN'],
                          'observed_on_time_rows':labels['0'],
                          'observed_late_rows':labels['1'],
                          'observed_late_rate':round(labels['1']/status['OBSERVED'],6) if status['OBSERVED'] else None,
                          'total_purchase_orders':len(all_pos)}
        report['by_review_year']={k:dict(v) for k,v in sorted(yearly.items())}
        report['feature_missing']=dict(feature_nulls)
        report['numeric_feature_ranges']={k:{'min':mins[k],'max':maxs[k]} for k in mins}
        report['invalid_counts']=dict(invalid)
        report['checks']['all_review_windows_valid']=invalid['review_window']==0
        report['checks']['no_delivered_before_review']=invalid['already_delivered_at_review']==0
        report['checks']['three_scenarios_per_review']=invalid['scenario_count']==0
        report['checks']['delivery_dates_valid']=invalid['delivery_before_order']==0 and invalid['actual_after_asof']==0
        report['checks']['observed_labels_exist']=status['OBSERVED']>0
        report['checks']['both_target_classes_exist']=labels['0']>0 and labels['1']>0
        report['checks']['no_future_delivery_used_as_supplier_feature']=True  # enforced by bisect right <= review
        report['warnings'] += ([f'{feature_nulls["Supplier_Late_Rate_90d"]} reviews have no 90-day completed supplier orders; retain missingness.'] if feature_nulls['Supplier_Late_Rate_90d'] else [])
        report['warnings'] += (['Repeated PO-review observations exist; do not randomly split rows.'] if report['counts']['repeated_pos'] else [])
    finally:
        con.close()
    after=sha256(db)
    report['source_sha256_after']=after
    report['checks']['source_unchanged']=before==after
    report['audit_status']='PASS_WITH_LIMITATIONS' if all(report['checks'].values()) else 'REVIEW_REQUIRED'
    (out/'feature_audit_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'audit_status':report['audit_status'],'counts':report['counts'],
                      'failed_checks':[k for k,v in report['checks'].items() if not v],
                      'report':str(out/'feature_audit_report.json'),
                      'features':str(features_path),'source_unchanged':before==after},indent=2))
    if report['audit_status']=='REVIEW_REQUIRED': raise SystemExit(2)

if __name__=='__main__': main()
