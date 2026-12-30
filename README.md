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

## Results

Both charts come from the notebook and cover January 2023 to December 28, 2026.

![Line chart of the 10-year Treasury yield and the WTI oil price from 2023 to 2026](docs/images/yield-vs-oil.png)

Oil fell to about $55 in December 2025, then doubled to a peak of about $115 in April 2026. The 10-year yield
reached its own high of 5.31% in October 2026.

![Chart of the rolling 30-day correlation between the yield and the oil price, mostly above zero](docs/images/rolling-correlation.png)

This chart shows how closely the two move together over the last 30 weekdays. A value near 1 means they rise
and fall together, and a value below 0 means they move in opposite directions. The correlation was positive about
three quarters of the time, but it changed direction often, so one is not a reliable guide to the other.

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
| docs      | Architecture diagram, editable in draw.io, and charts |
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
