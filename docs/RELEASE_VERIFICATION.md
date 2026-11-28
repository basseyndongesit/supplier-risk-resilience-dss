# GitHub Release Verification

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


## Reorganized three-screen application — local verification

Status: Work in progress on the local `repository-reorganization` branch.
The reorganized release has not yet been committed, pushed, or verified
through a fresh clone.

### Completed local checks

- Active entry point: `app/app_3screen_week12_filters.py`.
- Supporting application modules are organized under `src/`.
- The relocated Python files passed syntax checks.
- The three-screen application was launched and reviewed interactively.
- The relocated synthetic SQLite database passed its integrity check.
- Copied database and frozen-model assets matched their source SHA-256 hashes.
- Frozen predictive models loaded successfully from their relocated paths.
- The independent scenario-arithmetic suite passed 12/12 targeted tests.
- The original Week 12 validation evidence remains preserved.

These checks do not establish real-world predictive validity or
independent final-test evaluation.

### Verification required before publication

- Review all staged changes and confirm excluded private files.
- Recheck application startup and essential workflows.
- Verify Git LFS tracking and approved asset hashes.
- Commit and publish only after project-owner approval.
- Confirm remote Git LFS uploads and successful fresh-clone retrieval.
- Verify application startup from the published release.

The historical verification records below apply to earlier releases
and must not be interpreted as verification of this reorganized release.

## Historical nine-screen application verification

The earlier nine-screen application used `app_w11.py` as its entry point.

### Development-validation evidence

- KPI 1: Original frozen random forest retained after the calibration candidate did not improve validation metrics.
- KPI 2: Cumulative-maximum correction selected; scenario-order violations reduced from 726 to 0.
- KPI 3: Chained premium method selected; development-validation MAE reduced from 46.6384 to 20.9233 currency units.
- Development-validation evidence: `evaluation/kpi1_validation_consolidated.json` and `evaluation/kpi23_validation_selection.json`.
- Approved report: `docs/MODEL_EVALUATION_REPORT.md`.
- Independent final-test partition: not accessed during the current development-validation work.

### Application checks

- Python compilation and module-integration checks completed.
- Developer-led interactive review of Screens 6, 7, and 8 completed.
- No independent participant usability study has been completed.
- The revised KPI 2 and KPI 3 methods have not undergone independent final-test evaluation.
- The historical release manifest and original application modules remain preserved.

### Historical nine-screen application startup

From the repository root, with dependencies installed:

    python -m streamlit run app_w11.py

The historical release verification and publication records below remain applicable to the earlier release. They do not constitute a new publication or fresh-clone verification of the current application.

## Completed local validation

- W10.4B functional testing: 12/12 PASS
- W10.4C verification: 17 PASS, 0 FAIL, 3 NOT_EVALUATED
- W10.5 static release checker: 29 PASS, 0 FAIL
- Clean-environment dependency installation: PASS
- Nine-screen Streamlit runtime testing: PASS
- Four approved core artifact SHA256 checks: PASS
- Release manifest verification: 37/37 PASS
- Decision_Records table: 0 rows
- Git LFS configured for the SQLite database and three models

These results were reported from local project-owner testing.

## GitHub publication requirements

1. Confirm public data and model sharing authorization.
2. Exclude private decision records and credentials.
3. Verify approved release file hashes.
4. Update documentation for GitHub.
5. Verify Git LFS tracking.
6. Review the files staged for commit.
7. Push to a public GitHub repository.
8. Confirm that Git LFS objects uploaded successfully.
9. Verify public repository access.
10. Verify that a fresh clone retrieves the required assets.

## Historical initial-release application startup

Use Python 3.13 from the repository root.

    py -3.13 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m streamlit run app_w10_4b.py

## Research limitations

This academic prototype uses synthetic procurement data.
It is not validated for operational clinical procurement.
Predictions and what-if scenarios do not establish causation.

Do not publish decision_records_local.db or human decision records.

## Publication status

Local validation completed.
GitHub publication completed successfully.
Repository: https://github.com/basseyndongesit/supplier-risk-resilience-dss
Published release commit: 82a8b5e0f2732d20eab43da556d69bb2aae1bbd7
Git LFS upload: 4/4 assets successful.
Fresh-clone retrieval: 4/4 assets successful.
SHA-256 verification: 4/4 assets PASS.
Fresh-clone working directory: clean.
Public access without signing in: confirmed.
The initial clone reported a security warning involving the standard Git LFS post-checkout hook. Subsequent working-tree and asset-integrity checks passed.
