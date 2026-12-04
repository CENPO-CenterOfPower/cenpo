"""Tests for ingest_official.py and build_world.py --boundaries, on fixtures made from Natural Earth.

usage: python3 -I pipeline/tests/test_official.py <data_raw dir> [--build]

The fixtures are NOT official data. They are the prototype's Natural Earth outlines saved the way an official file
might arrive: a projected CRS (UTM 39N), Azerbaijani names with "rayonu" / "şəhəri", city parts as their own features,
an autonomous-republic polygon on top. Fixture B also carves a made-up Ağdərə out of its neighbours, only to exercise
the 75-unit path. Everything goes to a temporary directory; web/data is never touched.

  A  SHP, EPSG:32639, 74 units          → only Ağdərə missing; the republic polygon is skipped
  B  A + a made-up Ağdərə               → 75 / 75 found
  C  GeoJSON, English names, three faults (Qax dropped, Qəbələ moved 6 km north, Ağsu and Kürdəmir names swapped)
  D  GeoJSON with x and y swapped       → location FAIL with the hint
  E  A zipped                           → same as A
  F  B with Bakı as its 12 districts, cut into strips west → east → merged into Bakı, Qaradağ included
  G  B with --agency (the state mapping agency's file) → area differences with DSK are WARN, nothing FAILs;
     C with --agency still FAILs (coverage, topology and centre errors are not area differences)
--build also runs build_world.py and build_rest.py on B (about a minute) and checks Ağdərə is drawn.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import shapefile
from pyproj import CRS, Transformer
from pyproj.enums import WktVersion
import shapely
from shapely import affinity
from shapely.geometry import Point, mapping, shape
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

PIPE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PIPE))
from units import UNITS  # noqa: E402


def transform(f, g):
    """shapely.transform with an (x, y) → (x, y) function (pyproj's Transformer.transform)."""
    return shapely.transform(g, f, interleaved=False)


EA = "+proj=aea +lat_1=39 +lat_2=41.3 +lat_0=40.15 +lon_0=47.7 +ellps=WGS84 +units=km +no_defs"


def ne_units(raw: Path):
    """The 74 unit outlines (lon/lat) build_world.py takes from Natural Earth, each with its NE parts kept apart."""
    admin1 = [f for f in json.load(open(raw / "ne" / "ne_10m_admin_1_states_provinces.geojson", encoding="utf-8"))["features"]
              if f["properties"]["adm0_a3"] == "AZE"]
    P = lambda f: f["properties"]  # noqa: E731

    def pick(name, typ):
        if name == "@lacin":
            return [f for f in admin1 if P(f)["name"] == "Lankaran" and P(f).get("gn_name") == "Lacin Rayonu"]
        if name == "@lankaran_rayon":
            return [f for f in admin1 if P(f)["name"] == "Lankaran" and P(f)["type_en"] == "District" and P(f)["region"] == "Lankaran Economic Region"]
        if name == "@lankaran_city":
            return [f for f in admin1 if P(f)["name"] == "Lankaran" and P(f)["type_en"] == "Municipality"]
        if name in ("@xankendi", "@xocali"):
            pair = sorted([f for f in admin1 if P(f)["name"] in ("Stepanakert", "Xocalı")], key=lambda f: shape(f["geometry"]).area)
            return [pair[0]] if name == "@xankendi" else [pair[1]]
        return [f for f in admin1 if P(f)["name"] == name and P(f)["type_en"] == typ]

    out = []
    for code, nm, kind, reg, sels, _c in UNITS:
        parts = []
        for s in sels:
            (f,) = pick(*s)
            parts.append((shape(f["geometry"]).buffer(0), P(f).get("type_en") == "Municipality"))
        out.append({"code": code, "name": nm, "kind": kind, "region": reg, "parts": parts})
    return out


def az_records(units):
    """(name, kind, geom) per feature, named the way an Azerbaijani file would: 'Ağdam rayonu', 'Lənkəran şəhəri'."""
    recs = []
    for u in units:
        for g, is_city in u["parts"]:
            city = u["kind"] == "şəhər" or is_city
            recs.append((u["name"] + (" şəhəri" if city else " rayonu"), "şəhər" if city else "rayon", g))
    return recs


def carve_agdere(units):
    """A made-up Ağdərə (1 660 km², DSK's area) cut from Tərtər, Kəlbəcər and Ağdam: a test shape, not the real outline."""
    to_ea = Transformer.from_crs(4326, CRS.from_proj4(EA), always_xy=True)
    to_ll = Transformer.from_crs(CRS.from_proj4(EA), 4326, always_xy=True)
    by = {u["code"]: u for u in units}
    host = ["AZ-TAR", "AZ-KAL", "AZ-AGM"]
    G = unary_union([transform(to_ea.transform, g) for c in host for g, _ in by[c]["parts"]])
    town = transform(to_ea.transform, Point(46.55, 40.27))  # west of the real town, so Tərtər's centre stays in Tərtər
    lo, hi = 5.0, 80.0
    for _ in range(40):  # radius whose cut is 1 660 km²
        r = (lo + hi) / 2
        lo, hi = (r, hi) if G.intersection(town.buffer(r, 64)).area < 1660 else (lo, r)
    cut_ea = G.intersection(town.buffer(r, 64))
    cut = transform(to_ll.transform, cut_ea)
    for c in host:
        by[c]["parts"] = [(g.difference(cut).buffer(0), city) for g, city in by[c]["parts"]]
    units.append({"code": "CP-AGD", "name": "Ağdərə", "kind": "rayon", "region": "06", "parts": [(cut, False)]})
    return units


def write_shp(base: Path, recs, epsg=32639):
    tr = Transformer.from_crs(4326, epsg, always_xy=True)
    with shapefile.Writer(str(base), shapeType=shapefile.POLYGON, encoding="utf-8") as w:
        w.field("AD", "C", 80)
        w.field("NOV", "C", 20)
        for name, kind, g in recs:
            g = transform(tr.transform, g)
            rings = []
            for p in getattr(g, "geoms", [g]):
                p = orient(p, sign=-1.0)  # shapefile: outer rings clockwise, holes counter-clockwise
                rings.append([list(c) for c in p.exterior.coords])
                rings += [[list(c) for c in ring.coords] for ring in p.interiors]
            w.poly(rings)
            w.record(name, kind)
    base.with_suffix(".prj").write_text(CRS.from_epsg(epsg).to_wkt(WktVersion.WKT1_ESRI))
    base.with_suffix(".cpg").write_text("UTF-8")
    return base.with_suffix(".shp")


def write_geojson(path: Path, recs, swap=False):
    feats = []
    for name, kind, g in recs:
        if swap:
            g = transform(lambda x, y: (y, x), g)
        feats.append({"type": "Feature", "properties": {"name": name, "type": kind}, "geometry": mapping(g)})
    json.dump({"type": "FeatureCollection", "features": feats}, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return path


def ingest(inp: Path, raw: Path, out: Path, *extra):
    r = subprocess.run([sys.executable, "-I", str(PIPE / "ingest_official.py"), str(inp), str(raw), "--out", str(out), *extra],
                       capture_output=True, text=True)
    if not (out / "check_report.json").exists():
        raise AssertionError(f"ingest wrote no report:\n{r.stdout}\n{r.stderr}")
    rep = json.load(open(out / "check_report.json", encoding="utf-8"))
    print(f"  {inp.name}: exit {r.returncode} · {r.stdout.strip().splitlines()[-1]}")
    return r.returncode, rep


def fails(rep):
    return [(c["section"], c["subject"], c["text"]) for c in rep["checks"] if c["status"] == "FAIL"] + \
           [("Vahid", u["code"], u["centre"]) for u in rep["units"] if u["status"] == "FAIL"]


def main():
    raw = Path(sys.argv[1]).resolve()
    build = "--build" in sys.argv
    tmp = Path(tempfile.mkdtemp(prefix="cenpo-official-test-"))
    print("fixtures in", tmp)
    units = ne_units(raw)
    nax = unary_union([g for u in units if u["region"] == "02" for g, _ in u["parts"]])
    recs_a = az_records(units) + [("Naxçıvan Muxtar Respublikası", "MR", nax)]
    dsk = json.load(open(raw / "dsk" / "dsk_units.json", encoding="utf-8"))

    # A
    (tmp / "A").mkdir()
    shp_a = write_shp(tmp / "A" / "inzibati", recs_a)
    code, rep = ingest(shp_a, raw, tmp / "A_out")
    assert code == 1
    assert rep["source"]["name_field"] == "AD" and rep["source"]["crs"] == "EPSG:32639", rep["source"]
    cov = [c for c in rep["checks"] if c["section"] == "Əhatə"]
    assert any(c["subject"] == "Ağdərə (CP-AGD)" and c["status"] == "FAIL" for c in cov), cov
    assert not any(c["subject"] == "Tanınmayan obyektlər" for c in cov), cov
    assert any(c["subject"] == "Üst səviyyəli obyektlər" for c in cov), cov
    assert len(rep["units"]) == 74
    assert any(c["section"] == "Yer" and c["status"] == "PASS" for c in rep["checks"])
    a_fail = fails(rep)
    print("  A FAIL:", a_fail)

    # B
    units_b = carve_agdere(ne_units(raw))
    (tmp / "B").mkdir()
    shp_b = write_shp(tmp / "B" / "inzibati", az_records(units_b))
    code, rep_b = ingest(shp_b, raw, tmp / "B_out", "--date", "2026-12-04 (test)")
    cov = [c for c in rep_b["checks"] if c["section"] == "Əhatə" and c["subject"] == "Vahidlər"]
    assert cov[0]["status"] == "PASS" and cov[0]["text"].startswith("75 / 75"), cov
    agd = next(u for u in rep_b["units"] if u["code"] == "CP-AGD")
    assert agd["area_status"] == "PASS", agd
    gj = json.load(open(tmp / "B_out" / "units_official.geojson", encoding="utf-8"))
    assert len(gj["features"]) == 75 and gj["source"]["date"] == "2026-12-04 (test)"
    lan = next(f for f in gj["features"] if f["properties"]["code"] == "AZ-LAN")
    assert sorted(lan["properties"]["parts"]) == ["Lənkəran rayonu", "Lənkəran şəhəri"], lan["properties"]
    print("  B FAIL:", fails(rep_b))

    # C: English names, three faults
    en = {u["code"]: dsk["units"][u["code"]]["name_en"] for u in units_b}
    en["AZ-SAK"] = "Sheki rayon"   # spelling the index does not hold: matched by the skeleton
    en["AZ-QAB"] = "Qabala"
    en["AZ-AGU"], en["AZ-KUR"] = en["AZ-KUR"], en["AZ-AGU"]  # names swapped
    recs_c = []
    for u in units_b:
        if u["code"] == "AZ-QAX":
            continue
        g = unary_union([g for g, _ in u["parts"]])
        if u["code"] == "AZ-QAB":
            g = affinity.translate(g, 0, 6 / 111.0)
        recs_c.append((en[u["code"]], u["kind"], g))
    code, rep_c = ingest(write_geojson(tmp / "C.geojson", recs_c), raw, tmp / "C_out")
    f_c = fails(rep_c)
    print("  C FAIL:", f_c)
    assert code == 1
    assert rep_c["source"]["crs_origin"] == "GeoJSON (RFC 7946)"
    assert ("Əhatə", "Qax (AZ-QAX)", "Faylda tapılmadı.") in f_c
    assert any(s == "Topologiya" and "Qəbələ" in subj for s, subj, _ in f_c), f_c
    swapped = {u["code"]: u for u in rep_c["units"] if u["code"] in ("AZ-AGU", "AZ-KUR")}
    assert all(u["centre_status"] == "FAIL" for u in swapped.values()), swapped
    assert any(c["section"] == "Uyğunluq" and c["subject"] in ("Sheki rayon", "Qabala") for c in rep_c["checks"])

    # D: axes swapped
    code, rep_d = ingest(write_geojson(tmp / "D.geojson", recs_c, swap=True), raw, tmp / "D_out")
    loc = [c for c in rep_d["checks"] if c["section"] == "Yer"]
    assert loc and loc[0]["status"] == "FAIL" and "x və y" in loc[0]["text"], loc

    # E: A zipped
    z = tmp / "E.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for p in (tmp / "A").iterdir():
            zf.write(p, p.name)
    code, rep_e = ingest(z, raw, tmp / "E_out")
    assert len(rep_e["units"]) == 74 and fails(rep_e) == a_fail

    # F: Bakı as its 12 districts (strips west → east; the westmost, Qaradağ, lies far from the city centre)
    baku = unary_union([g for u in units_b if u["code"] == "AZ-BA" for g, _ in u["parts"]])
    x0, y0, x1, y1 = baku.bounds
    names = ["Qaradağ", "Binəqədi", "Yasamal", "Nəsimi", "Səbail", "Nərimanov", "Nizami", "Xətai", "Sabunçu",
             "Suraxanı", "Xəzər", "Pirallahı"]
    step = (x1 - x0) / len(names)
    strips = [(f"{n} rayonu", "rayon", baku.intersection(shapely.box(x0 + i * step, y0 - 1, x0 + (i + 1) * step, y1 + 1)))
              for i, n in enumerate(names)]
    recs_f = [r for r in az_records(units_b) if not r[0].startswith("Bakı")] + [s for s in strips if not s[2].is_empty]
    code, rep_f = ingest(write_geojson(tmp / "F.geojson", recs_f), raw, tmp / "F_out")
    assert not any(c["subject"] == "Tanınmayan obyektlər" for c in rep_f["checks"]), rep_f["checks"]
    gj_f = json.load(open(tmp / "F_out" / "units_official.geojson", encoding="utf-8"))
    ba = next(f for f in gj_f["features"] if f["properties"]["code"] == "AZ-BA")
    assert len(ba["properties"]["parts"]) == len([s for s in strips if not s[2].is_empty]), ba["properties"]["parts"]
    assert (tmp / "F_out" / "baku_districts_official.geojson").exists()
    print("  F: Bakı from", len(ba["properties"]["parts"]), "districts")

    # G: the state mapping agency's file
    code, rep_g = ingest(shp_b, raw, tmp / "G_out", "--agency")
    assert code == 0, fails(rep_g)
    src_g = json.load(open(tmp / "G_out" / "units_official.geojson", encoding="utf-8"))["source"]
    assert src_g["agency"] is True and src_g["area_differences"], src_g
    assert all(u["area_status"] != "FAIL" for u in rep_g["units"])
    assert {d["code"] for d in src_g["area_differences"]} == {u["code"] for u in rep_g["units"] if u["area_note"]}
    code, rep_h = ingest(write_geojson(tmp / "C.geojson", recs_c), raw, tmp / "H_out", "--agency")
    f_h = fails(rep_h)
    assert code == 1 and ("Əhatə", "Qax (AZ-QAX)", "Faylda tapılmadı.") in f_h
    assert any(s == "Topologiya" for s, _, _ in f_h) and any(s == "Vahid" for s, _, _ in f_h), f_h
    print("  G: --agency passes B with", len(src_g["area_differences"]), "area differences; C still FAILs:", len(f_h))

    if build:
        web = tmp / "site" / "web" / "data"
        web.mkdir(parents=True)
        for cmd in ([str(PIPE / "build_world.py"), str(raw), str(web), "--boundaries", str(tmp / "B_out" / "units_official.geojson"), "--allow-fail"],
                    [str(PIPE / "build_rest.py"), str(web), str(raw / "dsk" / "dsk_units.json")]):
            r = subprocess.run([sys.executable, "-I", *cmd], capture_output=True, text=True)
            print("  ", Path(cmd[0]).name, "exit", r.returncode, "·", (r.stdout.strip().splitlines() or [""])[-1][:160])
            assert r.returncode == 0, r.stderr[-2000:]
        world = json.load(open(web / "world.json", encoding="utf-8"))
        assert len(world["counties"]) == 75 and world["counties"][-1]["geoid"] == "CP-AGD"
        ud = json.load(open(web / "units.json", encoding="utf-8"))
        agd = next(u for u in ud["units"] if u["code"] == "CP-AGD")
        assert agd["drawn"] and agd["cells"] > 30, agd["cells"]
        assert ud["group"]["units"] == [] and ud["group"]["change"] is not None
        lens = {l["id"]: l for l in json.load(open(web / "lenses.json", encoding="utf-8"))["lenses"]}
        assert "birlikdə göstərilir" not in lens["density"]["note"]
        n = sum(1 for i, k in enumerate(world["county"]) if k == 74 and lens["density"]["values"][i] == 7.3)
        assert n == agd["cells"], (n, agd["cells"])  # Ağdərə shows its own density (DSK: 7.3 / km²)
        src = {s["id"]: s for s in json.load(open(web / "sources.json", encoding="utf-8"))}
        assert src["official_boundaries"]["tag"] == "official"
        nat = json.load(open(web / "nation.json", encoding="utf-8"))
        assert nat["cenpo"]["boundaries"]["official"] is True
        print(f"  build: 75 units drawn, Ağdərə {agd['cells']} cells, density lens per unit")
    print("all official-boundary tests passed")


if __name__ == "__main__":
    main()
