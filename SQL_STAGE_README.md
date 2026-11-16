# AeroInsight — Database and SQL stage

## Database design
- `airports`: one row per airport; `airport_id` is the primary key and `airport_name` is unique.
- `monthly_traffic`: one row per airport, month and traffic type; `traffic_id` is the primary key, `airport_id` is a foreign key, and a UNIQUE constraint prevents duplicate airport-month-traffic-type records.

The fact table retains 2026 and 2025 monthly passenger and aircraft movement counts, plus the year-on-year percentage reported by AAI. Null percentage values represent a dash/not-calculated value in the source; they are not converted to zero.

## Build or rebuild
From the `AeroInsight` project folder:

```bash
python scripts/build_database.py
```

Requires Python, pandas, and the standard-library sqlite3 module.

## Run SQL
Open `aeroinsight.db` in DB Browser for SQLite or another SQLite client and run `sql/queries.sql`.

## Integrity checks completed
- 148 distinct airport names in the dimension table.
- 398 fact rows (199 per month).
- 0 foreign-key violations.
- 0 duplicate `(airport_id, month, traffic_type)` keys.
- Database totals reconcile to the extracted airport-level sums for each month. Check the source annexure grand totals separately in the final QA/report stage.

## Important interpretation note
AAI tables classify airport rows into categories and domestic/international traffic sections. AAI figures are airport-level monthly counts, not flight-level or airline-level records. The YTD fields are not used for the August–September month-to-month comparison.
