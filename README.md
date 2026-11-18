# AeroInsight — Python + SQLite data engineering project

## Scope
AeroInsight analyses AAI airport-level domestic and international passenger traffic and aircraft movements for **August and September 2026**, with the corresponding 2025 monthly values retained for year-on-year comparison.

The project uses four original AAI PDFs in `data/raw/`:
- August Annexure III (passengers)
- August Annexure II (aircraft movements)
- September Annexure III (passengers)
- September Annexure II (aircraft movements)

AAI states that the report is compiled from data supplied by the respective airports and is subject to revision. The dataset is airport-level and monthly; it does not contain airline-level or flight-level detail.

## Run the full pipeline
From this folder:

```bash
python -m pip install -r requirements.txt
python run_pipeline.py
```

The pipeline preserves the source PDFs in `data/raw/`. Once every stage succeeds, it removes obsolete generated report CSVs that are no longer produced by the pipeline; current outputs and documentation are preserved.

The pipeline:
1. Extracts airport rows from the original PDFs using `pdfplumber` and pandas.
2. Writes per-annexure CSVs and a merged curated CSV.
3. Reconciles each extracted traffic section with the Grand Total printed in the AAI PDFs.
4. Rebuilds `aeroinsight.db` with primary-key and foreign-key constraints.
5. Executes analysis queries and regenerates CSV result tables and charts.

Run the focused project checks with:

```bash
python -m unittest discover -s tests -v
```

## Folder guide
- `data/raw/` — original PDFs, preserved unchanged
- `data/curated/` — extracted and merged CSV datasets
- `scripts/` — extraction, source validation, database build and analysis scripts
- `sql/queries.sql` — eight SQL analysis queries
- `outputs/` — query results, validation results and charts
- `aeroinsight.db` — SQLite database
- `requirements.txt` — Python dependencies

## Database design
- `airports(airport_id, airport_name)`: airport dimension; primary key `airport_id`, unique airport name.
- `monthly_traffic(traffic_id, airport_id, month, airport_category, traffic_type, ...)`: monthly fact table; primary key `traffic_id`, foreign key `airport_id` references `airports`, and a unique constraint on `(airport_id, month, traffic_type)`.

The fact table stores 2026 and 2025 monthly passenger and aircraft movement counts, plus AAI-reported year-on-year percentages. A dash in the AAI percentage column is represented as NULL, not zero.

## Validation status
- Four PDFs extracted: 199 airport rows from each report.
- Combined curated table: 398 airport-month/traffic-type rows.
- Unique airport dimension: 148 airport names.
- Eight source subtotal/grand-total checks (two metrics × two months × two traffic types) reconcile exactly for both 2026 and 2025.
- Database foreign-key violations: 0.
- Duplicate airport/month/traffic-type keys: 0.
- Negative count values: 0.

## Preliminary findings
- Total passenger traffic: 31,013,368 in August and 30,099,806 in September 2026; September was -2.95% lower than August.
- Aircraft movements: 223,906 in August and 216,302 in September 2026; September was -3.40% lower.
- Highest combined passenger volume over the two months: Delhi (DIAL), 12,077,496.
- Highest combined aircraft movements over the two months: Delhi (DIAL), 78,922.

These are descriptive results for the two selected months, not forecasts or causal explanations. Year-on-year percentages are AAI-reported values and should be interpreted in the context of the source report.

## Reproducibility note
Do not edit the PDFs in `data/raw/`. Run `python run_pipeline.py` to regenerate the derived CSVs, database and analysis outputs.
