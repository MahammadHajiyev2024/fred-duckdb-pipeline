"""Entry point for the FRED -> DuckDB analytics pipeline."""
import logging

from src.database import INDICATORS, init_db
from src.ingestion import extract_fred_data, transform_and_load

# Tracked series live in src/database.py::INDICATORS — the single source of
# truth for both the fact table schema and this symbol list.
SYMBOLS = list(INDICATORS.keys())

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def main():
    logger.info("Initializing DuckDB database and schemas...")
    init_db()

    logger.info("Extracting indicators from FRED: %s", SYMBOLS)
    raw_data = extract_fred_data(SYMBOLS)

    logger.info("Transforming and upserting into fact_macro_metrics...")
    transform_and_load(raw_data)

    logger.info("Pipeline executed successfully.")


if __name__ == "__main__":
    main()
