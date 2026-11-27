#!/usr/bin/env python3
"""T13: deterministic, read-only stratified feature parity replay."""
import argparse, hashlib, json, sys
from pathlib import Path
import numpy as np
import pandas as pd


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('repo', type=Path)
    ap.add_argument('--output', type=Path, default=Path('T13_batch_feature_parity_results.json'))
    args=ap.parse_args()
    repo=args.repo.resolve()
    sys.path.insert(0,str(repo))
    from w10_3b2a_live_features import build
    from build_kpi_dataset_w10_2a import COST
    csv=repo/'w10_2a_dataset_output'/'validation.csv'
    db=repo/'supplier_risk_output'/'supplier_risk.db'
    approved=pd.read_csv(csv,dtype={'Review_Date':str})
    expected_hash='437f39ee48abcb9e4d383d13803cdf81c304c7944e24b3c1b8959e89125c74c5'
    actual_hash=hashlib.sha256(csv.read_bytes()).hexdigest()
    if actual_hash!=expected_hash: raise RuntimeError('Validation CSV hash mismatch')
    groups=approved.groupby(['PO_ID','Review_Date'],sort=True)
    cases=[]
    for (po,date),group in groups:
        if len(group)!=3 or sorted(group.Delay_Scenario_Days.tolist())!=[3,5,7]:
            raise RuntimeError(f'Invalid scenario triplet: {po} {date}')
        cases.append({'po_id':int(po),'review_date':date,'history_missing':int(group.Supplier_History_Missing.iloc[0]),'group':group})
    # Choose 15 from each history stratum if possible, evenly across dates.
    chosen=[]
    for flag in (0,1):
        pool=sorted((x for x in cases if x['history_missing']==flag),key=lambda x:(x['review_date'],x['po_id']))
        if not pool: continue
        count=min(15,len(pool))
        idx=np.linspace(0,len(pool)-1,num=count,dtype=int)
        chosen.extend(pool[int(i)] for i in idx)
    if len(chosen)<30:
        used={(x['po_id'],x['review_date']) for x in chosen}
        pool=sorted((x for x in cases if (x['po_id'],x['review_date']) not in used),key=lambda x:(x['review_date'],x['po_id']))
        need=min(30-len(chosen),len(pool))
        if need: chosen.extend(pool[int(i)] for i in np.linspace(0,len(pool)-1,num=need,dtype=int))
    chosen.sort(key=lambda x:(x['review_date'],x['po_id']))
    failures=[]; matched=0
    for case in chosen:
        po,date=case['po_id'],case['review_date']
        try:
            live=build(db,po,date).sort_values('Delay_Scenario_Days').reset_index(drop=True)
            frozen=case['group'].sort_values('Delay_Scenario_Days').reset_index(drop=True)
            for col in COST:
                for i in range(3):
                    a,b=live.at[i,col],frozen.at[i,col]
                    if pd.isna(a) and pd.isna(b): same=True
                    elif isinstance(a,(int,float,np.number)) and not isinstance(a,(bool,np.bool_)):
                        same=bool(np.isclose(float(a),float(b),atol=1e-8,rtol=1e-8,equal_nan=True))
                    else: same=str(a)==str(b)
                    if not same: failures.append({'po_id':po,'review_date':date,'scenario':int(live.at[i,'Delay_Scenario_Days']),'feature':col,'live':str(a),'frozen':str(b)})
                    else: matched+=1
        except Exception as e:
            failures.append({'po_id':po,'review_date':date,'error':str(e)})
    result={'status':'PASS' if not failures and len(chosen)==30 else 'FAIL_OR_INCOMPLETE',
            'scope':'Stratified sample parity only; not full-dataset point-in-time provenance audit',
            'validation_sha256':actual_hash,'sample_groups':len(chosen),
            'sample_scenario_rows':len(chosen)*3,'features_per_row':len(COST),
            'feature_comparisons_matched':matched,'history_missing_groups':sum(x['history_missing']==1 for x in chosen),
            'history_present_groups':sum(x['history_missing']==0 for x in chosen),
            'sample_review_min':min(x['review_date'] for x in chosen),
            'sample_review_max':max(x['review_date'] for x in chosen),
            'failures':failures[:100], 'failure_count':len(failures),
            'limitations':['End-of-day review convention required','Cost field historical availability not independently timestamp-audited','Frozen original test CSV not available']}
    args.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
    if result['status']!='PASS':sys.exit(1)

if __name__=='__main__':main()
