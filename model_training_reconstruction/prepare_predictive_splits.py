#!/usr/bin/env python3
"""Deliverable 2A: leakage-conscious chronological, PO-grouped data preparation.

Uses the candidate CSV from the approved read-only feature audit. Does not train a
model, edit the SQLite database, or change approved screening rules.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

FEATURES = ['Supplier_ID','Item_ID','Location_ID','Supplier_Type','Item_Category',
            'Order_Quantity','Planned_Lead_Days','Days_To_Promise','Review_Month',
            'Supplier_Completed_90d','Supplier_Late_90d','Supplier_Late_Rate_90d']
OUTPUT_COLUMNS = ['PO_ID','Review_Date'] + FEATURES + ['Supplier_History_Missing','Late_Target']

def date(value):
    return dt.date.fromisoformat(value)

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(8*1024*1024), b''):
            h.update(block)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--features', default='predictive_audit_output/candidate_po_review_features.csv')
    p.add_argument('--audit-report', default='predictive_audit_output/feature_audit_report.json')
    p.add_argument('--db', default='supplier_risk_output/supplier_risk.db')
    p.add_argument('--output-dir', default='predictive_split_output')
    p.add_argument('--train-end', default='2025-12-31')
    p.add_argument('--validation-end', default='2026-05-31')
    p.add_argument('--test-end', default='2026-09-30')
    p.add_argument('--outcome-as-of', default='2026-10-09')
    args = p.parse_args()
    inp, audit, db, out = map(lambda x: Path(x).resolve(), (args.features,args.audit_report,args.db,args.output_dir))
    for f in (inp,audit,db):
        if not f.is_file(): p.error(f'Missing input: {f}')
    if out == db.parent or out == inp.parent or out in db.parents or out in inp.parents:
        p.error('Output directory must be separate from input/source directories')
    train_end, val_end, test_end, asof = map(date,(args.train_end,args.validation_end,args.test_end,args.outcome_as_of))
    if not train_end < val_end < test_end <= asof:
        p.error('Require train-end < validation-end < test-end <= outcome-as-of')
    prior = json.loads(audit.read_text(encoding='utf-8'))
    if prior.get('audit_status') != 'PASS_WITH_LIMITATIONS' or not all(prior.get('checks',{}).values()):
        p.error('Approved audit checks did not pass')
    db_before = digest(db)
    if db_before != prior.get('source_sha256_after'):
        p.error('SQLite hash differs from approved feature audit; stop and investigate')
    raw_hash_before = digest(inp)
    with inp.open(newline='',encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        required = set(OUTPUT_COLUMNS + ['Actual_Delivery_Date','Outcome_Status']) - {'Supplier_History_Missing'}
        if not required.issubset(set(reader.fieldnames or [])):
            p.error(f'Candidate CSV missing: {sorted(required-set(reader.fieldnames or []))}')
        rows = list(reader)
    if len(rows) != prior.get('counts',{}).get('po_review_pairs'):
        p.error('Candidate row count differs from approved audit')
    rows.sort(key=lambda r:(r['Review_Date'],int(r['PO_ID'])))
    # Assign each PO to the FIRST chronological review period in which it appears.
    # This is stricter than grouping only selected labeled rows: a PO can never
    # cross partitions even if its early reviews are excluded for label maturity.
    first_period = {}
    def period(review):
        if review <= train_end: return 'train'
        if review <= val_end: return 'validation'
        if review <= test_end: return 'test'
        return 'outside_window'
    for r in rows:
        pid=int(r['PO_ID']); t=date(r['Review_Date'])
        first_period.setdefault(pid, period(t))
    partitions={name:[] for name in ('train','validation','test')}
    excluded=Counter(); by_partition={k:Counter() for k in partitions}
    invalid=[]
    for r in rows:
        pid=int(r['PO_ID']); review=date(r['Review_Date']); part=period(review)
        if part=='outside_window':
            excluded['review_after_test_end']+=1; continue
        if first_period[pid]!=part:
            excluded['po_crosses_partition_boundary']+=1; continue
        actual=date(r['Actual_Delivery_Date']) if r['Actual_Delivery_Date'] else None
        # Strict prospective evaluation: labels for training and validation must
        # have become observable by the corresponding model-freeze cutoff.
        maturity={'train':train_end,'validation':val_end,'test':asof}[part]
        if actual is None:
            excluded[f'{part}_unresolved_outcome']+=1; continue
        if actual>maturity:
            excluded[f'{part}_outcome_not_known_by_cutoff']+=1; continue
        if actual<=review:
            invalid.append(f'PO {pid}: delivery <= review'); continue
        if r['Late_Target'] not in ('0','1'):
            invalid.append(f'PO {pid}: invalid target'); continue
        # Explicitly remove outcome date/status from the modeling CSV.
        item={key:r[key] for key in OUTPUT_COLUMNS if key!='Supplier_History_Missing'}
        item['Supplier_History_Missing']='1' if not r['Supplier_Late_Rate_90d'] else '0'
        partitions[part].append(item)
        by_partition[part][f'target_{r["Late_Target"]}']+=1
    # Group overlap and chronology checks.
    groups={name:{r['PO_ID'] for r in part} for name,part in partitions.items()}
    no_overlap=not any(groups[a]&groups[b] for a,b in (('train','validation'),('train','test'),('validation','test')))
    checks={
        'source_audit_passed':True,
        'source_db_matches_approved_audit':db_before==prior['source_sha256_after'],
        'candidate_row_count_matches_audit':len(rows)==prior['counts']['po_review_pairs'],
        'no_po_overlap_across_partitions':no_overlap,
        'all_labels_binary':not invalid,
        'no_outcome_date_in_model_outputs':'Actual_Delivery_Date' not in OUTPUT_COLUMNS,
        'no_outcome_status_in_model_outputs':'Outcome_Status' not in OUTPUT_COLUMNS,
        'all_partitions_have_rows':all(partitions.values()),
        'all_partitions_have_both_classes':all(by_partition[k]['target_0'] and by_partition[k]['target_1'] for k in partitions),
    }
    if invalid: checks['all_labels_binary']=False
    out.mkdir(parents=True,exist_ok=True)
    for name, records in partitions.items():
        with (out/f'{name}_po_review.csv').open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=OUTPUT_COLUMNS)
            w.writeheader(); w.writerows(records)
    db_after=digest(db); raw_hash_after=digest(inp)
    checks['source_db_unchanged']=db_before==db_after
    checks['candidate_csv_unchanged']=raw_hash_before==raw_hash_after
    summary={}
    for name, records in partitions.items():
        n=len(records); late=by_partition[name]['target_1']
        summary[name]={'rows':n,'unique_pos':len(groups[name]),'on_time_rows':by_partition[name]['target_0'],
                       'late_rows':late,'late_rate':round(late/n,6) if n else None,
                       'first_review':min((r['Review_Date'] for r in records),default=None),
                       'last_review':max((r['Review_Date'] for r in records),default=None),
                       'missing_supplier_history':sum(r['Supplier_History_Missing']=='1' for r in records)}
    report={'version':'2A.1','status':'PASS_WITH_LIMITATIONS' if all(checks.values()) else 'REVIEW_REQUIRED',
            'purpose':'Leakage-conscious split feasibility; no model trained',
            'cutoffs':{'train_end':str(train_end),'validation_end':str(val_end),
                       'test_end':str(test_end),'test_label_as_of':str(asof)},
            'design':{'group_assignment':'First review period determines exclusive PO partition',
                      'train_label_maturity':'Actual delivery observed by train_end',
                      'validation_label_maturity':'Actual delivery observed by validation_end',
                      'test_label_maturity':'Actual delivery observed by outcome_as_of',
                      'excluded_future_labels':'Never treat unresolved or future-delivered orders as on-time',
                      'note':'Validation labels can be used for selection only after validation cutoff; test labels reserved for final scoring'},
            'checks':checks,'partition_summary':summary,'excluded_rows':dict(excluded),
            'source_sha256_before':db_before,'source_sha256_after':db_after,
            'candidate_sha256_before':raw_hash_before,'candidate_sha256_after':raw_hash_after,
            'limitations':['Synthetic data only; no external operational validation.',
                           'Training/validation/test row counts are not independent PO counts.',
                           'First-period PO grouping removes cross-boundary observations and can shift cohort composition.',
                           'Outcome-maturity filtering favors earlier-resolving orders near each cutoff; quantify this selection bias.',
                           'Supplier histories reconstructed from delivery dates, not an independent event ledger.',
                           'Test labels are available only through the declared as-of date; later outcomes remain censored.',
                           'Temporal split feasibility does not demonstrate predictive model quality or uncertainty coverage.']}
    report_path=out/'chronological_split_report.json'
    report_path.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'status':report['status'],'partition_summary':summary,'excluded_rows':dict(excluded),
                      'failed_checks':[k for k,v in checks.items() if not v],
                      'report':str(report_path),'source_unchanged':checks['source_db_unchanged']},indent=2))
    if report['status']!='PASS_WITH_LIMITATIONS': raise SystemExit(2)

if __name__=='__main__': main()
