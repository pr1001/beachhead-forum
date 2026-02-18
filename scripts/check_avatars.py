# /// script
# requires-python = ">=3.11"
# dependencies = ["duckdb>=1.0"]
# ///
import duckdb
con = duckdb.connect("docs/data/beachhead.duckdb", read_only=True)
for row in con.execute("SELECT id, name, avatar, avatar_size FROM ibf_members ORDER BY posts DESC").fetchall():
    print(f"  id={row[0]} name={row[1]} avatar={row[2]!r} size={row[3]!r}")
