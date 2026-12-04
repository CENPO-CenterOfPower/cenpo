"""Static pages for search engines, AI crawlers and sharing.

One page per city/rayon (75) and economic region (13; Bakı is both and keeps its city page) in Azerbaijani and English,
plus indexes, rankings, facts, an open-data page, CSV downloads, sitemap.xml, robots.txt and llms.txt. Everything is
generated from web/data/*.json, so the pages say exactly what the map says, with the same "Rəsmi" / "Təxmin" tags.

    python3 -I pipeline/build_pages.py web      # pages, CSVs, sitemap, robots, llms.txt, build/og-cards.json
    node pipeline/og_cards.mjs web              # share images listed in build/og-cards.json (Playwright)
    node pipeline/posters.mjs web               # /az/ and /en/ previews (og/<lang>/landing.jpg) and map posters

The map app keeps "/"; pages live under /az/ and /en/.
"""

from __future__ import annotations

import csv
import html
import json
import math
import re
import sys
from pathlib import Path

SITE = "https://cenpo.com"
WEB = Path(sys.argv[1] if len(sys.argv) > 1 else "web")
ROOT = WEB.parent
DATA = WEB / "data"
OUT_CARDS = ROOT / "build" / "og-cards.json"
LANGS = ("az", "en")
NBSP = " "

U = json.loads((DATA / "units.json").read_text(encoding="utf-8"))
UNITS = U["units"]
STATES = json.loads((DATA / "states.json").read_text(encoding="utf-8"))
NATION = json.loads((DATA / "nation.json").read_text(encoding="utf-8"))
NAT = NATION["nation"]
_SRC = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
SOURCES = {s["id"]: s for s in (_SRC["sources"] if isinstance(_SRC, dict) else _SRC)}
WORLD = json.loads((DATA / "world.json").read_text(encoding="utf-8"))
DSK_DATE = U["date"]                      # 01.01.2026
EY = (NAT.get("econ") or {}).get("year")  # 2025
BUILT = NATION["cenpo"].get("built", "")
BOUND = NATION["cenpo"].get("boundaries") or {}
BY_CODE = {u["code"]: u for u in UNITS}
BY_FIPS = {s["fips"]: s for s in STATES}
NU = len(UNITS)

# --------------------------------------------------------------------------------------------------------------------
# names, slugs, numbers

FOLD = str.maketrans({"ə": "e", "Ə": "e", "ı": "i", "I": "i", "İ": "i", "ş": "s", "Ş": "s", "ç": "c", "Ç": "c",
                      "ğ": "g", "Ğ": "g", "ö": "o", "Ö": "o", "ü": "u", "Ü": "u"})


def slugify(s: str) -> str:
    s = s.translate(FOLD).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def en_name(u) -> str:
    n = re.sub(r"\s*-\s*total$", "", u["name_en"]).strip()
    n = re.sub(r"\s+(city|district|region)$", "", n, flags=re.I)
    return n


def en_full(u) -> str:
    return en_name(u) if u["kind"] == "şəhər" else f"{en_name(u)} District"


def az_full(u) -> str:
    return u["full"]


def region_az(s) -> str:
    return s["full"]                       # "Şəki–Zaqatala iqtisadi rayonu"


def region_en(s) -> str:
    return f"{s['name_en']} economic region"


UNIT_SLUG = {"az": {u["code"]: slugify(u["name"]) for u in UNITS}, "en": {u["code"]: slugify(en_name(u)) for u in UNITS}}
REGION_SLUG = {"az": {s["fips"]: slugify(s["name"]) for s in STATES}, "en": {s["fips"]: slugify(s["name_en"]) for s in STATES}}
for lang in LANGS:
    assert len(set(UNIT_SLUG[lang].values())) == NU, f"duplicate {lang} unit slugs"
    assert len(set(REGION_SLUG[lang].values())) == len(STATES), f"duplicate {lang} region slugs"
BAKU_FIPS = "01"  # Bakı is a city and an economic region at once: the city page serves both

PATHS = {
    "az": {"index": "/az/", "region": "/az/iqtisadi-rayon/{}/", "rank": "/az/reytinq/{}/", "facts": "/az/bilirdinizmi/",
           "data": "/az/aciq-data/"},
    "en": {"index": "/en/", "region": "/en/region/{}/", "rank": "/en/ranking/{}/", "facts": "/en/facts/",
           "data": "/en/data/"},
}


def unit_path(code, lang):
    return f"/{lang}/{UNIT_SLUG[lang][code]}/"


def region_path(fips, lang):
    if fips == BAKU_FIPS:
        return unit_path("AZ-BA", lang)
    return PATHS[lang]["region"].format(REGION_SLUG[lang][fips])


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def num(x, lang, d=0) -> str:
    if x is None:
        return "–"
    s = f"{x:,.{d}f}"
    if lang == "az":
        s = s.replace(",", "\x00").replace(".", ",").replace("\x00", NBSP)
    return s


def pct(x, lang, d=1, signed=False) -> str:
    """x as a fraction (0.026 → 2,6%) or, with already=True, a percent."""
    if x is None:
        return "–"
    v = x * 100
    s = num(abs(v), lang, d)
    sign = ("+" if v > 0.0005 else "−" if v < -0.0005 else "") if signed else ("−" if v < 0 else "")
    return f"{sign}{s}%"


def rate(x, lang, d=1) -> str:  # already a percent (5.2 → 5,2%)
    return "–" if x is None else f"{num(x, lang, d)}%"


# Azerbaijani suffixes follow the word's last vowel (vowel harmony)
def _last_vowel(word: str) -> str:
    for ch in reversed(word.lower()):
        if ch in "aıoueəiöü":
            return ch
    return "a"


def loc(word: str) -> str:   # locative: Bakıda, Şəkidə, Beyləqanda
    return word + ("da" if _last_vowel(word) in "aıou" else "də")


def cop(word: str) -> str:   # "is": Sumqayıtdır, Xankəndidədir, Quba rayonudur, Gədəbəydür
    v = _last_vowel(word)
    return word + {"a": "dır", "ı": "dır", "o": "dur", "u": "dur", "e": "dir", "ə": "dir", "i": "dir", "ö": "dür", "ü": "dür"}[v]


def dat_poss(word: str) -> str:  # dative after a possessive ending: rayonuna, şəhərinə
    return word + ("na" if _last_vowel(word) in "aıou" else "nə")


def azn(x, lang, d=0) -> str:
    return "–" if x is None else (f"{num(x, lang, d)}{NBSP}₼" if lang == "az" else f"{num(x, lang, d)}{NBSP}AZN")


def big_azn(x, lang) -> str:
    """x in manat → 55,6 mlrd ₼ / 55.6 bn AZN."""
    if x is None:
        return "–"
    a = abs(x)
    if a >= 1e9:
        v, u = x / 1e9, ("mlrd" if lang == "az" else "bn")
    elif a >= 1e6:
        v, u = x / 1e6, ("mln" if lang == "az" else "mn")
    else:
        v, u = x / 1e3, ("min" if lang == "az" else "k")
    d = 0 if abs(v) >= 100 else 1 if abs(v) >= 10 else 2
    return f"{num(v, lang, d)}{NBSP}{u}{NBSP}{'₼' if lang == 'az' else 'AZN'}"


def ordinal(n: int, lang: str) -> str:
    if lang == "en":
        suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{suf}"
    last = n % 10
    if last:
        suf = {1: "ci", 2: "ci", 3: "cü", 4: "cü", 5: "ci", 6: "cı", 7: "ci", 8: "ci", 9: "cu"}[last]
    elif n % 100:
        suf = {1: "cu", 2: "ci", 3: "cu", 4: "cı", 5: "ci", 6: "cı", 7: "ci", 8: "ci", 9: "cı"}[(n // 10) % 10]
    else:
        suf = "cü"
    return f"{n}-{suf}"


def year_az(y: int) -> str:  # "2025-ci", "2019-cu"
    return ordinal(y, "az")


# --------------------------------------------------------------------------------------------------------------------
# indicators: key, value getter, labels, tag, unit formatter, ranking slug

def e(u, k):
    return (u.get("econ") or {}).get(k)


def rl(u, k):
    return (u.get("relief") or {}).get(k)


IND = [
    # key, get, az label, en label, tag, fmt(v, lang), rank slugs (az, en), az desc, en desc
    ("population", lambda u: u.get("population"), "Əhali", "Population", "official",
     lambda v, l: num(v, l), ("ehali", "population"),
     f"Əhalinin sayı, {DSK_DATE} vəziyyətinə (DSK).", f"Population on {DSK_DATE.replace('.', '/', 2)} (DSK)."),
    ("density", lambda u: u.get("density"), "Əhalinin sıxlığı", "Population density", "official",
     lambda v, l: f"{num(v, l, 0 if v >= 100 else 1)}{NBSP}/km²", ("sixliq", "density"),
     "Km²-ə düşən əhali (DSK).", "People per km² (DSK)."),
    ("change", lambda u: u.get("change"), "Əhali dəyişikliyi, 2019→2026", "Population change, 2019→2026", "official",
     lambda v, l: pct(v, l, 1, signed=True), ("ehali-deyisikliyi", "population-change"),
     "2019-cu il siyahıyaalmasından 01.01.2026-ya qədər (DSK).", "From the 2019 census to 1 January 2026 (DSK)."),
    ("wage", lambda u: e(u, "wage"), f"Orta aylıq nominal əmək haqqı, {EY}", f"Average monthly nominal wage, {EY}", "official",
     lambda v, l: azn(v, l), ("emek-haqqi", "wages"),
     "DSK açıq data, cədvəl DT_AB_080.", "DSK open data, table DT_AB_080."),
    ("unemployment", lambda u: e(u, "unemployment"), f"İşsizlik səviyyəsi, {EY}", f"Unemployment rate, {EY}", "official",
     lambda v, l: rate(v, l), ("issizlik", "unemployment"),
     "DSK açıq data, cədvəl DT_AB_076.", "DSK open data, table DT_AB_076."),
    ("income_pc", lambda u: e(u, "income_pc"), f"Adambaşına gəlir, ayda, {EY}", f"Income per person, monthly, {EY}", "estimate",
     lambda v, l: azn(v, l), ("gelir", "income"),
     "CenPo hesablaması: əhalinin gəlirləri (DSK, DT_BA_362) ÷ əhali ÷ 12.",
     "CenPo calculation: population income (DSK, DT_BA_362) ÷ population ÷ 12."),
    ("trade_pc", lambda u: e(u, "trade_pc"), f"Adambaşına pərakəndə ticarət, ildə, {EY}", f"Retail trade per person, yearly, {EY}",
     "estimate", lambda v, l: azn(v, l), ("ticaret", "retail-trade"),
     "CenPo hesablaması: pərakəndə ticarət dövriyyəsi (DSK, DT_BG_025) ÷ əhali.",
     "CenPo calculation: retail trade turnover (DSK, DT_BG_025) ÷ population."),
    ("investment_pc", lambda u: e(u, "investment_pc"), f"Adambaşına investisiya, ildə, {EY}",
     f"Fixed-capital investment per person, yearly, {EY}", "estimate", lambda v, l: azn(v, l), ("investisiya", "investment"),
     "CenPo hesablaması: əsas kapitala investisiyalar (DSK, DT_BE_039–118) ÷ əhali.",
     "CenPo calculation: fixed-capital investment (DSK, DT_BE_039–118) ÷ population."),
    ("elev_mean", lambda u: rl(u, "elev_mean"), "Orta hündürlük", "Mean elevation", "estimate",
     lambda v, l: f"{num(v, l)}{NBSP}m", ("hundurluk", "elevation"),
     "Altıbucaqlılar üzrə orta (NASA/GEBCO 1′, ETOPO1).", "Mean over the map's hexagons (NASA/GEBCO 1′, ETOPO1)."),
]
IND_BY = {i[0]: i for i in IND}


def ranks_of(key):
    get = IND_BY[key][1]
    vals = sorted(((get(u), u["code"]) for u in UNITS if get(u) is not None), key=lambda t: -t[0])
    return {code: (i + 1, len(vals)) for i, (_, code) in enumerate(vals)}, vals


RANKS = {k: ranks_of(k) for k in IND_BY}

# --------------------------------------------------------------------------------------------------------------------
# hex geometry (pipeline/core/hexgrid.py, web/js/hex.js): pointy-top, odd-r offset, map km, y down

G = WORLD["grid"]
R, COLS = G["radius"], G["cols"]
W_HEX, H_HEX = math.sqrt(3) * R, 1.5 * R
OWNER, COUNTY, WATER = WORLD["owner"], WORLD["county"], WORLD["water"]
CODE_OF_COUNTY = [c["geoid"] for c in WORLD["counties"]]


def cx(i):
    r = i // COLS
    return W_HEX * ((i % COLS) + 0.5 * (r & 1))


def cy(i):
    return H_HEX * (i // COLS)


LAND = [i for i in range(len(OWNER)) if OWNER[i] >= 0 and WATER[i] == 0]
INLAND_WATER = [i for i in range(len(OWNER)) if OWNER[i] >= 0 and WATER[i] != 0]
CELLS = {}
for i in LAND:
    if COUNTY[i] >= 0:
        CELLS.setdefault(CODE_OF_COUNTY[COUNTY[i]], []).append(i)
X0 = min(cx(i) for i in LAND) - W_HEX
X1 = max(cx(i) for i in LAND) + W_HEX
Y0 = min(cy(i) for i in LAND) - R * 1.5
Y1 = max(cy(i) for i in LAND) + R * 1.5
VIEWBOX = f"{X0:.1f} {Y0:.1f} {X1 - X0:.1f} {Y1 - Y0:.1f}"
MAP_W = 640
MAP_H = round(MAP_W * (Y1 - Y0) / (X1 - X0))


def hex_path(cells, k=0.9):
    a, b = 0.8660254 * R * k, 0.5 * R * k
    tail = f"l0,{2 * b:.2f}l{-a:.2f},{b:.2f}l{-a:.2f},{-b:.2f}l0,{-2 * b:.2f}l{a:.2f},{-b:.2f}z"
    return "".join(f"M{cx(i) + a:.1f},{cy(i) - b:.1f}{tail}" for i in cells)


NEIGH = [[(1, 0), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1)], [(1, 0), (1, 1), (0, 1), (-1, 0), (0, -1), (1, -1)]]


def neighbours_of(code):
    out = set()
    for i in CELLS.get(code, []):
        c, r = i % COLS, i // COLS
        for dc, dr in NEIGH[r & 1]:
            j = (r + dr) * COLS + (c + dc)
            if 0 <= c + dc < COLS and 0 <= j < len(COUNTY) and COUNTY[j] >= 0 and WATER[j] == 0:
                other = CODE_OF_COUNTY[COUNTY[j]]
                if other != code:
                    out.add(other)
    return sorted(out, key=lambda c: -(BY_CODE[c].get("population") or 0))


def map_svg(unit_codes, region_codes=(), label=""):
    """Overlay drawn above /assets/az-hex.svg: the region's other units in Xəzər blue, the subject in Od."""
    reg = [i for c in region_codes if c not in unit_codes for i in CELLS.get(c, [])]
    own = [i for c in unit_codes for i in CELLS.get(c, [])]
    return (f'<svg class="hl" viewBox="{VIEWBOX}" role="img" aria-label="{esc(label)}" preserveAspectRatio="xMidYMid meet">'
            + (f'<path class="hl-reg" d="{hex_path(reg)}"/>' if reg else "")
            + (f'<path class="hl-own" d="{hex_path(own)}"/>' if own else "") + "</svg>")


def write_base_svg():
    land = hex_path(LAND)
    water = hex_path(INLAND_WATER)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VIEWBOX}">'
           f'<path fill="#23345f" d="{land}"/><path fill="#0d3f86" d="{water}"/></svg>\n')
    (WEB / "assets").mkdir(exist_ok=True)
    (WEB / "assets" / "az-hex.svg").write_text(svg, encoding="utf-8")


# --------------------------------------------------------------------------------------------------------------------
# shared page frame

T = {
    "az": {
        "map": "Xəritə", "units": "Şəhər və rayonlar", "ranks": "Sıralamalar", "facts": "Bilirdinizmi?", "data": "Açıq data",
        "other": "English", "open_map": "Xəritədə aç", "official": "Rəsmi", "estimate": "Təxmin",
        "tag_official": "Dövlət Statistika Komitəsinin (DSK) rəsmi rəqəmi",
        "tag_estimate": "CenPo-nun hesablaması; metodologiya Açıq data səhifəsindədir",
        "slogan": "Azərbaycana açıq qapı", "about": "Azərbaycanın açıq data atlası",
        "foot": "CenPo-nun mətnləri və hesablamaları CC BY 4.0 lisenziyası ilə açıqdır; DSK datası CC0 və DSK-nın şərtləri, "
                "sərhədlər CC BY ilədir. Kod açıqdır (MIT).",
        "indicator": "Göstərici", "value": "Qiymət", "place": "Yer", "source": "Mənbə", "of": "{n} vahid arasında",
        "region_word": "İqtisadi rayon", "members": "Tərkibi", "neighbours": "Qonşu şəhər və rayonlar",
        "sources_h": "Mənbələr", "built": "Səhifə {d} tarixində xəritənin datasından yaradılıb.",
        "home": "CenPo", "lang": "az", "locale": "az_AZ",
    },
    "en": {
        "map": "Map", "units": "Cities and districts", "ranks": "Rankings", "facts": "Facts", "data": "Open data",
        "other": "Azərbaycanca", "open_map": "Open on the map", "official": "Official", "estimate": "Estimate",
        "tag_official": "Official figure of the State Statistical Committee (DSK)",
        "tag_estimate": "CenPo calculation; method on the Open data page",
        "slogan": "The open door to Azerbaijan", "about": "Open data atlas of Azerbaijan",
        "foot": "CenPo's texts and calculations are open under CC BY 4.0; DSK data under CC0 and DSK terms, "
                "boundaries under CC BY. The code is open source (MIT).",
        "indicator": "Indicator", "value": "Value", "place": "Rank", "source": "Source", "of": "of {n}",
        "region_word": "Economic region", "members": "Cities and districts", "neighbours": "Neighbouring cities and districts",
        "sources_h": "Sources", "built": "Page generated on {d} from the map's data.",
        "home": "CenPo", "lang": "en", "locale": "en_GB",
    },
}


def tag(kind, lang):
    t = T[lang]
    return f'<span class="tag tag-{kind}" title="{esc(t["tag_" + kind])}">{t[kind]}</span>'


def nav(lang, alt_path):
    t, p = T[lang], PATHS[lang]
    return f"""<header class="top"><div class="wrap">
  <a class="brand" href="/" aria-label="CenPo: {esc(t['map'])}"><img src="/img/cenpo-lockup-dark.svg" alt="CenPo" width="112" height="28"></a>
  <nav aria-label="CenPo">
    <a href="/">{t['map']}</a><a href="{p['index']}">{t['units']}</a><a href="{p['rank'].format(IND_BY['population'][6][0 if lang == 'az' else 1])}">{t['ranks']}</a><a href="{p['facts']}">{t['facts']}</a><a href="{p['data']}">{t['data']}</a>
    <a class="lang" href="{alt_path}" hreflang="{'en' if lang == 'az' else 'az'}" lang="{'en' if lang == 'az' else 'az'}">{t['other']}</a>
  </nav></div></header>"""


def page(lang, path, alt_path, title, description, body, *, og_image=None, jsonld=None, crumbs=None):
    t = T[lang]
    url = SITE + path
    alt_lang = "en" if lang == "az" else "az"
    og = og_image or f"{SITE}/img/og-image.jpg"
    crumbs_html = ""
    if crumbs:
        items = [f'<a href="{esc(h)}">{esc(n)}</a>' if h else f'<span aria-current="page">{esc(n)}</span>' for n, h in crumbs]
        crumbs_html = f'<nav class="crumbs" aria-label="breadcrumb">{" › ".join(items)}</nav>'
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!doctype html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="{lang}" href="{url}">
<link rel="alternate" hreflang="{alt_lang}" href="{SITE + alt_path}">
<link rel="alternate" hreflang="x-default" href="{SITE + (alt_path if lang == 'az' else path)}">
<meta name="theme-color" content="#010928">
<link rel="icon" type="image/svg+xml" href="/img/cenpo-favicon.svg">
<meta property="og:type" content="website">
<meta property="og:site_name" content="CenPo">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{t['locale']}">
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&family=Montserrat:wght@600;700&display=swap">
<link rel="stylesheet" href="/assets/pages.css">
{ld}
</head>
<body>
{nav(lang, alt_path)}
<main class="wrap">
{crumbs_html}
{body}
</main>
<footer class="foot"><div class="wrap">
  <p><strong>CenPo</strong> · {esc(t['about'])} · {esc(t['slogan'])}</p>
  <p>{esc(t['foot'])} <a href="https://github.com/CENPO-CenterOfPower/cenpo">GitHub</a> · <a href="{PATHS[lang]['data']}">{t['data']}</a></p>
  <p class="dim">{esc(t['built'].format(d=BUILT))}</p>
</div></footer>
<script src="/assets/pages.js" defer></script>
</body>
</html>
"""


def write(path, text):
    f = WEB / path.strip("/") / "index.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    PAGES.append(path)


PAGES: list[str] = []
ALT: dict[str, str] = {}
CARDS: list[dict] = []


def og_path(kind, slug, lang):
    return f"/og/{lang}/{kind}-{slug}.jpg"


# --------------------------------------------------------------------------------------------------------------------
# unit pages

NOTE_EN = {
    "Əhali rəqəmi DSK-nın bu rayona aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər.":
        "The population figure is the population DSK attributes to this district; the number of people actually living "
        "here may differ.",
    "Ağdərə rayonu 2023-cü ildə bərpa olunub, 2019-cu il rəqəmləri köhnə sərhədlərlədir. Dəyişiklik Ağdam, Ağdərə, "
    "Kəlbəcər və Tərtər üçün birlikdə hesablanır.":
        "Aghdara District was re-established in 2023; the 2019 figures use the old boundaries. The change is computed "
        "for Aghdam, Aghdara, Kalbajar and Tartar together.",
    "Əhali rəqəmləri DSK-nın bu rayonlara aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər.":
        "Population figures are those DSK attributes to these districts; the number of people actually living here may differ.",
}


def note_text(n, lang):
    return n if lang == "az" else NOTE_EN.get(n, n)


def rank_cell(key, code, lang):
    rk = RANKS[key][0].get(code)
    if not rk:
        return "–"
    slug = IND_BY[key][6][0 if lang == "az" else 1]
    return f'<a href="{PATHS[lang]["rank"].format(slug)}">{ordinal(rk[0], lang)}</a> <span class="dim">{T[lang]["of"].format(n=rk[1])}</span>'


def figures_table(o, lang, code=None):
    """Indicator rows for a unit (code given: with ranks) or a region."""
    t = T[lang]
    ec = o.get("econ") or {}
    rows = []

    def row(label, value, kind, src, rank_key=None):
        rows.append((label, value, rank_cell(rank_key, code, lang) if (rank_key and code) else "", tag(kind, lang), src))

    dsk = "DSK"
    row("Əhali" if lang == "az" else "Population", f"{num(o.get('population'), lang)}" + (" nəfər" if lang == "az" else ""),
        "official", f"{dsk}, {DSK_DATE}", "population")
    if o.get("population_2019") is not None:
        row("Əhali, 2019 siyahıyaalması" if lang == "az" else "Population, 2019 census", num(o["population_2019"], lang),
            "official", f"{dsk}, 2019", None)
    row("Ərazi" if lang == "az" else "Area", f"{num(o.get('area_km2'), lang)}{NBSP}km²", "official", dsk, None)
    row(IND_BY["density"][2 if lang == "az" else 3], IND_BY["density"][5](o.get("density"), lang) if o.get("density") else "–",
        "official", dsk, "density")
    row(IND_BY["change"][2 if lang == "az" else 3], pct(o.get("change"), lang, 1, signed=True), "official", dsk, "change")
    if ec:
        row(IND_BY["wage"][2 if lang == "az" else 3], azn(ec.get("wage"), lang), "official", "DSK, DT_AB_080", "wage")
        if ec.get("wage_first") is not None and ec.get("wage_first_year") and ec["wage_first_year"] < (ec.get("year") or 0):
            row((f"Orta aylıq əmək haqqı, {ec['wage_first_year']}" if lang == "az" else f"Average monthly wage, {ec['wage_first_year']}"),
                azn(ec["wage_first"], lang), "official", "DSK, DT_AB_080", None)
        row(IND_BY["unemployment"][2 if lang == "az" else 3], rate(ec.get("unemployment"), lang), "official", "DSK, DT_AB_076",
            "unemployment")
        for key, total_az, total_en, tid in (("income", "Əhalinin gəlirləri", "Population income", "DT_BA_362"),
                                            ("trade", "Pərakəndə ticarət dövriyyəsi", "Retail trade turnover", "DT_BG_025"),
                                            ("investment", "Əsas kapitala investisiyalar", "Fixed-capital investment", "DT_BE_039–118")):
            if key not in ec:
                continue
            scope = " (Naxçıvan MR)" if ec.get("scope") == "nmr" else ""
            row(f"{total_az if lang == 'az' else total_en}, {ec.get('year')}{scope}", big_azn(ec[key] * 1000 if ec.get(key) is not None else None, lang),
                "official", f"DSK, {tid}", None)
            k = key + "_pc"
            row(IND_BY[k][2 if lang == "az" else 3], azn(ec.get(k), lang) if ec.get(k) is not None else "–", "estimate",
                "CenPo", k)
    rel = o.get("relief")
    if rel:
        row(IND_BY["elev_mean"][2 if lang == "az" else 3], f"{num(rel['elev_mean'], lang)}{NBSP}m", "estimate", "NASA/GEBCO", "elev_mean")
        row("Ən hündür nöqtə (1′ şəbəkə)" if lang == "az" else "Highest point (1′ grid)", f"{num(rel['elev_max'], lang)}{NBSP}m",
            "estimate", "NASA/GEBCO", None)
        row("Dağlıq hissə" if lang == "az" else "Mountainous share", pct(rel.get("mountain_share"), lang, 0), "estimate",
            "NASA/GEBCO", None)
    head = f"<tr><th>{t['indicator']}</th><th class='n'>{t['value']}</th>" + (f"<th class='n'>{t['place']}</th>" if code else "") \
        + f"<th>{t['source']}</th></tr>"
    body = "".join(f"<tr><td>{esc(a)}</td><td class='n'>{b}</td>" + (f"<td class='n'>{c}</td>" if code else "")
                   + f"<td>{d} <span class='dim'>{esc(s)}</span></td></tr>" for a, b, c, d, s in rows)
    return f'<div class="tbl"><table class="figs"><thead>{head}</thead><tbody>{body}</tbody></table></div>'


def unit_story(u, lang):
    s = BY_FIPS[u["region"]]
    ec = u.get("econ") or {}
    pr = RANKS["population"][0][u["code"]][0]
    ch = u.get("change")
    if lang == "az":
        name = az_full(u)
        p = []
        p.append(f"{name} Bakı iqtisadi rayonunu təşkil edir." if u["region"] == BAKU_FIPS
                 else f"{name} {region_az(s)}na daxildir.")
        p.append(f"{DSK_DATE} vəziyyətinə əhalisi {num(u['population'], lang)} nəfərdir; bu, ölkənin {NU} şəhər və rayonu "
                 f"arasında {ordinal(pr, lang)} göstəricidir. Ərazisi {num(u['area_km2'], lang)} km², sıxlığı km²-ə "
                 f"{IND_BY['density'][5](u['density'], lang).replace(NBSP + '/km²', '')} nəfərdir.")
        if ch is not None:
            p.append("2019-cu il siyahıyaalmasından bəri əhali " + (f"{pct(abs(ch), lang)} artıb." if ch > 0.0005
                     else f"{pct(abs(ch), lang)} azalıb." if ch < -0.0005 else "demək olar ki dəyişməyib."))
        if ec.get("wage") is not None:
            ne = NAT.get("econ") or {}
            t = (f"{year_az(EY)} ildə orta aylıq nominal əmək haqqı {azn(ec['wage'], lang)} olub (ölkə üzrə {azn(ne.get('wage'), lang)})")
            if ec.get("unemployment") is not None:
                t += f", işsizlik səviyyəsi {rate(ec['unemployment'], lang)} (ölkə üzrə {rate(ne.get('unemployment'), lang)})"
            p.append(t + ".")
        if ec.get("scope") == "nmr":
            p.append("İqtisadi göstəricilər Naxçıvan Muxtar Respublikası üzrə ümumidir: DSK onları şəhər və rayonlar üzrə ayrıca vermir.")
        if ec.get("income_pc") is not None:
            p.append(f"CenPo-nun hesablamasına görə (DSK-nın cəmi ÷ əhali) adambaşına gəlir ayda {azn(ec['income_pc'], lang)}, "
                     f"pərakəndə ticarət ildə {azn(ec.get('trade_pc'), lang)}, əsas kapitala investisiya ildə "
                     f"{azn(ec.get('investment_pc'), lang)} təşkil edir.")
        elif ec and not ec.get("pc", True):
            p.append("Burada adambaşına rəqəm hesablanmır: DSK-nın əhali rəqəmi bu rayona aid edilən əhalidir və faktiki "
                     "yaşayanların sayından çox fərqlənə bilər.")
        rel = u.get("relief")
        if rel:
            p.append(f"Ərazinin orta hündürlüyü {num(rel['elev_mean'], lang)} m, ən hündür nöqtəsi {num(rel['elev_max'], lang)} m-dir "
                     f"(1′ şəbəkə üzrə təxmin); ərazinin {pct(rel.get('mountain_share'), lang, 0)}-i dağlıqdır.")
    else:
        name = en_full(u)
        p = []
        p.append(f"{name} forms the Baku economic region on its own." if u["region"] == BAKU_FIPS
                 else f"{name} is part of the {region_en(s)} of Azerbaijan.")
        p.append(f"On {DSK_DATE.replace('.', '/', 2)} it had {num(u['population'], lang)} inhabitants, the {ordinal(pr, lang)} largest "
                 f"population of Azerbaijan's {NU} cities and districts. It covers {num(u['area_km2'], lang)} km², "
                 f"{IND_BY['density'][5](u['density'], lang).replace(NBSP + '/km²', '')} people per km².")
        if ch is not None:
            p.append("Since the 2019 census its population has " + (f"grown by {pct(abs(ch), lang)}." if ch > 0.0005
                     else f"fallen by {pct(abs(ch), lang)}." if ch < -0.0005 else "barely changed."))
        if ec.get("wage") is not None:
            ne = NAT.get("econ") or {}
            t = f"In {EY} the average monthly nominal wage was {azn(ec['wage'], lang)} (national: {azn(ne.get('wage'), lang)})"
            if ec.get("unemployment") is not None:
                t += f" and unemployment was {rate(ec['unemployment'], lang)} (national: {rate(ne.get('unemployment'), lang)})"
            p.append(t + ".")
        if ec.get("scope") == "nmr":
            p.append("The economic figures are totals for the Nakhchivan Autonomous Republic: DSK does not publish them by "
                     "city and district.")
        if ec.get("income_pc") is not None:
            p.append(f"By CenPo's calculation (DSK totals ÷ population), income per person is {azn(ec['income_pc'], lang)} a month, "
                     f"retail trade {azn(ec.get('trade_pc'), lang)} a year and fixed-capital investment "
                     f"{azn(ec.get('investment_pc'), lang)} a year.")
        elif ec and not ec.get("pc", True):
            p.append("CenPo computes no per-person figures here: DSK's population is the one it attributes to the district and "
                     "may be far from the number of residents.")
        rel = u.get("relief")
        if rel:
            p.append(f"Mean elevation is {num(rel['elev_mean'], lang)} m and the highest point {num(rel['elev_max'], lang)} m "
                     f"(estimated on a 1′ grid); {pct(rel.get('mountain_share'), lang, 0)} of the land is mountainous.")
    return "".join(f"<p>{esc(x)}</p>" for x in p)


def map_link_unit(u):
    return f"/#unit={u['code']}" if u["kind"] != "şəhər" else f"/#city={u['code']}"


def sources_block(lang):
    t = T[lang]
    dsk = SOURCES.get("dsk", {})
    od = SOURCES.get("dsk_open_data", {})
    items = [
        (dsk.get("publisher", "DSK"), dsk.get("homepage", "https://www.stat.gov.az/"),
         ("Əhali, ərazi, sıxlıq: cədvəl 2.4, " if lang == "az" else "Population, area, density: table 2.4, ") + DSK_DATE),
        (od.get("publisher", "DSK") + (" · açıq data" if lang == "az" else " · open data"), "https://opendata.az/",
         "DT_AB_080, DT_AB_076, DT_BA_362, DT_BG_025, DT_BE_039–118 (CC0)"),
        (BOUND.get("publisher", ""), "https://opendata.az/",
         ("Rəsmi sərhədlər, " if lang == "az" else "Official boundaries, ") + BOUND.get("date", "") + " (CC BY)"),
        ("NASA Visible Earth (GEBCO_08), NOAA ETOPO1", "https://visibleearth.nasa.gov/",
         "Relyef (təxmin)" if lang == "az" else "Relief (estimate)"),
    ]
    li = "".join(f'<li><a href="{esc(h)}">{esc(n)}</a> · {esc(d)}</li>' for n, h, d in items if n)
    more = f'<a href="{PATHS[lang]["data"]}">{"Metodologiya, fayllar və sha256" if lang == "az" else "Method, files and sha256"}</a>'
    return f'<section><h2>{t["sources_h"]}</h2><ul class="src">{li}</ul><p>{more}</p></section>'


def unit_page(u, lang):
    t = T[lang]
    code = u["code"]
    s = BY_FIPS[u["region"]]
    other = "en" if lang == "az" else "az"
    path, alt = unit_path(code, lang), unit_path(code, other)
    ALT[path] = alt
    name = az_full(u) if lang == "az" else en_full(u)
    region_name = region_az(s) if lang == "az" else region_en(s)
    ec = u.get("econ") or {}
    if lang == "az":
        title = f"{name}: əhali, əmək haqqı, statistika · CenPo"
        desc = (f"{name}: {num(u['population'], lang)} nəfər ({DSK_DATE}), {num(u['area_km2'], lang)} km²"
                + (f", orta əmək haqqı {azn(ec.get('wage'), lang)} ({EY})" if ec.get("wage") else "")
                + (f", işsizlik {rate(ec.get('unemployment'), lang)}" if ec.get("unemployment") is not None else "")
                + ". DSK-nın rəsmi rəqəmləri, xəritə və mənbələr.")
    else:
        title = f"{name}, Azerbaijan: population, wages, statistics · CenPo"
        desc = (f"{name}, Azerbaijan: population {num(u['population'], lang)} ({DSK_DATE.replace('.', '/', 2)}), "
                f"area {num(u['area_km2'], lang)} km²"
                + (f", average wage {azn(ec.get('wage'), lang)} ({EY})" if ec.get("wage") else "")
                + (f", unemployment {rate(ec.get('unemployment'), lang)}" if ec.get("unemployment") is not None else "")
                + ". Official DSK figures, map and sources.")
    members = s.get("units") or []
    neigh = neighbours_of(code)
    nb = "".join(f'<li><a href="{unit_path(c, lang)}">{esc(BY_CODE[c]["name"] if lang == "az" else en_name(BY_CODE[c]))}</a></li>'
                 for c in neigh)
    region_link = region_path(u["region"], lang)
    notes = "".join(f'<p class="note">{esc(note_text(n, lang))}</p>' for n in (u.get("notes") or []))
    kicker = (("Şəhər" if u["kind"] == "şəhər" else "Rayon") if lang == "az" else ("City" if u["kind"] == "şəhər" else "District"))
    og = og_path("u", UNIT_SLUG[lang][code], lang)
    cards = [
        (("Əhali" if lang == "az" else "Population"), num(u["population"], lang), DSK_DATE),
        (("Sıxlıq" if lang == "az" else "Density"), IND_BY["density"][5](u["density"], lang) if u.get("density") else "–", "DSK"),
    ]
    if ec.get("wage") is not None:
        cards.append((("Əmək haqqı" if lang == "az" else "Average wage"), azn(ec["wage"], lang), f"{EY} · DSK"))
    if ec.get("unemployment") is not None:
        cards.append((("İşsizlik" if lang == "az" else "Unemployment"), rate(ec["unemployment"], lang), f"{EY} · DSK"))
    body = f"""
<article class="place">
  <header class="hero">
    <p class="kicker">{kicker} · <a href="{region_link}">{esc(region_name)}</a></p>
    <h1>{esc(name)}</h1>
    <p class="lede">{esc(t['about'])}: {"rəsmi statistika, xəritə və mənbələr" if lang == "az" else "official statistics, map and sources"}.</p>
    <p><a class="btn" href="{map_link_unit(u)}">{t['open_map']} →</a></p>
  </header>
  <div class="grid2">
    <figure class="hexmap"><img src="/assets/az-hex.svg" alt="" width="{MAP_W}" height="{MAP_H}" loading="lazy">{map_svg([code], members, name)}
      <figcaption>{esc(name)} · {esc(region_name)}</figcaption></figure>
    <div class="cards">{"".join(f'<div class="card"><div class="l">{esc(a)}</div><div class="v">{b}</div><div class="d">{esc(c)}</div></div>' for a, b, c in cards)}</div>
  </div>
  <section class="story">{unit_story(u, lang)}{notes}</section>
  <section><h2>{"Bütün göstəricilər" if lang == "az" else "All figures"}</h2>{figures_table(u, lang, code)}
    <p class="dim">{tag('official', lang)} {esc(t['tag_official'])}. {tag('estimate', lang)} {esc(t['tag_estimate'])}.</p></section>
  {f'<section><h2>{t["neighbours"]}</h2><ul class="chips">{nb}</ul></section>' if nb else ''}
  {sources_block(lang)}
</article>"""
    crumbs = [(t["home"], "/"), (t["units"], PATHS[lang]["index"]), (region_name, region_link if u["region"] != BAKU_FIPS else None),
              (name, None)]
    if u["region"] == BAKU_FIPS:
        crumbs = [(t["home"], "/"), (t["units"], PATHS[lang]["index"]), (name, None)]
    lat, lon = (u.get("center_ll") or [None, None])[1], (u.get("center_ll") or [None, None])[0]
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": SITE + path, "url": SITE + path, "name": title, "inLanguage": lang,
         "description": desc, "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "CenPo", "url": SITE + "/"},
         "about": {"@id": SITE + path + "#place"}, "license": "https://creativecommons.org/licenses/by/4.0/",
         "dateModified": "-".join(reversed(BUILT.split("."))) if BUILT else None},
        {"@type": "City" if u["kind"] == "şəhər" else "AdministrativeArea", "@id": SITE + path + "#place", "name": name,
         "alternateName": [az_full(u), en_full(u), u["name"]],
         "containedInPlace": {"@type": "AdministrativeArea", "name": region_name,
                              "containedInPlace": {"@type": "Country", "name": "Azerbaijan"}},
         **({"geo": {"@type": "GeoCoordinates", "latitude": lat, "longitude": lon}} if lat else {}),
         "additionalProperty": [
             {"@type": "PropertyValue", "name": "Population" if lang == "en" else "Əhali", "value": u["population"],
              "description": f"DSK, {DSK_DATE}"},
             {"@type": "PropertyValue", "name": "Area" if lang == "en" else "Ərazi", "value": u["area_km2"], "unitText": "km²"},
         ] + ([{"@type": "PropertyValue", "name": IND_BY["wage"][3 if lang == "en" else 2], "value": ec["wage"], "unitText": "AZN",
                "description": "DSK open data DT_AB_080"}] if ec.get("wage") is not None else [])},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, **({"item": SITE + h} if h else {})}
            for i, (n, h) in enumerate(crumbs)]},
    ]}
    write(path, page(lang, path, alt, title, desc, body, og_image=SITE + og, jsonld=jsonld, crumbs=crumbs))
    CARDS.append({"out": og.lstrip("/"), "lang": lang, "kicker": f"{kicker} · {region_name}", "title": name,
                  "stats": [{"l": a, "v": b, "d": c} for a, b, c in cards],
                  "svg": map_svg([code], members, name), "tag": T[lang]["about"]})


# --------------------------------------------------------------------------------------------------------------------
# region pages

def region_page(s, lang):
    t = T[lang]
    fips = s["fips"]
    other = "en" if lang == "az" else "az"
    path, alt = region_path(fips, lang), region_path(fips, other)
    ALT[path] = alt
    name = region_az(s) if lang == "az" else region_en(s).replace("economic region", "Economic Region")
    members = [BY_CODE[c] for c in s.get("units") or [] if c in BY_CODE]
    members.sort(key=lambda u: -(u.get("population") or 0))
    ec = s.get("econ") or {}
    share = s["population"] / NAT["population"] if NAT.get("population") else None
    if lang == "az":
        title = f"{name}: əhali, şəhər və rayonlar, statistika · CenPo"
        desc = (f"{name}: {len(members)} şəhər və rayon, {num(s['population'], lang)} nəfər ({DSK_DATE}), "
                f"{num(s['area_km2'], lang)} km²" + (f", orta əmək haqqı {azn(ec.get('wage'), lang)} ({EY})" if ec.get("wage") else "") + ".")
        story = [f"{name} 07.07.2021 tarixli Prezident Fərmanı ilə müəyyən edilmiş 14 iqtisadi rayondan biridir və "
                 f"{len(members)} şəhər və rayonu birləşdirir.",
                 f"{DSK_DATE} vəziyyətinə əhalisi {num(s['population'], lang)} nəfərdir, bu ölkə əhalisinin {pct(share, lang)}-i deməkdir. "
                 f"Ərazisi {num(s['area_km2'], lang)} km²-dir."]
        if ec.get("wage") is not None:
            story.append(f"{year_az(EY)} ildə orta aylıq nominal əmək haqqı {azn(ec['wage'], lang)}"
                         + (f", işsizlik səviyyəsi {rate(ec['unemployment'], lang)}" if ec.get("unemployment") is not None else "") + " olub.")
    else:
        title = f"{name}, Azerbaijan: population, cities and districts · CenPo"
        desc = (f"{name}, Azerbaijan: {len(members)} cities and districts, population {num(s['population'], lang)} "
                f"({DSK_DATE.replace('.', '/', 2)}), {num(s['area_km2'], lang)} km²"
                + (f", average wage {azn(ec.get('wage'), lang)} ({EY})" if ec.get("wage") else "") + ".")
        story = [f"The {region_en(s)} is one of Azerbaijan's 14 economic regions set by the presidential decree of 7 July 2021; "
                 f"it groups {len(members)} cities and districts.",
                 f"On {DSK_DATE.replace('.', '/', 2)} it had {num(s['population'], lang)} inhabitants, {pct(share, lang)} of the country, "
                 f"on {num(s['area_km2'], lang)} km²."]
        if ec.get("wage") is not None:
            story.append(f"In {EY} the average monthly nominal wage was {azn(ec['wage'], lang)}"
                         + (f" and unemployment {rate(ec['unemployment'], lang)}" if ec.get("unemployment") is not None else "") + ".")
    notes = "".join(f'<p class="note">{esc(note_text(n, lang))}</p>' for n in (s.get("notes") or []))
    rows = "".join(
        f"<tr><td><a href='{unit_path(u['code'], lang)}'>{esc(u['name'] if lang == 'az' else en_name(u))}</a></td>"
        f"<td class='n'>{num(u['population'], lang)}</td><td class='n'>{IND_BY['density'][5](u['density'], lang) if u.get('density') else '–'}</td>"
        f"<td class='n'>{azn(e(u, 'wage'), lang)}</td><td class='n'>{rate(e(u, 'unemployment'), lang)}</td></tr>" for u in members)
    head = ("<tr><th>Şəhər, rayon</th><th class='n'>Əhali</th><th class='n'>Sıxlıq</th><th class='n'>Əmək haqqı</th><th class='n'>İşsizlik</th></tr>"
            if lang == "az" else
            "<tr><th>City, district</th><th class='n'>Population</th><th class='n'>Density</th><th class='n'>Wage</th><th class='n'>Unemployment</th></tr>")
    og = og_path("r", REGION_SLUG[lang][fips], lang)
    cards = [(("Əhali" if lang == "az" else "Population"), num(s["population"], lang), DSK_DATE),
             (("Şəhər və rayon" if lang == "az" else "Cities and districts"), str(len(members)), "2021"),
             (("Əmək haqqı" if lang == "az" else "Average wage"), azn(ec.get("wage"), lang), f"{EY} · DSK"),
             (("İşsizlik" if lang == "az" else "Unemployment"), rate(ec.get("unemployment"), lang), f"{EY} · DSK")]
    body = f"""
<article class="place">
  <header class="hero">
    <p class="kicker">{t['region_word']}</p>
    <h1>{esc(name)}</h1>
    <p><a class="btn" href="/#state={fips}">{t['open_map']} →</a></p>
  </header>
  <div class="grid2">
    <figure class="hexmap"><img src="/assets/az-hex.svg" alt="" width="{MAP_W}" height="{MAP_H}" loading="lazy">{map_svg([u['code'] for u in members], (), name)}
      <figcaption>{esc(name)}</figcaption></figure>
    <div class="cards">{"".join(f'<div class="card"><div class="l">{esc(a)}</div><div class="v">{b}</div><div class="d">{esc(c)}</div></div>' for a, b, c in cards)}</div>
  </div>
  <section class="story">{"".join(f"<p>{esc(x)}</p>" for x in story)}{notes}</section>
  <section><h2>{t['members']}</h2><div class="tbl"><table class="sortable"><thead>{head}</thead><tbody>{rows}</tbody></table></div></section>
  <section><h2>{"Bütün göstəricilər" if lang == "az" else "All figures"}</h2>{figures_table(s, lang)}</section>
  {sources_block(lang)}
</article>"""
    crumbs = [(t["home"], "/"), (t["units"], PATHS[lang]["index"]), (name, None)]
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": SITE + path, "url": SITE + path, "name": title, "inLanguage": lang, "description": desc,
         "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "CenPo", "url": SITE + "/"},
         "license": "https://creativecommons.org/licenses/by/4.0/"},
        {"@type": "AdministrativeArea", "@id": SITE + path + "#place", "name": name,
         "alternateName": [region_az(s), region_en(s)], "containedInPlace": {"@type": "Country", "name": "Azerbaijan"},
         "containsPlace": [{"@type": "AdministrativeArea", "name": u["full"] if lang == "az" else en_full(u),
                            "url": SITE + unit_path(u["code"], lang)} for u in members]},
    ]}
    write(path, page(lang, path, alt, title, desc, body, og_image=SITE + og, jsonld=jsonld, crumbs=crumbs))
    CARDS.append({"out": og.lstrip("/"), "lang": lang, "kicker": t["region_word"], "title": name,
                  "stats": [{"l": a, "v": b, "d": c} for a, b, c in cards],
                  "svg": map_svg([u["code"] for u in members], (), name), "tag": T[lang]["about"]})


# --------------------------------------------------------------------------------------------------------------------
# rankings

def ranking_page(key, lang):
    t = T[lang]
    k = IND_BY[key]
    other = "en" if lang == "az" else "az"
    slug, alt_slug = k[6][0 if lang == "az" else 1], k[6][1 if lang == "az" else 0]
    path, alt = PATHS[lang]["rank"].format(slug), PATHS[other]["rank"].format(alt_slug)
    ALT[path] = alt
    label = k[2] if lang == "az" else k[3]
    vals = RANKS[key][1]
    top = vals[0][0] if vals else 1
    lo = min(v for v, _ in vals) if vals else 0
    rows = []
    for i, (v, code) in enumerate(vals):
        u = BY_CODE[code]
        s = BY_FIPS[u["region"]]
        w = 0 if top == lo else max(2, round(100 * (v - min(0, lo)) / (top - min(0, lo))))
        rows.append(f"<tr><td class='n'>{i + 1}</td><td><a href='{unit_path(code, lang)}'>{esc(u['name'] if lang == 'az' else en_name(u))}</a>"
                    f"<span class='dim'> · {esc(s['name'] if lang == 'az' else s['name_en'])}</span></td>"
                    f"<td class='n'>{k[5](v, lang)}</td><td class='bar'><span style='width:{w}%'></span></td></tr>")
    missing = NU - len(vals)
    other_ranks = " · ".join(
        f'<a href="{PATHS[lang]["rank"].format(i[6][0 if lang == "az" else 1])}"{" aria-current=page" if i[0] == key else ""}>'
        f'{esc(i[2] if lang == "az" else i[3])}</a>' for i in IND)
    if lang == "az":
        title = f"{label}: Azərbaycanın şəhər və rayonları sıralaması · CenPo"
        desc = f"{label}: {len(vals)} şəhər və rayon böyükdən kiçiyə. Ən yüksək: {BY_CODE[vals[0][1]]['name']} ({k[5](vals[0][0], lang)})."
        miss = f"{missing} vahid üçün rəqəm yoxdur və ya hesablanmır." if missing else ""
    else:
        title = f"{label}: ranking of Azerbaijan's cities and districts · CenPo"
        desc = f"{label}: {len(vals)} cities and districts from highest to lowest. Highest: {en_name(BY_CODE[vals[0][1]])} ({k[5](vals[0][0], lang)})."
        miss = f"No figure or no calculation for {missing} units." if missing else ""
    body = f"""
<header class="hero"><p class="kicker">{t['ranks']}</p><h1>{esc(label)}</h1>
  <p class="lede">{esc(k[7] if lang == 'az' else k[8])} {tag(k[4], lang)}</p>
  <p><a class="btn" href="/#lens={ {'population': 'density', 'density': 'density', 'change': 'change', 'wage': 'wage', 'unemployment': 'unemployment', 'income_pc': 'income', 'trade_pc': 'trade', 'investment_pc': 'investment', 'elev_mean': 'elev'}[key] }">{t['open_map']} →</a></p></header>
<nav class="tabs">{other_ranks}</nav>
<div class="tbl"><table class="rank"><thead><tr><th class='n'>#</th><th>{"Şəhər, rayon" if lang == "az" else "City, district"}</th><th class='n'>{t['value']}</th><th></th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="dim">{esc(miss)}</p>
{sources_block(lang)}"""
    crumbs = [(t["home"], "/"), (t["ranks"], None), (label, None)]
    jsonld = {"@context": "https://schema.org", "@type": "ItemList", "name": label, "numberOfItems": len(vals),
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + unit_path(code, lang),
                                   "name": BY_CODE[code]["name"] if lang == "az" else en_name(BY_CODE[code])}
                                  for i, (_, code) in enumerate(vals[:10])]}
    write(path, page(lang, path, alt, title, desc, body, jsonld=jsonld, crumbs=crumbs))


# --------------------------------------------------------------------------------------------------------------------
# facts

def facts():
    """Sourced one-liners for sharing. Each: id, value, az, en, kind, source, unit code to link."""
    ne = NAT.get("econ") or {}
    ba = BY_CODE["AZ-BA"]
    bae = ba.get("econ") or {}
    out = []
    if bae.get("income") and ne.get("income"):
        sp, si = ba["population"] / NAT["population"], bae["income"] / ne["income"]
        out.append(("baku-share", {"az": pct(si, "az", 0), "en": pct(si, "en", 0)},
                    {"az": f"Bakıda ölkə əhalisinin {pct(sp, 'az', 0)}-i yaşayır, amma əhali gəlirlərinin {pct(si, 'az', 0)}-i buradadır "
                           f"({EY}; pərakəndə ticarətin isə {pct(bae['trade'] / ne['trade'], 'az', 0)}-i).",
                     "en": f"Baku is home to {pct(sp, 'en', 0)} of Azerbaijan's population but {pct(si, 'en', 0)} of its population income "
                           f"({EY}) and {pct(bae['trade'] / ne['trade'], 'en', 0)} of its retail trade."},
                    "official", "DSK: 2.4, DT_BA_362, DT_BG_025", "AZ-BA"))
    dens = max((u for u in UNITS if u.get("density")), key=lambda u: u["density"])
    out.append(("densest", {l: num(dens["density"], l) for l in LANGS},
                {"az": f"Ən sıx məskunlaşmış şəhər {cop(dens['name'])}: km²-ə {num(dens['density'], 'az')} nəfər.",
                 "en": f"The most densely populated city is {en_name(dens)}: {num(dens['density'], 'en')} people per km²."},
                "official", f"DSK, {DSK_DATE}", dens["code"]))
    wmax = max((u for u in UNITS if e(u, "wage") is not None and e(u, "scope") == "unit"), key=lambda u: e(u, "wage"))
    out.append(("top-wage", {l: azn(e(wmax, "wage"), l) for l in LANGS},
                {"az": f"{year_az(EY)} ildə ən yüksək orta aylıq əmək haqqı {cop(loc(wmax['name']))}: {azn(e(wmax, 'wage'), 'az')} "
                       f"(ölkə üzrə {azn(ne.get('wage'), 'az')}).",
                 "en": f"In {EY} the highest average monthly wage was in {en_name(wmax)}: {azn(e(wmax, 'wage'), 'en')} "
                       f"(national: {azn(ne.get('wage'), 'en')})."},
                "official", "DSK, DT_AB_080", wmax["code"]))
    if ne.get("wage") and NATION["nation"]["econ"].get("wage_first"):
        w0, y0 = NATION["nation"]["econ"]["wage_first"], NATION["nation"]["econ"]["wage_first_year"]
        out.append(("wage-growth", {l: f"×{num(ne['wage'] / w0, l, 1)}" for l in LANGS},
                    {"az": f"Ölkə üzrə orta aylıq nominal əmək haqqı {year_az(y0)} ildəki {azn(w0, 'az')} səviyyəsindən {year_az(EY)} ildə "
                           f"{azn(ne['wage'], 'az')} səviyyəsinə qalxıb: {num(ne['wage'] / w0, 'az', 1)} dəfə (nominal, inflyasiya nəzərə alınmayıb).",
                     "en": f"Azerbaijan's average monthly nominal wage rose from {azn(w0, 'en')} in {y0} to {azn(ne['wage'], 'en')} in {EY}: "
                           f"×{num(ne['wage'] / w0, 'en', 1)} (nominal, not adjusted for inflation)."},
                    "official", "DSK, DT_AB_080", None))
    umin = min((u for u in UNITS if e(u, "unemployment") is not None and e(u, "scope") == "unit"), key=lambda u: e(u, "unemployment"))
    out.append(("low-unemployment", {l: rate(e(umin, "unemployment"), l) for l in LANGS},
                {"az": f"{year_az(EY)} ildə ən aşağı işsizlik səviyyəsi {cop(loc(umin['name']))}: {rate(e(umin, 'unemployment'), 'az')} "
                       f"(ölkə üzrə {rate(ne.get('unemployment'), 'az')}).",
                 "en": f"In {EY} the lowest unemployment rate was in {en_name(umin)}: {rate(e(umin, 'unemployment'), 'en')} "
                       f"(national: {rate(ne.get('unemployment'), 'en')})."},
                "official", "DSK, DT_AB_076", umin["code"]))
    big = max(UNITS, key=lambda u: u.get("area_km2") or 0)
    out.append(("largest-area", {l: f"{num(big['area_km2'], l)} km²" for l in LANGS},
                {"az": f"Ərazisinə görə ən böyük vahid {cop(big['full'])}: {num(big['area_km2'], 'az')} km².",
                 "en": f"The largest unit by area is {en_full(big)}: {num(big['area_km2'], 'en')} km²."},
                "official", "DSK, 2.4", big["code"]))
    high = max((u for u in UNITS if u.get("relief")), key=lambda u: u["relief"]["elev_mean"])
    out.append(("highest", {l: f"{num(high['relief']['elev_mean'], l)} m" for l in LANGS},
                {"az": f"Orta hündürlüyü ən böyük olan vahid {cop(high['full'])}: təxminən {num(high['relief']['elev_mean'], 'az')} m.",
                 "en": f"The unit with the highest mean elevation is {en_full(high)}: about {num(high['relief']['elev_mean'], 'en')} m."},
                "estimate", "NASA/GEBCO 1′", high["code"]))
    if ne.get("income_pc"):
        out.append(("income-pc", {l: azn(ne["income_pc"], l) for l in LANGS},
                    {"az": f"Ölkə üzrə əhalinin gəliri adambaşına ayda təxminən {azn(ne['income_pc'], 'az')}-dir ({EY}); "
                           f"Bakıda {azn(bae.get('income_pc'), 'az')}.",
                     "en": f"Population income comes to about {azn(ne['income_pc'], 'en')} per person a month nationally ({EY}); "
                           f"in Baku {azn(bae.get('income_pc'), 'en')}."},
                    "estimate", "CenPo: DSK DT_BA_362 ÷ əhali" , "AZ-BA"))
    inv = max((u for u in UNITS if e(u, "investment_pc") is not None and e(u, "scope") == "unit"), key=lambda u: e(u, "investment_pc"))
    out.append(("investment", {l: azn(e(inv, "investment_pc"), l) for l in LANGS},
                {"az": f"{year_az(EY)} ildə adambaşına ən çox əsas kapitala investisiya {dat_poss(inv['full'])} yönəlib: {azn(e(inv, 'investment_pc'), 'az')}; "
                       "bir böyük layihə kiçik rayonun rəqəmini bir neçə dəfə artırır.",
                 "en": f"In {EY} the most fixed-capital investment per person went to {en_full(inv)}: {azn(e(inv, 'investment_pc'), 'en')}; "
                       "one large project can multiply a small district's figure."},
                "estimate", "CenPo: DSK DT_BE_039–118 ÷ əhali", inv["code"]))
    bd = U.get("baku_districts") or []
    if bd:
        d = max(bd, key=lambda x: x["population"])
        out.append(("baku-district", {l: num(d["population"], l) for l in LANGS},
                    {"az": f"Bakının 12 şəhər rayonu arasında ən çox əhali {d['name']} rayonundadır: {num(d['population'], 'az')} nəfər.",
                     "en": f"Of Baku's 12 city districts, {d['name_en'].replace(' district', '')} has the most people: "
                           f"{num(d['population'], 'en')}."},
                    "official", f"DSK, {DSK_DATE}", "AZ-BA"))
    return out


def facts_page(lang):
    t = T[lang]
    other = "en" if lang == "az" else "az"
    path, alt = PATHS[lang]["facts"], PATHS[other]["facts"]
    ALT[path] = alt
    items = facts()
    cards = []
    for fid, val, txt, kind, src, code in items:
        link = f' <a href="{unit_path(code, lang)}">{"Ətraflı" if lang == "az" else "More"} →</a>' if code else ""
        img = f"/og/{lang}/fact-{fid}.jpg"
        cards.append(f'<article class="fact" id="{fid}"><div class="v">{esc(val[lang])}</div><p>{esc(txt[lang])}{link}</p>'
                     f'<p class="dim">{tag(kind, lang)} {esc(src)} · <a href="#{fid}">#</a> · '
                     f'<a href="{img}">{"Şəkil" if lang == "az" else "Image"}</a></p></article>')
        CARDS.append({"out": img.lstrip("/"), "lang": lang, "fact": True, "kicker": t["facts"], "value": val[lang],
                      "text": txt[lang], "tagkind": kind, "src": src, "tag": T[lang]["about"],
                      "svg": map_svg([code], (), "") if code else ""})
    title = ("Bilirdinizmi? Azərbaycan rəqəmlərlə · CenPo" if lang == "az" else "Did you know? Azerbaijan in numbers · CenPo")
    desc = items[0][2][lang] if items else ""
    body = f"""<header class="hero"><p class="kicker">{t['facts']}</p>
<h1>{"Azərbaycan rəqəmlərlə" if lang == "az" else "Azerbaijan in numbers"}</h1>
<p class="lede">{"Hər fakt mənbəli və paylaşılandır: rəsmi rəqəmlər “Rəsmi”, CenPo-nun hesablamaları “Təxmin” işarəlidir." if lang == "az" else "Every fact is sourced and shareable: official figures are marked “Official”, CenPo's calculations “Estimate”."}</p></header>
<div class="facts">{"".join(cards)}</div>
{sources_block(lang)}"""
    first_img = f"{SITE}/og/{lang}/fact-{items[0][0]}.jpg" if items else None
    write(path, page(lang, path, alt, title, desc, body, og_image=first_img, crumbs=[(t["home"], "/"), (t["facts"], None)]))
    return items


# --------------------------------------------------------------------------------------------------------------------
# indexes, landing, data page, CSV

def units_table(lang):
    head = ("<tr><th>Şəhər, rayon</th><th>İqtisadi rayon</th><th class='n'>Əhali</th><th class='n'>Sıxlıq</th>"
            "<th class='n'>Əmək haqqı</th><th class='n'>İşsizlik</th></tr>") if lang == "az" else \
           ("<tr><th>City, district</th><th>Economic region</th><th class='n'>Population</th><th class='n'>Density</th>"
            "<th class='n'>Wage</th><th class='n'>Unemployment</th></tr>")
    rows = []
    for u in sorted(UNITS, key=lambda u: -(u.get("population") or 0)):
        s = BY_FIPS[u["region"]]
        rows.append(f"<tr><td><a href='{unit_path(u['code'], lang)}'>{esc(u['name'] if lang == 'az' else en_name(u))}</a></td>"
                    f"<td><a href='{region_path(s['fips'], lang)}'>{esc(s['name'] if lang == 'az' else s['name_en'])}</a></td>"
                    f"<td class='n' data-v='{u['population']}'>{num(u['population'], lang)}</td>"
                    f"<td class='n' data-v='{u.get('density') or 0}'>{IND_BY['density'][5](u['density'], lang) if u.get('density') else '–'}</td>"
                    f"<td class='n' data-v='{e(u, 'wage') or 0}'>{azn(e(u, 'wage'), lang)}</td>"
                    f"<td class='n' data-v='{e(u, 'unemployment') or 0}'>{rate(e(u, 'unemployment'), lang)}</td></tr>")
    return f'<div class="tbl"><table class="sortable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


def regions_list(lang):
    items = []
    for s in sorted(STATES, key=lambda s: -s["population"]):
        name = s["name"] if lang == "az" else s["name_en"]
        n = len(s.get("units") or [])
        items.append(f"<li><a href='{region_path(s['fips'], lang)}'>{esc(name)}</a> <span class='dim'>{num(s['population'], lang)} · "
                     f"{n} {'vahid' if lang == 'az' else ('unit' if n == 1 else 'units')}</span></li>")
    return f'<ul class="cols">{"".join(items)}</ul>'


def national_cards(lang):
    ne = NAT.get("econ") or {}
    c = [(("Əhali" if lang == "az" else "Population"), num(NAT["population"], lang), DSK_DATE),
         (("Ərazi" if lang == "az" else "Area"), f"{num(NAT['area_km2'], lang)}{NBSP}km²", "DSK"),
         (("Orta əmək haqqı" if lang == "az" else "Average wage"), azn(ne.get("wage"), lang), f"{EY} · DSK"),
         (("İşsizlik" if lang == "az" else "Unemployment"), rate(ne.get("unemployment"), lang), f"{EY} · DSK")]
    return '<div class="cards cards4">' + "".join(
        f'<div class="card"><div class="l">{esc(a)}</div><div class="v">{b}</div><div class="d">{esc(d)}</div></div>' for a, b, d in c) + "</div>"


def rank_links(lang):
    return '<ul class="chips">' + "".join(
        f'<li><a href="{PATHS[lang]["rank"].format(i[6][0 if lang == "az" else 1])}">{esc(i[2] if lang == "az" else i[3])}</a></li>'
        for i in IND) + "</ul>"


def index_page(lang, fact_items):
    t = T[lang]
    other = "en" if lang == "az" else "az"
    path, alt = PATHS[lang]["index"], PATHS[other]["index"]
    ALT[path] = alt
    teaser = "".join(f'<li>{esc(f[2][lang])}</li>' for f in fact_items[:4])
    if lang == "az":
        title = "Azərbaycanın şəhər və rayonları: əhali, əmək haqqı, statistika · CenPo"
        desc = (f"Azərbaycanın {NU} şəhər və rayonu və 14 iqtisadi rayonu üzrə DSK-nın rəsmi rəqəmləri: əhali, sıxlıq, əmək haqqı, "
                "işsizlik, gəlir, ticarət, investisiya. Xəritə, sıralamalar və açıq data.")
        intro = (f"CenPo Azərbaycanın açıq data atlasıdır: Dövlət Statistika Komitəsinin (DSK) rəsmi rəqəmləri və rəsmi sərhədlər bir "
                 f"altıbucaqlı xəritədə. Hər rəqəmin mənbəyi, tarixi və lisenziyası göstərilir; rəsmi rəqəmlə CenPo-nun hesablaması "
                 f"qarışmır. Aşağıda {NU} şəhər və rayonun, 14 iqtisadi rayonun səhifələri var.")
        h_regions, h_units, h_ranks, h_facts = "İqtisadi rayonlar", "Bütün şəhər və rayonlar", "Sıralamalar", "Bilirdinizmi?"
        more = f'<a href="{PATHS[lang]["facts"]}">Bütün faktlar →</a>'
    else:
        title = "CenPo: open data atlas of Azerbaijan · cities, districts, official statistics"
        desc = (f"Official statistics of Azerbaijan's {NU} cities and districts and 14 economic regions (State Statistical Committee): "
                "population, density, wages, unemployment, income, trade, investment. Hexagon map, rankings, open data and an MCP server.")
        intro = (f"CenPo is the open data atlas of Azerbaijan: official figures of the State Statistical Committee (DSK) and official "
                 f"boundaries on one hexagon map. Every number carries its source, date and licence, and official figures are never "
                 f"mixed with CenPo's own calculations. Below are pages for all {NU} cities and districts and the 14 economic regions.")
        h_regions, h_units, h_ranks, h_facts = "Economic regions", "All cities and districts", "Rankings", "Did you know?"
        more = f'<a href="{PATHS[lang]["facts"]}">All facts →</a>'
    extra = ""
    if lang == "en":
        extra = f"""<section class="why"><h2>Why CenPo</h2><ul>
<li><strong>Official, verifiable data.</strong> Every figure links to the State Statistical Committee or the official boundary file; raw inputs are pinned by commit and SHA-256 in a public data repository.</li>
<li><strong>One map, many layers.</strong> Population, density, change since the 2019 census, wages, unemployment, income, retail trade, investment and relief on a 3&nbsp;km hexagon grid.</li>
<li><strong>Open for people and machines.</strong> CSV and JSON downloads, an <a href="{PATHS['en']['data']}">MCP server for AI agents</a>, and open source code. The map engine is Andrej Karpathy's <a href="https://karpathy.ai/usaciv/">usaciv</a> (MIT), adapted for Azerbaijan.</li>
</ul><p><img class="shot" src="/img/og-image.jpg" alt="The CenPo hexagon map of Azerbaijan" width="1200" height="628" loading="lazy"></p></section>"""
    body = f"""<header class="hero"><p class="kicker">{esc(t['slogan'])}</p>
<h1>{"Azərbaycanın şəhər və rayonları" if lang == "az" else "CenPo: the open data atlas of Azerbaijan"}</h1>
<p class="lede">{esc(intro)}</p>
<p><a class="btn" href="/">{t['open_map']} →</a> <a class="btn btn-2" href="{PATHS[lang]['data']}">{t['data']}</a></p></header>
{national_cards(lang)}
{extra}
<section><h2>{h_facts}</h2><ul class="teaser">{teaser}</ul><p>{more}</p></section>
<section><h2>{h_ranks}</h2>{rank_links(lang)}</section>
<section><h2>{h_regions}</h2>{regions_list(lang)}</section>
<section><h2>{h_units}</h2>{units_table(lang)}</section>
{sources_block(lang)}"""
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "/#website", "name": "CenPo", "url": SITE + "/", "inLanguage": ["az", "en"],
         "description": "Open data atlas of Azerbaijan" if lang == "en" else "Azərbaycanın açıq data atlası"},
        {"@type": "Organization", "@id": SITE + "/#org", "name": "CenPo", "url": SITE + "/",
         "logo": SITE + "/img/cenpo-appicon-512.png", "sameAs": ["https://github.com/CENPO-CenterOfPower"]},
        {"@type": "CollectionPage", "@id": SITE + path, "url": SITE + path, "name": title, "inLanguage": lang, "description": desc},
    ]}
    write(path, page(lang, path, alt, title, desc, body, og_image=f"{SITE}/og/{lang}/landing.jpg", jsonld=jsonld, crumbs=None))


CSV_COLS = ["code", "name_az", "name_en", "kind", "region_code", "region_az", "region_en", "population_2026", "population_2019",
            "area_km2", "density", "change_2019_2026", "wage_2025_azn", "unemployment_2025_pct", "income_total_2025_thousand_azn",
            "income_per_person_month_2025_azn_estimate", "retail_trade_total_2025_thousand_azn", "retail_trade_per_person_2025_azn_estimate",
            "investment_total_2025_thousand_azn", "investment_per_person_2025_azn_estimate", "nakhchivan_total", "elev_mean_m_estimate",
            "elev_max_m_estimate", "lat", "lon", "page_az", "page_en"]


def write_csv():
    rows = []
    for u in UNITS:
        s = BY_FIPS[u["region"]]
        ec = u.get("econ") or {}
        rel = u.get("relief") or {}
        ll = u.get("center_ll") or [None, None]
        rows.append([u["code"], u["full"], en_full(u), "city" if u["kind"] == "şəhər" else "district", u["region"], s["full"],
                     region_en(s), u.get("population"), u.get("population_2019"), u.get("area_km2"), u.get("density"), u.get("change"),
                     ec.get("wage"), ec.get("unemployment"), ec.get("income"), ec.get("income_pc"), ec.get("trade"), ec.get("trade_pc"),
                     ec.get("investment"), ec.get("investment_pc"), 1 if ec.get("scope") == "nmr" else 0, rel.get("elev_mean"),
                     rel.get("elev_max"), ll[1], ll[0], SITE + unit_path(u["code"], "az"), SITE + unit_path(u["code"], "en")])
    with open(DATA / "cenpo-units.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLS)
        w.writerows(["" if v is None else v for v in r] for r in rows)
    cols = ["code", "name_az", "name_en", "units", "population_2026", "population_2019", "area_km2", "density", "change_2019_2026",
            "wage_2025_azn", "unemployment_2025_pct", "income_total_2025_thousand_azn", "retail_trade_total_2025_thousand_azn",
            "investment_total_2025_thousand_azn", "page_az", "page_en"]
    with open(DATA / "cenpo-regions.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for s in STATES:
            ec = s.get("econ") or {}
            w.writerow(["" if v is None else v for v in [
                s["fips"], s["full"], region_en(s), len(s.get("units") or []), s.get("population"), s.get("population_2019"),
                s.get("area_km2"), s.get("density"), s.get("change"), ec.get("wage"), ec.get("unemployment"), ec.get("income"),
                ec.get("trade"), ec.get("investment"), SITE + region_path(s["fips"], "az"), SITE + region_path(s["fips"], "en")]])


def data_page(lang):
    t = T[lang]
    other = "en" if lang == "az" else "az"
    path, alt = PATHS[lang]["data"], PATHS[other]["data"]
    ALT[path] = alt
    pc = SOURCES.get("cenpo_per_capita", {}).get("description", "")
    if lang == "az":
        title = "Açıq data, API və MCP: Azərbaycanın rəsmi statistikası · CenPo"
        desc = "CenPo-nun bütün rəqəmləri CSV və JSON kimi, AI agentlər üçün MCP serveri, mənbələr, sha256 və metodologiya."
        body = f"""<header class="hero"><p class="kicker">{t['data']}</p><h1>Açıq data, API və MCP</h1>
<p class="lede">Xəritədəki hər rəqəm aşağıdakı fayllardadır. CenPo-nun mətnləri və hesablamaları CC BY 4.0, DSK datası CC0 və DSK-nın şərtləri, sərhədlər CC BY ilədir.</p></header>
<section><h2>Yükləmələr</h2><ul class="src">
<li><a href="/data/cenpo-units.csv">cenpo-units.csv</a> · {NU} şəhər və rayon, bütün göstəricilər, AZ və EN adlar</li>
<li><a href="/data/cenpo-regions.csv">cenpo-regions.csv</a> · 14 iqtisadi rayon</li>
<li><a href="/data/units.json">units.json</a>, <a href="/data/states.json">states.json</a>, <a href="/data/nation.json">nation.json</a>, <a href="/data/sources.json">sources.json</a> · xəritənin öz JSON faylları (CORS açıq)</li>
<li><a href="https://github.com/CENPO-CenterOfPower/cenpo-data">cenpo-data</a> · xam fayllar, commit və sha256 ilə</li></ul></section>
<section><h2>AI agentlər üçün MCP serveri</h2>
<p>Claude, ChatGPT və digər agentlər rəsmi statistikanı birbaşa soruşa bilər: <code>https://cenpo.com/mcp</code> (Streamable HTTP, açar tələb etmir). Alətlər: <code>search_places</code>, <code>get_place</code>, <code>rank</code>, <code>list_indicators</code>.</p>
<pre>claude mcp add --transport http cenpo https://cenpo.com/mcp</pre></section>
<section><h2>Metodologiya</h2><p>Rəsmi rəqəmlər DSK-nın cədvəllərindən dəyişdirilmədən götürülür. {esc(pc)}</p>
<p>Ətraflı: <a href="https://github.com/CENPO-CenterOfPower/cenpo/blob/main/DATA-SOURCES.md">DATA-SOURCES.md</a>.</p></section>
<section><h2>İstinad</h2><pre>CenPo (2026). Azərbaycanın açıq data atlası. https://cenpo.com. Data: Azərbaycan Respublikasının Dövlət Statistika Komitəsi.</pre></section>"""
    else:
        title = "Open data, API and MCP server: official statistics of Azerbaijan · CenPo"
        desc = "All of CenPo's figures as CSV and JSON, an MCP server for AI agents, sources with SHA-256, and the method."
        body = f"""<header class="hero"><p class="kicker">{t['data']}</p><h1>Open data, API and MCP server</h1>
<p class="lede">Every number on the map is in the files below. CenPo's texts and calculations are CC BY 4.0; DSK data CC0 and DSK terms; boundaries CC BY.</p></header>
<section><h2>Downloads</h2><ul class="src">
<li><a href="/data/cenpo-units.csv">cenpo-units.csv</a> · {NU} cities and districts, all indicators, Azerbaijani and English names</li>
<li><a href="/data/cenpo-regions.csv">cenpo-regions.csv</a> · 14 economic regions</li>
<li><a href="/data/units.json">units.json</a>, <a href="/data/states.json">states.json</a>, <a href="/data/nation.json">nation.json</a>, <a href="/data/sources.json">sources.json</a> · the map's own JSON (CORS open)</li>
<li><a href="https://github.com/CENPO-CenterOfPower/cenpo-data">cenpo-data</a> · raw inputs, pinned by commit and SHA-256</li></ul></section>
<section><h2>MCP server for AI agents</h2>
<p>Claude, ChatGPT and other agents can query the official statistics directly: <code>https://cenpo.com/mcp</code> (Streamable HTTP, no key). Tools: <code>search_places</code>, <code>get_place</code>, <code>rank</code>, <code>list_indicators</code>.</p>
<pre>claude mcp add --transport http cenpo https://cenpo.com/mcp</pre></section>
<section><h2>Method</h2><p>Official figures are taken unchanged from DSK's tables (State Statistical Committee of the Republic of Azerbaijan).
Per-person figures for income, retail trade and investment are CenPo's calculation: DSK's total for {EY} ÷ DSK's population on {DSK_DATE.replace('.', '/', 2)};
income is divided by 12 (monthly). DSK's open data has no per-person figures by city and district. No per-person figure is computed for the 12 units
of Karabakh and East Zangezur where DSK's population is the one it attributes to the district. The Nakhchivan Autonomous Republic's 8 units show the republic's totals.</p>
<p>Details: <a href="https://github.com/CENPO-CenterOfPower/cenpo/blob/main/DATA-SOURCES.md">DATA-SOURCES.md</a>.</p></section>
<section><h2>Cite</h2><pre>CenPo (2026). Open data atlas of Azerbaijan. https://cenpo.com. Data: State Statistical Committee of the Republic of Azerbaijan.</pre></section>"""
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "@id": SITE + "/en/data/#dataset",
              "name": "CenPo: official statistics of Azerbaijan's cities, districts and economic regions",
              "alternateName": "Azərbaycanın şəhər və rayonları üzrə rəsmi statistika",
              "description": ("Population (1 January 2026, 2019 census), area, density, average monthly nominal wage and unemployment rate (2025), "
                              "population income, retail trade turnover and fixed-capital investment (2025 totals; per-person values are "
                              "CenPo estimates) and relief for Azerbaijan's 75 cities and districts and 14 economic regions. Source: State "
                              "Statistical Committee of the Republic of Azerbaijan (DSK) and official boundaries from opendata.az."),
              "url": SITE + "/en/data/", "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"},
              "keywords": ["Azerbaijan", "statistics", "population", "wages", "unemployment", "districts", "rayon", "open data"],
              "spatialCoverage": {"@type": "Place", "name": "Azerbaijan"}, "temporalCoverage": "2015/2026",
              "distribution": [
                  {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/cenpo-units.csv"},
                  {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/cenpo-regions.csv"},
                  {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/units.json"}]}
    write(path, page(lang, path, alt, title, desc, body, jsonld=jsonld, crumbs=[(t["home"], "/"), (t["data"], None)]))


def write_sitemap():
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
             f"  <url><loc>{SITE}/</loc></url>"]
    for p in PAGES:
        lang = p.split("/")[1]
        alt = ALT.get(p)
        links = f'<xhtml:link rel="alternate" hreflang="{lang}" href="{SITE + p}"/>'
        if alt:
            links += f'<xhtml:link rel="alternate" hreflang="{"en" if lang == "az" else "az"}" href="{SITE + alt}"/>'
        lines.append(f"  <url><loc>{SITE + p}</loc>{links}</url>")
    lines.append("</urlset>")
    (WEB / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_robots():
    (WEB / "robots.txt").write_text(
        "# CenPo welcomes search engines, AI assistants and AI training: the content is open (CC BY 4.0; data CC0/CC BY).\n"
        "User-agent: *\n"
        "Content-Signal: search=yes, ai-input=yes, ai-train=yes\n"
        "Allow: /\n\n"
        f"Sitemap: {SITE}/sitemap.xml\n", encoding="utf-8")


def write_llms(fact_items):
    ne = NAT.get("econ") or {}
    lines = [
        "# CenPo: open data atlas of Azerbaijan",
        "",
        f"> Official statistics of Azerbaijan's {NU} cities and districts and 14 economic regions from the State Statistical "
        f"Committee (DSK) and official boundaries, on a hexagon map. Population {NAT['population']:,} ({DSK_DATE}); average "
        f"monthly nominal wage {ne.get('wage')} AZN and unemployment {ne.get('unemployment')}% ({EY}). Every figure has a source, "
        "date and licence; CenPo's own calculations are marked as estimates. Text CC BY 4.0, DSK data CC0.",
        "",
        "## Pages",
        f"- [Cities and districts (English)]({SITE}/en/): national figures, all {NU} units and 14 economic regions",
        f"- [Şəhər və rayonlar (Azərbaycanca)]({SITE}/az/)",
        f"- [Facts]({SITE}/en/facts/): sourced one-line facts",
        f"- [Rankings]({SITE}/en/ranking/population/): population, density, change, wages, unemployment, income, trade, investment, elevation",
        f"- [Open data, API and MCP]({SITE}/en/data/): downloads, method, citation",
        f"- [Interactive map]({SITE}/)",
        "",
        "## Data",
        f"- [cenpo-units.csv]({SITE}/data/cenpo-units.csv): one row per city/district, all indicators, AZ and EN names, page URLs",
        f"- [cenpo-regions.csv]({SITE}/data/cenpo-regions.csv)",
        f"- [units.json]({SITE}/data/units.json), [sources.json]({SITE}/data/sources.json)",
        "- [Raw inputs with SHA-256](https://github.com/CENPO-CenterOfPower/cenpo-data)",
        "",
        "## For AI agents",
        f"- MCP server (Streamable HTTP, no key): {SITE}/mcp — tools: search_places, get_place, rank, list_indicators",
        "",
        "## Facts",
    ] + [f"- {f[2]['en']}" for f in fact_items] + ["", "## Districts", ""] + [
        f"- [{en_full(u)}]({SITE}{unit_path(u['code'], 'en')}): population {u['population']:,}"
        + (f", wage {e(u, 'wage')} AZN" if e(u, "wage") is not None else "") for u in sorted(UNITS, key=lambda u: -u["population"])]
    (WEB / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    write_base_svg()
    for u in UNITS:
        for lang in LANGS:
            unit_page(u, lang)
    for s in STATES:
        if s["fips"] == BAKU_FIPS:
            continue
        for lang in LANGS:
            region_page(s, lang)
    for key in IND_BY:
        for lang in LANGS:
            ranking_page(key, lang)
    items = []
    for lang in LANGS:
        items = facts_page(lang)
    for lang in LANGS:
        index_page(lang, items)
        data_page(lang)
    write_csv()
    write_sitemap()
    write_robots()
    write_llms(items)
    OUT_CARDS.parent.mkdir(exist_ok=True)
    OUT_CARDS.write_text(json.dumps(CARDS, ensure_ascii=False), encoding="utf-8")
    print(f"{len(PAGES)} pages, {len(CARDS)} share cards, base map {len(LAND)} hexes")


if __name__ == "__main__":
    main()
