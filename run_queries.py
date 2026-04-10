"""
run_queries.py
Executes all 10 analytical queries against the SQLite database, prints
formatted results, and saves output to outputs/query_results.txt.

Usage:
    python run_queries.py
"""

import sqlite3
import os
import sys
import re

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "nz_building_consents.db")
QUERIES_DIR = os.path.join(BASE_DIR, "queries")
OUTPUT_DIR = os.path.join(BASE_DIR, "outputs")
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "query_results.txt")

# Try to import tabulate for nicer formatting
try:
    from tabulate import tabulate
    HAS_TABULATE = True
except ImportError:
    HAS_TABULATE = False


def format_table(headers, rows):
    """Format a result set as a text table."""
    if HAS_TABULATE:
        return tabulate(rows, headers=headers, tablefmt="simple",
                        numalign="right", stralign="left",
                        floatfmt=".1f")

    # Manual formatting fallback
    col_widths = [len(str(h)) for h in headers]
    for row in rows:
        for i, val in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(val) if val is not None else "NULL"))

    def fmt_row(values):
        parts = []
        for i, v in enumerate(values):
            s = str(v) if v is not None else "NULL"
            parts.append(s.rjust(col_widths[i]) if isinstance(v, (int, float)) else s.ljust(col_widths[i]))
        return "  ".join(parts)

    lines = [fmt_row(headers)]
    lines.append("  ".join("-" * w for w in col_widths))
    for row in rows:
        lines.append(fmt_row(row))
    return "\n".join(lines)


def parse_queries(sql_text):
    """Split the analysis SQL file into individual queries by their header blocks."""
    blocks = re.split(r'\n-- ={60,}\n-- QUERY \d+:', sql_text)
    queries = []

    for i, block in enumerate(blocks):
        if i == 0:
            continue  # preamble

        # Extract title from first line
        lines = block.strip().split('\n')
        title_line = lines[0].strip() if lines else f"Query {i}"

        # Find the actual SQL (after the closing === line)
        sql_parts = []
        in_sql = False
        for line in lines:
            if line.startswith('-- ==') and in_sql:
                continue
            if line.startswith('-- =='):
                in_sql = True
                continue
            if in_sql:
                sql_parts.append(line)
            # Also capture comment lines for context
        sql = '\n'.join(sql_parts).strip()

        if sql:
            queries.append((title_line, sql))

    return queries


def main():
    if not os.path.isfile(DB_PATH):
        print(f"ERROR: Database not found: {DB_PATH}")
        print("Run build_database.py first.")
        sys.exit(1)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys=ON")

    # First create the view
    view_path = os.path.join(QUERIES_DIR, "create_view.sql")
    with open(view_path, "r", encoding="utf-8") as f:
        view_sql = f.read()
    conn.executescript(view_sql)
    print("Created vw_quarterly_executive view.\n")

    # Read and parse analysis queries
    queries_path = os.path.join(QUERIES_DIR, "analysis_queries.sql")
    with open(queries_path, "r", encoding="utf-8") as f:
        full_sql = f.read()

    queries = parse_queries(full_sql)

    output_lines = []
    separator = "=" * 80

    for i, (title, sql) in enumerate(queries, 1):
        header = f"QUERY {i}: {title}"
        print(separator)
        print(header)
        print(separator)

        output_lines.append(separator)
        output_lines.append(header)
        output_lines.append(separator)
        output_lines.append("")
        output_lines.append(sql)
        output_lines.append("")
        output_lines.append("-" * 80)

        try:
            cur = conn.execute(sql)
            headers = [desc[0] for desc in cur.description]
            rows = cur.fetchall()

            table_str = format_table(headers, rows)
            print(table_str)
            print(f"\n({len(rows)} rows)\n")

            output_lines.append(table_str)
            output_lines.append(f"\n({len(rows)} rows)")
            output_lines.append("")

        except Exception as e:
            err_msg = f"ERROR: {e}"
            print(err_msg)
            output_lines.append(err_msg)
            output_lines.append("")

    # Write output file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    conn.close()
    print(f"\nResults saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
