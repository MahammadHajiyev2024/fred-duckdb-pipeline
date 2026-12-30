import pandas as pd

from src import database
from src.database import get_connection
from src.ingestion import extract_fred_data, transform_and_load


def test_extract_fred_data_sets_a_request_timeout(monkeypatch):
    captured = {}

    class FakeResponse:
        text = "observation_date,DGS10\n2023-01-02,3.5\n"

        def raise_for_status(self):
            pass

    def fake_get(*args, **kwargs):
        captured["timeout"] = kwargs.get("timeout")
        return FakeResponse()

    monkeypatch.setattr("src.ingestion.requests.get", fake_get)

    extract_fred_data(["DGS10"])

    assert captured["timeout"] is not None


def _raw_df():
    return pd.DataFrame(
        {
            "metric_date": pd.to_datetime(["2022-12-31", "2023-01-02", "2023-01-03", "2023-01-04"]),
            "DGS10": [3.5, None, 3.7, 3.8],
            "DCOILWTICO": [70.0, 71.0, None, 72.0],
        }
    )


def test_transform_and_load_forward_fills_and_filters_pre_2023(temp_db):
    transform_and_load(_raw_df())

    with get_connection() as con:
        result = con.execute(
            "SELECT metric_date, yield_10y, oil_wti FROM fact_macro_metrics ORDER BY metric_date"
        ).fetchdf()

    # 2022-12-31 is dropped by the 2023-01-01 cutoff.
    assert result["metric_date"].dt.strftime("%Y-%m-%d").tolist() == [
        "2023-01-02",
        "2023-01-03",
        "2023-01-04",
    ]
    # Missing 2023-01-02 yield is forward-filled from the (later-filtered-out) 2022-12-31 row.
    assert result["yield_10y"].tolist() == [3.5, 3.7, 3.8]
    # Missing 2023-01-03 oil price is forward-filled from 2023-01-02.
    assert result["oil_wti"].tolist() == [71.0, 71.0, 72.0]


def test_transform_and_load_is_idempotent(temp_db):
    transform_and_load(_raw_df())
    transform_and_load(_raw_df())

    with get_connection() as con:
        row_count = con.execute("SELECT COUNT(*) FROM fact_macro_metrics").fetchone()[0]

    assert row_count == 3


def test_new_indicator_only_requires_a_config_change(tmp_path, monkeypatch):
    """Wiring in a new FRED series should mean adding one INDICATORS entry,
    not touching the schema DDL or the transform/load SQL by hand."""
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test_macro_analytics.duckdb")
    monkeypatch.setitem(database.INDICATORS, "FAKESYM", "fake_metric")
    database.init_db()

    raw_df = pd.DataFrame(
        {
            "metric_date": pd.to_datetime(["2023-01-02"]),
            "DGS10": [3.5],
            "DCOILWTICO": [70.0],
            "FAKESYM": [1.23],
        }
    )
    transform_and_load(raw_df)

    with get_connection() as con:
        result = con.execute("SELECT fake_metric FROM fact_macro_metrics").fetchdf()

    assert result["fake_metric"].tolist() == [1.23]


def test_reloading_an_existing_row_refreshes_updated_at(temp_db):
    transform_and_load(_raw_df())
    with get_connection() as con:
        con.execute("UPDATE fact_macro_metrics SET updated_at = TIMESTAMP '2000-01-01'")

    transform_and_load(_raw_df())

    with get_connection() as con:
        oldest = con.execute("SELECT MIN(updated_at) FROM fact_macro_metrics").fetchone()[0]

    assert oldest.year > 2000


def test_values_not_yet_published_stay_null(temp_db):
    """FRED can publish one series days after the other. Repeating its last
    value over those days would pass off stale data as real."""
    transform_and_load(
        pd.DataFrame(
            {
                "metric_date": pd.to_datetime(["2023-01-02", "2023-01-03", "2023-01-04"]),
                "DGS10": [3.5, 3.6, 3.7],
                "DCOILWTICO": [70.0, None, None],
            }
        )
    )

    with get_connection() as con:
        rows = con.execute(
            "SELECT yield_10y, oil_wti FROM fact_macro_metrics ORDER BY metric_date"
        ).fetchall()

    assert rows == [(3.5, 70.0), (3.6, None), (3.7, None)]
