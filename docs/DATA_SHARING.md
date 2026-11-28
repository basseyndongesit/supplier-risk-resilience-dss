# Data and Model Sharing

## Final submission reconciliation — November 27, 2026

This document contains historical project evidence. Where earlier
statements conflict with the following checkpoint, the checkpoint
takes precedence.

- Current application: app/app_3screen_week12_filters.py.
- Week 12 fresh-clone installation and three-screen navigation
  were previously documented under T27.
- The subsequent T05 wording revision was tested locally.
- Final reported validation status: 26 Pass, 2 Partial pass,
  and 0 Not tested.
- T03, T15 and T18 remain project-owner reported passes pending
  attachment of original participant scoring records.
- T08 and T23 remain documented limitations.
- On November 26, the original regression test partition and
  frozen model hashes were authenticated.
- Held-out evaluation covered 29,160 scenario rows, 9,720
  PO-review groups and 5,392 distinct purchase orders.
- Revised KPI 2 held-out MAE: 1.6381421841 shortage units.
- Revised KPI 3 held-out MAE: 19.3526963872 monetary units.
- Both revised methods produced zero scenario-order violations.
- No model retraining or test-set tuning was performed.
- KPI 1 was not independently rescored in that evaluation.
- The original database and three frozen models remain unchanged.
- The technical checkpoint was published in commit 2ff1b61.

The results concern synthetic data and simulated outcomes.
Historical training reconstructions do not establish byte-identical
reproduction of the frozen models.

The current evidence is documented in the root README, final
validation matrix, validation memo and Predictive_Final_Evidence
directory.

---


## Project status

The Supplier Risk & Resilience Decision Support System is an
academic research prototype based on synthetic healthcare
procurement data.

The reorganized three-screen application is maintained on the
repository's main branch:

https://github.com/basseyndongesit/supplier-risk-resilience-dss

The project is not validated for real-world clinical or
procurement decisions.

## Publication authorization

The project owner confirmed on October 27, 2026, that public
publication of the synthetic project database and three trained
predictive models is permitted.

This authorization does not extend to real patient information,
personal decision records, credentials, or confidential data.

## Current application assets

The main repository contains:

- app/app_3screen_week12_filters.py
- src/
- data/supplier_risk.db
- data/validation.csv
- models/frozen/random_forest.joblib
- models/frozen/kpi2_shortage_validation_selected.joblib
- models/frozen/kpi3_emergency_premium_validation_selected.joblib
- models/frozen/model_lock_manifest.json
- validation/week12/

The frozen models and approved synthetic database must remain
unchanged unless a separately documented revision is authorized.

## Recovered research materials

The final artifact package also includes:

- model_training_reconstruction/
- w10_2a_recovery/
- docs/REPRODUCIBILITY.md
- docs/DATA_DICTIONARY.md

These materials support reconstruction of historical training
and validation procedures.

The reconstructed procedures do not replace the frozen models
used by the application.

## Access instructions

Install Git and Git LFS.

Clone the current repository:

    git clone https://github.com/basseyndongesit/supplier-risk-resilience-dss.git
    cd supplier-risk-resilience-dss
    git lfs install
    git lfs pull

Install the Python dependencies listed in requirements.txt.

Launch the current application:

    python -m streamlit run app/app_3screen_week12_filters.py

See README.md and docs/REPRODUCIBILITY.md for detailed instructions.

## Restricted and local-only data

Do not publish:

- Real patient or personal information
- Confidential supplier or procurement records
- Credentials, tokens, or application secrets
- Local decision records
- decision_records_local.db or its associated files

The application may create a local decision database during
runtime. Those records must not be committed to GitHub.

The synthetic source database and recovered training datasets
are research artifacts, not operational clinical records.

## Historical release

The earlier Week 11 release remains available for provenance:

https://github.com/basseyndongesit/supplier-risk-resilience-dss/tree/week11-model-validation

Its historical application entry point is app_w11.py.

Historical testing results must not be presented as independent
verification of the reorganized three-screen application.

## Research limitations

- The data and outcomes are synthetic.
- Model predictions do not establish causal effects.
- Reproduced validation metrics are not independent-test results.
- The revised KPI 2 and KPI 3 methods have not been evaluated on
  the independent final-test partition.
- Additional validation would be necessary before operational use.

## Publication

Repository visibility: PUBLIC.

The repository's remote accessibility and required Git LFS
assets should be verified as part of the final submission.
