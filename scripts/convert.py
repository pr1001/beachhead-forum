# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "duckdb>=1.0",
# ]
# ///
"""Convert MySQL dump from Beachhead forum backup to DuckDB, stripping sensitive fields."""

import re
import sys
from pathlib import Path

import duckdb

SQL_FILE = Path(__file__).resolve().parent.parent.parent / "beachhead-backup" / "backup-9.3.2024_19-38-03_beachhea" / "mysql" / "beachhea_members.sql"
DB_FILE = Path(__file__).resolve().parent.parent / "docs" / "data" / "beachhead.duckdb"

# Tables to include (None = include all columns)
INCLUDE_TABLES: dict[str, dict | None] = {
    "ibf_members": {"strip_columns": {"password", "email", "ip_address", "validate_key", "new_pass"}},
    "ibf_posts": {"strip_columns": {"ip_address"}},
    "ibf_topics": None,
    "ibf_forums": {"strip_columns": {"password"}},
    "ibf_polls": None,
    "ibf_voters": None,
    "ibf_stats": None,
    "ibf_attachments": None,
    "ibf_calendar_events": None,
    "ibf_categories": None,
    "ibf_emoticons": None,
    "ibf_groups": None,
    "ibf_titles": None,
    "ibf_contacts": None,
    "ibf_member_extra": None,
    # Lending tracker
    "lnd_events": None,
    "lnd_iae": None,
    "lnd_items": None,
    "lnd_pae": None,
    "lnd_transactions": None,
    "lnd_uae": None,
    "lnd_uai": None,
    "lnd_users": None,
    # Media catalog
    "opendb_borrowed_item": None,
    "opendb_item": None,
    "opendb_item_attribute": None,
    "opendb_item_instance": None,
    "opendb_review": None,
    "opendb_s_attribute_type": None,
    "opendb_s_attribute_type_lookup": None,
    "opendb_s_item_attribute_type": None,
    "opendb_s_item_type": None,
    "opendb_s_status_type": None,
    "opendb_user": None,
    # Notes
    "notes": None,
}

# Tables to explicitly exclude
EXCLUDE_TABLES = {
    "ibf_messages", "ibf_sessions", "ibf_search_results",
    "ibf_admin_sessions", "ibf_admin_logs", "ibf_moderator_logs",
}

# MySQL type → DuckDB type mapping
TYPE_MAP = {
    "bigint": "BIGINT",
    "int": "INTEGER",
    "mediumint": "INTEGER",
    "smallint": "SMALLINT",
    "tinyint": "SMALLINT",
    "varchar": "VARCHAR",
    "char": "VARCHAR",
    "text": "VARCHAR",
    "mediumtext": "VARCHAR",
    "longtext": "VARCHAR",
    "float": "FLOAT",
    "double": "DOUBLE",
    "decimal": "DECIMAL",
    "date": "DATE",
    "datetime": "TIMESTAMP",
    "timestamp": "TIMESTAMP",
    "enum": "VARCHAR",
    "set": "VARCHAR",
    "blob": "BLOB",
    "mediumblob": "BLOB",
    "longblob": "BLOB",
}


def parse_mysql_type(mysql_type: str) -> str:
    """Convert a MySQL column type to a DuckDB type."""
    mysql_type = mysql_type.lower().strip()
    # Extract base type (e.g., 'bigint' from 'bigint(20)')
    match = re.match(r"(\w+)(?:\(([^)]+)\))?", mysql_type)
    if not match:
        return "VARCHAR"
    base = match.group(1)
    if base == "enum":
        return "VARCHAR"
    return TYPE_MAP.get(base, "VARCHAR")


def parse_create_table(statement: str) -> tuple[str, list[tuple[str, str]]]:
    """Parse a CREATE TABLE statement, return (table_name, [(col_name, duckdb_type), ...])."""
    # Extract table name
    m = re.search(r"CREATE TABLE\s+`?(\w+)`?", statement)
    if not m:
        return "", []
    table_name = m.group(1)

    # Extract column definitions (between first ( and last ))
    paren_start = statement.index("(")
    # Find matching closing paren - walk backwards from end
    depth = 0
    paren_end = len(statement) - 1
    for i in range(len(statement) - 1, -1, -1):
        if statement[i] == ")":
            depth += 1
        elif statement[i] == "(":
            depth -= 1
            if depth == 0:
                paren_end = i
                break
    # Actually, find the body between first ( and the matching )
    body = statement[paren_start + 1:]
    # Remove everything after ENGINE= or the closing );
    body = re.split(r"\)\s*(?:ENGINE|TYPE)\s*=", body)[0]

    columns = []
    for line in body.split("\n"):
        line = line.strip().rstrip(",")
        if not line or line.startswith("PRIMARY") or line.startswith("KEY") or line.startswith("UNIQUE") or line.startswith("INDEX") or line.startswith("CONSTRAINT") or line.startswith(")"):
            continue
        # Match column: `col_name` type...
        col_match = re.match(r"`(\w+)`\s+(\w+(?:\([^)]*\))?)", line)
        if col_match:
            col_name = col_match.group(1)
            col_type = parse_mysql_type(col_match.group(2))
            columns.append((col_name, col_type))

    return table_name, columns


def parse_values(values_str: str) -> list[list[str | None]]:
    """Parse the VALUES portion of an INSERT statement into rows of raw string values."""
    rows = []
    i = 0
    n = len(values_str)

    while i < n:
        # Find start of row
        while i < n and values_str[i] != "(":
            i += 1
        if i >= n:
            break
        i += 1  # skip (

        row = []
        while i < n:
            # Skip whitespace
            while i < n and values_str[i] in " \t\r\n":
                i += 1
            if i >= n:
                break

            if values_str[i] == ")":
                i += 1
                break
            elif values_str[i] == ",":
                i += 1
                continue
            elif values_str[i] == "'" :
                # Quoted string
                i += 1
                parts = []
                while i < n:
                    if values_str[i] == "\\" :
                        if i + 1 < n:
                            next_char = values_str[i + 1]
                            if next_char == "'":
                                parts.append("'")
                            elif next_char == "\\":
                                parts.append("\\")
                            elif next_char == "n":
                                parts.append("\n")
                            elif next_char == "r":
                                parts.append("\r")
                            elif next_char == "t":
                                parts.append("\t")
                            elif next_char == "0":
                                parts.append("\0")
                            else:
                                parts.append(next_char)
                            i += 2
                        else:
                            parts.append("\\")
                            i += 1
                    elif values_str[i] == "'":
                        # Check for '' escape
                        if i + 1 < n and values_str[i + 1] == "'":
                            parts.append("'")
                            i += 2
                        else:
                            i += 1
                            break
                    else:
                        parts.append(values_str[i])
                        i += 1
                row.append("".join(parts))
            elif values_str[i:i+4].upper() == "NULL":
                row.append(None)
                i += 4
            else:
                # Unquoted value (number)
                start = i
                while i < n and values_str[i] not in ",) \t\r\n":
                    i += 1
                row.append(values_str[start:i])

        rows.append(row)

    return rows


def main():
    if not SQL_FILE.exists():
        print(f"SQL file not found: {SQL_FILE}")
        sys.exit(1)

    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    if DB_FILE.exists():
        DB_FILE.unlink()

    print(f"Reading {SQL_FILE}...")
    sql_content = SQL_FILE.read_text(encoding="latin-1")

    # Split into statements (separated by ; at end of line)
    # We'll parse CREATE TABLE and INSERT INTO statements
    print("Parsing SQL dump...")

    # Find all CREATE TABLE blocks
    create_pattern = re.compile(
        r"CREATE TABLE\s+`?(\w+)`?\s*\(.*?\)\s*(?:ENGINE|TYPE)\s*=\s*\w+[^;]*;",
        re.DOTALL
    )
    creates: dict[str, str] = {}
    for m in create_pattern.finditer(sql_content):
        table_name = m.group(1)
        creates[table_name] = m.group(0)

    # Find all INSERT INTO blocks
    insert_pattern = re.compile(
        r"INSERT INTO\s+`?(\w+)`?\s*\([^)]+\)\s*VALUES\s*(.*?);$",
        re.DOTALL | re.MULTILINE
    )

    inserts: dict[str, list[str]] = {}
    for m in insert_pattern.finditer(sql_content):
        table_name = m.group(1)
        if table_name not in inserts:
            inserts[table_name] = []
        inserts[table_name].append(m.group(0))

    con = duckdb.connect(str(DB_FILE))

    tables_created = 0
    rows_inserted = 0

    for table_name, create_stmt in creates.items():
        if table_name in EXCLUDE_TABLES:
            print(f"  Skipping excluded table: {table_name}")
            continue
        if table_name not in INCLUDE_TABLES:
            print(f"  Skipping unlisted table: {table_name}")
            continue

        _, columns = parse_create_table(create_stmt)
        if not columns:
            print(f"  Warning: No columns parsed for {table_name}")
            continue

        table_config = INCLUDE_TABLES.get(table_name)
        strip_cols = set()
        if table_config and "strip_columns" in table_config:
            strip_cols = table_config["strip_columns"]

        # Filter out stripped columns
        filtered_columns = [(name, typ) for name, typ in columns if name not in strip_cols]

        # Create table
        col_defs = ", ".join(f'"{name}" {typ}' for name, typ in filtered_columns)
        create_sql = f'CREATE TABLE "{table_name}" ({col_defs})'
        try:
            con.execute(create_sql)
            tables_created += 1
            print(f"  Created table: {table_name} ({len(filtered_columns)} columns)")
        except Exception as e:
            print(f"  Error creating {table_name}: {e}")
            continue

        # Insert data
        if table_name not in inserts:
            continue

        all_col_names = [name for name, _ in columns]
        filtered_col_indices = [i for i, (name, _) in enumerate(columns) if name not in strip_cols]
        filtered_col_names = [all_col_names[i] for i in filtered_col_indices]

        for insert_stmt in inserts[table_name]:
            # Extract column names from INSERT INTO
            col_match = re.search(r"\(([^)]+)\)\s*VALUES", insert_stmt)
            if not col_match:
                continue
            insert_col_names = [c.strip().strip("`") for c in col_match.group(1).split(",")]

            # Map insert columns to their indices
            insert_col_indices = []
            for fc in filtered_col_names:
                try:
                    idx = insert_col_names.index(fc)
                    insert_col_indices.append(idx)
                except ValueError:
                    insert_col_indices.append(None)

            # Extract values portion
            values_start = insert_stmt.find("VALUES")
            if values_start == -1:
                continue
            values_str = insert_stmt[values_start + 6:].rstrip(";").strip()

            rows = parse_values(values_str)

            placeholders = ", ".join(["?" for _ in filtered_col_names])
            quoted_cols = ", ".join(f'"{c}"' for c in filtered_col_names)
            insert_sql = f'INSERT INTO "{table_name}" ({quoted_cols}) VALUES ({placeholders})'

            batch = []
            for row in rows:
                filtered_row = []
                for idx in insert_col_indices:
                    if idx is None or idx >= len(row):
                        filtered_row.append(None)
                    else:
                        filtered_row.append(row[idx])
                batch.append(filtered_row)

            if batch:
                try:
                    con.executemany(insert_sql, batch)
                    rows_inserted += len(batch)
                except Exception as e:
                    print(f"  Error inserting into {table_name}: {e}")
                    # Try row by row to find the problem
                    for i, r in enumerate(batch):
                        try:
                            con.execute(insert_sql, r)
                            rows_inserted += 1
                        except Exception as e2:
                            print(f"    Row {i} error: {e2}")
                            if i < 3:
                                print(f"    Row data: {r[:5]}...")

    con.close()
    print(f"\nDone! Created {tables_created} tables, inserted {rows_inserted} rows.")
    print(f"Database: {DB_FILE}")
    print(f"Size: {DB_FILE.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
