#!/usr/bin/env python3
"""Independent read-only PO partition overlap verification for Supplier DSS T13."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path

import pandas as pd

EXPECTED_DB_SHA256 = '0c2bb19febb7f2a4ad9d2ab6a642450b1861021a283523eda44c5fec8e4f6573'
EXPECTED_VALIDATION_SHA256 = '437f39ee48abcb9e4d383d13803cdf81c304c7944e24b3c1b8959e89125c74c5'
EXPECTED_TEST_SHA256 = '0790c669064d5cc1f3e7b2a3c918618219eb5b491ae5ff6a7500f9997a34c0d8'

def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser()
    p.add_argument('repo', type=Path)
    args = p.parse_args()
    repo = args.repo.resolve()
    db = repo / 'supplier_risk_output' / 'supplier_risk.db'
    actual_hash = sha256(db)
    if actual_hash != EXPECTED_DB_SHA256:
        raise SystemExit(f'Database hash mismatch: {actual_hash}')
    con = sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)
    con.execute('PRAGMA query_only=ON')
    try:
        df = pd.read_sql_query('SELECT PO_ID, Review_Date, Delay_Scenario_Days FROM DSS_Assessments', con)
    finally:
        con.close()
    if df.duplicated(['PO_ID', 'Review_Date', 'Delay_Scenario_Days']).any():
        raise SystemExit('Duplicate assessment keys detected')
    dates = df['Review_Date']
    df['partition'] = 'test'
    df.loc[dates <= '2026-05-21', 'partition'] = 'validation'
    df.loc[dates <= '2026-01-01', 'partition'] = 'train'
    spanning = df.groupby('PO_ID')['partition'].nunique()
    embargo_ids = set(spanning[spanning > 1].index)
    retained = df.loc[~df['PO_ID'].isin(embargo_ids)].copy()
    counts = {}
    sets = {}
    for part in ('train', 'validation', 'test'):
        d = retained.loc[retained['partition'] == part]
        sets[part] = set(d['PO_ID'])
        counts[part] = {
            'rows': int(len(d)),
            'unique_pos': int(d['PO_ID'].nunique()),
            'po_review_groups': int(d.groupby(['PO_ID', 'Review_Date']).ngroups),
            'review_min': str(d['Review_Date'].min()),
            'review_max': str(d['Review_Date'].max()),
        }
    overlaps = {
        'train_validation': len(sets['train'] & sets['validation']),
        'train_test': len(sets['train'] & sets['test']),
        'validation_test': len(sets['validation'] & sets['test']),
    }
    validation_path = repo / 'w10_2a_dataset_output' / 'validation.csv'
    validation_hash = sha256(validation_path) if validation_path.is_file() else None
    result = {
        'scope': 'Independent reconstruction of PO partitioning from source SQLite; does not verify feature timing or frozen test CSV',
        'database_sha256': actual_hash,
        'source_assessment_rows': len(df),
        'embargoed_pos': len(embargo_ids),
        'embargoed_rows': int(len(df) - len(retained)),
        'retained_rows': len(retained),
        'partition_counts': counts,
        'po_overlap': overlaps,
        'zero_po_overlap': all(n == 0 for n in overlaps.values()),
        'validation_csv_sha256': validation_hash,
        'validation_csv_matches_original': validation_hash == EXPECTED_VALIDATION_SHA256,
        'original_test_csv_expected_sha256': EXPECTED_TEST_SHA256,
        'original_test_csv_verified': False,
        'feature_point_in_time_verified': False,
    }
    output = Path.cwd() / 'T13_po_partition_replay_results.json'
    output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    print('Results saved:', output)

if __name__ == '__main__':
    main()
