# Data and Model Sharing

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
