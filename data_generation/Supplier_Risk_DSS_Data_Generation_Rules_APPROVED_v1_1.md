# Supplier Risk DSS — Synthetic Data Generation Rules

**Status:** APPROVED IMPLEMENTATION SPECIFICATION — user confirmed approval on 2026-10-10. Decision 5 screening conditions MR-01 and MR-02 approved at version 1.0; activation requires passing validation tests.  
**Version:** 1.1 | **Date:** 2026-10-10  
**Project:** AI-Powered Supplier Risk and Resilience Decision-Support System (healthcare procurement MVP)

## 1. Authority, scope, and configuration

The October 5 *Decision-Support Tool Blueprint* controls the latest MVP scope. The September 20 *Data Sourcing and Generation Plan* supplies the baseline relational schema, field inventory, time design, and validation approach. The September 15 supplier-risk report supports synthetic-process realism. The September 10 concept document describes earlier, broader objectives; price anomaly detection, revenue at risk, lost contribution, optimization, and composite ranking are **not** included in this MVP.

| Parameter | Approved value | Interpretation |
|---|---|---|
| Number of suppliers | 100 | Exactly 100 unique supplier master records |
| Number of items | 200 | Exactly 200 unique item master records |
| Number of locations | 5 | Exactly 5 unique location master records |
| Historical coverage | 24 calendar months | Configurable `as_of_date`, default `2026-10-09`; historical start is 24 calendar months earlier. Record exact inclusive day convention and expected row counts in metadata. |
| Random seed | 84735 | Identical configuration, seed, generator version, and runtime-relevant dependencies must reproduce outputs |
| Review cadence | Weekly | Weekly review snapshots |
| Upcoming PO horizon | 28 days | Review date T < promised date <= T + 28 days |
| Supplier-performance lookback | 90 days | Provisional feature window; use only information known at T |
| Delay scenarios | 3, 5, 7 days | Hypothetical assumptions, not predicted delay durations |

**Decision 1 (approved):** `as_of_date` is configurable and defaults to `2026-10-09`; the final review uses this date and the upcoming window is `(as_of_date, as_of_date + 28 days]`. Each historical `Review_Date` is an independent point-in-time information cutoff. Record the reference date, full configuration, random seed, generator version, and date-boundary convention in metadata. Reproducibility is not guaranteed by the seed alone. Weekly reviews occur after that day’s demand records have been finalized; do not expose information recorded later in the day.

**Important:** The 100/200/5/24-month values are project settings, not empirically established healthcare benchmarks. Data are wholly synthetic and must not be described as HCA Healthcare transactions.

## 2. Approved relational design and grains

Retain the seven original tables and add `Decision_Records` as approved. Add `Location_ID` to `Purchase_Orders`. Do not add a supplier-item bridge or receipts table in this MVP; each PO is a single item and has one final delivery event. This is a simplifying **implementation assumption**, not a claim about real-world purchasing.

| Table | Grain | Primary key | Foreign keys | Required fields / notes |
|---|---|---|---|---|
| `Suppliers` | Supplier | `Supplier_ID` | — | `Supplier_Name`, `Supplier_Type`, `Active_Flag` |
| `Items` | Item | `Item_ID` | — | `Item_Name`, `Item_Category`, `Unit_of_Measure`, `Item_Criticality`, `Patient_Care_Operational_Consequence`, `Suitable_Alternative_Available`, `Time_To_Replace_Days` |
| `Locations` | Location | `Location_ID` | — | `Location_Name`, `Location_Type` |
| `Purchase_Orders` | PO (one item, one destination) | `PO_ID` | `Supplier_ID`, `Item_ID`, **`Location_ID`** | `PO_Date`, `Promised_Delivery_Date`, `Actual_Delivery_Date`, `Order_Quantity`, `Normal_Unit_Cost`, **`Emergency_Unit_Cost`**, `PO_Status` |
| `Inventory_Snapshots` | Item × location × date | `Inventory_Snapshot_ID` | `Item_ID`, `Location_ID` | `Snapshot_Date`, `Available_Inventory`, `Safety_Stock_Level` |
| `Demand_Observations` | Item × location × date | `Demand_ID` | `Item_ID`, `Location_ID` | `Demand_Date`, `Demand_Units` |
| `DSS_Assessments` | PO × review date × delay scenario | `Assessment_ID` | `PO_ID` | `Review_Date`, `Predicted_Late_Probability`, `Delay_Scenario_Days`, `Projected_Stockout_Days`, **`Baseline_Stockout_Days`, `Delayed_Stockout_Days`, `Incremental_Stockout_Days`, `Baseline_Unmet_Demand_Units`, `Delayed_Unmet_Demand_Units`, `Incremental_Shortage_Units`**, `Estimated_Emergency_Procurement_Cost`, `Criticality_Class`, `Management_Review_Flag`, `Priority_Reason`, `Suggested_Mitigations` |
| **`Decision_Records`** | One human decision per reviewed PO and review date | **`Decision_ID`** | **`PO_ID`** | **`Review_Date`, `Decision_Date`, `Selected_Action`, `Decision_Rationale`, `Follow_Up_Date`, `Decision_Owner`** (new approved design; optional values until human input) |

**Decision 2 (approved):** `Emergency_Unit_Cost` is a column in `Purchase_Orders`; it is a **synthetic scenario price assumption**, not a verified quote. Require `Emergency_Unit_Cost >= Normal_Unit_Cost > 0`. Premiums can vary across orders and items; document the generating distributions rather than assuming a universal markup. `Late_Flag`, `Late_Days`, `Expected_Daily_Demand`, and supplier rolling features are derived rather than independently sampled fields.

**Decision 4 schema clarification (approved method):** Extend `DSS_Assessments` with `Baseline_Stockout_Days`, `Delayed_Stockout_Days`, `Incremental_Stockout_Days`, and `Incremental_Shortage_Units`. Retain the source field `Projected_Stockout_Days` as a documented alias for **delayed-scenario stockout days** for compatibility, not as the incremental measure. `Estimated_Emergency_Procurement_Cost` means **estimated additional** emergency procurement premium attributable to incremental shortage units. Keep all these meanings explicit in the data dictionary.

## 3. Structural and referential integrity rules

**S01.** Generate exactly 100 unique suppliers, 200 unique items, and 5 unique locations; use stable, non-null IDs. Names should be distinct enough for users to distinguish records; names must not serve as relational keys.

**S02.** Every primary key must be unique and non-null within its table. No duplicated composite grain (`Item_ID`, `Location_ID`, date) may exist in inventory or demand; no duplicate (`PO_ID`, `Review_Date`, `Delay_Scenario_Days`) may exist in assessments.

**S03.** Every foreign key must reference an existing parent record. Reject or prevent orphan purchase orders, demand observations, inventory snapshots, assessments, and decision records.

**S04.** A purchase order must identify one supplier, one item, and one destination location. A supplier and item may recur across many orders and locations. Do not assume every supplier sells every item.

**S05.** Each assessment must refer to a real PO. Each decision record must refer to a real PO and review date; allow at most one decision record per (`PO_ID`, `Review_Date`) in the MVP. Do not generate fictitious human decisions as completed actions.

**S06.** `Active_Flag` and other Boolean attributes must use consistent true/false encoding; categorical fields must use documented allowed values, not free-form spelling variants.

**S07.** Missing values are allowed only where meaningful: open orders may have no actual delivery date; `Predicted_Late_Probability` remains SQL `NULL` until model inference; `Management_Review_Flag` and `Priority_Reason` remain SQL `NULL` until the approved screening conditions pass their validation tests and are activated; `Decision_Records` is initially empty. Never replace missingness with zero or a fabricated decision. Blank CSV fields represent SQL `NULL` and are not numeric zeros.

## 4. Supplier and item generation rules

**M01.** Give suppliers heterogeneous baseline on-time reliability, typical lead time, and lead-time variability. These may be latent generator parameters rather than source-schema columns; retain their values in generation metadata for auditing.

**M02.** Generate repeated activity for suppliers across the historical window; do not generate a single isolated supplier snapshot. Permit uneven order volumes and a small number of sparse-history suppliers, and flag inadequate history for model features.

**M03.** Assign supplier-specific periods of normal operations, deterioration, disruption, and recovery. Within these periods, late-delivery propensity and lead-time variation may change; avoid simultaneous identical changes for every supplier.

**M04.** Generate item categories, unit measures, and criticality consistently. Patient-care/operational consequence, suitable alternative availability, and replacement time must be plausible together. For example, an item classified as highly critical should have an intelligible operational consequence; alternative availability must not be inferred solely from item criticality.

**M05.** Keep criticality separate from predicted late probability and dollar exposure. Do not generate a hidden composite priority score.

**M06.** Supplier-item relationships should be stable enough to create useful histories; introduce supplier concentration and alternate-source diversity in some items, but do not assert universal concentration percentages. Where a supplier is inactive, do not issue new orders after its effective deactivation date (if effective dates are modeled).

## 5. Purchase-order and delivery rules

**P01.** Generate purchase orders throughout the 24-month history, plus an explicit future-looking set of open POs due in the 28 days after the final review date. The final review date and historical boundaries must be stored in run metadata.

**P02.** `PO_Date` must be on or before `Promised_Delivery_Date`. For a delivered order, `Actual_Delivery_Date` must be on or after `PO_Date`. Date sequences must never be physically impossible.

**P03.** `Order_Quantity` must be positive, expressed in the item's unit of measure. `Normal_Unit_Cost` must be positive and `Emergency_Unit_Cost` must be at least `Normal_Unit_Cost`. Quantities and costs should differ across items and orders within plausible, documented ranges; emergency premiums are synthetic assumptions.

**P04.** Derive promised lead time from the gap between order and promised dates. Derive realized lead time from the gap between order and actual dates. Both should reflect supplier-specific characteristics and random variation.

**P05.** Generate actual delivery timing from supplier reliability, current supplier state, order characteristics, and random variation—not by sampling each delivery date independently of the supplier and its history. Even reliable suppliers may be late; deteriorating suppliers may still deliver on time.

**P06.** Define `Late_Flag = 1` only when a completed PO has `Actual_Delivery_Date > Promised_Delivery_Date`; define `Late_Flag = 0` for completed orders delivered on or before promise. Open/unreceived orders have an **unknown** late-delivery outcome, not `Late_Flag = 0`. An overdue open order is not silently relabeled as completed.

**P07.** `PO_Status` must agree with actual receipt information: delivered/completed orders require an actual date; genuinely open orders have a null actual date. Do not generate partial-receipt quantities unless the schema is explicitly extended.

**P08.** If multiple POs are due for an item at one location, retain their separate IDs and delivery events; inventory replenishment must not double-count a receipt.

## 6. Demand and inventory rules

**D01.** Generate **exactly one** daily `Demand_Observations` record for **every** item-location-date across all 200 × 5 = 1,000 combinations for the entire defined historical calendar. Genuine zero-demand days are valid and must be generated as observed zeros, never as placeholders for missing records. Values are nonnegative, in compatible units, and have item/location-specific levels and variability. This full coverage is a synthetic MVP assumption, not an HCA practice.

**D02.** Demand should include random variation and selected temporal trends or seasonality. Adjacent observations may be correlated; avoid perfectly constant daily demand and arbitrary unrelated draws.

**D03.** Generate **exactly one** daily `Inventory_Snapshots` record for every item-location-date in the same full 1,000-combination calendar. `Available_Inventory` and `Safety_Stock_Level` must be nonnegative. An observed inventory of zero is not a missing snapshot. Safety stock is a planning reference, not automatically a prohibition against using stock.

**D04.** Inventory must follow a coherent stock-flow process: previous stock + actually received replenishment − fulfilled demand ± documented adjustments = next stock. If demand exceeds available stock, track unfulfilled demand internally rather than allowing negative physical inventory.

**D05.** Receipts must be credited only on the actual delivery date for completed POs. Open POs must not replenish historical stock. Each receipt must replenish only its PO's item and destination location.

**D06.** Inventory should sometimes approach or fall below safety stock and may reach zero, especially around disruptions. Do not force all items into stockout or keep every item permanently well-stocked.

**D07 (Decision 3 approved).** Compute `Expected_Daily_Demand` separately for each (`Item_ID`, `Location_ID`) as the arithmetic mean of the **30 calendar days ending on review date T**, inclusive, provided that day’s records are finalized before review. Include genuine zero-demand observations. Never treat missing records as zero. If fewer than 30 usable days exist, mark demand history insufficient and do not silently use a denominator of 30. The same calculation must apply at every review date; inputs must be nonnegative and known at T. For the first 29 historical days, use an explicit insufficient-history status or do not issue scenario assessments until the full lookback is available; document the chosen treatment before implementation.

## 7. Temporal snapshots and leakage prevention

**T01 (Decision 6 approved).** Generate weekly review dates throughout the historical period (subject to sufficient 30-day demand history) **plus the final `as_of_date` review**. An eligible PO was **open as of T**, with `PO_Date <= T < Promised_Delivery_Date <= T + 28 days`. Reconstruct its point-in-time open status from `PO_Date`, receipt timing, and known information at T; do not rely on the final/current `PO_Status` column. Historical assessments are **retrospective simulations**, not evidence that a DSS was operational then. Assess each eligible PO under 3-, 5-, and 7-day delays.

**T02.** At each T, compute supplier/item rolling features from the previous 90 days of **completed and known** historical deliveries only. A PO completed after T cannot contribute its actual date or late outcome to features at T.

**T03.** Use inventory snapshots at T (or the latest legitimate snapshot on/before T), and demand observations dated on/before T. Never use future demand, actual delivery, or future supplier state to construct an input feature.

**T04.** The historical model-development dataset must permit chronological train/validation/test partitions. Ensure training labels are known before their corresponding training cutoff; exclude immature/unresolved outcomes from supervised evaluation.

**T05.** The same PO may legitimately recur in successive weekly reviews, but its inputs must reflect what was known at each review. Do not randomly split repeated assessments of the same future PO across training and test in a way that leaks information.

## 8. Scenario and financial-exposure rules

**C01.** For each eligible PO and weekly review, create one scenario for each assumed delay of 3, 5, and 7 days. These durations are hypothetical, not forecasts of actual delay length.

**C02 (Decision 4 approved).** Simulate two inventory paths for each assessed PO and review date: (a) **baseline**: assessed PO arrives on its promised date, and (b) **delayed**: the same PO arrives 3, 5, or 7 days after promise. Both paths use the same starting available inventory at T, expected daily demand, item/location, assessed PO quantity, all **other known** incoming PO quantities and receipt-date assumptions, and the **same simulation start and end dates**. Change **only** the assessed PO's arrival timing. Future realized receipts/demand not known at T must not be used as prediction-time inputs.

**C03.** Simulate inventory day by day with a nonnegative physical stock balance. Record unfulfilled demand units rather than allowing inventory to become negative. For each scenario, count stockout days over the identical evaluation horizon, distinguishing shortages present even with on-time delivery from those associated with delay. Define `Incremental_Stockout_Days = max(0, Delayed_Stockout_Days − Baseline_Stockout_Days)`. Store baseline, delayed, and incremental values separately. This method supersedes the original simplified `I_due`/coverage formula as the **primary** calculation; the original formula may be retained only as a clearly labeled approximation or independent check.

**C04.** Count unmet-demand units separately in each path and define `Incremental_Shortage_Units = max(0, Delayed_Unmet_Demand_Units − Baseline_Unmet_Demand_Units)` over the same horizon. Use these **incremental units**, rather than assuming incremental days multiplied by daily demand always matches actual shortage quantities. For zero expected daily demand, unmet-demand units and demand-caused stockout days are zero; avoid division by zero.

**C05.** `Incremental_Unit_Cost = Emergency_Unit_Cost − Normal_Unit_Cost >= 0`; the premium is a documented synthetic assumption and may vary across orders. The generator must not imply actual emergency market quotations.

**C06.** `Estimated_Emergency_Procurement_Cost = Incremental_Shortage_Units × Incremental_Unit_Cost`. This represents **estimated additional emergency procurement premium**, not total emergency purchase cost, realized spending, or guaranteed emergency purchases. Do not charge the assessed PO for baseline shortages.

**C07.** For the 3-, 5-, and 7-day delays, use a common evaluation horizon long enough to include the latest hypothetical arrival and its effects, and keep that horizon identical for all compared scenarios. Verify nonnegative metrics and test that increasing the assessed PO's delay does not reduce incremental shortage exposure under the stated assumptions; investigate any counterexamples instead of hiding them.

**C08.** Keep `Projected_Stockout_Days` as a compatibility alias for `Delayed_Stockout_Days` and report `Baseline_Stockout_Days` and `Incremental_Stockout_Days` explicitly. Treat this as a **proposed simulation methodology for the synthetic MVP**, not an established HCA operating practice. Scenario outcomes are conditional estimates based on synthetic demand, inventory, and cost assumptions.

## 9. Risk model outputs, screening, and human decisions

**R01.** Generate the data needed to train a PO-level late-delivery classifier, but **do not invent `Predicted_Late_Probability` as though a trained model produced it**. Leave this field null in pre-model assessment records, or populate it only in a later documented model-inference step with its model version.

**R02.** Once probabilities are produced, they must lie between 0 and 1 inclusive. Validate on later held-out observations using recall, precision, F1, ROC-AUC where defined, and calibration. These are model-validation steps, not guarantees of synthetic-data realism.

**R03.** Keep item criticality, probability, and scenario exposure as separate visible evidence. `Criticality_Class` must agree with the referenced item's criticality classification.

**R04 (Decision 5 screening version 1.0 — approved).** Keep delivery probability, exposure, and item criticality separate. For each eligible PO and review date, MR-01 triggers when at least one valid 3-, 5-, or 7-day delay scenario has `Incremental_Shortage_Units > 0`. MR-02 triggers when `Item_Criticality = High` and `Baseline_Unmet_Demand_Units > 0`. MR-03 (overdue-order screening) is excluded from the MVP. No composite score, arbitrary universal probability/dollar threshold, or fabricated model prediction may enter these rules. Screening is not a validated HCA policy. See Section 9A for complete definitions, three-valued logic, and activation tests.

**R05.** `Suggested_Mitigations` may contain applicable **options for consideration**: contact supplier, expedite existing PO, temporary safety stock, redistribute inventory if feasible, evaluate alternate source, or increase monitoring. Do not claim feasibility without evidence or automatically select an action.

**R06.** Keep `Decision_Records` **empty** during generation. Populate it only when prototype testing yields genuine recorded human decisions. Never fabricate a manager's decision, rationale, or completed follow-up.

## 9A. Approved management screening specification — Decision 5 v1.0

**Applicability.** Screen only purchase orders open as of review date T with `T < Promised_Delivery_Date <= T + 28 days`. Do not expand eligibility to overdue orders. Screen using only point-in-time inputs and scenario results derived from them. No predicted probability is needed or permitted as a screening input in v1.0.

**Simulation quantities.** `Baseline_Unmet_Demand_Units` is the sum of daily unmet demand over the common simulation horizon if the assessed PO arrives on its promised date. `Delayed_Unmet_Demand_Units` is the corresponding sum when the assessed PO arrives 3, 5, or 7 days later. Both are nonnegative quantities calculated from the same initial inventory, expected demand, other known receipts, order quantity, and common horizon. Only the assessed PO receipt timing differs. `Incremental_Shortage_Units = max(0, Delayed_Unmet_Demand_Units - Baseline_Unmet_Demand_Units)`. Do not sample these quantities independently. Store baseline and delayed unmet units explicitly in `DSS_Assessments` alongside incremental units. All three scenario rows for one PO-review pair must agree on baseline unmet units.

**MR-01 — Incremental stockout exposure.** Trigger if **at least one valid** delay scenario (3, 5, or 7 days) has `Incremental_Shortage_Units > 0`. Preserve the triggering scenario durations and incremental units in the supporting reason. A scenario that fails validation is not a valid zero-exposure scenario.

**MR-02 — Critical-item baseline shortage.** Trigger if the assessed item has `Item_Criticality = High` and the common on-time baseline has `Baseline_Unmet_Demand_Units > 0`. Criticality and baseline units must be valid. Do not equate baseline stockout *days* with baseline unmet *units*.

**Three-state determination.** Set `Management_Review_Flag = TRUE` if MR-01 or MR-02 is established by valid evidence, even if the other rule cannot be evaluated. Set `FALSE` only if all applicable rule inputs are valid and neither condition triggers. Set SQL `NULL` if neither trigger is established and missing/invalid evidence prevents ruling out a trigger. Missing values are never interpreted as zero. The same final flag applies to all three rows for each (`PO_ID`, `Review_Date`). If evidence for any scenario is invalid but another valid scenario triggers MR-01, `TRUE` is still justified. If no valid scenario triggers MR-01 and one or more scenario results are invalid, MR-01 is indeterminate.

**Priority reason.** For TRUE, store inspectable text containing the rule IDs and supporting baseline/scenario quantities. For FALSE, store a documented no-trigger reason only if both rules were completely evaluated; for indeterminate cases, use a NULL flag and an explicit evidence-status field or documented pending reason convention (do not misrepresent missing data as no trigger). A reason should be consistent across the three assessment rows for a PO-review pair, even though scenario-specific metrics vary by row. Record `Screening_Rule_Version = '1.0'` when screening is executed, either in assessment rows or in associated screening-run metadata.

**Activation gate.** Until tests pass, keep `Management_Review_Flag` and `Priority_Reason` NULL. Test: MR-01-only, MR-02-only, both, neither, invalid scenario evidence, invalid baseline evidence, TRUE despite unrelated missing evidence, identical flag/reason across three rows, point-in-time cutoff, nonnegative and algebraically consistent unmet quantities, and exclusions for overdue/out-of-window POs. `Predicted_Late_Probability` remains NULL until actual model inference independently occurs. `Decision_Records` remains empty until genuine human prototype decisions are recorded.

**Interpretation.** A TRUE flag requests human review, not a prescribed intervention. These rules are project-designed screening heuristics, not established HCA Healthcare practice; passing synthetic test cases does not validate their real-world clinical or procurement usefulness.

## 10. Quality checks and acceptance tests

**V01 — Counts:** Exactly 100 suppliers, 200 items, and 5 locations; counts for all other tables must be reported rather than silently assumed.

**V02 — Keys:** No duplicate/null PKs, broken FKs, duplicate item-location-date observations, duplicate assessment grain, or duplicate decision grain.

**V03 — Dates/status:** No impossible date sequences; actual dates and statuses agree; late flags match actual vs promised dates; future/open outcomes remain unknown.

**V04 — Numerical bounds:** No negative inventory, demand, safety stock, scenario days, emergency exposure, or impossible probabilities. Order quantities and normal unit costs are strictly positive.

**V05 — Stock reconciliation:** Recalculate a sample of item-location daily inventory transitions from demand and PO receipts. Report any unexplained imbalance.

**V06 — Leakage:** For sampled historical reviews, prove each feature observation timestamp is <= T, and delivery outcomes used in rolling features were already known at T.

**V07 — Scenario consistency:** Independently recalculate sampled 3/5/7-day outputs with a **common comparison horizon**, assessed PO quantity, and other known receipts; verify stockout-day and unmet-unit baseline/delayed/incremental differences and premium costs. Test zero demand, pre-existing shortage, ample inventory, zero emergency premium, and monotonic behavior.

**V08 — Statistical diagnostics:** Report supplier-specific late rates, promised/actual lead-time distributions, demand variation, inventory coverage, correlations, and time trends. Check for supplier heterogeneity, disruptions, recovery, and non-deterministic outcomes. Do not treat a good-looking histogram or correlation as proof of real-world fidelity.

**V09 — Reproducibility:** Same configuration, generator version, and seed 84735 must reproduce identical outputs. Different seeds may change generated observations without violating schema rules.

**V10 — Honest limitations:** Label every table as synthetic, log parameter assumptions, and state that good results on synthetic records do not establish performance on real HCA data.

## 11. Decisions 1–8 — consolidated approval record

| Decision | Status | Agreed rule |
|---|---|---|
| 1. Calendar | **Approved** | Configurable `as_of_date` default `2026-10-09`; 24 calendar months of history; 28-day future horizon; point-in-time safeguards and complete metadata. |
| 2. Emergency cost | **Approved** | `Emergency_Unit_Cost` in `Purchase_Orders`, never below normal cost; documented synthetic premiums. |
| 3. Daily demand | **Approved** | Trailing 30 calendar days ending on review date, inclusive after daily close; per item-location; genuine zeros included; missing data distinct; insufficient history flagged. |
| 4. Shortage attribution | **Approved** | Same-horizon baseline vs. 3/5/7-day delayed daily inventory simulations; compare stockout days **and unmet units**; financial premium only on incremental unmet units. |
| 5. Management screening | **Exact MR-01/MR-02 rules approved (v1.0); activation pending tests** | Three-valued screening logic, no fabricated model output; MR-03 excluded; leave flag and reason NULL until tests pass. |
| 6. Assessment timing | **Approved** | Weekly historical reviews plus final `as_of_date` review; eligible open POs promised in `(T, T+28]`; 3/5/7-day scenarios; label historical assessments retrospective. |
| 7. Daily coverage | **Approved** | Exactly one demand and inventory observation per item-location-date across all 1,000 combinations; genuine zeros and nonnegative balances; reconcile inventory movements. |
| 8. Outputs | **Approved** | SQLite authoritative; CSV exports from SQLite; generation metadata; machine-readable validation report; pending SQL NULL -> blank CSV; empty human decision table. |

### Remaining approval gates and implementation clarifications

1. **Screening conditions MR-01 and MR-02 are approved (v1.0).** Keep screening fields NULL until the documented tests pass. MR-03 is excluded from the MVP.
2. **Final approval received on 2026-10-10.** Python implementation is authorized under this specification; approved management screening conditions must pass validation before activation.
3. **Minor reproducible implementation conventions to document:** whether the historical start day is inclusive, the exact first weekly review alignment, the fixed common scenario horizon (recommended: review date through 7 days after the assessed PO's promised date), same-day receipt-versus-consumption ordering, and how to flag/skip reviews with fewer than 30 days of history. These must be explicit in implementation configuration and tests, not hidden assumptions.
4. **Receipt timing of other open POs:** for point-in-time simulation, use their promised dates as explicit hypothetical receipt assumptions (not later observed actual dates). This is a scenario assumption, not a claim that all other POs will be on time.

## 12. Output delivery and validation artifacts (Decision 8)

The approved Python generator will create:

- `supplier_risk.db` — authoritative SQLite database with eight relational tables, enabled foreign keys, unique grain constraints, and indexes.
- Eight corresponding CSV exports **generated from completed SQLite tables** (including a header-only `decision_records.csv` until real human decisions exist).
- `generation_metadata.json` — full configuration, random seed 84735, `as_of_date`, calendar conventions, synthetic assumptions, generator version, and relevant dependency versions.
- `validation_report.json` — counts, key/FK/uniqueness checks, date/status checks, nonnegative values, inventory reconciliation, point-in-time feature checks, scenario checks, export/database row-count agreement, and statistical diagnostics.

SQL `NULL` becomes an empty CSV field with explicit metadata documentation; it must not be interpreted as zero. Successful validation establishes compliance with **the approved synthetic rules**, **not** that the data accurately represent HCA Healthcare's real operations.

## 13. Traceability to source documents

- **October 5, 2026 — Decision-Support Tool Blueprint and Scope Check:** Four analytical questions, weekly 28-day review, five-screen MVP, human decision record, exclusion of composite priority scores and autonomous action.
- **September 20, 2026 — Data Sourcing and Generation Plan:** Original seven-table schema and fields, 90-day supplier lookback, daily inventory/demand, 3/5/7-day scenarios, stockout/cost formulas, chronological validation and leakage controls.
- **September 15, 2026 — Sources of Data to Support the Proposed Prototype:** Supplier heterogeneity, repeated historical observations, deterioration/disruption/recovery, time-varying demand, inventory replenishment, and statistical/business-process validation.
- **September 10, 2026 — Supplier Risk DSS:** Early broader framing, retained only as background where consistent with later scope.
- **Approved Phase 1 refinements (conversation):** Add PO destination `Location_ID`, unique assessment grain, and separate `Decision_Records` table. One final delivery per PO is a proposed simplification pending acceptance of these rules.

**Approval record:** The user approved this specification on 2026-10-10. Decision 5 screening conditions MR-01 and MR-02 were subsequently approved at version 1.0; screening fields must remain NULL until validation tests pass. This document does not assert that Python implementation has been completed.
