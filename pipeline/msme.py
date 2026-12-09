"""Micro, small and medium enterprises (MSME): counts by city and district, ownership, share in the economy (DSK).

Source: https://www.stat.gov.az/source/entrepreneurship/?lang=en (section updated 2025-12-01), files
  002en.xls   active enterprises by size and legal form           005en.xls  by ownership type and size
  003en.xls   by city and district                               001_1en.xls  share of MSME in the economy; 012en.xls share in output
The values were copied unchanged into data_raw/dsk/statHtml/XT_msme_*.csv (sums checked: size classes add up to the total in every
row, districts add up to their economic region, regions plus Baku and Nakhchivan add up to the country). DSK counts only MSME,
not large enterprises, and publishes the district split without Nakhchivan's districts; units without a figure get none.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data_raw" / "dsk" / "statHtml"
UNITS_CSV = RAW / "XT_msme_units_2023-2024.csv"
NATIONAL_CSV = RAW / "XT_msme_national_2023-2024.csv"
PAGE = "https://www.stat.gov.az/source/entrepreneurship/?lang=en"
UPDATED = "2025-12-01"
YEARS = [2024, 2023]


ALIAS = {"agdere": "agdara"}  # DSK spells Aghdara (Ağdərə) "Aghdere" in this table


def _norm(s: str) -> str:
    s = re.sub(r"[ -]*(district|city|region)([ -]*total)?$", "", s.strip())
    s = s.lower().replace("gh", "g").replace("kh", "h").replace("y", "i").replace("j", "c").replace("sh", "s").replace("ch", "c")
    s = re.sub(r"[^a-z]", "", s)
    return ALIAS.get(s, s)


def build(units: list[dict]) -> dict:
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    rows = list(csv.DictReader(UNITS_CSV.open(encoding="utf-8")))
    iv = lambda r, k: int(r[k])  # noqa: E731
    by = {_norm(r["name"]): r for r in rows if r["type"] in ("D", "C") or r["name"].startswith("Baku")}
    out, per1000, missing = {}, {}, []
    for u in units:
        r = by.get(_norm(u["name_en"]))
        if r is None:
            missing.append(u["code"])
            continue
        out[u["code"]] = [iv(r, "total2024"), iv(r, "total2023"), iv(r, "micro2024"), iv(r, "small2024"), iv(r, "medium2024")]
        if u.get("population"):
            per1000[u["code"]] = round(iv(r, "total2024") / u["population"] * 1000, 1)
    used = {_norm(u["name_en"]) for u in units}
    unused = [r["name"] for k, r in by.items() if k not in used]
    if unused:
        raise SystemExit("msme: DSK rows that match no unit: " + ", ".join(unused))
    nat = {}
    for r in csv.DictReader(NATIONAL_CSV.open(encoding="utf-8")):
        nat[r["row"]] = {"table": r["table"], "2024": [float(r[k]) for k in ("total2024", "micro2024", "small2024", "medium2024")],
                         "2023": [float(r[k]) for k in ("total2023", "micro2023", "small2023", "medium2023")]}
    return {
        "title": "CenPo: micro, small and medium enterprises of Azerbaijan by city and district (DSK)",
        "license": "CC0 (DSK)",
        "note": "Active micro, small and medium enterprises (legal persons and individual entrepreneurs); large enterprises are not included. "
                "Size columns: total, micro, small, medium. Official DSK figures, unchanged. 'per_1000' is a CenPo calculation "
                "(enterprises 2024 / population on 1 January 2026 x 1000). DSK gives no split for the Nakhchivan districts.",
        "years": YEARS,
        "size_order": ["total", "micro", "small", "medium"],
        "national": nat,
        "units": out,
        "units_order": ["total_2024", "total_2023", "micro_2024", "small_2024", "medium_2024"],
        "per_1000": per1000,
        "missing": missing,
        "tables": {
            "MS_002": {"url": PAGE, "file": "002en.xls", "updated": UPDATED, "sha256": sha(NATIONAL_CSV)},
            "MS_003": {"url": PAGE, "file": "003en.xls", "updated": UPDATED, "sha256": sha(UNITS_CSV)},
        },
    }


if __name__ == "__main__":
    u = json.load(open(ROOT / "web" / "data" / "units.json", encoding="utf-8"))["units"]
    d = build(u)
    print(len(d["units"]), "units with MSME figures;", len(d["missing"]), "without:", d["missing"])
