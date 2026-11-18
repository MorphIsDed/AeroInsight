from pathlib import Path
import re
import pdfplumber
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
LONG = ROOT / "data" / "curated" / "aai_airport_monthly_long.csv"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

FILES = {
    ("August","passengers"): "Aug2k26Annex3.pdf",
    ("September","passengers"): "Sep2k26Annex_3.pdf",
    ("August","aircraft_movements"): "Aug2k26Annex2.pdf",
    ("September","aircraft_movements"): "Sep2k26Annex_2.pdf",
}

def grand_total(pdf_path, page_index):
    with pdfplumber.open(pdf_path) as pdf:
        if page_index < 0 or page_index >= len(pdf.pages):
            raise ValueError(
                f"PDF has {len(pdf.pages)} pages; page {page_index + 1} is required: {pdf_path.name}"
            )
        text = pdf.pages[page_index].extract_text() or ""
    matches = [line for line in text.splitlines() if "Grand Total" in line]
    if not matches:
        raise ValueError(f"Grand Total not found: {pdf_path.name}, page {page_index+1}")
    values = re.findall(r"\d+", matches[-1])
    if len(values) < 2:
        raise ValueError(f"Could not parse Grand Total: {matches[-1]}")
    return int(values[0]), int(values[1])

def main():
    data = pd.read_csv(LONG)
    results = []
    for (month, metric), filename in FILES.items():
        for traffic_type, page_index in [("international",0),("domestic",3)]:
            expected_2026, expected_2025 = grand_total(RAW/filename,page_index)
            rows = data[(data.month==month)&(data.metric==metric)&(data.traffic_type==traffic_type)]
            if rows.empty:
                raise ValueError(f"No extracted rows found for {month} {metric} {traffic_type}")
            actual_2026 = int(rows.current_value.sum())
            actual_2025 = int(rows.comparison_value.sum())
            results.append({
                "month":month,"metric":metric,"traffic_type":traffic_type,
                "source_2026":expected_2026,"extracted_2026":actual_2026,
                "source_2025":expected_2025,"extracted_2025":actual_2025,
                "match_2026":expected_2026==actual_2026,
                "match_2025":expected_2025==actual_2025,
                "airport_rows":len(rows)
            })
    result = pd.DataFrame(results)
    result.to_csv(OUT/"source_reconciliation.csv",index=False)
    if not result[["match_2026","match_2025"]].all().all():
        raise RuntimeError("Extracted airport totals do not reconcile with AAI source totals.")
    print(f"Source reconciliation passed: {len(result)} section totals matched AAI reports.")

if __name__ == "__main__":
    main()
