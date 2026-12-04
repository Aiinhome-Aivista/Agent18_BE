"""
Migration: Add last_file_id and last_synced_at columns to connectors table.
Run once to fix: Unknown column 'connectors.last_file_id' in 'field list'

Compatible with MySQL 5.7+ (no IF NOT EXISTS on ALTER COLUMN).
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.database import engine
from sqlalchemy import text

COLUMNS_TO_ADD = [
    ("last_file_id",   "INT      NULL"),
    ("last_synced_at", "DATETIME NULL"),
]

TABLE = "connectors"
DB    = "manufacturing_agent"

def column_exists(conn, table, column, db):
    result = conn.execute(text(
        "SELECT COUNT(*) FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = :db AND TABLE_NAME = :table AND COLUMN_NAME = :col"
    ), {"db": db, "table": table, "col": column})
    return result.scalar() > 0


def run():
    with engine.connect() as conn:
        for col_name, col_def in COLUMNS_TO_ADD:
            if column_exists(conn, TABLE, col_name, DB):
                print(f"[SKIP] Column '{col_name}' already exists.")
                continue
            sql = f"ALTER TABLE {TABLE} ADD COLUMN {col_name} {col_def}"
            try:
                conn.execute(text(sql))
                conn.commit()
                print(f"[OK]   Added column: {col_name} {col_def}")
            except Exception as e:
                print(f"[FAIL] {col_name}: {e}")
                raise

    print("\nMigration complete. Restart the backend now.")


if __name__ == "__main__":
    run()
