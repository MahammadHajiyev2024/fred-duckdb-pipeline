# src/ingestion.py
import pandas as pd
import requests
import io
from src import database
from src.database import get_connection

def extract_fred_data(symbols: list[str]) -> pd.DataFrame:
    """Fetches raw time-series data directly from FRED CSV endpoints."""
    df_list = []
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    for symbol in symbols:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={symbol}"

        # Download raw content with browser headers to avoid request block
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()

        # Load CSV from bytes
        data = pd.read_csv(io.StringIO(response.text))

        # Standardize column headers to lowercase
        data.columns = [col.strip().lower() for col in data.columns]

        # Identify date column (matches 'date' or 'observation_date')
        date_col = next((c for c in data.columns if 'date' in c), None)
        if not date_col:
            raise KeyError(f"Could not find date column in FRED response. Found columns: {list(data.columns)}")

        data[date_col] = pd.to_datetime(data[date_col], errors='coerce')
        data = data.rename(columns={date_col: "metric_date", symbol.lower(): symbol})

        df_list.append(data[["metric_date", symbol]])

    # Merge datasets cleanly on metric_date
    combined_df = df_list[0]
    for next_df in df_list[1:]:
        combined_df = pd.merge(combined_df, next_df, on="metric_date", how="outer")

    return combined_df

def transform_and_load(raw_df: pd.DataFrame) -> None:
    """Cleans data and merges it into production analytical layers using DuckDB."""
    # 1. Clean data in Pandas (Type safety & Interpolation)
    for symbol in database.INDICATORS:
        raw_df[symbol] = pd.to_numeric(raw_df[symbol], errors="coerce")

    # Sort and fill holiday gaps. limit_area="inside" leaves days after a series'
    # last published value null instead of repeating stale data.
    cleaned_df = raw_df.sort_values("metric_date").ffill(limit_area="inside")

    # Filter down to the active project window (e.g., 2023 onward)
    cleaned_df = cleaned_df[cleaned_df["metric_date"] >= "2023-01-01"]

    # Rename symbol columns (e.g. DGS10) to their fact table columns (e.g. yield_10y)
    cleaned_df = cleaned_df.rename(columns=database.INDICATORS)

    # 2. Leverage DuckDB for an Upsert operation (Idempotency)
    # updated_at is set explicitly: its column default only applies to new rows.
    # Using 'cleaned_df' directly in the query strings works seamlessly with DuckDB
    columns_sql = ", ".join(["metric_date", *database.INDICATORS.values()])
    with get_connection() as con:
        con.execute(f"""
            INSERT OR REPLACE INTO fact_macro_metrics ({columns_sql}, updated_at)
            SELECT {columns_sql}, CURRENT_TIMESTAMP
            FROM cleaned_df;
        """)
