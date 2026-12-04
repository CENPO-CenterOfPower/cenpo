"""CenPo prototype — build the Azerbaijan hex world (web/data/world.json and helpers).

usage: python3 -I build_world.py <data_raw dir> <web/data out dir> [--boundaries units_official.geojson] [--allow-fail]

  --boundaries  draw the units from official boundaries (the output of ingest_official.py) instead of Natural Earth;
                the national outline and coastline then come from them too, and Ağdərə is drawn when present.
                A file whose checks FAILed is refused unless --allow-fail is given (for previews only).

Inputs (all open data, cached under data_raw/):
  ne/       Natural Earth 1:10m vectors (public domain): countries, admin-1, lakes, rivers, urban areas
  nasa/     NASA Visible Earth "gebco_08_rev_elev_21600x10800.png": GEBCO_08 land elevation, 1 arc-minute, 8-bit
  etopo10/  ETOPO1 (ice surface) at 10 arc-minutes, Fatiando a Terra release (public domain)
  geonames/ GeoNames cities (CC BY 4.0) via the npm package cities.json

The world format is usaciv's (docs/DATA_CONTRACTS.md, world.json v2) so the engine draws it unchanged; the
Azerbaijani projection is written into world.json `projection` so the browser can invert it.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

import h5py
import numpy as np
from PIL import Image
from shapely import contains_xy, prepare
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, box, mapping, shape
from shapely.ops import transform, unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
from units import CENTER_PIN, REGIONS, RIVER_NAMES, UNITS  # noqa: E402

ARGS = sys.argv[1:]
ALLOW_FAIL = "--allow-fail" in ARGS
if ALLOW_FAIL:
    ARGS.remove("--allow-fail")
BOUNDARIES = None
if "--boundaries" in ARGS:
    _k = ARGS.index("--boundaries")
    BOUNDARIES = Path(ARGS[_k + 1])
    del ARGS[_k:_k + 2]
RAW = Path(ARGS[0])
OUT = Path(ARGS[1])
OUT.mkdir(parents=True, exist_ok=True)
INTERIM = OUT.parent.parent / "interim"
INTERIM.mkdir(parents=True, exist_ok=True)

HEX_R = 3.0          # km, hex circumradius
MARGIN = 45.0        # km around Azerbaijan's bounding box
R_EARTH = 6371.0088
WATER, FOREIGN = -1, -2
LAND, SEA, COAST, LAKE = range(4)
FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
CASPIAN_LEVEL = -28  # m; the lowest land in Azerbaijan sits about here
NASA_M_PER_STEP = 6400 / 255  # 0 = sea level, 255 = 6,400 m (calibrated against ETOPO1: 24.4–24.9 m/step)
SQRT3 = math.sqrt(3)


# --- projection ---------------------------------------------------------------------------------------------
class Albers:
    """Spherical Albers equal-area conic (same maths as usaciv pipeline/core/geo.py, Azerbaijani parallels)."""

    def __init__(self, lat1=39.0, lat2=41.3, lat0=40.15, lon0=47.7):
        self.params = {"lat1": lat1, "lat2": lat2, "lat0": lat0, "lon0": lon0}
        p1, p2, p0 = map(math.radians, (lat1, lat2, lat0))
        self.lon0 = math.radians(lon0)
        self.n = (math.sin(p1) + math.sin(p2)) / 2
        self.c = math.cos(p1) ** 2 + 2 * self.n * math.sin(p1)
        self.rho0 = R_EARTH * math.sqrt(self.c - 2 * self.n * math.sin(p0)) / self.n

    def fwd(self, lon, lat):
        lon = np.asarray(lon, dtype=float)
        lat = np.asarray(lat, dtype=float)
        rho = R_EARTH * np.sqrt(self.c - 2 * self.n * np.sin(np.radians(lat))) / self.n
        th = self.n * (np.radians(lon) - self.lon0)
        return rho * np.sin(th), self.rho0 - rho * np.cos(th)

    def inv(self, x, y):
        x = np.asarray(x, dtype=float)
        y = np.asarray(y, dtype=float)
        dy = self.rho0 - y
        rho = np.hypot(x, dy)
        th = np.arctan2(x, dy)
        s = (self.c - (rho * self.n / R_EARTH) ** 2) / (2 * self.n)
        return np.degrees(self.lon0 + th / self.n), np.degrees(np.arcsin(np.clip(s, -1, 1)))


ALB = Albers()


class MapProj:
    def __init__(self, min_x, max_y, margin):
        self.min_x, self.max_y, self.margin = min_x, max_y, margin

    def fwd(self, lon, lat):
        x, y = ALB.fwd(lon, lat)
        return x - self.min_x + self.margin, self.max_y - y + self.margin

    def inv(self, X, Y):
        return ALB.inv(np.asarray(X) + self.min_x - self.margin, self.max_y + self.margin - np.asarray(Y))

    def geom(self, g):
        return transform(lambda x, y, z=None: self.fwd(x, y), g)


# --- inputs ---------------------------------------------------------------------------------------------------
def load(name):
    return json.load(open(RAW / "ne" / f"{name}.geojson", encoding="utf-8"))["features"]


print("loading Natural Earth …")
countries = load("ne_10m_admin_0_countries")
AZE = next(shape(f["geometry"]) for f in countries if f["properties"]["ADM0_A3"] == "AZE")
VIEW_LL = box(42.5, 36.8, 53.0, 43.8)
neighbours = {}
for f in countries:
    a3 = f["properties"]["ADM0_A3"]
    g = shape(f["geometry"])
    if a3 != "AZE" and g.intersects(VIEW_LL):
        neighbours[a3] = g.intersection(VIEW_LL)
print("  neighbours:", sorted(neighbours))

admin1 = [f for f in load("ne_10m_admin_1_states_provinces") if f["properties"]["adm0_a3"] == "AZE"]


def ne_pick(sel):
    name, typ = sel
    P = lambda f: f["properties"]  # noqa: E731
    if name == "@lacin":
        return [f for f in admin1 if P(f)["name"] == "Lankaran" and P(f).get("gn_name") == "Lacin Rayonu"]
    if name == "@lankaran_rayon":
        return [f for f in admin1 if P(f)["name"] == "Lankaran" and P(f)["type_en"] == "District" and P(f)["region"] == "Lankaran Economic Region"]
    if name == "@lankaran_city":
        return [f for f in admin1 if P(f)["name"] == "Lankaran" and P(f)["type_en"] == "Municipality"]
    if name in ("@xankendi", "@xocali"):
        pair = [f for f in admin1 if P(f)["name"] in ("Stepanakert", "Xocalı")]
        pair.sort(key=lambda f: shape(f["geometry"]).area)
        assert len(pair) == 2
        return [pair[0]] if name == "@xankendi" else [pair[1]]
    return [f for f in admin1 if P(f)["name"] == name and P(f)["type_en"] == typ]


AGDERE = ("CP-AGD", "Ağdərə", "rayon", "06", [], None)  # re-established 2023; drawn only from official boundaries
BOUNDARY_SOURCE = None
if BOUNDARIES:
    off = json.load(open(BOUNDARIES, encoding="utf-8"))
    BOUNDARY_SOURCE = off.get("source") or {}
    n_fail = (BOUNDARY_SOURCE.get("checks") or {}).get("fail", 0)
    if n_fail and not ALLOW_FAIL:
        sys.exit(f"{BOUNDARIES.name}: ingest_official.py found {n_fail} FAIL(s), see check_report.md (--allow-fail builds a preview anyway)")
    by_code = {f["properties"]["code"]: shape(f["geometry"]).buffer(0) for f in off["features"]}
    lacking = [u[0] for u in UNITS if u[0] not in by_code]
    if lacking:
        sys.exit(f"{BOUNDARIES.name} lacks units {lacking}")
    DRAWN = list(UNITS) + ([AGDERE] if "CP-AGD" in by_code else [])
    unit_geom_ll = [by_code[u[0]] for u in DRAWN]
    AZE_NE = AZE
    AZE = unary_union(unit_geom_ll).buffer(0)  # the national outline and coastline follow the official units
    print(f"  {len(DRAWN)} units from official boundaries: {BOUNDARIES.name} ({BOUNDARY_SOURCE.get('publisher')})")
else:
    DRAWN = list(UNITS)
    used = set()
    unit_geom_ll = []
    for code, nm, kind, reg, sels, _c in UNITS:
        feats = []
        for s in sels:
            got = ne_pick(s)
            assert len(got) == 1, (code, s, len(got))
            feats += got
        for f in feats:
            key = id(f)
            assert key not in used, (code, "NE feature used twice")
            used.add(key)
        unit_geom_ll.append(unary_union([shape(f["geometry"]) for f in feats]).buffer(0))
    left = [f["properties"]["name"] for f in admin1 if id(f) not in used]
    assert not left, f"unmatched NE features: {left}"
    assert len(UNITS) == 74, len(UNITS)
    print(f"  {len(UNITS)} units from {len(admin1)} NE features")

# GeoNames centres (administrative centres) for the sanity check and for city positions
gn = json.load(open(RAW / "geonames" / "package" / "cities.json", encoding="utf-8"))
gn_az = [c for c in gn if c.get("country") == "AZ"]


def gn_find(name):
    hits = [c for c in gn_az if c["name"] == name]
    if name in CENTER_PIN:
        la, lo = CENTER_PIN[name]
        hits = [c for c in hits if abs(float(c["lat"]) - la) < 1e-3 and abs(float(c["lng"]) - lo) < 1e-3]
    assert len(hits) == 1, (name, len(hits))
    return float(hits[0]["lng"]), float(hits[0]["lat"])


# Official settlement list (ETSN, opendata.az, CC BY): gives the centre GeoNames lacks (Ağdərə)
ETSN_PLACES = RAW / "etsn" / "azrbaycann_hrlri_v_inzibati_razi_vahidlri.geojson"


def etsn_city(name):
    if not ETSN_PLACES.exists():
        return None
    feats = json.load(open(ETSN_PLACES, encoding="utf-8"))["features"]
    hits = [f for f in feats if f["properties"].get("TYPE_AZ") == "şəhər"
            and (f["properties"].get("NAME_AZ") or "").casefold() == name.casefold()]
    return tuple(hits[0]["geometry"]["coordinates"][:2]) if len(hits) == 1 else None


centers_ll = []
etsn_centres = []  # units whose centre is the ETSN settlement list's city (credited under Mənbələr)
for u, g in zip(DRAWN, unit_geom_ll):
    if u[5]:
        centers_ll.append(gn_find(u[5]))
    else:  # no GeoNames centre (Ağdərə): the official settlement list's city, else a point inside the polygon
        c = etsn_city(u[1])
        if c and g.contains(Point(*c)):
            centers_ll.append(c)
            etsn_centres.append(u[1])
            print(f"  centre of {u[1]} from the ETSN settlement list: {c[1]:.4f}, {c[0]:.4f}")
        else:
            p = g.representative_point()
            centers_ll.append((p.x, p.y))
bad = []
for (code, nm, *_), g, (lo, la) in zip(DRAWN, unit_geom_ll, centers_ll):
    if not g.buffer(0.03).contains(Point(lo, la)):
        bad.append((code, nm, round(g.distance(Point(lo, la)) * 85, 1)))
print("  centre-in-unit check:", "all inside" if not bad else bad)

lakes_ll = [shape(f["geometry"]) for f in load("ne_10m_lakes") + load("ne_10m_lakes_europe") if shape(f["geometry"]).intersects(VIEW_LL)]
lake_names = {}
for f in load("ne_10m_lakes"):
    if f["properties"].get("name") == "Mingevir Reservoir":
        lake_names["Mingəçevir su anbarı"] = shape(f["geometry"])
urban_ll = [shape(f["geometry"]) for f in load("ne_10m_urban_areas") if shape(f["geometry"]).intersects(VIEW_LL)]

# --- map frame ------------------------------------------------------------------------------------------------
xs, ys = ALB.fwd(np.array(AZE.exterior.coords if AZE.geom_type == "Polygon" else [p for g in AZE.geoms for p in g.exterior.coords])[:, 0],
                 np.array(AZE.exterior.coords if AZE.geom_type == "Polygon" else [p for g in AZE.geoms for p in g.exterior.coords])[:, 1])
min_x, max_x, min_y, max_y = xs.min(), xs.max(), ys.min(), ys.max()
P = MapProj(min_x, max_y, MARGIN)
width = (max_x - min_x) + 2 * MARGIN
height = (max_y - min_y) + 2 * MARGIN
cols = math.ceil(width / (SQRT3 * HEX_R)) + 1
rows = math.ceil(height / (1.5 * HEX_R)) + 1
N = cols * rows
print(f"map {width:.1f} x {height:.1f} km, grid {cols} x {rows} = {N} cells (R = {HEX_R} km)")

ci = np.arange(N)
col, row = ci % cols, ci // cols
cx = SQRT3 * HEX_R * (col + 0.5 * (row & 1))
cy = 1.5 * HEX_R * row

# projected geometries
AZE_m = P.geom(AZE).buffer(0)  # projecting a detailed official outline can leave tiny self-intersections
units_m = [P.geom(g).buffer(0) for g in unit_geom_ll]
neigh_m = {k: P.geom(v) for k, v in neighbours.items()}
lakes_m = unary_union([P.geom(g) for g in lakes_ll]) if lakes_ll else Polygon()
urban_m = unary_union([P.geom(g) for g in urban_ll]) if urban_ll else Polygon()
foreign_m = unary_union(list(neigh_m.values()))
if BOUNDARIES:
    # Land Natural Earth gives Azerbaijan but the official outline does not, next to a neighbour: the neighbour's
    # land (Natural Earth's border was off). Slivers along the Caspian coast stay sea.
    extra = P.geom(AZE_NE).buffer(0).difference(AZE_m).intersection(foreign_m.buffer(10))
    foreign_m = unary_union([foreign_m, extra])
for g in [AZE_m, lakes_m, urban_m, foreign_m, *units_m]:
    prepare(g)

# --- 7-point samples: land / water / owner ------------------------------------------------------------------
ang = np.radians(np.arange(6) * 60 + 30)  # toward the corners of a pointy-top hex
S7x = np.concatenate([[0], 0.55 * HEX_R * np.cos(ang)])
S7y = np.concatenate([[0], 0.55 * HEX_R * np.sin(ang)])
px = (cx[:, None] + S7x[None, :]).ravel()
py = (cy[:, None] + S7y[None, :]).ravel()
in_az = contains_xy(AZE_m, px, py)
in_lake = contains_xy(lakes_m, px, py)
in_for = contains_xy(foreign_m, px, py) & ~in_az
unit_of = np.full(px.shape, -1)
for k, g in enumerate(units_m):
    m = contains_xy(g, px, py)
    unit_of[m & (unit_of < 0)] = k
in_az_land = in_az & ~in_lake
in_for_land = in_for & ~in_lake
az7 = in_az_land.reshape(N, 7)
for7 = in_for_land.reshape(N, 7)
lake7 = (in_lake & (in_az | in_for)).reshape(N, 7)
unit7 = unit_of.reshape(N, 7)

owner = np.full(N, WATER)
water = np.full(N, SEA)
county = np.full(N, -1)
n_land = az7.sum(1) + for7.sum(1)
is_land = n_land >= 4
water[is_land] = LAND
az_major = is_land & (az7.sum(1) >= for7.sum(1)) & (az7.sum(1) > 0)
owner[is_land & ~az_major] = FOREIGN
reg_index = {r[0]: i for i, r in enumerate(REGIONS)}
unit_region = np.array([reg_index[u[3]] for u in DRAWN])
for i in np.where(az_major)[0]:
    us = unit7[i][az7[i] & (unit7[i] >= 0)]
    if len(us) == 0:
        continue
    c = Counter(us.tolist())
    best = max(c.items(), key=lambda kv: (kv[1], kv[0] == unit7[i][0]))[0]
    county[i] = best
# AZ land cells that no unit sample hit (outline mismatch): nearest unit by centre distance
orphans = np.where(az_major & (county < 0))[0]
for i in orphans:
    p = Point(cx[i], cy[i])
    county[i] = int(np.argmin([g.distance(p) for g in units_m]))
owner[az_major] = unit_region[county[az_major]]
# lakes: water cells where lake samples outnumber sea samples
sea_n = 7 - n_land - lake7.sum(1)
water[(~is_land) & (lake7.sum(1) >= 1) & (lake7.sum(1) >= sea_n)] = LAKE

# every unit gets at least one cell: the cell under its administrative centre, if needed
cx_ll_centers = [P.fwd(lo, la) for lo, la in centers_ll]


def cell_at(x, y):
    q = (SQRT3 / 3 * x - y / 3) / HEX_R
    r = (2 / 3 * y) / HEX_R
    X, Z = q, r
    Y = -X - Z
    rx, ry, rz = math.floor(X + 0.5), math.floor(Y + 0.5), math.floor(Z + 0.5)
    dx, dy, dz = abs(rx - X), abs(ry - Y), abs(rz - Z)
    if dx > dy and dx > dz:
        rx = -ry - rz
    elif dy <= dz:
        rz = -rx - ry
    rr = rz
    cc = rx + (rr - (rr & 1)) // 2
    return rr * cols + cc if 0 <= cc < cols and 0 <= rr < rows else -1


unit_cells = Counter(county[county >= 0].tolist())
forced = []
for k, (code, nm, *_r) in enumerate(DRAWN):
    if unit_cells.get(k, 0) == 0:
        i = cell_at(*cx_ll_centers[k])
        if i >= 0:
            if owner[i] < 0:
                water[i] = LAND
            county[i] = k
            owner[i] = unit_region[k]
            forced.append(nm)
print("  units given their centre cell:", forced or "none")
unit_cells = Counter(county[county >= 0].tolist())

# --- elevation ----------------------------------------------------------------------------------------------
print("elevation …")
Image.MAX_IMAGE_PIXELS = None
img = Image.open(RAW / "nasa" / "gebco_08_rev_elev_21600x10800.png")
LON0, LON1, LAT0, LAT1 = 42.0, 54.0, 36.0, 44.5
X0, X1, Y0, Y1 = int((LON0 + 180) * 60), int((LON1 + 180) * 60), int((90 - LAT1) * 60), int((90 - LAT0) * 60)
nasa = np.asarray(img.crop((X0, Y0, X1, Y1)).convert("L"), dtype=np.float32)
np.save(INTERIM / "nasa_crop.npy", nasa)
f10 = h5py.File(RAW / "etopo10" / "earth-topography-10arcmin.nc", "r")
lat10 = f10["latitude"][:]
lon10 = f10["longitude"][:]
i0, i1 = np.searchsorted(lat10, LAT0 - 0.5), np.searchsorted(lat10, LAT1 + 0.5)
j0, j1 = np.searchsorted(lon10, LON0 - 0.5), np.searchsorted(lon10, LON1 + 0.5)
e10 = f10["topography"][i0:i1, j0:j1].astype(np.float32)
lat10, lon10 = lat10[i0:i1], lon10[j0:j1]


def bilinear(grid, fx, fy):
    h, w = grid.shape
    fx = np.clip(fx, 0, w - 1.001)
    fy = np.clip(fy, 0, h - 1.001)
    x0 = np.floor(fx).astype(int)
    y0 = np.floor(fy).astype(int)
    tx, ty = fx - x0, fy - y0
    return (grid[y0, x0] * (1 - tx) * (1 - ty) + grid[y0, x0 + 1] * tx * (1 - ty)
            + grid[y0 + 1, x0] * (1 - tx) * ty + grid[y0 + 1, x0 + 1] * tx * ty)


def etopo10(lon, lat):
    fy = (lat - lat10[0]) / (lat10[1] - lat10[0])
    fx = (lon - lon10[0]) / (lon10[1] - lon10[0])
    return bilinear(e10, fx, fy)


def elev_m(lon, lat):
    """Land elevation in metres: NASA 1' (pixel centres at (k + 0.5)/60°), lowlands refined with ETOPO1 10'."""
    fx = (lon - LON0) * 60 - 0.5
    fy = (LAT1 - lat) * 60 - 0.5
    v = bilinear(nasa, fx, fy)
    m = v * NASA_M_PER_STEP
    low = v < 1.5
    if low.any():
        e = etopo10(lon[low], lat[low])
        m[low] = np.clip(np.minimum(m[low] + 12, e), CASPIAN_LEVEL, None)
    return m


# dense lattice inside each hex: step ~0.55 km, points within the inscribed circle + corners region
step = 0.55
g = np.arange(-HEX_R, HEX_R + 1e-9, step)
LX, LY = np.meshgrid(g, g)
LX, LY = LX.ravel(), LY.ravel()
# inside pointy-top hex of radius R: |y| <= R, |x| <= R*sqrt3/2, |x|*0.5 + |y|*sqrt3/2 ... use standard test
inside = (np.abs(LX) <= HEX_R * SQRT3 / 2 + 1e-9) & (np.abs(LY) * SQRT3 / 2 + np.abs(LX) * 0.5 <= HEX_R * SQRT3 / 2 + 1e-9)
LX, LY = LX[inside], LY[inside]
K = len(LX)
print(f"  {K} elevation samples per hex")
qx = (cx[:, None] + LX[None, :]).ravel()
qy = (cy[:, None] + LY[None, :]).ravel()
qlon, qlat = P.inv(qx, qy)
qz = elev_m(qlon, qlat).reshape(N, K)
q_land = (contains_xy(AZE_m, qx, qy) | contains_xy(foreign_m, qx, qy)) & ~contains_xy(lakes_m, qx, qy)
q_land = q_land.reshape(N, K)
q_urban = contains_xy(urban_m, qx, qy).reshape(N, K)
q_sea_e = etopo10(qlon, qlat).reshape(N, K)

elev = np.zeros(N)
elev_max = np.zeros(N)
elev_std = np.zeros(N)
relief = np.zeros(N, dtype=int)
cover = np.zeros(N, dtype=int)
dev_pct = np.zeros(N, dtype=int)
for i in range(N):
    if water[i] == LAND:
        zl = qz[i][q_land[i]] if q_land[i].sum() >= 4 else qz[i]
        elev[i] = zl.mean()
        elev_max[i] = zl.max()
        elev_std[i] = zl.std()
        nl = max(1, int(q_land[i].sum()))
        dev_pct[i] = round(100 * int((q_urban[i] & q_land[i]).sum()) / nl)
    elif water[i] == LAKE:
        elev[i] = 0
    else:
        d = q_sea_e[i]
        elev[i] = min(float(d.mean()), CASPIAN_LEVEL - 1)

# neighbourhood roughness: std over the hex and its 6 neighbours (captures valley sides a 3 km hex misses)
NB = (((1, 0), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1)), ((1, 0), (1, 1), (0, 1), (-1, 0), (0, -1), (1, -1)))


def neighbours_of(i):
    c, r = i % cols, i // cols
    out = []
    for dc, dr in NB[r & 1]:
        cc, rr = c + dc, r + dr
        if 0 <= cc < cols and 0 <= rr < rows:
            out.append(rr * cols + cc)
    return out


rough = np.zeros(N)
for i in range(N):
    if water[i] != LAND:
        continue
    zs = [qz[i][q_land[i]]]
    for j in neighbours_of(i):
        if water[j] == LAND:
            zs.append(qz[j][q_land[j]])
    zz = np.concatenate([z for z in zs if len(z)])
    rough[i] = zz.std() if len(zz) else 0

# relief classes (tuned for 3 km hexes on a 1' DEM; rules are published in world.json tables)
PEAK_M, MOUNT_M, MOUNT_SD, HILL_SD, HILL_M_SD = 2700, 1700, 180, 75, (500, 35)
for i in range(N):
    if water[i] != LAND:
        continue
    m, sd = elev[i], rough[i]
    if m >= PEAK_M:
        relief[i] = PEAKS
    elif m >= MOUNT_M or sd >= MOUNT_SD:
        relief[i] = MOUNTAINS
    elif sd >= HILL_SD or (m >= HILL_M_SD[0] and sd >= HILL_M_SD[1]):
        relief[i] = HILLS
    if dev_pct[i] >= 30:
        cover[i] = 9  # urban (Natural Earth urban areas, MODIS-derived)

# coast: sea next to land, or shallower than 200 m below the Caspian's surface
for i in range(N):
    if water[i] == SEA:
        nb = neighbours_of(i)
        if any(water[j] == LAND for j in nb) or elev[i] > CASPIAN_LEVEL - 200:
            water[i] = COAST

land = water == LAND
azl = land & (owner >= 0)
print(f"  AZ land cells {azl.sum()}, foreign {(owner == FOREIGN).sum()}, lake {(water == LAKE).sum()}, sea {((water == SEA) | (water == COAST)).sum()}")
print("  relief (AZ land):", {n: int(((relief == k) & azl).sum()) for k, n in enumerate(["flat", "hills", "mountains", "peaks"])})
print("  urban cells:", int(((cover == 9) & azl).sum()))
print("  elev AZ land: min %.0f max %.0f mean %.0f; elev_max %.0f" % (elev[azl].min(), elev[azl].max(), elev[azl].mean(), elev_max[azl].max()))
print("  cells per unit (min 5):", sorted(((unit_cells.get(k, 0), u[1]) for k, u in enumerate(DRAWN)))[:8])

# --- rivers -------------------------------------------------------------------------------------------------
print("rivers …")
VIEW_M = box(0, 0, width, height)
rivers = []
for layer in ("ne_10m_rivers_lake_centerlines", "ne_10m_rivers_europe"):
    for f in load(layer):
        gll = shape(f["geometry"])
        if not gll.intersects(VIEW_LL):
            continue
        nm_ne = f["properties"].get("name")
        if layer.endswith("europe") and nm_ne in ("Aras", "Kura"):
            pass
        gm = P.geom(gll).intersection(VIEW_M)
        if gm.is_empty:
            continue
        parts = [gm] if gm.geom_type == "LineString" else list(getattr(gm, "geoms", []))
        flows_az = gll.intersects(AZE)
        name = RIVER_NAMES.get(nm_ne) if flows_az else None
        sr = f["properties"].get("scalerank") or 10
        rank = 1 if nm_ne in ("Kura", "Aras") else 3 if sr <= 10 else 5
        for part in parts:
            if part.geom_type != "LineString" or part.length < 4:
                continue
            simp = part.simplify(0.35)
            pts = [round(v, 1) for xy in simp.coords for v in xy]
            rivers.append({"name": name, "rank": rank, "pts": pts})
print(f"  {len(rivers)} river polylines")

# --- labels for economic regions (largest blob centroid) ---------------------------------------------------------
# (world.js computes its own state labels; we still provide anchors like usaciv's states.json `label`)
region_label = []
for k, r in enumerate(REGIONS):
    idx = np.where(owner == k)[0]
    if len(idx) == 0:
        region_label.append(None)
        continue
    x, y = float(cx[idx].mean()), float(cy[idx].mean())
    j = idx[np.argmin((cx[idx] - x) ** 2 + (cy[idx] - y) ** 2)]
    size = max(5.0, min(16.0, math.sqrt(len(idx)) * 0.9))
    region_label.append({"x": round(float(cx[j]), 1), "y": round(float(cy[j]), 1), "angle": 0.0, "size": round(size, 1)})

# --- write ------------------------------------------------------------------------------------------------------
WATER_TABLE = [
    {"id": LAND, "name": "Quru"},
    {"id": SEA, "name": "Dəniz", "color": "#1d5aa6", "rule": "Xəzər dənizi: sahildən aralı və 200 m-dən dərin (ETOPO1, dəniz səthindən hesablanır)."},
    {"id": COAST, "name": "Sahil suyu", "color": "#2f78c4", "rule": "Quruya bitişik və ya 200 m-dən dayaz Xəzər suyu."},
    {"id": LAKE, "name": "Göl, su anbarı", "color": "#3f88cf", "rule": "Altıbucaqlının 7 nöqtəsindən çoxu Natural Earth göl konturunun içindədir."},
]
RELIEF_TABLE = [
    {"id": FLAT, "name": "Düzən", "rule": "Kələ-kötürlük (altıbucaqlı və 6 qonşusu üzrə hündürlüyün standart kənarlaşması) 75 m-dən azdır."},
    {"id": HILLS, "name": "Təpəlik", "rule": "Kələ-kötürlük ≥ 75 m, və ya orta hündürlük ≥ 500 m və kələ-kötürlük ≥ 35 m."},
    {"id": MOUNTAINS, "name": "Dağ", "rule": "Kələ-kötürlük ≥ 180 m və ya orta hündürlük ≥ 1 700 m."},
    {"id": PEAKS, "name": "Yüksək dağ", "rule": "Orta hündürlük ≥ 2 700 m (alp qurşağı)."},
]
COVER_TABLE = [
    {"id": 0, "key": "none", "name": "Məlumat yoxdur", "rule": "Bu prototipdə torpaq örtüyü datası yoxdur; ərazi hündürlüyə görə rənglənir."},
    {"id": 9, "key": "urban", "name": "Şəhər ərazisi", "color": "#8a8378", "rule": "Altıbucaqlının quru nöqtələrinin ≥ 30%-i Natural Earth şəhər ərazisi konturunun içindədir."},
]
NOTES = {
    "water": ("Sahil xətti rəsmi sərhədlərdəndir, göllər Natural Earth 1:10m konturlarındandır." if BOUNDARIES else
              "Sahil xətti və göllər Natural Earth 1:10m konturlarındandır.") + " Xəzərin dərinliyi ETOPO1 (10′) üzrədir.",
    "relief": f"Hündürlük NASA Visible Earth (GEBCO_08, 1′, 8 bit) üzrədir: hər pillə ≈ {NASA_M_PER_STEP:.1f} m. Dəniz səviyyəsinə yaxın düzənliklər ETOPO1 (10′) ilə dəqiqləşdirilib; ən aşağı hədd {CASPIAN_LEVEL} m-dir. Hər altıbucaqlıda {K} nöqtə ölçülür.",
    "cover": "Torpaq örtüyü (meşə, əkin, otlaq) bu prototipə daxil deyil.",
}

world = {
    "version": 2,
    "grid": {"radius": HEX_R, "cols": cols, "rows": rows},
    "width": round(width, 1),
    "height": round(height, 1),
    "margin": MARGIN,
    "projection": {"min_x": round(float(min_x), 4), "max_y": round(float(max_y), 4), "margin": MARGIN, **ALB.params},
    "owner": owner.tolist(),
    "county": county.tolist(),
    "elev": [int(round(v)) for v in elev],
    "elev_max": [int(round(v)) if water[i] == LAND else 0 for i, v in enumerate(elev_max)],
    "water": water.tolist(),
    "relief": relief.tolist(),
    "cover": cover.tolist(),
    "pct": {k: [0] * N for k in ("forest", "crop", "pasture", "grass", "shrub", "wetland")} | {"developed": [int(v) if water[i] == LAND else 0 for i, v in enumerate(dev_pct)]},
    "tables": {"water": WATER_TABLE, "relief": RELIEF_TABLE, "cover": COVER_TABLE, "notes": NOTES},
    "states": [{"fips": r[0], "abbr": r[4], "name": r[1], **({"nolabel": True} if r[0] == "01" else {})} for r in REGIONS],
    "counties": [{"geoid": u[0], "name": u[1] + (" şəhəri" if u[2] == "şəhər" else " rayonu")} for u in DRAWN],
    "rivers": rivers,
}
json.dump(world, open(OUT / "world.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("wrote world.json", round((OUT / "world.json").stat().st_size / 1e3), "kB")

# interim for the other builders
interim = {
    "cols": cols, "rows": rows, "R": HEX_R, "width": width, "height": height,
    "projection": world["projection"],
    "unit_codes": [u[0] for u in DRAWN],  # world.json county index → unit code
    "unit_cells": {DRAWN[k][0]: int(v) for k, v in unit_cells.items()},
    "centers": {u[0]: [round(float(c), 2) for c in P.fwd(*centers_ll[k])] for k, u in enumerate(DRAWN)},
    "centers_ll": {u[0]: [round(c, 5) for c in centers_ll[k]] for k, u in enumerate(DRAWN)},
    "region_label": region_label,
    "boundaries": ({k: BOUNDARY_SOURCE.get(k) for k in ("publisher", "title", "date", "license", "url", "file", "sha256",
                                                        "ingested", "agency", "area_differences")}
                   if BOUNDARIES else None),
    "etsn_places": ({"file": ETSN_PLACES.name, "sha256": hashlib.sha256(ETSN_PLACES.read_bytes()).hexdigest(),
                     "centres": etsn_centres,
                     "counts": Counter(f["properties"].get("TYPE_AZ") for f in
                                       json.load(open(ETSN_PLACES, encoding="utf-8"))["features"])}
                    if etsn_centres else None),
}
json.dump(interim, open(INTERIM / "_world.json", "w", encoding="utf-8"), ensure_ascii=False)
# per-unit outlines in map km (for labels and the Almanac); simplified
outl = {u[0]: mapping(units_m[k].simplify(0.3)) for k, u in enumerate(DRAWN)}
json.dump(outl, open(INTERIM / "_unit_outlines.json", "w"), separators=(",", ":"))
print("done")
