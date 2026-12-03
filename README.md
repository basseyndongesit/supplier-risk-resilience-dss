# Supplier Risk & Resilience Decision Support System


## Final research report and validation status

**Validation checkpoint: November 27, 2026**

| Validation status | Count |
| --- | ---: |
| Pass | 26 |
| Partial pass | 2 |
| Not tested | 0 |
| Reported pass rate | 92.9% |

### Final deliverables

- [Final Research Report](docs/Supplier_DSS_Final_Report_2026-11-27.docx)
- [Reconciled Validation Matrix](validation/week12/Supplier_DSS_Validation_Matrix_2026-11-27.xlsx)
- [Validation Memo](validation/week12/Supplier_DSS_Validation_Memo_2026-11-27.docx)
- [Week 12 Validation Evidence](validation/week12/)
- [Week 12 Demonstration Materials](validation/week12/demonstration/)

The reconciled status reflects the original 28-test acceptance
criteria and subsequent evidence reviews. The external participant
passes for T03, T15 and T18 are project-owner reported; original
participant scoring and observation records remain to be attached.

### Outstanding validation limitations

| Test | Limitation | Future corrective action |
| --- | --- | --- |
| T08 | Valid historical and boundary calculations passed, but six invalid low-level simulator inputs were not explicitly rejected. | Add input guards, independently verify scenario arithmetic, and regression-test valid outputs in an isolated environment. |
| T23 | Earlier independent structural validation reported no failed checks, but some applicable rules and data-quality coverage remain unevaluated. | Extend independent range, missingness, structural and cross-variable validation coverage. |

Following faculty guidance on November 27, 2026, these tests remain
partial passes. The existing synthetic database and frozen models
are retained to avoid unintended downstream consequences.
Any subsequent remediation should be documented separately.

### Authenticated held-out predictive evaluation

On November 26, 2026, the original regression held-out dataset
and frozen model artifacts were authenticated using SHA-256 hashes.
The evaluation used 29,160 scenario rows, representing 9,720
PO-review groups and 5,392 distinct purchase orders.

| Metric | KPI 2: Incremental shortage | KPI 3: Emergency premium |
| --- | ---: | ---: |
| Zero baseline MAE | 7.7370 | 93.2906 |
| Original model MAE | 1.6366 | 38.0622 |
| Revised method MAE | 1.6381 | 19.3527 |
| Revised scenario-order violations | 0 | 0 |

KPI 2 uses cumulative-maximum correction of frozen random forest
predictions. KPI 3 uses corrected predicted shortage multiplied by
the nonnegative unit-cost premium.

The correction slightly increases KPI 2 MAE while eliminating
scenario-order violations. The revised chained KPI 3 method reduces
MAE by approximately 49.2% relative to the direct model.

The original held-out partition was evaluated without retraining
or tuning. Related historical evaluation evidence was previously
examined; this is not a newly collected, untouched prospective test.

KPI 1 retains its frozen, uncalibrated classifier. Its artifact
integrity was verified, but this regression evaluation did not
independently rescore the classifier.

See [Authenticated Predictive Evaluation Evidence](validation/week12/Predictive_Final_Evidence/).

All predictive results remain limited to synthetic data and
simulated outcomes. They do not establish operational effectiveness,
calibrated probabilities, causal effects or real-world savings.

## Evaluation Report

**[Week 11 Evaluation Report ? Model Validation and Application Testing](docs/WEEK_11_EVALUATION_REPORT.md)**

This report documents the evaluation design, data-leakage checks, model performance and baseline comparisons, attempted improvements, final model-selection decisions, developer-led application testing, and remaining limitations.

**Three-screen research prototype | Synthetic healthcare procurement data | Human-in-the-loop**

## Research report and application demonstration

The following materials accompany the research prototype:

- **[Week 10 Progress Report](docs/Progress_Report.docx):** Documents the research purpose, predictive models, evaluation evidence, application functionality, and limitations.
- **[Application Demonstration Video](media/Demonstration_Video.mp4):** Recorded walkthrough of the earlier Streamlit release.
- **[Consolidated Model Evaluation and Selection Report](docs/MODEL_EVALUATION_REPORT.md):** Documents the current development-validation results and model-selection decisions.

These materials document a research prototype using synthetic data. The application and its predictions are not validated for real-world clinical or procurement decisions.

## Final artifact documentation

The following materials support review, execution, and evaluation
of the final research prototype:

| Resource | Description |
| --- | --- |
| [Reproducibility and Execution Guide](docs/REPRODUCIBILITY.md) | Environment setup, application execution, recovered model-training procedures, and reproducibility limitations. |
| [Data Dictionary](docs/DATA_DICTIONARY.md) | Synthetic database tables, columns, relationships, and analytical definitions. |
| [Data and Model Sharing](docs/DATA_SHARING.md) | Public synthetic assets, publication authorization, and restricted local data. |
| [Model Evaluation and Selection](docs/MODEL_EVALUATION_REPORT.md) | Predictive evaluation, model-selection rationale, and limitations. |
| [Week 12 Validation Evidence](validation/week12/) | Functional validation materials, evidence, and supporting documentation. |
| [Recovered Model Training Materials](model_training_reconstruction/) | KPI 1 training recovery and reconstructed KPI 2/3 procedures. |
| [Recovered Training Datasets](w10_2a_recovery/) | Chronological datasets and partition manifest. |

The recovered training materials are provided for reproducibility
and do not replace the frozen models used by the application.

## Purpose and intended use

This three-screen Streamlit application helps a supply or inventory manager monitor supplier purchase-order risk, review retrospective shortage scenarios, examine predictive KPI estimates, and record human decisions. It is an academic research prototype based on synthetic healthcare procurement data, not a clinically or operationally validated decision system. Model predictions and what-if changes are not causal effects.

## Quick start (Windows PowerShell)
Use Python 3.13 with a clean virtual environment. From the release folder:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app/app_3screen_week12_filters.py
```

Python 3.13 was used in the project's local testing. The reorganized three-screen application has been launched and interactively checked using the approved synthetic database and frozen model artifacts. A fresh-clone installation and three-screen navigation check were documented during Week 12 validation (T27). The subsequent predictive-ranking wording revision was tested locally.

The earlier nine-screen release passed a separate clean-environment installation and runtime test. That historical result should not be treated as verification of the reorganized application.

## Required application assets

- `app/app_3screen_week12_filters.py`: current three-screen Streamlit entry point.
- `src/`: supporting modules for operational review, predictive scoring, scenarios, explanations, and decision support.
- `data/supplier_risk.db`: approved synthetic SQLite database.
- `models/frozen/random_forest.joblib`: KPI 1 frozen classifier.
- `models/frozen/kpi2_shortage_validation_selected.joblib`: KPI 2 frozen regressor.
- `models/frozen/kpi3_emergency_premium_validation_selected.joblib`: KPI 3 frozen direct-premium regressor used in historical model evaluation and applicable scoring paths.
- `models/frozen/model_lock_manifest.json`: frozen-model metadata.
- `data/validation.csv`: validation reference data used for on-demand explanations.
- `requirements.txt`: Python dependency specification.

The reorganized application uses these paths by default. Historical release files and their original paths are retained separately for provenance and reproducibility. If an asset is withheld for sharing reasons, authorized access instructions are required; missing assets may prevent full application functionality.

## Three KPIs and models

The current application presents three complementary indicators:

| KPI | Selected approach | Development-validation finding | Decision relevance |
| --- | --- | --- | --- |
| 1. Late-delivery risk | Original frozen random forest classifier | ROC-AUC 0.6201; PR-AUC 0.3300; calibration candidate rejected | Prioritize supplier follow-up |
| 2. Incremental shortage | Frozen random forest with cumulative-maximum correction | MAE 1.5778 units; scenario-order violations reduced from 726 to 0 | Assess potential inventory exposure |
| 3. Emergency procurement premium | Corrected predicted shortage multiplied by nonnegative unit-cost premium | MAE 20.9233 currency units; 55.14% lower than original direct-model validation MAE | Assess potential additional purchasing cost |

These are **development-validation results**, not new independent final-test results.

The earlier release reported independent-test results of ROC-AUC 0.608 for KPI 1, MAE 1.6366 units for KPI 2, and MAE 38.06 currency units for the direct KPI 3 model. It also reported MAE 19.33 currency units for a separate chained KPI 3 estimate. Those historical results are distinct from the authenticated held-out evaluation of the revised regression methods completed on November 26, 2026, reported above.

For the evaluation methodology, model-selection rationale, comparison metrics, and limitations, see the **[Consolidated Model Evaluation and Selection Report](docs/MODEL_EVALUATION_REPORT.md)**.

The underlying machine-readable development-validation evidence is retained in:

- `evaluation/kpi1_validation_consolidated.json`
- `evaluation/kpi23_validation_selection.json`

## Three-screen workflow

1. **Overview & Risk Monitoring**
   - Weekly Risk Review
   - Supplier Details
   - Integrated Dashboard

2. **Predictive Analytics & What-If Scenarios**
   - Scenario Comparison
   - Predictive Ranking
   - Interactive What-If
   - Model Evidence

3. **Management Insights & Decision Records**
   - Management Review
   - Decision Records

The application combines stored historical assessments, predictive analysis, and human decision support. What-if predictions are hypothetical comparisons and do not automatically change stored operational assessments or human decisions.

Global feature importance and local reference-based sampled feature contributions are separate forms of evidence. These explanations do not establish causation.

## Historical release testing and verification evidence

The results below document testing of earlier application releases. They are retained for provenance and should not be interpreted as a complete regression test of the reorganized three-screen application.

- W10.4B manual functional tests FT-38 through FT-49: **12/12 PASS**, as reported by the project owner.
- W10.4C local automated verification: **17 PASS, 0 FAIL, 3 NOT_EVALUATED**, including 16 unit tests passing; the unevaluated items concerned manual UI, release publication, and report review.
- W10.5 release static checker: **29 PASS, 0 FAIL**, including four approved artifact SHA-256 matches, required file presence, and Python syntax checks.
- Staged application browser retest: project owner confirmed Screens 5, 6 (KPI 1 what-if), and 8 (on-demand explanation) worked after adding the model-lock manifest and validation reference CSV.
- Release hygiene scan: no local decision database, `__pycache__`, `.pyc`, or virtual-environment files detected at the time of the reported check.

The project owner previously confirmed a successful clean-environment installation and nine-screen runtime test for the earlier release. Public GitHub access, fresh-clone retrieval, and SHA-256 verification of all four Git LFS assets have been completed successfully. To rerun the included regression tests from the release root:

```powershell
python -m unittest -v test_w10_4b test_w10_3b4 test_w10_3b3b_on_demand
```

## Current application verification

The reorganized three-screen Streamlit application has passed local Python syntax checks and developer-led interactive testing of all three screens using the approved synthetic SQLite database and frozen model artifacts. The relocated application and supporting modules passed syntax checks.

The Week 12 independent scenario arithmetic tests passed **12/12 (0 FAIL)**. The original test report is retained in `validation/week12/evidence/`, with reproducibility rerun reports in `validation/week12/reproducibility/`. These tests verify scenario arithmetic and must not be interpreted as independent predictive-model performance evaluation.

Week 12 validation included fresh-clone execution, automated checks, browser testing, authenticated held-out regression evaluation, and external user evaluation. The reported participant task passes remain subject to attachment of the original scoring and observation records.

## Data, decisions, and interpretation limitations
- The database and operational scenarios are synthetic; results should not be used to direct actual clinical procurement without further validation.
- KPI 1 discrimination is modest and its probabilities are not calibrated.
- KPI 2/3 targets derive from retrospective simulation; they do not establish real-world generalizability.
- Importance and local contributions are noncausal and may vary with correlated features and the selected explanation reference.
- Previously documented limitations in receipt timing/attribution, feature provenance, and uncertainty coverage remain.
- Human decisions are recorded separately in a local companion database (`decision_records_local.db`) created at runtime. **Do not publish that database** or real decision records.


## Original data generation and independent validation

The original synthetic-data generator, approved specifications,
independent validator and historical validation reports are available in:

- [Data generation and validation guide](data_generation/README.md)
- [Original generator](data_generation/generate_supplier_risk.py)
- [Independent database validator](data_generation/supplier_risk_validator_v1_2.py)
- [Generation metadata and original validation reports](data_generation/supplier_risk_output/)
- [Approved data generation specification](data_generation/Supplier_Risk_DSS_Data_Generation_Rules_APPROVED_v1_1.md)
- [Database validation specification](data_generation/Supplier_Risk_DSS_Database_Validation_Rules_Specification_v1_0.md)
- [Historical MVP source](archive/original_mvp/)

The approved database and frozen models remain authoritative for
the final prototype. Regeneration and retraining are optional.

Additional recovered functional evidence:

- [T02 batch validation](validation/week12/T02_Evidence/)
- [T04 independent filter validation](validation/week12/T04_Evidence/)
- [T05 source-label audit](validation/week12/T05_Source_Evidence/)
- [T08 simulator validation](validation/week12/T08_Evidence/)

See the reproducibility guide for optional analytical reproduction.


## Early project development — Weeks 1–6

The original pre-implementation research deliverables document
the evolution of the project from initial ideas and literature
review to project selection, data sourcing, data synthesis
planning and interface design.

- [Project development archive — Weeks 1–6](docs/project_development/README.md)

These historical documents preserve the earlier research
decisions and proposed designs. The final research report and
technical documentation describe the implemented system.
