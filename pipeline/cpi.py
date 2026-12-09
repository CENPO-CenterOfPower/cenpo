"""Consumer price index by city and district (DSK, price and tariff indexes, tables 1.1 and 1.7).

Source: https://www.stat.gov.az/source/price_tarif/?lang=en (section updated 16.11.2026), files
  001_1en.xlsx  price indices of consumer goods and paid services, compared with the previous year, percent (national)
  001_7en.xlsx  the same by economic region and administrative unit, 2020-2025
The values were copied unchanged into data_raw/dsk/statHtml/XT_cpi_*.csv. An index of 105.6 means prices were 5.6% higher
than a year earlier. DSK publishes the index for 58 of CenPo's 75 units (no figures for the Nakhchivan districts, the
liberated territories and Khankandi); units without a figure get none. Nothing is estimated.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data_raw" / "dsk" / "statHtml"
REGIONS_CSV = RAW / "XT_cpi_regions_2020-2025.csv"
NATIONAL_CSV = RAW / "XT_cpi_national_2023-2025.csv"
PAGE = "https://www.stat.gov.az/source/price_tarif/?lang=en"
UPDATED = "2026-11-16"
YEARS = [2025, 2024, 2023, 2022, 2021, 2020]  # order of the lists in prices.json


def _norm(s: str) -> str:
    s = re.sub(r" (district|city|region)( - total)?$", "", s.strip())
    s = s.lower().replace("gh", "g").replace("kh", "h").replace("y", "i").replace("j", "c").replace("sh", "s").replace("ch", "c")
    return re.sub(r"[^a-z]", "", s)


def build(units: list[dict]) -> dict:
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    rows = [r for r in csv.DictReader(REGIONS_CSV.open(encoding="utf-8")) if r["type"] in ("D", "C")]
    by = {_norm(r["name"]): r for r in rows}
    out, missing = {}, []
    for u in units:
        r = by.get(_norm(u["name_en"]))
        if r is None:
            missing.append(u["code"])
            continue
        out[u["code"]] = [float(r[str(y)]) for y in YEARS]
    used = {_norm(u["name_en"]) for u in units}
    unused = [r["name"] for r in rows if _norm(r["name"]) not in used]
    if unused:
        raise SystemExit("cpi: DSK rows that match no unit: " + ", ".join(unused))
    nat = {r["indicator"]: [float(r["2025"]), float(r["2024"]), float(r["2023"])] for r in csv.DictReader(NATIONAL_CSV.open(encoding="utf-8"))}
    return {
        "title": "CenPo: consumer price index by city and district of Azerbaijan (DSK)",
        "license": "CC0 (DSK)",
        "note": "Index compared with the previous year (105.6 = prices 5.6% higher). Official DSK figures, unchanged. "
                "No figure is published for the units that are absent (Nakhchivan districts, liberated territories, Khankandi).",
        "years": YEARS,
        "national": {"total": nat["total_goods_and_services"], "food": nat["food_beverages_tobacco"],
                     "non_food": nat["non_food"], "services": nat["paid_services"], "years": [2025, 2024, 2023]},
        "units": out,
        "missing": missing,
        "tables": {
            "PR_1_1": {"url": PAGE, "file": "001_1en.xlsx", "updated": UPDATED, "sha256": sha(NATIONAL_CSV)},
            "PR_1_7": {"url": PAGE, "file": "001_7en.xlsx", "updated": UPDATED, "sha256": sha(REGIONS_CSV)},
        },
    }


if __name__ == "__main__":
    u = json.load(open(ROOT / "web" / "data" / "units.json", encoding="utf-8"))["units"]
    d = build(u)
    print(len(d["units"]), "units with CPI;", len(d["missing"]), "without")
