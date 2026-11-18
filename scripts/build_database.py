from pathlib import Path
import math
import os
import sqlite3
import tempfile
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "curated" / "airport_traffic_curated.csv"
DB = ROOT / "aeroinsight.db"


def validate_data(df):
    required = {"month","airport_name","airport_category","traffic_type","passengers_2026","passengers_2025","passengers_yoy_change_pct","movements_2026","movements_2025","movements_yoy_change_pct"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")

    text_columns = ["month", "airport_name", "airport_category", "traffic_type"]
    if df[text_columns].isna().any().any():
        raise ValueError("Missing values found in required text columns")
    for column in text_columns:
        df[column] = df[column].astype(str).str.strip()
    df["airport_name"] = df["airport_name"].str.upper()
    df["traffic_type"] = df["traffic_type"].str.lower()
    if df[text_columns].eq("").any().any():
        raise ValueError("Blank values found in required text columns")
    if not df["month"].isin({"August", "September"}).all():
        raise ValueError("Month values must be August or September")
    if not df["traffic_type"].isin({"domestic", "international"}).all():
        raise ValueError("Traffic type values must be domestic or international")

    numeric = ["passengers_2026","passengers_2025","movements_2026","movements_2025"]
    df[numeric] = df[numeric].apply(pd.to_numeric, errors="coerce")
    if df[numeric].isna().any().any():
        raise ValueError("Missing or non-numeric traffic counts found")
    if not df[numeric].apply(lambda column: column.map(math.isfinite)).all().all():
        raise ValueError("Non-finite traffic counts found")
    if (df[numeric] < 0).any().any() or (df[numeric] % 1 != 0).any().any():
        raise ValueError("Traffic counts must be non-negative integers")

    if df.duplicated(["month","airport_name","traffic_type"]).any():
        raise ValueError("Duplicate airport/month/traffic-type records")
    return df


def build_database(df, db_path):
    db_path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{db_path.stem}.", suffix=".tmp", dir=db_path.parent)
    os.close(fd)
    temp_db = Path(temp_name)
    try:
        con = sqlite3.connect(temp_db)
        try:
            con.execute("PRAGMA foreign_keys=ON")
            con.executescript("""
    CREATE TABLE airports (
      airport_id INTEGER PRIMARY KEY,
      airport_name TEXT NOT NULL UNIQUE
    );
    CREATE TABLE monthly_traffic (
      traffic_id INTEGER PRIMARY KEY,
      airport_id INTEGER NOT NULL,
      month TEXT NOT NULL CHECK(month IN ('August','September')),
      airport_category TEXT NOT NULL,
      traffic_type TEXT NOT NULL CHECK(traffic_type IN ('domestic','international')),
      passengers_2026 INTEGER NOT NULL CHECK(passengers_2026 >= 0),
      passengers_2025 INTEGER NOT NULL CHECK(passengers_2025 >= 0),
      passengers_yoy_change_pct REAL,
      movements_2026 INTEGER NOT NULL CHECK(movements_2026 >= 0),
      movements_2025 INTEGER NOT NULL CHECK(movements_2025 >= 0),
      movements_yoy_change_pct REAL,
      UNIQUE(airport_id,month,traffic_type),
      FOREIGN KEY(airport_id) REFERENCES airports(airport_id)
    );
    CREATE INDEX idx_monthly_month ON monthly_traffic(month);
    CREATE INDEX idx_monthly_type ON monthly_traffic(traffic_type);
    """)
            names = sorted(df["airport_name"].unique())
            con.executemany("INSERT INTO airports(airport_name) VALUES (?)", [(x,) for x in names])
            ids = dict(con.execute("SELECT airport_name,airport_id FROM airports").fetchall())
            rows = []
            for r in df.itertuples(index=False):
                rows.append((ids[r.airport_name],r.month,r.airport_category,r.traffic_type,int(r.passengers_2026),int(r.passengers_2025),
                  None if pd.isna(r.passengers_yoy_change_pct) else float(r.passengers_yoy_change_pct),
                  int(r.movements_2026),int(r.movements_2025),
                  None if pd.isna(r.movements_yoy_change_pct) else float(r.movements_yoy_change_pct)))
            con.executemany("""INSERT INTO monthly_traffic(airport_id,month,airport_category,traffic_type,passengers_2026,passengers_2025,passengers_yoy_change_pct,movements_2026,movements_2025,movements_yoy_change_pct) VALUES(?,?,?,?,?,?,?,?,?,?)""", rows)
            con.commit()
            fk = con.execute("PRAGMA foreign_key_check").fetchall()
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            counts = (con.execute("SELECT COUNT(*) FROM airports").fetchone()[0],con.execute("SELECT COUNT(*) FROM monthly_traffic").fetchone()[0])
        finally:
            con.close()
        if fk:
            raise RuntimeError(f"Foreign-key violations: {fk}")
        if integrity != "ok":
            raise RuntimeError(f"Database integrity check failed: {integrity}")
        os.replace(temp_db, db_path)
    finally:
        if temp_db.exists():
            temp_db.unlink()
    return counts


def main():
    df = validate_data(pd.read_csv(CSV))
    counts = build_database(df, DB)
    print(f"Database rebuilt: {counts[0]} airports, {counts[1]} fact rows; foreign keys OK")

if __name__ == "__main__":
    main()
