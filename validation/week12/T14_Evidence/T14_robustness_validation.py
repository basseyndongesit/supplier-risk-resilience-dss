#!/usr/bin/env python3
"""T14: read-only validation subgroup and model-input sensitivity analysis.

Usage: python T14_robustness_validation.py ./Supplier-DSS-GitHub
Runs only on the frozen development-validation CSV; never retrains or writes to repository.
"""
import hashlib
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

EXPECTED_VALIDATION_SHA = '437f39ee48abcb9e4d383d13803cdf81c304c7944e24b3c1b8959e89125c74c5'
EXPECTED_KPI2_SHA = '014edabd936c91f67a842e34485b5ffb1ba09af2b522d0eef8eca2e8351e39ad'
EXPECTED_KPI3_SHA = 'e8b86ead4bdc2040642a88a0eb0993f35d30438231d7bf222f3a3955d2400013'
DELAYS = [3, 5, 7]

def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()

def locate(repo, name):
    candidates = [repo / 'w10_2a_dataset_output' / name,
                  repo / 'w10_2a_output' / name,
                  repo / name]
    for p in candidates:
        if p.is_file():
            return p
    matches = list(repo.rglob(name))
    if len(matches) == 1:
        return matches[0]
    raise FileNotFoundError(f'Expected one {name}; found {len(matches)}. Check dataset location.')

def metrics(y, p):
    return {'n': int(len(y)), 'mae': float(np.mean(np.abs(np.asarray(p)-np.asarray(y))))}

def main(repo):
    model_dir = repo / 'w10_2b_model_output'
    f2 = model_dir / 'kpi2_shortage_validation_selected.joblib'
    f3 = model_dir / 'kpi3_emergency_premium_validation_selected.joblib'
    csv = locate(repo, 'validation.csv')
    hashes = {'validation_csv': sha256(csv), 'kpi2_model': sha256(f2), 'kpi3_direct_model': sha256(f3)}
    expected = {'validation_csv': EXPECTED_VALIDATION_SHA, 'kpi2_model': EXPECTED_KPI2_SHA, 'kpi3_direct_model': EXPECTED_KPI3_SHA}
    for key, value in expected.items():
        if hashes[key].lower() != value.lower():
            raise ValueError(f'{key} hash mismatch: {hashes[key]}')
    a2, a3 = joblib.load(f2), joblib.load(f3)  # load trusted local frozen artifacts only
    df = pd.read_csv(csv)
    if len(df) != 27198:
        raise ValueError(f'Unexpected validation rows: {len(df)}')
    for col in ['PO_ID','Review_Date','Delay_Scenario_Days','Item_Criticality','Supplier_Type','Demand_SMA_30d','Planned_Lead_Days','Unit_Cost_Premium','Incremental_Shortage_Units','Estimated_Emergency_Procurement_Cost'] + list(a2['features']) + list(a3['features']):
        if col not in df.columns:
            raise ValueError(f'Missing column {col}')
    df = df.sort_values(['PO_ID','Review_Date','Delay_Scenario_Days']).reset_index(drop=True)
    groups = df.groupby(['PO_ID','Review_Date'], sort=False, dropna=False)
    if groups.ngroups * 3 != len(df) or not groups['Delay_Scenario_Days'].apply(lambda x: x.tolist() == DELAYS).all():
        raise ValueError('Incomplete or unordered scenario group')
    premium = pd.to_numeric(df['Unit_Cost_Premium'], errors='raise').to_numpy(dtype=float).reshape(-1,3)
    if not np.isfinite(premium).all() or (premium < 0).any() or not np.allclose(premium, premium[:, :1], atol=1e-8, rtol=0):
        raise ValueError('Invalid or varying group premium')

    def predict(frame):
        raw2 = np.asarray(a2['model'].predict(frame[list(a2['features'])]), dtype=float)
        if not np.isfinite(raw2).all():
            raise ValueError('Nonfinite KPI2 predictions')
        shortage = np.maximum.accumulate(np.maximum(raw2.reshape(-1,3), 0), axis=1)
        cost = shortage * premium
        return shortage.reshape(-1), cost.reshape(-1)

    y2 = pd.to_numeric(df['Incremental_Shortage_Units'], errors='raise').to_numpy(dtype=float)
    y3 = pd.to_numeric(df['Estimated_Emergency_Procurement_Cost'], errors='raise').to_numpy(dtype=float)
    base2, base3 = predict(df)
    direct3 = np.maximum(np.asarray(a3['model'].predict(df[list(a3['features'])]), dtype=float), 0)
    subgroup = {}
    for column in ['Item_Criticality','Supplier_Type','Delay_Scenario_Days']:
        subgroup[column] = {}
        for value, idx in df.groupby(column, dropna=False).indices.items():
            ix = np.asarray(idx)
            subgroup[column][str(value)] = {'kpi2': metrics(y2[ix], base2[ix]), 'kpi3_chained': metrics(y3[ix], base3[ix]), 'kpi3_direct_reference': metrics(y3[ix], direct3[ix])}
    sensitivity = {}
    for name, column in [('demand_plus_20_percent','Demand_SMA_30d'),('planned_lead_plus_20_percent','Planned_Lead_Days')]:
        modified = df.copy()
        modified[column] = pd.to_numeric(modified[column], errors='raise') * 1.2
        p2, p3 = predict(modified)
        d2, d3 = p2-base2, p3-base3
        sensitivity[name] = {
            'changed_feature': column,
            'multiplier': 1.2,
            'kpi2': {'mean_prediction_before': float(base2.mean()),'mean_prediction_after': float(p2.mean()),'mean_change': float(d2.mean()),'mean_absolute_change': float(np.abs(d2).mean()),'percent_rows_changed': float(100*np.mean(np.abs(d2)>1e-9)), 'percent_rows_decreased': float(100*np.mean(d2 < -1e-9))},
            'kpi3_chained': {'mean_prediction_before': float(base3.mean()),'mean_prediction_after': float(p3.mean()),'mean_change': float(d3.mean()),'mean_absolute_change': float(np.abs(d3).mean()),'percent_rows_changed': float(100*np.mean(np.abs(d3)>1e-9)), 'percent_rows_decreased': float(100*np.mean(d3 < -1e-9))},
            'monotonicity_violations_kpi2': int(np.sum(np.diff(p2.reshape(-1,3), axis=1) < -1e-9)),
            'monotonicity_violations_kpi3': int(np.sum(np.diff(p3.reshape(-1,3), axis=1) < -1e-9)),
            'interpretation': 'Model-input perturbation; targets held fixed. Not a counterfactual accuracy test.'
        }
    result = {
        'status':'PASS_ANALYSIS_COMPLETED',
        'scope':'Frozen development-validation set only; no independent test access or retraining',
        'prespecified_conditions':['Demand_SMA_30d +20%', 'Planned_Lead_Days +20%'],
        'file_hashes':hashes,
        'rows':int(len(df)), 'scenario_groups':int(groups.ngroups),
        'baseline':{'kpi2':metrics(y2,base2),'kpi3_chained':metrics(y3,base3),'kpi3_direct_reference':metrics(y3,direct3)},
        'subgroup_errors':subgroup,
        'sensitivity':sensitivity,
        'limitations':['Development-validation data only', 'Sensitivity inputs changed without re-simulating targets or other correlated features', 'Lead-time multiplier may produce noninteger planned lead days; this is a mathematical input perturbation, not necessarily an operationally feasible PO', 'No prespecified acceptable subgroup error or sensitivity threshold; PASS means calculations completed, not that robustness is proven', 'Synthetic scenario-surrogate targets are not observed real-world outcomes']
    }
    output = Path.cwd() / 'T14_robustness_results.json'
    output.write_text(json.dumps(result,indent=2,allow_nan=False),encoding='utf-8')
    print(json.dumps({'status':result['status'],'rows':result['rows'],'scenario_groups':result['scenario_groups'],'baseline':result['baseline'],'sensitivity':result['sensitivity'],'report':str(output)},indent=2))

if __name__ == '__main__':
    if len(sys.argv)!=2:
        raise SystemExit('Usage: python T14_robustness_validation.py PATH_TO_REPO')
    main(Path(sys.argv[1]).resolve())
