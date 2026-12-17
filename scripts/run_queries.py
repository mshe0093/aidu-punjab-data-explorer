"""Week 2 (ASG-01): Execute and Display All SQL Exploration Queries.

Runs every query in `sql/exploration_queries.sql` against
`data/punjab_open_data.db` using Python's built-in sqlite3 module (no external
sqlite3 CLI required on Windows).
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "punjab_open_data.db"
SQL_PATH = PROJECT_ROOT / "sql" / "exploration_queries.sql"


def parse_named_queries(sql_text: str) -> list[tuple[str, str]]:
    queries: list[tuple[str, str]] = []
    current_title = ""
    current_lines: list[str] = []

    for line in sql_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("-- Q"):
            if current_lines:
                stmt = "\n".join(current_lines).strip()
                if stmt:
                    queries.append((current_title, stmt))
                current_lines = []
            current_title = stripped.lstrip("- ").strip()
        elif stripped.startswith("--"):
            continue
        else:
            if stripped or current_lines:
                current_lines.append(line)

    if current_lines:
        stmt = "\n".join(current_lines).strip()
        if stmt:
            queries.append((current_title, stmt))
    return queries


def main() -> None:
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    queries = parse_named_queries(sql_text)

    pd.set_option("display.max_columns", None)
    pd.set_option("display.width", 140)

    with sqlite3.connect(DB_PATH) as conn:
        for title, stmt in queries:
            print(f"\n{'=' * 78}\n{title}\n{'=' * 78}")
            df = pd.read_sql_query(stmt, conn)
            print(df.to_string(index=False))


if __name__ == "__main__":
    main()
