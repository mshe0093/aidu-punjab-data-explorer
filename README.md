# AIDU Punjab District Socio-Economic & Development Explorer (`PROJ-01`)

Internship project for the **Artificial Intelligence Delivery Unit (AIDU)**, Services & General Administration Department (S&GAD), Government of the Punjab.

## Project Structure

```text
aidu-punjab-data-explorer/
├── data/
│   ├── raw/                  # Raw CSV/XLSX datasets from Open Data Pakistan
│   ├── cleaned/              # Standardized staging CSVs & audit_metrics.json
│   └── punjab_open_data.db   # Generated SQLite database (gitignored)
├── scripts/
│   ├── clean_and_audit.py    # Week 2: pandas audit, standardization & ETL
│   ├── load_db.py            # Week 2: SQLite schema builder & FK verifier
│   └── run_queries.py        # Week 2: executes sql/exploration_queries.sql
├── sql/
│   ├── schema.sql            # Normalized 3-table relational DDL
│   └── exploration_queries.sql # Verification & cross-sector SQL queries
├── reports/
│   └── data_quality_summary.md # Week 2 data-quality & exploratory SQL report
└── requirements.txt
```

## Quick Start (Week 2 Pipeline)

```powershell
pip install -r requirements.txt
python scripts/clean_and_audit.py
python scripts/load_db.py
python scripts/run_queries.py
```
