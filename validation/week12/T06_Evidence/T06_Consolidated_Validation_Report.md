# T06 — Consolidated KPI1 Validation Evidence and Acceptance Review

**Scope:** Frozen Random Forest late-delivery risk model, existing synthetic validation partition. **No retraining, generator changes, database changes, or final-test evaluation.**

## Acceptance criterion
The existing validation matrix states: “Record discrimination, calibration, baseline and costly-error/subgroup evidence.” The test procedure also calls for an audit of partition, confusion costs, baseline, leakage, calibration, and missing-history behavior.

## Source and integrity
- Source predictions: `validation_predictions(2).csv` (9,751 rows; 2,275 late outcomes, 7,476 on-time outcomes; 0 duplicate PO/review pairs; 0 missing values).
- Source SHA-256: `b8771b185914b468faf15cd4cf886e972756bd2b7f0bc4ddaa537641ee7c569b`.
- Evaluation documentation: `evaluation/kpi1_validation_consolidated.json` and `predictive_model_lock/model_lock_manifest.json` in `Supplier_Risk_DSS_GitHub_Update.zip`.
- Supplier subgroup and threshold analyses: `T06_supplier_subgroup_results.csv`, `T06_threshold_error_tradeoffs.csv`.

## Recomputed validation metrics

| Model | ROC-AUC | PR-AUC | Brier (lower better) | Log loss (lower better) |
|---|---:|---:|---:|---:|
| Historical baseline | 0.5000 | 0.2333 | 0.1789 | 0.5433 |
| Logistic regression | 0.6079 | 0.3126 | 0.1744 | 0.5306 |
| Frozen random forest | 0.6201 | 0.3300 | 0.1727 | 0.5259 |

The frozen Random Forest exceeds both historical and logistic benchmarks on these validation metrics. This does not imply strong discrimination or calibration.

## Calibration and model selection
The documented calibration candidate was rejected because it performed worse than the frozen Random Forest on ROC-AUC, PR-AUC, Brier, and log loss. The frozen model is **uncalibrated**; its percentages must not be presented as validated operational probabilities. Brier and log loss measure probabilistic prediction quality but do not by themselves prove calibration. The source report notes imperfect higher-risk decile calibration.

## Error tradeoffs and supplier subgroups
At the illustrative 0.50 threshold, the model has TN=7,425, FP=51, FN=2,215, TP=60. Recall for actual late deliveries is 60/2,275 = 2.64%. Lower thresholds increase detection but also false alerts. Thresholds 0.20/0.30/0.40/0.50 were examined; none is an approved operational policy. Actual economic costs of false alerts and missed late deliveries cannot be established without validated cost inputs.

Supplier-level analysis covers 100 suppliers matched to all 9,751 predictions. ROC-AUC is evaluable for 97 suppliers with both outcome classes; it is undefined for three single-class subgroups. Subgroup metrics are descriptive and potentially unstable at small sample sizes.

## Partition, leakage and missing-history audit
- The frozen model manifest states training used the original training partition; selection used validation data; independent test was not accessed. This is a documented process claim, **not an independently reconstructed full leakage audit**.
- The calibration report records development cutoff 2025-08-31, 20,372 model-fit rows, 7,465 calibration rows, and 197 excluded crossover POs. It reports feature consistency PASS.
- Repeated reviews of the same PO may be statistically dependent. Outcome-maturity filtering may introduce selection bias; these are explicitly retained limitations.
- Supplier-history missingness: five training rows (four distinct POs), **zero validation rows**. Predictive reliability for missing-history cases is **NOT EVALUABLE** and must not be claimed.
- No independent final-test evaluation was performed or required for the documentation-only acceptance criterion. The final-test partition remains reserved.

## Acceptance decision
**T06 — PASS for documentation and validation-evidence completeness**, conditional on attaching this report and its underlying evidence to the matrix. All categories explicitly listed in the acceptance criterion have documented results, including negative/unevaluable findings. This does **not** mean the model is operationally validated, adequately calibrated, or proven reliable for missing-history cases.

**Suggested matrix limitation:** “Synthetic-only validation; limited discrimination; uncalibrated probabilities; substantial false negatives at 0.50; subgroup instability; missing-history reliability not evaluable; full leakage audit and final independent test not established. No operational threshold approved.”

**Suggested matrix evidence:** `T06_Consolidated_Validation_Report.md`; `T06_Consolidated_Metrics.csv`; `validation_predictions(2).csv`; `T06_supplier_subgroup_results.csv`; `T06_threshold_error_tradeoffs.csv`; `evaluation/kpi1_validation_consolidated.json`; `predictive_model_lock/model_lock_manifest.json`.
