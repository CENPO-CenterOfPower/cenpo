"""Trust registry: who says what, for every public data file.

CenPo's promise is "official numbers, sourced". As CenPo grows past government data (companies that join, later people), the
reader must always see WHO a number comes from. This file is the single place that says it. It builds web/data/trust.json and a
test (pipeline/tests/test_data.py::test_trust_registry) fails when a file in web/data has no entry, so no data can be published
without declaring its level.

Levels (a record or a file carries exactly one):
  official  a government body's own number, unchanged, with its source
  mixed     official numbers plus CenPo calculations that are labelled "estimate" next to them
  estimate  a CenPo calculation from official numbers only
  declared  stated by a company or a person themselves; CenPo has not checked it
  verified  declared, and matched with an official source on a stated date (needs the owner's consent)
  person    stated by an individual; never shown publicly unless the person chose to
  none      not a claim about the world (map geometry, file lists, change history)
Layers: b2g (data that comes from government bodies, used for business-to-government dealings), b2b (what companies declare or
allow, planned), b2c (individuals, planned as private tools only), base (map geometry and support files), meta (CenPo's own records).
Rule: numbers of different levels are never added into one total.
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "web" / "data"

LEVELS = {
    "official": {"az": "Rəsmi qurumun öz rəqəmi, dəyişdirilmədən, mənbə ilə", "en": "A government body's own number, unchanged, with its source"},
    "mixed": {"az": "Rəsmi rəqəmlər və yanında «təxmin» kimi işarələnmiş CenPo hesablamaları", "en": "Official numbers plus CenPo calculations labelled as estimates beside them"},
    "estimate": {"az": "Yalnız rəsmi rəqəmlərdən CenPo-nun hesabı", "en": "A CenPo calculation from official numbers only"},
    "declared": {"az": "Şirkət və ya şəxsin öz bəyanı; CenPo yoxlamayıb", "en": "Stated by the company or person themselves; CenPo has not checked it"},
    "verified": {"az": "Bəyan olunub və qeyd olunan tarixdə rəsmi mənbə ilə uyğun gəlib (sahibinin razılığı ilə)", "en": "Declared and matched with an official source on a stated date (with the owner's consent)"},
    "person": {"az": "Fiziki şəxsin bəyanı; şəxs özü seçməyincə ictimai göstərilmir", "en": "Stated by an individual; not shown publicly unless the person chose it"},
    "none": {"az": "Dünya haqqında iddia deyil (xəritə həndəsəsi, fayl siyahısı, dəyişiklik tarixçəsi)", "en": "Not a claim about the world (map geometry, file lists, change history)"},
}
LAYERS = {
    "b2g": {"status": "live", "az": "Dövlət qurumlarından alınmış data; əsasən biznes-dövlət münasibətləri üçün", "en": "Data taken from government bodies; mainly used for business-to-government dealings"},
    "b2b": {"status": "planned", "az": "Şirkətlərin özlərinin bəyan etdiyi və ya icazə verdiyi məlumat; etibarı bəyan qədərdir, rəsmi qeydlə yan-yana göstərilir", "en": "What companies declare or allow; as reliable as the declaration, shown beside the official record"},
    "b2c": {"status": "live", "az": "Fiziki şəxslər: rəsmi istehlak və ailə büdcəsi datası, şəxsi alətlər; ictimai profil yalnız könüllü və dar hallarda", "en": "Individuals: official household and consumption data and private tools; a public profile only in narrow voluntary cases"},
    "base": {"status": "live", "az": "Xəritə həndəsəsi və dəstək faylları", "en": "Map geometry and support files"},
    "meta": {"status": "live", "az": "CenPo-nun öz qeydləri", "en": "CenPo's own records"},
}
# file -> (layer, trust, basis)
DATASETS = {
    "units.json": ("b2g", "mixed", "DSK, 01.01.2026; per-person and relief figures are labelled CenPo estimates"),
    "nation.json": ("b2g", "mixed", "DSK national figures; CenPo shares are labelled estimates"),
    "lenses.json": ("b2g", "mixed", "DSK and other official tables per map lens; each lens carries its own official or estimate tag"),
    "prices.json": ("b2g", "official", "DSK price indices, unchanged"),
    "msme.json": ("b2g", "mixed", "DSK enterprise counts unchanged; per_1000 is a CenPo calculation"),
    "banking.json": ("b2g", "official", "Central Bank of Azerbaijan, unchanged"),
    "national-economy.json": ("b2g", "official", "DSK, current prices"),
    "national-investment.json": ("b2g", "mixed", "DSK tables unchanged; shares are CenPo calculations"),
    "invest.json": ("b2g", "official", "Each figure is an official institution's own number, with its source"),
    "education.json": ("b2g", "official", "Official lists of the Ministry of Science and Education"),
    "industry.json": ("b2g", "official", "Ministry of Economy industrial parks list"),
    "laws.json": ("b2g", "official", "Register of links to official texts on e-qanun.az"),
    "top-taxpayers.json": ("b2g", "mixed", "State Tax Service list unchanged; the group of each row is a CenPo reading of the name"),
    "buyers.json": ("b2g", "estimate", "CenPo arithmetic on rows of the public contract list of etender.gov.az; natural-person suppliers are counted, never named; no tax numbers"),
    "household.json": ("b2c", "mixed", "Household survey 2025 and the 2026 living minimum copied from DSK and press reports of the law; the average pension is from the State Social Protection Fund via a news report; CenPo adds labelled arithmetic (other receipts, spending per category)"),
    "companies.json": ("b2b", "mixed", "Ranks from two official lists (State Tax Service; etender.gov.az, CenPo arithmetic) beside what each company's own site says about itself, which CenPo has not checked"),
    "cities.json": ("base", "none", "City and district points for the map"),
    "states.json": ("base", "none", "Economic regions of the map"),
    "world.json": ("base", "none", "Map geometry"),
    "sources.json": ("meta", "none", "Source register with licences and file hashes"),
    "archive.json": ("meta", "none", "When each data file was published and changed"),
}
SELF = "trust.json"


def build() -> dict:
    files = sorted(p.name for p in DATA.glob("*.json") if p.name != SELF)
    missing = [f for f in files if f not in DATASETS]
    stale = [f for f in DATASETS if f not in files]
    assert not missing, f"data files without a trust entry: {missing}"
    assert not stale, f"trust entries for files that do not exist: {stale}"
    for f, (layer, trust, basis) in DATASETS.items():
        assert layer in LAYERS and trust in LEVELS and basis, f
    return {
        "title": "CenPo: who says what. Trust level and layer of every public data file",
        "license": "CC BY 4.0",
        "note": "A record or a file has exactly one level. Numbers of different levels are never added into one total. Companies' and individuals' declarations, when they exist, are separate layers and never mixed into the official ones.",
        "levels": LEVELS, "layers": LAYERS,
        "datasets": [{"file": f, "layer": DATASETS[f][0], "trust": DATASETS[f][1], "basis": DATASETS[f][2]} for f in files],
    }


def write() -> None:
    (DATA / SELF).write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
