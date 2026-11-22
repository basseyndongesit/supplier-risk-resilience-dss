# Data Dictionary and Database Schema

## Overview

This project uses a synthetic SQLite database representing healthcare procurement,
inventory, demand, purchase orders, scenario assessments, and decision records.

The schema below is extracted directly from `data/supplier_risk.db`.
SQLite data types and primary-key indicators reflect the stored schema.

## Core relationships

- `Purchase_Orders.Supplier_ID` references `Suppliers.Supplier_ID` conceptually.
- `Purchase_Orders.Item_ID` references `Items.Item_ID` conceptually.
- `Purchase_Orders.Location_ID` references `Locations.Location_ID` conceptually.
- `Inventory_Snapshots` and `Demand_Observations` identify item-location pairs.
- `DSS_Assessments.PO_ID` links assessments to purchase orders.
- `Decision_Records.PO_ID` links recorded decisions to purchase orders.

These describe intended logical relationships, not necessarily enforced SQLite
foreign-key constraints.

## Tables and columns

### `Suppliers`

Synthetic supplier master records.

| Column | SQLite type | Primary key |
|---|---|---|
| `Supplier_ID` | `INTEGER` | Yes |
| `Supplier_Name` | `TEXT` | No |
| `Supplier_Type` | `TEXT` | No |
| `Active_Flag` | `INTEGER` | No |

### `Items`

Synthetic procurement items and operational criticality.

| Column | SQLite type | Primary key |
|---|---|---|
| `Item_ID` | `INTEGER` | Yes |
| `Item_Name` | `TEXT` | No |
| `Item_Category` | `TEXT` | No |
| `Unit_of_Measure` | `TEXT` | No |
| `Item_Criticality` | `TEXT` | No |
| `Patient_Care_Operational_Consequence` | `TEXT` | No |
| `Suitable_Alternative_Available` | `INTEGER` | No |
| `Time_To_Replace_Days` | `INTEGER` | No |

### `Locations`

Synthetic inventory and service locations.

| Column | SQLite type | Primary key |
|---|---|---|
| `Location_ID` | `INTEGER` | Yes |
| `Location_Name` | `TEXT` | No |
| `Location_Type` | `TEXT` | No |

### `Purchase_Orders`

Purchase orders linking suppliers, items, and locations.

| Column | SQLite type | Primary key |
|---|---|---|
| `PO_ID` | `INTEGER` | Yes |
| `Supplier_ID` | `INTEGER` | No |
| `Item_ID` | `INTEGER` | No |
| `Location_ID` | `INTEGER` | No |
| `PO_Date` | `TEXT` | No |
| `Promised_Delivery_Date` | `TEXT` | No |
| `Actual_Delivery_Date` | `TEXT` | No |
| `Order_Quantity` | `INTEGER` | No |
| `Normal_Unit_Cost` | `REAL` | No |
| `Emergency_Unit_Cost` | `REAL` | No |
| `PO_Status` | `TEXT` | No |

### `Inventory_Snapshots`

Daily inventory positions by item and location.

| Column | SQLite type | Primary key |
|---|---|---|
| `Inventory_Snapshot_ID` | `INTEGER` | Yes |
| `Item_ID` | `INTEGER` | No |
| `Location_ID` | `INTEGER` | No |
| `Snapshot_Date` | `TEXT` | No |
| `Available_Inventory` | `INTEGER` | No |
| `Safety_Stock_Level` | `INTEGER` | No |

### `Demand_Observations`

Daily demand observations by item and location.

| Column | SQLite type | Primary key |
|---|---|---|
| `Demand_ID` | `INTEGER` | Yes |
| `Item_ID` | `INTEGER` | No |
| `Location_ID` | `INTEGER` | No |
| `Demand_Date` | `TEXT` | No |
| `Demand_Units` | `INTEGER` | No |

### `DSS_Assessments`

Purchase-order review assessments, scenario outcomes, and management screening.

| Column | SQLite type | Primary key |
|---|---|---|
| `Assessment_ID` | `INTEGER` | Yes |
| `PO_ID` | `INTEGER` | No |
| `Review_Date` | `TEXT` | No |
| `Predicted_Late_Probability` | `REAL` | No |
| `Delay_Scenario_Days` | `INTEGER` | No |
| `Projected_Stockout_Days` | `INTEGER` | No |
| `Baseline_Stockout_Days` | `INTEGER` | No |
| `Delayed_Stockout_Days` | `INTEGER` | No |
| `Incremental_Stockout_Days` | `INTEGER` | No |
| `Baseline_Unmet_Demand_Units` | `REAL` | No |
| `Delayed_Unmet_Demand_Units` | `REAL` | No |
| `Incremental_Shortage_Units` | `REAL` | No |
| `Estimated_Emergency_Procurement_Cost` | `REAL` | No |
| `Criticality_Class` | `TEXT` | No |
| `Management_Review_Flag` | `INTEGER` | No |
| `Priority_Reason` | `TEXT` | No |
| `Suggested_Mitigations` | `TEXT` | No |
| `Screening_Rule_Version` | `TEXT` | No |
| `Assessment_Type` | `TEXT` | No |

### `Decision_Records`

Schema for human decisions associated with purchase-order reviews.

| Column | SQLite type | Primary key |
|---|---|---|
| `Decision_ID` | `INTEGER` | Yes |
| `PO_ID` | `INTEGER` | No |
| `Review_Date` | `TEXT` | No |
| `Decision_Date` | `TEXT` | No |
| `Selected_Action` | `TEXT` | No |
| `Decision_Rationale` | `TEXT` | No |
| `Follow_Up_Date` | `TEXT` | No |
| `Decision_Owner` | `TEXT` | No |

## Important analytical variables

- **`Predicted_Late_Probability`:** Model-estimated late-delivery probability; may be NULL in generated assessments before model scoring.
- **`Delay_Scenario_Days`:** Additional hypothetical delivery delay, measured in days.
- **`Baseline_Unmet_Demand_Units`:** Unmet demand under the baseline scenario.
- **`Delayed_Unmet_Demand_Units`:** Unmet demand under the selected delay scenario.
- **`Incremental_Shortage_Units`:** Additional shortage exposure relative to baseline.
- **`Estimated_Emergency_Procurement_Cost`:** Estimated additional emergency procurement cost under the scenario.
- **`Management_Review_Flag`:** Binary management screening indicator based on the applicable screening rules.
- **`Priority_Reason`:** Recorded reason for management review prioritization.
- **`Screening_Rule_Version`:** Version identifier for the screening logic.
- **`Demand_SMA_30d`:** Thirty-day simple moving average demand; a derived modeling feature, not a column in this database schema.

## Interpretation and handling

- All procurement, supplier, inventory, and demand data are synthetic.
- Date fields are stored as SQLite TEXT values.
- Binary indicators generally use integer 0/1 values; confirm domain rules
  before interpreting any individual indicator.
- Inventory and demand are evaluated using review-date conventions.
- Historical scenario results are not observed real-world outcomes.
- Management screening and predictive scoring are separate operations.
- The synthetic source database is not a production clinical database.
- Runtime decision records must remain local and must not be published.
- See `DATA_SHARING.md` for publication restrictions.
- See `REPRODUCIBILITY.md` for training partitions and evaluation limitations.

## Screening rules

- **MR-01:** Flag management review when any evaluated delay scenario has
  incremental shortage units greater than zero.
- **MR-02:** Flag management review when item criticality is High and
  baseline unmet demand units are greater than zero.
- **MR-03 (overdue-order screening):** Not included as a separate management-review rule. MR-01 and MR-02 remain the applicable screening criteria.

These are screening criteria, not proof of future late delivery.
