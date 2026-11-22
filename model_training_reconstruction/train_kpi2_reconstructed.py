"""Reconstructed KPI2 training procedure — not the recovered original script."""

from pathlib import Path
import hashlib

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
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
]

TARGET = "Incremental_Shortage_Units"
EXPECTED_MAE = 1.5768210648349248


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
        ("model", RandomForestRegressor(
            n_estimators=120,
            max_depth=18,
            max_features=0.75,
            min_samples_leaf=15,
            random_state=84735,
            n_jobs=-1,
        )),
    ])


def main():
    train = load_verified_partition("train")
    validation = load_verified_partition("validation")

    model = build_pipeline()

    print("Training KPI2 reconstructed Random Forest...")
    model.fit(train[FEATURES], train[TARGET])

    predictions = model.predict(validation[FEATURES])
    mae = mean_absolute_error(validation[TARGET], predictions)

    print(f"Training rows: {len(train)}")
    print(f"Validation rows: {len(validation)}")
    print(f"Reconstructed MAE: {mae:.12f}")
    print(f"Original reported MAE: {EXPECTED_MAE:.12f}")
    print(f"Absolute difference: {abs(mae - EXPECTED_MAE):.12f}")

    if not np.isclose(mae, EXPECTED_MAE, rtol=0, atol=1e-9):
        raise RuntimeError("KPI2 validation MAE does not match original")

    print("PASS: KPI2 validation MAE reproduced.")
    print("No model artifacts were written.")


if __name__ == "__main__":
    main()
