"""The 100 largest taxpayers of 2025: the State Tax Service's own list, copied unchanged and grouped by what the name says.

Source: State Tax Service under the Ministry of Economy, "2025-ci ildə ən çox vergi ödəyən və bu barədə məlumatın açıqlanmasına razılıq
verən 100 vergi ödəyicisi (büdcə təşkilatları istisna olmaqla)", amounts in million manat:
  page  https://www.taxes.gov.az/az/page/gelecek-strategiyalarplanlar
  file  https://www.taxes.gov.az/uploads/Top100/2025_1.pdf   (read on 2026-12-13, sha256 below)
The list gives three things per taxpayer: rank, name, tax receipts. It has no tax number, address, district or branch of activity, and it
holds only taxpayers that agreed to disclosure, so it is not "the 100 largest" of every taxpayer, and a company missing from it may be
larger than one on it. pipeline/top_taxpayers_2025.csv is that table; its names differ from the PDF only where the text layer lost
a space (six names, listed in SPACE_FIXES below). The amounts add up to 7 895,7 million manat (checked against the PDF's own text).

The group of each row is CenPo's reading of words that stand in the name itself (SOCAR, "nümayəndəliyi", "filialı", "bank", "publik hüquqi
şəxs"); nothing is looked up, nothing is guessed about what a company does or where it is.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = Path(__file__).resolve().parent / "top_taxpayers_2025.csv"
PAGE = "https://www.taxes.gov.az/az/page/gelecek-strategiyalarplanlar"
FILE = "https://www.taxes.gov.az/uploads/Top100/2025_1.pdf"
FILE_SHA256 = "a813a479e0f0f11432c94241c29a2b1817555c08e6d3a2c5abf8a226cf25169f"
READ_ON = "2026-12-13"
YEAR = 2025
SPACE_FIXES = ["TÜRKİYƏRESPUBLİKASININ", "BEYNƏLXALQƏMƏLİYYAT", "VƏİQTİSADİƏMƏLİYYATLAR", "KAĞIZ VƏKARTON", "VƏTƏXİRƏSALINMAZ",
               "SƏHİYYƏMƏRKƏZİ"]
GROUPS = ["socar", "foreign", "bank", "public", "other"]  # the first rule that matches decides


def group_of(name: str) -> str:
    n = name.upper()
    if "SOCAR" in n or "DÖVLƏT NEFT ŞİRKƏTİ" in n or "AR DNŞ" in n:
        return "socar"
    if "NÜMAYƏNDƏLİYİ" in n or "FİLİALI" in n:
        return "foreign"
    if "BANK" in n and "BANK OLMAYAN" not in n:
        return "bank"
    if "PUBLİK HÜQUQİ ŞƏXS" in n:
        return "public"
    return "other"


def build() -> dict:
    raw = CSV.read_bytes()
    rows = [(int(r["rank"]), r["name"], float(r["tax_receipts_million_azn"])) for r in csv.DictReader(CSV.open(encoding="utf-8"))]
    assert [r[0] for r in rows] == list(range(1, len(rows) + 1)), "ranks must run 1..n without gaps"
    assert all(rows[i][2] >= rows[i + 1][2] for i in range(len(rows) - 1)), "amounts must not rise down the list"
    total = round(sum(r[2] for r in rows), 1)
    groups = {}
    for g in GROUPS:
        m = [r for r in rows if group_of(r[1]) == g]
        s = round(sum(r[2] for r in m), 1)
        groups[g] = {"count": len(m), "million_azn": s, "share_pct": round(s / total * 100, 1)}
    assert sum(g["count"] for g in groups.values()) == len(rows) and abs(sum(g["million_azn"] for g in groups.values()) - total) < 0.05
    top = lambda k: round(sum(r[2] for r in rows[:k]), 1)  # noqa: E731
    return {
        "title": "CenPo: the 100 largest taxpayers of Azerbaijan, 2025 (State Tax Service list)",
        "license": "Official list published by the State Tax Service; CenPo's grouping is under CC BY 4.0",
        "year": YEAR, "unit": "million AZN", "read_on": READ_ON,
        "layer": "b2g", "trust": "mixed",  # the list is official; the group of each row is a CenPo reading of the name (see trust.json)
        "source": {"name": "State Tax Service under the Ministry of Economy of Azerbaijan", "page": PAGE, "file": FILE, "file_sha256": FILE_SHA256,
                   "csv_sha256": hashlib.sha256(raw).hexdigest()},
        "note": ("The list is the State Tax Service's own: rank, taxpayer name, tax receipts in million manat, for taxpayers that agreed to "
                 "its disclosure, budget organisations excluded. It has no tax number, address, district or branch of activity, so CenPo "
                 "places nothing on a map and does not say what a company does. 'group' is CenPo's reading of words in the name itself."),
        "groups_note": {"socar": "name contains SOCAR, 'Dövlət Neft Şirkəti' or 'AR DNŞ'",
                        "foreign": "name says the taxpayer is the representation (nümayəndəliyi) or branch (filialı) of a company",
                        "bank": "name contains 'bank' (a non-bank credit organisation is not counted here)",
                        "public": "name says 'publik hüquqi şəxs' (public legal entity)",
                        "other": "every other name: companies, joint-stock companies, state associations"},
        "total_million_azn": total, "first_million_azn": rows[0][2], "top5_million_azn": top(5), "top10_million_azn": top(10),
        "top10_share_pct": round(top(10) / total * 100, 1), "first_share_pct": round(rows[0][2] / total * 100, 1),
        "last_million_azn": rows[-1][2], "groups": groups,
        "rows": [{"rank": r[0], "name": r[1], "million_azn": r[2], "group": group_of(r[1])} for r in rows],
    }
