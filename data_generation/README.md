# Original Data Generation and Independent Validation

## Purpose

This directory preserves the original synthetic-data generator,
approved specifications, independent database validator and
historical validation results.

The application uses the approved database at:

    data/supplier_risk.db

The original generator must not be run against this database.

## Configuration

- Suppliers: 100
- Items: 200
- Locations: 5
- Historical months: 24
- Reference date: 2026-10-09
- Random seed: 84735
- Generator version: 1.0.0
- Approved generation specification: 1.1

See supplier_risk_output/generation_metadata.json for the original
configuration and recorded dependency versions.

## Dependencies

The generator requires Python and NumPy.

The independent database validator uses the Python standard library.

The retained requirements.txt is historical and includes dependencies
associated with the original MVP. Consult the recorded generation
metadata for the original NumPy version.

## Optional isolated data generation

Run the following commands from the repository root only if
regeneration is specifically required.

    $out = Join-Path (Get-Location).Path "reproduction_local/generated"

    if (Test-Path $out) {
        throw "Choose a new, unused reproduction directory."
    }

    python data_generation/generate_supplier_risk.py --suppliers 100 --items 200 --locations 5 --history-months 24 --as-of-date 2026-10-09 --seed 84735 --output-dir "$out"

WARNING: The original generator deletes an existing supplier_risk.db
in its selected output directory. Never use data/ or the original
supplier_risk_output/ as the regeneration destination.

Identical seeds alone do not establish byte-identical reproduction
across software versions.

## Optional independent database validation

The following procedure opens the approved database in read-only mode.
It writes a new report outside the original evidence directories.

    New-Item -ItemType Directory -Path reproduction_local -Force

    python data_generation/supplier_risk_validator_v1_2.py --db data/supplier_risk.db --metadata data_generation/supplier_risk_output/generation_metadata.json --generator-source data_generation/generate_supplier_risk.py --output reproduction_local/database_validation.json

Original CSV exports can optionally be supplied through --csv-dir.
Without the exports, the CSV-to-SQLite comparison is not evaluable.

Exit codes:

- 0: PASS or PASS_WITH_WARNINGS
- 1: FAIL
- 2: Database read failure
- 3: INCOMPLETE

The new result must not overwrite historical validation reports.
Different optional inputs may produce different rule coverage.

## Existing validation evidence

The original generation and independent validation reports are
preserved under supplier_risk_output/.

The latest historical independent validation report recorded:

- 40 PASS
- 0 FAIL
- 3 NOT_EVALUABLE
- 5 NOT_APPLICABLE

Overall status: INCOMPLETE.

The generator's internal checks are distinct from independent
validation. Neither establishes real-world data representativeness.

T08 and T23 remain documented limitations. See the final validation
matrix, memo and Week 12 evidence for details.

## Reproduction policy

The supplied original database and frozen models are authoritative
for evaluating the final prototype.

Regeneration and retraining are optional research reconstruction
activities, not prerequisites for running the submitted DSS.