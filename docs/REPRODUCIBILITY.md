# Reproducibility and Execution Guide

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


## 1. Project scope

This repository contains a three-screen Streamlit decision support
prototype for synthetic healthcare procurement risk.

The application is a research prototype, not a system validated for
real-world clinical or procurement decisions.

The procedures below distinguish application execution, historical
model-training reconstruction, and validation evidence.

## 2. Environment and application startup

The locally tested environment uses Python 3.13.18.

Install Git and Git LFS, then clone the repository:

    git clone https://github.com/basseyndongesit/supplier-risk-resilience-dss.git
    cd supplier-risk-resilience-dss
    git lfs install
    git lfs pull

Create a Python environment and install dependencies:

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt

Launch the application:

    python -m streamlit run app/app_3screen_week12_filters.py

The application uses the approved synthetic database in data/,
the frozen models in models/frozen/, and supporting modules in src/.

Local human decision records are stored separately and must not
be committed to the repository.

## 3. Recovered training materials

The model_training_reconstruction/ directory contains recovered
KPI 1 training materials and reconstructed KPI 2/3 procedures.

The w10_2a_recovery/ directory contains the recovered training,
validation, and test datasets for KPI 2/3, plus a manifest documenting
partition rules, checksums, and limitations.

The reconstruction scripts are provided for research reproducibility.
They do not replace the application's approved frozen models.

## 4. KPI 1: Late-delivery risk

The recovered KPI 1 training script is:

    model_training_reconstruction/train_predictive_models.py

The supplied chronological partitions are:

    model_training_reconstruction/kpi1_split_recovery/train_po_review.csv
    model_training_reconstruction/kpi1_split_recovery/validation_po_review.csv
    model_training_reconstruction/kpi1_split_recovery/test_po_review.csv
    model_training_reconstruction/kpi1_split_recovery/chronological_split_report.json

To reproduce training without overwriting the application's frozen
models, run from the repository root:

    python model_training_reconstruction/train_predictive_models.py --split-dir model_training_reconstruction/kpi1_split_recovery --output-dir model_training_reconstruction/kpi1_reproduction_local

The training procedure compares a historical baseline, logistic
regression, and random forest classification.

Previously reproduced development-validation results:

| Approach | PR-AUC | Brier score |
| --- | ---: | ---: |
| Historical baseline | 0.2333 | 0.1789 |
| Logistic regression | 0.3126 | 0.1744 |
| Random forest | 0.3300 | 0.1727 |

The recovered feature-audit and partition-generation scripts are also
retained. Their historical source files and parameters should be
reviewed before regenerating partitions.

Reproduced metrics do not establish byte-for-byte equivalence
between newly trained models and approved frozen artifacts.

## 5. KPI 2: Incremental shortage

The KPI 2 reconstruction script is:

    model_training_reconstruction/train_kpi2_reconstructed.py

Run:

    python model_training_reconstruction/train_kpi2_reconstructed.py

The script verifies the recovered training and validation datasets
against expected SHA-256 hashes.

Previously reproduced historical Random Forest validation MAE:

    1.576821064835 shortage units

This is a reconstruction of the historical training procedure,
not the recovered original source script.

The final selected KPI 2 approach includes a cumulative-maximum
scenario correction. Its reported development-validation MAE is
1.5778 units, as documented in the model evaluation report.

## 6. KPI 3: Emergency procurement premium

The KPI 3 reconstruction script is:

    model_training_reconstruction/train_kpi3_reconstructed.py

Run:

    python model_training_reconstruction/train_kpi3_reconstructed.py

The script verifies the recovered datasets against expected
SHA-256 hashes.

Previously reproduced historical direct-model validation MAE:

    46.638397659718 currency units

This reconstructs the historical Gradient Boosting direct-model
procedure, not its original source script.

The final selected KPI 3 method calculates emergency premium from
corrected predicted shortage and nonnegative unit-cost premium.

Its reported development-validation MAE is 20.9233 currency units.

The historical direct model and final chained method must not be
treated as interchangeable.

## 7. Existing validation evidence

The Week 12 validation package is located in:

    validation/week12/

It contains validation matrices, memos, supporting scripts,
reconciliation reports, screenshots, and demonstration materials.

The independent scenario arithmetic tests previously passed
12 of 12 checks.

These tests assess deterministic scenario arithmetic; they are
not independent predictive-model performance tests.

Historical release tests and their results are described in README.md.

## 8. Reproducibility limitations

- The data and target outcomes are synthetic.
- The predictive models emulate retrospective simulation outcomes.
- The application is not validated for real-world clinical decisions.
- Reported development-validation metrics are not independent-test metrics.
- The revised KPI 2 and KPI 3 methods have not been evaluated on the
  independent final-test partition.
- The reconstructed training procedures do not establish that newly
  trained model files are identical to the approved frozen models.
- The reorganized application has undergone local developer-led testing,
  but fresh-clone and independent clean-environment verification remain
  unconfirmed.
- Exact results may depend on the Python environment, package versions,
  random seeds, partition definitions, and numerical implementation.

For model-selection details, see [Model Evaluation and Selection](MODEL_EVALUATION_REPORT.md).
For data-sharing restrictions, see [Data and Model Sharing](DATA_SHARING.md).


## Optional reproduction of authenticated held-out evaluation

From the repository root, using the documented Python environment:

    python validation/week12/Predictive_Final_Evidence/reproduce_authenticated_heldout.py

This procedure authenticates the original test partition and all three
frozen models before evaluating KPI 2 and KPI 3.

It compares performance metrics and scenario-order violations with
the November 26 authenticated evaluation record.

No fitting, tuning or database modification is performed.
KPI 1 is authenticated but not independently rescored.

New reports are written outside the repository.

This portable procedure was prepared after the authenticated
evaluation for final academic submission. It is not the original
November 26 evaluation script. Its execution status must be
distinguished from the existing authenticated evaluation evidence.

For optional synthetic-data regeneration and independent database
validation, see ../data_generation/README.md.
