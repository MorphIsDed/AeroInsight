from pathlib import Path
import sqlite3
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "data" / "curated" / "airport_traffic_curated.csv"
DB = ROOT / "aeroinsight.db"

def main():
    df = pd.read_csv(CSV)
    required = {"month","airport_name","airport_category","traffic_type","passengers_2026","passengers_2025","passengers_yoy_change_pct","movements_2026","movements_2025","movements_yoy_change_pct"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing required columns: {sorted(missing)}")
    df["month"] = df["month"].astype(str).str.strip()
    df["airport_name"] = df["airport_name"].astype(str).str.strip().str.upper()
    df["traffic_type"] = df["traffic_type"].astype(str).str.strip().str.lower()
    if df.duplicated(["month","airport_name","traffic_type"]).any():
        raise ValueError("Duplicate airport/month/traffic-type records")
    numeric = ["passengers_2026","passengers_2025","movements_2026","movements_2025"]
    if df[numeric].isna().any().any() or (df[numeric] < 0).any().any():
        raise ValueError("Missing or negative traffic counts found")
    if DB.exists():
        DB.unlink()
    con = sqlite3.connect(DB)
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
    counts = (con.execute("SELECT COUNT(*) FROM airports").fetchone()[0],con.execute("SELECT COUNT(*) FROM monthly_traffic").fetchone()[0])
    con.close()
    if fk:
        raise RuntimeError(f"Foreign-key violations: {fk}")
    print(f"Database rebuilt: {counts[0]} airports, {counts[1]} fact rows; foreign keys OK")

if __name__ == "__main__":
    main()
