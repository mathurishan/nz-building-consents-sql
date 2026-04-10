"""
build_database.py
ETL script that reads Stats NZ building consent CSVs, creates a normalised
star-schema SQLite database, and loads all dimension and fact tables.

Usage:
    python build_database.py
"""

import csv
import sqlite3
import os
import sys
from collections import defaultdict

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(BASE_DIR, "nz_building_consents.db")

REGIONAL_CSV = os.path.join(
    DATA_DIR, "Building consents by region (Monthly).csv"
)
TA_CSV = os.path.join(
    DATA_DIR, "Building consents by territorial authority (Monthly).csv"
)

MONTH_NAMES = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]

# NZ summer: November through March
SUMMER_MONTHS = {1, 2, 3, 11, 12}

# Aggregate regions (not individual regions)
AGGREGATE_REGIONS = {
    "New Zealand",
    "North Island",
    "South Island",
    "North Island excluding Auckland, Waikato, and Wellington regions",
    "South Island excluding Canterbury Region",
    "Area outside region",
}

# Aggregate building types (roll-up categories that would cause double-counting)
AGGREGATE_BUILDING_TYPES = {
    "All construction",
    "All buildings",
    "Residential buildings",
    "Non-residential buildings",
    "Dwelling units",
    "Apartments, townhouses, units, and other dwellings",
    "Factories, industrial, and storage buildings",
    "Hotels, motels, boarding houses, and prisons",
}

# Residential leaf types
RESIDENTIAL_TYPES = {
    "Houses",
    "Apartments",
    "Townhouses, flats, units, and other dwellings",
    "Retirement village units",
    "Domestic outbuildings",
}

# Units column value -> fact column name
UNITS_MAP = {
    "Number": "number_of_consents",
    "Dollars": "value_nzd",
    "SQM": "floor_area_sqm",
}

# TA-to-region mapping (all 67 NZ territorial authorities)
TA_REGION_MAP = {
    # Northland
    "Far North District": "Northland Region",
    "Whangarei District": "Northland Region",
    "Kaipara District": "Northland Region",
    # Auckland
    "Auckland": "Auckland Region",
    # Waikato
    "Hamilton City": "Waikato Region",
    "Thames-Coromandel District": "Waikato Region",
    "Hauraki District": "Waikato Region",
    "Waikato District": "Waikato Region",
    "Matamata-Piako District": "Waikato Region",
    "Waipa District": "Waikato Region",
    "Otorohanga District": "Waikato Region",
    "South Waikato District": "Waikato Region",
    "Waitomo District": "Waikato Region",
    "Taupo District": "Waikato Region",
    # Bay of Plenty
    "Tauranga City": "Bay of Plenty Region",
    "Western Bay of Plenty District": "Bay of Plenty Region",
    "Whakatane District": "Bay of Plenty Region",
    "Kawerau District": "Bay of Plenty Region",
    "Opotiki District": "Bay of Plenty Region",
    "Rotorua District": "Bay of Plenty Region",
    # Gisborne
    "Gisborne District": "Gisborne Region",
    # Hawke's Bay
    "Hastings District": "Hawke's Bay Region",
    "Napier City": "Hawke's Bay Region",
    "Central Hawke's Bay District": "Hawke's Bay Region",
    "Wairoa District": "Hawke's Bay Region",
    # Taranaki
    "New Plymouth District": "Taranaki Region",
    "Stratford District": "Taranaki Region",
    "South Taranaki District": "Taranaki Region",
    # Manawatu-Whanganui
    "Whanganui District": "Manawatu-Whanganui Region",
    "Rangitikei District": "Manawatu-Whanganui Region",
    "Manawatu District": "Manawatu-Whanganui Region",
    "Palmerston North City": "Manawatu-Whanganui Region",
    "Tararua District": "Manawatu-Whanganui Region",
    "Horowhenua District": "Manawatu-Whanganui Region",
    "Ruapehu District": "Manawatu-Whanganui Region",
    # Wellington
    "Wellington City": "Wellington Region",
    "Lower Hutt City": "Wellington Region",
    "Upper Hutt City": "Wellington Region",
    "Porirua City": "Wellington Region",
    "Kapiti Coast District": "Wellington Region",
    "Masterton District": "Wellington Region",
    "Carterton District": "Wellington Region",
    "South Wairarapa District": "Wellington Region",
    # Tasman
    "Tasman District": "Tasman Region",
    # Nelson
    "Nelson City": "Nelson Region",
    # Marlborough
    "Marlborough District": "Marlborough Region",
    # West Coast
    "Buller District": "West Coast Region",
    "Grey District": "West Coast Region",
    "Westland District": "West Coast Region",
    # Canterbury
    "Christchurch City": "Canterbury Region",
    "Selwyn District": "Canterbury Region",
    "Waimakariri District": "Canterbury Region",
    "Hurunui District": "Canterbury Region",
    "Kaikoura District": "Canterbury Region",
    "Timaru District": "Canterbury Region",
    "Ashburton District": "Canterbury Region",
    "Mackenzie District": "Canterbury Region",
    "Waimate District": "Canterbury Region",
    # Otago
    "Dunedin City": "Otago Region",
    "Queenstown-Lakes District": "Otago Region",
    "Central Otago District": "Otago Region",
    "Clutha District": "Otago Region",
    "Waitaki District": "Otago Region",
    # Southland
    "Invercargill City": "Southland Region",
    "Southland District": "Southland Region",
    "Gore District": "Southland Region",
    # Special
    "Chatham Islands Territory": "Area outside region",
}

# ---------------------------------------------------------------------------
# Schema DDL
# ---------------------------------------------------------------------------
SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS dim_date (
    date_id     INTEGER PRIMARY KEY,
    year        INTEGER NOT NULL,
    quarter     INTEGER NOT NULL,
    month       INTEGER NOT NULL,
    month_name  TEXT    NOT NULL,
    is_summer   INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_region (
    region_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    region_name  TEXT    NOT NULL UNIQUE,
    is_aggregate INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS dim_authority (
    authority_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    authority_name TEXT    NOT NULL UNIQUE,
    region_id      INTEGER,
    FOREIGN KEY (region_id) REFERENCES dim_region(region_id)
);

CREATE TABLE IF NOT EXISTS dim_building_type (
    building_type_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    building_type_name TEXT    NOT NULL UNIQUE,
    is_residential     INTEGER NOT NULL DEFAULT 0,
    is_aggregate       INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS fact_region_consents (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    date_id            INTEGER NOT NULL,
    region_id          INTEGER NOT NULL,
    building_type_id   INTEGER NOT NULL,
    consent_nature     TEXT    NOT NULL,
    number_of_consents REAL,
    value_nzd          REAL,
    floor_area_sqm     REAL,
    FOREIGN KEY (date_id)          REFERENCES dim_date(date_id),
    FOREIGN KEY (region_id)        REFERENCES dim_region(region_id),
    FOREIGN KEY (building_type_id) REFERENCES dim_building_type(building_type_id)
);

CREATE TABLE IF NOT EXISTS fact_ta_consents (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    date_id            INTEGER NOT NULL,
    authority_id       INTEGER NOT NULL,
    building_type_id   INTEGER NOT NULL,
    consent_nature     TEXT    NOT NULL,
    number_of_consents REAL,
    value_nzd          REAL,
    floor_area_sqm     REAL,
    FOREIGN KEY (date_id)          REFERENCES dim_date(date_id),
    FOREIGN KEY (authority_id)     REFERENCES dim_authority(authority_id),
    FOREIGN KEY (building_type_id) REFERENCES dim_building_type(building_type_id)
);
"""

INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_frc_date   ON fact_region_consents(date_id);
CREATE INDEX IF NOT EXISTS idx_frc_region ON fact_region_consents(region_id);
CREATE INDEX IF NOT EXISTS idx_frc_btype  ON fact_region_consents(building_type_id);
CREATE INDEX IF NOT EXISTS idx_frc_nature ON fact_region_consents(consent_nature);
CREATE INDEX IF NOT EXISTS idx_ftc_date   ON fact_ta_consents(date_id);
CREATE INDEX IF NOT EXISTS idx_ftc_auth   ON fact_ta_consents(authority_id);
CREATE INDEX IF NOT EXISTS idx_ftc_btype  ON fact_ta_consents(building_type_id);
CREATE INDEX IF NOT EXISTS idx_ftc_nature ON fact_ta_consents(consent_nature);
"""


# ---------------------------------------------------------------------------
# Helper functions
# ---------------------------------------------------------------------------
def parse_period(period_str):
    """Parse '1990.04' -> (date_id=199004, year=1990, month=4)."""
    parts = period_str.split(".")
    year = int(parts[0])
    month = int(parts[1])
    date_id = year * 100 + month
    return date_id, year, month


def read_csv_rows(filepath):
    """Yield dicts from a CSV, handling encoding."""
    with open(filepath, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            yield row


def build_dimensions(conn):
    """Scan both CSVs to populate dimension tables. Returns lookup dicts."""
    print("  Scanning CSVs for dimension values...")

    dates = {}          # date_id -> (year, quarter, month, month_name, is_summer)
    regions = set()
    authorities = set()
    building_types = set()

    # Scan regional file
    count = 0
    for row in read_csv_rows(REGIONAL_CSV):
        # Only keep Actual data
        if row.get("Series_title_5", "").strip() not in ("Actual", ""):
            continue
        period = row["Period"].strip()
        if period:
            date_id, year, month = parse_period(period)
            if date_id not in dates:
                quarter = (month - 1) // 3 + 1
                dates[date_id] = (year, quarter, month, MONTH_NAMES[month],
                                  1 if month in SUMMER_MONTHS else 0)
        geo = row["Series_title_1"].strip()
        if geo:
            regions.add(geo)
        bt = row["Series_title_2"].strip()
        if bt:
            building_types.add(bt)
        count += 1
        if count % 500000 == 0:
            print(f"    Regional scan: {count:,} rows...")

    print(f"    Regional scan complete: {count:,} rows")

    # Scan TA file
    count = 0
    for row in read_csv_rows(TA_CSV):
        period = row["Period"].strip()
        if period:
            date_id, year, month = parse_period(period)
            if date_id not in dates:
                quarter = (month - 1) // 3 + 1
                dates[date_id] = (year, quarter, month, MONTH_NAMES[month],
                                  1 if month in SUMMER_MONTHS else 0)
        geo = row["Series_title_1"].strip()
        if geo:
            authorities.add(geo)
        bt = row["Series_title_2"].strip()
        if bt:
            building_types.add(bt)
        count += 1
        if count % 1000000 == 0:
            print(f"    TA scan: {count:,} rows...")

    print(f"    TA scan complete: {count:,} rows")

    # Insert dim_date
    cur = conn.cursor()
    date_rows = [(did, *vals) for did, vals in sorted(dates.items())]
    cur.executemany(
        "INSERT OR IGNORE INTO dim_date VALUES (?,?,?,?,?,?)", date_rows
    )
    print(f"  dim_date: {len(date_rows)} rows inserted")

    # Insert dim_region
    region_rows = []
    for r in sorted(regions):
        is_agg = 1 if r in AGGREGATE_REGIONS else 0
        region_rows.append((r, is_agg))
    cur.executemany(
        "INSERT OR IGNORE INTO dim_region (region_name, is_aggregate) VALUES (?,?)",
        region_rows,
    )
    print(f"  dim_region: {len(region_rows)} rows inserted")

    # Build region lookup
    cur.execute("SELECT region_id, region_name FROM dim_region")
    region_lookup = {name: rid for rid, name in cur.fetchall()}

    # Insert dim_authority
    auth_rows = []
    for a in sorted(authorities):
        region_name = TA_REGION_MAP.get(a)
        region_id = region_lookup.get(region_name) if region_name else None
        auth_rows.append((a, region_id))
    cur.executemany(
        "INSERT OR IGNORE INTO dim_authority (authority_name, region_id) VALUES (?,?)",
        auth_rows,
    )
    print(f"  dim_authority: {len(auth_rows)} rows inserted")

    # Insert dim_building_type
    bt_rows = []
    for bt in sorted(building_types):
        is_res = 1 if bt in RESIDENTIAL_TYPES else 0
        is_agg = 1 if bt in AGGREGATE_BUILDING_TYPES else 0
        bt_rows.append((bt, is_res, is_agg))
    cur.executemany(
        "INSERT OR IGNORE INTO dim_building_type "
        "(building_type_name, is_residential, is_aggregate) VALUES (?,?,?)",
        bt_rows,
    )
    print(f"  dim_building_type: {len(bt_rows)} rows inserted")

    # Build lookups
    cur.execute("SELECT authority_id, authority_name FROM dim_authority")
    auth_lookup = {name: aid for aid, name in cur.fetchall()}

    cur.execute("SELECT building_type_id, building_type_name FROM dim_building_type")
    bt_lookup = {name: bid for bid, name in cur.fetchall()}

    conn.commit()
    return region_lookup, auth_lookup, bt_lookup


def load_regional_facts(conn, region_lookup, bt_lookup):
    """Read regional CSV, pivot measures, and insert into fact_region_consents."""
    print("  Loading regional fact table...")

    # Accumulate pivoted rows: key = (date_id, region_id, bt_id, nature)
    pivoted = defaultdict(lambda: [None, None, None])

    count = 0
    skipped = 0
    for row in read_csv_rows(REGIONAL_CSV):
        # Only Actual data
        s5 = row.get("Series_title_5", "").strip()
        if s5 and s5 != "Actual":
            skipped += 1
            continue

        nature = row["Series_title_3"].strip()
        if nature == "New plus altered":
            skipped += 1
            continue

        units = row["Units"].strip()
        if units not in UNITS_MAP:
            skipped += 1
            continue

        val_str = row["Data_value"].strip()
        if not val_str:
            skipped += 1
            continue

        try:
            value = float(val_str)
        except ValueError:
            skipped += 1
            continue

        period = row["Period"].strip()
        date_id, _, _ = parse_period(period)
        geo = row["Series_title_1"].strip()
        bt = row["Series_title_2"].strip()

        region_id = region_lookup.get(geo)
        bt_id = bt_lookup.get(bt)
        if region_id is None or bt_id is None:
            skipped += 1
            continue

        key = (date_id, region_id, bt_id, nature)
        col = UNITS_MAP[units]
        if col == "number_of_consents":
            pivoted[key][0] = value
        elif col == "value_nzd":
            pivoted[key][1] = value
        elif col == "floor_area_sqm":
            pivoted[key][2] = value

        count += 1
        if count % 500000 == 0:
            print(f"    Processed {count:,} rows...")

    print(f"    Read {count:,} rows, skipped {skipped:,}")

    # Insert pivoted rows
    cur = conn.cursor()
    batch = []
    for (date_id, region_id, bt_id, nature), measures in pivoted.items():
        batch.append((
            date_id, region_id, bt_id, nature,
            measures[0], measures[1], measures[2],
        ))
        if len(batch) >= 10000:
            cur.executemany(
                "INSERT INTO fact_region_consents "
                "(date_id, region_id, building_type_id, consent_nature, "
                "number_of_consents, value_nzd, floor_area_sqm) "
                "VALUES (?,?,?,?,?,?,?)",
                batch,
            )
            batch.clear()

    if batch:
        cur.executemany(
            "INSERT INTO fact_region_consents "
            "(date_id, region_id, building_type_id, consent_nature, "
            "number_of_consents, value_nzd, floor_area_sqm) "
            "VALUES (?,?,?,?,?,?,?)",
            batch,
        )

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM fact_region_consents")
    total = cur.fetchone()[0]
    print(f"  fact_region_consents: {total:,} rows loaded")


def load_ta_facts(conn, auth_lookup, bt_lookup):
    """Read TA CSV, pivot measures, and insert into fact_ta_consents."""
    print("  Loading TA fact table...")

    pivoted = defaultdict(lambda: [None, None, None])

    count = 0
    skipped = 0
    for row in read_csv_rows(TA_CSV):
        nature = row["Series_title_3"].strip()
        if nature == "New plus altered":
            skipped += 1
            continue

        units = row["Units"].strip()
        if units not in UNITS_MAP:
            skipped += 1
            continue

        val_str = row["Data_value"].strip()
        if not val_str:
            skipped += 1
            continue

        try:
            value = float(val_str)
        except ValueError:
            skipped += 1
            continue

        period = row["Period"].strip()
        date_id, _, _ = parse_period(period)
        geo = row["Series_title_1"].strip()
        bt = row["Series_title_2"].strip()

        auth_id = auth_lookup.get(geo)
        bt_id = bt_lookup.get(bt)
        if auth_id is None or bt_id is None:
            skipped += 1
            continue

        key = (date_id, auth_id, bt_id, nature)
        col = UNITS_MAP[units]
        if col == "number_of_consents":
            pivoted[key][0] = value
        elif col == "value_nzd":
            pivoted[key][1] = value
        elif col == "floor_area_sqm":
            pivoted[key][2] = value

        count += 1
        if count % 1000000 == 0:
            print(f"    Processed {count:,} rows...")

    print(f"    Read {count:,} rows, skipped {skipped:,}")

    cur = conn.cursor()
    batch = []
    for (date_id, auth_id, bt_id, nature), measures in pivoted.items():
        batch.append((
            date_id, auth_id, bt_id, nature,
            measures[0], measures[1], measures[2],
        ))
        if len(batch) >= 10000:
            cur.executemany(
                "INSERT INTO fact_ta_consents "
                "(date_id, authority_id, building_type_id, consent_nature, "
                "number_of_consents, value_nzd, floor_area_sqm) "
                "VALUES (?,?,?,?,?,?,?)",
                batch,
            )
            batch.clear()

    if batch:
        cur.executemany(
            "INSERT INTO fact_ta_consents "
            "(date_id, authority_id, building_type_id, consent_nature, "
            "number_of_consents, value_nzd, floor_area_sqm) "
            "VALUES (?,?,?,?,?,?,?)",
            batch,
        )

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM fact_ta_consents")
    total = cur.fetchone()[0]
    print(f"  fact_ta_consents: {total:,} rows loaded")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # Verify CSV files exist
    for path in (REGIONAL_CSV, TA_CSV):
        if not os.path.isfile(path):
            print(f"ERROR: CSV not found: {path}")
            sys.exit(1)

    # Remove existing database
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"Removed existing database: {DB_PATH}")

    print(f"Creating database: {DB_PATH}\n")

    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")

    # Create schema
    print("Step 1: Creating schema...")
    conn.executescript(SCHEMA_SQL)
    print("  Schema created.\n")

    # Build dimensions
    print("Step 2: Building dimension tables...")
    region_lookup, auth_lookup, bt_lookup = build_dimensions(conn)
    print()

    # Load regional facts
    print("Step 3: Loading regional fact table...")
    load_regional_facts(conn, region_lookup, bt_lookup)
    print()

    # Load TA facts
    print("Step 4: Loading TA fact table...")
    load_ta_facts(conn, auth_lookup, bt_lookup)
    print()

    # Create indexes
    print("Step 5: Creating indexes...")
    conn.executescript(INDEX_SQL)
    print("  Indexes created.\n")

    # Summary
    print("=" * 60)
    print("DATABASE BUILD COMPLETE")
    print("=" * 60)
    cur = conn.cursor()
    for table in [
        "dim_date", "dim_region", "dim_authority",
        "dim_building_type", "fact_region_consents", "fact_ta_consents",
    ]:
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        print(f"  {table:30s} {cur.fetchone()[0]:>10,} rows")

    conn.close()
    print(f"\nDatabase saved to: {DB_PATH}")


if __name__ == "__main__":
    main()
