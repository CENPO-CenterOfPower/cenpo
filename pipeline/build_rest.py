"""CenPo prototype — nation.json, states.json, cities.json, units.json, lenses.json, sources.json.

usage: python3 -I build_rest.py <web/data dir> [dsk_units.json]

dsk_units.json comes from build_population.py (DSK table 2.4: territory, population at the beginning of 2026 and at
the 2019 census, density). Without it every population is null and the population lenses are left out.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from units import REGIONS, UNITS  # noqa: E402
import dsk_econ  # noqa: E402

DATA = Path(sys.argv[1])
INTERIM = DATA.parent.parent / "interim"
dsk = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 else None
# DSK open data API (CC0): wage and unemployment by economic region and unit, next to dsk_units.json in api/
ECON = dsk_econ.load(Path(sys.argv[2]).parent) if len(sys.argv) > 2 else None
EY = (max(y for y, v in ECON["nation"].get("wage", {}).items() if v is not None) if ECON else None)  # latest year


PER_CAPITA = {"income": 12, "trade": 1, "investment": 1, "industry": 1, "firms": 0.1, "pupils": 1, "agri": 1,
              "libraries": 0.1, "bookfund": 1, "clubs": 0.1}  # DSK totals in thousand manat; income per month, the rest per year
KEY_YEAR = {"agri": 2024, "crop": 2024, "livestock": 2024, "doctors": 2026, "nurses": 2026, "beds": 2026,
            "libraries": 2025, "bookfund": 2025, "clubs": 2025}  # DSK yearbook table 2.2 stops at 2024


def econ_of(slot, population=None, pc=True):
    """DSK's figures of a unit, region or the nation for the panels: wage and unemployment (latest year and both
    series), and the income, retail trade and investment totals (thousand manat) with CenPo's per-capita figures
    (total ÷ DSK population; None where pc is False: a population DSK attributes to the place, not its residents)."""
    if not slot:
        return None
    w, u = slot.get("wage") or {}, slot.get("unemployment") or {}
    first = min(w) if w else None
    out = {"year": EY, "wage": w.get(EY), "wage_first": w.get(first) if first is not None else None,
           "wage_first_year": first, "unemployment": u.get(EY), "scope": slot.get("scope", "unit"),
           "wage_series": {str(k): v for k, v in sorted(w.items())},
           "unemployment_series": {str(k): v for k, v in sorted(u.items())}}
    for key, months in PER_CAPITA.items():
        total = (slot.get(key) or {}).get(KEY_YEAR.get(key, EY))
        out[key] = total
        out[key + "_pc"] = (round(total * 1000 / population / months, 1)
                            if pc and total is not None and population else None)
    for key in ("doctors", "nurses", "beds"):  # health: DSK's own rates per 10,000 residents
        out[key] = (slot.get(key) or {}).get(KEY_YEAR[key])
    for key in ("crop", "livestock"):  # agriculture: totals only (shares, not per capita)
        out[key] = (slot.get(key) or {}).get(KEY_YEAR[key])
    out["pc"] = bool(pc and population)
    return out

world = json.load(open(DATA / "world.json", encoding="utf-8"))
iw = json.load(open(INTERIM / "_world.json", encoding="utf-8"))
cols, rows, R = iw["cols"], iw["rows"], iw["R"]
N = cols * rows
SQRT3 = math.sqrt(3)
cx = lambda i: SQRT3 * R * ((i % cols) + 0.5 * ((i // cols) & 1))  # noqa: E731
cy = lambda i: 1.5 * R * (i // cols)  # noqa: E731
owner, county, elev, water, relief = world["owner"], world["county"], world["elev"], world["water"], world["relief"]

# Ağdərə rayonu (re-established in 2023 from parts of Ağdam, Kəlbəcər and Tərtər) is in DSK's table. The Natural Earth
# outlines cannot draw it: its territory sits inside those three, so population lenses then treat the four as one
# group (like for like on the same ground). Official boundaries (build_world.py --boundaries) draw it, and the group
# goes away.
EXTRA_UNITS = [("CP-AGD", "Ağdərə", "rayon", "06")]
CODES = iw.get("unit_codes") or [u[0] for u in UNITS]  # world.json county index → unit code
BOUNDARY = iw.get("boundaries")  # official boundary source, or None (Natural Earth)
PLACES = iw.get("etsn_places")  # the official settlement list, when a centre was taken from it
fmt_int = lambda v: f"{v:,}".replace(",", " ")  # noqa: E731  4 589


def area_diff_text(b):
    """Units whose official outline and DSK's area differ by more than 10 %: two official sources, both shown."""
    diffs = sorted((b or {}).get("area_differences") or [], key=lambda d: -abs(d["diff_pct"]))
    if not diffs:
        return ""
    pct = lambda v: ("+" if v > 0 else "−") + f"{abs(v):.1f}".replace(".", ",") + "%"  # noqa: E731
    return (f" {len(diffs)} vahiddə xəritədəki sahə DSK rəqəmindən 10%-dən çox fərqlənir: "
            + ", ".join(f"{d['name']} {pct(d['diff_pct'])}" for d in diffs)
            + ". Bu, iki rəsmi mənbə arasındakı fərqdir; panellərdə DSK-nın rəqəmi göstərilir.")
AGD_DRAWN = "CP-AGD" in CODES
CHANGE_GROUP = ["AZ-AGM", "AZ-KAL", "AZ-TAR", "CP-AGD"]  # their 2019 census figures predate the 2023 change
OLD_OUTLINE_GROUP = [] if AGD_DRAWN else CHANGE_GROUP     # density is grouped only while Ağdərə cannot be drawn
FORMERLY_OCCUPIED_REGIONS = {"06", "13"}  # Qarabağ, Şərqi Zəngəzur (attribution note on population figures)
ALL_UNITS = [(u[0], u[1], u[2], u[3]) for u in UNITS] + EXTRA_UNITS
# Per-capita figures need the people who live there. In the units occupied until 2020–2023 DSK's population is the one
# it attributes to the unit and can be far from the residents, so CenPo computes no per-capita figure there, nor for
# the two economic regions that contain them. Ağcabədi, Bərdə and Tərtər keep theirs.
PC_EXCLUDED = ["AZ-XA", "AZ-AGM", "CP-AGD", "AZ-FUZ", "AZ-XCI", "AZ-XVD", "AZ-SUS"] + [u[0] for u in UNITS if u[3] == "13"]
PC_EXCLUDED_REGIONS = {"06", "13"}

unit_cells = {u[0]: [] for u in ALL_UNITS}
for i in range(N):
    if county[i] >= 0 and water[i] == 0:
        unit_cells[CODES[county[i]]].append(i)

D = dsk["units"] if dsk else {}
DSK_DATE = dsk["date"] if dsk else None
pop = {c: D[c]["population"] for c in D}
NMR_POP = sum(pop.get(u[0]) or 0 for u in ALL_UNITS if u[3] == "02") or None  # the AR's total goes over its people
pop19 = {c: D[c]["population_2019"] for c in D}
area = {c: D[c]["area_km2"] for c in D}
dens = {c: D[c]["density"] for c in D}


def relief_summary(cells):
    land = [i for i in cells if water[i] == 0]
    if not land:
        return None
    el = [elev[i] for i in land]
    mount = sum(1 for i in land if relief[i] >= 2) / len(land)
    return {"elev_mean": round(sum(el) / len(el)), "elev_min": min(el), "elev_max": max(world["elev_max"][i] for i in land),
            "mountain_share": round(mount, 3), "cells": len(land)}


def change(code_list):
    p26 = [pop.get(c) for c in code_list]
    p19 = [pop19.get(c) for c in code_list]
    a = sum(v for v in p26 if v is not None)
    b = sum(v for v in p19 if v is not None)
    if not b or any(v is None for v in p26):
        return None
    return round(a / b - 1, 4)


group_density = None
group_change = None
if dsk and OLD_OUTLINE_GROUP:
    gp = sum(pop[c] for c in OLD_OUTLINE_GROUP)
    ga = sum(area[c] for c in OLD_OUTLINE_GROUP)
    group_density = round(gp / ga, 1)
if dsk:
    group_change = change(CHANGE_GROUP)  # Ağdərə had no 2019 figure: its people were in the other three then

# --- units.json -----------------------------------------------------------------------------------------------------
units = []
for code, nm, kind, reg in ALL_UNITS:
    cells = unit_cells.get(code, [])
    note = []
    if code in OLD_OUTLINE_GROUP:
        note.append("Ağdərə rayonu 2023-cü ildə bərpa olunub; xəritədəki kontur köhnədir. Sıxlıq və dəyişiklik linzaları Ağdam, Ağdərə, Kəlbəcər və Tərtəri birlikdə göstərir.")
    elif code in CHANGE_GROUP:
        note.append("Ağdərə rayonu 2023-cü ildə bərpa olunub, 2019-cu il rəqəmləri köhnə sərhədlərlədir. Dəyişiklik Ağdam, Ağdərə, Kəlbəcər və Tərtər üçün birlikdə hesablanır.")
    if reg in FORMERLY_OCCUPIED_REGIONS:
        note.append("Əhali rəqəmi DSK-nın bu rayona aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər.")
    units.append({
        "code": code, "name": nm, "kind": kind, "full": nm + (" şəhəri" if kind == "şəhər" else " rayonu"), "region": reg,
        "name_en": D.get(code, {}).get("name_en"),
        "population": pop.get(code), "population_2019": pop19.get(code), "area_km2": area.get(code), "density": dens.get(code),
        "change": change([code]) if code not in CHANGE_GROUP else None,
        "relief": relief_summary(cells), "cells": len(cells), "drawn": bool(cells),
        "center": iw["centers"].get(code), "center_ll": iw["centers_ll"].get(code), "notes": note,
        "econ": econ_of(ECON["units"].get(code),
                        population=NMR_POP if (ECON["units"].get(code) or {}).get("scope") == "nmr" else pop.get(code),
                        pc=code not in PC_EXCLUDED) if ECON else None,
    })
baku = dsk.get("baku_districts") if dsk else None
json.dump({"vintage": dsk["vintage"] if dsk else None, "date": DSK_DATE, "census": dsk["census"] if dsk else None,
           "group": {"units": OLD_OUTLINE_GROUP, "density": group_density, "change_units": CHANGE_GROUP, "change": group_change},
           "units": units, "baku_districts": baku},
          open(DATA / "units.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
U = {u["code"]: u for u in units}

# --- states.json: the 14 economic regions ---------------------------------------------------------------------------
states = []
for k, (fips, short, full, en, abbr) in enumerate(REGIONS):
    members = [u for u in ALL_UNITS if u[3] == fips]
    p = [pop.get(u[0]) for u in members]
    p9 = [pop19.get(u[0]) for u in members]
    a = [area.get(u[0]) for u in members]
    rp = sum(p) if dsk and all(v is not None for v in p) else None
    ra = round(sum(a), 1) if dsk and all(v is not None for v in a) else None
    r19 = sum(v for v in p9 if v is not None) if dsk else None
    cells = [i for u in members for i in unit_cells.get(u[0], [])]
    states.append({
        "fips": fips, "abbr": abbr, "name": short, "full": full, "name_en": en,
        "units": [u[0] for u in members],
        "population": rp, "population_2019": r19, "area_km2": ra, "density": round(rp / ra, 1) if rp and ra else None,
        "change": round(rp / r19 - 1, 4) if rp and r19 else None,
        "relief": relief_summary(cells), "notes": (["Əhali rəqəmləri DSK-nın bu rayonlara aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər."] if fips in FORMERLY_OCCUPIED_REGIONS else []),
        "yields": None, "jobs": None, "ranks": {}, "label": iw["region_label"][k], "land": None, "energy": None,
        "econ": econ_of(ECON["regions"].get(fips), population=rp, pc=fips not in PC_EXCLUDED_REGIONS) if ECON else None,
    })
# ranks by population (1 = largest)
order = sorted(range(len(states)), key=lambda k: -(states[k]["population"] or 0))
for r_, k in enumerate(order, 1):
    states[k]["ranks"] = {"population": r_ if states[k]["population"] else None}
json.dump(states, open(DATA / "states.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

# --- cities.json: cities DSK reports as their own units ---------------------------------------------------------------
cities = []
for code, nm, kind, reg in ALL_UNITS:
    if kind != "şəhər":
        continue
    x, y = iw["centers"][code]
    cells = unit_cells[code]
    best = min(cells, key=lambda i: (cx(i) - x) ** 2 + (cy(i) - y) ** 2) if cells else None
    regi = next(k for k, r in enumerate(REGIONS) if r[0] == reg)
    cities.append({
        "id": code, "name": nm, "full": f"{nm} şəhəri", "states": [REGIONS[regi][4]], "region": reg,
        "name_en": D.get(code, {}).get("name_en"),
        "metro": False, "capital": code == "AZ-BA", "x": round(x, 1), "y": round(y, 1), "cell": best,
        "population": pop.get(code), "population_2019": pop19.get(code), "area_km2": area.get(code), "density": dens.get(code),
        "change": change([code]),
        "yields": {}, "jobs": {}, "employed": None, "median_income": None, "median_rent": None, "home_value": None,
        "unemployment": None, "rent_burden": None, "gdp": None, "gdp_year": None,
        "growth": change([code]), "growth_years": [2019, 2026] if dsk else None,
        "counties": [code], "footprint": sorted(cells), "pop_series": None, "ranks": {}, "peers": [],
        "relief": relief_summary(cells),
    })
cities.sort(key=lambda c: -(c["population"] or 0))
for r_, c in enumerate(cities, 1):
    c["ranks"] = {"population": r_ if c["population"] else None}
json.dump(cities, open(DATA / "cities.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

# --- nation.json ------------------------------------------------------------------------------------------------------
nat = dsk["nation"] if dsk else {}
nation = {
    "vintage": dsk["vintage"] if dsk else "Prototip", "year": 2026, "gdp_vintage": None,
    "nation": {"population": nat.get("population"), "population_2019": nat.get("population_2019"),
               "area_km2": nat.get("area_km2"), "density": nat.get("density"),
               "yields": {}, "jobs": {}, "growth": None, "growth_years": None,
               "econ": econ_of(ECON["nation"], population=nat.get("population")) if ECON else None},
    "yields": [], "industries": {}, "gdp_industries": {},
    "cenpo": {
        "regions": len(REGIONS), "units": len(ALL_UNITS), "cities": sum(1 for u in ALL_UNITS if u[2] == "şəhər"),
        "rayons": sum(1 for u in ALL_UNITS if u[2] == "rayon"), "dsk_date": DSK_DATE, "census": dsk["census"] if dsk else None,
        "relief": relief_summary([i for i in range(N) if owner[i] >= 0]),
        "built": "04.12.2026",
        # which outlines the map is drawn from: the UI says "official" only when this says so
        "boundaries": ({"official": True, "publisher": BOUNDARY.get("publisher"), "date": BOUNDARY.get("date"),
                        "short": (BOUNDARY.get("publisher") or "").replace("Azərbaycan Respublikasının ", "") or None}
                       if BOUNDARY else {"official": False, "publisher": "Natural Earth", "date": None, "short": "Natural Earth"}),
    },
}
json.dump(nation, open(DATA / "nation.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

# --- lenses.json --------------------------------------------------------------------------------------------------------
# Dark map: quantity on the Od ramp, more = lighter (od-900 → od-200; "tünd fonda Od-200…Od-700" for steps).
OD_DARK = ["#682408", "#8d2f04", "#b23c00", "#d74b01", "#f55d1a", "#fe8052", "#fea384", "#ffc5b1"]
# Diverging on the dark map: Xəzər (decline) ↔ dark grey ↔ Od (growth), lightness rising away from the middle.
DIV_DARK = ["#91bcfe", "#3a83f0", "#0b44a0", "#2c3548", "#8d2f04", "#f55d1a", "#fea384"]


def pct(vals, q):
    v = sorted(x for x in vals if x is not None)
    if not v:
        return None
    return v[min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))]


lenses = []
if dsk:
    dv, cv = [None] * N, [None] * N
    for i in range(N):
        if owner[i] >= 0 and water[i] == 0 and county[i] >= 0:
            code = CODES[county[i]]
            dv[i] = group_density if code in OLD_OUTLINE_GROUP else dens.get(code)
            cv[i] = group_change if code in CHANGE_GROUP else change([code])
    lo, hi = pct(dv, 0.02), pct(dv, 0.98)
    lenses.append({
        "id": "density", "group": "people", "name": "Əhali sıxlığı", "icon": "l-people", "emoji": "👥",
        "unit": "nəfər/km²", "format": "int", "scale": "log", "domain": [round(lo, 1), round(hi, 1)], "ramp": OD_DARK,
        "higher_is": "neutral", "source": "dsk", "tag": "official",
        "description": f"Hər şəhər və rayon üzrə 1 km²-ə düşən əhali, {DSK_DATE} vəziyyətinə. Rəqəm DSK-nındır (əhali ÷ ərazi); bir inzibati vahidin bütün altıbucaqlıları eyni rəngdədir. Rənglər altıbucaqlıların 2–98 faizil aralığını əhatə edir, kənar qiymətlər son rənglə çəkilir.",
        "note": ("" if AGD_DRAWN else "Ağdam, Ağdərə, Kəlbəcər və Tərtər birlikdə göstərilir: Ağdərə rayonunun sərhədi xəritədə hələ yoxdur. ")
                + "Qarabağ və Şərqi Zəngəzurda rəqəm rayona aid edilən əhalidir.",
        "values": dv,
    })
    lenses.append({
        "id": "change", "group": "people", "name": "Əhali dəyişikliyi", "icon": "l-growth", "emoji": "📈",
        "unit": "%, 2019 → 2026", "format": "pct", "scale": "linear", "domain": [-0.1, 0.1], "ramp": DIV_DARK,
        "higher_is": "neutral", "source": "dsk", "tag": "official",
        "description": f"2019-cu il siyahıyaalması ilə {DSK_DATE} arasında əhalinin dəyişməsi, faizlə. Hər iki rəqəm DSK-nındır. Şkala −10% ilə +10% arasıdır; ortadakı boz rəng dəyişikliyin olmamasıdır.",
        "note": "Ağdam, Ağdərə, Kəlbəcər və Tərtər birlikdə hesablanır: 2019-cu il rəqəmləri 2023-cü il sərhəd dəyişikliyindən əvvəlkidir. "
                "Qarabağ və Şərqi Zəngəzurda rəqəmlər rayona aid edilən əhalidir.",
        "values": cv,
    })
if ECON:
    wv, uv = [None] * N, [None] * N
    for i in range(N):
        if owner[i] >= 0 and water[i] == 0 and county[i] >= 0:
            e = ECON["units"].get(CODES[county[i]]) or {}
            wv[i] = (e.get("wage") or {}).get(EY)
            uv[i] = (e.get("unemployment") or {}).get(EY)
    nat_w, nat_u = ECON["nation"]["wage"][EY], ECON["nation"]["unemployment"][EY]
    fmt1 = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    nmr = "Naxçıvan Muxtar Respublikasının 8 şəhər və rayonu üçün DSK yalnız ümumi rəqəm verir: onlar bu rəqəmlə eyni rəngdədir."
    # the colours span the units' 5–95 percentiles (each unit once): Bakı alone would otherwise flatten the rayons
    uw = [(e.get("wage") or {}).get(EY) for e in ECON["units"].values()]
    lo, hi = round(pct(uw, 0.05), -1), round(pct(uw, 0.95), -1)
    name_of = {u[0]: u[1] for u in ALL_UNITS}
    top = sorted(((e.get("wage") or {}).get(EY) or 0, c) for c, e in ECON["units"].items())
    above = [name_of[c] for v, c in reversed(top) if v > hi]
    lenses.append({
        "id": "wage", "group": "prosperity", "name": "Orta aylıq əmək haqqı", "icon": "l-income", "emoji": "💰",
        "unit": f"₼, {EY}", "format": "int", "scale": "linear", "domain": [round(lo), round(hi)], "ramp": OD_DARK,
        "higher_is": "good", "source": "dsk_open_data", "tag": "official",
        "description": f"Muzdla işləyənlərin orta aylıq nominal əmək haqqı, {EY}, manatla. Rəqəm DSK-nındır (açıq data, cədvəl DT_AB_080); "
                       f"ölkə üzrə {fmt_int(round(nat_w))} ₼. Bir inzibati vahidin bütün altıbucaqlıları eyni rəngdədir. Rənglər şəhər və "
                       f"rayonların 5–95 faizil aralığını ({fmt_int(int(lo))}–{fmt_int(int(hi))} ₼) əhatə edir; daha yüksək olanlar ("
                       + ", ".join(above) + ") son rənglə çəkilir.",
        "note": nmr + " Xankəndi və Ağdərə üçün rəqəmlər 2024-cü ildən başlayır.",
        "values": wv,
    })
    lenses.append({
        "id": "unemployment", "group": "prosperity", "name": "İşsizlik səviyyəsi", "icon": "unemployment", "emoji": "📉",
        "unit": f"%, {EY}", "format": "rate", "scale": "linear", "domain": [round(nat_u - 3, 1), round(nat_u + 3, 1)],
        "ramp": DIV_DARK, "higher_is": "bad", "source": "dsk_open_data", "tag": "official",
        "description": f"İşçi qüvvəsində işsizlərin payı, {EY}, faizlə. Rəqəm DSK-nındır (açıq data, cədvəl DT_AB_076). Ortadakı boz rəng "
                       f"ölkə üzrə səviyyədir ({fmt1(nat_u)}%): mavi rənglər ondan aşağı, narıncı rənglər yuxarıdır. Şkala ±3 faiz bəndidir.",
        "note": nmr + " Xankəndi və Ağdərə üçün DSK işsizlik rəqəmi vermir.",
        "values": uv,
    })
    # Per capita (CenPo calculation): DSK's total ÷ DSK's population. Colours span the units' 5–95 percentiles (each
    # unit once), as for the wage; investment, which one large project can multiply, on a log scale.
    pc_note = (f" Qarabağ və Şərqi Zəngəzurun {len(PC_EXCLUDED)} vahidində ({', '.join(name_of[c] for c in PC_EXCLUDED)}) "
               "adambaşına rəqəm hesablanmır: DSK-nın əhali rəqəmi orada rayona aid edilən əhalidir və faktiki yaşayanların "
               "sayından çox fərqlənə bilər.")
    nat_econ = nation["nation"]["econ"] or {}
    _ua = [(u["econ"] or {}).get("agri") for u in units]
    UNALLOC = (fmt1(round((1 - sum(v for v in _ua if v) / nat_econ["agri"]) * 100, 1)) if nat_econ.get("agri") else None)

    def nice(v, scale):
        if scale == "log":  # two significant figures
            return float(f"{v:.2g}")
        return round(v, -2 if v >= 1000 else -1)

    def pc_lens(key, lid, name, icon, emoji, per, scale, higher, head, method, extra="", group="prosperity", fmt="int",
                unit_txt=None, noun="manatla", sym=" ₼", dec=0, year=None, src="dsk_open_data", lead=None):
        Y = year or EY
        vals = [None] * N
        for i in range(N):
            if owner[i] >= 0 and water[i] == 0 and county[i] >= 0:
                vals[i] = ((U.get(CODES[county[i]]) or {}).get("econ") or {}).get(key + "_pc")
        unit_vals = {u["code"]: (u["econ"] or {}).get(key + "_pc") for u in units}
        lo_, hi_ = nice(pct(list(unit_vals.values()), 0.05), scale), nice(pct(list(unit_vals.values()), 0.95), scale)
        if dec:
            lo_, hi_ = round(pct(list(unit_vals.values()), 0.05), dec), round(pct(list(unit_vals.values()), 0.95), dec)
        fv = (lambda x: f"{x:.{dec}f}".replace(".", ",")) if dec else (lambda x: fmt_int(round(x)))
        over = [name_of[c] for c, v in sorted(unit_vals.items(), key=lambda kv: -(kv[1] or 0)) if v is not None and v > hi_]
        nat_v = nat_econ.get(key + "_pc")
        lenses.append({
            "id": lid, "group": group, "name": name, "icon": icon, "emoji": emoji,
            "unit": unit_txt or f"₼ {per}, {Y}", "format": fmt, "scale": scale,
            "domain": [lo_, hi_] if dec else [int(lo_), int(hi_)], "ramp": OD_DARK,
            "higher_is": higher, "source": src, "tag": "estimate", **({"year": Y} if year else {}),
            "description": (f"{head}, {Y}, {noun}. CenPo hesablamasıdır: {method} ÷ DSK-nın əhalisi ({DSK_DATE})"
                            + (" ÷ 12" if PER_CAPITA[key] == 12 else "") + "; DSK-nın açıq datasında şəhər və rayonlar üzrə "
                            "adambaşına rəqəm yoxdur."
                            + (f" Ölkə üzrə {fv(nat_v)}{sym}." if nat_v else "") + extra
                            + f" Rənglər şəhər və rayonların 5–95 faizil aralığını ({fv(lo_)}–{fv(hi_)}{sym}) "
                            "əhatə edir" + (f"; daha yüksək olanlar ({', '.join(over)}) son rənglə çəkilir." if over else ".")),
            "note": (nmr if lead is None else lead) + pc_note,
            "values": vals,
        })

    if "income" in ECON["keys"]:
        pc_lens("income", "income", "Adambaşına gəlir", "y-gold", "🪙", "ayda", "linear", "good",
                "Əhalinin gəlirləri adambaşına, ayda", "DSK-nın gəlirlər cəmi (açıq data, cədvəl DT_BA_362)")
    if "trade" in ECON["keys"]:
        pc_lens("trade", "trade", "Adambaşına pərakəndə ticarət", "i-retail", "🛍️", "ildə", "linear", "neutral",
                "Pərakəndə ticarət dövriyyəsi adambaşına", "DSK-nın dövriyyə cəmi (açıq data, cədvəl DT_BG_025)")
    if "investment" in ECON["keys"]:
        pc_lens("investment", "investment", "Adambaşına investisiya", "i-construction", "🏗️", "ildə", "log", "neutral",
                "Əsas kapitala yönəldilmiş investisiyalar adambaşına",
                "DSK-nın investisiya cəmi (açıq data, hər ərazi üçün ayrıca cədvəl, DT_BE_039–118)",
                extra=" Bir böyük layihə kiçik rayonun rəqəmini bir neçə dəfə artırır, ona görə rəqəm ildən-ilə kəskin dəyişir;"
                      " şkala loqarifmikdir.")
    if "industry" in ECON["keys"]:
        pc_lens("industry", "industry", "Adambaşına sənaye məhsulu", "i-manufacturing", "🏭", "ildə", "log", "neutral",
                "Sənaye məhsulunun (işlərin, xidmətlərin) həcmi adambaşına",
                "DSK-nın sənaye məhsulu cəmi (açıq data, cədvəl DT_BC_019)", group="industry",
                extra=" Hasilat sənayesi (neft və qaz) rəqəmi kəskin artırır, ona görə şkala loqarifmikdir.")
    if "firms" in ECON["keys"]:
        pc_lens("firms", "firms", "Sənaye müəssisələri", "d-industrial-zone", "🏗️", "10 000 nəfərə", "linear", "neutral",
                "Fəaliyyət göstərən sənaye müəssisələrinin sayı 10 000 nəfərə",
                "DSK-nın müəssisə sayı (açıq data, cədvəl DT_BC_018)", group="industry", fmt="float",
                unit_txt=f"10 000 nəfərə, {EY}", noun="vahidlə", sym="", dec=1)
    if "pupils" in ECON["keys"]:
        pc_lens("pupils", "pupils", "Şagirdlər, 1000 nəfərə", "w-university", "🎓", "1000 nəfərə", "linear", "neutral",
                "Ümumi təhsil müəssisələrində təhsilalanlar 1000 nəfərə",
                "DSK-nın təhsilalanların sayı (açıq data, cədvəl DT_AC_127, T002; tədris ilinin əvvəlinə)", group="knowledge",
                unit_txt=f"nəfər 1000 nəfərə, {EY}", noun="nəfərlə", sym="")
    if "libraries" in ECON["extra_keys"]:
        CY = KEY_YEAR["libraries"]
        pc_lens("libraries", "libraries", "Kütləvi kitabxanalar, 10 000 nəfərə", "y-culture", "📚", "10 000 nəfərə", "linear", "neutral",
                "Kütləvi kitabxanaların sayı 10 000 nəfərə", "DSK-nın kitabxana sayı (açıq data, cədvəl DT_AE_045)", group="culture",
                fmt="float", unit_txt=f"10 000 nəfərə, {CY}", noun="vahidlə", sym="", dec=1, year=CY, src="dsk_culture")
        pc_lens("bookfund", "bookfund", "Kitabxana fondu, adambaşına", "y-culture", "📖", "adambaşına", "linear", "neutral",
                "Kütləvi kitabxanaların fondu adambaşına", "DSK-nın kitabxana fondu, min nüsxə (açıq data, cədvəl DT_AE_045, T002)",
                group="culture", fmt="float", unit_txt=f"nüsxə adambaşına, {CY}", noun="nüsxə ilə", sym="", dec=1, year=CY, src="dsk_culture")
        pc_lens("clubs", "clubs", "Klub müəssisələri, 10 000 nəfərə", "i-arts", "🎭", "10 000 nəfərə", "linear", "neutral",
                "Klub müəssisələrinin sayı 10 000 nəfərə", "DSK-nın klub müəssisələrinin sayı (açıq data, cədvəl DT_AE_046, T002)",
                group="culture", fmt="float", unit_txt=f"10 000 nəfərə, {CY}", noun="vahidlə", sym="", dec=1, year=CY, src="dsk_culture")
    if "doctors" in ECON["extra_keys"]:
        HY = KEY_YEAR["doctors"]
        HEALTH_GAP = ("Qarabağ və Şərqi Zəngəzurda əhali azdır və DSK-nın rəqəmi rayona aid edilən əhaliyə görə hesablanıb, ona görə "
                      "rəqəm kəskin dəyişə bilər. Xankəndi üçün çarpayı rəqəmi yoxdur, Ağdərə üçün heç bir rəqəm yoxdur.")
        for key, lid, nm, icon, emoji, what, unit_noun in (
                ("doctors", "doctors", "Həkimlər, 10 000 nəfərə", "i-health", "🩺", "Həkimlərin sayı", "nəfər"),
                ("nurses", "nurses", "Orta tibb işçiləri, 10 000 nəfərə", "i-health", "💉", "Orta tibb işçilərinin sayı", "nəfər"),
                ("beds", "beds", "Xəstəxana çarpayıları, 10 000 nəfərə", "i-health", "🛏️", "Xəstəxana çarpayılarının sayı", "çarpayı")):
            hv = [None] * N
            for i in range(N):
                if owner[i] >= 0 and water[i] == 0 and county[i] >= 0:
                    hv[i] = (((U.get(CODES[county[i]]) or {}).get("econ") or {}).get(key))
            uvals = [(u["econ"] or {}).get(key) for u in units]
            uvals = [v for v in uvals if v is not None]
            hlo, hhi = math.floor(pct(uvals, 0.05)), math.ceil(pct(uvals, 0.95))
            nat_h = nat_econ.get(key)
            over_h = [u for u in units if (u["econ"] or {}).get(key) is not None and u["econ"][key] > hhi]
            over_h = ", ".join(u["name"] for u in sorted(over_h, key=lambda u: -u["econ"][key])[:5])
            fh = lambda x: f"{x:.1f}".replace(".", ",") if x < 10 else fmt_int(round(x))  # noqa: E731
            lenses.append({
                "id": lid, "group": "health", "name": nm, "icon": icon, "emoji": emoji,
                "unit": f"{unit_noun} 10 000 nəfərə, {HY}", "format": "float", "scale": "linear", "domain": [hlo, hhi], "ramp": OD_DARK,
                "higher_is": "neutral", "source": "dsk_health", "tag": "official", "year": HY,
                "description": (f"{what} əhalinin 10 000 nəfərinə, 01.01.{HY} vəziyyətinə. Rəqəm DSK-nındır (açıq data, cədvəl DT_AF_045); "
                                "CenPo özü hesablamır. " + (f"Ölkə üzrə {fh(nat_h)}. " if nat_h else "")
                                + f"Rənglər şəhər və rayonların 5–95 faizil aralığını ({hlo}–{hhi}) əhatə edir"
                                + (f"; daha yüksək olanlar ({over_h}) son rənglə çəkilir." if over_h else ".")),
                "note": HEALTH_GAP, "values": hv,
            })
    if "agri" in ECON["extra_keys"]:
        AY = KEY_YEAR["agri"]
        AGRI_GAP = "DSK Xankəndi üçün kənd təsərrüfatı rəqəmi vermir; Ağdərə üçün 2023-cü il rəqəmi yoxdur, 2024-cü il rəqəmi var."
        pc_lens("agri", "agri", "Adambaşına kənd təsərrüfatı məhsulu", "i-agriculture", "🌾", "ildə", "log", "neutral",
                "Kənd təsərrüfatının ümumi məhsulu (bitkiçilik və heyvandarlıq) adambaşına",
                "DSK-nın kənd təsərrüfatı ümumi məhsulu cəmi (faktiki qiymətlərlə; \"Azərbaycanın kənd təsərrüfatı\" məcmuəsi, 2025, cədvəl 2.2)",
                group="agri", year=AY, src="dsk_agriculture", lead=AGRI_GAP,
                extra=f" Ölkə rəqəminə şəhər və rayonlara aid edilməyən məhsul da daxildir (təxminən {UNALLOC} faiz); ona görə şəhər və rayonların cəmi ölkə cəmindən azdır."
                      " Bakı və şəhərlərdə rəqəm kiçikdir, çünki əhali çoxdur, torpaq azdır; şkala loqarifmikdir.")
        cv = [None] * N
        for i in range(N):
            if owner[i] >= 0 and water[i] == 0 and county[i] >= 0:
                e = ((U.get(CODES[county[i]]) or {}).get("econ") or {})
                if e.get("agri") and e.get("crop") is not None:
                    cv[i] = round(e["crop"] / e["agri"] * 100, 1)
        uc = [round(u["econ"]["crop"] / u["econ"]["agri"] * 100, 1) for u in units if (u["econ"] or {}).get("agri") and u["econ"].get("crop") is not None]
        clo, chi = int(math.floor(pct(uc, 0.05) / 5) * 5), int(math.ceil(pct(uc, 0.95) / 5) * 5)
        nat_c = round(nat_econ["crop"] / nat_econ["agri"] * 100, 1)
        lenses.append({
            "id": "cropshare", "group": "agri", "name": "Bitkiçiliyin payı", "icon": "l-farmland", "emoji": "🌱",
            "unit": f"%, {AY}", "format": "rate", "scale": "linear", "domain": [clo, chi], "ramp": OD_DARK,
            "higher_is": "neutral", "source": "dsk_agriculture", "tag": "estimate", "year": AY,
            "description": (f"Kənd təsərrüfatının ümumi məhsulunda bitkiçiliyin payı, {AY}, faizlə; qalanı heyvandarlıqdır. CenPo hesablamasıdır: "
                            "DSK-nın bitkiçilik məhsulu ÷ ümumi məhsul (\"Azərbaycanın kənd təsərrüfatı\" məcmuəsi, 2025, cədvəl 2.2); "
                            f"hər iki rəqəm DSK-nındır. Ölkə üzrə {fmt1(nat_c)}%. Rənglər şəhər və rayonların 5–95 faizil aralığını "
                            f"({clo}–{chi}%) əhatə edir."),
            "note": AGRI_GAP.strip(), "values": cv,
        })
ev = [elev[i] if (owner[i] >= 0 and water[i] == 0) else None for i in range(N)]
lenses.append({
    "id": "elev", "group": "land", "name": "Hündürlük", "icon": "l-elev", "emoji": "⛰️", "unit": "m",
    "format": "int", "scale": "linear", "domain": [-28, 3000], "ramp": OD_DARK, "higher_is": "neutral",
    "source": "nasa_gebco", "tag": "open",
    "description": "Altıbucaqlının orta hündürlüyü, dəniz səviyyəsindən metrlə. NASA Visible Earth (GEBCO_08, 1′) üzrə hər altıbucaqlıda 81 nöqtə ölçülür; dəniz səviyyəsinə yaxın düzənliklər ETOPO1 (10′) ilə dəqiqləşdirilir. Şkala −28 m ilə 3 000 m arasıdır; daha yüksək altıbucaqlılar son rənglə çəkilir.",
    "note": "Təxmini: 1′ (≈1,5–1,9 km) şəbəkə, 8 bitlik mənbə (pillə ≈ 25 m).",
    "values": ev,
})
groups = ([{"id": "people", "name": "Əhali"}] + ([{"id": "prosperity", "name": "İqtisadiyyat"}] if ECON else [])
          + [{"id": g, "name": nm} for g, nm in (("industry", "Sənaye"), ("knowledge", "Təhsil"), ("agri", "Kənd təsərrüfatı"), ("health", "Səhiyyə"), ("culture", "Mədəniyyət")) if any(l["group"] == g for l in lenses)]
          + [{"id": "land", "name": "Torpaq"}])
# Time axis: only for lenses whose figure is DSK's own level or rate for each year (wage, unemployment, health rates), so a
# past year needs no population estimate. Per-person lenses are CenPo calculations on the 2026 population and get no axis.
SERIES_KEYS = {"wage": "wage", "unemployment": "unemployment", "doctors": "doctors", "nurses": "nurses", "beds": "beds"}
if ECON:
    for _l in lenses:
        _k = SERIES_KEYS.get(_l["id"])
        if not _k:
            continue
        _yrs = sorted({int(y) for e in ECON["units"].values() for y in (e.get(_k) or {})})
        if len(_yrs) < 2:
            continue
        _l["series"] = {"years": _yrs, "units": {c: [(e.get(_k) or {}).get(y) for y in _yrs]
                                                 for c, e in ECON["units"].items() if e.get(_k)}}
        assert _l["series"]["units"], _l["id"]
json.dump({"vintage": dsk["vintage"] if dsk else "Prototip", "groups": groups, "lenses": lenses},
          open(DATA / "lenses.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

# --- sources.json ---------------------------------------------------------------------------------------------------------
sources = [
    {"id": "dsk", "title": "Ərazi, əhalinin sayı və sıxlığı (iqtisadi rayonlar və inzibati ərazi vahidləri üzrə), cədvəl 2.4",
     "publisher": "Azərbaycan Respublikasının Dövlət Statistika Komitəsi", "homepage": "https://www.stat.gov.az/source/demoqraphy/ap/",
     "license": "DSK-nın istifadə şərtləri", "vintage": f"{DSK_DATE}; 2019-cu il siyahıyaalması" if dsk else "gözlənilir",
     "description": ("Hər şəhər və rayonun ərazisi (Xəzərdəki adalar daxil), 2019-cu il siyahıyaalmasına və 2026-cı ilin əvvəlinə əhalisi, əhali sıxlığı. "
                     "Panellərdəki bütün əhali rəqəmləri, Əhali sıxlığı və Əhali dəyişikliyi linzaları bu cədvəldəndir. "
                     "Qarabağ və Şərqi Zəngəzur rayonlarında rəqəm DSK-nın həmin rayona aid etdiyi əhalidir.") if dsk else "Bu cədvəl hələ əlavə edilməyib.",
     "used_for": ["Əhali", "Ərazi", "Əhali sıxlığı", "Əhali dəyişikliyi"], "tag": "official",
     "files": [{"file": "2_4en.xls", "url": "https://www.stat.gov.az/source/demoqraphy/ap/en/2_4en.xls", "retrieved": "2026-12-06" if k in ("industry", "firms", "pupils") else "2026-12-04"}] if dsk else []},
    {"id": "decree_2021", "title": "Azərbaycan Respublikasında iqtisadi rayonların yeni bölgüsü haqqında Fərman",
     "publisher": "Azərbaycan Respublikasının Prezidenti", "homepage": "https://www.taxes.gov.az/az/post/1447",
     "license": "Rəsmi sənəd", "vintage": "07.07.2021",
     "description": "14 iqtisadi rayon və onlara daxil olan şəhər və rayonlar. Xəritədəki bölgü bu Fərmanın 1-ci bəndinə uyğundur; 2023-cü ildə bərpa olunmuş Ağdərə rayonu DSK cədvəlində Qarabağ iqtisadi rayonundadır.",
     "used_for": ["İqtisadi rayonlar"], "tag": "official", "files": []},
    *([{"id": "dsk_open_data",
        "title": "DSK açıq data: əmək haqqı, işsizlik, əhalinin gəlirləri, pərakəndə ticarət, investisiyalar, sənaye, ümumi təhsil (iqtisadi rayonlar və inzibati ərazi vahidləri üzrə)",
        "publisher": "Azərbaycan Respublikasının Dövlət Statistika Komitəsi", "homepage": "https://opendata.az/",
        "license": "CC0 (opendata.az)", "vintage": f"{ECON['years'][0]}–{EY}; 04–06.12.2026-da endirilib",
        "description": ("DSK-nın açıq data API-sindən: " + "; ".join(f"{dsk_econ.TABLES[k]} — {dsk_econ.TITLES[dsk_econ.TABLES[k]]}" for k in ECON["keys"])
                        + ". API-nin JSON cavabı CSV-yə çevrilib, rəqəmlər dəyişməyib: hər DSK bəndi bir sətirdir (ad və illər üzrə "
                        "qiymət); investisiya üçün hər ərazinin cədvəlindən bir sətir. Naxçıvan Muxtar Respublikası yalnız ümumi rəqəmlə verilir."),
        "used_for": ["Orta aylıq əmək haqqı", "İşsizlik səviyyəsi"]
                    + (["Adambaşına gəlir", "Adambaşına pərakəndə ticarət", "Adambaşına investisiya", "Panellərdə İqtisadiyyat"]
                       if "investment" in ECON["keys"] else [])
                    + [nm for k, nm in (("industry", "Adambaşına sənaye məhsulu"), ("firms", "Sənaye müəssisələri"),
                                        ("pupils", "Şagirdlər, 1000 nəfərə")) if k in ECON["keys"]],
        "tag": "official",
        "files": [{"file": f"api/{f.name}", "url": dsk_econ.url(k), "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                   "retrieved": "2026-12-06" if k in ("industry", "firms", "pupils") else "2026-12-04"} for k, f in zip(ECON["keys"], ECON["files"])]}]
      if ECON else []),
    *([{"id": "dsk_agriculture",
        "title": "Azərbaycanın kənd təsərrüfatı, 2025 (DSK illik statistik məcmuəsi), cədvəl 2.2: kənd təsərrüfatının ümumi məhsulu, şəhər və rayonlar üzrə",
        "publisher": "Azərbaycan Respublikasının Dövlət Statistika Komitəsi", "homepage": dsk_econ.AGRI_PDF,
        "license": "DSK rəsmi statistik nəşri", "vintage": f"{min(KEY_YEAR.values()) - 1}–{KEY_YEAR['agri']}; 06.12.2026-da götürülüb",
        "description": ("DSK-nın məcmuəsinin (PDF) \"Regionlar üzrə data\" bölməsindəki cədvəl 2.2, \"Kənd təsərrüfatının ümumi məhsulu, faktiki "
                        "qiymətlərlə, min manat\": cəmi, bitkiçilik və heyvandarlıq, 2023 və 2024, 75 şəhər və rayon, 13 iqtisadi rayon, ölkə. "
                        "Bu cədvəl DSK-nın açıq data API-sində yoxdur. Üç sütun PDF-dən CSV-yə köçürülüb, rəqəmlər dəyişməyib; hər sətirdə "
                        "cəmi = bitkiçilik + heyvandarlıq, hər iqtisadi rayonun cəmi onun şəhər və rayonlarının cəminə bərabərdir "
                        "(yoxlanılıb). Şəhər və rayonların cəmi ölkə cəmindən azdır: fərq ərazi vahidlərinə aid edilməyən məhsuldur. "
                        "Xankəndi üçün DSK rəqəm vermir (…), Ağdərə üçün 2023 yoxdur."),
        "used_for": ["Adambaşına kənd təsərrüfatı məhsulu", "Bitkiçiliyin payı"], "tag": "official",
        "files": [{"file": f"api/{f.name}", "url": dsk_econ.AGRI_PDF, "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                   "retrieved": "2026-12-06"} for f in ECON["extra_files"] if f.name.startswith("AGRI")]}]
      if ECON and "agri" in ECON["extra_keys"] else []),
    *([{"id": "dsk_health", "title": dsk_econ.HEALTH_TABLE[2], "publisher": "Azərbaycan Respublikasının Dövlət Statistika Komitəsi",
        "homepage": dsk_econ.HEALTH_TABLE[1], "license": "CC0 (opendata.az)", "vintage": f"2025–{KEY_YEAR['doctors']}; 06.12.2026-da endirilib",
        "description": ("DSK açıq data API-si, cədvəl DT_AF_045: həkimlər, orta tibb işçiləri, xəstəxana çarpayıları, əhalinin 10 000 nəfərinə düşən "
                        "göstəricilər, 01.01.2025 və 01.01.2026, 75 şəhər və rayon, 14 iqtisadi rayon, ölkə. DSK hesablanmış rəqəmi özü verir, CenPo "
                        "dəyişmir. Xankəndi üçün çarpayı rəqəmi, Ağdərə üçün heç bir rəqəm yoxdur."),
        "used_for": ["Həkimlər, 10 000 nəfərə", "Orta tibb işçiləri, 10 000 nəfərə", "Xəstəxana çarpayıları, 10 000 nəfərə"], "tag": "official",
        "files": [{"file": f"api/{f.name}", "url": dsk_econ.HEALTH_TABLE[1], "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                   "retrieved": "2026-12-06"} for f in ECON["extra_files"] if f.name.startswith("DT_AF_045")]}]
      if ECON and "doctors" in ECON["extra_keys"] else []),
    *([{"id": "dsk_culture", "title": dsk_econ.CULTURE_TABLE[2], "publisher": "Azərbaycan Respublikasının Dövlət Statistika Komitəsi",
        "homepage": dsk_econ.CULTURE_TABLE[1], "license": "CC0 (opendata.az)", "vintage": f"2024–{KEY_YEAR['libraries']}; 06.12.2026-da endirilib",
        "description": ("DSK açıq data API-si, cədvəllər DT_AE_045 (kütləvi kitabxanalar: sayı, fond) və DT_AE_046 (klub müəssisələri): ilin sonuna, "
                        "75 şəhər və rayon, iqtisadi rayonlar, ölkə. Say DSK-nındır; adambaşına rəqəmi CenPo DSK-nın əhalisinə bölərək hesablayır. "
                        "Qarabağ və Şərqi Zəngəzurda DSK-nın rəqəmi əhalisi az olan və ya əhalisi rayona aid edilən vahidləri əhatə edir, "
                        "ona görə orada adambaşına rəqəm verilmir. Pirallahı kitabxana rəqəmi yoxdur, Ağdərə üçün heç bir rəqəm yoxdur."),
        "used_for": ["Kütləvi kitabxanalar, 10 000 nəfərə", "Kitabxana fondu, adambaşına", "Klub müəssisələri, 10 000 nəfərə"], "tag": "official",
        "files": [{"file": f"api/{f.name}", "url": dsk_econ.CULTURE_TABLE[1], "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                   "retrieved": "2026-12-06"} for f in ECON["extra_files"] if f.name.startswith("DT_AE_")]}]
      if ECON and "libraries" in ECON["extra_keys"] else []),
    *([{"id": "cenpo_per_capita", "title": "Adambaşına gəlir, ticarət, investisiya, sənaye və təhsil göstəriciləri (CenPo hesablaması)",
        "publisher": "CenPo", "homepage": "https://github.com/CENPO-CenterOfPower/cenpo", "license": "CC BY 4.0",
        "vintage": f"{EY}; əhali {DSK_DATE}",
        "description": (f"DSK-nın açıq datasında şəhər və rayonlar üzrə adambaşına rəqəm yoxdur, ona görə CenPo onu iki rəsmi rəqəmdən "
                        f"hesablayır: DSK-nın illik cəmi ({EY}; əhalinin gəlirləri, pərakəndə ticarət dövriyyəsi, əsas kapitala investisiyalar) "
                        f"÷ DSK-nın {DSK_DATE} vəziyyətinə əhalisi; gəlir 12-yə bölünür (ayda), qalanları illikdir. DSK adambaşına "
                        "rəqəmləri ilin orta əhalisinə bölür; ilin sonundakı əhali ilə fərq adətən 1%-dən azdır. Naxçıvan MR-in "
                        "vahidləri MR-in rəqəmini göstərir. " + pc_note.strip()
                        + " Bu iki iqtisadi rayon üzrə də adambaşına rəqəm verilmir."
                        + (" Sənaye məhsulu (DT_BC_019) adambaşına, sənaye müəssisələrinin sayı (DT_BC_018) 10 000 nəfərə, ümumi təhsildə "
                           "təhsilalanlar (DT_AC_127) 1000 nəfərə hesablanır; onlar da illikdir." if "industry" in ECON["keys"] else "")),
        "used_for": ["Adambaşına gəlir", "Adambaşına pərakəndə ticarət", "Adambaşına investisiya", "Adambaşına sənaye məhsulu",
                     "Sənaye müəssisələri", "Şagirdlər, 1000 nəfərə"]
                    + (["Adambaşına kənd təsərrüfatı məhsulu"] if "agri" in ECON["extra_keys"] else [])
                    + (["Kütləvi kitabxanalar, 10 000 nəfərə", "Kitabxana fondu, adambaşına", "Klub müəssisələri, 10 000 nəfərə"]
                       if "libraries" in ECON["extra_keys"] else []), "tag": "estimate",
        "files": []}]
      if ECON and "investment" in ECON["keys"] else []),
    *([{"id": "official_boundaries", "title": BOUNDARY.get("title") or "İnzibati-ərazi vahidlərinin sərhədləri",
        "publisher": BOUNDARY.get("publisher"), "homepage": BOUNDARY.get("url"),
        "license": BOUNDARY.get("license") or "Təchizatçı ilə razılaşdırılmış şərtlər",
        "vintage": BOUNDARY.get("date") or BOUNDARY.get("ingested"),
        "description": "Şəhər və rayonların sərhədləri, ölkə konturu və sahil xətti. Hər vahidin sahəsi DSK-nın rəsmi ərazi "
                       "rəqəmi ilə avtomatik tutuşdurulub (ingest_official.py)." + area_diff_text(BOUNDARY),
        "used_for": ["Sərhədlər", "Sahil xətti"], "tag": "official",
        "files": [{"file": BOUNDARY.get("file"), "sha256": BOUNDARY.get("sha256"), "retrieved": BOUNDARY.get("ingested")}]}]
      if BOUNDARY else []),
    *([{"id": "etsn_places", "title": "Azərbaycanın şəhərləri və inzibati ərazi vahidləri (Geodeziya və Kartoqrafiya Agentliyi)",
        "publisher": "Azərbaycan Respublikasının Ekologiya və Təbii Sərvətlər Nazirliyi",
        "homepage": "https://opendata.az/@azerbaycan-respublikasinin-ekologiya-ve-tebii-servetler-nazirliyi/azerbaycanin-seherleri-ve-inzibati-erazi-vahidleri",
        "license": "CC BY (opendata.az)", "vintage": "22.07.2025",
        "description": (f"{fmt_int(sum(PLACES['counts'].values()))} yaşayış məntəqəsi ({fmt_int(PLACES['counts'].get('şəhər', 0))} şəhər, "
                        f"{fmt_int(PLACES['counts'].get('qəsəbə', 0))} qəsəbə, {fmt_int(PLACES['counts'].get('kənd', 0))} kənd) "
                        "rəsmi adları ilə. Xəritədə hələlik ")
                       + ", ".join(PLACES["centres"]) + " rayonunun mərkəzi bu siyahıdandır (GeoNames-də yoxdur).",
        "used_for": ["Rayon mərkəzləri"], "tag": "official",
        "files": [{"file": PLACES["file"], "sha256": PLACES["sha256"], "retrieved": "2026-12-06" if k in ("industry", "firms", "pupils") else "2026-12-04"}]}]
      if PLACES else []),
    {"id": "natural_earth", "title": "Natural Earth 1:10m: ölkələr, inzibati vahidlər, göllər, çaylar, şəhər əraziləri",
     "publisher": "Natural Earth", "homepage": "https://www.naturalearthdata.com/", "license": "İctimai mülkiyyət",
     "vintage": "v5.1",
     "description": ("Qonşu ölkələr, göllər, çaylar və şəhər əraziləri. Sərhədlər rəsmi mənbədəndir." if BOUNDARY else
                     "Ölkə və rayon konturları, sahil xətti, göllər, çaylar və şəhər əraziləri. Prototip üçündür, rəsmi sərhəd datası deyil. "
                     "Natural Earth-in adları köhnədir və burada rəsmi adlarla əvəz olunub. 2023-cü ildə bərpa olunmuş Ağdərə rayonu bu konturlarda yoxdur."),
     "used_for": (["Qonşu ölkələr", "Göllər", "Çaylar", "Şəhər əraziləri"] if BOUNDARY else
                  ["Sərhədlər", "Sahil və göllər", "Çaylar", "Şəhər əraziləri"]), "tag": "open", "files": []},
    {"id": "nasa_gebco", "title": "NASA Visible Earth: Topography (GEBCO_08 əsasında, 21600×10800)",
     "publisher": "NASA Earth Observatory · GEBCO", "homepage": "https://visibleearth.nasa.gov/", "license": "İctimai mülkiyyət",
     "vintage": "2008",
     "description": "Qurunun hündürlüyü 1′ şəbəkədə, 8 bitlik şəkil kimi (0 = dəniz səviyyəsi, 255 = 6 400 m). Pillə ölçüsü ETOPO1 ilə yoxlanılıb (24,4–24,9 m).",
     "used_for": ["Relyef", "Hündürlük"], "tag": "open", "files": []},
    {"id": "etopo1", "title": "ETOPO1 (buz səthi), 10′ şəbəkə",
     "publisher": "NOAA NCEI · Fatiando a Terra", "homepage": "https://doi.org/10.7289/V5C8276M", "license": "İctimai mülkiyyət",
     "vintage": "2009 (10′ versiya 2021)",
     "description": "Xəzərin dərinliyi və dəniz səviyyəsinə yaxın düzənliklərin dəqiqləşdirilməsi.",
     "used_for": ["Xəzərin dərinliyi", "Aran düzənlikləri"], "tag": "open", "files": []},
    {"id": "geonames", "title": "GeoNames: şəhər və rayon mərkəzlərinin koordinatları", "publisher": "GeoNames",
     "homepage": "https://www.geonames.org/", "license": "CC BY 4.0", "vintage": "2025",
     "description": "Şəhər və rayon mərkəzlərinin yeri. Adlar rəsmi Azərbaycan adları ilə yazılıb.",
     "used_for": ["Şəhərlərin yeri"], "tag": "open", "files": []},
    {"id": "usaciv", "title": "usaciv: xəritə mühərriki", "publisher": "Andrej Karpathy",
     "homepage": "https://github.com/karpathy/usaciv", "license": "MIT", "vintage": "2026",
     "description": "Altıbucaqlı xəritənin çəkilməsi, kamera, linzalar və panellər bu açıq mənbəli mühərrikdən uyğunlaşdırılıb.",
     "used_for": ["Xəritə mühərriki"], "tag": "open", "files": []},
]
json.dump(sources, open(DATA / "sources.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print("states", len(states), "units", len(units), "cities", [(c["name"], c["population"]) for c in cities])
print("lenses", [(l["id"], l.get("domain")) for l in lenses])
print("group density", group_density, "group change", group_change)
print("nation", nation["nation"]["population"], nation["nation"]["area_km2"])
