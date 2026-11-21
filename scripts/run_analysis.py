from pathlib import Path
import sqlite3
import pandas as pd
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
CHARTS = OUT / "charts"
OUT.mkdir(exist_ok=True)
CHARTS.mkdir(exist_ok=True)
DB = ROOT / "aeroinsight.db"


def query(con, sql):
    """Execute a SQL query and return its rows as a pandas DataFrame."""
    return pd.read_sql_query(sql, con)


def main():
    """Export analysis tables, database checks, and charts from SQLite."""
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys=ON")
    # Each query produces one named CSV; aggregate rates are calculated from
    # summed counts rather than averaging airport-level percentages.
    queries = {
      "monthly_totals": """
        SELECT month, traffic_type,
          SUM(passengers_2026) AS passengers_2026,
          SUM(passengers_2025) AS passengers_2025,
          SUM(movements_2026) AS movements_2026,
          SUM(movements_2025) AS movements_2025
        FROM monthly_traffic GROUP BY month, traffic_type
        ORDER BY CASE month WHEN 'August' THEN 1 ELSE 2 END, traffic_type
      """,
      "top10_passengers": """
        SELECT a.airport_name, SUM(t.passengers_2026) AS passengers_2026
        FROM monthly_traffic t JOIN airports a USING(airport_id)
        GROUP BY a.airport_name ORDER BY passengers_2026 DESC LIMIT 10
      """,
      "top10_movements": """
        SELECT a.airport_name, SUM(t.movements_2026) AS movements_2026
        FROM monthly_traffic t JOIN airports a USING(airport_id)
        GROUP BY a.airport_name ORDER BY movements_2026 DESC LIMIT 10
      """,
      "airport_monthly_comparison": """
        SELECT a.airport_name, t.month,
          SUM(t.passengers_2026) AS passengers_2026,
          SUM(t.passengers_2025) AS passengers_2025,
          SUM(t.movements_2026) AS movements_2026,
          SUM(t.movements_2025) AS movements_2025
        FROM monthly_traffic t JOIN airports a USING(airport_id)
        GROUP BY a.airport_name,t.month
        ORDER BY a.airport_name, CASE t.month WHEN 'August' THEN 1 ELSE 2 END
      """,
      "international_passenger_share": """
        SELECT a.airport_name,
          SUM(CASE WHEN t.traffic_type='international' THEN t.passengers_2026 ELSE 0 END) AS international_passengers,
          SUM(t.passengers_2026) AS total_passengers,
          ROUND(100.0*SUM(CASE WHEN t.traffic_type='international' THEN t.passengers_2026 ELSE 0 END)/NULLIF(SUM(t.passengers_2026),0),2) AS international_share_pct
        FROM monthly_traffic t JOIN airports a USING(airport_id)
        GROUP BY a.airport_name HAVING total_passengers > 0
        ORDER BY international_share_pct DESC
      """,
      "year_on_year_by_traffic_type": """
        SELECT month,traffic_type,
          SUM(passengers_2026) AS passengers_2026,
          SUM(passengers_2025) AS passengers_2025,
          ROUND(100.0*(SUM(passengers_2026)-SUM(passengers_2025))/NULLIF(SUM(passengers_2025),0),2) AS passengers_yoy_pct,
          SUM(movements_2026) AS movements_2026,
          SUM(movements_2025) AS movements_2025,
          ROUND(100.0*(SUM(movements_2026)-SUM(movements_2025))/NULLIF(SUM(movements_2025),0),2) AS movements_yoy_pct
        FROM monthly_traffic GROUP BY month,traffic_type
        ORDER BY CASE month WHEN 'August' THEN 1 ELSE 2 END,traffic_type
      """
    }
    for name, sql in queries.items():
        query(con, sql).to_csv(OUT / f"{name}.csv", index=False)
    # Overall monthly totals are used for the month comparison report and chart.
    monthly = query(con, """
      SELECT month,SUM(passengers_2026) passengers_2026,SUM(movements_2026) movements_2026
      FROM monthly_traffic GROUP BY month
      ORDER BY CASE month WHEN 'August' THEN 1 ELSE 2 END
    """)
    monthly.to_csv(OUT / "month_comparison.csv", index=False)
    top_p = pd.read_csv(OUT / "top10_passengers.csv")
    top_m = pd.read_csv(OUT / "top10_movements.csv")
    mix = query(con, """
      SELECT month,traffic_type,SUM(passengers_2026) passengers
      FROM monthly_traffic GROUP BY month,traffic_type
      ORDER BY CASE month WHEN 'August' THEN 1 ELSE 2 END,traffic_type
    """)
    # Record database-level checks alongside the analytical reports.
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    duplicate_count = con.execute("""
      SELECT COUNT(*) FROM (
        SELECT airport_id,month,traffic_type,COUNT(*) c FROM monthly_traffic
        GROUP BY airport_id,month,traffic_type HAVING c>1
      )
    """).fetchone()[0]
    qa = pd.DataFrame([{
      "airports": con.execute("SELECT COUNT(*) FROM airports").fetchone()[0],
      "traffic_records": con.execute("SELECT COUNT(*) FROM monthly_traffic").fetchone()[0],
      "foreign_key_violations": len(fk),
      "duplicate_keys": duplicate_count,
      "negative_counts": con.execute("""SELECT COUNT(*) FROM monthly_traffic WHERE passengers_2026<0 OR passengers_2025<0 OR movements_2026<0 OR movements_2025<0""").fetchone()[0]
    }])
    qa.to_csv(OUT / "database_quality_checks.csv", index=False)
    con.close()

    # Plot passenger mix by traffic type for each month.
    piv = mix.pivot(index="month",columns="traffic_type",values="passengers").fillna(0)
    ax = piv.plot(kind="bar",stacked=True)
    ax.set_title("Passenger traffic by month and traffic type (2026)")
    ax.set_xlabel("Month"); ax.set_ylabel("Passengers")
    plt.xticks(rotation=0); plt.tight_layout()
    plt.savefig(CHARTS / "passenger_traffic_mix.png",dpi=180); plt.close()

    # Sort ascending so the largest airport appears at the top of each bar chart.
    ax = top_p.sort_values("passengers_2026").plot.barh(x="airport_name",y="passengers_2026",legend=False)
    ax.set_title("Top 10 airports by passengers (August + September 2026)")
    ax.set_xlabel("Passengers"); ax.set_ylabel("Airport")
    plt.tight_layout(); plt.savefig(CHARTS / "top10_passengers.png",dpi=180); plt.close()

    ax = top_m.sort_values("movements_2026").plot.barh(x="airport_name",y="movements_2026",legend=False)
    ax.set_title("Top 10 airports by aircraft movements (August + September 2026)")
    ax.set_xlabel("Aircraft movements"); ax.set_ylabel("Airport")
    plt.tight_layout(); plt.savefig(CHARTS / "top10_movements.png",dpi=180); plt.close()

    # Show passenger and movement volumes as separate month-by-month panels.
    monthly_indexed = monthly.set_index("month")
    fig, axes = plt.subplots(2, 1, figsize=(8, 8), constrained_layout=True)
    monthly_indexed[["passengers_2026"]].plot(kind="bar", ax=axes[0], legend=False)
    axes[0].set_title("Monthly passengers (2026)")
    axes[0].set_ylabel("Passengers")
    axes[0].set_xlabel("")
    axes[0].tick_params(axis="x", labelrotation=0)
    monthly_indexed[["movements_2026"]].plot(kind="bar", ax=axes[1], legend=False)
    axes[1].set_title("Monthly aircraft movements (2026)")
    axes[1].set_ylabel("Movements")
    axes[1].set_xlabel("Month")
    axes[1].tick_params(axis="x", labelrotation=0)
    fig.savefig(CHARTS / "month_over_month.png",dpi=180)
    plt.close(fig)
    print("Analysis outputs and charts generated.")
    print(qa.to_string(index=False))


if __name__ == "__main__":
    main()
