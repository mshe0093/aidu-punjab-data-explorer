"""Week 2 (ASG-01): SQLite Relational Database Loader & Integrity Verifier.

Creates `data/punjab_open_data.db` from `sql/schema.sql`, bulk-loads the
cleaned staging CSVs (`districts.csv`, `indicators.csv`, `observations.csv`),
and verifies foreign-key integrity and row counts.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "cleaned"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
DB_PATH = PROJECT_ROOT / "data" / "punjab_open_data.db"


def load_database() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(schema_sql)

        for table in ("districts", "indicators", "observations"):
            csv_path = CLEAN_DIR / f"{table}.csv"
            df = pd.read_csv(csv_path)
            df.to_sql(table, conn, if_exists="append", index=False)

        # Verify foreign key constraints
        fk_errors = conn.execute("PRAGMA foreign_key_check;").fetchall()
        if fk_errors:
            raise RuntimeError(f"Foreign key violations detected: {fk_errors}")

        # Verify row counts
        print(f"Database created at: {DB_PATH}")
        for table in ("districts", "indicators", "observations"):
            count = conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
            print(f"  {table:15s}: {count} rows")


if __name__ == "__main__":
    load_database()
