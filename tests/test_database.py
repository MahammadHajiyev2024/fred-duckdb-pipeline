from src.database import get_connection


def test_init_db_does_not_create_unused_staging_table(temp_db):
    with get_connection() as con:
        tables = {
            row[0]
            for row in con.execute("SELECT table_name FROM information_schema.tables").fetchall()
        }

    assert "staging_macro_indicators" not in tables
