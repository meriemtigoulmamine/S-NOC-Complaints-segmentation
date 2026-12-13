"""
Dev helper: lists all tables in the local SQLite database with row counts.
"""

import sqlite3

conn = sqlite3.connect("snoc_local.db")
# List table names from the SQLite system catalog
cursor = conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in cursor.fetchall()]
print("Tables:", tables)
for t in tables:
    # Count rows in each table (brackets handle table names with special chars)
    count = conn.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
    print(f"  {t}: {count} rows")
conn.close()
