# Supplier Risk & Resilience Decision Support System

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


## Evaluation Report

**[Week 11 Evaluation Report ? Model Validation and Application Testing](../../docs/WEEK_11_EVALUATION_REPORT.md)**

This report documents the evaluation design, data-leakage checks, model performance and baseline comparisons, attempted improvements, final model-selection decisions, developer-led application testing, and remaining limitations.

**Three-screen research prototype | Synthetic healthcare procurement data | Human-in-the-loop**

## Research report and application demonstration

The following materials accompany the research prototype:

- **[Week 10 Progress Report](../../docs/Progress_Report.docx):** Documents the research purpose, predictive models, evaluation evidence, application functionality, and limitations.
- **[Application Demonstration Video](demonstration/Final_DSS_Validation_Demonstration.mp4):** Final Week 12 demonstration of the three-screen application and validation findings.
- **[Consolidated Model Evaluation and Selection Report](../../docs/MODEL_EVALUATION_REPORT.md):** Documents the current development-validation results and model-selection decisions.

These materials document a research prototype using synthetic data. The application and its predictions are not validated for real-world clinical or procurement decisions.

## Purpose and intended use
This three-screen Streamlit application helps a supply or inventory manager review supplier purchase-order risk, retrospective shortage scenarios, predictive KPI estimates, and human decisions. It is an academic prototype based on synthetic data, not a clinically or operationally validated decision system. Model predictions and what-if changes are not causal effects.

## Quick start (Windows PowerShell)
Use Python 3.13 with a clean virtual environment. From the release folder:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m streamlit run app/app_3screen_week12_filters.py
```

The listed Python version reflects the previously tested local environment. **A separate clean-environment installation and nine-screen runtime test were completed for an earlier release; a fresh-install test of the updated three-screen entry point is not yet documented.** If `py -3.13` is unavailable, install a compatible Python version before running these commands. Do not use the original project's virtual environment as proof of clean-install reproducibility.

## Required release assets
- `app/app_3screen_week12_filters.py`: active three-screen Streamlit entry point with supplier/item filters. Its supporting Python modules are organized under `src/`. `app_3screen.py` is the earlier three-screen version. `app_w11.py` is the historical nine-screen entry point. Supporting modules include `w11_whatif.py`, `w11_model_evidence.py`, `w11_scenario_scoring.py`, and `w11_dashboard.py`. The previous application entry point, `app_w10_4b.py`, is retained for historical reproducibility.
- `data/supplier_risk.db`: approved synthetic SQLite database (approximately 159 MB).
- `models/frozen/random_forest.joblib`: KPI 1 frozen classifier.
- `models/frozen/kpi2_shortage_validation_selected.joblib`: KPI 2 frozen regressor.
- `models/frozen/kpi3_emergency_premium_validation_selected.joblib`: KPI 3 frozen direct-premium regressor.
- `models/frozen/model_lock_manifest.json`: model-lock metadata used by KPI 1.
- `data/validation.csv`: reference data needed for on-demand local explanation.
- `requirements.txt`: dependency specification; installation was tested in a separate clean Python environment.

Keep these relative paths unchanged. If a file is withheld for sharing reasons, supply authorized access instructions; a missing required asset prevents full functionality.

## Three KPIs and models

The current application presents three complementary indicators:

| KPI | Selected approach | Development-validation finding | Decision relevance |
| --- | --- | --- | --- |
| 1. Late-delivery risk | Original frozen random forest classifier | ROC-AUC 0.6201; PR-AUC 0.3300; calibration candidate rejected | Prioritize supplier follow-up |
| 2. Incremental shortage | Frozen random forest with cumulative-maximum correction | MAE 1.5778 units; scenario-order violations reduced from 726 to 0 | Assess potential inventory exposure |
| 3. Emergency procurement premium | Corrected predicted shortage multiplied by nonnegative unit-cost premium | MAE 20.9233 currency units; 55.14% lower than original direct-model validation MAE | Assess potential additional purchasing cost |

These are **development-validation results**, not new independent final-test results.

The earlier release reported independent-test results of ROC-AUC 0.608 for KPI 1, MAE 1.6366 units for KPI 2, and MAE 38.06 currency units for the direct KPI 3 model. It also reported MAE 19.33 currency units for a separate chained KPI 3 estimate. Those historical results do not constitute independent-test evaluation of the current revised methods.

For the evaluation methodology, model-selection rationale, comparison metrics, and limitations, see the **[Consolidated Model Evaluation and Selection Report](../../docs/MODEL_EVALUATION_REPORT.md)**.

The underlying machine-readable development-validation evidence is retained in:

- `evaluation/kpi1_validation_consolidated.json`
- `evaluation/kpi23_validation_selection.json`

## Current three-screen workflow
1. **Overview & Risk Monitoring:** Weekly Risk Review (management-review screening, supplier and item filters), Supplier Details, and Integrated Dashboard.
2. **Predictive Analytics & What-If Scenarios:** Stored 3/5/7-day scenario comparison, predictive ranking, interactive what-if analysis, and model evidence.
3. **Management Insights & Decision Records:** Management Review and a human-entered decision record. Decisions are saved separately from the synthetic source database.

The system supports three decisions: DR-01 identify purchase orders for management review; DR-02 compare delivery-delay scenarios; and DR-03 record a management response. Rule-based management-review flags and model-estimated late-delivery probabilities are different signals. Stored retrospective simulator outcomes are not observed losses or causal forecasts.

## Week 12–13 validation and submission evidence
The original November 2026 validation triage contained **28 tests: 5 Pass, 21 Partial Pass, and 2 Not Tested**.

The subsequent evidence-reconciled matrix records **15 Pass, 13 Partial Pass, and 0 Not Tested**, retaining all 28 tests and their original acceptance criteria. Partial Pass denotes incomplete acceptance-criterion evidence, not necessarily a software failure. A targeted script reported **28/28 checks passed**; that result does **not** mean all 28 matrix tests passed.

The updated supplier/item filters were demonstrated in Streamlit on 2026-10-09: Supplier 004 + Pharmacy Supplies Item 054 returned one matching PO (8138). The targeted database audit reported 60/60 SQL filter comparisons and 10/10 sampled screening reconciliations; full independent user-task accuracy and all browser combinations have not been established.

### Final Validation Demonstration

The final integrated demonstration presents the Supplier Risk Decision Support System's validation findings, covering all 28 tests in the validation matrix.

The recording includes the three-screen application workflow, the typical scenario (PO 4), the challenging scenario (PO 23938), predictive-model evidence, management decision recording, and outstanding limitations.

**[View or download the final demonstration video](demonstration/Final_DSS_Validation_Demonstration.mp4)**

The recording integrates the functional demonstration and validation-matrix walkthrough requirements.

### T21 — Verified typical end-to-end scenario (November 13, 2026)

**T21 changed from Partial Pass to Pass** after a live three-screen walkthrough using **PO 4**, historical review date **2024-12-26**. The order was located on Screen 1 and selected using the exact sidebar search value `4` (rather than `04`). Screen 2 displayed **2 baseline stockout days** and **5.33 units of baseline unmet demand**. The stored 3/5/7-day scenarios showed incremental shortages of **8.60 / 14.33 / 20.07 units** and emergency premiums of **$17.20 / $28.67 / $40.13**, matching the previously checked database results.

On Screen 3, a clearly marked **QA TEST** decision to **Contact supplier** was saved with a rationale. The decision appeared in the history and the tester confirmed that it remained visible after a browser refresh. This verifies the tested typical-case workflow in the current application environment; **it does not establish persistence across cloud redeployments or generalized user-task performance**. At the time of this T21-only verification, all other matrix statuses were unchanged; the later evidence reconciliation is documented separately below.

T21 evidence screenshots preserved under `validation/week12/evidence/screenshots/` (paths relative to the repository root):

- `T21_PO4_screen1_2024-12-26.png`
- `T21_PO4_screen2_scenarios.png`
- `T21_PO4_decision_saved_and_retrieved.png`

The revised KPI2/KPI3 held-out evaluation used a **reconstructed partition**, not a hash-identical replay of the original frozen test file. The revised KPI2 MAE was 1.6381 units versus 1.6366 for the original, with decreasing-shortage scenario groups reduced from 685 to zero. The revised chained KPI3 MAE was 19.3527 currency units versus 38.0622 for the original direct model. These results do not establish real-world generalizability.

**Validation documents:** The original Week 12 submission is preserved alongside the subsequent evidence-reconciled working documents. The audited versions remain subject to formal review and signoff.

- Original validation matrix: [Validation Matrix.xlsx](Validation%20Matrix.xlsx) — historical 5 Pass / 21 Partial Pass / 2 Not Tested.
- Original validation memo: [Validation Memo.docx](Validation%20Memo.docx).
- Evidence-reconciled matrix: [Supplier_DSS_Validation_Matrix_Evidence_Audited.xlsx](Supplier_DSS_Validation_Matrix_Evidence_Audited.xlsx) — 15 Pass / 13 Partial Pass / 0 Not Tested.
- Evidence-reconciled memo: [Supplier_DSS_Validation_Memo_Evidence_Audited.docx](Supplier_DSS_Validation_Memo_Evidence_Audited.docx).
- T21 screenshot evidence: [Screen 1 — PO 4](evidence/screenshots/T21_PO4_screen1_2024-12-26.png), [Screen 2 — scenarios](evidence/screenshots/T21_PO4_screen2_scenarios.png), and [decision saved and retrieved](evidence/screenshots/T21_PO4_decision_saved_and_retrieved.png).
- Validation evidence: [Database reconciliation](evidence/Week12_Database_Reconciliation.json), [final model and decision checks](evidence/Week12_Final_Model_and_Decision_Check_Report.json), [KPI 2/3 evidence audit](evidence/Week12_KPI23_Evidence_Audit.json), [UI/data reconciliation](evidence/Week12_UI_Data_Reconciliation_Result.json), and [independent scenario-arithmetic rerun](reproducibility/Week12_Scenario_Arithmetic_Test_Report_2026-11-21.json).
- Reproducible validation scripts: [validation reproduction](evidence/reproduce_validation.py), [end-to-end data checks](evidence/week12_end_to_end_data_checks.py), [independent scenario-arithmetic tests](evidence/week12_scenario_independent_tests.py), and [KPI 2/3 evidence audit](evidence/week12_kpi23_evidence_audit.py).
- Integrated demonstration recording: [Final DSS Validation Demonstration](demonstration/Final_DSS_Validation_Demonstration.mp4).

Preserve the original submission and its historical evidence. The original matrix and memo document **5 Pass / 21 Partial Pass / 2 Not Tested**; the subsequent evidence-reconciled working documents report **15 Pass / 13 Partial Pass / 0 Not Tested**, pending formal review and signoff. The separate **28/28 targeted automated checks** do not establish that all 28 validation-matrix tests passed. The approved synthetic dataset must not be overwritten by QA decision records.

**Release conclusion:** Suitable for classroom demonstration with disclosed limitations; not validated for live healthcare procurement or clinical operations.

## Testing and verification evidence
- W10.4B manual functional tests FT-38 through FT-49: **12/12 PASS**, as reported by the project owner.
- W10.4C local automated verification: **17 PASS, 0 FAIL, 3 NOT_EVALUATED**, including 16 unit tests passing; the unevaluated items concerned manual UI, release publication, and report review.
- W10.5 release static checker: **29 PASS, 0 FAIL**, including four approved artifact SHA-256 matches, required file presence, and Python syntax checks.
- Staged application browser retest: project owner confirmed Screens 5, 6 (KPI 1 what-if), and 8 (on-demand explanation) worked after adding the model-lock manifest and validation reference CSV.
- Release hygiene scan: no local decision database, `__pycache__`, `.pyc`, or virtual-environment files detected at the time of the reported check.

The project owner previously confirmed a successful clean-environment installation and nine-screen runtime test for the earlier release; this does not independently verify the new three-screen entry point. Public GitHub access, fresh-clone retrieval, and SHA-256 verification of all four Git LFS assets have been completed successfully. To rerun the included regression tests from the release root:

```powershell
python -m unittest -v test_w10_4b test_w10_3b4 test_w10_3b3b_on_demand
```

## Current application verification

The updated three-screen application has passed syntax checks and targeted developer-led tests. Five external questionnaire responses provide self-reported usability feedback, not independently observed task accuracy. Revised KPI 2 and KPI 3 methods were evaluated on a reconstructed held-out partition; the original frozen-file replay has not been established.

## Data, decisions, and interpretation limitations
- The database and operational scenarios are synthetic; results should not be used to direct actual clinical procurement without further validation.
- KPI 1 discrimination is modest and its probabilities are not calibrated.
- KPI 2/3 targets derive from retrospective simulation; they do not establish real-world generalizability.
- Importance and local contributions are noncausal and may vary with correlated features and the selected explanation reference.
- Previously documented limitations in receipt timing/attribution, feature provenance, and uncertainty coverage remain.
- Human decisions are recorded separately in a local companion database (`decision_records_local.db`) created at runtime. **Do not publish that database** or real decision records.
