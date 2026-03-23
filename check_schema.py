"""Script to check database schema"""
import sqlite3

conn = sqlite3.connect("analysis.db")
cursor = conn.cursor()

# Get all tables
tables = cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
print("=" * 60)
print("TABLES IN DATABASE:")
print("=" * 60)
for t in tables:
    print(f"  - {t[0]}")

print("\n")
for table in tables:
    table_name = table[0]
    print("=" * 60)
    print(f"TABLE: {table_name}")
    print("=" * 60)
    
    # Get columns
    cols = cursor.execute(f"PRAGMA table_info('{table_name}')").fetchall()
    print("COLUMNS:")
    for c in cols:
        print(f"    {c[1]:30s} ({c[2]})")
    
    # Get row count
    count = cursor.execute(f"SELECT COUNT(*) FROM '{table_name}'").fetchone()[0]
    print(f"\nROW COUNT: {count}")
    
    # Get sample data
    print("\nSAMPLE DATA (first 3 rows):")
    sample = cursor.execute(f"SELECT * FROM '{table_name}' LIMIT 3").fetchall()
    for row in sample:
        print(f"    {row}")
    
    # Get unique values for text columns (first 5)
    print("\nUNIQUE VALUES FOR TEXT COLUMNS:")
    for c in cols:
        col_name = c[1]
        col_type = c[2].upper()
        if "INT" not in col_type and "REAL" not in col_type and "FLOAT" not in col_type:
            try:
                unique_vals = cursor.execute(f"SELECT DISTINCT \"{col_name}\" FROM '{table_name}' LIMIT 10").fetchall()
                vals = [str(v[0]) for v in unique_vals if v[0] is not None]
                print(f"    {col_name}: {vals}")
            except Exception as e:
                print(f"    {col_name}: ERROR - {e}")
    print("\n")

conn.close()
