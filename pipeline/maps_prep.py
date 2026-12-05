"""Geometry for the downloadable maps (pipeline/maps.mjs draws them): build/maps/geo.json.

Official boundaries: the 75 cities and districts and Bakı's 12 districts (Ministry of Ecology and Natural Resources,
data_raw/official/, see ingest_official.py). Neighbouring countries, lakes and rivers: Natural Earth 1:10m.

Everything is projected to the map's equal-area Albers projection (the hex map's: parallels 39.0° and 41.3°, centre
40.15° N 47.7° E) and written in kilometres, y pointing down. The 75 units are simplified as one coverage
(shapely.coverage_simplify), so neighbouring districts keep a shared border without gaps. Label anchors are each
unit's pole of inaccessibility (the point deepest inside it), computed before simplification.

    python3 -I pipeline/maps_prep.py
"""

from __future__ import annotations

import colorsys
import json
import math
import random
import re
import sys
from pathlib import Path

import shapely
from pyproj import Transformer
from shapely.geometry import box, mapping, shape
from shapely.ops import polylabel, unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data_raw"
OUT = ROOT / "build" / "maps"
TO_M = Transformer.from_crs("EPSG:4326", "+proj=aea +lat_1=39 +lat_2=41.3 +lat_0=40.15 +lon_0=47.7 +datum=WGS84 +units=m",
                            always_xy=True).transform
CLIP = box(43.2, 37.6, 52.2, 42.9)  # lon/lat window around Azerbaijan for neighbours, lakes and rivers
NEIGHBOURS = {"RUS": "ru", "GEO": "ge", "ARM": "am", "IRN": "ir", "TUR": "tr", "KAZ": "kz", "TKM": "tm"}
RIVERS = {"Kura": "Kür", "Aras": "Araz"}  # Natural Earth name → official Azerbaijani name (labels)
# towns marked on the earthquake page's map (ETSN's settlement points, data_raw/etsn/), with the unit that names them
QUAKE_TOWNS = {"BAKI": "AZ-BA", "GƏNCƏ": "AZ-GA", "SUMQAYIT": "AZ-SM", "MİNGƏÇEVİR": "AZ-MI", "ŞƏKİ": "AZ-SAK", "ŞAMAXI": "AZ-SMI",
               "QUBA": "AZ-QBA", "LƏNKƏRAN": "AZ-LAN", "NAXÇIVAN": "AZ-NV", "XANKƏNDİ": "AZ-XA", "QƏBƏLƏ": "AZ-QAB",
               "İSMAYILLI": "AZ-ISM", "ŞİRVAN": "AZ-SR", "QAZAX": "AZ-QAZ"}


def km(geom):
    """Project lon/lat → km, y down."""
    def f(coords):
        x, y = TO_M(coords[:, 0], coords[:, 1])
        return __import__("numpy").column_stack([x / 1000.0, -y / 1000.0])
    return shapely.transform(geom, f)


def km_pt(lon, lat):
    x, y = TO_M(lon, lat)
    return [round(x / 1000.0, 2), round(-y / 1000.0, 2)]


# places named on the maps (lon, lat of the label: the first that is free on a map wins), in the five languages
PLACES = {
    "ru": ([(47.45, 41.86), (48.0, 42.0)], {"az": "Rusiya", "en": "Russia", "tr": "Rusya", "zh": "俄罗斯", "ru": "Россия"}),
    "ge": ([(45.75, 41.62), (45.2, 41.3)], {"az": "Gürcüstan", "en": "Georgia", "tr": "Gürcistan", "zh": "格鲁吉亚", "ru": "Грузия"}),
    "am": ([(45.0, 40.3), (45.75, 39.62), (45.35, 39.75)], {"az": "Ermənistan", "en": "Armenia", "tr": "Ermenistan", "zh": "亚美尼亚", "ru": "Армения"}),
    "ir": ([(47.25, 38.82), (45.95, 38.72), (46.6, 38.95), (48.4, 38.5)], {"az": "İran", "en": "Iran", "tr": "İran", "zh": "伊朗", "ru": "Иран"}),
    "tr": ([(44.35, 39.55), (44.6, 39.85)], {"az": "Türkiyə", "en": "Türkiye", "tr": "Türkiye", "zh": "土耳其", "ru": "Турция"}),
    "sea": ([(50.85, 40.0), (50.2, 40.15), (49.95, 39.9), (50.5, 40.5)], {"az": "Xəzər dənizi", "en": "Caspian Sea", "tr": "Hazar Denizi", "zh": "里海", "ru": "Каспийское море"}),
    "res": ([(46.95, 40.85)], {"az": "Mingəçevir su anbarı", "en": "Mingachevir Reservoir", "tr": "Mingeçevir Barajı",
                            "zh": "明盖恰乌尔水库", "ru": "Мингечевирское водохранилище"}),
}
RIVER_NAMES = {"Kür": {"az": "Kür", "en": "Kura", "tr": "Kura", "zh": "库拉河", "ru": "Кура"},
               "Araz": {"az": "Araz", "en": "Aras", "tr": "Aras", "zh": "阿拉斯河", "ru": "Аракс"}}


def names():
    """Unit, region and Bakı-district names in each language, as the static pages write them."""
    sys.argv[1:] = [str(ROOT / "web")]
    import build_pages as P  # the pages' own name tables (it reads web/data on import)
    by = {u["code"]: u for u in P.UNITS}
    etsn = json.loads((RAW / "etsn" / "azrbaycan_rayonlar.geojson").read_text(encoding="utf-8"))["features"]
    ru_noun = {f["properties"]["Name_AZ"]: f["properties"]["Name_RU"] for f in etsn}
    out = {}
    for lang in P.LANGS:
        baku = {}
        for b in P.U["baku_districts"]:
            nm = b["name"]
            baku[nm] = (nm if lang in ("az", "tr") else ru_noun.get(nm, nm) if lang == "ru"
                        else re.sub(r"\s+district$", "", b.get("name_en") or nm, flags=re.I))
        out[lang] = {"units": {c: P.uname(u, lang) for c, u in by.items()},
                     "regions": {s["fips"]: P.rname(s, lang) for s in P.STATES},
                     "regions_full": {s["fips"]: P.rfull(s, lang) for s in P.STATES},
                     "baku": baku,
                     "places": {k: v[1][lang] for k, v in PLACES.items()},
                     "bound_date": P.date_l(P.BOUND.get("date") or "", lang),
                     "rivers": {k: v[lang] for k, v in RIVER_NAMES.items()}}
    return out


def path(geom, nd=2) -> str:
    """SVG path data for a (Multi)Polygon or (Multi)LineString in km."""
    out = []
    def ring(coords, close):
        pts = [(round(x, nd), round(y, nd)) for x, y in coords]
        if not pts:
            return
        s = "M" + " L".join(f"{x:g} {y:g}" for x, y in pts)
        out.append(s + ("Z" if close else ""))
    if geom.is_empty:
        return ""
    t = geom.geom_type
    if t == "Polygon":
        ring(geom.exterior.coords[:-1], True)
        for r in geom.interiors:
            ring(r.coords[:-1], True)
    elif t in ("MultiPolygon", "GeometryCollection", "MultiLineString"):
        for g in geom.geoms:
            out.append(path(g, nd))
    elif t == "LineString":
        ring(geom.coords, False)
    return "".join(out)


def path_rel(geom, nd=1) -> str:
    """Compact SVG path data for a web page: relative moves ("M12.3 4.5l1.2-3 .4 2z"), rounded to nd decimals."""
    out = []
    def fmt(v):
        s = f"{v:.{nd}f}".rstrip("0").rstrip(".")
        s = "0" if s in ("-0", "") else s
        return s.replace("0.", ".", 1) if s.startswith("0.") else s.replace("-0.", "-.", 1)
    def ring(coords, close):
        pts = [(round(x, nd), round(y, nd)) for x, y in coords]
        keep = [pts[0]] + [p for i, p in enumerate(pts[1:], 1) if p != pts[i - 1]]
        if len(keep) < (3 if close else 2):
            return
        s = f"M{fmt(keep[0][0])} {fmt(keep[0][1])}l"
        prev = keep[0]
        for x, y in keep[1:]:
            dx, dy = fmt(x - prev[0]), fmt(y - prev[1])
            s += ("" if s.endswith("l") else " ") + dx + ("" if dy.startswith("-") else " ") + dy
            prev = (x, y)
        out.append(s + ("z" if close else ""))
    if geom.is_empty:
        return ""
    t = geom.geom_type
    if t == "Polygon":
        ring(geom.exterior.coords[:-1], True)
        for r in geom.interiors:
            ring(r.coords[:-1], True)
    elif t in ("MultiPolygon", "GeometryCollection", "MultiLineString"):
        for g in geom.geoms:
            out.append(path_rel(g, nd))
    elif t == "LineString":
        ring(geom.coords, False)
    return "".join(out)


def anchor(geom):
    """Pole of inaccessibility of the largest part, plus the radius of the biggest circle inside it (km)."""
    part = max(geom.geoms, key=lambda g: g.area) if geom.geom_type == "MultiPolygon" else geom
    p = polylabel(part, tolerance=0.05)
    return [round(p.x, 2), round(p.y, 2)], round(part.exterior.distance(p) if part.contains(p) else 0.0, 2)


def no_slivers(geom, min_hole=1.0):
    """Drop the hairline holes a union of neighbouring polygons leaves along shared borders (< min_hole km²);
    real holes and every separate part (islands, exclaves) stay."""
    from shapely.geometry import MultiPolygon, Polygon
    parts = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
    out = [Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area >= min_hole]) for p in parts]
    return MultiPolygon(out) if len(out) > 1 else out[0]


def bbox(geom):
    x0, y0, x1, y1 = geom.bounds
    return [round(x0, 2), round(y0, 2), round(x1, 2), round(y1, 2)]


def palette(regions, adjacency, seed=7):
    """One pastel colour per economic region; hues spread so that neighbouring regions differ as much as possible."""
    n = len(regions)
    hues = [i / n for i in range(n)]

    def colour(h, i):  # pastel in HLS; every other hue a step darker, so close hues still differ
        r, g, b = colorsys.hls_to_rgb(h, 0.83 if i % 2 else 0.88, 0.58)
        return "#{:02X}{:02X}{:02X}".format(round(r * 255), round(g * 255), round(b * 255))

    def hd(a, b):
        d = abs(a - b) % 1.0
        return min(d, 1.0 - d)

    def score(order):
        return min(hd(hues[order[i]], hues[order[j]]) for i, j in adjacency) * 100 + \
            sum(hd(hues[order[i]], hues[order[j]]) for i, j in adjacency) / len(adjacency)

    rnd = random.Random(seed)
    best = list(range(n))
    best_s = score(best)
    cur, cur_s = best[:], best_s
    for step in range(60000):
        a, b = rnd.randrange(n), rnd.randrange(n)
        cur[a], cur[b] = cur[b], cur[a]
        s = score(cur)
        temp = 0.5 * (1 - step / 60000) + 1e-3
        if s >= cur_s or rnd.random() < math.exp((s - cur_s) / temp):
            cur_s = s
            if s > best_s:
                best, best_s = cur[:], s
        else:
            cur[a], cur[b] = cur[b], cur[a]
    return {regions[i]: colour(hues[best[i]], best[i]) for i in range(n)}


def touching(geoms):
    return [(i, j) for i in range(len(geoms)) for j in range(i + 1, len(geoms)) if geoms[i].buffer(0.3).intersects(geoms[j])]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    feats = json.loads((RAW / "official" / "units_official.geojson").read_text(encoding="utf-8"))["features"]
    raw = [km(shape(f["geometry"]).buffer(0)) for f in feats]
    props = [f["properties"] for f in feats]
    anchors = [anchor(g) for g in raw]
    coarse = shapely.coverage_simplify(raw, 0.35)   # national maps (~1 px at print width)
    fine = shapely.coverage_simplify(raw, 0.06)     # zoomed maps
    screen = shapely.coverage_simplify(raw, 1.5)    # the earthquake page's inline map (about a pixel on a laptop screen)
    units = []
    for p, g, gc, gf, gq, (pt, r) in zip(props, raw, coarse, fine, screen, anchors):
        units.append({"code": p["code"], "name": p["name"], "kind": p["kind"], "region": p["region"],
                      "area": round(g.area, 1), "label": pt, "r": r, "bbox": bbox(g),
                      "d": path(gc), "df": path(gf, 3), "dq": path_rel(gq)})
    # economic regions: union of their members (from the simplified coverage, so the borders line up)
    regions = sorted({u["region"] for u in units})
    reg_geoms = {fips: no_slivers(unary_union([gc for p, gc in zip(props, coarse) if p["region"] == fips])) for fips in regions}
    reg_raw = {fips: unary_union([g for p, g in zip(props, raw) if p["region"] == fips]) for fips in regions}
    colours = palette(regions, touching([reg_raw[f] for f in regions]))
    # Naxçıvan's 8 units get a colour each on its own map
    nx = [i for i, p in enumerate(props) if p["region"] == "02"]
    nx_col = palette([props[i]["code"] for i in nx], touching([raw[i] for i in nx]), seed=3)
    for u in units:
        if u["code"] in nx_col:
            u["colour"] = nx_col[u["code"]]
    region_out = []
    for fips in regions:
        pt, r = anchor(reg_raw[fips])
        region_out.append({"fips": fips, "colour": colours[fips], "label": pt, "r": r, "bbox": bbox(reg_raw[fips]),
                           "d": path(reg_geoms[fips])})
    country = no_slivers(unary_union(raw))
    outline = {"d": path(no_slivers(shapely.coverage_simplify([country], 0.35)[0])), "bbox": bbox(country),
               "df": path(no_slivers(unary_union(fine)), 3), "dq": path_rel(no_slivers(unary_union(screen)))}

    # Bakı's 12 city districts
    bfe = json.loads((RAW / "official" / "baku_districts_official.geojson").read_text(encoding="utf-8"))["features"]
    braw = [km(shape(f["geometry"]).buffer(0)) for f in bfe]
    bsim = shapely.coverage_simplify(braw, 0.03)
    bcol = palette([f["properties"]["name"] for f in bfe], touching(braw), seed=5)
    baku = []
    for f, g, gs in zip(bfe, braw, bsim):
        pt, r = anchor(g)
        main_part = max(g.geoms, key=lambda q: q.area) if g.geom_type == "MultiPolygon" else g  # islands far out set no view
        baku.append({"name": f["properties"]["name"], "area": round(g.area, 1), "label": pt, "r": r, "bbox": bbox(main_part),
                     "colour": bcol[f["properties"]["name"]], "d": path(gs, 3)})

    # Natural Earth: neighbouring countries (Azerbaijan itself comes from the official file), lakes, rivers
    ne = json.loads((RAW / "ne" / "ne_10m_admin_0_countries.geojson").read_text(encoding="utf-8"))["features"]
    countries = []
    for f in ne:
        iso = f["properties"].get("ADM0_A3") or f["properties"].get("ISO_A3")
        if iso not in NEIGHBOURS:
            continue
        g = shape(f["geometry"]).buffer(0).intersection(CLIP)
        if g.is_empty:
            continue
        g = km(g).difference(country.buffer(0.02))  # the official outline wins where the two sources disagree
        countries.append({"id": NEIGHBOURS[iso], "d": path(g.simplify(0.3, preserve_topology=True)), "bbox": bbox(g),
                          "dq": path_rel(g.simplify(1.2, preserve_topology=True))})
    lakes = []
    for f in json.loads((RAW / "ne" / "ne_10m_lakes.geojson").read_text(encoding="utf-8"))["features"]:
        g = shape(f["geometry"]).buffer(0)
        if not g.intersects(CLIP):
            continue
        g = km(g.intersection(CLIP)).simplify(0.15, preserve_topology=True)
        if g.area < 3:  # km²
            continue
        lakes.append({"name": f["properties"].get("name") or "", "area": round(g.area, 1), "d": path(g),
                      "dq": path_rel(g.simplify(0.8, preserve_topology=True))})
    rivers = []
    for f in json.loads((RAW / "ne" / "ne_10m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))["features"]:
        g = shape(f["geometry"])
        if not g.intersects(CLIP) or f["properties"].get("featurecla") != "River":
            continue
        g = km(g.intersection(CLIP)).simplify(0.2)
        if g.length < 15:
            continue
        nm = f["properties"].get("name") or ""
        rivers.append({"name": RIVERS.get(nm, ""), "ne": nm, "rank": f["properties"].get("scalerank"), "d": path(g)})
    pts = json.loads((RAW / "etsn" / "azrbaycann_hrlri_v_inzibati_razi_vahidlri.geojson").read_text(encoding="utf-8"))["features"]
    towns = [{"code": QUAKE_TOWNS[f["properties"]["NAME_AZ"]], "xy": km_pt(*f["geometry"]["coordinates"][:2])}
             for f in pts if f["properties"].get("TYPE_AZ") == "şəhər" and f["properties"].get("NAME_AZ") in QUAKE_TOWNS]
    assert len(towns) == len(QUAKE_TOWNS), "a town of the earthquake map is missing from ETSN's points"
    geo = {"projection": "Albers equal-area, lat_1 39, lat_2 41.3, lat_0 40.15, lon_0 47.7; km, y down",
           "units": units, "regions": region_out, "outline": outline, "baku": baku,
           "countries": countries, "lakes": lakes, "rivers": rivers, "towns": towns,
           "places": {k: [km_pt(*p) for p in v[0]] for k, v in PLACES.items()}, "names": names()}
    (OUT / "geo.json").write_text(json.dumps(geo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size = (OUT / "geo.json").stat().st_size / 1024
    print(f"maps_prep: {len(units)} units, {len(region_out)} regions, {len(baku)} Bakı districts, {len(countries)} countries, "
          f"{len(lakes)} lakes, {len(rivers)} rivers; geo.json {size:.0f} KB")
    print("colours:", colours)


def post(web: Path):
    """After maps.mjs: PNGs to 256 colours (flat map colours, a third of the size) and 1200 px JPEG previews."""
    from PIL import Image
    n, before, after = 0, 0, 0
    for png in sorted((web / "maps").glob("*/*.png")):
        jpg = png.with_suffix(".jpg")
        if Image.open(png).mode == "P" and jpg.exists() and jpg.stat().st_mtime >= png.stat().st_mtime:
            continue  # done on an earlier run
        before += png.stat().st_size
        im = Image.open(png).convert("RGB")
        im.convert("P", palette=Image.Palette.ADAPTIVE, colors=256).save(png, optimize=True)
        im.resize((1200, round(1200 * im.height / im.width)), Image.Resampling.LANCZOS).save(
            png.with_suffix(".jpg"), quality=84, optimize=True, progressive=True)
        after += png.stat().st_size
        n += 1
    print(f"maps_prep --post: {n} PNG {before / 1e6:.1f} → {after / 1e6:.1f} MB, {n} JPEG previews")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--post"]:
        post(Path(sys.argv[2] if len(sys.argv) > 2 else ROOT / "web").resolve())
    else:
        main()
