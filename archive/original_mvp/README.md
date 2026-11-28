# Supplier Risk and Resilience Decision Support System (DSS)

## Project Overview

This project is a Streamlit-based decision-support application designed to help procurement managers assess supplier delivery risks and potential inventory shortages in a healthcare procurement setting.

The system uses synthetic procurement, inventory, demand, and supplier data.

The application supports:

1. Weekly Risk Review
2. Purchase Order and Supplier Risk Details
3. Delivery Delay Scenario Comparison
4. Management Review
5. Options and Decision Recording

The system provides scenario-based decision support. It does not currently use a trained predictive model or automatically make procurement decisions.

## Requirements

- Python 3.13 (developed using Python 3.13.14)
- Git and Git LFS
- Dependencies listed in `requirements.txt`

## Installation

Clone the repository:

```powershell
git clone https://github.com/basseyndongesit/Supplier-Risk-DSS.git
cd Supplier-Risk-DSS
```

Create and activate a virtual environment on Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install the required libraries:

```powershell
python -m pip install -r requirements.txt
```

Confirm that the database exists at:

` supplier_risk_output/supplier_risk.db `

The SQLite database is managed through Git LFS. If the file was not downloaded automatically, run:

```powershell
git lfs pull
```

## Running the Application

Start Streamlit:

```powershell
python -m streamlit run app.py
```

Open the local URL shown in the terminal, usually:

`http://localhost:8501`

The application reads from the validated synthetic SQLite database.

## Dataset

The `supplier_risk_output/` folder contains:

- `supplier_risk.db`, the authoritative SQLite database
- CSV exports of the eight database tables
- Generation metadata
- Validation reports

The dataset contains 100 suppliers, 200 items, five locations, and 24 months of synthetic historical data.

## Data Validation

The project includes scripts for data generation, independent validation, and targeted MVP quality assurance.

The pre-model MVP passed 30 targeted QA checks with zero failures for the selected test purchase order and review date.

Some limitations remain, including independent receipt attribution, receipt timing verification, and complete historical feature provenance.

The synthetic data has not been externally calibrated to real healthcare procurement operations.

## Decision Records

The application saves user-entered decisions in a separate local SQLite database named `decision_records_local.db`.

This file is excluded from GitHub to keep individual users' records separate.

Do not enter real patient information or confidential procurement information into the application.

## Project Status

Pre-model MVP: conditionally accepted for local research and demonstration.

Future development: late-delivery prediction using chronological model validation.

## Academic Use

Developed as part of a Master's Research Project in Analytics.