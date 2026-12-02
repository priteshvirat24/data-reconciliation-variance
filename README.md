# Data Reconciliation & Variance Analysis Automation

Reproducible reconciliation of 50,000+ synthetic transaction records from two source systems. It pairs records on business keys, classifies breaks (timing, mapping, missing records, amount variance), writes an exception report with suggested commentary, and records maker-checker control results.

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m reconciliation.pipeline --records 50000 --output outputs
```

Outputs: `reconciliation_summary.csv`, `exceptions.csv`, `control_log.csv`, and `reconciliation.xlsx` (if `openpyxl` is available). CSV files are always written. Demo data is fictional. See `docs/SOP.md` for the operating procedure and `sql/queries.sql` for reporting queries.
