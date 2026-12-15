"""Data gate: checks the committed files in web/data before they can be merged.

run: python3 -I -m pytest -q pipeline/tests/test_data.py
Offline only. It reads what is committed, so a wrong figure, a broken lens or a source without a tag fails the PR.
"""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
D = ROOT / "web" / "data"
RAW = ROOT / "data_raw" / "dsk" / "api"
LANGS = ("en", "tr", "zh", "ru")


def load(name):
    return json.loads((D / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def lenses():
    return load("lenses.json")


@pytest.fixture(scope="module")
def units():
    return load("units.json")


@pytest.fixture(scope="module")
def sources():
    return load("sources.json")


def test_unit_count_and_population(units):
    us = units["units"]
    assert len(us) == 75
    pop = sum(u["population"] for u in us)
    assert 10_000_000 < pop < 10_800_000
    assert len({u["code"] for u in us}) == 75
    for u in us:
        assert u["population"] > 0 and u["area_km2"] > 0


def test_lens_structure(lenses):
    ids = [l["id"] for l in lenses["lenses"]]
    assert len(ids) == len(set(ids))
    groups = {g[0] if isinstance(g, (list, tuple)) else g.get("id", g) for g in lenses["groups"]}
    n = len(lenses["lenses"][0]["values"])
    for l in lenses["lenses"]:
        for k in ("id", "group", "name", "unit", "domain", "ramp", "source", "tag", "description", "values"):
            assert k in l, (l["id"], k)
        assert len(l["values"]) == n, l["id"]
        lo, hi = l["domain"]
        assert lo < hi, l["id"]
        assert len(l["ramp"]) >= 2
        assert l["tag"] in ("official", "open", "estimate", "model"), (l["id"], l["tag"])
        assert l["group"] in groups or not groups, (l["id"], l["group"])


def test_lens_sources_exist(lenses, sources):
    sids = {s["id"] for s in sources}
    for l in lenses["lenses"]:
        assert l["source"] in sids, (l["id"], l["source"])


def test_sources_have_tag_license_files(sources):
    for s in sources:
        assert s.get("tag"), s["id"]
        assert s.get("license") and s.get("homepage", "").startswith("http"), s["id"]
        for f in s.get("files", []):
            assert f.get("file") and f.get("retrieved"), (s["id"], f)
            if f.get("sha256"):
                assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), (s["id"], f["file"])
        if s["id"].startswith("dsk_"):
            assert all(f.get("sha256") for f in s["files"]), s["id"]


def test_source_file_hashes_match_disk(sources):
    import hashlib

    base = ROOT / "data_raw" / "dsk"
    seen = 0
    for s in sources:
        for f in s.get("files", []):
            p = base / f["file"]
            if p.exists() and f.get("sha256"):
                assert hashlib.sha256(p.read_bytes()).hexdigest() == f["sha256"], f["file"]
                seen += 1
    assert seen >= 8


def test_i18n_lens_texts_complete(lenses):
    for lang in LANGS:
        t = load(f"i18n/{lang}.json")
        txt = t.get("lenses") or t.get("data", {}).get("lenses")
        assert txt, lang
        for l in lenses["lenses"]:
            e = txt.get(l["id"])
            assert e and e.get("name") and e.get("description"), (lang, l["id"])


def _read(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.reader(f))


def test_health_rates_plausible(units):
    for key, lo, hi in (("doctors", 0, 150), ("nurses", 0, 250), ("beds", 0, 250)):
        vals = [u["econ"][key] for u in units["units"] if u.get("econ", {}).get(key) is not None]
        assert len(vals) >= 70, key
        assert all(lo <= v <= hi for v in vals), key


def test_agri_total_equals_crop_plus_livestock():
    t, c, l = (dict((r[1], r) for r in _read(RAW / f"AGRI_2025_T2.2_{k}.csv")[1:]) for k in ("total", "crop", "livestock"))
    checked = 0
    for name, row in t.items():
        if name in c and name in l:
            for i in (2, 3):
                try:
                    a, b, d = float(row[i]), float(c[name][i]), float(l[name][i])
                except ValueError:
                    continue
                assert math.isclose(a, b + d, abs_tol=0.25), (name, i, a, b, d)
                checked += 1
    assert checked > 100


def test_land_cells_filled(lenses):
    """Empty cells are the sea. Every lens must colour a plausible share of the map and none may be all empty."""
    n = len(lenses["lenses"][0]["values"])
    land = max(sum(v is not None for v in l["values"]) for l in lenses["lenses"])
    assert land > 3000
    for l in lenses["lenses"]:
        filled = sum(v is not None for v in l["values"])
        # per-person lenses leave out the Karabakh and East Zangezur units whose population DSK attributes to the district
        assert filled > (0.8 if l["tag"] == "estimate" else 0.9) * land, l["id"]
        assert filled > 0.7 * land, l["id"]


def test_time_axis_series_match_latest_values(lenses, units):
    """A lens with a time axis ends on the year the map shows, and every year array has one value per year."""
    by_code = {u["code"]: u for u in units["units"]}
    seen = 0
    for l in lenses["lenses"]:
        s = l.get("series")
        if not s:
            continue
        seen += 1
        assert s["years"] == sorted(s["years"]) and len(s["years"]) >= 2, l["id"]
        for code, arr in s["units"].items():
            assert len(arr) == len(s["years"]), (l["id"], code)
            u = by_code.get(code)
            last = (u or {}).get("econ", {}).get(l["id"]) if u else None
            if last is not None and arr[-1] is not None:
                assert math.isclose(arr[-1], last, rel_tol=1e-9, abs_tol=1e-9), (l["id"], code, arr[-1], last)
    assert seen >= 5


def test_preload_list_is_current():
    """index.html preloads every module main.js reaches; run pipeline/build_preload.py after adding or moving a JS file."""
    import sys

    sys.path.insert(0, str(ROOT / "pipeline"))
    import build_preload

    web = ROOT / "web"
    html = (web / "index.html").read_text(encoding="utf-8")
    assert build_preload.block(web) in html


# --- AZ-Fakt dataset (datasets/az-fakt): the committed files must be whole, checked against their sources and honest ---
AF = ROOT / "datasets" / "az-fakt"


def _af_qa():
    return [json.loads(l) for l in (AF / "qa.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


def test_azfakt_manifest_matches_files():
    import hashlib
    man = json.loads((AF / "manifest.json").read_text(encoding="utf-8"))
    for name, meta in man["files"].items():
        assert hashlib.sha256((AF / name).read_bytes()).hexdigest() == meta["sha256"], name
    assert man["counts"]["questions"] == len(_af_qa())


def test_azfakt_questions_are_sourced_and_unique():
    qa = _af_qa()
    assert len({q["id"] for q in qa}) == len(qa)
    for q in qa:
        assert q["tag"] == "official" and q["license"], q["id"]
        assert q["source"]["url"].startswith("https://") and q["source"]["name"], q["id"]
        assert q["question_az"] and q["question_en"] and q["answer"] not in ("", None), q["id"]
        assert q["answer_type"] in ("number", "text"), q["id"]


def test_azfakt_answers_match_the_site_data():
    units = {u["name_az"]: u for u in csv.DictReader((D / "cenpo-units.csv").open(encoding="utf-8"))}
    key = {"population": "population_2026", "area": "area_km2", "wage": "wage_2025_azn", "unemployment": "unemployment_2025_pct"}
    seen = 0
    for q in _af_qa():
        if q["type"] not in key:
            continue
        name = next(n for n in units if q["question_az"].startswith(n + " "))
        u = units[name]
        assert float(u[key[q["type"]]]) == float(q["answer"]), q["id"]
        if q["type"] in ("wage", "unemployment"):
            assert u["nakhchivan_total"] != "1", q["id"]  # a republic-wide figure is not any one unit's
        seen += 1
    assert seen >= 270


def test_azfakt_places_are_complete():
    rows = list(csv.DictReader((AF / "places.csv").open(encoding="utf-8")))
    assert len(rows) == 4589 and len({r["object_id"] for r in rows}) == 4589
    for r in rows:
        assert r["name_az"] and r["name_en"] and r["name_ru"] and r["district_az"], r["object_id"]
        assert 38.0 < float(r["lat"]) < 42.0 and 44.0 < float(r["lon"]) < 51.0, r["object_id"]


def test_archive_structure():
    a = load("archive.json")
    assert a["files"], "archive is empty"
    for f in a["files"]:
        assert (ROOT / "web" / f["path"].lstrip("/")).exists(), f["path"]
        assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"]), f["path"]
        assert f["first_published"] <= f["last_changed"], f["path"]
        assert f["versions"] >= len(f["history"]) >= 1, f["path"]
        for h in f["history"]:
            assert h["url"].startswith("https://github.com/CENPO-CenterOfPower/cenpo/commit/"), f["path"]


def test_top_taxpayers_list():
    """The State Tax Service's list is copied, not computed: 100 ranked rows that add up, each in exactly one group, and the pages show them."""
    d = load("top-taxpayers.json")
    raw = list(csv.DictReader((ROOT / "pipeline" / "top_taxpayers_2025.csv").open(encoding="utf-8")))
    rows = d["rows"]
    assert len(rows) == len(raw) == 100
    assert [r["rank"] for r in rows] == list(range(1, 101))
    assert [(r["name"], r["million_azn"]) for r in rows] == [(r["name"], float(r["tax_receipts_million_azn"])) for r in raw]
    assert all(rows[i]["million_azn"] >= rows[i + 1]["million_azn"] for i in range(99))
    assert d["total_million_azn"] == 7895.7 == round(sum(r["million_azn"] for r in rows), 1)
    g = d["groups"]
    assert sum(x["count"] for x in g.values()) == 100 and abs(sum(x["million_azn"] for x in g.values()) - d["total_million_azn"]) < 0.05
    assert {r["group"] for r in rows} <= set(g)
    assert re.fullmatch(r"[0-9a-f]{64}", d["source"]["file_sha256"]) and d["source"]["file"].startswith("https://www.taxes.gov.az/")
    assert "address" in d["note"] and "map" in d["note"]  # the source has no place, so CenPo says it places nothing
    for lang, slug in (("az", "vergi-odeyicileri"), ("en", "taxpayers"), ("tr", "vergi-mukellefleri"), ("zh", "taxpayers"), ("ru", "taxpayers")):
        html = (ROOT / "web" / lang / slug / "index.html").read_text(encoding="utf-8")
        assert html.count("<tr>") >= 106, lang  # 5 group rows + 100 taxpayers + the two header rows
        assert "7" in html and "/data/top-taxpayers.json" in html


def test_trust_registry():
    """Every public data file declares who says what; trust.json is the generated, complete register."""
    import sys
    sys.path.insert(0, str(ROOT / "pipeline"))
    import trust
    reg = json.loads((D / "trust.json").read_text(encoding="utf-8"))
    files = sorted(p.name for p in D.glob("*.json") if p.name != "trust.json")
    assert [d["file"] for d in reg["datasets"]] == files
    for d in reg["datasets"]:
        assert d["layer"] in trust.LAYERS and d["trust"] in trust.LEVELS and d["basis"]
    assert {"official", "mixed", "declared", "verified", "person"} <= set(reg["levels"])
    assert reg["layers"]["b2b"]["status"] == "planned" and reg["layers"]["b2c"]["status"] == "live"
    tax = json.loads((D / "top-taxpayers.json").read_text(encoding="utf-8"))
    assert (tax["layer"], tax["trust"]) == ("b2g", "mixed")


def test_buyer_suppliers_link_to_real_profiles_and_never_repeat():
    """A supplier row links to a company profile only by an explicit company_id that exists, and one company is never listed twice
    in a buyer's top five (the portal spells one company many ways; the collector groups by tax number before naming it)."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    buyers = json.loads((root / "etender_buyers.json").read_text(encoding="utf-8"))["buyers"]
    ids = {c["id"] for c in json.loads((root / "companies_2026.json").read_text(encoding="utf-8"))["companies"]}
    linked = 0
    for b in buyers:
        seen = [s.get("company_id") for s in b["top_suppliers"] if s.get("company_id")]
        assert len(seen) == len(set(seen)), (b["id"], "the same profile twice", seen)
        for cid in seen:
            assert cid in ids, (b["id"], "unknown profile", cid)
            linked += 1
    assert linked > 50


def test_household_data_is_consistent_and_page_private():
    """B2C: structure shares add up, derived figures are tagged, the calculator sends nothing and the page names its sources."""
    h = json.loads((D / "household.json").read_text(encoding="utf-8"))
    for a in ("country", "urban", "rural"):
        assert abs(sum(v[a] for v in h["spend_structure_pct"].values()) - 100) < 0.11
        assert 0 < h["income_other_estimate"][a] < 60
    assert h["income_per_person_month"]["country"] > h["spend_per_person_month"]["country"] > h["living_minimum_2026"]["average"]
    assert "estimate" in h["tags"] and h["sources"]["bulletin"].startswith("https://www.stat.gov.az/")
    page = (ROOT / "web" / "en" / "household-budget" / "index.html").read_text(encoding="utf-8")
    assert "fetch(" not in page and "XMLHttpRequest" not in page and "sendBeacon" not in page and "localStorage" not in page
    assert "Nothing you type is sent" in page
