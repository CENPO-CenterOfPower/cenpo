"""DSK open data: wage, unemployment, population income, retail trade and fixed-capital investment by economic region
and administrative unit.

Source: the State Statistical Committee's open data API (https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=…),
published on opendata.az under CC0. data_raw/dsk/api/ holds the API's JSON written as CSV, values unchanged:

  DT_AB_080.csv  orta aylıq nominal əməkhaqqı, manat (2015–2025, the whole table)
  DT_AB_076.csv  əhalinin işsizlik səviyyəsi, faizlə (2015–2025, the whole table)
  DT_BA_362.csv  əhalinin gəlirləri, min manat (2015–2025; the API goes back to 2003)
  DT_BG_025.csv  pərakəndə ticarət dövriyyəsi, min manat (2015–2025; the API goes back to 1991)
      one row per DSK item: level_1_id, the item's name, one column per year (empty where DSK gives no figure)
  DT_BE_039-118_002001.csv  əsas kapitala yönəldilmiş investisiyalar, min manat (2016–2025)
      DSK publishes investment as one table per area (DT_BE_039 Bakı … DT_BE_118 Salyan: the 67 cities and rayons
      outside Nakhchivan, the 12 other economic regions and the Nakhchivan AR). The file keeps one row per table,
      its item 002001 (investment, thousand manat): table_id, the area from the table's title, level_1_id, years.

This module matches DSK's items to CenPo's units and economic regions by name. DSK writes the names three ways
("Bakı şəhəri - cəmi", "Bakı", "Sumqayıt şəhəri" / "Sumqayıt"); every item must match, load() reports any that do not.

DSK gives the Nakhchivan Autonomous Republic as one total, not by its eight units: those units carry the total and are
marked "nmr" so the map and the panels say so.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from units import REGIONS, UNITS

API = "https://www.azstat.gov.az/AsisOpenDataApi/data?table_id={}&lang=az"
# key → file in api/, the DSK table(s), its title
FILES = {
    "wage": ("DT_AB_080.csv", "DT_AB_080",
             "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə orta aylıq nominal əməkhaqqı, manat (2015–2025)"),
    "unemployment": ("DT_AB_076.csv", "DT_AB_076",
                     "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə əhalinin işsizlik səviyyəsi, faizlə (2015–2025)"),
    "income": ("DT_BA_362.csv", "DT_BA_362",
               "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə əhalinin gəlirləri, min manatla (2015–2025 götürülüb)"),
    "trade": ("DT_BG_025.csv", "DT_BG_025",
              "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə pərakəndə ticarət dövriyyəsi, min manat (2015–2025 götürülüb)"),
    "investment": ("DT_BE_039-118_002001.csv", "DT_BE_039…DT_BE_118",
                   "Ərazilər üzrə əsas kapitala yönəldilmiş investisiyalar və tikinti işlərinin dəyəri, 80 cədvəl; "
                   "götürülən bənd 002001: investisiyalar, min manat (2016–2025)"),
    "industry": ("DT_BC_019.csv", "DT_BC_019",
                 "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə sənaye məhsulunun (işlərin, xidmətlərin) həcmi, min manat (2022–2025)"),
    "firms": ("DT_BC_018.csv", "DT_BC_018",
              "İqtisadi rayonlar və inzibati ərazi vahidləri üzrə fəaliyyət göstərən sənaye müəssisələrinin sayı, vahid (2022–2025)"),
    "pupils": ("DT_AC_127_T002.csv", "DT_AC_127",
               "Ərazilər üzrə ümumi təhsil müəssisələrində təhsilalanların sayı, nəfər, tədris ilinin əvvəlinə (2024–2025; cədvəl DT_AC_127, T002)"),
}
# Not in the open data API: DSK's yearbook "The Agriculture of Azerbaijan" (2025 edition, PDF), table 2.2 "Gross output of
# agriculture, actual prices, thousand manats", 2023–2024. The three columns were copied from the PDF into these CSVs
# (pipeline/ag_from_pdf.md says how) and are checked against the table's own totals. Kept apart from FILES: they have no API URL.
AGRI_PDF = "https://www.stat.gov.az/menu/6/statistical_yearbooks/source/agriculture_2025.pdf"
EXTRA_FILES = {
    "agri": "AGRI_2025_T2.2_total.csv",
    "crop": "AGRI_2025_T2.2_crop.csv",
    "livestock": "AGRI_2025_T2.2_livestock.csv",
    # DSK open data DT_AF_045 "Main indicators of health care" by city, district and economic region; DSK itself gives the
    # per-10,000-residents rates, so no CenPo calculation is involved. 2025 and 2026 are the 1 January values.
    "doctors": "DT_AF_045_doctors_per10000.csv",
    "nurses": "DT_AF_045_nurses_per10000.csv",
    "beds": "DT_AF_045_beds_per10000.csv",
    # DSK open data DT_AE_045 (public libraries: number, holdings in thousand copies) and DT_AE_046 (club institutions), by city,
    # district and economic region, 31 December 2024 and 2025. Counts as DSK publishes them (whitespace in names normalised).
    "libraries": "DT_AE_045_libraries.csv",
    "bookfund": "DT_AE_045_bookfund.csv",
    "clubs": "DT_AE_046_clubs.csv",
}
CULTURE_TABLE = ("DT_AE_045, DT_AE_046", "https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AE_045&lang=az",
                 "Kütləvi kitabxanalar və klub müəssisələri, iqtisadi rayonlar və inzibati ərazi vahidləri üzrə (2022–2025-ci illər)")
HEALTH_TABLE = ("DT_AF_045", "https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AF_045&lang=az",
                "Ölkənin iqtisadi rayonları və inzibati ərazi vahidləri üzrə səhiyyənin əsas göstəriciləri (2013–2026-cı illər)")
KEYS = list(FILES)
TABLES = {k: v[1] for k, v in FILES.items()}
TITLES = {v[1]: v[2] for v in FILES.values()}
EXTRA = [("CP-AGD", "Ağdərə", "rayon", "06")]  # Ağdərə is in DSK's tables but not in units.UNITS


def url(key: str) -> str:
    tid = TABLES[key]
    if "…" in tid:  # one table per area
        a, b = tid.split("…")
        return API.format(a) + " … " + b
    return API.format(tid)


def norm(s: str) -> str:
    s = s.replace("–", "-").replace("—", "-").replace("ә", "ə").replace("Ә", "Ə")  # DSK sometimes types Cyrillic ә
    return re.sub(r"\s+", " ", s).strip()


def _years(cells, years):
    return {y: float(v) for y, v in zip(years, cells) if v != ""}


def read_table(path: Path) -> list[tuple[str, dict[int, float]]]:
    """[(name, {year: value})] in file order."""
    out = []
    with open(path, encoding="utf-8", newline="") as f:
        rd = csv.reader(f)
        head = next(rd)
        if head[0] == "table_id":  # one row per investment table: table_id, area, level_1_id, years
            years = [int(y) for y in head[3:]]
            for rec in rd:
                out.append((norm(rec[1]), _years(rec[3:], years)))
        else:                      # level_1_id, item, years
            years = [int(y) for y in head[2:]]
            for rec in rd:
                out.append((norm(rec[1]), _years(rec[2:], years)))
    return out


def match(name: str):
    """A DSK item → [("nation", None)] | [("region", fips)] | [("unit", code)], or None. Bakı is a unit and a region."""
    n = re.sub(r" ?- ?cəmi$", "", norm(name))
    if n in ("Azərbaycan Respublikası", "Ölkə üzrə"):
        return [("nation", None)]
    if n in ("Bakı", "Bakı şəhəri"):
        return [("unit", "AZ-BA"), ("region", "01")]
    if n in ("Naxçıvan Muxtar Respublikası", "Naxçıvan iqtisadi rayonu"):
        return [("region", "02")]
    m = re.fullmatch(r"(.+?) iqtisadi rayonu", n)
    if m:
        hit = [r[0] for r in REGIONS if norm(r[1]) == m.group(1)]
        return [("region", hit[0])] if len(hit) == 1 else None
    m = re.fullmatch(r"(.+?)(?: rayonu| şəhəri)?", n)
    hit = [u[0] for u in list(UNITS) + EXTRA if u[1] == m.group(1)]
    return [("unit", hit[0])] if len(hit) == 1 else None


def load(raw_dir: Path):
    """{"years", "nation", "regions": {fips: …}, "units": {code: …}, "files": [Path], "unmatched": [...]}, or None.

    Each entry holds {key: {year: value}} for the keys in FILES, and "scope": "unit" | "nmr". Only the wage and
    unemployment tables are required; the others are added when their files are present.
    """
    api = Path(raw_dir) / "api"
    if not all((api / FILES[k][0]).exists() for k in ("wage", "unemployment")):
        return None
    out = {"nation": {}, "regions": {}, "units": {}, "files": [], "keys": [], "years": set(), "unmatched": [],
           "extra_keys": [], "extra_files": []}
    sources = [(k, v[0], False) for k, v in FILES.items()] + [(k, f, True) for k, f in EXTRA_FILES.items()]
    for key, fname, extra in sources:
        path = api / fname
        if not path.exists():
            continue
        out["extra_files" if extra else "files"].append(path)
        out["extra_keys" if extra else "keys"].append(key)
        for name, series in read_table(path):
            if not extra:
                out["years"].update(series)
            targets = match(name)
            if not targets:
                out["unmatched"].append(f"{fname}: {name}")
                continue
            for kind, k in targets:
                slot = out["nation"] if kind == "nation" else out[kind + "s"].setdefault(k, {})
                slot[key] = series
    # Nakhchivan's units carry the autonomous republic's total (DSK lists them in some tables with no figures)
    nmr = out["regions"].get("02", {})
    for u in UNITS:
        if u[3] != "02":
            continue
        slot = out["units"].setdefault(u[0], {})
        for key in out["keys"] + out["extra_keys"]:
            if not slot.get(key):
                slot[key] = nmr.get(key, {})
                slot["scope"] = "nmr"
    for group in (out["units"], out["regions"]):
        for slot in group.values():
            slot.setdefault("scope", "unit")
    out["nation"].setdefault("scope", "unit")
    out["years"] = sorted(out["years"])
    return out


def latest(series: dict[int, float] | None, year: int):
    return None if not series else series.get(year)
