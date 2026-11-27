"""T11: independent KPI2 validation replay, no training or DB writes.
Usage: python T11_replay_frozen_validation_folder.py Supplier-DSS-GitHub
Requires scikit-learn==1.9.1, pandas, numpy, joblib.
Only load trusted project model artifacts.
"""
import sys, io, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import joblib, sklearn
from sklearn.metrics import mean_absolute_error

assert sklearn.__version__ == '1.9.1', f'Requires sklearn 1.9.1, found {sklearn.__version__}'
if len(sys.argv) != 2:
    raise SystemExit('Usage: python T11_replay_frozen_validation_folder.py Supplier-DSS-GitHub')
root = Path(sys.argv[1]).resolve()
if not root.is_dir():
    raise SystemExit(f'Project folder not found: {root}')
def read(suffix):
    target = root / suffix
    if not target.is_file():
        raise FileNotFoundError(f'Required project file missing: {target}')
    return target.read_bytes()

raw=read('w10_2a_dataset_output/validation.csv')
manifest=json.loads(read('evaluation/kpi23_validation_selection.json'))
actual_hash=hashlib.sha256(raw).hexdigest()
assert actual_hash==manifest['evidence_sha256']['validation_dataset'], 'Validation CSV hash mismatch'
df=pd.read_csv(io.BytesIO(raw))
artifact=joblib.load(io.BytesIO(read('w10_2b_model_output/kpi2_shortage_validation_selected.joblib')))
model=artifact['model']; features=list(artifact['features'])
missing=set(features+['PO_ID','Review_Date','Delay_Scenario_Days','Incremental_Shortage_Units'])-set(df.columns)
assert not missing, f'Missing columns: {missing}'
assert len(df)==27198, len(df)
raw_pred=np.maximum(np.asarray(model.predict(df[features]),dtype=float),0)
df['raw_pred']=raw_pred
df=df.sort_values(['PO_ID','Review_Date','Delay_Scenario_Days']).copy()
groups=df.groupby(['PO_ID','Review_Date'],sort=False)
assert len(groups)==9066
assert (groups['Delay_Scenario_Days'].apply(lambda x: tuple(x)==(3,5,7))).all()
df['corrected_pred']=groups['raw_pred'].cummax()
y=df['Incremental_Shortage_Units'].to_numpy()
original_mae=mean_absolute_error(y,df['raw_pred'])
corrected_mae=mean_absolute_error(y,df['corrected_pred'])
baseline_mae=mean_absolute_error(y,np.zeros(len(y)))
original_violations=int(groups['raw_pred'].apply(lambda x: bool((np.diff(x.to_numpy()) < -1e-10).any())).sum())
corrected_violations=int(groups['corrected_pred'].apply(lambda x: bool((np.diff(x.to_numpy()) < -1e-10).any())).sum())
result={'validation_sha256':actual_hash,'sklearn_version':sklearn.__version__,'rows':len(df),'groups':len(groups),'zero_baseline_mae':baseline_mae,'original_mae':original_mae,'corrected_mae':corrected_mae,'original_ordering_violations':original_violations,'corrected_ordering_violations':corrected_violations}
with open('T11_replay_results.json','w') as f:json.dump(result,f,indent=2)
print(json.dumps(result,indent=2))
