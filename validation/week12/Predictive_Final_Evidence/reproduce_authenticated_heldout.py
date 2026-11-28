"""Reproduction of the authenticated November 26, 2026 evaluation.

Prepared for final academic submission.
Uses frozen models and the original hash-verified test partition.
No training, tuning or database modification.
"""

import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn

ROOT = Path(__file__).resolve().parents[3]

EVIDENCE = ROOT / "validation/week12/Predictive_Final_Evidence"

REFERENCE = EVIDENCE / "Authenticated_Heldout_Evaluation_20261126_075632.json"

TEST = ROOT / "w10_2a_recovery/test.csv"

MODELS = {
    "kpi1": ROOT / "models/frozen/random_forest.joblib",
    "kpi2": ROOT / "models/frozen/kpi2_shortage_validation_selected.joblib",
    "kpi3": ROOT / "models/frozen/kpi3_emergency_premium_validation_selected.joblib",
}

def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def metrics(y, p):
    error = p - y
    positive = y > 0

    return {
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error ** 2))),
        "bias": float(np.mean(error)),
        "p90_abs_error": float(np.quantile(np.abs(error), .9)),
        "positive_only_mae": float(
            np.mean(np.abs(error[positive]))
        ) if positive.any() else None,
    }

def violations(p):
    return int(
        (np.diff(p.reshape(-1, 3), axis=1) < -1e-9)
        .any(axis=1).sum()
    )

def main():
    reference = json.loads(REFERENCE.read_text(encoding="utf-8"))

    require(
        sha256(TEST) == reference["test_sha256"],
        "Original test partition hash mismatch"
    )

    for name, path in MODELS.items():
        require(
            sha256(path) == reference["model_hashes_verified"][name],
            f"Frozen model hash mismatch: {name}"
        )

    df = pd.read_csv(TEST)

    df = df.sort_values(
        ["Review_Date", "PO_ID", "Delay_Scenario_Days"]
    ).reset_index(drop=True)

    groups = df.groupby(["PO_ID", "Review_Date"])

    require(len(df) == reference["test_rows"], "Row count mismatch")
    require(groups.ngroups == reference["test_groups"], "Group count mismatch")

    require(
        df.PO_ID.nunique() == reference["test_unique_pos"],
        "Distinct PO count mismatch"
    )

    require(
        groups.Delay_Scenario_Days.agg(tuple)
        .map(lambda x: x == (3, 5, 7)).all(),
        "Invalid scenario groups"
    )

    # Only load authenticated project model artifacts.
    a = joblib.load(MODELS["kpi2"])
    b = joblib.load(MODELS["kpi3"])

    p2 = np.maximum(
        0, np.asarray(a["model"].predict(df[a["features"]]), float)
    )

    p3 = np.maximum(
        0, np.asarray(b["model"].predict(df[b["features"]]), float)
    )

    require(
        np.isfinite(p2).all() and np.isfinite(p3).all(),
        "Nonfinite model predictions"
    )

    p2r = np.maximum.accumulate(
        p2.reshape(-1, 3), axis=1
    ).reshape(-1)

    premium = df.Unit_Cost_Premium.to_numpy(dtype=float)

    require(
        np.isfinite(premium).all() and (premium >= 0).all(),
        "Invalid cost premiums"
    )

    p3chain = p2 * premium
    p3r = p2r * premium

    y2 = df.Incremental_Shortage_Units.to_numpy(dtype=float)
    y3 = df.Estimated_Emergency_Procurement_Cost.to_numpy(dtype=float)

    zero = np.zeros(len(df))

    result = {
        "test_partition_status": "ORIGINAL_HASH_VERIFIED",
        "test_sha256": sha256(TEST),
        "model_hashes_verified": {
            name: sha256(path) for name, path in MODELS.items()
        },
        "sklearn_version": sklearn.__version__,
        "test_rows": len(df),
        "test_groups": groups.ngroups,
        "test_unique_pos": int(df.PO_ID.nunique()),
        "test_date_range": [
            df.Review_Date.min(), df.Review_Date.max()
        ],
        "kpi2_zero_baseline": metrics(y2, zero),
        "kpi2_original": metrics(y2, p2),
        "kpi2_revised": metrics(y2, p2r),
        "kpi3_zero_baseline": metrics(y3, zero),
        "kpi3_original_direct": metrics(y3, p3),
        "kpi3_original_chained": metrics(y3, p3chain),
        "kpi3_revised_chained": metrics(y3, p3r),
        "kpi2_original_order_violations": violations(p2),
        "kpi2_revised_order_violations": violations(p2r),
        "kpi3_direct_order_violations": violations(p3),
        "kpi3_revised_order_violations": violations(p3r),
    }

    for delay in (3, 5, 7):
        mask = df.Delay_Scenario_Days.eq(delay).to_numpy()

        result[f"delay_{delay}"] = {
            "n": int(mask.sum()),
            "kpi2_revised": metrics(y2[mask], p2r[mask]),
            "kpi3_revised": metrics(y3[mask], p3r[mask]),
        }

    mismatches = []

    def compare(actual, expected, key):
        if isinstance(expected, dict):
            for name, value in expected.items():
                compare(actual[name], value, f"{key}.{name}")
        elif isinstance(expected, float):
            if not np.isclose(actual, expected, rtol=1e-8, atol=1e-8):
                mismatches.append(key)
        elif actual != expected:
            mismatches.append(key)

    for key in result:
        if key != "sklearn_version":
            compare(result[key], reference[key], key)

    result["reference_mismatches"] = mismatches
    result["status"] = "PASS" if not mismatches else "REVIEW"

    result["scope"] = (
        "Reproduction of frozen regression evaluation. "
        "No retraining or tuning. KPI1 integrity only; "
        "synthetic outcomes, not operational validation."
    )

    out = ROOT.parent / "Supplier_DSS_Reproduction_Results"
    out.mkdir(exist_ok=True)

    from datetime import datetime

    destination = out / (
        "Heldout_Reproduction_"
        + datetime.now().strftime("%Y%m%d_%H%M%S")
        + ".json"
    )

    with destination.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, allow_nan=False)

    print(json.dumps(result, indent=2))
    print(f"Report: {destination}")

    if mismatches:
        raise SystemExit(1)

if __name__ == "__main__":
    main()