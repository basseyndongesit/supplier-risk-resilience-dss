#!/usr/bin/env python3
"""Deliverable 2B: train and validate late-delivery classifiers; never read test labels.

Inputs: approved 2A train/validation CSVs. Output is separate from source files.
Requires pandas, numpy, scikit-learn, joblib. No test dataset is opened.
"""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (roc_auc_score, average_precision_score, brier_score_loss,
                             log_loss, precision_score, recall_score, f1_score,
                             confusion_matrix)
import joblib

NUMERIC = ['Order_Quantity','Planned_Lead_Days','Days_To_Promise',
           'Supplier_Completed_90d','Supplier_Late_Rate_90d','Supplier_History_Missing']
CATEGORICAL = ['Supplier_Type','Item_Category','Review_Month']
TARGET = 'Late_Target'
SEED = 84735

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def metrics(y,p,threshold=0.5):
    predicted=(p>=threshold).astype(int)
    tn,fp,fn,tp=confusion_matrix(y,predicted,labels=[0,1]).ravel()
    return {'roc_auc':float(roc_auc_score(y,p)),
            'pr_auc_average_precision':float(average_precision_score(y,p)),
            'brier_score':float(brier_score_loss(y,p)),
            'log_loss':float(log_loss(y,p,labels=[0,1])),
            'precision_at_0_5':float(precision_score(y,predicted,zero_division=0)),
            'recall_at_0_5':float(recall_score(y,predicted,zero_division=0)),
            'f1_at_0_5':float(f1_score(y,predicted,zero_division=0)),
            'confusion_at_0_5':{'tn':int(tn),'fp':int(fp),'fn':int(fn),'tp':int(tp)}}

def load(path):
    df=pd.read_csv(path, dtype={'PO_ID':'string','Review_Date':'string'})
    missing=set(NUMERIC+CATEGORICAL+[TARGET,'PO_ID','Review_Date'])-set(df.columns)
    if missing:raise ValueError(f'{path}: missing columns {sorted(missing)}')
    if df.empty or df[TARGET].isna().any() or not df[TARGET].isin([0,1]).all():
        raise ValueError(f'{path}: empty or invalid binary target')
    if df[['PO_ID','Review_Date']].duplicated().any():raise ValueError('Duplicate PO-review keys')
    for col in NUMERIC:df[col]=pd.to_numeric(df[col],errors='coerce')
    for col in CATEGORICAL:df[col]=df[col].astype('string').fillna('UNKNOWN').astype(str)
    if df[NUMERIC[:-1]].isna().all(axis=0).any():raise ValueError('Entirely missing numeric feature')
    if not df[TARGET].nunique()==2:raise ValueError('Both classes required')
    return df

def pipeline(model):
    pre=ColumnTransformer([
        ('num',Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=False)),
                         ('scale',StandardScaler())]),NUMERIC),
        ('cat',OneHotEncoder(handle_unknown='ignore'),CATEGORICAL)],remainder='drop')
    return Pipeline([('preprocess',pre),('model',model)])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--split-dir',default='predictive_split_output')
    ap.add_argument('--output-dir',default='predictive_model_output')
    args=ap.parse_args()
    base=Path(args.split_dir).resolve();out=Path(args.output_dir).resolve()
    train_path=base/'train_po_review.csv';val_path=base/'validation_po_review.csv';report_path=base/'chronological_split_report.json'
    for p in [train_path,val_path,report_path]:
        if not p.is_file():ap.error(f'Missing: {p}')
    if out==base or base in out.parents or out in base.parents:ap.error('Output must be outside split directory')
    split=json.loads(report_path.read_text(encoding='utf-8'))
    if split.get('status')!='PASS_WITH_LIMITATIONS' or not all(split.get('checks',{}).values()):
        ap.error('Split report not accepted/passing')
    before={p.name:sha(p) for p in [train_path,val_path,report_path]}
    train=load(train_path);val=load(val_path)
    if set(train.PO_ID)&set(val.PO_ID):raise ValueError('PO overlap between train and validation')
    if train.Review_Date.max()>'2025-12-31' or val.Review_Date.min()<='2025-12-31' or val.Review_Date.max()>'2026-05-31':
        raise ValueError('Unexpected chronology')
    for name,df in [('train',train),('validation',val)]:
        expected=split['partition_summary'][name]['rows']
        if len(df)!=expected:raise ValueError(f'{name} row count {len(df)} differs from report {expected}')
    xtrain=train[NUMERIC+CATEGORICAL];xval=val[NUMERIC+CATEGORICAL]
    ytrain=train[TARGET].astype(int).to_numpy();yval=val[TARGET].astype(int).to_numpy()
    # PO-level sample weights: each PO contributes total weight 1, avoiding extra
    # weight for POs observed at more weekly reviews. Scale mean weight to 1.
    counts=train.groupby('PO_ID')['PO_ID'].transform('size').to_numpy()
    weights=(1/counts);weights=weights/weights.mean()
    baseline_rate=float(np.average(ytrain,weights=weights))
    models={
        'historical_baseline':None,
        'logistic_regression':pipeline(LogisticRegression(max_iter=1500,random_state=SEED)),
        'random_forest':pipeline(RandomForestClassifier(n_estimators=250,min_samples_leaf=15,
                              max_features='sqrt',n_jobs=-1,random_state=SEED))
    }
    out.mkdir(parents=True,exist_ok=True)
    results={};preds=pd.DataFrame({'PO_ID':val.PO_ID,'Review_Date':val.Review_Date,'Late_Target':yval})
    for name,model in models.items():
        if model is None:p=np.full(len(val),baseline_rate)
        else:
            model.fit(xtrain,ytrain,model__sample_weight=weights)
            p=model.predict_proba(xval)[:,1]
            joblib.dump(model,out/f'{name}.joblib')
        preds[name+'_probability']=p
        results[name]=metrics(yval,p)
        results[name]['mean_predicted_probability']=float(np.mean(p))
        print(f'{name}: PR-AUC={results[name]["pr_auc_average_precision"]:.4f}, Brier={results[name]["brier_score"]:.4f}')
    preds.to_csv(out/'validation_predictions.csv',index=False)
    # Diagnostics: descriptive only, no model selection based on test set.
    # Model selection recommendation is deliberately not automated.
    report={'version':'2B.1','status':'VALIDATION_COMPLETE_NOT_FINAL_MODEL_APPROVAL',
            'scope':'Train and validation only; test CSV never accessed',
            'train_rows':len(train),'validation_rows':len(val),
            'train_unique_pos':int(train.PO_ID.nunique()),'validation_unique_pos':int(val.PO_ID.nunique()),
            'train_late_rate':float(ytrain.mean()),'validation_late_rate':float(yval.mean()),
            'po_weighted_baseline_late_rate':baseline_rate,
            'model_features':NUMERIC+CATEGORICAL,
            'excluded_from_features':['PO_ID','Review_Date','Supplier_ID','Item_ID','Location_ID',
                'Supplier_Late_90d','Actual_Delivery_Date','PO_Status','Management_Review_Flag',
                'Priority_Reason','Predicted_Late_Probability'],
            'sample_weighting':'inverse observations per PO; mean normalized to one',
            'threshold':'0.5 for descriptive classification metrics only; not optimized',
            'metrics':results,'input_sha256_before':before,
            'limitations':['Synthetic data only','2A cutoff outcome-maturity selection bias not yet quantified',
              'Multiple reviews per PO: row-level validation metrics are correlated',
              'No probability calibration or confidence intervals established',
              'No test evaluation; model selection and test lock remain pending',
              'Supplier history provenance not independently verified']}
    after={p.name:sha(p) for p in [train_path,val_path,report_path]}
    report['input_sha256_after']=after
    report['inputs_unchanged']=before==after
    (out/'model_validation_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not report['inputs_unchanged']:raise RuntimeError('Input changed during training')
    print('Report:',out/'model_validation_report.json')

if __name__=='__main__':main()
