# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "duckdb>=1.0",
# ]
# ///
"""Verify the DuckDB database."""
from pathlib import Path
import duckdb

DB_FILE = Path(__file__).resolve().parent.parent / "docs" / "data" / "beachhead.duckdb"
con = duckdb.connect(str(DB_FILE), read_only=True)

print("=== Members ===")
for row in con.execute("SELECT id, name, posts FROM ibf_members ORDER BY posts DESC").fetchall():
    print(f"  {row}")

print("\n=== Verify no sensitive columns in ibf_members ===")
cols = [c[0] for c in con.execute("SELECT column_name FROM information_schema.columns WHERE table_name='ibf_members'").fetchall()]
for sensitive in ["password", "email", "ip_address", "validate_key", "new_pass"]:
    status = "STRIPPED" if sensitive not in cols else "PRESENT (bad!)"
    print(f"  {sensitive}: {status}")

print("\n=== Verify no ip_address in ibf_posts ===")
post_cols = [c[0] for c in con.execute("SELECT column_name FROM information_schema.columns WHERE table_name='ibf_posts'").fetchall()]
print(f"  ip_address: {'STRIPPED' if 'ip_address' not in post_cols else 'PRESENT (bad!)'}")

print("\n=== Forums ===")
for row in con.execute("SELECT id, name, topics, posts FROM ibf_forums").fetchall():
    print(f"  {row}")

print(f"\n=== Counts ===")
print(f"  Posts: {con.execute('SELECT count(*) FROM ibf_posts').fetchone()[0]}")
print(f"  Topics: {con.execute('SELECT count(*) FROM ibf_topics').fetchone()[0]}")

print("\n=== Tables ===")
tables = [t[0] for t in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='main' ORDER BY table_name").fetchall()]
print(f"  ibf_messages exists: {'ibf_messages' in tables}")
print(f"  Total tables: {len(tables)}")
for t in tables:
    count = con.execute(f'SELECT count(*) FROM "{t}"').fetchone()[0]
    print(f"    {t}: {count} rows")

con.close()
