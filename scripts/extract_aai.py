"""Extract airport-level monthly figures from AAI Annexure II and III PDFs.
Keeps the original PDFs unchanged in data/raw. Requires pdfplumber and pandas.
"""
from pathlib import Path
import re
import pandas as pd
import pdfplumber

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "curated"
OUT.mkdir(parents=True, exist_ok=True)

FILES = {
    ("August", "passengers"): "Aug2k26Annex3.pdf",
    ("September", "passengers"): "Sep2k26Annex_3.pdf",
    ("August", "aircraft_movements"): "Aug2k26Annex2.pdf",
    ("September", "aircraft_movements"): "Sep2k26Annex_2.pdf",
}
ROW_RE = re.compile(r"^(.*?)\s+(\d+)\s+(\d+)\s+(-|[-+]?\d+(?:\.\d+)?%)\s+(\d+)\s+(\d+)\s+(-|[-+]?\d+(?:\.\d+)?%)\s*$")
SERIAL_RE = re.compile(r"^\s*(\d+)\s+(.*)$")
ENGLISH_NAME_RE = re.compile(r"([A-Z][A-Z0-9 ()&./-]*)$")
SECTIONS = [
    "INTERNATIONAL AIRPORTS", "PPP INTERNATIONAL", "JV INTERNATIONAL AIRPORTS",
    "ST GOVT/PVT INTERNATIONAL", "CUSTOM AIRPORTS", "DOMESTIC AIRPORTS",
    "ST GOVT/PVT AIRPORTS",
]

def extract_one(month, metric, filename):
    path = RAW / filename
    if not path.exists():
        raise FileNotFoundError(path)
    rows, section = [], "Unclassified"
    with pdfplumber.open(path) as pdf:
        # Annexure A starts on page 1; Annexure B continues over pages 2-4.
        for page_no, page in enumerate(pdf.pages[:4], start=1):
            traffic_type = "international" if page_no == 1 else "domestic"
            for raw_line in (page.extract_text() or "").splitlines():
                upper = raw_line.upper()
                for heading in SECTIONS:
                    if heading in upper:
                        section = heading.title()
                        break
                match = ROW_RE.match(raw_line.strip())
                if not match:
                    continue
                prefix, current, prior, yoy, ytd_current, ytd_prior, ytd_yoy = match.groups()
                serial = SERIAL_RE.match(prefix)
                if not serial:
                    continue
                name_match = ENGLISH_NAME_RE.search(serial.group(2).strip())
                if not name_match:
                    continue
                airport = re.sub(r"\s+", " ", name_match.group(1)).strip()
                # Section subtotal and grand-total rows are deliberately excluded.
                if airport.upper() == "TOTAL" or "GRAND TOTAL" in airport.upper():
                    continue
                rows.append({
                    "month": month,
                    "metric": metric,
                    "traffic_type": traffic_type,
                    "airport_name": airport,
                    "airport_category": section,
                    "current_year": 2026,
                    "current_value": int(current),
                    "comparison_year": 2025,
                    "comparison_value": int(prior),
                    "reported_yoy_change_pct": None if yoy == "-" else float(yoy.rstrip("%")),
                    "ytd_current_value": int(ytd_current),
                    "ytd_comparison_value": int(ytd_prior),
                    "source_file": filename,
                    "source_page": page_no,
                })
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError(f"No airport rows extracted from {filename}")
    if df.duplicated(["month", "metric", "traffic_type", "airport_name", "airport_category"]).any():
        dup = df[df.duplicated(["month", "metric", "traffic_type", "airport_name", "airport_category"], keep=False)]
        raise ValueError(f"Duplicate airport rows in {filename}:\n{dup}")
    if (df[["current_value", "comparison_value", "ytd_current_value", "ytd_comparison_value"]] < 0).any().any():
        raise ValueError(f"Negative count found in {filename}")
    return df


def main():
    all_frames = []
    for (month, metric), filename in FILES.items():
        frame = extract_one(month, metric, filename)
        frame.to_csv(OUT / f"{month.lower()}_{metric}.csv", index=False)
        print(f"{filename}: extracted {len(frame)} airport rows")
        all_frames.append(frame)
    all_data = pd.concat(all_frames, ignore_index=True)
    all_data.to_csv(OUT / "aai_airport_monthly_long.csv", index=False)

    # Merge the passenger and movement measures for each airport-month.
    keys = ["month", "airport_name", "airport_category", "traffic_type"]
    value_cols = ["current_value", "comparison_value", "reported_yoy_change_pct"]
    p = all_data[all_data.metric == "passengers"][keys + value_cols].rename(columns={
        "current_value": "passengers_2026", "comparison_value": "passengers_2025",
        "reported_yoy_change_pct": "passengers_yoy_change_pct"})
    a = all_data[all_data.metric == "aircraft_movements"][keys + value_cols].rename(columns={
        "current_value": "movements_2026", "comparison_value": "movements_2025",
        "reported_yoy_change_pct": "movements_yoy_change_pct"})
    merged = p.merge(a, on=keys, how="outer", validate="one_to_one")
    merged.to_csv(OUT / "airport_traffic_curated.csv", index=False)
    print(f"Combined dataset: {len(merged)} airport-month rows")
    print("Curated files written to", OUT)

if __name__ == "__main__":
    main()
