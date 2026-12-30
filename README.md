# Small Macroeconomic Analytics Pipeline

[![CI](https://github.com/MahammadHajiyev2024/fred-duckdb-pipeline/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MahammadHajiyev2024/fred-duckdb-pipeline/actions/workflows/ci.yml)

A small Python pipeline that collects daily US Treasury yields and oil prices, stores them in a DuckDB
database, and analyzes them in a Jupyter notebook.

## Overview

The Federal Reserve Bank of St. Louis publishes a large amount of free economic data through a service called
FRED. Each series is a separate download, with gaps on market holidays and different end dates. This pipeline
downloads the series, lines them up by date, cleans them, and saves them in one table that is ready to query.
It does not need an API key.

It currently tracks the 10-year US Treasury yield and the price of WTI crude oil, starting in January 2023. The
notebook charts both and shows how closely they move together over time.

## Architecture

![Architecture: a Python pipeline extracts two daily series from FRED, cleans them and loads them into a DuckDB table, which the notebook reads](docs/architecture.drawio.svg)

1. **Extract** downloads each series from FRED as a CSV and joins them by date.
2. **Transform** converts the values to numbers, sorts them by date, and fills holiday gaps with the last known
   value. Recent days that FRED has not published yet stay empty until a later run.
3. **Load** adds one row per date. If the date is already in the table, its row is replaced, so the pipeline is
   safe to run again at any time.

## Data Model

The pipeline writes to one table, fact_macro_metrics, with one row per date.

| Column      | Type      | Description                                  |
|-------------|-----------|----------------------------------------------|
| metric_date | DATE      | Date of the values, used as the primary key  |
| yield_10y   | DOUBLE    | 10-year US Treasury yield, in percent        |
| oil_wti     | DOUBLE    | WTI crude oil price, in US dollars per barrel |
| updated_at  | TIMESTAMP | When the row was last loaded                 |

## Setup

You need [uv](https://docs.astral.sh/uv/) and Python 3.14 or later.

```bash
uv sync           # install dependencies
uv run main.py    # run the pipeline
uv run pytest     # run the tests
```

To explore the data, open the notebook in the notebooks folder. The database file is included in the repo, so
the notebook works without running the pipeline first.

## Project Structure

| Path      | Contents                                              |
|-----------|-------------------------------------------------------|
| main.py   | Runs the pipeline from start to finish                |
| src       | Database setup and the extract, transform and load steps |
| tests     | Tests, which use a temporary database                 |
| notebooks | Exploratory analysis and charts                       |
| docs      | Architecture diagram, editable in draw.io             |
| data      | The DuckDB database file                              |

## Adding a New Series

Add the FRED series ID and a column name to the INDICATORS dictionary in src/database.py. The next run adds the
column to the table and loads its history. No other code needs to change.

## Design Decisions

- **Public CSV downloads instead of the FRED API.** There are no credentials to manage, which suits a project of
  this size.
- **DuckDB instead of a database server.** The whole database is a single file, and it is fast at the kind of
  queries used on time series.
- **Empty values instead of guesses.** One series is often published a few days after the other. Repeating the
  last value would make old data look current, so those days are left empty.

## Data Source

Both series come from FRED, Federal Reserve Bank of St. Louis. They are in the public domain, with citation
requested.

- [10-year US Treasury yield](https://fred.stlouisfed.org/series/DGS10): Board of Governors of the Federal
  Reserve System
- [WTI crude oil price](https://fred.stlouisfed.org/series/DCOILWTICO): U.S. Energy Information Administration

This project is not affiliated with or endorsed by the Federal Reserve Bank of St. Louis.

## License

The code is released under the [MIT License](LICENSE).
