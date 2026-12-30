from src import database
from src.database import get_connection


def test_init_db_does_not_create_unused_staging_table(temp_db):
    with get_connection() as con:
        tables = {
            row[0]
            for row in con.execute("SELECT table_name FROM information_schema.tables").fetchall()
        }

    assert "staging_macro_indicators" not in tables


def test_init_db_adds_column_for_new_indicator_to_existing_table(temp_db, monkeypatch):
    """The checked-in .duckdb file already has the table, so a new INDICATORS
    entry has to reach it without losing the rows already loaded."""
    with get_connection() as con:
        con.execute(
            "INSERT INTO fact_macro_metrics (metric_date, yield_10y, oil_wti) "
            "VALUES ('2023-01-02', 3.5, 70.0)"
        )

    monkeypatch.setitem(database.INDICATORS, "FAKESYM", "fake_metric")
    database.init_db()

    with get_connection() as con:
        columns = [row[0] for row in con.execute("DESCRIBE fact_macro_metrics").fetchall()]
        rows = con.execute("SELECT yield_10y, oil_wti FROM fact_macro_metrics").fetchall()

    assert "fake_metric" in columns
    assert rows == [(3.5, 70.0)]
