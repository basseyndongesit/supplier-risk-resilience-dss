"""Read-only independent KPI3 development-validation replay.
Usage: python T12_replay_kpi3_validation.py PATH_TO_REPOSITORY
Requires scikit-learn==1.9.1, pandas, numpy, joblib.
Only load trusted project model artifacts.
"""
from pathlib import Path
import hashlib
import json
import sys
import numpy as np
import pandas as pd
import joblib
import sklearn
from sklearn.metrics import mean_absolute_error

if sklearn.__version__ != '1.9.1':
    raise RuntimeError(f'Requires scikit-learn 1.9.1; found {sklearn.__version__}')
if len(sys.argv) != 2:
    raise SystemExit('Usage: python T12_replay_kpi3_validation.py PATH_TO_REPOSITORY')
root = Path(sys.argv[1]).resolve()
if not root.is_dir():
    raise FileNotFoundError(f'Not a directory: {root}')
manifest = json.loads((root / 'evaluation/kpi23_validation_selection.json').read_text(encoding='utf-8'))
csv_path = root / 'w10_2a_dataset_output/validation.csv'
raw = csv_path.read_bytes()
digest = hashlib.sha256(raw).hexdigest()
if digest != manifest['evidence_sha256']['validation_dataset']:
    raise ValueError('Validation CSV hash mismatch: replay stopped')
df = pd.read_csv(csv_path)
model_path = root / 'w10_2b_model_output/kpi2_shortage_validation_selected.joblib'
artifact = joblib.load(model_path)
model, features = artifact['model'], list(artifact['features'])
required = set(features) | {'PO_ID','Review_Date','Delay_Scenario_Days','Incremental_Shortage_Units','Unit_Cost_Premium','Estimated_Emergency_Procurement_Cost'}
missing = sorted(required - set(df.columns))
if missing:
    raise ValueError(f'Missing validation columns: {missing}')
if len(df) != 27198:
    raise ValueError(f'Expected 27198 rows; got {len(df)}')
df['shortage_pred_raw'] = np.maximum(np.asarray(model.predict(df[features]), dtype=float), 0)
df = df.sort_values(['PO_ID','Review_Date','Delay_Scenario_Days']).copy()
groups = df.groupby(['PO_ID','Review_Date'], sort=False)
if len(groups) != 9066:
    raise ValueError(f'Expected 9066 groups; got {len(groups)}')
if not groups['Delay_Scenario_Days'].apply(lambda x: tuple(x) == (3,5,7)).all():
    raise ValueError('Expected exactly (3,5,7) scenarios per group')
df['shortage_pred_corrected'] = groups['shortage_pred_raw'].cummax()
premium = np.maximum(pd.to_numeric(df['Unit_Cost_Premium'], errors='raise').to_numpy(dtype=float), 0)
if not np.isfinite(premium).all():
    raise ValueError('Nonfinite unit-cost premium')
df['kpi3_chained_pred'] = df['shortage_pred_corrected'].to_numpy() * premium
y = pd.to_numeric(df['Estimated_Emergency_Procurement_Cost'], errors='raise').to_numpy(dtype=float)
if not np.isfinite(y).all():
    raise ValueError('Nonfinite target')
violations = int(df.groupby(['PO_ID','Review_Date'], sort=False)['kpi3_chained_pred'].apply(lambda x: bool((np.diff(x.to_numpy()) < -1e-10).any())).sum())
result = {
    'scope': 'development validation only; NOT independent final test',
    'validation_sha256': digest,
    'sklearn_version': sklearn.__version__,
    'rows': len(df), 'groups': len(groups),
    'zero_baseline_mae': float(mean_absolute_error(y, np.zeros_like(y))),
    'chained_corrected_mae': float(mean_absolute_error(y, df['kpi3_chained_pred'])),
    'reported_direct_model_mae': manifest['kpi3']['original_direct_mae'],
    'reported_chained_corrected_mae': manifest['kpi3']['revised_chained_monotonic_mae'],
    'chained_ordering_violations': violations,
    'by_delay_mae': {str(int(d)): float(mean_absolute_error(g['Estimated_Emergency_Procurement_Cost'], g['kpi3_chained_pred'])) for d,g in df.groupby('Delay_Scenario_Days')},
    'independent_test_verified': False,
}
out = Path('T12_replay_results.json')
out.write_text(json.dumps(result, indent=2), encoding='utf-8')
print(json.dumps(result, indent=2))
print(f'Results saved: {out.resolve()}')
