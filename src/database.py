# src/database.py
import duckdb
from pathlib import Path

# Anchor path relative to this file's location:
# __file__ -> src/database.py
# .parent  -> src/
# .parent  -> 01-analytics-pipeline-duckdb/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_ROOT / "data" / "macro_analytics.duckdb"

# Single source of truth for tracked series: FRED symbol -> fact_macro_metrics
# column. Adding an indicator means adding one entry here (see README).
INDICATORS = {
    "DGS10": "yield_10y",
    "DCOILWTICO": "oil_wti",
}

def get_connection() -> duckdb.DuckDBPyConnection:
    """Establishes and returns a connection to the persistent DuckDB file."""
    # Ensure the data directory exists inside project root
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(DB_PATH))

def init_db() -> None:
    """Initializes the database schema using explicit DDL statements."""
    with get_connection() as con:
        # Using explicit DDL is more professional than letting Pandas infer types
        indicator_columns = ",\n                ".join(
            f"{column} DOUBLE" for column in INDICATORS.values()
        )
        con.execute(f"""
            CREATE TABLE IF NOT EXISTS fact_macro_metrics (
                metric_date DATE PRIMARY KEY,
                {indicator_columns},
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # CREATE TABLE IF NOT EXISTS leaves an existing table untouched, so add
        # columns for any indicators introduced since it was created.
        for column in INDICATORS.values():
            con.execute(
                f"ALTER TABLE fact_macro_metrics ADD COLUMN IF NOT EXISTS {column} DOUBLE"
            )
