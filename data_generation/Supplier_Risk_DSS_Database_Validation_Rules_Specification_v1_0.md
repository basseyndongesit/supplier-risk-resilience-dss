# Supplier Risk DSS — Database Validation Rules Specification

**Version:** 1.0 (Deliverable 2 draft for review)  
**Project:** Supplier Risk and Resilience Decision-Support System  
**Source of authority:** Approved Phase 1 Database Schema and *Synthetic Data Generation Rules v1.1* (approved 2026-10-10)  
**Status:** Validation framework (Deliverable 1) approved; this written specification awaits separate review/approval.

## 1. Scope and authority

This specification defines validation of the authoritative eight-table SQLite synthetic database, its configured generation metadata, associated CSV exports, and any review/scenario outputs. It **does not** authorize new database tables, audit logs, fabricated human decisions, new screening policies, or model predictions. When data are unavailable, record the check as NOT_EVALUABLE or NOT_APPLICABLE, not PASS. Historical assessments are retrospective synthetic simulations, not actual HCA operations.

### Approved tables

`Suppliers`, `Items`, `Locations`, `Purchase_Orders`, `Inventory_Snapshots`, `Demand_Observations`, `DSS_Assessments`, `Decision_Records`. PK/FK fields, required columns, and unique grains are those in the approved schema.

## 2. Classification and results

| Rule class | Meaning | Treatment |
|---|---|---|
| Mandatory | Directly testable approved invariant | Confirmed violation → FAIL |
| Conditional | Applies only when model, screening, logs, metadata, or other necessary evidence exists | Test when applicable; otherwise NOT_EVALUABLE or NOT_APPLICABLE with explanation |
| Diagnostic | Approved descriptive quality review without a numeric cutoff | Report WARNING where warranted; do not invent automatic rejection thresholds |

| Result | Meaning |
|---|---|
| PASS | Sufficient evidence, no violations |
| FAIL | At least one confirmed violation of an applicable rule |
| WARNING | Anomaly or concern without an approved hard-fail threshold |
| NOT_EVALUABLE | Applicable but evidence is insufficient |
| NOT_APPLICABLE | Stage-dependent rule does not apply (e.g., no trained model yet) |

**Overall acceptance:** FAIL if any mandatory/applicable conditional rule has a confirmed violation. Otherwise report PASS only when all required checks are evaluable and pass; use INCOMPLETE when applicable checks are NOT_EVALUABLE, and PASS_WITH_WARNINGS when all required checks pass but diagnostics warn. NOT_APPLICABLE checks do not block acceptance. This is reporting logic, not an additional business rule.

## 3. Approved daily and scenario conventions

- End-of-day `Available_Inventory` represents physical stock after receipts, demand fulfillment, and any documented adjustment. Receipts are processed **before** demand on the same date in both history and scenario simulations.
- Historical receipts count only completed orders on their actual delivery date; open POs never replenish historical stock. Scenario receipts are hypothetical and use the approved point-in-time assumptions.
- With `opening_stock = I_(t-1)`, `receipts = R_t`, documented adjustments `A_t`, and demand `D_t`, compute `available_before_demand = I_(t-1) + R_t + A_t` where adjustment timing/availability is documented; `fulfilled = min(D_t, max(0, available_before_demand))`; `unmet = D_t - fulfilled`; `I_t = available_before_demand - fulfilled`. If adjustment timing is not documented, do not infer it.
- Unmet demand is distinct from physical closing stock. A same-day receipt can affect unmet demand even when only end-of-day inventory is stored. Do not assume that demand and inventory alone prove full stock-flow reconciliation where adjustments or fulfillment evidence are missing.
- Historical calendar: configurable `as_of_date` (default `2026-10-09`), 24 calendar months, inclusive-boundary convention documented in metadata. Weekly reviews after 30 days of usable demand history plus final as-of review; review alignment must be documented.
- At review T, eligible PO: `PO_Date <= T < Promised_Delivery_Date <= T + 28 days`, open **as of T**, not necessarily open in final/current status. Scenario delays 3/5/7; same evaluation horizon and all non-delay inputs. Recommended horizon in source: T through seven days after promised date; this remains a documented implementation convention, not a silently assumed requirement.
- Screening MR-01/MR-02 is approved version 1.0, but activation remains gated on tests; pre-activation flag and reason remain SQL NULL. Probability remains NULL until genuine model inference. Initial Decision_Records has zero rows.

## 4. Validation rule register

### A. Database structure and integrity

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-01 | Mandatory | Eight approved tables and required columns exist; inspect SQLite schema and compatible declared types. | Missing table/column or incompatible representation. | Schema §2; S01–S07 |
| VAL-02 | Mandatory | For every table, primary keys are non-NULL and unique; inspect values and declared constraints. | Any NULL or duplicate PK. | Schema §2; S02 |
| VAL-03 | Mandatory | Foreign keys resolve to existing parent IDs; inspect PRAGMA foreign_key_check and anti-joins. | Any orphan or violated FK. | Schema §3; S03 |
| VAL-04 | Mandatory | Enforce unique item-location-date inventory and demand grains; PO-review-scenario assessment grain; PO-review decision grain. | Any duplicate composite grain. | Schema §2; S02,S05 |
| VAL-05 | Mandatory / conditional | Check non-null required columns and approved nullable fields; probability and screening outputs may be NULL; decision table initially empty. | Missing required value or prohibited fabricated value. | S07; R01,R06 |
| VAL-06 | Mandatory where vocabulary specified; otherwise not evaluable | Check Boolean encoding and categorical values against documented enumerations; do not invent category lists. | Invalid Boolean; invalid category against supplied approved vocabulary. | S06; schema §2 |

### B. Completeness and historical coverage

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-07 | Mandatory | Count exactly 100 Suppliers, 200 Items and 5 Locations. | Any count differs. | V01; S01 |
| VAL-08 | Mandatory | For each item × location × historical date, exactly one Demand_Observations row. | Missing/extra/duplicate grain. | D01; V02 |
| VAL-09 | Mandatory | For each item × location × historical date, exactly one Inventory_Snapshots row. | Missing/extra/duplicate grain. | D03; V02 |
| VAL-10 | Mandatory | Compare observation dates to configured 24-calendar-month bounds and inclusive-day convention in metadata; zero is valid. | Missing dates, out-of-range dates or unexplained calendar convention. | Decision 1; D01,D03 |
| VAL-11 | Mandatory subject to documented review alignment | Check weekly review cadence plus final as_of_date, only after full 30-day demand history; report exact first review convention. | Missing expected review or unexpected review date under documented schedule. | T01; D07; implementation conventions |

### C. Purchase orders and delivery

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-12 | Mandatory | PO_Date ≤ Promised_Delivery_Date for each PO. | Any reversed date pair. | P02 |
| VAL-13 | Mandatory | Completed orders have Actual_Delivery_Date ≥ PO_Date; open orders have NULL actual date; use approved status vocabulary. | Any date/status inconsistency. | P02,P07 |
| VAL-14 | Mandatory | Order_Quantity > 0, Normal_Unit_Cost > 0, Emergency_Unit_Cost ≥ Normal_Unit_Cost. | Any numeric bound violated. | P03; Decision 2 |
| VAL-15 | Conditional | Where Late_Flag, Late_Days, promised/realized lead-time outputs are materialized, independently derive from dates; open outcome unknown. | Materialized value disagrees with date arithmetic; not evaluable if not stored. | P04,P06 |
| VAL-16 | Mandatory for attributable receipts; otherwise not evaluable | Verify each completed PO contributes its quantity once to the specified item/location on actual receipt date; never infer partial receipts. | Confirmed double count/wrong destination; mark flow-level checks not evaluable without evidence. | P08; D05 |

### D. Demand and inventory

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-17 | Mandatory | Demand_Units, Available_Inventory and Safety_Stock_Level ≥ 0 and finite. | Any negative/nonfinite value. | D01,D03; V04 |
| VAL-18 | Conditional / sampled | Recalculate sampled end-of-day inventory transitions using receipts before demand: opening + receipts − fulfilled demand + documented adjustments = closing; derive fulfilled demand only where assumptions/evidence suffice. | Unexplained confirmed imbalance; not evaluable where adjustments/fulfilled demand cannot be determined. | D04; V05; approved timing convention |
| VAL-19 | Mandatory where stock-flow is reconstructible | Historical receipts only for completed orders on Actual_Delivery_Date; open POs never credited. | Confirmed early, open, or misdated replenishment. | D05; P07 |
| VAL-20 | Mandatory for assessed reviews | Recompute per item/location mean of 30 calendar demand observations ending at T inclusive; genuine zeros included; missing observations → insufficient history, never zero-fill. | Wrong mean or assessment using incomplete window. | D07; Decision 3 |
| VAL-21 | Mandatory | Treat recorded zeros in demand/inventory as valid; distinguish missing row/NULL from numeric zero. | Missing values silently converted to zeros. | D01,D03,S07 |

### E. Point-in-time and assessment timing

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-22 | Mandatory | For every assessment at T verify PO_Date ≤ T < Promised_Delivery_Date ≤ T+28 days and no receipt known by T; reconstruct status at T, not final PO_Status. | Any ineligible assessed PO. | T01; screening applicability |
| VAL-23 | Mandatory | Each eligible PO-review pair has exactly one scenario for each delay 3,5,7; no others. | Missing, duplicate or invalid scenario. | C01; T01 |
| VAL-24 | Conditional / sampled | Check provenance/timestamps of review features and inventory inputs: nothing later than T; known T-day demand finalized before review. | Any observed future input; not evaluable without feature provenance. | T03; V06 |
| VAL-25 | Conditional / sampled | Supplier 90-day rolling features use only delivery outcomes completed and known by T; recompute where feature outputs exist. | Any future outcome or wrong window. | T02; V06 |
| VAL-26 | Conditional (model development) | Check chronological training/validation/test partition and label maturity when training/evaluation datasets exist; repeated POs must not leak across splits. | Observed leakage; otherwise not applicable before model development. | T04,T05 |

### F. Scenario and financial consistency

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-27 | Conditional / independent sample replay | For each scenario pair verify identical starting inventory, expected demand, other assumed receipts, and common horizon; only assessed PO arrival changes. | Any confirmed differing non-delay assumption; not evaluable if replay inputs unavailable. | C02,C07 |
| VAL-28 | Mandatory | All stored stockout days and unmet-demand metrics nonnegative and finite; counts cannot exceed documented common horizon. | Any invalid bound. | C03,C04; V07 |
| VAL-29 | Mandatory | Incremental_Stockout_Days = max(0, Delayed_Stockout_Days − Baseline_Stockout_Days) within numeric tolerance. | Any mismatch. | C03 |
| VAL-30 | Mandatory | Incremental_Shortage_Units = max(0, Delayed_Unmet_Demand_Units − Baseline_Unmet_Demand_Units) within tolerance. | Any mismatch. | C04 |
| VAL-31 | Mandatory | Projected_Stockout_Days equals Delayed_Stockout_Days. | Any mismatch. | C08 |
| VAL-32 | Mandatory | Estimated_Emergency_Procurement_Cost = Incremental_Shortage_Units × (Emergency_Unit_Cost − Normal_Unit_Cost). | Any mismatch. | C05,C06 |
| VAL-33 | Mandatory for baseline values; conditional for horizon metadata | Across three scenarios of a PO-review, baseline unmet units and baseline stockout days agree; common horizon checked from configuration/replay. | Inconsistent baseline or confirmed differing horizon. | C02,C07; §9A |
| VAL-34 | Mandatory for incremental shortage; diagnostics for other metrics | For 3→5→7 days, incremental shortage units must not decrease under common assumptions; investigate decreasing incremental stockout days or emergency premium as consistency diagnostics. | Decreasing incremental shortage is a failure; additional metric anomalies require investigation. | C07; V07 |

### G. Screening, inference, decisions

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-35 | Conditional (after screening activation) | MR-01 TRUE when ≥1 valid scenario has Incremental_Shortage_Units > 0; retain scenario evidence. | Incorrect MR-01 determination on valid evidence. | R04; §9A MR-01 |
| VAL-36 | Conditional (after screening activation) | MR-02 TRUE when item criticality High and valid baseline unmet units > 0. | Incorrect MR-02 determination. | R04; §9A MR-02 |
| VAL-37 | Conditional (after screening activation) | Apply approved three-valued logic: TRUE with established trigger, FALSE only when all applicable evidence valid and neither triggers, otherwise NULL. | Incorrect TRUE/FALSE/NULL; missing evidence interpreted as zero. | §9A three-state determination |
| VAL-38 | Conditional (after screening activation) | Flag and Priority_Reason identical across three scenario rows per PO-review. | Any inconsistent values. | §9A priority reason |
| VAL-39 | Conditional (after screening activation) | TRUE reasons include rule IDs and quantities; FALSE has complete no-trigger rationale; indeterminate uses documented pending convention. | Missing or contradictory reason. | §9A priority reason |
| VAL-40 | Mandatory before activation; conditional afterward | Before passing activation tests, screening flag/reason remain NULL; once executed, Screening_Rule_Version 1.0 is in rows or associated run metadata. | Premature populated screening fields or missing executed version. | R04; §9A activation gate |
| VAL-41 | Mandatory before model inference; conditional afterward | Before documented trained inference, Predicted_Late_Probability is NULL; afterward numeric [0,1] and model provenance documented. | Fabricated/non-null pre-inference probability or out-of-range value. | R01,R02 |
| VAL-42 | Mandatory | Assessment Criticality_Class equals Items.Item_Criticality of the assessed PO. | Any disagreement. | R03 |
| VAL-43 | Mandatory initial dataset; conditional after human use | Initially zero Decision_Records; later decisions require real human entry, valid PO-review pair, unique pair and non-contradictory dates. | Fabricated initial decisions or invalid later reference. | R06; S05; schema §2.8 |

### H. Diagnostics, reproducibility, exports

| Rule | Class | Validation method / assertion | Failure or exception handling | Source |
|---|---|---|---|---|
| VAL-44 | Diagnostic | Report supplier late rates, promised/actual lead times, supplier variation and temporal deterioration/recovery patterns; no new numeric cutoff. | Warnings for suspicious patterns, not automatic failure absent documented invariant. | M01–M03; V08 |
| VAL-45 | Diagnostic | Report demand variation, inventory coverage, correlations, temporal patterns and anomalies; do not claim realism from distributions alone. | Warnings and investigation notes. | D02,D06; V08 |
| VAL-46 | Conditional (when rerun possible) | Regenerate with same full config, seed 84735, generator/dependency versions and compare normalized outputs or file hashes under documented export convention. | Nonidentical outputs under equivalent reproducible environment. | V09; Decision 1 |
| VAL-47 | Mandatory if CSV exports delivered | Compare eight CSV row counts and field values to SQLite; preserve NULL as blank CSV fields, distinguish from numeric zero. | Any mismatch or lost NULL semantics. | Decision 8; §12 |
| VAL-48 | Mandatory | Validate metadata contains synthetic provenance, seed, as_of_date, date conventions, configuration, generator version, and relevant dependency versions. | Missing required metadata or misleading claim of real HCA data. | Decision 1; V10; §12 |

## 5. Evaluation and tolerance policy

- Evaluate hard constraints over **all records** when practical (keys, FKs, counts, dates, algebra, screening consistency). Perform sampled independent stock-flow, scenario-replay and point-in-time provenance checks as already required by V05–V07; report sample selection, size and uncovered areas.
- Use exact comparison for integer quantities, dates, categories and IDs. For floating-point calculated values use a documented small numerical tolerance appropriate to stored precision (e.g., absolute tolerance `1e-6` for unrounded floating calculations); do not use tolerance to excuse substantive inconsistencies. Currency rounding must match documented generation/export precision.
- Validate assessment scenario arithmetic independently using stored baseline/delayed values; this is not equivalent to independent re-simulation. If inputs needed for a true replay are absent, record replay as NOT_EVALUABLE and explain.
- An unexpected distribution is a WARNING unless it violates an approved deterministic invariant. Do not set invented supplier late-rate, demand variance or stockout prevalence thresholds.
- No new source fields are mandatory simply to make a validation rule easier. Any check depending on unrecorded internal generator state must disclose that limitation.

## 6. Reporting contract for Python implementation

Produce `validation_report.json` with run timestamp, database path/identifier, reference metadata, overall status, counts, and a per-rule result for all VAL-01…VAL-48. Each result should contain `rule_id`, `classification`, `status`, `tables`, `records_checked`, `violations_count` (or null when not measurable), `details`, and optionally representative failing keys. Include source rule references, sampling methodology, numeric tolerance, warning notes and explicit NOT_EVALUABLE reasons. Do not expose fabricated passes.

Suggested overall statuses: `PASS`, `PASS_WITH_WARNINGS`, `INCOMPLETE`, `FAIL`. `FAIL` takes precedence over `INCOMPLETE`, which takes precedence over warning-only results. Preserve SQL NULL vs zero in CSV checks. The validator reads the SQLite database; it does not alter the database, create synthetic data, activate screening, or generate human decisions.

## 7. Known gaps and required implementation disclosures

1. **Inventory reconstruction:** The eight-table schema does not separately store daily fulfilled demand, historical unmet demand, or adjustment events. Sampled reconciliation should use what is demonstrably reconstructible; unresolved movements must be disclosed as NOT_EVALUABLE, not forced to balance with invented adjustments.
2. **Allowed categorical values:** The schema requires documented values but does not enumerate all categories. Validate against the generator’s approved configuration if supplied; otherwise report categorical-domain checks as NOT_EVALUABLE while still checking non-null/type.
3. **Feature provenance:** Rolling feature columns are not part of the eight-table schema. Recalculate them when generated feature artifacts exist; otherwise label the feature-specific check NOT_APPLICABLE or NOT_EVALUABLE as appropriate.
4. **Scenario replay:** Stored scenario metrics support algebraic checks, but a true independent replay needs point-in-time starting inventory, demand assumption, other incoming PO assumptions and common horizon conventions. Avoid requiring extra database tables to supply these.
5. **Calendar alignment:** Inclusive historical start, weekly anchor, earliest review, common horizon and numeric rounding must match generation metadata. Missing conventions should be reported, not silently invented.
6. **Screening activation:** Verify approved test cases (MR-01 only, MR-02 only, both, neither, invalid evidence, TRUE despite unrelated missing evidence, shared flags/reasons, eligibility, and cutoff) before treating activated screening results as compliant. This validator does not itself authorize activation.
7. **Decision records:** Empty at initial generation. Once genuine user decisions exist, evaluate applicable referential and uniqueness rules without interpreting human choices as synthetic outcomes.

## 8. Acceptance and change control

This specification documents the **approved Deliverable 1 framework**; it does not independently approve new scope. Changes to business logic, tables, screening conditions or generator outputs require explicit project approval and a version update. Minor validator implementation details (sample seed, reporting format, numerical precision) must be recorded and must not change business meaning.

## 9. References (project-controlled)

1. *Phase 1 Deliverable 3 — Relational Database Schema* (approved eight-table logical design).
2. *Supplier Risk DSS — Synthetic Data Generation Rules*, v1.1, approved 2026-10-10, especially §§3–10 and §12.
3. Deliverable 1 approval in this conversation: 48-rule validation framework; end-of-day receipts-before-demand convention; source-of-truth and no-scope-creep principles.
