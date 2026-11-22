"""Reconstructed KPI3 direct-model training — not the original source script."""

from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "w10_2a_recovery"

EXPECTED_HASHES = {
    "train": "6999f1e58a434a874d1a5f078415d7af2aa3a843f93ef8cabb0e123ab8eb00f8",
    "validation": "437f39ee48abcb9e4d383d13803cdf81c304c7944e24b3c1b8959e89125c74c5",
}

NUMERIC = [
    "Order_Quantity", "Planned_Lead_Days", "Days_To_Promise",
    "Review_Month", "Delay_Scenario_Days",
    "Available_Inventory_at_review", "Safety_Stock_Level_at_review",
    "Demand_SMA_30d", "Supplier_Completed_90d",
    "Supplier_Late_Rate_90d", "Supplier_History_Missing",
    "Normal_Unit_Cost", "Emergency_Unit_Cost", "Unit_Cost_Premium",
]

CATEGORICAL = [
    "Supplier_Type", "Item_Category", "Item_Criticality"
]

FEATURES = [
    "Order_Quantity", "Planned_Lead_Days", "Days_To_Promise",
    "Supplier_Type", "Item_Category", "Item_Criticality",
    "Review_Month", "Delay_Scenario_Days",
    "Available_Inventory_at_review", "Safety_Stock_Level_at_review",
    "Demand_SMA_30d", "Supplier_Completed_90d",
    "Supplier_Late_Rate_90d", "Supplier_History_Missing",
    "Normal_Unit_Cost", "Emergency_Unit_Cost", "Unit_Cost_Premium",
]

TARGET = "Estimated_Emergency_Procurement_Cost"
EXPECTED_MAE = 46.63839765971776


def load_verified_partition(name):
    path = DATA / f"{name}.csv"
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual_hash != EXPECTED_HASHES[name]:
        raise RuntimeError(f"{name} dataset SHA-256 mismatch")
    return pd.read_csv(path)


def build_pipeline():
    preprocessing = ColumnTransformer(
        transformers=[
            (
                "numeric",
                SimpleImputer(strategy="median", add_indicator=True),
                NUMERIC,
            ),
            (
                "categorical",
                Pipeline([
                    ("fill", SimpleImputer(strategy="most_frequent")),
                    ("onehot", OneHotEncoder(
                        handle_unknown="ignore",
                        sparse_output=False,
                    )),
                ]),
                CATEGORICAL,
            ),
        ],
        sparse_threshold=0,
    )

    return Pipeline([
        ("prep", preprocessing),
        ("model", HistGradientBoostingRegressor(
            max_iter=180,
            learning_rate=0.07,
            max_leaf_nodes=20,
            min_samples_leaf=40,
            l2_regularization=2.0,
            random_state=84735,
        )),
    ])


def main():
    train = load_verified_partition("train")
    validation = load_verified_partition("validation")

    model = build_pipeline()

    print("Training KPI3 reconstructed Gradient Boosting model...")
    model.fit(train[FEATURES], train[TARGET])

    raw_predictions = model.predict(validation[FEATURES])
    predictions = np.maximum(raw_predictions, 0)
    mae = mean_absolute_error(validation[TARGET], predictions)

    print(f"Training rows: {len(train)}")
    print(f"Validation rows: {len(validation)}")
    print(f"Negative raw predictions: {int((raw_predictions < 0).sum())}")
    print(f"Reconstructed clipped MAE: {mae:.12f}")
    print(f"Original reported MAE: {EXPECTED_MAE:.12f}")
    print(f"Absolute difference: {abs(mae - EXPECTED_MAE):.12f}")

    if not np.isclose(mae, EXPECTED_MAE, rtol=0, atol=1e-9):
        raise RuntimeError("KPI3 validation MAE does not match original")

    print("PASS: KPI3 validation MAE reproduced.")
    print("No model artifacts were written.")


if __name__ == "__main__":
    main()
