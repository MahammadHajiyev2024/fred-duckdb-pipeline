# Analytics Pipeline (DuckDB + FRED)

A small, idempotent ELT pipeline that pulls macroeconomic indicators from the
[Federal Reserve Economic Data (FRED)](https://fred.stlouisfed.org/) service
into a local [DuckDB](https://duckdb.org/) database, ready for analysis in
SQL, pandas, or the included notebook.

Currently tracks two daily series:

| Symbol       | Description                          |
|--------------|---------------------------------------|
| `DGS10`      | 10-Year Treasury Constant Maturity Rate |
| `DCOILWTICO` | WTI Crude Oil Price                   |

## Why this exists

FRED publishes a huge range of clean, public macro data, but it's scattered
across individual CSV endpoints and needs cleaning (missing values on
holidays/weekends, mismatched date ranges) before it's analysis-ready. This
project automates that: extract raw series -> clean & align in pandas ->
upsert into a queryable analytical table, no API key required.

## How it works

![Architecture: main.py extracts two daily series from FRED, cleans them and loads them into a DuckDB table, which the notebook reads](docs/architecture.drawio.svg)

1. **Extract** (`src/ingestion.py::extract_fred_data`) — downloads each
   series directly from FRED's public `fredgraph.csv` endpoint and merges
   them into a single dataframe on date.
2. **Transform** (`src/ingestion.py::transform_and_load`) — coerces values to
   numeric, sorts by date, forward-fills gaps (e.g. weekends/holidays when
   markets are closed), and restricts the result to `2023-01-01` onward. Days
   after a series' last published value stay `NULL` until FRED publishes them.
3. **Load** — upserts into `fact_macro_metrics` via DuckDB's
   `INSERT OR REPLACE`, keyed on `metric_date`, so re-running the pipeline is
   always safe (no duplicate or stale rows).

## Data model

`fact_macro_metrics` (`data/macro_analytics.duckdb`):

| Column       | Type      | Notes                        |
|--------------|-----------|-------------------------------|
| `metric_date`| `DATE`    | Primary key                   |
| `yield_10y`  | `DOUBLE`  | From `DGS10`                  |
| `oil_wti`    | `DOUBLE`  | From `DCOILWTICO`             |
| `updated_at` | `TIMESTAMP` | Set each time the row is loaded |

Schema DDL lives in `src/database.py::init_db`.

## Project structure

```
main.py                                # orchestrates the pipeline
src/
  database.py                          # DuckDB connection + schema DDL
  ingestion.py                         # extract / transform / load
tests/
  conftest.py                          # isolates tests from the real .duckdb file
  test_ingestion.py                    # cleaning, filtering, idempotency
docs/
  architecture.drawio.svg              # diagram above, editable in draw.io
notebooks/
  01_eda_and_exploration.ipynb         # exploratory analysis against the DuckDB file
data/
  macro_analytics.duckdb               # pipeline output (checked in for convenience)
```

## Setup & usage

Requires [uv](https://docs.astral.sh/uv/) and Python 3.14+ (pinned in
`.python-version`).

```bash
uv sync              # install dependencies
uv run main.py       # run the pipeline: init DB -> extract -> transform -> load
uv run pytest        # run the test suite
```

To explore the data interactively, open `notebooks/01_eda_and_exploration.ipynb`
(the `dev` dependency group installs the Jupyter kernel).

## Adding a new indicator

`src/database.py::INDICATORS` is the single source of truth mapping each
FRED series ID to its `fact_macro_metrics` column — it drives both the
table schema and the transform/load SQL, and `main.py`'s `SYMBOLS` list is
derived from it. Wiring in a new series takes one edit: add its FRED series
ID and desired column name to `INDICATORS`. On the next run, `init_db` adds the
column to an existing database and the load backfills its history.

## Design notes

- **No API key**: FRED's `fredgraph.csv` endpoint is public, so the pipeline
  has zero credentials to manage — a deliberate tradeoff for a small,
  self-contained demo over using the authenticated FRED API.
- **Idempotent by construction**: `INSERT OR REPLACE` on a primary key means
  the pipeline can be re-run any number of times (e.g. on a schedule) without
  producing duplicates or requiring manual cleanup.
- **DuckDB over Postgres/SQLite**: single-file, zero-server analytical
  database that's fast for the columnar aggregations this kind of time-series
  data is typically queried with.
