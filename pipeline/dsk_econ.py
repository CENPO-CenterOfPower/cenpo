"""DSK open data: average monthly nominal wage and unemployment rate by economic region and administrative unit.

Source: the State Statistical Committee's open data API (https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=…),
published on opendata.az under CC0:
  DT_AB_080  İqtisadi rayonlar və inzibati ərazi vahidləri üzrə orta aylıq nominal əməkhaqqı, manat (2015–2025)
  DT_AB_076  İqtisadi rayonlar və inzibati ərazi vahidləri üzrə əhalinin işsizlik səviyyəsi, faizlə (2015–2025)

data_raw/dsk/api/<table>.csv is the API's JSON reduced to one row per DSK item: level_1_id, the item's name and one
column per year (empty where DSK gives no figure). This module matches the items to CenPo's units and economic regions.

DSK gives the Nakhchivan Autonomous Republic as one total, not by its eight units: those units carry the total and are
marked "nmr" so the map and the panels say so.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from units import REGIONS, UNITS

TABLES = {"wage": "DT_AB_080", "unemployment": "DT_AB_076"}
TITLES = {
    "DT_AB_080": "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə orta aylıq nominal əməkhaqqı, manat (2015–2025)",
    "DT_AB_076": "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə əhalinin işsizlik səviyyəsi, faizlə (2015–2025)",
}
EXTRA = [("CP-AGD", "Ağdərə", "rayon", "06")]  # Ağdərə is in DSK's tables but not in units.UNITS


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("–", "-").replace("—", "-")).strip()


def read_table(path: Path) -> dict[str, tuple[str, dict[int, float]]]:
    """level_1_id → (name, {year: value})"""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        years = [int(y) for y in next(rd)[2:]]
        for rec in rd:
            out[rec[0]] = (norm(rec[1]), {y: float(v) for y, v in zip(years, rec[2:]) if v != ""})
    return out


def match(name: str):
    """A DSK item → ("nation", None) | ("region", fips) | ("unit", code), or None. Bakı is both a unit and a region."""
    n = norm(name)
    if n == "Azərbaycan Respublikası":
        return [("nation", None)]
    if n.startswith("Bakı şəhəri"):
        return [("unit", "AZ-BA"), ("region", "01")]
    if n.startswith("Naxçıvan Muxtar Respublikası"):
        return [("region", "02")]
    m = re.fullmatch(r"(.+?) iqtisadi rayonu ?- ?cəmi", n)
    if m:
        hit = [r[0] for r in REGIONS if norm(r[1]) == m.group(1)]
        return [("region", hit[0])] if len(hit) == 1 else None
    m = re.fullmatch(r"(.+?) (rayonu|şəhəri)", n)
    if m:
        hit = [u[0] for u in list(UNITS) + EXTRA if u[1] == m.group(1)]
        return [("unit", hit[0])] if len(hit) == 1 else None
    return None


def load(raw_dir: Path):
    """{"years": [...], "nation": {...}, "regions": {fips: {...}}, "units": {code: {...}}, "files": [...]}, or None.

    Each entry: {"wage": {year: v}, "unemployment": {year: v}, "scope": "unit" | "nmr"}.
    """
    api = Path(raw_dir) / "api"
    if not all((api / f"{t}.csv").exists() for t in TABLES.values()):
        return None
    out = {"nation": {}, "regions": {}, "units": {}, "files": [], "years": set(), "unmatched": []}
    for key, tid in TABLES.items():
        path = api / f"{tid}.csv"
        out["files"].append(path)
        for _, (name, series) in read_table(path).items():
            out["years"].update(series)
            targets = match(name)
            if not targets:
                out["unmatched"].append(name)
                continue
            for kind, k in targets:
                slot = out["nation"] if kind == "nation" else out[kind + "s"].setdefault(k, {})
                slot[key] = series
                slot["scope"] = "unit"
    # Nakhchivan's units carry the autonomous republic's total
    nmr = out["regions"].get("02", {})
    for u in UNITS:
        if u[3] == "02" and u[0] not in out["units"]:
            out["units"][u[0]] = {**{k: nmr.get(k, {}) for k in TABLES}, "scope": "nmr"}
    out["years"] = sorted(out["years"])
    return out


def latest(series: dict[int, float] | None, year: int):
    return None if not series else series.get(year)
