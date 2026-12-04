"""CenPo — take in official administrative boundaries (SHP, zipped SHP or GeoJSON) and check them.

usage: python3 -I ingest_official.py <input> <data_raw dir> [options]

  <input>         .geojson / .json, .shp (with its .dbf, .prj, .cpg beside it), or a .zip holding one of those
  <data_raw dir>  the pipeline's data_raw (reads dsk/dsk_units.json and geonames/package/cities.json)

options:
  --out DIR           where to write (default: <data_raw>/official)
  --name-field F      attribute with the unit name (default: the field whose values match the most unit names)
  --code-field F      attribute with an ISO 3166-2:AZ code such as AZ-AGM (default: detected; optional)
  --crs CRS           CRS of the input when the file does not say, e.g. EPSG:32639 (default: from .prj or the
                      GeoJSON "crs" member; with neither, WGS 84 if the coordinates look like degrees)
  --encoding E        DBF text encoding (default: the .cpg file, else UTF-8, else cp1254)
  --publisher, --title, --date, --license
                      source metadata kept with the output (build_rest.py shows it under Mənbələr)

writes (in --out):
  units_official.geojson           75 units in WGS 84: code, name, kind, region, geodesic area, DSK area
  baku_districts_official.geojson  Bakı's 12 districts, when the input has them as separate features
  check_report.md, check_report.json   every check as PASS / WARN / FAIL
exit code 1 when any check FAILs (the files are still written, so the report can be read).

checks:
  1  coverage   each of DSK's 75 units (Ağdərə included) is found; unmatched features are listed
  2  geometry   polygons only; invalid ones are repaired and flagged
  3  location   everything lies in Azerbaijan after reprojection (a wrong CRS or swapped axes shows here)
  4  area       geodesic area vs DSK table 2.4, which rounds to 10 km²:
                PASS within max(3 %, 6 km²), WARN within max(10 %, 15 km²), else FAIL
  5  centre     the unit's administrative centre (GeoNames) lies inside it, 1 km tolerance; FAIL when it lies
                inside another unit (names swapped), WARN when it lies outside every unit
  6  topology   overlaps between units (WARN > 0.05 km², FAIL > 1 km²); holes in the national outline (WARN:
                lakes and reservoirs can be holes)
  7  totals     the country's area vs DSK (PASS within 1 %, WARN within 3 %); each economic region (WARN only)
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path

import shapefile  # pyshp
from pyproj import CRS, Geod, Transformer
import shapely
from shapely import is_valid_reason, make_valid
from shapely.geometry import GeometryCollection, MultiPolygon, Point, Polygon, mapping, shape
from shapely.ops import unary_union
from shapely.strtree import STRtree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from units import CENTER_PIN, REGIONS, UNITS  # noqa: E402

AGDERE = ("CP-AGD", "Ağdərə", "rayon", "06")  # re-established in 2023; DSK reports it, Natural Earth does not have it
ALL = [(u[0], u[1], u[2], u[3]) for u in UNITS] + [AGDERE]
BY_CODE = {u[0]: u for u in ALL}
CENTRE_NAME = {u[0]: u[5] for u in UNITS}  # GeoNames name of the administrative centre (none for Ağdərə)
# Units whose DSK figure covers a city and its rayon together: the city may come as its own feature and is merged.
CITY_IN_RAYON = {"AZ-LAN", "AZ-SAK", "AZ-YEV", "AZ-SUS"}
# Districts of a city unit: merged into the unit (Bakı's are also kept as their own layer).
SUBUNITS = {
    "AZ-BA": ["Binəqədi", "Xətai", "Xəzər", "Qaradağ", "Nərimanov", "Nəsimi", "Nizami", "Pirallahı", "Sabunçu",
              "Səbail", "Suraxanı", "Yasamal"],
    "AZ-GA": ["Kəpəz", "Nizami"],
}
SUBUNIT_RADIUS_KM = 45  # a district must lie this close to its city's centre (Nizami is in Bakı and in Gəncə)
CENTRE_SWAP_KM = 3      # a centre this far inside another unit means the names are swapped, not a border detail
# Former names that official files may still carry.
FORMER = {
    "AZ-GYG": ["Xanlar"], "AZ-SBN": ["Dəvəçi"], "AZ-SR": ["Əli Bayramlı"], "AZ-XA": ["Stepanakert"],
    "AZ-HAC": ["Qazıməmməd"], "AZ-GOR": ["Qasım İsmayılov"], "CP-AGD": ["Mardakert", "Martakert"],
}
AZ_BBOX = (44.5, 38.2, 51.3, 42.0)  # lon/lat, Azerbaijan with its Caspian islands and a margin
EQUAL_AREA = "+proj=aea +lat_1=39 +lat_2=41.3 +lat_0=40.15 +lon_0=47.7 +ellps=WGS84 +units=km +no_defs"
GEOD = Geod(ellps="WGS84")
PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"
RANK = {INFO: 0, PASS: 1, WARN: 2, FAIL: 3}


# --- names ----------------------------------------------------------------------------------------------------------
_FOLD = str.maketrans({"ə": "e", "ǝ": "e", "ä": "e", "ı": "i", "ö": "o", "ü": "u", "ş": "s", "ç": "c", "ğ": "g",
                       "â": "a", "é": "e"})
KIND_CITY = {"seheri", "seher", "city", "municipality", "s", "sh", "seh"}
KIND_RAYON = {"rayonu", "rayon", "r", "rn", "district", "raion"}
HIGHER = {"muxtar", "respublikasi", "respublika", "republic", "autonomous", "iqtisadi", "economic"}
NOISE = {"total", "the", "of", "cemi", "uzre", "inzibati", "erazi", "vahidi"}


def fold(s) -> str:
    """Lower-case ASCII skeleton of an Azerbaijani (or English) name: 'Ağcabədi rayonu' → 'agcabedi rayonu'."""
    s = unicodedata.normalize("NFC", str(s or "")).replace("İ", "i").replace("I", "i").lower().translate(_FOLD)
    s = "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def parse_name(s):
    """→ (core key, kind marker 'şəhər' | 'rayon' | None, names a higher level such as an autonomous republic)."""
    toks = fold(s).split()
    kind = "şəhər" if any(t in KIND_CITY for t in toks) else "rayon" if any(t in KIND_RAYON for t in toks) else None
    core = " ".join(t for t in toks if t not in KIND_CITY | KIND_RAYON | NOISE)
    return core, kind, any(t in HIGHER for t in toks)


def skeleton(core: str) -> str:
    """Spelling-tolerant key so English transliterations meet Azerbaijani spellings (Shaki ~ Şəki, Gabala ~ Qəbələ)."""
    s = core.replace(" ", "")
    for a, b in (("kh", "x"), ("gh", "g"), ("sh", "s"), ("ch", "c"), ("zh", "j"), ("j", "c"), ("q", "g"), ("w", "v"),
                 ("a", "e"), ("y", "i")):
        s = s.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", s)


class NameIndex:
    def __init__(self, dsk):
        self.exact, self.loose = {}, {}
        for code, nm, kind, reg in ALL:
            names = [nm, dsk["units"].get(code, {}).get("name_en") or "", *FORMER.get(code, [])]
            for u in UNITS:
                if u[0] == code:
                    names += [s for s, _t in u[4] if not s.startswith("@")]  # Natural Earth spellings
            for n in names:
                core, _k, _h = parse_name(n)
                if core:
                    self.exact.setdefault(core, set()).add(code)
                    self.loose.setdefault(skeleton(core), set()).add(code)
        self.sub = {}
        for parent, names in SUBUNITS.items():
            extra = [d.get("name_en", "") for d in (dsk.get("baku_districts") or [])] if parent == "AZ-BA" else []
            for n in names + extra:
                core, _k, _h = parse_name(n)
                if core:
                    self.sub.setdefault(core, set()).add(parent)
        for d in (self.exact, self.loose):  # a key that names two units is no key
            for k in [k for k, v in d.items() if len(v) > 1]:
                del d[k]

    def unit(self, name):
        """→ (code, how) or (None, reason)."""
        core, _kind, higher = parse_name(name)
        if not core:
            return None, "ad boşdur"
        if higher:
            return None, "üst səviyyə"
        if core in self.exact:
            return next(iter(self.exact[core])), "ad"
        sk = skeleton(core)
        if sk in self.loose:
            return next(iter(self.loose[sk])), "yazılışa yaxın ad"
        return None, "tanınmadı"

    def district_parents(self, name):
        core, _k, _h = parse_name(name)
        return self.sub.get(core, set())

    def matches(self, name) -> bool:
        code, _ = self.unit(name)
        return bool(code) or bool(self.district_parents(name)) or parse_name(name)[2]


# --- reading --------------------------------------------------------------------------------------------------------
CODE_RE = re.compile(r"^(AZ-[A-Z]{2,3}|CP-AGD)$")


def read_input(path: Path, crs_arg, enc_arg, workdir: Path):
    """→ (records [{props, geom}], source CRS or None, CRS origin text, encoding used)."""
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            z.extractall(workdir)  # zipfile drops absolute paths and '..' parts
        cands = [p for p in workdir.rglob("*") if p.suffix.lower() in (".shp", ".geojson", ".json")]
        if len(cands) != 1:
            sys.exit(f"zip faylında bir .shp və ya .geojson olmalıdır, tapıldı: {[p.name for p in cands]}")
        path = cands[0]
    if path.suffix.lower() in (".geojson", ".json"):
        gj = json.load(open(path, encoding="utf-8"))
        feats = gj["features"] if gj.get("type") == "FeatureCollection" else [gj]
        recs = [{"props": f.get("properties") or {}, "geom": shape(f["geometry"]) if f.get("geometry") else None} for f in feats]
        name = ((gj.get("crs") or {}).get("properties") or {}).get("name")
        if name:  # the old GeoJSON 2008 "crs" member, e.g. urn:ogc:def:crs:EPSG::32639
            return recs, CRS.from_user_input(name), "GeoJSON crs", "utf-8"
        if crs_arg:
            return recs, CRS.from_user_input(crs_arg), "--crs", "utf-8"
        return recs, CRS.from_epsg(4326), "GeoJSON (RFC 7946)", "utf-8"  # the standard says WGS 84 when none is given
    if path.suffix.lower() != ".shp":
        sys.exit(f"tanınmayan fayl növü: {path.name}")
    enc = enc_arg
    cpg = path.with_suffix(".cpg")
    if not enc and cpg.exists():
        raw = cpg.read_text(errors="ignore").strip().upper().replace("ANSI ", "")
        enc = {"UTF-8": "utf-8", "UTF8": "utf-8"}.get(raw, f"cp{raw}" if raw.isdigit() else raw.lower())
    recs = None
    for e in ([enc] if enc else ["utf-8", "cp1254"]):
        try:
            with shapefile.Reader(str(path), encoding=e, encodingErrors="strict") as sf:
                fields = [f[0] for f in sf.fields[1:]]
                recs = [{"props": dict(zip(fields, sr.record)),
                         "geom": shape(sr.shape.__geo_interface__) if sr.shape.shapeType != shapefile.NULL else None}
                        for sr in sf.iterShapeRecords()]
            enc = e
            break
        except UnicodeDecodeError:
            continue
    if recs is None:
        sys.exit("DBF mətnini oxumaq olmadı: --encoding verin (məs. cp1254)")
    prj = path.with_suffix(".prj")
    if prj.exists():
        return recs, CRS.from_user_input(prj.read_text(errors="ignore")), ".prj", enc
    return recs, CRS.from_user_input(crs_arg) if crs_arg else None, "--crs" if crs_arg else None, enc


def pick_fields(recs, idx: NameIndex, name_field, code_field):
    fields = sorted({k for r in recs for k in r["props"]})
    if code_field is None:
        for f in fields:
            vals = [str(r["props"].get(f) or "").strip().upper() for r in recs]
            if sum(1 for v in vals if CODE_RE.match(v)) >= 0.5 * len(recs):
                code_field = f
                break
    if name_field is None:
        best, score = None, 0
        for f in fields:
            vals = [r["props"].get(f) for r in recs]
            if not any(isinstance(v, str) and v.strip() for v in vals):
                continue
            s = sum(1 for v in vals if isinstance(v, str) and idx.matches(v))
            if s > score:
                best, score = f, s
        if best is None or score < 0.3 * len(recs):
            samples = {f: [str(r["props"].get(f))[:30] for r in recs[:3]] for f in fields}
            sys.exit(f"ad sahəsi tapılmadı, --name-field verin. Sahələr və nümunələr: {samples}")
        name_field = best
    return name_field, code_field


# --- geometry helpers -----------------------------------------------------------------------------------------------
def polygonal(g):
    """Keep only the polygon parts of a geometry (make_valid can return lines and points too)."""
    if g is None or g.is_empty:
        return None
    if isinstance(g, (Polygon, MultiPolygon)):
        return g
    if isinstance(g, GeometryCollection):
        parts = [p for p in g.geoms if isinstance(p, (Polygon, MultiPolygon))]
        return unary_union(parts) if parts else None
    return None


def reproject(tr: Transformer, g):
    return shapely.transform(g, tr.transform, interleaved=False)


def km2_geodesic(g) -> float:
    return abs(GEOD.geometry_area_perimeter(g)[0]) / 1e6


def area_status(a, ref):
    d = a - ref
    if abs(d) <= max(0.03 * ref, 6):
        return PASS, d
    if abs(d) <= max(0.10 * ref, 15):
        return WARN, d
    return FAIL, d


def gn_centres(raw: Path):
    gn = json.load(open(raw / "geonames" / "package" / "cities.json", encoding="utf-8"))
    az = [c for c in gn if c.get("country") == "AZ"]
    out = {}
    for code, name in CENTRE_NAME.items():
        hits = [c for c in az if c["name"] == name]
        if name in CENTER_PIN:
            la, lo = CENTER_PIN[name]
            hits = [c for c in hits if abs(float(c["lat"]) - la) < 1e-3 and abs(float(c["lng"]) - lo) < 1e-3]
        if len(hits) == 1:
            out[code] = (float(hits[0]["lng"]), float(hits[0]["lat"]))
    return out


def round_coords(o, nd=6):
    if isinstance(o, float):
        return round(o, nd)
    if isinstance(o, (list, tuple)):
        return [round_coords(v, nd) for v in o]
    if isinstance(o, dict):
        return {k: round_coords(v, nd) for k, v in o.items()}
    return o


def fmt_num(v, nd=0):
    s = f"{abs(v):,.{nd}f}".replace(",", " ").replace(".", ",")
    return ("−" if v < 0 else "") + s


def fmt_pct(v):
    return ("+" if v > 0 else "−" if v < 0 else "±") + fmt_num(abs(v), 1) + "%"


# --- main -----------------------------------------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input", type=Path)
    ap.add_argument("raw", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--name-field")
    ap.add_argument("--code-field")
    ap.add_argument("--crs")
    ap.add_argument("--encoding")
    ap.add_argument("--publisher", default="Azərbaycan Respublikasının İqtisadiyyat Nazirliyi")
    ap.add_argument("--title", default="İnzibati-ərazi vahidlərinin sərhədləri")
    ap.add_argument("--date", default=None, help="the data's own date (as the provider states it)")
    ap.add_argument("--license", default=None, help="terms of use as agreed with the provider")
    ap.add_argument("--url", default=None, help="the provider's page for the file")
    ap.add_argument("--agency", action="store_true",
                    help="the file comes from the state mapping agency: its areas differing from DSK's table is a "
                         "difference between two official sources, reported as WARN, not a FAIL that blocks the map")
    a = ap.parse_args(argv)
    out = a.out or (a.raw / "official")
    out.mkdir(parents=True, exist_ok=True)
    dsk = json.load(open(a.raw / "dsk" / "dsk_units.json", encoding="utf-8"))
    idx = NameIndex(dsk)
    checks = []  # (section, subject, status, text)

    def check(section, subject, status, text):
        checks.append({"section": section, "subject": subject, "status": status, "text": text})

    with tempfile.TemporaryDirectory() as tmp:
        recs, src_crs, crs_origin, enc = read_input(a.input, a.crs, a.encoding, Path(tmp))
    sha = hashlib.sha256(a.input.read_bytes()).hexdigest()
    name_field, code_field = pick_fields(recs, idx, a.name_field, a.code_field)
    print(f"{len(recs)} obyekt · ad sahəsi {name_field!r} · kod sahəsi {code_field!r} · kodlaşdırma {enc}")

    # CRS → WGS 84 (lon, lat)
    geoms = [r["geom"] for r in recs]
    bounds = unary_union([g for g in geoms if g is not None]).bounds
    if src_crs is None:
        looks_deg = -180 <= bounds[0] <= 180 and -90 <= bounds[1] <= 90 and bounds[2] <= 180 and bounds[3] <= 90
        if not looks_deg:
            sys.exit(f"faylda CRS yoxdur və koordinatlar dərəcə deyil (sərhədlər {bounds}): --crs verin, məs. EPSG:32639")
        src_crs, crs_origin = CRS.from_epsg(4326), "fərz: WGS 84"
        check("CRS", "Koordinat sistemi", WARN, "Faylda CRS göstərilməyib; koordinatlar dərəcəyə oxşadığı üçün WGS 84 qəbul edildi.")
    crs_label = src_crs.to_string() if src_crs.to_epsg() is None else f"EPSG:{src_crs.to_epsg()}"
    if src_crs.to_epsg() != 4326 or crs_origin != "fərz: WGS 84":
        tr = Transformer.from_crs(src_crs, CRS.from_epsg(4326), always_xy=True)
        geoms = [reproject(tr, g) if g is not None else None for g in geoms]
    check("CRS", "Koordinat sistemi", INFO, f"{crs_label} ({crs_origin}) → WGS 84")

    # match features to units
    centres = gn_centres(a.raw)
    parts = {}        # code → [(geom, label, role)]
    districts = []    # (parent, district name, geom)
    unmatched, skipped = [], []
    for r, g in zip(recs, geoms):
        name = str(r["props"].get(name_field) or "").strip()
        label = name or f"#{len(unmatched) + len(skipped)}"
        if g is None or g.is_empty:
            check("Həndəsə", label, WARN, "Həndəsəsi boşdur, istifadə edilmədi.")
            continue
        if not isinstance(g, (Polygon, MultiPolygon)):
            check("Həndəsə", label, WARN, f"{g.geom_type}: poliqon deyil, istifadə edilmədi.")
            continue
        code, how = None, None
        if code_field:
            v = str(r["props"].get(code_field) or "").strip().upper()
            if v in BY_CODE:
                code, how = v, "kod"
        if code is None:
            code, how = idx.unit(name)
        if code is None and how != "üst səviyyə":
            parents = idx.district_parents(name)
            if len(parents) == 1:  # the name is a district of one city only (Qaradağ reaches 60 km from Bakı's centre)
                pick = next(iter(parents))
            else:                  # Nizami is in Bakı and in Gəncə: the city whose centre is near decides
                rp = g.representative_point()
                near = [p for p in parents if p in centres and
                        GEOD.inv(centres[p][0], centres[p][1], rp.x, rp.y)[2] / 1000 <= SUBUNIT_RADIUS_KM]
                pick = near[0] if len(near) == 1 else None
            if pick:
                districts.append((pick, name, g))
                parts.setdefault(pick, []).append((g, name, "district"))
                continue
        if code is None:
            (skipped if how == "üst səviyyə" else unmatched).append(label)
            continue
        role = "part" if code in CITY_IN_RAYON and parse_name(name)[1] == "şəhər" else "unit"
        parts.setdefault(code, []).append((g, label, role))
        if how == "yazılışa yaxın ad":
            check("Uyğunluq", label, INFO, f"Yazılışa görə {BY_CODE[code][1]} ({code}) ilə eyniləşdirildi.")

    # location: the matched units must sit in Azerbaijan (a wrong CRS or swapped axes shows here)
    def box_of(gs):
        return unary_union(gs).bounds if gs else None

    matched_g = [g for lst in parts.values() for g, _l, _r in lst]
    all_g = [g for g in geoms if g is not None]
    b = box_of(matched_g) or box_of(all_g) or (0, 0, 0, 0)
    in_box = AZ_BBOX[0] <= b[0] and b[2] <= AZ_BBOX[2] and AZ_BBOX[1] <= b[1] and b[3] <= AZ_BBOX[3]
    swapped = AZ_BBOX[1] <= b[0] and b[2] <= AZ_BBOX[3] and AZ_BBOX[0] <= b[1] and b[3] <= AZ_BBOX[2]
    if matched_g and in_box:
        check("Yer", "Ərazi", PASS, f"Vahidlər Azərbaycanın hüdudlarındadır ({fmt_num(b[0], 2)}–{fmt_num(b[2], 2)}° şərq, {fmt_num(b[1], 2)}–{fmt_num(b[3], 2)}° şimal).")
        ba = box_of(all_g)
        if ba and not (AZ_BBOX[0] <= ba[0] and ba[2] <= AZ_BBOX[2] and AZ_BBOX[1] <= ba[1] and ba[3] <= AZ_BBOX[3]):
            check("Yer", "Tanınmayan obyektlər", INFO, "Tanınmayan obyektlərin bir hissəsi Azərbaycandan kənardadır.")
    else:
        hint = " x və y yerləri dəyişib (en və uzunluq)." if swapped else " CRS səhv ola bilər."
        check("Yer", "Ərazi", FAIL, f"Obyektlər Azərbaycandan kənara çıxır ({fmt_num(b[0], 2)}; {fmt_num(b[1], 2)} – {fmt_num(b[2], 2)}; {fmt_num(b[3], 2)}).{hint}")

    # coverage
    missing = [u for u in ALL if u[0] not in parts]
    for code, nm, kind, reg in missing:
        check("Əhatə", f"{nm} ({code})", FAIL, "Faylda tapılmadı.")
    found = len(ALL) - len(missing)
    check("Əhatə", "Vahidlər", PASS if not missing else FAIL, f"{found} / {len(ALL)} vahid tapıldı.")
    if unmatched:
        check("Əhatə", "Tanınmayan obyektlər", WARN, f"{len(unmatched)}: " + ", ".join(unmatched[:20]) + (" …" if len(unmatched) > 20 else ""))
    if skipped:
        check("Əhatə", "Üst səviyyəli obyektlər", INFO, "İstifadə edilmədi: " + ", ".join(skipped[:10]))

    # merge parts, repair geometry
    unit_geom = {}
    for code, lst in parts.items():
        roles = [p[2] for p in lst]
        if roles.count("unit") > 1:
            check("Uyğunluq", f"{BY_CODE[code][1]} ({code})", WARN,
                  f"{roles.count('unit')} obyekt eyni vahidə düşdü və birləşdirildi: " + ", ".join(p[1] for p in lst))
        elif len(lst) > 1:
            what = "rayonları" if "district" in roles else "şəhəri və rayonu"
            check("Uyğunluq", f"{BY_CODE[code][1]} ({code})", INFO, f"{len(lst)} hissə birləşdirildi ({what}).")
        fixed = []
        for g, label, _role in lst:
            if not g.is_valid:
                reason = is_valid_reason(g)
                g = polygonal(make_valid(g))
                check("Həndəsə", label, WARN, f"Etibarsız poliqon düzəldildi: {reason}.")
            if g is not None:
                fixed.append(g)
        if fixed:
            unit_geom[code] = unary_union(fixed)

    # per-unit checks: area and centre
    rows = []
    to_ea = Transformer.from_crs(CRS.from_epsg(4326), CRS.from_proj4(EQUAL_AREA), always_xy=True)
    ea = {c: reproject(to_ea, g) for c, g in unit_geom.items()}
    for code, nm, kind, reg in ALL:
        if code not in unit_geom:
            continue
        g = unit_geom[code]
        a_geo = km2_geodesic(g)
        a_dsk = (dsk["units"].get(code) or {}).get("area_km2")
        st, d = area_status(a_geo, a_dsk) if a_dsk else (INFO, 0.0)
        area_note = None
        if a.agency and st == FAIL:
            st, area_note = WARN, "iki rəsmi mənbə arasında fərq"
        c_st, c_txt = INFO, "GeoNames-də mərkəz yoxdur"
        if code in centres:
            lo, la = centres[code]
            if g.contains(Point(lo, la)):
                c_st, c_txt = PASS, "içində"
            else:
                pe = reproject(to_ea, Point(lo, la))
                dist = ea[code].distance(pe)
                if dist <= 1.0:
                    c_st, c_txt = PASS, f"sərhəddə ({fmt_num(dist, 1)} km)"
                else:
                    other = [o for o, og in unit_geom.items() if o != code and og.contains(Point(lo, la))]
                    where = f"{BY_CODE[other[0]][1]} vahidinin içində, " if other else ""
                    # deep inside a neighbour: the names are likely swapped; near the edge: a border or point error
                    c_st = FAIL if other and dist > CENTRE_SWAP_KM else WARN
                    c_txt = f"{where}öz vahidindən {fmt_num(dist, 1)} km aralı" + (": adlar qarışıb?" if c_st == FAIL else "")
        rows.append({"code": code, "name": nm, "kind": kind, "region": reg, "area_km2": round(a_geo, 1),
                     "area_km2_dsk": a_dsk, "diff_km2": round(d, 1), "diff_pct": round(100 * d / a_dsk, 1) if a_dsk else None,
                     "area_status": st, "area_note": area_note, "centre_status": c_st, "centre": c_txt,
                     "status": max((st, c_st), key=RANK.get)})

    # topology: overlaps and holes (equal-area km)
    codes = list(ea)
    tree = STRtree([ea[c] for c in codes])
    worst = []
    for i, c in enumerate(codes):
        for j in tree.query(ea[c], predicate="intersects"):
            if j <= i:
                continue
            ov = ea[c].intersection(ea[codes[j]]).area
            if ov > 0.05:
                worst.append((ov, c, codes[j]))
    worst.sort(reverse=True)
    if not worst:
        check("Topologiya", "Üst-üstə düşmə", PASS, "Vahidlər bir-birinin üstünə düşmür.")
    for ov, c1, c2 in worst[:25]:
        check("Topologiya", f"{BY_CODE[c1][1]} / {BY_CODE[c2][1]}", FAIL if ov > 1 else WARN,
              f"{fmt_num(ov, 2)} km² üst-üstə düşür.")
    nat = unary_union(list(ea.values())) if ea else Polygon()
    holes = sorted((Polygon(r).area for p in getattr(nat, "geoms", [nat]) for r in p.interiors), reverse=True)
    holes = [h for h in holes if h > 0.5]
    if holes:
        check("Topologiya", "Boşluqlar", WARN, f"Ölkə konturunda {len(holes)} boşluq, cəmi {fmt_num(sum(holes), 1)} km² "
              f"(ən böyüyü {fmt_num(holes[0], 1)} km²). Göl və su anbarları boşluq kimi verilə bilər; yoxlayın.")
    else:
        check("Topologiya", "Boşluqlar", PASS, "Ölkə konturunun içində boşluq yoxdur.")

    # totals
    tot = sum(r["area_km2"] for r in rows)
    ref = dsk["nation"]["area_km2"]
    dpct = 100 * (tot - ref) / ref
    tot_st = PASS if abs(dpct) <= 1 else WARN if abs(dpct) <= 3 else FAIL
    if a.agency and tot_st == FAIL and not missing:
        tot_st = WARN
    check("Cəm", "Ölkə sahəsi", tot_st,
          f"{fmt_num(tot)} km², DSK {fmt_num(ref)} km² ({fmt_pct(dpct)})." + ("" if not missing else " Tapılmayan vahidlər cəmə daxil deyil."))
    if a.agency:
        check("Mənbə", "Rəsmi xəritə qurumu", INFO,
              "Fayl dövlətin xəritə qurumundandır: DSK cədvəli ilə sahə fərqi iki rəsmi mənbə arasındakı fərq kimi WARN "
              "göstərilir və xəritəni dayandırmır. Əhatə, yer, mərkəz və topologiya xətaları yenə FAIL-dır.")
    reg_rows = []
    for fips, short, *_ in REGIONS:
        mem = [u for u in ALL if u[3] == fips]
        if any(u[0] not in unit_geom for u in mem):
            continue
        a_geo = sum(r["area_km2"] for r in rows if r["region"] == fips)
        a_dsk = sum((dsk["units"].get(u[0]) or {}).get("area_km2") or 0 for u in mem)
        st, d = area_status(a_geo, a_dsk)
        reg_rows.append({"fips": fips, "name": short, "area_km2": round(a_geo, 1), "area_km2_dsk": a_dsk,
                         "diff_pct": round(100 * d / a_dsk, 1), "status": WARN if st == FAIL else st})

    # outputs
    n_fail = sum(1 for c in checks if c["status"] == FAIL) + sum(1 for r in rows if r["status"] == FAIL)
    n_warn = sum(1 for c in checks if c["status"] == WARN) + sum(1 for r in rows if r["status"] == WARN) \
        + sum(1 for r in reg_rows if r["status"] == WARN)
    n_pass = sum(1 for r in rows if r["status"] == PASS)
    today = dt.date.today().isoformat()
    source = {"file": a.input.name, "sha256": sha, "crs": crs_label, "crs_origin": crs_origin, "name_field": name_field,
              "code_field": code_field, "encoding": enc, "features": len(recs), "ingested": today,
              "publisher": a.publisher, "title": a.title, "date": a.date, "license": a.license, "url": a.url,
              "agency": a.agency,
              # units whose area differs from DSK's by more than the FAIL margin (kept for the map's Sources text)
              "area_differences": [{"code": r["code"], "name": r["name"], "diff_pct": r["diff_pct"]}
                                   for r in rows if r["area_note"]],
              "checks": {"fail": n_fail, "warn": n_warn, "pass_units": n_pass}}
    feats = []
    for r in rows:
        g = unit_geom[r["code"]]
        props = {k: r[k] for k in ("code", "name", "kind", "region", "area_km2", "area_km2_dsk", "diff_pct")}
        props["parts"] = [p[1] for p in parts[r["code"]]]
        feats.append({"type": "Feature", "properties": props, "geometry": round_coords(mapping(g))})
    json.dump({"type": "FeatureCollection", "name": "units_official", "source": source, "features": feats},
              open(out / "units_official.geojson", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    bd = [d for d in districts if d[0] == "AZ-BA"]
    if bd:
        ref_d = {parse_name(x["name"])[0]: x for x in (dsk.get("baku_districts") or [])}
        dfeats = []
        for _p, nm, g in bd:
            x = ref_d.get(parse_name(nm)[0], {})
            dfeats.append({"type": "Feature", "properties": {"name": x.get("name", nm), "area_km2": round(km2_geodesic(g), 1),
                           "area_km2_dsk": x.get("area_km2")}, "geometry": round_coords(mapping(g))})
        json.dump({"type": "FeatureCollection", "name": "baku_districts_official", "source": source, "features": dfeats},
                  open(out / "baku_districts_official.geojson", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    report = {"source": source, "checks": checks, "units": rows, "regions": reg_rows}
    json.dump(report, open(out / "check_report.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_md(out / "check_report.md", report)
    verdict = FAIL if n_fail else WARN if n_warn else PASS
    print(f"nəticə: {verdict} · FAIL {n_fail} · WARN {n_warn} · PASS (vahid) {n_pass}/{len(ALL)} → {out}")
    return 1 if n_fail else 0


def write_md(path: Path, rep):
    s = rep["source"]
    c = s["checks"]
    verdict = FAIL if c["fail"] else WARN if c["warn"] else PASS
    L = [f"# Rəsmi sərhədlərin yoxlanması: {verdict}", "",
         f"Fayl **{s['file']}** ({s['features']} obyekt), yoxlanılıb **{s['ingested']}**. "
         f"CRS: {s['crs']} ({s['crs_origin']}). Ad sahəsi: `{s['name_field']}`"
         + (f", kod sahəsi: `{s['code_field']}`" if s["code_field"] else "") + f". Kodlaşdırma: {s['encoding']}.",
         "", f"FAIL **{c['fail']}** · WARN **{c['warn']}** · PASS **{c['pass_units']}** / {len(ALL)} vahid", "",
         "## Ümumi yoxlamalar", "", "| Bölmə | Obyekt | Nəticə | Qeyd |", "| --- | --- | --- | --- |"]
    for x in sorted(rep["checks"], key=lambda x: -RANK[x["status"]]):
        L.append(f"| {x['section']} | {x['subject']} | {x['status']} | {x['text']} |")
    L += ["", "## Vahidlər", "", "Sahə geodezik hesablanıb (WGS 84 ellipsoidi). DSK sahəni 10 km²-ə qədər yuvarlaqlaşdırır.", "",
          "| Kod | Ad | Sahə, km² | DSK, km² | Fərq | Sahə | Mərkəz | Nəticə |", "| --- | --- | ---: | ---: | ---: | --- | --- | --- |"]
    for r in sorted(rep["units"], key=lambda r: (-RANK[r["status"]], r["code"])):
        diff = "–" if r["diff_pct"] is None else f"{fmt_num(r['diff_km2'], 1)} km² ({fmt_pct(r['diff_pct'])})"
        area = r["area_status"] + (f" ({r['area_note']})" if r.get("area_note") else "")
        L.append(f"| {r['code']} | {r['name']} | {fmt_num(r['area_km2'], 1)} | {fmt_num(r['area_km2_dsk'] or 0)} | {diff} | "
                 f"{area} | {r['centre_status']}: {r['centre']} | {r['status']} |")
    if rep["regions"]:
        L += ["", "## İqtisadi rayonlar", "", "| İqtisadi rayon | Sahə, km² | DSK, km² | Fərq | Nəticə |", "| --- | ---: | ---: | ---: | --- |"]
        for r in rep["regions"]:
            L.append(f"| {r['name']} | {fmt_num(r['area_km2'], 1)} | {fmt_num(r['area_km2_dsk'])} | {fmt_pct(r['diff_pct'])} | {r['status']} |")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
