"""Static pages for search engines, AI crawlers and sharing.

One page per city/rayon (75) and economic region (13; Bakı is both and keeps its city page) in five languages
(Azerbaijani, English, Turkish, Chinese, Russian), plus indexes, rankings, facts, an open-data page, CSV downloads, sitemap.xml,
robots.txt and llms.txt. Everything is generated from web/data/*.json, so the pages say exactly what the map says, with
the same "Rəsmi" / "Təxmin" tags.

    python3 -I pipeline/build_pages.py web      # pages, CSVs, sitemap, robots, llms.txt, build/og-cards.json
    node pipeline/og_cards.mjs web              # share images listed in build/og-cards.json (Playwright)
    node pipeline/posters.mjs web               # /az/, /en/, /tr/, /zh/, /ru/ previews (og/<lang>/landing.jpg) and map posters

The map app keeps "/" (its language: ?lang=az|en|tr|zh|ru); pages live under /az/, /en/, /tr/, /zh/ and /ru/.

Place names: the official Azerbaijani name in AZ and TR, the official English romanisation (DSK's English tables) in EN
and ZH, 巴库 for Bakı in ZH (its long-established Chinese name), and in RU the names of official Azerbaijani Russian
usage (Шекинский район, Ханкенди; RU below). Generic words (rayon, city, economic region) are translated; no other
names are used.
"""

from __future__ import annotations

import csv
import functools
import html
import json
import math
import re
import sys
import urllib.parse
from pathlib import Path

SITE = "https://cenpo.com"
WEB = Path(sys.argv[1] if len(sys.argv) > 1 else "web")
ROOT = WEB.parent
DATA = WEB / "data"
OUT_CARDS = ROOT / "build" / "og-cards.json"
LANGS = ("az", "en", "tr", "zh", "ru")
HREFLANG = {"az": "az", "en": "en", "tr": "tr", "zh": "zh-Hans", "ru": "ru"}
LANG_LABEL = {"az": "AZ", "en": "EN", "tr": "TR", "zh": "中文", "ru": "RU"}
LANG_NAME = {"az": "Azərbaycanca", "en": "English", "tr": "Türkçe", "zh": "简体中文", "ru": "Русский"}
LOCALE = {"az": "az_AZ", "en": "en_GB", "tr": "tr_TR", "zh": "zh_CN", "ru": "ru_RU"}
X_DEFAULT = "en"  # for readers whose language is none of the four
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpi as _cpi  # noqa: E402  (consumer price index by city and district, DSK)

import msme as _msme  # noqa: E402  (micro, small and medium enterprises by city and district, DSK)

import banking as _banking  # noqa: E402  (Central Bank: credit, deposits, POS terminals and ATMs by city and district)

PRICES = _cpi.build(UNITS)
MSME = _msme.build(UNITS)
BANK = _banking.build(UNITS)
import taxpayers as _taxpayers  # noqa: E402  (the State Tax Service's list of the 100 largest taxpayers)
import buyers as _buyers  # noqa: E402  (the 100 largest buyers of public contracts, etender.gov.az)
import companies as _companies  # noqa: E402  (B2B profiles of tender winners and largest taxpayers that have an own site)
import household as _household  # noqa: E402  (B2C: household survey 2025, living minimum 2026)
import trust as _trust  # noqa: E402  (who says what: trust level and layer of every public data file)

TAX = _taxpayers.build()
BANK_L = {  # credit portfolio, deposit portfolio, average credit rate, POS terminals / ATMs (end of October 2026)
    "az": ("Kredit portfeli (oktyabr 2026)", "Əmanət portfeli (oktyabr 2026)", "Kreditlər üzrə orta faiz dərəcəsi (oktyabr 2026)", "POS-terminal / bankomat sayı (oktyabr 2026)"),
    "en": ("Credit portfolio (October 2026)", "Deposit portfolio (October 2026)", "Average credit interest rate (October 2026)", "POS terminals / ATMs (October 2026)"),
    "tr": ("Kredi portföyü (ekim 2026)", "Mevduat portföyü (ekim 2026)", "Kredilerde ortalama faiz oranı (ekim 2026)", "POS terminali / ATM sayısı (ekim 2026)"),
    "zh": ("信贷余额（2026年10月）", "存款余额（2026年10月）", "贷款平均利率（2026年10月）", "POS终端 / ATM数量（2026年10月）"),
    "ru": ("Кредитный портфель (октябрь 2026)", "Портфель депозитов (октябрь 2026)", "Средняя ставка по кредитам (октябрь 2026)", "POS-терминалов / банкоматов (октябрь 2026)"),
}
BANK_SRC = {"az": "Mərkəzi Bank, navigation.e-cbar.az", "en": "Central Bank, navigation.e-cbar.az", "tr": "Merkez Bankası, navigation.e-cbar.az",
            "zh": "央行，navigation.e-cbar.az", "ru": "Центральный банк, navigation.e-cbar.az"}
MSME_L = {
    "az": ("Mikro, kiçik və orta müəssisələr (aktiv), {y}", "1000 nəfərə düşən mikro, kiçik və orta müəssisə, {y}"),
    "en": ("Active micro, small and medium enterprises, {y}", "Micro, small and medium enterprises per 1,000 residents, {y}"),
    "tr": ("Faal mikro, küçük ve orta işletmeler, {y}", "1000 kişiye düşen mikro, küçük ve orta işletme, {y}"),
    "zh": ("活跃的微型、小型和中型企业，{y}年", "每千居民微型、小型和中型企业数，{y}年"),
    "ru": ("Действующие микро-, малые и средние предприятия, {y}", "Микро-, малых и средних предприятий на 1000 жителей, {y}"),
}
MSME_SRC = {"az": "DSK, sahibkarlıq cədvəli 3", "en": "DSK, small business table 3", "tr": "DSK, girişimcilik tablo 3",
            "zh": "DSK，小企业表3", "ru": "ГКС, малое предпринимательство, таблица 3"}
CPI_L = {  # label of the unit-page row, and the title of the national figures
    "az": "Qiymət artımı (istehlak qiymətləri indeksi), {y}", "en": "Consumer price inflation, {y}",
    "tr": "Fiyat artışı (tüketici fiyat endeksi), {y}", "zh": "消费价格涨幅，{y}年", "ru": "Рост потребительских цен, {y}",
}
CPI_SRC = {"az": "DSK, qiymət indeksi, cədvəl 1.7", "en": "DSK, price index, table 1.7", "tr": "DSK, fiyat endeksi, tablo 1.7",
           "zh": "DSK，价格指数，表1.7", "ru": "ГКС, индекс цен, таблица 1.7"}

# --------------------------------------------------------------------------------------------------------------------
# names, slugs, numbers, dates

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


ZH_UNIT = {"AZ-BA": "巴库"}   # long-established Chinese names; every other place keeps its official romanisation
ZH_REGION = {"01": "巴库"}

# Russian: the names of official Azerbaijani Russian usage (the decree of 07.07.2021, AZERTAC): short name, full name
RU_UNIT = {
    "AZ-BA": ("Баку", "Баку"), "AZ-NV": ("Нахчыван", "Нахчыван"), "AZ-BAB": ("Бабек", "Бабекский район"),
    "AZ-CUL": ("Джульфа", "Джульфинский район"), "AZ-KAN": ("Кенгерли", "Кенгерлинский район"),
    "AZ-ORD": ("Ордубад", "Ордубадский район"), "AZ-SAD": ("Садарак", "Садаракский район"),
    "AZ-SAH": ("Шахбуз", "Шахбузский район"), "AZ-SAR": ("Шарур", "Шарурский район"), "AZ-SM": ("Сумгайыт", "Сумгайыт"),
    "AZ-ABS": ("Абшерон", "Абшеронский район"), "AZ-XIZ": ("Хызы", "Хызинский район"), "AZ-AGU": ("Агсу", "Агсуинский район"),
    "AZ-ISM": ("Исмаиллы", "Исмаиллинский район"), "AZ-QOB": ("Гобустан", "Гобустанский район"),
    "AZ-SMI": ("Шамахы", "Шамахинский район"), "AZ-GA": ("Гянджа", "Гянджа"), "AZ-NA": ("Нафталан", "Нафталан"),
    "AZ-DAS": ("Дашкесан", "Дашкесанский район"), "AZ-GOR": ("Геранбой", "Геранбойский район"),
    "AZ-GYG": ("Гёйгёль", "Гёйгёльский район"), "AZ-SMX": ("Самух", "Самухский район"), "AZ-XA": ("Ханкенди", "Ханкенди"),
    "AZ-AGC": ("Агджабеди", "Агджабединский район"), "AZ-AGM": ("Агдам", "Агдамский район"),
    "AZ-BAR": ("Барда", "Бардинский район"), "AZ-FUZ": ("Физули", "Физулинский район"),
    "AZ-XCI": ("Ходжалы", "Ходжалинский район"), "AZ-XVD": ("Ходжавенд", "Ходжавендский район"),
    "AZ-SUS": ("Шуша", "Шушинский район"), "AZ-TAR": ("Тертер", "Тертерский район"),
    "AZ-AGA": ("Агстафа", "Агстафинский район"), "AZ-GAD": ("Гедабек", "Гедабекский район"),
    "AZ-QAZ": ("Газах", "Газахский район"), "AZ-SKR": ("Шамкир", "Шамкирский район"), "AZ-TOV": ("Товуз", "Товузский район"),
    "AZ-XAC": ("Хачмаз", "Хачмазский район"), "AZ-QBA": ("Губа", "Губинский район"), "AZ-QUS": ("Гусар", "Гусарский район"),
    "AZ-SIY": ("Сиязань", "Сиязаньский район"), "AZ-SBN": ("Шабран", "Шабранский район"),
    "AZ-AST": ("Астара", "Астаринский район"), "AZ-CAL": ("Джалилабад", "Джалилабадский район"),
    "AZ-LER": ("Лерик", "Лерикский район"), "AZ-LAN": ("Ленкорань", "Ленкоранский район"),
    "AZ-MAS": ("Масаллы", "Масаллинский район"), "AZ-YAR": ("Ярдымлы", "Ярдымлинский район"),
    "AZ-MI": ("Мингечевир", "Мингечевир"), "AZ-AGS": ("Агдаш", "Агдашский район"), "AZ-GOY": ("Гёйчай", "Гёйчайский район"),
    "AZ-KUR": ("Кюрдамир", "Кюрдамирский район"), "AZ-UCA": ("Уджар", "Уджарский район"), "AZ-YEV": ("Евлах", "Евлахский район"),
    "AZ-ZAR": ("Зардаб", "Зардабский район"), "AZ-BEY": ("Бейляган", "Бейляганский район"),
    "AZ-IMI": ("Имишли", "Имишлинский район"), "AZ-SAT": ("Саатлы", "Саатлинский район"),
    "AZ-SAB": ("Сабирабад", "Сабирабадский район"), "AZ-BAL": ("Балакен", "Балакенский район"), "AZ-QAX": ("Гах", "Гахский район"),
    "AZ-QAB": ("Габала", "Габалинский район"), "AZ-OGU": ("Огуз", "Огузский район"), "AZ-SAK": ("Шеки", "Шекинский район"),
    "AZ-ZAQ": ("Загатала", "Загатальский район"), "AZ-CAB": ("Джебраил", "Джебраильский район"),
    "AZ-KAL": ("Кельбаджар", "Кельбаджарский район"), "AZ-QBI": ("Губадлы", "Губадлинский район"),
    "AZ-LAC": ("Лачин", "Лачинский район"), "AZ-ZAN": ("Зангилан", "Зангиланский район"), "AZ-SR": ("Ширван", "Ширван"),
    "AZ-BIL": ("Билясувар", "Билясуварский район"), "AZ-HAC": ("Гаджигабул", "Гаджигабульский район"),
    "AZ-NEF": ("Нефтчала", "Нефтчалинский район"), "AZ-SAL": ("Сальян", "Сальянский район"), "CP-AGD": ("Агдере", "Агдеринский район"),
}
RU_REGION = {
    "01": ("Баку", "Бакинский экономический район"), "02": ("Нахчыван", "Нахчыванский экономический район"),
    "03": ("Абшерон–Хызы", "Абшерон-Хызинский экономический район"), "04": ("Нагорный Ширван", "Нагорно-Ширванский экономический район"),
    "05": ("Гянджа–Дашкесан", "Гянджа-Дашкесанский экономический район"), "06": ("Карабах", "Карабахский экономический район"),
    "07": ("Газах–Товуз", "Газах-Товузский экономический район"), "08": ("Губа–Хачмаз", "Губа-Хачмазский экономический район"),
    "09": ("Ленкорань–Астара", "Ленкорань-Астаринский экономический район"), "10": ("Центральный Аран", "Центрально-Аранский экономический район"),
    "11": ("Мил–Мугань", "Мил-Муганский экономический район"), "12": ("Шеки–Загатала", "Шеки-Загатальский экономический район"),
    "13": ("Восточный Зангезур", "Восточно-Зангезурский экономический район"), "14": ("Ширван–Сальян", "Ширван-Сальянский экономический район"),
}
# Bakı's 12 city districts: Azerbaijani name → Russian adjective (Сабунчинский район)
RU_BAKU = {"Binəqədi": "Бинагадинский", "Xətai": "Хатаинский", "Xəzər": "Хазарский", "Qaradağ": "Гарадагский",
           "Nərimanov": "Наримановский", "Nəsimi": "Насиминский", "Nizami": "Низаминский", "Pirallahı": "Пираллахинский",
           "Sabunçu": "Сабунчинский", "Səbail": "Сабаильский", "Suraxanı": "Сураханский", "Yasamal": "Ясамальский"}


def ru_plural(n, forms):
    """forms: (1, 2–4, 5+): ("манат", "маната", "манатов")."""
    n = abs(int(n)) % 100
    if 11 <= n <= 14:
        return forms[2]
    n %= 10
    return forms[0] if n == 1 else forms[1] if 2 <= n <= 4 else forms[2]


RU_PEOPLE = ("человек", "человека", "человек")
RU_MANAT = ("манат", "маната", "манатов")
RU_CD = ("город и район", "города и района", "городов и районов")


def uname(u, lang) -> str:
    """Short name: Şəki / Shaki / Şəki / Shaki / Шеки."""
    if lang in ("az", "tr"):
        return u["name"]
    if lang == "ru":
        return RU_UNIT[u["code"]][0]
    if lang == "zh" and u["code"] in ZH_UNIT:
        return ZH_UNIT[u["code"]]
    return en_name(u)


def ufull(u, lang) -> str:
    """Full name: Şəki rayonu / Shaki District / Şəki rayonu / Shaki 区; cities keep the bare name outside AZ."""
    city = u["kind"] == "şəhər"
    if lang == "az":
        return u["full"]
    if lang == "en":
        return en_full(u)
    if lang == "tr":
        return u["name"] if city else f"{u['name']} rayonu"
    if lang == "ru":
        return RU_UNIT[u["code"]][1]
    n = uname(u, "zh")
    return n if city else f"{n} 区"


def rname(s, lang) -> str:
    if lang in ("az", "tr"):
        return s["name"]
    if lang == "ru":
        return RU_REGION[s["fips"]][0]
    if lang == "zh" and s["fips"] in ZH_REGION:
        return ZH_REGION[s["fips"]]
    return s["name_en"]


def rfull(s, lang) -> str:
    if lang == "az":
        return s["full"]                       # "Şəki–Zaqatala iqtisadi rayonu"
    if lang == "en":
        return f"{s['name_en']} economic region"
    if lang == "tr":
        return f"{s['name']} ekonomik bölgesi"
    if lang == "ru":
        return RU_REGION[s["fips"]][1]
    return f"{ZH_REGION[s['fips']]}经济区" if s["fips"] in ZH_REGION else f"{s['name_en']} 经济区"


def region_az(s) -> str:
    return s["full"]


def region_en(s) -> str:
    return f"{s['name_en']} economic region"


UNIT_SLUG = {"az": {u["code"]: slugify(u["name"]) for u in UNITS}, "en": {u["code"]: slugify(en_name(u)) for u in UNITS}}
REGION_SLUG = {"az": {s["fips"]: slugify(s["name"]) for s in STATES}, "en": {s["fips"]: slugify(s["name_en"]) for s in STATES}}
UNIT_SLUG["tr"], UNIT_SLUG["zh"], UNIT_SLUG["ru"] = UNIT_SLUG["az"], UNIT_SLUG["en"], UNIT_SLUG["en"]
REGION_SLUG["tr"], REGION_SLUG["zh"], REGION_SLUG["ru"] = REGION_SLUG["az"], REGION_SLUG["en"], REGION_SLUG["en"]
assert set(RU_UNIT) == {u["code"] for u in UNITS}, "RU_UNIT must name every unit"
assert set(RU_REGION) == {s["fips"] for s in STATES}, "RU_REGION must name every economic region"
BAKU_FIPS = "01"  # Bakı is a city and an economic region at once: the city page serves both

PATHS = {
    "az": {"index": "/az/", "region": "/az/iqtisadi-rayon/{}/", "rank": "/az/reytinq/{}/", "facts": "/az/bilirdinizmi/",
           "data": "/az/aciq-data/"},
    "en": {"index": "/en/", "region": "/en/region/{}/", "rank": "/en/ranking/{}/", "facts": "/en/facts/",
           "data": "/en/data/"},
    "tr": {"index": "/tr/", "region": "/tr/ekonomik-bolge/{}/", "rank": "/tr/siralama/{}/", "facts": "/tr/biliyor-muydunuz/",
           "data": "/tr/acik-veri/"},
    "zh": {"index": "/zh/", "region": "/zh/region/{}/", "rank": "/zh/ranking/{}/", "facts": "/zh/facts/",
           "data": "/zh/data/"},
    "ru": {"index": "/ru/", "region": "/ru/region/{}/", "rank": "/ru/ranking/{}/", "facts": "/ru/facts/",
           "data": "/ru/data/"},
}
STATS_SLUG = {"az": "gostericiler", "en": "indicators", "tr": "gostergeler", "zh": "indicators", "ru": "indicators"}  # topic hub
JOIN_SLUG = {"az": "qosul", "en": "join", "tr": "katil", "zh": "join", "ru": "join"}  # membership page the map board links to
TAX_SLUG = {"az": "vergi-odeyicileri", "en": "taxpayers", "tr": "vergi-mukellefleri", "zh": "taxpayers", "ru": "taxpayers"}  # 100 largest taxpayers
CO_SLUG = {"az": "sirketler", "en": "companies", "tr": "sirketler", "zh": "companies", "ru": "companies"}  # B2B company profiles
INV_SLUG = {"az": "investisiya", "en": "investment", "tr": "yatirim", "zh": "investment", "ru": "investment"}  # investment page
LAY_SLUG = {"az": "senaye-ve-tehsil", "en": "industry-and-education", "tr": "sanayi-ve-egitim", "zh": "industry-and-education", "ru": "industry-and-education"}
LAWSLUG = {"az": "qanunlar", "en": "laws", "tr": "yasalar", "zh": "laws", "ru": "laws"}
QSLUG = {"az": "zelzeleler", "en": "earthquakes", "tr": "depremler", "zh": "earthquakes", "ru": "earthquakes"}  # earthquake page
# downloadable maps (pipeline/maps_spec.json; the files come from pipeline/maps.mjs)
MAPSPEC = json.loads((Path(__file__).resolve().parent / "maps_spec.json").read_text(encoding="utf-8"))
for lang in LANGS:
    PATHS[lang]["maps"] = f"/{lang}/{MAPSPEC['index']['slug'][lang]}/"
    PATHS[lang]["map"] = f"/{lang}/{MAPSPEC['index']['slug'][lang]}/{{}}/"
    PATHS[lang]["quakes"] = f"/{lang}/{QSLUG[lang]}/"
    PATHS[lang]["ai"] = f"/{lang}/ai/"
    PATHS[lang]["invest"] = f"/{lang}/{INV_SLUG[lang]}/"
    PATHS[lang]["taxpayers"] = f"/{lang}/{TAX_SLUG[lang]}/"
    PATHS[lang]["companies"] = f"/{lang}/{CO_SLUG[lang]}/"
    PATHS[lang]["join"] = f"/{lang}/{JOIN_SLUG[lang]}/"
    PATHS[lang]["stats"] = f"/{lang}/{STATS_SLUG[lang]}/"
    PATHS[lang]["layers"] = f"/{lang}/{LAY_SLUG[lang]}/"
    PATHS[lang]["laws"] = f"/{lang}/{LAWSLUG[lang]}/"
for lang in LANGS:
    assert len(set(UNIT_SLUG[lang].values())) == NU, f"duplicate {lang} unit slugs"
    assert len(set(REGION_SLUG[lang].values())) == len(STATES), f"duplicate {lang} region slugs"
    reserved = {p.split("/")[2] for p in PATHS[lang].values() if p.count("/") > 2}
    assert not reserved & set(UNIT_SLUG[lang].values()), f"{lang}: a unit slug clashes with a section"


def unit_path(code, lang):
    return f"/{lang}/{UNIT_SLUG[lang][code]}/"


def region_path(fips, lang):
    if fips == BAKU_FIPS:
        return unit_path("AZ-BA", lang)
    return PATHS[lang]["region"].format(REGION_SLUG[lang][fips])


def map_href(lang, frag=""):
    """The map app in this page's language, optionally at a view (#unit=…, #lens=…)."""
    return f"/?lang={lang}" + (f"#{frag}" if frag else "")


def esc(s) -> str:
    return html.escape(str(s), quote=True)


_ZH_GAP = re.compile(r"(?<=[\u3400-\u9fff])(?=[A-Za-zÀ-ɏ])|(?<=[A-Za-zÀ-ɏ])(?=[\u3400-\u9fff])")


def zh_space(text: str) -> str:
    """A space between Chinese characters and Latin words (Shaki 区, 按 CenPo 的计算), as Chinese web text usually has."""
    return _ZH_GAP.sub(" ", text)


SEP = {"az": (NBSP, ","), "en": (",", "."), "tr": (".", ","), "zh": (",", "."), "ru": (NBSP, ",")}  # thousands, decimal


def num(x, lang, d=0) -> str:
    if x is None:
        return "–"
    s = f"{x:,.{d}f}"
    th, dc = SEP[lang]
    return s.replace(",", "\x00").replace(".", dc).replace("\x00", th)


def _pc(s, lang):  # Turkish writes the sign first: %5,2
    return f"%{s}" if lang == "tr" else f"{s}%"


def pct(x, lang, d=1, signed=False) -> str:
    """x as a fraction: 0.026 → 2,6% / 2.6% / %2,6."""
    if x is None:
        return "–"
    v = x * 100
    s = num(abs(v), lang, d)
    sign = ("+" if v > 0.0005 else "−" if v < -0.0005 else "") if signed else ("−" if v < 0 else "")
    return sign + _pc(s, lang)


def rate(x, lang, d=1) -> str:  # already a percent (5.2 → 5,2%)
    return "–" if x is None else _pc(num(x, lang, d), lang)


CUR = {"az": "₼", "en": "AZN", "tr": "manat", "zh": "马纳特", "ru": "манатов"}


def azn_gen(x, lang, d=0) -> str:
    """After a Russian preposition (с, до, около) the noun is genitive plural: до 1 103 манатов."""
    if lang == "ru" and x is not None:
        return f"{num(x, lang, d)}{NBSP}{RU_MANAT[2] if d == 0 else RU_MANAT[1]}"
    return azn(x, lang, d)


def azn(x, lang, d=0) -> str:
    if x is None:
        return "–"
    if lang == "ru":  # 1 манат, 3 маната, 5 манатов; a fraction takes "маната"
        word = ru_plural(round(x), RU_MANAT) if d == 0 else RU_MANAT[1]
        return f"{num(x, lang, d)}{NBSP}{word}"
    return f"{num(x, lang, d)}{CUR[lang]}" if lang == "zh" else f"{num(x, lang, d)}{NBSP}{CUR[lang]}"


def azn_card(x, lang) -> str:
    """A stat card's big figure: Russian takes the manat sign there (699 ₼); 699 манатов does not fit the card."""
    if lang == "ru" and x is not None:
        return f"{num(x, lang)}{NBSP}₼"
    return azn(x, lang)


BIG = {"az": (("mlrd", 1e9), ("mln", 1e6), ("min", 1e3)), "en": (("bn", 1e9), ("mn", 1e6), ("k", 1e3)),
       "tr": (("milyar", 1e9), ("milyon", 1e6), ("bin", 1e3)), "zh": (("亿", 1e8), ("万", 1e4)),
       "ru": (("млрд", 1e9), ("млн", 1e6), ("тыс.", 1e3))}


def big_azn(x, lang) -> str:
    """x in manat → 55,6 mlrd ₼ / 55.6 bn AZN / 55,6 milyar manat / 556亿马纳特."""
    if x is None:
        return "–"
    a = abs(x)
    for u, f in BIG[lang]:
        if a >= f or f == BIG[lang][-1][1]:
            v = x / f
            break
    d = 0 if abs(v) >= 100 else 1 if abs(v) >= 10 else 2
    if lang == "zh":
        return f"{num(v, lang, d)}{u}{CUR[lang]}"
    return f"{num(v, lang, d)}{NBSP}{u}{NBSP}{CUR[lang]}"


def ordinal(n: int, lang: str) -> str:
    if lang == "en":
        suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
        return f"{n}{suf}"
    if lang == "tr":
        return f"{n}."
    if lang == "zh":
        return f"第{n}"
    if lang == "ru":
        return f"{n}-е"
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


MONTHS = {"en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December"],
          "tr": ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım",
                 "Aralık"],
          "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
                 "декабря"]}


def date_l(d: str, lang: str) -> str:
    """'01.01.2026' in the page's language."""
    try:
        dd, mm, yy = (int(x) for x in d.split("."))
    except ValueError:
        return d
    if lang == "az":
        return d
    if lang == "zh":
        return f"{yy}年{mm}月{dd}日"
    if lang == "ru":
        return f"{dd}\u00a0{MONTHS['ru'][mm - 1]} {yy}\u00a0г."  # no-break spaces: 1 января 2026 г. stays on one line
    return f"{dd} {MONTHS[lang][mm - 1]} {yy}"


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


# --------------------------------------------------------------------------------------------------------------------
# indicators: key, value getter, labels, tag, unit formatter, ranking slugs, descriptions

def e(u, k):
    return (u.get("econ") or {}).get(k)


def rl(u, k):
    return (u.get("relief") or {}).get(k)


def km2(lang):  # Russian writes км², м
    return "км²" if lang == "ru" else "km²"


def mtr(lang):
    return "м" if lang == "ru" else "m"


def _dens(v, l):
    return f"{num(v, l, 0 if v >= 100 else 1)}{NBSP}/{km2(l)}"


IND = [
    dict(key="population", get=lambda u: u.get("population"), tag="official", fmt=lambda v, l: num(v, l),
         label={"az": "Əhali", "en": "Population", "tr": "Nüfus", "zh": "人口", "ru": "Население"},
         slug={"az": "ehali", "en": "population", "tr": "nufus", "zh": "population", "ru": "population"},
         desc={"az": f"Əhalinin sayı, {DSK_DATE} vəziyyətinə (DSK).", "en": f"Population on {date_l(DSK_DATE, 'en')} (DSK).",
               "tr": f"{date_l(DSK_DATE, 'tr')} itibarıyla nüfus (DSK).", "zh": f"截至{date_l(DSK_DATE, 'zh')}的人口（DSK）。", "ru": f"Численность населения на {date_l(DSK_DATE, 'ru')} (DSK)."},
         lens="density"),
    dict(key="density", get=lambda u: u.get("density"), tag="official", fmt=_dens,
         label={"az": "Əhalinin sıxlığı", "en": "Population density", "tr": "Nüfus yoğunluğu", "zh": "人口密度", "ru": "Плотность населения"},
         slug={"az": "sixliq", "en": "density", "tr": "nufus-yogunlugu", "zh": "density", "ru": "density"},
         desc={"az": "Km²-ə düşən əhali (DSK).", "en": "People per km² (DSK).", "tr": "Kilometrekare başına düşen nüfus (DSK).",
               "zh": "每平方公里人口（DSK）。", "ru": "Число жителей на 1 км² (DSK)."},
         lens="density"),
    dict(key="change", get=lambda u: u.get("change"), tag="official", fmt=lambda v, l: pct(v, l, 1, signed=True),
         label={"az": "Əhali dəyişikliyi, 2019→2026", "en": "Population change, 2019→2026", "tr": "Nüfus değişimi, 2019→2026",
                "zh": "人口变化，2019→2026", "ru": "Изменение численности населения, 2019→2026"},
         slug={"az": "ehali-deyisikliyi", "en": "population-change", "tr": "nufus-degisimi", "zh": "population-change", "ru": "population-change"},
         desc={"az": "2019-cu il siyahıyaalmasından 01.01.2026-ya qədər (DSK).", "en": "From the 2019 census to 1 January 2026 (DSK).",
               "tr": "2019 nüfus sayımından 1 Ocak 2026'ya kadar (DSK).", "zh": "从2019年人口普查到2026年1月1日（DSK）。", "ru": "С переписи 2019 года по 1 января 2026\u00a0г. (DSK)."},
         lens="change"),
    dict(key="wage", get=lambda u: e(u, "wage"), tag="official", fmt=lambda v, l: azn(v, l),
         label={"az": f"Orta aylıq nominal əmək haqqı, {EY}", "en": f"Average monthly nominal wage, {EY}",
                "tr": f"Ortalama aylık nominal ücret, {EY}", "zh": f"月均名义工资，{EY}年", "ru": f"Средняя месячная номинальная зарплата, {EY}"},
         slug={"az": "emek-haqqi", "en": "wages", "tr": "ucretler", "zh": "wages", "ru": "wages"},
         desc={"az": "DSK açıq data, cədvəl DT_AB_080.", "en": "DSK open data, table DT_AB_080.",
               "tr": "DSK açık verisi, tablo DT_AB_080.", "zh": "DSK开放数据，表DT_AB_080。", "ru": "Открытые данные DSK, таблица DT_AB_080."},
         lens="wage"),
    dict(key="unemployment", get=lambda u: e(u, "unemployment"), tag="official", fmt=lambda v, l: rate(v, l),
         label={"az": f"İşsizlik səviyyəsi, {EY}", "en": f"Unemployment rate, {EY}", "tr": f"İşsizlik oranı, {EY}",
                "zh": f"失业率，{EY}年", "ru": f"Уровень безработицы, {EY}"},
         slug={"az": "issizlik", "en": "unemployment", "tr": "issizlik", "zh": "unemployment", "ru": "unemployment"},
         desc={"az": "DSK açıq data, cədvəl DT_AB_076.", "en": "DSK open data, table DT_AB_076.",
               "tr": "DSK açık verisi, tablo DT_AB_076.", "zh": "DSK开放数据，表DT_AB_076。", "ru": "Открытые данные DSK, таблица DT_AB_076."},
         lens="unemployment"),
    dict(key="income_pc", get=lambda u: e(u, "income_pc"), tag="estimate", fmt=lambda v, l: azn(v, l),
         label={"az": f"Adambaşına gəlir, ayda, {EY}", "en": f"Income per person, monthly, {EY}",
                "tr": f"Kişi başına gelir, aylık, {EY}", "zh": f"人均收入（每月），{EY}年", "ru": f"Доход на душу населения, в месяц, {EY}"},
         slug={"az": "gelir", "en": "income", "tr": "gelir", "zh": "income", "ru": "income"},
         desc={"az": "CenPo hesablaması: əhalinin gəlirləri (DSK, DT_BA_362) ÷ əhali ÷ 12.",
               "en": "CenPo calculation: population income (DSK, DT_BA_362) ÷ population ÷ 12.",
               "tr": "CenPo hesaplaması: nüfusun gelirleri (DSK, DT_BA_362) ÷ nüfus ÷ 12.",
               "zh": "CenPo计算：居民收入（DSK，DT_BA_362）÷ 人口 ÷ 12。", "ru": "Расчёт CenPo: доходы населения (DSK, DT_BA_362) ÷ население ÷ 12."},
         lens="income"),
    dict(key="trade_pc", get=lambda u: e(u, "trade_pc"), tag="estimate", fmt=lambda v, l: azn(v, l),
         label={"az": f"Adambaşına pərakəndə ticarət, ildə, {EY}", "en": f"Retail trade per person, yearly, {EY}",
                "tr": f"Kişi başına perakende ticaret, yıllık, {EY}", "zh": f"人均零售额（每年），{EY}年", "ru": f"Розничная торговля на душу населения, в год, {EY}"},
         slug={"az": "ticaret", "en": "retail-trade", "tr": "perakende-ticaret", "zh": "retail-trade", "ru": "retail-trade"},
         desc={"az": "CenPo hesablaması: pərakəndə ticarət dövriyyəsi (DSK, DT_BG_025) ÷ əhali.",
               "en": "CenPo calculation: retail trade turnover (DSK, DT_BG_025) ÷ population.",
               "tr": "CenPo hesaplaması: perakende ticaret hacmi (DSK, DT_BG_025) ÷ nüfus.",
               "zh": "CenPo计算：零售贸易额（DSK，DT_BG_025）÷ 人口。", "ru": "Расчёт CenPo: оборот розничной торговли (DSK, DT_BG_025) ÷ население."},
         lens="trade"),
    dict(key="investment_pc", get=lambda u: e(u, "investment_pc"), tag="estimate", fmt=lambda v, l: azn(v, l),
         label={"az": f"Adambaşına investisiya, ildə, {EY}", "en": f"Fixed-capital investment per person, yearly, {EY}",
                "tr": f"Kişi başına sabit sermaye yatırımı, yıllık, {EY}", "zh": f"人均固定资产投资（每年），{EY}年", "ru": f"Инвестиции в основной капитал на душу населения, в год, {EY}"},
         slug={"az": "investisiya", "en": "investment", "tr": "yatirim", "zh": "investment", "ru": "investment"},
         desc={"az": "CenPo hesablaması: əsas kapitala investisiyalar (DSK, DT_BE_039–118) ÷ əhali.",
               "en": "CenPo calculation: fixed-capital investment (DSK, DT_BE_039–118) ÷ population.",
               "tr": "CenPo hesaplaması: sabit sermaye yatırımları (DSK, DT_BE_039–118) ÷ nüfus.",
               "zh": "CenPo计算：固定资产投资（DSK，DT_BE_039–118）÷ 人口。", "ru": "Расчёт CenPo: инвестиции в основной капитал (DSK, DT_BE_039–118) ÷ население."},
         lens="investment"),
    dict(key="elev_mean", get=lambda u: rl(u, "elev_mean"), tag="estimate", fmt=lambda v, l: f"{num(v, l)}{NBSP}{mtr(l)}",
         label={"az": "Orta hündürlük", "en": "Mean elevation", "tr": "Ortalama rakım", "zh": "平均海拔", "ru": "Средняя высота"},
         slug={"az": "hundurluk", "en": "elevation", "tr": "rakim", "zh": "elevation", "ru": "elevation"},
         desc={"az": "Altıbucaqlılar üzrə orta (NASA/GEBCO 1′, ETOPO1).", "en": "Mean over the map's hexagons (NASA/GEBCO 1′, ETOPO1).",
               "tr": "Haritanın altıgenleri üzerinden ortalama (NASA/GEBCO 1′, ETOPO1).",
               "zh": "按地图六边形计算的平均值（NASA/GEBCO 1′，ETOPO1）。", "ru": "Среднее по шестиугольникам карты (NASA/GEBCO 1′, ETOPO1)."},
         lens="elev"),
]
IND_BY = {i["key"]: i for i in IND}


def ranks_of(key):
    get = IND_BY[key]["get"]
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
# words

NAME = {"az": "Güc Mərkəzi", "en": "Center of Power", "tr": "Güç Merkezi", "zh": "力量中心", "ru": "Центр силы"}
ORG_LD = ({"@context": "https://schema.org", "@type": "WebSite", "name": "CenPo", "alternateName": list(NAME.values())[1:2] + [NAME["az"], NAME["tr"], NAME["zh"], NAME["ru"]],
          "url": "https://cenpo.com/", "publisher": {"@type": "Organization", "name": "CenPo", "alternateName": "Center of Power", "url": "https://cenpo.com/"}})


T = {
    "az": {
        "map": "Xəritə", "units": "Şəhər və rayonlar", "ranks": "Sıralamalar", "facts": "Bilirdinizmi?", "data": "Açıq data",
        "open_map": "Xəritədə aç", "official": "Rəsmi", "estimate": "Təxmin",
        "tag_official": "Dövlət Statistika Komitəsinin (DSK) rəsmi rəqəmi",
        "tag_estimate": "CenPo-nun hesablaması; metodologiya Açıq data səhifəsindədir",
        "slogan": "Azərbaycana açıq qapı", "about": "Azərbaycanın açıq data atlası",
        "foot": "CenPo-nun mətnləri və hesablamaları CC BY 4.0 lisenziyası ilə açıqdır; DSK datası CC0 və DSK-nın şərtləri, "
                "sərhədlər CC BY ilədir. Kod açıqdır (MIT).",
        "indicator": "Göstərici", "value": "Qiymət", "place": "Yer", "source": "Mənbə", "of": "{n} vahid arasında",
        "region_word": "İqtisadi rayon", "members": "Tərkibi", "neighbours": "Qonşu şəhər və rayonlar",
        "sources_h": "Mənbələr", "built": "Səhifə {d} tarixində xəritənin datasından yaradılıb.", "home": "CenPo",
        "all_figures": "Bütün göstəricilər", "city": "Şəhər", "district": "Rayon", "cd": "Şəhər, rayon",
        "pop": "Əhali", "pop2019": "Əhali, 2019 siyahıyaalması", "area": "Ərazi", "density": "Sıxlıq", "wage": "Əmək haqqı",
        "avg_wage": "Orta əmək haqqı", "unemp": "İşsizlik", "n_units": "Şəhər və rayon", "people_suffix": " nəfər",
        "wage_year": "Orta aylıq əmək haqqı, {y}",
        "totals": {"income": "Əhalinin gəlirləri", "trade": "Pərakəndə ticarət dövriyyəsi", "investment": "Əsas kapitala investisiyalar"},
        "nmr_scope": " (Naxçıvan MR)", "elev_max": "Ən hündür nöqtə (1′ şəbəkə)", "mountain": "Dağlıq hissə",
        "lede_unit": "Azərbaycanın açıq data atlası: rəsmi statistika, xəritə və mənbələr.", "official_name": None,
        "src_dsk": "Əhali, ərazi, sıxlıq: cədvəl 2.4, {d}", "src_open": " · açıq data", "src_bound": "Rəsmi sərhədlər, {d} (CC BY)",
        "src_relief": "Relyef (təxmin)", "method_link": "Metodologiya, fayllar və sha256", "more": "Ətraflı", "image": "Şəkil",
        "n_of": lambda n: f"{n} vahid", "div_pop": "əhali",
        "pub_dsk": "Azərbaycan Respublikasının Dövlət Statistika Komitəsi",
        "pub_bound": "Azərbaycan Respublikasının Ekologiya və Təbii Sərvətlər Nazirliyi",
        "lang_aria": "Dil", "stop": ".",
    },
    "en": {
        "map": "Map", "units": "Cities and districts", "ranks": "Rankings", "facts": "Facts", "data": "Open data",
        "open_map": "Open on the map", "official": "Official", "estimate": "Estimate",
        "tag_official": "Official figure of the State Statistical Committee (DSK)",
        "tag_estimate": "CenPo calculation; method on the Open data page",
        "slogan": "The open door to Azerbaijan", "about": "Open data atlas of Azerbaijan",
        "foot": "CenPo's texts and calculations are open under CC BY 4.0; DSK data under CC0 and DSK terms, "
                "boundaries under CC BY. The code is open source (MIT).",
        "indicator": "Indicator", "value": "Value", "place": "Rank", "source": "Source", "of": "of {n}",
        "region_word": "Economic region", "members": "Cities and districts", "neighbours": "Neighbouring cities and districts",
        "sources_h": "Sources", "built": "Page generated on {d} from the map's data.", "home": "CenPo",
        "all_figures": "All figures", "city": "City", "district": "District", "cd": "City, district",
        "pop": "Population", "pop2019": "Population, 2019 census", "area": "Area", "density": "Density", "wage": "Wage",
        "avg_wage": "Average wage", "unemp": "Unemployment", "n_units": "Cities and districts", "people_suffix": "",
        "wage_year": "Average monthly wage, {y}",
        "totals": {"income": "Population income", "trade": "Retail trade turnover", "investment": "Fixed-capital investment"},
        "nmr_scope": " (Nakhchivan AR)", "elev_max": "Highest point (1′ grid)", "mountain": "Mountainous share",
        "lede_unit": "Open data atlas of Azerbaijan: official statistics, map and sources.", "official_name": "Official name: {n}.",
        "src_dsk": "Population, area, density: table 2.4, {d}", "src_open": " · open data", "src_bound": "Official boundaries, {d} (CC BY)",
        "src_relief": "Relief (estimate)", "method_link": "Method, files and sha256", "more": "More", "image": "Image",
        "n_of": lambda n: f"{n} unit" if n == 1 else f"{n} units", "div_pop": "population",
        "pub_dsk": "State Statistical Committee of the Republic of Azerbaijan",
        "pub_bound": "Ministry of Ecology and Natural Resources of the Republic of Azerbaijan",
        "lang_aria": "Language", "stop": ".",
    },
    "tr": {
        "map": "Harita", "units": "Şehirler ve rayonlar", "ranks": "Sıralamalar", "facts": "Biliyor muydunuz?", "data": "Açık veri",
        "open_map": "Haritada aç", "official": "Resmî", "estimate": "Tahmin",
        "tag_official": "Devlet İstatistik Komitesi'nin (DSK) resmî rakamı",
        "tag_estimate": "CenPo'nun hesaplaması; yöntem Açık veri sayfasında",
        "slogan": "Azerbaycan'a açık kapı", "about": "Azerbaycan'ın açık veri atlası",
        "foot": "CenPo'nun metinleri ve hesaplamaları CC BY 4.0 lisansıyla açıktır; DSK verisi CC0 ve DSK koşulları, "
                "sınırlar CC BY ile kullanılır. Kod açık kaynaklıdır (MIT).",
        "indicator": "Gösterge", "value": "Değer", "place": "Sıra", "source": "Kaynak", "of": "{n} birim arasında",
        "region_word": "Ekonomik bölge", "members": "Şehirler ve rayonlar", "neighbours": "Komşu şehir ve rayonlar",
        "sources_h": "Kaynaklar", "built": "Sayfa {d} tarihinde haritanın verisinden oluşturuldu.", "home": "CenPo",
        "all_figures": "Tüm göstergeler", "city": "Şehir", "district": "Rayon", "cd": "Şehir, rayon",
        "pop": "Nüfus", "pop2019": "Nüfus, 2019 sayımı", "area": "Yüzölçümü", "density": "Yoğunluk", "wage": "Ücret",
        "avg_wage": "Ortalama ücret", "unemp": "İşsizlik", "n_units": "Şehir ve rayon", "people_suffix": "",
        "wage_year": "Ortalama aylık ücret, {y}",
        "totals": {"income": "Nüfusun gelirleri", "trade": "Perakende ticaret hacmi", "investment": "Sabit sermaye yatırımları"},
        "nmr_scope": " (Naxçıvan Özerk Cumhuriyeti)", "elev_max": "En yüksek nokta (1′ ızgara)", "mountain": "Dağlık alan payı",
        "lede_unit": "Azerbaycan'ın açık veri atlası: resmî istatistikler, harita ve kaynaklar.", "official_name": None,
        "src_dsk": "Nüfus, yüzölçümü, yoğunluk: tablo 2.4, {d}", "src_open": " · açık veri", "src_bound": "Resmî sınırlar, {d} (CC BY)",
        "src_relief": "Rölyef (tahmin)", "method_link": "Yöntem, dosyalar ve sha256", "more": "Ayrıntılar", "image": "Görsel",
        "n_of": lambda n: f"{n} birim", "div_pop": "nüfus",
        "pub_dsk": "Azerbaycan Cumhuriyeti Devlet İstatistik Komitesi",
        "pub_bound": "Azerbaycan Cumhuriyeti Ekoloji ve Doğal Kaynaklar Bakanlığı",
        "lang_aria": "Dil", "stop": ".",
    },
    "zh": {
        "map": "地图", "units": "城市与区", "ranks": "排名", "facts": "你知道吗？", "data": "开放数据",
        "open_map": "在地图上查看", "official": "官方", "estimate": "估算",
        "tag_official": "国家统计委员会（DSK）的官方数据",
        "tag_estimate": "CenPo的计算；方法见开放数据页面",
        "slogan": "通往阿塞拜疆的开放之门", "about": "阿塞拜疆开放数据地图集",
        "foot": "CenPo的文字与计算以CC BY 4.0许可开放；DSK数据适用CC0及DSK条款，边界数据为CC BY。代码开源（MIT）。",
        "indicator": "指标", "value": "数值", "place": "排名", "source": "来源", "of": "共{n}个",
        "region_word": "经济区", "members": "城市与区", "neighbours": "相邻的城市和区",
        "sources_h": "来源", "built": "本页于{d}根据地图数据生成。", "home": "CenPo",
        "all_figures": "全部指标", "city": "城市", "district": "区", "cd": "城市、区",
        "pop": "人口", "pop2019": "人口（2019年普查）", "area": "面积", "density": "密度", "wage": "工资",
        "avg_wage": "平均工资", "unemp": "失业率", "n_units": "城市和区", "people_suffix": "",
        "wage_year": "月均工资，{y}年",
        "totals": {"income": "居民收入", "trade": "零售贸易额", "investment": "固定资产投资"},
        "nmr_scope": "（纳希切万自治共和国）", "elev_max": "最高点（1′网格）", "mountain": "山地比例",
        "lede_unit": "阿塞拜疆开放数据地图集：官方统计、地图与来源。", "official_name": "官方名称：{n}。",
        "src_dsk": "人口、面积、密度：表2.4，{d}", "src_open": " · 开放数据", "src_bound": "官方边界，{d}（CC BY）",
        "src_relief": "地形（估算）", "method_link": "方法、文件与sha256", "more": "详情", "image": "图片",
        "n_of": lambda n: f"{n}个单位", "div_pop": "人口",
        "pub_dsk": "阿塞拜疆共和国国家统计委员会",
        "pub_bound": "阿塞拜疆共和国生态与自然资源部",
        "lang_aria": "语言", "stop": "。",
    },
    "ru": {
        "map": "Карта", "units": "Города и районы", "ranks": "Рейтинги", "facts": "Знаете ли вы?", "data": "Открытые данные",
        "open_map": "Открыть на карте", "official": "Официально", "estimate": "Оценка",
        "tag_official": "Официальные данные Государственного статистического комитета (DSK)",
        "tag_estimate": "Расчёт CenPo; методика — на странице «Открытые данные»",
        "slogan": "Открытая дверь в Азербайджан", "about": "Атлас открытых данных Азербайджана",
        "foot": "Тексты и расчёты CenPo открыты по лицензии CC BY 4.0; данные DSK — CC0 и условия DSK, границы — CC BY. "
                "Код открыт (MIT).",
        "indicator": "Показатель", "value": "Значение", "place": "Место", "source": "Источник", "of": "из {n}",
        "region_word": "Экономический район", "members": "Города и районы", "neighbours": "Соседние города и районы",
        "sources_h": "Источники", "built": "Страница создана {d} из данных карты.", "home": "CenPo",
        "all_figures": "Все показатели", "city": "Город", "district": "Район", "cd": "Город, район",
        "pop": "Население", "pop2019": "Население, перепись 2019\u00a0г.", "area": "Площадь", "density": "Плотность", "wage": "Зарплата",
        "avg_wage": "Средняя зарплата", "unemp": "Безработица", "n_units": "Городов и районов", "people_suffix": "",
        "wage_year": "Средняя месячная зарплата, {y}",
        "totals": {"income": "Доходы населения", "trade": "Оборот розничной торговли", "investment": "Инвестиции в основной капитал"},
        "nmr_scope": " (Нахчыванская АР)", "elev_max": "Наивысшая точка (сетка 1′)", "mountain": "Доля гор",
        "lede_unit": "Атлас открытых данных Азербайджана: официальная статистика, карта и источники.",
        "official_name": "Официальное название: {n}.",
        "src_dsk": "Население, площадь, плотность: таблица 2.4, {d}", "src_open": " · открытые данные",
        "src_bound": "Официальные границы, {d} (CC BY)", "src_relief": "Рельеф (оценка)", "method_link": "Методика, файлы и sha256",
        "more": "Подробнее", "image": "Изображение",
        "n_of": lambda n: f"{n} {ru_plural(n, ('единица', 'единицы', 'единиц'))}", "div_pop": "население",
        "pub_dsk": "Государственный статистический комитет Азербайджанской Республики",
        "pub_bound": "Министерство экологии и природных ресурсов Азербайджанской Республики",
        "lang_aria": "Язык", "stop": ".",
    },
}

# Brand fonts come from our own origin (pipeline/fonts.py): a Google Fonts stylesheet blocks the first paint, and where
# Google is slow or blocked the page stayed blank. Chinese adds Noto Sans SC from Google without blocking (media=print
# until it loads); PingFang SC or Microsoft YaHei shows meanwhile.
FONT_LINKS = ('<link rel="preload" href="/fonts/montserrat-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin>\n'
              '<link rel="stylesheet" href="/fonts/fonts.css">')
ZH_FONT = "https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700&display=swap"


def tag(kind, lang):
    t = T[lang]
    return f'<span class="tag tag-{kind}" title="{esc(t["tag_" + kind])}">{t[kind]}</span>'


GLOBE = ('<svg class="ic" viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><g fill="none" stroke="currentColor" '
         'stroke-width="1.6"><circle cx="12" cy="12" r="9.2"/><path d="M2.8 12h18.4M12 2.8c2.6 2.6 3.9 5.7 3.9 9.2s-1.3 6.6-3.9 '
         '9.2M12 2.8C9.4 5.4 8.1 8.5 8.1 12s1.3 6.6 3.9 9.2"/></g></svg>')
CHEV = ('<svg class="chev" viewBox="0 0 10 6" width="10" height="6" aria-hidden="true"><path d="M1 1l4 4 4-4" fill="none" '
        'stroke="currentColor" stroke-width="1.6"/></svg>')


def lang_links(lang, alts):
    """Language menu: the current language with a globe; a click lists every language, each linking to this page."""
    items = "".join(
        f'<li><a href="{alts[l]}" hreflang="{HREFLANG[l]}" lang="{HREFLANG[l]}"' + (' aria-current="true"' if l == lang else "")
        + f">{esc(LANG_NAME[l])}</a></li>" for l in LANGS)
    return (f'<details class="langmenu"><summary aria-label="{esc(T[lang]["lang_aria"])}: {esc(LANG_NAME[lang])}">{GLOBE}'
            f'<span>{esc(LANG_NAME[lang])}</span>{CHEV}</summary><ul>{items}</ul></details>')


NAV_SHORT = {"layers": {"az": "Sənaye, təhsil", "en": "Industry, education", "tr": "Sanayi, eğitim", "zh": "产业与教育", "ru": "Промышленность, вузы"},
             "laws": {"az": "Qanunlar", "en": "Laws", "tr": "Yasalar", "zh": "法律", "ru": "Законы"}}


def nav(lang, alts):
    t, p = T[lang], PATHS[lang]
    return f"""<header class="top"><div class="wrap">
  <a class="brand" href="{map_href(lang)}" aria-label="CenPo: {esc(t['map'])}"><img src="/img/cenpo-lockup-dark.svg" alt="CenPo" width="112" height="28"><span class="brand-sep" aria-hidden="true"></span><span class="brand-text">{esc(NAME[lang])}</span></a>
  <nav aria-label="CenPo">
    <a href="{map_href(lang)}">{t['map']}</a><a href="{p['index']}">{t['units']}</a><a href="{p['maps']}">{MAPT[lang]['nav']}</a><a href="{p['quakes']}">{QT[lang]['nav']}</a><a href="{p['layers']}">{NAV_SHORT['layers'][lang]}</a><a href="{p['stats']}">{STATS_NAV[lang]}</a><a href="{p['facts']}">{t['facts']}</a><a href="{p['data']}">{t['data']}</a>
    {lang_links(lang, alts)}
  </nav></div></header>"""


def page(lang, alts, title, description, body, *, og_image=None, jsonld=None, crumbs=None, og_size=(1200, 630)):
    t = T[lang]
    path = alts[lang]
    url = SITE + path
    og = og_image or f"{SITE}/img/og-image.jpg"
    crumbs_html = ""
    if crumbs:
        items = [f'<a href="{esc(h)}">{esc(n)}</a>' if h else f'<span aria-current="page">{esc(n)}</span>' for n, h in crumbs]
        crumbs_html = f'<nav class="crumbs" aria-label="breadcrumb">{" › ".join(items)}</nav>'
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    ld += f'<script type="application/ld+json">{json.dumps(ORG_LD, ensure_ascii=False)}</script>'
    alt_links = "\n".join(f'<link rel="alternate" hreflang="{HREFLANG[l]}" href="{SITE + alts[l]}">' for l in LANGS)
    fonts = FONT_LINKS + (f'\n<link rel="stylesheet" href="{ZH_FONT}" media="print" onload="this.media=\'all\'">'
                          f'<noscript><link rel="stylesheet" href="{ZH_FONT}"></noscript>' if lang == "zh" else "")
    return f"""<!doctype html>
<html lang="{HREFLANG[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{url}">
{alt_links}
<link rel="alternate" hreflang="x-default" href="{SITE + alts[X_DEFAULT]}">
<meta name="theme-color" content="#010928">
<link rel="icon" type="image/svg+xml" href="/img/cenpo-favicon.svg">
<meta property="og:type" content="website">
<meta property="og:site_name" content="CenPo · Center of Power">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{LOCALE[lang]}">
{"".join(f'<meta property="og:locale:alternate" content="{LOCALE[l]}">' for l in LANGS if l != lang)}
<meta property="og:image" content="{og}">
<meta property="og:image:width" content="{og_size[0]}">
<meta property="og:image:height" content="{og_size[1]}">
<meta name="twitter:card" content="summary_large_image">
{fonts}
<link rel="stylesheet" href="/assets/pages.css">
{ld}
</head>
<body>
{nav(lang, alts)}
<main class="wrap">
{crumbs_html}
{body}
</main>
<footer class="foot"><div class="wrap">
  <p><strong>CenPo</strong> · {esc(NAME[lang])} · {esc(t['about'])} · {esc(t['slogan'])}</p>
  <p>{esc(t['foot'])} <a href="https://github.com/CENPO-CenterOfPower/cenpo">GitHub</a> · <a href="{PATHS[lang]['data']}">{t['data']}</a> · <a href="{PATHS[lang]['invest']}">{INVT[lang]['nav']}</a> · <a href="{PATHS[lang]['taxpayers']}">{TAXT[lang]['nav']}</a> · <a href="{PATHS[lang]['layers']}">{LAYT[lang]['nav']}</a> · <a href="{PATHS[lang]['laws']}">{LAWT[lang]['nav']}</a> · <a href="{PATHS[lang]['ai']}">{AIT[lang]['nav']}</a></p>
  {official_footer(lang)}
  <p class="contact"><a href="mailto:info@cenpo.com">info@cenpo.com</a> · <a href="tel:+994502426462">+994 50 242 64 62</a> · <a href="https://t.me/centerofpowerbot" rel="noopener">Telegram</a></p>
  <p class="dim">{esc(t['built'].format(d=date_l(BUILT, lang)))}</p>
</div></footer>
<script src="/assets/pages.js" defer></script>
</body>
</html>
"""


def write(alts, lang, text):
    if lang == "zh":
        text = zh_space(text)
    path = alts[lang]
    f = WEB / path.strip("/") / "index.html"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")
    PAGES.append(path)
    ALTS[path] = alts


PAGES: list[str] = []
ALTS: dict[str, dict] = {}
CARDS: list[dict] = []


def og_path(kind, slug, lang):
    return f"/og/{lang}/{kind}-{slug}.jpg"


def stat_cards(cards):
    return "".join(f'<div class="card"><div class="l">{esc(a)}</div><div class="v">{b}</div><div class="d">{esc(c)}</div></div>'
                   for a, b, c in cards)


# --------------------------------------------------------------------------------------------------------------------
# unit pages

NOTES = {
    "Əhali rəqəmi DSK-nın bu rayona aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər.": {
        "en": "The population figure is the population DSK attributes to this district; the number of people actually living "
              "here may differ.",
        "tr": "Nüfus rakamı, DSK'nın bu rayona atfettiği nüfustur; burada fiilen yaşayanların sayısı farklı olabilir.",
        "zh": "人口数字是DSK归属于该区的人口；实际居住人数可能不同。",
        "ru": "Численность населения — это население, которое DSK относит к этому району; число фактически проживающих здесь "
              "может отличаться."},
    "Ağdərə rayonu 2023-cü ildə bərpa olunub, 2019-cu il rəqəmləri köhnə sərhədlərlədir. Dəyişiklik Ağdam, Ağdərə, "
    "Kəlbəcər və Tərtər üçün birlikdə hesablanır.": {
        "en": "Aghdara District was re-established in 2023; the 2019 figures use the old boundaries. The change is computed "
              "for Aghdam, Aghdara, Kalbajar and Tartar together.",
        "tr": "Ağdərə rayonu 2023'te yeniden kuruldu; 2019 rakamları eski sınırlara göredir. Değişim Ağdam, Ağdərə, Kəlbəcər "
              "ve Tərtər için birlikte hesaplanır.",
        "zh": "Aghdara 区于2023年恢复设立；2019年的数字按旧边界统计。人口变化按Aghdam、Aghdara、Kalbajar和Tartar四个区合并计算。",
        "ru": "Агдеринский район восстановлен в 2023 году; данные 2019 года приведены в старых границах. Изменение рассчитывается "
              "для Агдамского, Агдеринского, Кельбаджарского и Тертерского районов вместе."},
    "Əhali rəqəmləri DSK-nın bu rayonlara aid etdiyi əhalidir; burada faktiki yaşayanların sayı fərqli ola bilər.": {
        "en": "Population figures are those DSK attributes to these districts; the number of people actually living here may differ.",
        "tr": "Nüfus rakamları, DSK'nın bu rayonlara atfettiği nüfustur; burada fiilen yaşayanların sayısı farklı olabilir.",
        "zh": "人口数字是DSK归属于这些区的人口；实际居住人数可能不同。",
        "ru": "Численность населения — это население, которое DSK относит к этим районам; число фактически проживающих здесь "
              "может отличаться."},
}


def note_text(n, lang):
    return n if lang == "az" else NOTES.get(n, {}).get(lang, n)


def rank_cell(key, code, lang):
    rk = RANKS[key][0].get(code)
    if not rk:
        return "–"
    return (f'<a href="{PATHS[lang]["rank"].format(IND_BY[key]["slug"][lang])}">{ordinal(rk[0], lang)}</a> '
            f'<span class="dim">{T[lang]["of"].format(n=rk[1])}</span>')


def figures_table(o, lang, code=None):
    """Indicator rows for a unit (code given: with ranks) or a region."""
    t = T[lang]
    ec = o.get("econ") or {}
    rows = []
    lab = lambda k: IND_BY[k]["label"][lang]  # noqa: E731

    def row(label, value, kind, src, rank_key=None):
        rows.append((label, value, rank_cell(rank_key, code, lang) if (rank_key and code) else "", tag(kind, lang), src))

    dsk = "DSK"
    row(t["pop"], f"{num(o.get('population'), lang)}{t['people_suffix']}", "official", f"{dsk}, {date_l(DSK_DATE, lang)}", "population")
    if o.get("population_2019") is not None:
        row(t["pop2019"], num(o["population_2019"], lang), "official", f"{dsk}, 2019", None)
    row(t["area"], f"{num(o.get('area_km2'), lang)}{NBSP}{km2(lang)}", "official", dsk, None)
    row(lab("density"), IND_BY["density"]["fmt"](o.get("density"), lang) if o.get("density") else "–", "official", dsk, "density")
    row(lab("change"), pct(o.get("change"), lang, 1, signed=True), "official", dsk, "change")
    if ec:
        row(lab("wage"), azn(ec.get("wage"), lang), "official", "DSK, DT_AB_080", "wage")
        if ec.get("wage_first") is not None and ec.get("wage_first_year") and ec["wage_first_year"] < (ec.get("year") or 0):
            row(t["wage_year"].format(y=ec["wage_first_year"]), azn(ec["wage_first"], lang), "official", "DSK, DT_AB_080", None)
        row(lab("unemployment"), rate(ec.get("unemployment"), lang), "official", "DSK, DT_AB_076", "unemployment")
        cp = PRICES["units"].get(code) if code else None
        if cp:
            row(CPI_L[lang].format(y=PRICES["years"][0]), pct((cp[0] - 100) / 100, lang, 1, signed=True), "official", CPI_SRC[lang], None)
        ms = MSME["units"].get(code) if code else None
        if ms:
            y = MSME["years"][0]
            row(MSME_L[lang][0].format(y=y), num(ms[0], lang), "official", MSME_SRC[lang], None)
            row(MSME_L[lang][1].format(y=y), num(MSME["per_1000"][code], lang, 1) if code in MSME["per_1000"] else "–", "estimate", "CenPo", None)
        bk = BANK["units"].get(code) if code else None
        if bk:
            bl = BANK_L[lang]
            row(bl[0], big_azn(bk[0] * 1000, lang) if bk[0] is not None else "–", "official", BANK_SRC[lang], None)
            row(bl[1], big_azn(bk[3] * 1000, lang) if bk[3] is not None else "–", "official", BANK_SRC[lang], None)
            row(bl[2], rate(bk[1], lang), "official", BANK_SRC[lang], None)
            row(bl[3], f"{num(bk[5], lang)} / {num(bk[6], lang)}", "official", BANK_SRC[lang], None)
        for key, tid in (("income", "DT_BA_362"), ("trade", "DT_BG_025"), ("investment", "DT_BE_039–118")):
            if key not in ec:
                continue
            scope = t["nmr_scope"] if ec.get("scope") == "nmr" else ""
            yr = f"{ec.get('year')}年" if lang == "zh" else str(ec.get("year"))
            row(f"{t['totals'][key]}，{yr}{scope}" if lang == "zh" else f"{t['totals'][key]}, {yr}{scope}",
                big_azn(ec[key] * 1000 if ec.get(key) is not None else None, lang), "official", f"DSK, {tid}", None)
            k = key + "_pc"
            row(lab(k), azn(ec.get(k), lang) if ec.get(k) is not None else "–", "estimate", "CenPo", k)
    rel = o.get("relief")
    if rel:
        row(lab("elev_mean"), f"{num(rel['elev_mean'], lang)}{NBSP}{mtr(lang)}", "estimate", "NASA/GEBCO", "elev_mean")
        row(t["elev_max"], f"{num(rel['elev_max'], lang)}{NBSP}{mtr(lang)}", "estimate", "NASA/GEBCO", None)
        row(t["mountain"], pct(rel.get("mountain_share"), lang, 0), "estimate", "NASA/GEBCO", None)
    head = f"<tr><th>{t['indicator']}</th><th class='n'>{t['value']}</th>" + (f"<th class='n'>{t['place']}</th>" if code else "") \
        + f"<th>{t['source']}</th></tr>"
    body = "".join(f"<tr><td>{esc(a)}</td><td class='n'>{b}</td>" + (f"<td class='n'>{c}</td>" if code else "")
                   + f"<td>{d} <span class='dim'>{esc(s)}</span></td></tr>" for a, b, c, d, s in rows)
    return f'<div class="tbl"><table class="figs"><thead>{head}</thead><tbody>{body}</tbody></table></div>'


def unit_story(u, lang):
    s = BY_FIPS[u["region"]]
    ec = u.get("econ") or {}
    ne = NAT.get("econ") or {}
    pr = RANKS["population"][0][u["code"]][0]
    ch = u.get("change")
    rel = u.get("relief")
    dens = IND_BY["density"]["fmt"](u["density"], lang).replace(NBSP + "/" + km2(lang), "")
    up, down = (ch is not None and ch > 0.0005), (ch is not None and ch < -0.0005)
    name = ufull(u, lang)
    baku = u["region"] == BAKU_FIPS
    p = []
    if lang == "az":
        p.append(f"{name} Bakı iqtisadi rayonunu təşkil edir." if baku else f"{name} {region_az(s)}na daxildir.")
        p.append(f"{DSK_DATE} vəziyyətinə əhalisi {num(u['population'], lang)} nəfərdir; bu, ölkənin {NU} şəhər və rayonu "
                 f"arasında {ordinal(pr, lang)} göstəricidir. Ərazisi {num(u['area_km2'], lang)} km², sıxlığı km²-ə {dens} nəfərdir.")
        if ch is not None:
            p.append("2019-cu il siyahıyaalmasından bəri əhali " + (f"{pct(abs(ch), lang)} artıb." if up
                     else f"{pct(abs(ch), lang)} azalıb." if down else "demək olar ki dəyişməyib."))
        if ec.get("wage") is not None:
            x = f"{year_az(EY)} ildə orta aylıq nominal əmək haqqı {azn(ec['wage'], lang)} olub (ölkə üzrə {azn(ne.get('wage'), lang)})"
            if ec.get("unemployment") is not None:
                x += f", işsizlik səviyyəsi {rate(ec['unemployment'], lang)} (ölkə üzrə {rate(ne.get('unemployment'), lang)})"
            p.append(x + ".")
        if ec.get("scope") == "nmr":
            p.append("İqtisadi göstəricilər Naxçıvan Muxtar Respublikası üzrə ümumidir: DSK onları şəhər və rayonlar üzrə ayrıca vermir.")
        if ec.get("income_pc") is not None:
            p.append(f"CenPo-nun hesablamasına görə (DSK-nın cəmi ÷ əhali) adambaşına gəlir ayda {azn(ec['income_pc'], lang)}, "
                     f"pərakəndə ticarət ildə {azn(ec.get('trade_pc'), lang)}, əsas kapitala investisiya ildə "
                     f"{azn(ec.get('investment_pc'), lang)} təşkil edir.")
        elif ec and not ec.get("pc", True):
            p.append("Burada adambaşına rəqəm hesablanmır: DSK-nın əhali rəqəmi bu rayona aid edilən əhalidir və faktiki "
                     "yaşayanların sayından çox fərqlənə bilər.")
        if rel:
            p.append(f"Ərazinin orta hündürlüyü {num(rel['elev_mean'], lang)} m, ən hündür nöqtəsi {num(rel['elev_max'], lang)} m-dir "
                     f"(1′ şəbəkə üzrə təxmin); ərazinin {pct(rel.get('mountain_share'), lang, 0)}-i dağlıqdır.")
    elif lang == "en":
        p.append(f"{name} forms the Baku economic region on its own." if baku else f"{name} is part of the {region_en(s)} of Azerbaijan.")
        p.append(f"On {date_l(DSK_DATE, lang)} it had {num(u['population'], lang)} inhabitants, the {ordinal(pr, lang)} largest "
                 f"population of Azerbaijan's {NU} cities and districts. It covers {num(u['area_km2'], lang)} km², {dens} people per km².")
        if ch is not None:
            p.append("Since the 2019 census its population has " + (f"grown by {pct(abs(ch), lang)}." if up
                     else f"fallen by {pct(abs(ch), lang)}." if down else "barely changed."))
        if ec.get("wage") is not None:
            x = f"In {EY} the average monthly nominal wage was {azn(ec['wage'], lang)} (national: {azn(ne.get('wage'), lang)})"
            if ec.get("unemployment") is not None:
                x += f" and unemployment was {rate(ec['unemployment'], lang)} (national: {rate(ne.get('unemployment'), lang)})"
            p.append(x + ".")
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
        if rel:
            p.append(f"Mean elevation is {num(rel['elev_mean'], lang)} m and the highest point {num(rel['elev_max'], lang)} m "
                     f"(estimated on a 1′ grid); {pct(rel.get('mountain_share'), lang, 0)} of the land is mountainous.")
    elif lang == "tr":
        p.append(f"{name} tek başına Bakı ekonomik bölgesini oluşturur." if baku
                 else f"{name}, Azerbaycan'ın {s['name']} ekonomik bölgesinde yer alır.")
        p.append(f"{date_l(DSK_DATE, lang)} itibarıyla nüfusu {num(u['population'], lang)} kişidir; bu rakamla ülkenin {NU} şehir ve "
                 f"rayonu arasında {ordinal(pr, lang)} sıradadır. Yüzölçümü {num(u['area_km2'], lang)} km², nüfus yoğunluğu "
                 f"kilometrekare başına {dens} kişidir.")
        if ch is not None:
            p.append("2019 nüfus sayımından bu yana nüfus " + (f"{pct(abs(ch), lang)} arttı." if up
                     else f"{pct(abs(ch), lang)} azaldı." if down else "neredeyse hiç değişmedi."))
        if ec.get("wage") is not None:
            x = f"{EY} yılında ortalama aylık nominal ücret: {azn(ec['wage'], lang)} (ülke geneli: {azn(ne.get('wage'), lang)})"
            if ec.get("unemployment") is not None:
                x += f"; işsizlik oranı: {rate(ec['unemployment'], lang)} (ülke geneli: {rate(ne.get('unemployment'), lang)})"
            p.append(x + ".")
        if ec.get("scope") == "nmr":
            p.append("Ekonomik göstergeler Naxçıvan Özerk Cumhuriyeti geneline aittir: DSK bunları şehir ve rayonlara göre ayrıca "
                     "yayımlamaz.")
        if ec.get("income_pc") is not None:
            p.append(f"CenPo'nun hesaplamasına göre (DSK toplamı ÷ nüfus) kişi başına gelir aylık {azn(ec['income_pc'], lang)}, "
                     f"perakende ticaret yıllık {azn(ec.get('trade_pc'), lang)}, sabit sermaye yatırımı yıllık "
                     f"{azn(ec.get('investment_pc'), lang)}.")
        elif ec and not ec.get("pc", True):
            p.append("Burada kişi başına rakam hesaplanmaz: DSK'nın nüfus rakamı bu rayona atfedilen nüfustur ve fiilen "
                     "yaşayanların sayısından çok farklı olabilir.")
        if rel:
            p.append(f"Ortalama rakım {num(rel['elev_mean'], lang)} m, en yüksek nokta {num(rel['elev_max'], lang)} m "
                     f"(1′ ızgarada tahmin); dağlık alanların payı {pct(rel.get('mountain_share'), lang, 0)}.")
    elif lang == "ru":
        p.append(f"{name} образует Бакинский экономический район." if baku
                 else f"{name} входит в {rfull(s, lang)} Азербайджана.")
        p.append(f"На {date_l(DSK_DATE, lang)} население составляло {num(u['population'], lang)} "
                 f"{ru_plural(u['population'], RU_PEOPLE)} — {ordinal(pr, lang)} место среди {NU} городов и районов страны. "
                 f"Площадь — {num(u['area_km2'], lang)} км², плотность — {dens} чел./км².")
        if ch is not None:
            p.append("С переписи 2019 года население " + (f"выросло на {pct(abs(ch), lang)}." if up
                     else f"сократилось на {pct(abs(ch), lang)}." if down else "почти не изменилось."))
        if ec.get("wage") is not None:
            x = f"В {EY} году средняя месячная номинальная зарплата составила {azn(ec['wage'], lang)} (по стране — {azn(ne.get('wage'), lang)})"
            if ec.get("unemployment") is not None:
                x += f", уровень безработицы — {rate(ec['unemployment'], lang)} (по стране — {rate(ne.get('unemployment'), lang)})"
            p.append(x + ".")
        if ec.get("scope") == "nmr":
            p.append("Экономические показатели приведены в целом по Нахчыванской Автономной Республике: DSK не публикует их "
                     "отдельно по городам и районам.")
        if ec.get("income_pc") is not None:
            p.append(f"По расчёту CenPo (итог DSK ÷ население) доход на душу населения составляет {azn(ec['income_pc'], lang)} в месяц, "
                     f"розничная торговля — {azn(ec.get('trade_pc'), lang)} в год, инвестиции в основной капитал — "
                     f"{azn(ec.get('investment_pc'), lang)} в год.")
        elif ec and not ec.get("pc", True):
            p.append("Показатели на душу населения здесь не рассчитываются: численность населения по DSK — это население, "
                     "отнесённое к району, и она может сильно отличаться от числа фактически проживающих.")
        if rel:
            p.append(f"Средняя высота — {num(rel['elev_mean'], lang)} м, наивысшая точка — {num(rel['elev_max'], lang)} м "
                     f"(оценка по сетке 1′); горы занимают {pct(rel.get('mountain_share'), lang, 0)} территории.")
    else:  # zh
        p.append(f"{name}单独构成巴库经济区。" if baku else f"{name}隶属于阿塞拜疆的{rfull(s, lang)}。")
        p.append(f"截至{date_l(DSK_DATE, lang)}，人口为{num(u['population'], lang)}人，在全国{NU}个城市和区中排名{ordinal(pr, lang)}。"
                 f"面积为{num(u['area_km2'], lang)}平方公里，人口密度为每平方公里{dens}人。")
        if ch is not None:
            p.append("自2019年人口普查以来，人口" + (f"增长了{pct(abs(ch), lang)}。" if up
                     else f"减少了{pct(abs(ch), lang)}。" if down else "几乎没有变化。"))
        if ec.get("wage") is not None:
            x = f"{EY}年月均名义工资为{azn(ec['wage'], lang)}（全国：{azn(ne.get('wage'), lang)}）"
            if ec.get("unemployment") is not None:
                x += f"，失业率为{rate(ec['unemployment'], lang)}（全国：{rate(ne.get('unemployment'), lang)}）"
            p.append(x + "。")
        if ec.get("scope") == "nmr":
            p.append("经济指标为纳希切万自治共和国的总数：DSK未按城市和区单独公布这些数据。")
        if ec.get("income_pc") is not None:
            p.append(f"按CenPo的计算（DSK总数 ÷ 人口），人均收入为每月{azn(ec['income_pc'], lang)}，人均零售额为每年"
                     f"{azn(ec.get('trade_pc'), lang)}，人均固定资产投资为每年{azn(ec.get('investment_pc'), lang)}。")
        elif ec and not ec.get("pc", True):
            p.append("此处不计算人均数字：DSK的人口数是归属于该区的人口，可能与实际居民人数相差很大。")
        if rel:
            p.append(f"平均海拔{num(rel['elev_mean'], lang)}米，最高点{num(rel['elev_max'], lang)}米（按1′网格估算）；"
                     f"山地占{pct(rel.get('mountain_share'), lang, 0)}。")
    return "".join(f"<p>{esc(x)}</p>" for x in p)


def map_frag_unit(u):
    return f"unit={u['code']}" if u["kind"] != "şəhər" else f"city={u['code']}"


def sources_block(lang):
    t = T[lang]
    dsk = SOURCES.get("dsk", {})
    items = [
        (t["pub_dsk"], dsk.get("homepage", "https://www.stat.gov.az/"), t["src_dsk"].format(d=date_l(DSK_DATE, lang))),
        (t["pub_dsk"] + t["src_open"], "https://opendata.az/", "DT_AB_080, DT_AB_076, DT_BA_362, DT_BG_025, DT_BE_039–118 (CC0)"),
        (t["pub_bound"] if BOUND.get("official") else BOUND.get("publisher", ""), "https://opendata.az/",
         t["src_bound"].format(d=date_l(BOUND.get("date", ""), lang))),
        ("NASA Visible Earth (GEBCO_08), NOAA ETOPO1", "https://visibleearth.nasa.gov/", t["src_relief"]),
    ]
    li = "".join(f'<li><a href="{esc(h)}">{esc(n)}</a> · {esc(d)}</li>' for n, h, d in items if n)
    more = f'<a href="{PATHS[lang]["data"]}">{t["method_link"]}</a>'
    return f'<section><h2>{t["sources_h"]}</h2><ul class="src">{li}</ul><p>{more}</p></section>'


def unit_title_desc(u, lang):
    name = ufull(u, lang)
    ec = u.get("econ") or {}
    w, un = ec.get("wage"), ec.get("unemployment")
    if lang == "az":
        return (f"{name}: əhali, əmək haqqı, statistika · CenPo",
                f"{name}: {num(u['population'], lang)} nəfər ({DSK_DATE}), {num(u['area_km2'], lang)} km²"
                + (f", orta əmək haqqı {azn(w, lang)} ({EY})" if w else "")
                + (f", işsizlik {rate(un, lang)}" if un is not None else "") + ". DSK-nın rəsmi rəqəmləri, xəritə və mənbələr.")
    if lang == "en":
        return (f"{name}, Azerbaijan: population, wages, statistics · CenPo",
                f"{name}, Azerbaijan: population {num(u['population'], lang)} ({date_l(DSK_DATE, lang)}), area {num(u['area_km2'], lang)} km²"
                + (f", average wage {azn(w, lang)} ({EY})" if w else "")
                + (f", unemployment {rate(un, lang)}" if un is not None else "") + ". Official DSK figures, map and sources.")
    if lang == "tr":
        return (f"{name}, Azerbaycan: nüfus, ücretler, istatistikler · CenPo",
                f"{name}, Azerbaycan: nüfus {num(u['population'], lang)} ({date_l(DSK_DATE, lang)}), yüzölçümü {num(u['area_km2'], lang)} km²"
                + (f", ortalama ücret {azn(w, lang)} ({EY})" if w else "")
                + (f", işsizlik {rate(un, lang)}" if un is not None else "") + ". DSK'nın resmî rakamları, harita ve kaynaklar.")
    if lang == "ru":
        return (f"{name}, Азербайджан: население, зарплаты, статистика · CenPo",
                f"{name}, Азербайджан: население {num(u['population'], lang)} ({date_l(DSK_DATE, lang)}), площадь {num(u['area_km2'], lang)} км²"
                + (f", средняя зарплата {azn(w, lang)} ({EY})" if w else "")
                + (f", безработица {rate(un, lang)}" if un is not None else "") + ". Официальные данные DSK, карта и источники.")
    return (f"{name}（阿塞拜疆）：人口、工资与统计 · CenPo",
            f"{name}（阿塞拜疆）：人口{num(u['population'], lang)}（{date_l(DSK_DATE, lang)}），面积{num(u['area_km2'], lang)}平方公里"
            + (f"，平均工资{azn(w, lang)}（{EY}年）" if w else "")
            + (f"，失业率{rate(un, lang)}" if un is not None else "") + "。DSK官方数据、地图与来源。")


def unit_page(u, lang):
    t = T[lang]
    code = u["code"]
    s = BY_FIPS[u["region"]]
    alts = {l: unit_path(code, l) for l in LANGS}
    name = ufull(u, lang)
    region_name = rfull(s, lang)
    ec = u.get("econ") or {}
    title, desc = unit_title_desc(u, lang)
    members = s.get("units") or []
    nb = "".join(f'<li><a href="{unit_path(c, lang)}">{esc(uname(BY_CODE[c], lang))}</a></li>' for c in neighbours_of(code))
    region_link = region_path(u["region"], lang)
    notes = "".join(f'<p class="note">{esc(note_text(n, lang))}</p>' for n in (u.get("notes") or []))
    kicker = t["city"] if u["kind"] == "şəhər" else t["district"]
    og = og_path("u", UNIT_SLUG[lang][code], lang)
    dd = date_l(DSK_DATE, lang)
    cards = [(t["pop"], num(u["population"], lang), dd),
             (t["density"], IND_BY["density"]["fmt"](u["density"], lang) if u.get("density") else "–", "DSK")]
    if ec.get("wage") is not None:
        cards.append((t["avg_wage"], azn_card(ec["wage"], lang), f"{EY} · DSK"))
    if ec.get("unemployment") is not None:
        cards.append((t["unemp"], rate(ec["unemployment"], lang), f"{EY} · DSK"))
    official = (" " + t["official_name"].format(n=az_full(u))) if t["official_name"] else ""
    body = f"""
<article class="place">
  <header class="hero">
    <p class="kicker">{kicker} · <a href="{region_link}">{esc(region_name)}</a></p>
    <h1>{esc(name)}</h1>
    <p class="lede">{esc(t['lede_unit'] + official)}</p>
    <p><a class="btn" href="{map_href(lang, map_frag_unit(u))}">{t['open_map']} →</a>{unit_map_link(u, lang)}</p>
  </header>
  <div class="grid2">
    <figure class="hexmap"><img src="/assets/az-hex.svg" alt="" width="{MAP_W}" height="{MAP_H}" loading="lazy">{map_svg([code], members, name)}
      <figcaption>{esc(name)} · {esc(region_name)}</figcaption></figure>
    <div class="cards">{stat_cards(cards)}</div>
  </div>
  <section class="story">{unit_story(u, lang)}{notes}</section>
  <section><h2>{t['all_figures']}</h2>{figures_table(u, lang, code)}
    <p class="dim">{tag('official', lang)} {esc(t['tag_official'])}{t['stop']} {tag('estimate', lang)} {esc(t['tag_estimate'])}{t['stop']}</p></section>
  {geo_unit_block(u, lang)}
  {f'<section><h2>{t["neighbours"]}</h2><ul class="chips">{nb}</ul></section>' if nb else ''}
  {sources_block(lang)}
</article>"""
    if u["region"] == BAKU_FIPS:
        crumbs = [(t["home"], map_href(lang)), (t["units"], PATHS[lang]["index"]), (name, None)]
    else:
        crumbs = [(t["home"], map_href(lang)), (t["units"], PATHS[lang]["index"]), (region_name, region_link), (name, None)]
    lat, lon = (u.get("center_ll") or [None, None])[1], (u.get("center_ll") or [None, None])[0]
    path = alts[lang]
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": SITE + path, "url": SITE + path, "name": title, "inLanguage": HREFLANG[lang],
         "description": desc, "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "CenPo", "url": SITE + "/"},
         "about": {"@id": SITE + path + "#place"}, "license": "https://creativecommons.org/licenses/by/4.0/",
         "dateModified": "-".join(reversed(BUILT.split("."))) if BUILT else None},
        {"@type": "City" if u["kind"] == "şəhər" else "AdministrativeArea", "@id": SITE + path + "#place", "name": name,
         "alternateName": sorted({az_full(u), en_full(u), u["name"], ufull(u, lang)} - {name}),
         "containedInPlace": {"@type": "AdministrativeArea", "name": region_name,
                              "containedInPlace": {"@type": "Country", "name": "Azerbaijan"}},
         **({"geo": {"@type": "GeoCoordinates", "latitude": lat, "longitude": lon}} if lat else {}),
         "additionalProperty": [
             {"@type": "PropertyValue", "name": t["pop"], "value": u["population"], "description": f"DSK, {DSK_DATE}"},
             {"@type": "PropertyValue", "name": t["area"], "value": u["area_km2"], "unitText": "km²"},
         ] + ([{"@type": "PropertyValue", "name": IND_BY["wage"]["label"][lang], "value": ec["wage"], "unitText": "AZN",
                "description": "DSK open data DT_AB_080"}] if ec.get("wage") is not None else [])},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n, **({"item": SITE + h} if h else {})}
            for i, (n, h) in enumerate(crumbs)]},
    ]}
    write(alts, lang, page(lang, alts, title, desc, body, og_image=SITE + og, jsonld=jsonld, crumbs=crumbs))
    CARDS.append({"out": og.lstrip("/"), "lang": lang, "kicker": f"{kicker} · {region_name}", "title": name,
                  "stats": [{"l": a, "v": b, "d": c} for a, b, c in cards],
                  "svg": map_svg([code], members, name), "tag": t["about"]})


# --------------------------------------------------------------------------------------------------------------------
# region pages

def region_texts(s, lang, members, share):
    ec = s.get("econ") or {}
    name = region_heading(s, lang)
    n, pop, area = len(members), num(s["population"], lang), num(s["area_km2"], lang)
    w, un = ec.get("wage"), ec.get("unemployment")
    if lang == "az":
        title = f"{name}: əhali, şəhər və rayonlar, statistika · CenPo"
        desc = (f"{name}: {n} şəhər və rayon, {pop} nəfər ({DSK_DATE}), {area} km²"
                + (f", orta əmək haqqı {azn(w, lang)} ({EY})" if w else "") + ".")
        story = [f"{name} 07.07.2021 tarixli Prezident Fərmanı ilə müəyyən edilmiş 14 iqtisadi rayondan biridir və {n} şəhər və rayonu birləşdirir.",
                 f"{DSK_DATE} vəziyyətinə əhalisi {pop} nəfərdir, bu ölkə əhalisinin {pct(share, lang)}-i deməkdir. Ərazisi {area} km²-dir."]
        if w is not None:
            story.append(f"{year_az(EY)} ildə orta aylıq nominal əmək haqqı {azn(w, lang)}"
                         + (f", işsizlik səviyyəsi {rate(un, lang)}" if un is not None else "") + " olub.")
    elif lang == "en":
        title = f"{name}, Azerbaijan: population, cities and districts · CenPo"
        desc = (f"{name}, Azerbaijan: {n} cities and districts, population {pop} ({date_l(DSK_DATE, lang)}), {area} km²"
                + (f", average wage {azn(w, lang)} ({EY})" if w else "") + ".")
        story = [f"The {region_en(s)} is one of Azerbaijan's 14 economic regions set by the presidential decree of 7 July 2021; "
                 f"it groups {n} cities and districts.",
                 f"On {date_l(DSK_DATE, lang)} it had {pop} inhabitants, {pct(share, lang)} of the country, on {area} km²."]
        if w is not None:
            story.append(f"In {EY} the average monthly nominal wage was {azn(w, lang)}"
                         + (f" and unemployment {rate(un, lang)}" if un is not None else "") + ".")
    elif lang == "tr":
        title = f"{name}, Azerbaycan: nüfus, şehirler ve rayonlar · CenPo"
        desc = (f"{name}, Azerbaycan: {n} şehir ve rayon, nüfus {pop} ({date_l(DSK_DATE, lang)}), {area} km²"
                + (f", ortalama ücret {azn(w, lang)} ({EY})" if w else "") + ".")
        story = [f"{name}, 7 Temmuz 2021 tarihli Cumhurbaşkanlığı Kararnamesi ile belirlenen 14 ekonomik bölgeden biridir ve "
                 f"{n} şehir ve rayonu kapsar.",
                 f"{date_l(DSK_DATE, lang)} itibarıyla nüfusu {pop} kişi (ülke nüfusunun {pct(share, lang)}), yüzölçümü {area} km²."]
        if w is not None:
            story.append(f"{EY} yılında ortalama aylık nominal ücret: {azn(w, lang)}"
                         + (f"; işsizlik oranı: {rate(un, lang)}" if un is not None else "") + ".")
    elif lang == "ru":
        cr = ru_plural(n, RU_CD)
        title = f"{name}, Азербайджан: население, города и районы · CenPo"
        desc = (f"{name}, Азербайджан: {n} {cr}, население {pop} ({date_l(DSK_DATE, lang)}), {area} км²"
                + (f", средняя зарплата {azn(w, lang)} ({EY})" if w else "") + ".")
        story = [f"{name} — один из 14 экономических районов Азербайджана, установленных Указом Президента от 7 июля 2021 года; "
                 f"в него входят {n} {cr}.",
                 f"На {date_l(DSK_DATE, lang)} население составляло {pop} {ru_plural(s['population'], RU_PEOPLE)} "
                 f"({pct(share, lang)} населения страны), площадь — {area} км²."]
        if w is not None:
            story.append(f"В {EY} году средняя месячная номинальная зарплата составила {azn(w, lang)}"
                         + (f", уровень безработицы — {rate(un, lang)}" if un is not None else "") + ".")
    else:
        title = f"{name}（阿塞拜疆）：人口、城市与区 · CenPo"
        desc = (f"{name}（阿塞拜疆）：{n}个城市和区，人口{pop}（{date_l(DSK_DATE, lang)}），面积{area}平方公里"
                + (f"，平均工资{azn(w, lang)}（{EY}年）" if w else "") + "。")
        story = [f"{name}是2021年7月7日总统令划定的阿塞拜疆14个经济区之一，包括{n}个城市和区。",
                 f"截至{date_l(DSK_DATE, lang)}，人口为{pop}人，占全国的{pct(share, lang)}；面积为{area}平方公里。"]
        if w is not None:
            story.append(f"{EY}年月均名义工资为{azn(w, lang)}" + (f"，失业率为{rate(un, lang)}" if un is not None else "") + "。")
    return title, desc, story


def region_heading(s, lang):
    return region_en(s).replace("economic region", "Economic Region") if lang == "en" else rfull(s, lang)


def region_page(s, lang):
    t = T[lang]
    fips = s["fips"]
    alts = {l: region_path(fips, l) for l in LANGS}
    name = region_heading(s, lang)
    members = [BY_CODE[c] for c in s.get("units") or [] if c in BY_CODE]
    members.sort(key=lambda u: -(u.get("population") or 0))
    ec = s.get("econ") or {}
    share = s["population"] / NAT["population"] if NAT.get("population") else None
    title, desc, story = region_texts(s, lang, members, share)
    notes = "".join(f'<p class="note">{esc(note_text(n, lang))}</p>' for n in (s.get("notes") or []))
    rows = "".join(
        f"<tr><td><a href='{unit_path(u['code'], lang)}'>{esc(uname(u, lang))}</a></td>"
        f"<td class='n' data-v='{u['population']}'>{num(u['population'], lang)}</td>"
        f"<td class='n' data-v='{u.get('density') or 0}'>{IND_BY['density']['fmt'](u['density'], lang) if u.get('density') else '–'}</td>"
        f"<td class='n' data-v='{e(u, 'wage') or 0}'>{azn(e(u, 'wage'), lang)}</td>"
        f"<td class='n' data-v='{e(u, 'unemployment') or 0}'>{rate(e(u, 'unemployment'), lang)}</td></tr>" for u in members)
    head = (f"<tr><th>{t['cd']}</th><th class='n'>{t['pop']}</th><th class='n'>{t['density']}</th><th class='n'>{t['wage']}</th>"
            f"<th class='n'>{t['unemp']}</th></tr>")
    og = og_path("r", REGION_SLUG[lang][fips], lang)
    cards = [(t["pop"], num(s["population"], lang), date_l(DSK_DATE, lang)),
             (t["n_units"], str(len(members)), "2021"),
             (t["avg_wage"], azn_card(ec.get("wage"), lang), f"{EY} · DSK"),
             (t["unemp"], rate(ec.get("unemployment"), lang), f"{EY} · DSK")]
    body = f"""
<article class="place">
  <header class="hero">
    <p class="kicker">{t['region_word']}</p>
    <h1>{esc(name)}</h1>
    <p><a class="btn" href="{map_href(lang, 'state=' + fips)}">{t['open_map']} →</a></p>
  </header>
  <div class="grid2">
    <figure class="hexmap"><img src="/assets/az-hex.svg" alt="" width="{MAP_W}" height="{MAP_H}" loading="lazy">{map_svg([u['code'] for u in members], (), name)}
      <figcaption>{esc(name)}</figcaption></figure>
    <div class="cards">{stat_cards(cards)}</div>
  </div>
  <section class="story">{"".join(f"<p>{esc(x)}</p>" for x in story)}{notes}</section>
  <section><h2>{t['members']}</h2><div class="tbl"><table class="sortable"><thead>{head}</thead><tbody>{rows}</tbody></table></div></section>
  <section><h2>{t['all_figures']}</h2>{figures_table(s, lang)}</section>
  {sources_block(lang)}
</article>"""
    crumbs = [(t["home"], map_href(lang)), (t["units"], PATHS[lang]["index"]), (name, None)]
    path = alts[lang]
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": SITE + path, "url": SITE + path, "name": title, "inLanguage": HREFLANG[lang], "description": desc,
         "isPartOf": {"@type": "WebSite", "@id": SITE + "/#website", "name": "CenPo", "url": SITE + "/"},
         "license": "https://creativecommons.org/licenses/by/4.0/"},
        {"@type": "AdministrativeArea", "@id": SITE + path + "#place", "name": name,
         "alternateName": sorted({region_az(s), region_en(s), rfull(s, lang)} - {name}),
         "containedInPlace": {"@type": "Country", "name": "Azerbaijan"},
         "containsPlace": [{"@type": "AdministrativeArea", "name": ufull(u, lang), "url": SITE + unit_path(u["code"], lang)}
                           for u in members]},
    ]}
    write(alts, lang, page(lang, alts, title, desc, body, og_image=SITE + og, jsonld=jsonld, crumbs=crumbs))
    CARDS.append({"out": og.lstrip("/"), "lang": lang, "kicker": t["region_word"], "title": name,
                  "stats": [{"l": a, "v": b, "d": c} for a, b, c in cards],
                  "svg": map_svg([u["code"] for u in members], (), name), "tag": t["about"]})


# --------------------------------------------------------------------------------------------------------------------
# rankings

def ranking_page(key, lang):
    t = T[lang]
    k = IND_BY[key]
    alts = {l: PATHS[l]["rank"].format(k["slug"][l]) for l in LANGS}
    label = k["label"][lang]
    vals = RANKS[key][1]
    top = vals[0][0] if vals else 1
    lo = min(v for v, _ in vals) if vals else 0
    rows = []
    for i, (v, code) in enumerate(vals):
        u = BY_CODE[code]
        s = BY_FIPS[u["region"]]
        w = 0 if top == lo else max(2, round(100 * (v - min(0, lo)) / (top - min(0, lo))))
        rows.append(f"<tr><td class='n'>{i + 1}</td><td><a href='{unit_path(code, lang)}'>{esc(uname(u, lang))}</a>"
                    f"<span class='dim'> · {esc(rname(s, lang))}</span></td>"
                    f"<td class='n'>{k['fmt'](v, lang)}</td><td class='bar'><span style='width:{w}%'></span></td></tr>")
    missing = NU - len(vals)
    other_ranks = " · ".join(
        f'<a href="{PATHS[lang]["rank"].format(i["slug"][lang])}"{" aria-current=page" if i["key"] == key else ""}>'
        f'{esc(i["label"][lang])}</a>' for i in IND)
    first = uname(BY_CODE[vals[0][1]], lang)
    first_v = k["fmt"](vals[0][0], lang)
    if lang == "az":
        title = f"{label}: Azərbaycanın şəhər və rayonları sıralaması · CenPo"
        desc = f"{label}: {len(vals)} şəhər və rayon böyükdən kiçiyə. Ən yüksək: {first} ({first_v})."
        miss = f"{missing} vahid üçün rəqəm yoxdur və ya hesablanmır." if missing else ""
    elif lang == "en":
        title = f"{label}: ranking of Azerbaijan's cities and districts · CenPo"
        desc = f"{label}: {len(vals)} cities and districts from highest to lowest. Highest: {first} ({first_v})."
        miss = f"No figure or no calculation for {missing} units." if missing else ""
    elif lang == "tr":
        title = f"{label}: Azerbaycan'ın şehir ve rayonları sıralaması · CenPo"
        desc = f"{label}: büyükten küçüğe {len(vals)} şehir ve rayon. En yüksek: {first} ({first_v})."
        miss = f"{missing} birim için rakam yok veya hesaplanmıyor." if missing else ""
    elif lang == "ru":
        title = f"{label}: рейтинг городов и районов Азербайджана · CenPo"
        desc = f"{label}: {len(vals)} {ru_plural(len(vals), RU_CD)} от большего к меньшему. Максимум: {first} ({first_v})."
        miss = f"Нет данных или расчёта: {missing} ед." if missing else ""
    else:
        title = f"{label}：阿塞拜疆城市与区排名 · CenPo"
        desc = f"{label}：{len(vals)}个城市和区从高到低排列。最高：{first}（{first_v}）。"
        miss = f"{missing}个单位没有数据或不计算。" if missing else ""
    body = f"""
<header class="hero"><p class="kicker">{t['ranks']}</p><h1>{esc(label)}</h1>
  <p class="lede">{esc(k['desc'][lang])} {tag(k['tag'], lang)}</p>
  <p><a class="btn" href="{map_href(lang, 'lens=' + k['lens'])}">{t['open_map']} →</a></p></header>
<nav class="tabs">{other_ranks}</nav>
<div class="tbl"><table class="rank"><thead><tr><th class='n'>#</th><th>{t['cd']}</th><th class='n'>{t['value']}</th><th></th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="dim">{esc(miss)}</p>
{sources_block(lang)}"""
    crumbs = [(t["home"], map_href(lang)), (t["ranks"], None), (label, None)]
    jsonld = {"@context": "https://schema.org", "@type": "ItemList", "name": label, "numberOfItems": len(vals),
              "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + unit_path(code, lang),
                                   "name": uname(BY_CODE[code], lang)} for i, (_, code) in enumerate(vals[:10])]}
    write(alts, lang, page(lang, alts, title, desc, body, jsonld=jsonld, crumbs=crumbs))


# --------------------------------------------------------------------------------------------------------------------
# facts

def facts():
    """Sourced one-liners for sharing: id, value and text per language, kind, source per language, unit code to link."""
    ne = NAT.get("econ") or {}
    ba = BY_CODE["AZ-BA"]
    bae = ba.get("econ") or {}
    out = []

    def add(fid, val, txt, kind, src, code):
        out.append({"id": fid, "val": val, "txt": txt, "kind": kind,
                    "src": src if isinstance(src, dict) else {l: src for l in LANGS}, "code": code})

    if bae.get("income") and ne.get("income"):
        sp, si, st = ba["population"] / NAT["population"], bae["income"] / ne["income"], bae["trade"] / ne["trade"]
        add("baku-share", {l: pct(si, l, 0) for l in LANGS},
            {"az": f"Bakıda ölkə əhalisinin {pct(sp, 'az', 0)}-i yaşayır, amma əhali gəlirlərinin {pct(si, 'az', 0)}-i buradadır "
                   f"({EY}; pərakəndə ticarətin isə {pct(st, 'az', 0)}-i).",
             "en": f"Baku is home to {pct(sp, 'en', 0)} of Azerbaijan's population but {pct(si, 'en', 0)} of its population income "
                   f"({EY}) and {pct(st, 'en', 0)} of its retail trade.",
             "tr": f"Bakı'nın ülke nüfusundaki payı {pct(sp, 'tr', 0)}, nüfusun gelirlerindeki payı ise {pct(si, 'tr', 0)} ({EY}); "
                   f"perakende ticaretteki payı {pct(st, 'tr', 0)}.",
             "zh": f"巴库人口占全国的{pct(sp, 'zh', 0)}，但居民收入占全国的{pct(si, 'zh', 0)}（{EY}年），零售贸易额占{pct(st, 'zh', 0)}。",
             "ru": f"В Баку живёт {pct(sp, 'ru', 0)} населения страны, но здесь сосредоточено {pct(si, 'ru', 0)} доходов населения "
                   f"({EY}) и {pct(st, 'ru', 0)} розничной торговли."},
            "official", "DSK: 2.4, DT_BA_362, DT_BG_025", "AZ-BA")
    dens = max((u for u in UNITS if u.get("density")), key=lambda u: u["density"])
    add("densest", {l: num(dens["density"], l) for l in LANGS},
        {"az": f"Ən sıx məskunlaşmış şəhər {cop(dens['name'])}: km²-ə {num(dens['density'], 'az')} nəfər.",
         "en": f"The most densely populated city is {en_name(dens)}: {num(dens['density'], 'en')} people per km².",
         "tr": f"Nüfus yoğunluğu en yüksek şehir: {dens['name']}, kilometrekare başına {num(dens['density'], 'tr')} kişi.",
         "zh": f"人口密度最高的城市是{uname(dens, 'zh')}：每平方公里{num(dens['density'], 'zh')}人。",
         "ru": f"Самый густонаселённый город — {uname(dens, 'ru')}: {num(dens['density'], 'ru')} чел. на км²."},
        "official", {l: f"DSK, {date_l(DSK_DATE, l)}" for l in LANGS}, dens["code"])
    wmax = max((u for u in UNITS if e(u, "wage") is not None and e(u, "scope") == "unit"), key=lambda u: e(u, "wage"))
    add("top-wage", {l: azn(e(wmax, "wage"), l) for l in LANGS},
        {"az": f"{year_az(EY)} ildə ən yüksək orta aylıq əmək haqqı {cop(loc(wmax['name']))}: {azn(e(wmax, 'wage'), 'az')} "
               f"(ölkə üzrə {azn(ne.get('wage'), 'az')}).",
         "en": f"In {EY} the highest average monthly wage was in {en_name(wmax)}: {azn(e(wmax, 'wage'), 'en')} "
               f"(national: {azn(ne.get('wage'), 'en')}).",
         "tr": f"{EY} yılında en yüksek ortalama aylık ücret: {wmax['name']}, {azn(e(wmax, 'wage'), 'tr')} "
               f"(ülke geneli: {azn(ne.get('wage'), 'tr')}).",
         "zh": f"{EY}年月均工资最高的是{uname(wmax, 'zh')}：{azn(e(wmax, 'wage'), 'zh')}（全国：{azn(ne.get('wage'), 'zh')}）。",
         "ru": f"Самая высокая средняя месячная зарплата в {EY} году — {ufull(wmax, 'ru')}: {azn(e(wmax, 'wage'), 'ru')} "
               f"(по стране — {azn(ne.get('wage'), 'ru')})."},
        "official", "DSK, DT_AB_080", wmax["code"])
    if ne.get("wage") and NATION["nation"]["econ"].get("wage_first"):
        w0, y0 = NATION["nation"]["econ"]["wage_first"], NATION["nation"]["econ"]["wage_first_year"]
        x = ne["wage"] / w0
        add("wage-growth", {l: f"×{num(x, l, 1)}" for l in LANGS},
            {"az": f"Ölkə üzrə orta aylıq nominal əmək haqqı {year_az(y0)} ildəki {azn(w0, 'az')} səviyyəsindən {year_az(EY)} ildə "
                   f"{azn(ne['wage'], 'az')} səviyyəsinə qalxıb: {num(x, 'az', 1)} dəfə (nominal, inflyasiya nəzərə alınmayıb).",
             "en": f"Azerbaijan's average monthly nominal wage rose from {azn(w0, 'en')} in {y0} to {azn(ne['wage'], 'en')} in {EY}: "
                   f"×{num(x, 'en', 1)} (nominal, not adjusted for inflation).",
             "tr": f"Ülke genelinde ortalama aylık nominal ücret {y0} yılında {azn(w0, 'tr')} iken {EY} yılında "
                   f"{azn(ne['wage'], 'tr')} oldu: {num(x, 'tr', 1)} kat artış (nominal, enflasyondan arındırılmamış).",
             "zh": f"全国月均名义工资从{y0}年的{azn(w0, 'zh')}增至{EY}年的{azn(ne['wage'], 'zh')}，为原来的{num(x, 'zh', 1)}倍"
                   f"（名义值，未扣除通胀）。",
             "ru": f"Средняя месячная номинальная зарплата по стране выросла с {azn_gen(w0, 'ru')} в {y0} году до {azn_gen(ne['wage'], 'ru')} "
                   f"в {EY} году — в {num(x, 'ru', 1)} раза (номинально, без учёта инфляции)."},
            "official", "DSK, DT_AB_080", None)
    umin = min((u for u in UNITS if e(u, "unemployment") is not None and e(u, "scope") == "unit"), key=lambda u: e(u, "unemployment"))
    add("low-unemployment", {l: rate(e(umin, "unemployment"), l) for l in LANGS},
        {"az": f"{year_az(EY)} ildə ən aşağı işsizlik səviyyəsi {cop(loc(umin['name']))}: {rate(e(umin, 'unemployment'), 'az')} "
               f"(ölkə üzrə {rate(ne.get('unemployment'), 'az')}).",
         "en": f"In {EY} the lowest unemployment rate was in {en_name(umin)}: {rate(e(umin, 'unemployment'), 'en')} "
               f"(national: {rate(ne.get('unemployment'), 'en')}).",
         "tr": f"{EY} yılında en düşük işsizlik oranı: {umin['name']}, {rate(e(umin, 'unemployment'), 'tr')} "
               f"(ülke geneli: {rate(ne.get('unemployment'), 'tr')}).",
         "zh": f"{EY}年失业率最低的是{uname(umin, 'zh')}：{rate(e(umin, 'unemployment'), 'zh')}（全国：{rate(ne.get('unemployment'), 'zh')}）。",
         "ru": f"Самый низкий уровень безработицы в {EY} году — {ufull(umin, 'ru')}: {rate(e(umin, 'unemployment'), 'ru')} "
               f"(по стране — {rate(ne.get('unemployment'), 'ru')})."},
        "official", "DSK, DT_AB_076", umin["code"])
    big = max(UNITS, key=lambda u: u.get("area_km2") or 0)
    add("largest-area", {l: f"{num(big['area_km2'], l)} {km2(l)}" for l in LANGS},
        {"az": f"Ərazisinə görə ən böyük vahid {cop(big['full'])}: {num(big['area_km2'], 'az')} km².",
         "en": f"The largest unit by area is {en_full(big)}: {num(big['area_km2'], 'en')} km².",
         "tr": f"Yüzölçümü en büyük birim: {ufull(big, 'tr')}, {num(big['area_km2'], 'tr')} km².",
         "zh": f"面积最大的行政单位是{ufull(big, 'zh')}：{num(big['area_km2'], 'zh')}平方公里。",
         "ru": f"Самая большая по площади единица — {ufull(big, 'ru')}: {num(big['area_km2'], 'ru')} км²."},
        "official", "DSK, 2.4", big["code"])
    high = max((u for u in UNITS if u.get("relief")), key=lambda u: u["relief"]["elev_mean"])
    hv = high["relief"]["elev_mean"]
    add("highest", {l: f"{num(hv, l)} {mtr(l)}" for l in LANGS},
        {"az": f"Orta hündürlüyü ən böyük olan vahid {cop(high['full'])}: təxminən {num(hv, 'az')} m.",
         "en": f"The unit with the highest mean elevation is {en_full(high)}: about {num(hv, 'en')} m.",
         "tr": f"Ortalama rakımı en yüksek birim: {ufull(high, 'tr')}, yaklaşık {num(hv, 'tr')} m.",
         "zh": f"平均海拔最高的行政单位是{ufull(high, 'zh')}：约{num(hv, 'zh')}米。",
         "ru": f"Самая высокая средняя высота — {ufull(high, 'ru')}: около {num(hv, 'ru')} м."},
        "estimate", "NASA/GEBCO 1′", high["code"])
    per_pop = {l: f"÷ {T[l]['div_pop']}" for l in LANGS}
    if ne.get("income_pc"):
        add("income-pc", {l: azn(ne["income_pc"], l) for l in LANGS},
            {"az": f"Ölkə üzrə əhalinin gəliri adambaşına ayda təxminən {azn(ne['income_pc'], 'az')}-dir ({EY}); "
                   f"Bakıda {azn(bae.get('income_pc'), 'az')}.",
             "en": f"Population income comes to about {azn(ne['income_pc'], 'en')} per person a month nationally ({EY}); "
                   f"in Baku {azn(bae.get('income_pc'), 'en')}.",
             "tr": f"Ülke genelinde nüfusun gelirleri kişi başına aylık yaklaşık {azn(ne['income_pc'], 'tr')} ({EY}); "
                   f"Bakı'da {azn(bae.get('income_pc'), 'tr')}.",
             "zh": f"全国居民收入折合人均每月约{azn(ne['income_pc'], 'zh')}（{EY}年）；巴库为{azn(bae.get('income_pc'), 'zh')}。",
             "ru": f"Доходы населения в расчёте на душу составляют по стране около {azn_gen(ne['income_pc'], 'ru')} в месяц ({EY}); "
                   f"в Баку — {azn(bae.get('income_pc'), 'ru')}."},
            "estimate", {l: f"CenPo: DSK DT_BA_362 {per_pop[l]}" for l in LANGS}, "AZ-BA")
    inv = max((u for u in UNITS if e(u, "investment_pc") is not None and e(u, "scope") == "unit"), key=lambda u: e(u, "investment_pc"))
    iv = e(inv, "investment_pc")
    add("investment", {l: azn(iv, l) for l in LANGS},
        {"az": f"{year_az(EY)} ildə adambaşına ən çox əsas kapitala investisiya {dat_poss(inv['full'])} yönəlib: {azn(iv, 'az')}; "
               "bir böyük layihə kiçik rayonun rəqəmini bir neçə dəfə artırır.",
         "en": f"In {EY} the most fixed-capital investment per person went to {en_full(inv)}: {azn(iv, 'en')}; "
               "one large project can multiply a small district's figure.",
         "tr": f"{EY} yılında kişi başına en fazla sabit sermaye yatırımı yapılan birim: {ufull(inv, 'tr')}, {azn(iv, 'tr')}; "
               "tek bir büyük proje küçük bir rayonun rakamını birkaç kat artırabilir.",
         "zh": f"{EY}年人均固定资产投资最多的是{ufull(inv, 'zh')}：{azn(iv, 'zh')}；一个大型项目就能让小区的数字成倍增长。",
         "ru": f"Больше всего инвестиций в основной капитал на душу населения в {EY} году — {ufull(inv, 'ru')}: {azn(iv, 'ru')}; "
               "один крупный проект может многократно увеличить показатель небольшого района."},
        "estimate", {l: f"CenPo: DSK DT_BE_039–118 {per_pop[l]}" for l in LANGS}, inv["code"])
    bd = U.get("baku_districts") or []
    if bd:
        d = max(bd, key=lambda x: x["population"])
        den = d["name_en"].replace(" district", "")
        add("baku-district", {l: num(d["population"], l) for l in LANGS},
            {"az": f"Bakının 12 şəhər rayonu arasında ən çox əhali {d['name']} rayonundadır: {num(d['population'], 'az')} nəfər.",
             "en": f"Of Baku's 12 city districts, {den} has the most people: {num(d['population'], 'en')}.",
             "tr": f"Bakı'nın 12 şehir rayonu arasında en kalabalığı {d['name']} rayonu: {num(d['population'], 'tr')} kişi.",
             "zh": f"在巴库的12个城区中，人口最多的是{den} 区：{num(d['population'], 'zh')}人。",
             "ru": f"Самый населённый из 12 районов Баку — {RU_BAKU.get(d['name'], d['name'])} район: {num(d['population'], 'ru')} "
                   f"{ru_plural(d['population'], RU_PEOPLE)}."},
            "official", {l: f"DSK, {date_l(DSK_DATE, l)}" for l in LANGS}, "AZ-BA")
    return out


def facts_page(lang, items):
    t = T[lang]
    alts = {l: PATHS[l]["facts"] for l in LANGS}
    cards = []
    for f in items:
        fid, code = f["id"], f["code"]
        link = f' <a href="{unit_path(code, lang)}">{t["more"]} →</a>' if code else ""
        img = f"/og/{lang}/fact-{fid}.jpg"
        cards.append(f'<article class="fact" id="{fid}"><div class="v">{esc(f["val"][lang])}</div><p>{esc(f["txt"][lang])}{link}</p>'
                     f'<p class="dim">{tag(f["kind"], lang)} {esc(f["src"][lang])} · <a href="#{fid}">#</a> · '
                     f'<a href="{img}">{t["image"]}</a></p></article>')
        CARDS.append({"out": img.lstrip("/"), "lang": lang, "fact": True, "kicker": t["facts"], "value": f["val"][lang],
                      "text": f["txt"][lang], "tagkind": f["kind"], "tagtxt": t[f["kind"]], "src": f["src"][lang],
                      "tag": t["about"], "svg": map_svg([code], (), "") if code else ""})
    title = {"az": "Bilirdinizmi? Azərbaycan rəqəmlərlə · CenPo", "en": "Did you know? Azerbaijan in numbers · CenPo",
             "tr": "Biliyor muydunuz? Rakamlarla Azerbaycan · CenPo", "zh": "你知道吗？数字看阿塞拜疆 · CenPo",
             "ru": "Знаете ли вы? Азербайджан в цифрах · CenPo"}[lang]
    h1 = {"az": "Azərbaycan rəqəmlərlə", "en": "Azerbaijan in numbers", "tr": "Rakamlarla Azerbaycan", "zh": "数字看阿塞拜疆",
          "ru": "Азербайджан в цифрах"}[lang]
    lede = {"az": "Hər fakt mənbəli və paylaşılandır: rəsmi rəqəmlər “Rəsmi”, CenPo-nun hesablamaları “Təxmin” işarəlidir.",
            "en": "Every fact is sourced and shareable: official figures are marked “Official”, CenPo's calculations “Estimate”.",
            "tr": "Her bilgi kaynaklı ve paylaşılabilir: resmî rakamlar “Resmî”, CenPo'nun hesaplamaları “Tahmin” olarak işaretlidir.",
            "zh": "每条数据都有来源，可以分享：官方数据标为“官方”，CenPo的计算标为“估算”。",
            "ru": "У каждого факта есть источник, и им можно поделиться: официальные данные отмечены «Официально», расчёты CenPo — «Оценка»."}[lang]
    desc = items[0]["txt"][lang] if items else ""
    body = f"""<header class="hero"><p class="kicker">{t['facts']}</p>
<h1>{h1}</h1>
<p class="lede">{lede}</p></header>
<div class="facts">{"".join(cards)}</div>
{sources_block(lang)}"""
    first_img = f"{SITE}/og/{lang}/fact-{items[0]['id']}.jpg" if items else None
    write(alts, lang, page(lang, alts, title, desc, body, og_image=first_img, crumbs=[(t["home"], map_href(lang)), (t["facts"], None)]))


# --------------------------------------------------------------------------------------------------------------------
# indexes, landing, data page, CSV

def units_table(lang):
    t = T[lang]
    head = (f"<tr><th>{t['cd']}</th><th>{t['region_word']}</th><th class='n'>{t['pop']}</th><th class='n'>{t['density']}</th>"
            f"<th class='n'>{t['wage']}</th><th class='n'>{t['unemp']}</th></tr>")
    rows = []
    for u in sorted(UNITS, key=lambda u: -(u.get("population") or 0)):
        s = BY_FIPS[u["region"]]
        rows.append(f"<tr><td><a href='{unit_path(u['code'], lang)}'>{esc(uname(u, lang))}</a></td>"
                    f"<td><a href='{region_path(s['fips'], lang)}'>{esc(rname(s, lang))}</a></td>"
                    f"<td class='n' data-v='{u['population']}'>{num(u['population'], lang)}</td>"
                    f"<td class='n' data-v='{u.get('density') or 0}'>{IND_BY['density']['fmt'](u['density'], lang) if u.get('density') else '–'}</td>"
                    f"<td class='n' data-v='{e(u, 'wage') or 0}'>{azn(e(u, 'wage'), lang)}</td>"
                    f"<td class='n' data-v='{e(u, 'unemployment') or 0}'>{rate(e(u, 'unemployment'), lang)}</td></tr>")
    return f'<div class="tbl"><table class="sortable"><thead>{head}</thead><tbody>{"".join(rows)}</tbody></table></div>'


def regions_list(lang):
    items = []
    for s in sorted(STATES, key=lambda s: -s["population"]):
        n = len(s.get("units") or [])
        items.append(f"<li><a href='{region_path(s['fips'], lang)}'>{esc(rname(s, lang))}</a> <span class='dim'>{num(s['population'], lang)} · "
                     f"{T[lang]['n_of'](n)}</span></li>")
    return f'<ul class="cols">{"".join(items)}</ul>'


def national_cards(lang):
    t = T[lang]
    ne = NAT.get("econ") or {}
    c = [(t["pop"], num(NAT["population"], lang), date_l(DSK_DATE, lang)),
         (t["area"], f"{num(NAT['area_km2'], lang)}{NBSP}{km2(lang)}", "DSK"),
         (t["avg_wage"], azn_card(ne.get("wage"), lang), f"{EY} · DSK"),
         (t["unemp"], rate(ne.get("unemployment"), lang), f"{EY} · DSK")]
    return '<div class="cards cards4">' + stat_cards(c) + "</div>"


def rank_links(lang):
    return '<ul class="chips">' + "".join(
        f'<li><a href="{PATHS[lang]["rank"].format(i["slug"][lang])}">{esc(i["label"][lang])}</a></li>' for i in IND) + "</ul>"


WHY = {
    "en": ("Why CenPo", [
        "<strong>Official, verifiable data.</strong> Every figure links to the State Statistical Committee or the official boundary "
        "file; raw inputs are pinned by commit and SHA-256 in a public data repository.",
        "<strong>One map, many layers.</strong> Population, density, change since the 2019 census, wages, unemployment, income, "
        "retail trade, investment and relief on a 3&nbsp;km hexagon grid.",
        "<strong>Open for people and machines.</strong> CSV and JSON downloads, an <a href=\"{data}\">MCP server for AI agents</a>, "
        "and open source code. The map engine is Andrej Karpathy's <a href=\"https://karpathy.ai/usaciv/\">usaciv</a> (MIT), "
        "adapted for Azerbaijan."], "The CenPo hexagon map of Azerbaijan"),
    "tr": ("Neden CenPo", [
        "<strong>Resmî ve doğrulanabilir veri.</strong> Her rakam Devlet İstatistik Komitesi'ne veya resmî sınır dosyasına "
        "bağlanır; ham girdiler herkese açık bir veri deposunda commit ve SHA-256 ile sabitlenir.",
        "<strong>Tek harita, birçok katman.</strong> Nüfus, yoğunluk, 2019 sayımından bu yana değişim, ücretler, işsizlik, gelir, "
        "perakende ticaret, yatırım ve rölyef, 3&nbsp;km'lik altıgen ızgarada.",
        "<strong>İnsanlara ve makinelere açık.</strong> CSV ve JSON indirmeleri, <a href=\"{data}\">yapay zekâ ajanları için MCP "
        "sunucusu</a> ve açık kaynak kod. Harita motoru Andrej Karpathy'nin <a href=\"https://karpathy.ai/usaciv/\">usaciv</a> "
        "projesidir (MIT), Azerbaycan için uyarlanmıştır."], "Azerbaycan'ın CenPo altıgen haritası"),
    "zh": ("为什么选择CenPo", [
        "<strong>官方、可核查的数据。</strong>每个数字都链接到国家统计委员会或官方边界文件；原始数据在公开的数据仓库中以提交记录和SHA-256固定。",
        "<strong>一张地图，多个图层。</strong>人口、密度、自2019年普查以来的变化、工资、失业、收入、零售贸易、投资和地形，"
        "呈现在3&nbsp;公里的六边形网格上。",
        "<strong>对人和机器开放。</strong>CSV与JSON下载、<a href=\"{data}\">面向AI智能体的MCP服务器</a>，代码开源。"
        "地图引擎是Andrej Karpathy的<a href=\"https://karpathy.ai/usaciv/\">usaciv</a>（MIT），已针对阿塞拜疆改编。"],
        "CenPo的阿塞拜疆六边形地图"),
    "ru": ("Почему CenPo", [
        "<strong>Официальные, проверяемые данные.</strong> Каждое число ведёт к Государственному статистическому комитету или к "
        "официальному файлу границ; исходные данные зафиксированы коммитом и SHA-256 в открытом репозитории.",
        "<strong>Одна карта, много слоёв.</strong> Население, плотность, изменение с переписи 2019 года, зарплаты, безработица, "
        "доходы, розничная торговля, инвестиции и рельеф на сетке шестиугольников по 3&nbsp;км.",
        "<strong>Открыто для людей и машин.</strong> Загрузки CSV и JSON, <a href=\"{data}\">MCP-сервер для ИИ-агентов</a> и "
        "открытый код. Картографический движок — <a href=\"https://karpathy.ai/usaciv/\">usaciv</a> Andrej Karpathy (MIT), "
        "адаптированный для Азербайджана."], "Шестиугольная карта Азербайджана CenPo"),
}


def index_page(lang, fact_items):
    t = T[lang]
    alts = {l: PATHS[l]["index"] for l in LANGS}
    teaser = "".join(f'<li>{esc(f["txt"][lang])}</li>' for f in fact_items[:4])
    if lang == "az":
        title = "CenPo · Güc Mərkəzi: Azərbaycanın şəhər və rayonları, əhali, statistika"
        desc = (f"Azərbaycanın {NU} şəhər və rayonu və 14 iqtisadi rayonu üzrə DSK-nın rəsmi rəqəmləri: əhali, sıxlıq, əmək haqqı, "
                "işsizlik, gəlir, ticarət, investisiya. Xəritə, sıralamalar və açıq data.")
        intro = (f"CenPo Azərbaycanın açıq data atlasıdır: Dövlət Statistika Komitəsinin (DSK) rəsmi rəqəmləri və rəsmi sərhədlər bir "
                 f"altıbucaqlı xəritədə. Hər rəqəmin mənbəyi, tarixi və lisenziyası göstərilir; rəsmi rəqəmlə CenPo-nun hesablaması "
                 f"qarışmır. Aşağıda {NU} şəhər və rayonun, 14 iqtisadi rayonun səhifələri var.")
        h1 = "Azərbaycanın şəhər və rayonları"
        h = ("İqtisadi rayonlar", "Bütün şəhər və rayonlar", "Sıralamalar", "Bilirdinizmi?", "Bütün faktlar →")
    elif lang == "en":
        title = "CenPo · Center of Power: open data atlas of Azerbaijan, cities, districts, official statistics"
        desc = (f"Official statistics of Azerbaijan's {NU} cities and districts and 14 economic regions (State Statistical Committee): "
                "population, density, wages, unemployment, income, trade, investment. Hexagon map, rankings, open data and an MCP server.")
        intro = (f"CenPo is the open data atlas of Azerbaijan: official figures of the State Statistical Committee (DSK) and official "
                 f"boundaries on one hexagon map. Every number carries its source, date and licence, and official figures are never "
                 f"mixed with CenPo's own calculations. Below are pages for all {NU} cities and districts and the 14 economic regions.")
        h1 = "CenPo: the open data atlas of Azerbaijan"
        h = ("Economic regions", "All cities and districts", "Rankings", "Did you know?", "All facts →")
    elif lang == "tr":
        title = "CenPo · Güç Merkezi: Azerbaycan'ın açık veri atlası, şehirler, rayonlar, resmî istatistikler"
        desc = (f"Azerbaycan'ın {NU} şehir ve rayonu ile 14 ekonomik bölgesine ait resmî istatistikler (Devlet İstatistik Komitesi): "
                "nüfus, yoğunluk, ücretler, işsizlik, gelir, ticaret, yatırım. Altıgen harita, sıralamalar, açık veri ve MCP sunucusu.")
        intro = (f"CenPo, Azerbaycan'ın açık veri atlasıdır: Devlet İstatistik Komitesi'nin (DSK) resmî rakamları ve resmî sınırlar "
                 f"tek bir altıgen haritada. Her rakamın kaynağı, tarihi ve lisansı gösterilir; resmî rakamlar CenPo'nun kendi "
                 f"hesaplamalarıyla asla karıştırılmaz. Aşağıda {NU} şehir ve rayonun ve 14 ekonomik bölgenin sayfaları yer alıyor.")
        h1 = "CenPo: Azerbaycan'ın açık veri atlası"
        h = ("Ekonomik bölgeler", "Tüm şehirler ve rayonlar", "Sıralamalar", "Biliyor muydunuz?", "Tüm bilgiler →")
    elif lang == "ru":
        title = "CenPo · Центр силы: атлас открытых данных Азербайджана, города, районы, официальная статистика"
        desc = (f"Официальная статистика по {NU} городам и районам и 14 экономическим районам Азербайджана (Государственный "
                "статистический комитет): население, плотность, зарплаты, безработица, доходы, торговля, инвестиции. Шестиугольная "
                "карта, рейтинги, открытые данные и MCP-сервер.")
        intro = (f"CenPo — атлас открытых данных Азербайджана: официальные данные Государственного статистического комитета (DSK) и "
                 f"официальные границы на одной шестиугольной карте. У каждого числа указаны источник, дата и лицензия, а "
                 f"официальные данные никогда не смешиваются с собственными расчётами CenPo. Ниже — страницы всех {NU} городов и "
                 f"районов и 14 экономических районов.")
        h1 = "CenPo: атлас открытых данных Азербайджана"
        h = ("Экономические районы", "Все города и районы", "Рейтинги", "Знаете ли вы?", "Все факты →")
    else:
        title = "CenPo · 力量中心：阿塞拜疆开放数据地图集，城市、区与官方统计"
        desc = (f"阿塞拜疆{NU}个城市和区及14个经济区的官方统计（国家统计委员会）：人口、密度、工资、失业、收入、贸易、投资。"
                "六边形地图、排名、开放数据和MCP服务器。")
        intro = (f"CenPo是阿塞拜疆的开放数据地图集：国家统计委员会（DSK）的官方数据和官方边界汇集在一张六边形地图上。"
                 f"每个数字都注明来源、日期和许可，官方数据与CenPo自己的计算从不混淆。下面是全部{NU}个城市和区以及14个经济区的页面。")
        h1 = "CenPo：阿塞拜疆开放数据地图集"
        h = ("经济区", "全部城市和区", "排名", "你知道吗？", "全部数据 →")
    h_regions, h_units, h_ranks, h_facts, more_txt = h
    extra = ""
    if lang in WHY:
        wh, items, alt = WHY[lang]
        li = "".join(f"<li>{x.format(data=PATHS[lang]['data'])}</li>" for x in items)
        extra = (f'<section class="why"><h2>{wh}</h2><ul>{li}</ul><p><img class="shot" src="/img/og-image.jpg" alt="{esc(alt)}" '
                 f'width="1200" height="628" loading="lazy"></p></section>')
    body = f"""<header class="hero"><p class="kicker">{esc(t['slogan'])}</p>
<h1>{h1}</h1>
<p class="lede">{esc(intro)}</p>
<p><a class="btn" href="{map_href(lang)}">{t['open_map']} →</a> <a class="btn btn-2" href="{PATHS[lang]['data']}">{t['data']}</a></p></header>
{stats_chips(lang)}
{national_cards(lang)}
{maps_chips(lang)}
{quakes_teaser(lang)}
{invest_teaser(lang)}
{tax_teaser(lang)}
{co_teaser(lang)}
{buy_teaser(lang)}
{lay_teaser(lang) if lay_ready() else ""}
{laws_teaser(lang)}
{extra}
<section><h2>{h_facts}</h2><ul class="teaser">{teaser}</ul><p><a href="{PATHS[lang]['facts']}">{more_txt}</a></p></section>
<section><h2>{h_ranks}</h2>{rank_links(lang)}</section>
<section><h2>{h_regions}</h2>{regions_list(lang)}</section>
<section><h2>{h_units}</h2>{units_table(lang)}</section>
{sources_block(lang)}"""
    path = alts[lang]
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebSite", "@id": SITE + "/#website", "name": "CenPo", "url": SITE + "/", "inLanguage": [HREFLANG[l] for l in LANGS],
         "description": t["about"]},
        {"@type": "Organization", "@id": SITE + "/#org", "name": "CenPo", "url": SITE + "/",
         "logo": SITE + "/img/cenpo-appicon-512.png", "sameAs": ["https://github.com/CENPO-CenterOfPower"]},
        {"@type": "CollectionPage", "@id": SITE + path, "url": SITE + path, "name": title, "inLanguage": HREFLANG[lang], "description": desc},
    ]}
    write(alts, lang, page(lang, alts, title, desc, body, og_image=f"{SITE}/og/{lang}/landing.jpg", jsonld=jsonld, crumbs=None))


MAPT = {
    "az": {"nav": "PDF xəritələr", "dl": "Yüklə", "png": "2400 × 1697 piksel", "pdf": "A4, vektor, çap üçün", "svg": "vektor, redaktə üçün",
           "use_h": "İstifadə", "use": "Pulsuz: dərs, təqdimat, məqalə, kitab. Lisenziya CC BY 4.0 — mənbəni göstərin:",
           "cite": "Xəritə: CenPo (cenpo.com); sərhədlər: Ekologiya və Təbii Sərvətlər Nazirliyi",
           "src_h": "Mənbələr", "bound": "Sərhədlər: {pub}, {date} (rəsmi, ETSN-in açıq datası).",
           "ne": "Qonşu ölkələr, çaylar və göllər: Natural Earth 1:10m (ictimai mülkiyyət).",
           "decree": "İqtisadi rayonlar: Prezidentin 07.07.2021 tarixli Fərmanı.",
           "other": "Digər xəritələr", "units_h": "Xəritədəki şəhər və rayonlar", "by_region": "Şəhər və rayonlar iqtisadi rayonlar üzrə",
           "baku_h": "Bakının 12 rayonu", "baku_more": "Bakı: əhali və statistika →", "interactive": "İnteraktiv xəritədə aç →",
           "mb": "MB", "kb": "KB", "img_alt": "{title}, rəsmi sərhədlər ({year})", "fig": "Böyütmək üçün klikləyin (PNG)."},
    "en": {"nav": "PDF maps", "dl": "Download", "png": "2400 × 1697 pixels", "pdf": "A4, vector, for print", "svg": "vector, for editing",
           "use_h": "Use", "use": "Free for lessons, slides, articles and books. Licence CC BY 4.0 — please credit:",
           "cite": "Map: CenPo (cenpo.com); boundaries: Ministry of Ecology and Natural Resources of Azerbaijan",
           "src_h": "Sources", "bound": "Boundaries: {pub}, {date} (official, open data of the ministry).",
           "ne": "Neighbouring countries, rivers and lakes: Natural Earth 1:10m (public domain).",
           "decree": "Economic regions: Presidential Decree of 7 July 2021.",
           "other": "Other maps", "units_h": "Cities and districts on this map", "by_region": "Cities and districts by economic region",
           "baku_h": "The 12 districts of Baku", "baku_more": "Baku: population and statistics →", "interactive": "Open the interactive map →",
           "mb": "MB", "kb": "KB", "img_alt": "{title}, official boundaries ({year})", "fig": "Click to enlarge (PNG)."},
    "tr": {"nav": "PDF haritalar", "dl": "İndir", "png": "2400 × 1697 piksel", "pdf": "A4, vektör, baskı için", "svg": "vektör, düzenleme için",
           "use_h": "Kullanım", "use": "Ders, sunum, makale ve kitap için ücretsiz. Lisans CC BY 4.0 — lütfen kaynak gösterin:",
           "cite": "Harita: CenPo (cenpo.com); sınırlar: Azerbaycan Ekoloji ve Doğal Kaynaklar Bakanlığı",
           "src_h": "Kaynaklar", "bound": "Sınırlar: {pub}, {date} (resmî, bakanlığın açık verisi).",
           "ne": "Komşu ülkeler, nehirler ve göller: Natural Earth 1:10m (kamu malı).",
           "decree": "Ekonomik bölgeler: 7 Temmuz 2021 tarihli Cumhurbaşkanlığı Kararnamesi.",
           "other": "Diğer haritalar", "units_h": "Haritadaki şehirler ve rayonlar", "by_region": "Ekonomik bölgelere göre şehirler ve rayonlar",
           "baku_h": "Bakı'nın 12 rayonu", "baku_more": "Bakı: nüfus ve istatistikler →", "interactive": "Etkileşimli haritada aç →",
           "mb": "MB", "kb": "KB", "img_alt": "{title}, resmî sınırlar ({year})", "fig": "Büyütmek için tıklayın (PNG)."},
    "zh": {"nav": "PDF 地图", "dl": "下载", "png": "2400 × 1697 像素", "pdf": "A4，矢量，适合打印", "svg": "矢量，可编辑",
           "use_h": "使用", "use": "可免费用于课堂、演示、文章和书籍。许可：CC BY 4.0，请注明出处：",
           "cite": "地图：CenPo（cenpo.com）；边界：阿塞拜疆生态与自然资源部",
           "src_h": "来源", "bound": "边界：{pub}，{date}（官方，该部的开放数据）。",
           "ne": "邻国、河流和湖泊：Natural Earth 1:10m（公有领域）。",
           "decree": "经济区：2021年7月7日总统令。",
           "other": "其他地图", "units_h": "本图中的城市和区", "by_region": "按经济区列出的城市和区",
           "baku_h": "巴库的 12 个区", "baku_more": "巴库：人口与统计 →", "interactive": "打开交互式地图 →",
           "mb": "MB", "kb": "KB", "img_alt": "{title}，官方边界（{year}）", "fig": "点击放大（PNG）。"},
    "ru": {"nav": "PDF-карты", "dl": "Скачать", "png": "2400 × 1697 пикселей", "pdf": "A4, вектор, для печати", "svg": "вектор, для правки",
           "use_h": "Использование", "use": "Бесплатно для уроков, презентаций, статей и книг. Лицензия CC BY 4.0 — укажите источник:",
           "cite": "Карта: CenPo (cenpo.com); границы: Министерство экологии и природных ресурсов Азербайджана",
           "src_h": "Источники", "bound": "Границы: {pub}, {date} (официальные, открытые данные министерства).",
           "ne": "Соседние страны, реки и озёра: Natural Earth 1:10m (общественное достояние).",
           "decree": "Экономические районы: Указ Президента от 7 июля 2021 г.",
           "other": "Другие карты", "units_h": "Города и районы на карте", "by_region": "Города и районы по экономическим районам",
           "baku_h": "12 районов Баку", "baku_more": "Баку: население и статистика →", "interactive": "Открыть интерактивную карту →",
           "mb": "МБ", "kb": "КБ", "img_alt": "{title}, официальные границы ({year})", "fig": "Нажмите, чтобы увеличить (PNG)."},
}
MAP_FOCUS = {"karabakh": ("06", "13"), "nakhchivan": ("02",)}
BOUND_PUB = {"az": "Azərbaycan Respublikasının Ekologiya və Təbii Sərvətlər Nazirliyi",
             "en": "Ministry of Ecology and Natural Resources of the Republic of Azerbaijan",
             "tr": "Azerbaycan Cumhuriyeti Ekoloji ve Doğal Kaynaklar Bakanlığı", "zh": "阿塞拜疆共和国生态与自然资源部",
             "ru": "Министерство экологии и природных ресурсов Азербайджанской Республики"}


@functools.lru_cache(maxsize=1)
def maps_ready():
    """The maps whose files maps.mjs has drawn for every language."""
    return [m for m in MAPSPEC["maps"]
            if all((WEB / "maps" / l / f"{m['file'][l]}.{x}").exists() for l in LANGS for x in ("png", "pdf", "svg", "jpg"))]


def maps_chips(lang):
    ms = maps_ready()
    if not ms:
        return ""
    li = "".join(f'<li><a href="{PATHS[lang]["map"].format(m["slug"][lang])}">{esc(m["title"][lang])}</a></li>' for m in ms)
    return f'<section><h2><a href="{PATHS[lang]["maps"]}">{MAPT[lang]["nav"]}</a></h2><ul class="chips">{li}</ul></section>'


UNIT_MAP_BTN = {"az": "Rəsmi xəritə (PDF)", "en": "Official map (PDF)", "tr": "Resmî harita (PDF)", "zh": "官方地图（PDF）",
                "ru": "Официальная карта (PDF)"}


def unit_map_link(u, lang):
    """A second button on a city or district page: the printable map that shows it best."""
    ids = {m["id"]: m for m in maps_ready()}
    mid = "baku" if u["code"] == "AZ-BA" else next((k for k, regs in MAP_FOCUS.items() if u["region"] in regs), "admin")
    m = ids.get(mid) or ids.get("admin")
    if not m:
        return ""
    return f' <a class="btn btn-2" href="{PATHS[lang]["map"].format(m["slug"][lang])}">{UNIT_MAP_BTN[lang]}</a>'


def fsize(path, lang):
    b = (WEB / path.lstrip("/")).stat().st_size
    m = MAPT[lang]
    return f"{num(b / 1e6, lang, 1)}{NBSP}{m['mb']}" if b >= 1e6 else f"{num(round(b / 1e3), lang)}{NBSP}{m['kb']}"


def map_units(m):
    if m["id"] in MAP_FOCUS:
        return [u for u in UNITS if u["region"] in MAP_FOCUS[m["id"]]]
    return [] if m["id"] == "baku" else UNITS


def map_texts(m, lang):
    n = len(map_units(m)) or 12
    sub = m["subtitle"][lang].replace("{n}", str(n))
    return m["title"][lang], sub, m["desc"][lang].replace("{n}", str(n))


def map_page(m, maps, lang):
    t, mt = T[lang], MAPT[lang]
    alts = {l: PATHS[l]["map"].format(m["slug"][l]) for l in LANGS}
    title, sub, desc = map_texts(m, lang)
    base = f"/maps/{lang}/{m['file'][lang]}"
    year = MAPSPEC["year"]
    alt = mt["img_alt"].format(title=title, year=year)
    dl = (f'<a class="primary" href="{base}.pdf" download><b>PDF</b><span>{mt["pdf"]} · {fsize(base + ".pdf", lang)}</span></a>'
          f'<a href="{base}.png" download><b>PNG</b><span>{mt["png"]} · {fsize(base + ".png", lang)}</span></a>'
          f'<a href="{base}.svg" download><b>SVG</b><span>{mt["svg"]} · {fsize(base + ".svg", lang)}</span></a>')
    units = map_units(m)
    if m["id"] in ("admin", "regions"):
        rows = []
        for s in STATES:
            mem = [u for u in UNITS if u["region"] == s["fips"]]
            head = f'<a href="{region_path(s["fips"], lang)}">{esc(rname(s, lang))}</a>'
            rows.append(f"<li><strong>{head}</strong>: " + ", ".join(
                f'<a href="{unit_path(u["code"], lang)}">{esc(uname(u, lang))}</a>' for u in mem) + "</li>")
        listing = f'<section><h2>{mt["by_region"]}</h2><ul class="src">{"".join(rows)}</ul></section>'
    elif units:
        listing = (f'<section><h2>{mt["units_h"]}</h2><ul class="chips">' + "".join(
            f'<li><a href="{unit_path(u["code"], lang)}">{esc(uname(u, lang))}</a></li>' for u in units) + "</ul></section>")
    else:
        names = json.loads((ROOT / "build" / "maps" / "geo.json").read_text(encoding="utf-8"))["names"][lang]["baku"]
        listing = (f'<section><h2>{mt["baku_h"]}</h2><ul class="chips">' + "".join(
            f'<li><span>{esc(names[b["name"]])}</span></li>' for b in sorted(U["baku_districts"], key=lambda b: -b["population"]))
            + f'</ul><p><a href="{unit_path("AZ-BA", lang)}">{mt["baku_more"]}</a></p></section>')
    srcs = [mt["bound"].format(pub=BOUND_PUB[lang], date=date_l(BOUND.get("date", ""), lang)), mt["ne"]]
    if m["id"] in ("admin", "regions", "karabakh"):
        srcs.append(mt["decree"])
    srcs = [s.replace(" г..", " г.") for s in srcs]
    others = "".join(map_card(o, lang) for o in maps if o["id"] != m["id"])
    body = f"""<header class="hero"><p class="kicker"><a href="{PATHS[lang]['maps']}">{mt['nav']}</a></p>
<h1>{esc(title)}</h1>
<p class="lede">{esc(desc)}</p></header>
<figure class="mapfig"><a href="{base}.png"><img src="{base}.jpg" alt="{esc(alt)}" width="1200" height="848"></a>
<figcaption class="dim">{esc(sub)}, {year}. {mt['fig']}</figcaption></figure>
<section><h2>{mt['dl']}</h2><div class="dl">{dl}</div></section>
<section><h2>{mt['use_h']}</h2><p>{mt['use']}</p><p class="cite">{esc(mt['cite'])}</p>
<p><a href="{map_href(lang)}">{mt['interactive']}</a></p></section>
{listing}
<section><h2>{mt['src_h']}</h2><ul class="src">{"".join(f"<li>{esc(s)}</li>" for s in srcs)}</ul></section>
<section><h2>{mt['other']}</h2><div class="mapgrid">{others}</div></section>"""
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "ImageObject", "name": title, "description": desc, "caption": f"{sub}, {year}",
              "contentUrl": SITE + base + ".png", "thumbnailUrl": SITE + base + ".jpg", "encodingFormat": "image/png",
              "width": 2400, "height": 1697, "inLanguage": HREFLANG[lang], "url": url,
              "license": "https://creativecommons.org/licenses/by/4.0/", "acquireLicensePage": SITE + PATHS[lang]["maps"],
              "creditText": "CenPo (cenpo.com)", "copyrightNotice": "CenPo, CC BY 4.0",
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"},
              "associatedMedia": [{"@type": "MediaObject", "contentUrl": SITE + base + ".pdf", "encodingFormat": "application/pdf"},
                                  {"@type": "MediaObject", "contentUrl": SITE + base + ".svg", "encodingFormat": "image/svg+xml"}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (mt["nav"], PATHS[lang]["maps"]), (title, None)]
    write(alts, lang, page(lang, alts, f"{title} ({year}) · PNG, PDF · CenPo", desc, body, og_image=SITE + base + ".jpg",
                           og_size=(1200, 848), jsonld=jsonld, crumbs=crumbs))


def map_card(m, lang):
    title, sub, _ = map_texts(m, lang)
    base = f"/maps/{lang}/{m['file'][lang]}"
    href = PATHS[lang]["map"].format(m["slug"][lang])
    return (f'<article class="mapcard"><a href="{href}"><img src="{base}.jpg" alt="{esc(title)}" width="1200" height="848" loading="lazy"></a>'
            f'<div class="b"><h2><a href="{href}">{esc(title)}</a></h2><p>{esc(sub)}</p>'
            f'<p class="fmt"><a href="{base}.pdf" download>PDF</a> · <a href="{base}.png" download>PNG</a> · '
            f'<a href="{base}.svg" download>SVG</a></p></div></article>')


def maps_index(maps, lang):
    mt = MAPT[lang]
    alts = {l: PATHS[l]["maps"] for l in LANGS}
    title, desc = MAPSPEC["index"]["title"][lang], MAPSPEC["index"]["desc"][lang]
    body = f"""<header class="hero"><h1>{esc(title)}</h1><p class="lede">{esc(desc)}</p></header>
<div class="mapgrid">{"".join(map_card(m, lang) for m in maps)}</div>
<section><h2>{mt['use_h']}</h2><p>{mt['use']}</p><p class="cite">{esc(mt['cite'])}</p></section>"""
    first = maps[0]
    jsonld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": title, "description": desc, "url": SITE + alts[lang],
              "inLanguage": HREFLANG[lang], "hasPart": [{"@type": "ImageObject", "name": map_texts(m, lang)[0],
              "contentUrl": f"{SITE}/maps/{lang}/{m['file'][lang]}.png", "license": "https://creativecommons.org/licenses/by/4.0/",
              "acquireLicensePage": SITE + alts[lang], "creditText": "CenPo (cenpo.com)"} for m in maps]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (mt["nav"], None)]
    write(alts, lang, page(lang, alts, f"{title} · CenPo", desc, body, og_image=f"{SITE}/maps/{lang}/{first['file'][lang]}.jpg",
                           og_size=(1200, 848), jsonld=jsonld, crumbs=crumbs))


# ---------------------------------------------------------------------------------------------------------------------
# Earthquakes (/az/zelzeleler/, /en/earthquakes/ …): a live list from /api/quakes (functions/api/quakes.js: EMSC-CSEM,
# CC BY 4.0; USGS when EMSC is down) on a map of official boundaries; web/assets/quakes.js draws it in the browser.
QVIEW = (-330, -284, 695, 549)  # Albers km (pipeline/maps_prep.py): the API's area, 37.8–42.6° N and 44.0–51.8° E
RSSC = {"az": "https://seismology.az/az", "en": "https://seismology.az/en", "tr": "https://seismology.az/en",
        "zh": "https://seismology.az/en", "ru": "https://seismology.az/ru"}
FHN_QUAKE = {"az": "https://fhn.gov.az/az/maariflendirme/fovqelade-hallarla-bagli-davranis-qaydalari-t/zelzele",
             "en": "https://fhn.gov.az/en/education/ethical-stand/earthquake",
             "tr": "https://fhn.gov.az/en/education/ethical-stand/earthquake",
             "zh": "https://fhn.gov.az/en/education/ethical-stand/earthquake",
             "ru": "https://fhn.gov.az/ru/obrazovanie/eticeskieorganov-mcs/zemletriasenie"}
QAPI = ("<code>/api/quakes?range=30d</code>", "<code>1y</code>", "<code>10y</code>")
QT = {
    "az": {
        "nav": "Zəlzələlər", "kicker": "Canlı xəritə", "h1": "Azərbaycanda son zəlzələlər",
        "title": "Azərbaycanda son zəlzələlər: canlı xəritə və siyahı · CenPo",
        "desc": "Azərbaycanda və qonşu bölgələrdə son zəlzələlər canlı xəritədə: maqnituda, yer, dərinlik və Bakı vaxtı. "
                "Son 30 gün, son il və son 10 il.",
        "lede": "Azərbaycanda və ətraf bölgələrdə qeydə alınan zəlzələlər: harada, nə vaxt (Bakı vaxtı), hansı maqnituda ilə və nə "
                "dərinlikdə. Siyahı beynəlxalq EMSC kataloqundan avtomatik yenilənir; rəsmi qeydiyyatı Respublika Seysmoloji Xidmət "
                "Mərkəzi aparır.",
        "ranges": {"30d": "Son 30 gün", "1y": "Son il", "10y": "Son 10 il"}, "range_aria": "Dövr",
        "latest": "Son zəlzələ", "bakutime": "Bakı vaxtı", "depth_v": "dərinlik {d} km", "km": "km",
        "th": ["Vaxt (Bakı)", "Maqnituda", "Dərinlik", "Yer", "Mənbə"], "list_h": "Zəlzələlərin siyahısı",
        "age": ["Son 24 saat", "Son 7 gün", "Daha əvvəl"], "size": "Dairənin ölçüsü maqnitudanı göstərir",
        "loading": "Yüklənir…", "empty": "Bu dövrdə qeydə alınmış zəlzələ yoxdur.",
        "error": "Siyahı hazırda yüklənmədi. Bir neçə dəqiqədən sonra yenidən cəhd edin və ya rəsmi saytı açın: seismology.az.",
        "sum": {"30d": "Son 30 gündə maqnitudası 2 və daha çox olan {n} zəlzələ qeydə alınıb.",
                "1y": "Son ildə maqnitudası 3 və daha çox olan {n} zəlzələ qeydə alınıb.",
                "10y": "Son 10 ildə maqnitudası 4 və daha çox olan {n} zəlzələ qeydə alınıb."},
        "strongest": "Ən güclüsü: M{m}, {place}, {date}.", "updated": "Yeniləndi: {t} (Bakı vaxtı). Mənbə: {src}.",
        "ago": {"now": "indicə", "m": "{n} dəqiqə əvvəl", "h": "{n} saat əvvəl", "d": "{n} gün əvvəl"},
        "months": ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avqust", "sentyabr", "oktyabr", "noyabr", "dekabr"],
        "fmt": {"long": "{d} {M} {y}", "short": "{dd}.{mm}.{y}"}, "dec": ",", "kz": "Qazaxıstan",
        "official_h": "Rəsmi məlumat və təhlükəsizlik",
        "official": ['Azərbaycanda zəlzələlərin rəsmi qeydiyyatını Azərbaycan Milli Elmlər Akademiyası nəzdində Respublika Seysmoloji '
                     'Xidmət Mərkəzi aparır: <a href="{rssc}" rel="noopener">seismology.az</a>. Rəsmi maqnituda, vaxt və koordinat '
                     'buradakından fərqlənə bilər.',
                     'Zəlzələ zamanı necə davranmalı: <a href="{fhn}" rel="noopener">Fövqəladə Hallar Nazirliyinin qaydaları</a>. '
                     'Nazirliyin qaynar xətti: <strong>112</strong>.'],
        "src_h": "Mənbə və metod",
        "src": ["Zəlzələlər: EMSC-CSEM (Avropa-Aralıq dənizi Seysmologiya Mərkəzi), SeismicPortal — beynəlxalq açıq kataloq, "
                "lisenziya CC BY 4.0. EMSC cavab verməyəndə: ABŞ Geoloji Xidməti (USGS), ictimai mülkiyyət.",
                "Yer: episentrin düşdüyü şəhər və ya rayon, rəsmi sərhədlərə görə (Ekologiya və Təbii Sərvətlər Nazirliyi); qonşu "
                "ölkələr: Natural Earth. Episentrin yeri bir neçə kilometr dəqiqliklə müəyyən edilir.",
                "Ərazi: 37,8°–42,6° şimal en dairəsi, 44,0°–51,8° şərq uzunluğu (Azərbaycan və qonşu bölgələr). Vaxt: Bakı vaxtı (UTC+4).",
                "Açıq API: {api} (həmçinin {y1}, {y10}), JSON, CORS açıq."],
        "map_aria": "Azərbaycanda və ətraf bölgələrdə zəlzələlərin xəritəsi",
        "noscript": "Canlı siyahı üçün JavaScript lazımdır. Mənbələr: EMSC (seismicportal.eu) və Respublika Seysmoloji Xidmət "
                    "Mərkəzi (seismology.az).",
        "teaser": "Azərbaycanda və ətrafında son zəlzələlər: canlı xəritə, maqnituda, yer və Bakı vaxtı.", "open": "Xəritəyə bax →",
    },
    "en": {
        "nav": "Earthquakes", "kicker": "Live map", "h1": "Latest earthquakes in Azerbaijan",
        "title": "Latest earthquakes in Azerbaijan: live map and list · CenPo",
        "desc": "Recent earthquakes in and around Azerbaijan on a live map: magnitude, place, depth and Baku time. Last 30 days, "
                "last year and last 10 years.",
        "lede": "Earthquakes recorded in and around Azerbaijan: where, when (Baku time), how strong and how deep. The list updates "
                "automatically from the international EMSC catalogue; the official record is kept by the Republican Seismic Survey Center.",
        "ranges": {"30d": "Last 30 days", "1y": "Last year", "10y": "Last 10 years"}, "range_aria": "Period",
        "latest": "Latest earthquake", "bakutime": "Baku time", "depth_v": "depth {d} km", "km": "km",
        "th": ["Time (Baku)", "Magnitude", "Depth", "Place", "Source"], "list_h": "List of earthquakes",
        "age": ["Last 24 hours", "Last 7 days", "Earlier"], "size": "Circle size shows magnitude",
        "loading": "Loading…", "empty": "No earthquakes were recorded in this period.",
        "error": "The list could not be loaded just now. Please try again in a few minutes, or see the official site: seismology.az.",
        "sum": {"30d": ["{n} earthquake of magnitude 2 or more in the last 30 days.", "{n} earthquakes of magnitude 2 or more in the last 30 days."],
                "1y": ["{n} earthquake of magnitude 3 or more in the last year.", "{n} earthquakes of magnitude 3 or more in the last year."],
                "10y": ["{n} earthquake of magnitude 4 or more in the last 10 years.", "{n} earthquakes of magnitude 4 or more in the last 10 years."]},
        "strongest": "Strongest: M{m}, {place}, {date}.", "updated": "Updated {t} (Baku time). Source: {src}.",
        "ago": {"now": "just now", "m": ["{n} minute ago", "{n} minutes ago"], "h": ["{n} hour ago", "{n} hours ago"],
                "d": ["{n} day ago", "{n} days ago"]},
        "months": MONTHS["en"], "mon": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "fmt": {"long": "{d} {M} {y}", "short": "{d} {Mon} {y}"}, "dec": ".", "kz": "Kazakhstan",
        "official_h": "Official information and safety",
        "official": ['Azerbaijan\'s official earthquake record is kept by the Republican Seismic Survey Center of the Azerbaijan National '
                     'Academy of Sciences: <a href="{rssc}" rel="noopener">seismology.az</a>. Its magnitudes, times and locations can '
                     'differ from those shown here.',
                     'What to do in an earthquake: <a href="{fhn}" rel="noopener">guidance of the Ministry of Emergency Situations</a>. '
                     'The ministry\'s hotline: <strong>112</strong>.'],
        "src_h": "Source and method",
        "src": ["Earthquakes: EMSC-CSEM (Euro-Mediterranean Seismological Centre), SeismicPortal — an international open catalogue, "
                "licence CC BY 4.0. When EMSC does not answer: the U.S. Geological Survey (USGS), public domain.",
                "Place: the city or district the epicentre falls in, by official boundaries (Ministry of Ecology and Natural "
                "Resources); neighbouring countries: Natural Earth. Epicentres are located to within a few kilometres.",
                "Area: 37.8°–42.6° N, 44.0°–51.8° E (Azerbaijan and the neighbouring regions). Times: Baku time (UTC+4).",
                "Open API: {api} (also {y1}, {y10}), JSON, CORS open."],
        "map_aria": "Map of earthquakes in and around Azerbaijan",
        "noscript": "The live list needs JavaScript. Sources: EMSC (seismicportal.eu) and the Republican Seismic Survey Center (seismology.az).",
        "teaser": "Latest earthquakes in and around Azerbaijan: a live map with magnitude, place and Baku time.", "open": "See the map →",
    },
    "tr": {
        "nav": "Depremler", "kicker": "Canlı harita", "h1": "Azerbaycan'da son depremler",
        "title": "Azerbaycan'da son depremler: canlı harita ve liste · CenPo",
        "desc": "Azerbaycan ve çevresindeki son depremler canlı haritada: büyüklük, yer, derinlik ve Bakü saati. Son 30 gün, son yıl "
                "ve son 10 yıl.",
        "lede": "Azerbaycan ve çevresinde kaydedilen depremler: nerede, ne zaman (Bakü saati), hangi büyüklükte ve hangi derinlikte. "
                "Liste uluslararası EMSC kataloğundan otomatik güncellenir; resmî kayıtları Cumhuriyet Sismoloji Hizmet Merkezi tutar.",
        "ranges": {"30d": "Son 30 gün", "1y": "Son yıl", "10y": "Son 10 yıl"}, "range_aria": "Dönem",
        "latest": "Son deprem", "bakutime": "Bakü saati", "depth_v": "derinlik {d} km", "km": "km",
        "th": ["Zaman (Bakü)", "Büyüklük", "Derinlik", "Yer", "Kaynak"], "list_h": "Deprem listesi",
        "age": ["Son 24 saat", "Son 7 gün", "Daha önce"], "size": "Dairenin boyutu büyüklüğü gösterir",
        "loading": "Yükleniyor…", "empty": "Bu dönemde kaydedilmiş deprem yok.",
        "error": "Liste şu anda yüklenemedi. Birkaç dakika sonra yeniden deneyin veya resmî siteye bakın: seismology.az.",
        "sum": {"30d": "Son 30 günde büyüklüğü 2 ve üzeri {n} deprem kaydedildi.",
                "1y": "Son yılda büyüklüğü 3 ve üzeri {n} deprem kaydedildi.",
                "10y": "Son 10 yılda büyüklüğü 4 ve üzeri {n} deprem kaydedildi."},
        "strongest": "En güçlüsü: M{m}, {place}, {date}.", "updated": "Güncellendi: {t} (Bakü saati). Kaynak: {src}.",
        "ago": {"now": "az önce", "m": "{n} dakika önce", "h": "{n} saat önce", "d": "{n} gün önce"},
        "months": MONTHS["tr"], "fmt": {"long": "{d} {M} {y}", "short": "{dd}.{mm}.{y}"}, "dec": ",", "kz": "Kazakistan",
        "official_h": "Resmî bilgi ve güvenlik",
        "official": ['Azerbaycan\'da depremlerin resmî kaydını Azerbaycan Millî Bilimler Akademisi\'ne bağlı Cumhuriyet Sismoloji Hizmet '
                     'Merkezi tutar: <a href="{rssc}" rel="noopener">seismology.az</a>. Resmî büyüklük, zaman ve konum burada '
                     'gösterilenden farklı olabilir.',
                     'Deprem sırasında ne yapmalı: <a href="{fhn}" rel="noopener">Olağanüstü Durumlar Bakanlığı\'nın kuralları</a> '
                     '(İngilizce). Bakanlığın acil hattı: <strong>112</strong>.'],
        "src_h": "Kaynak ve yöntem",
        "src": ["Depremler: EMSC-CSEM (Avrupa-Akdeniz Sismoloji Merkezi), SeismicPortal — uluslararası açık katalog, lisans CC BY 4.0. "
                "EMSC yanıt vermediğinde: ABD Jeoloji Araştırmaları Kurumu (USGS), kamu malı.",
                "Yer: depremin merkez üssünün bulunduğu şehir veya rayon, resmî sınırlara göre (Ekoloji ve Doğal Kaynaklar "
                "Bakanlığı); komşu ülkeler: Natural Earth. Merkez üssü birkaç kilometre hassasiyetle belirlenir.",
                "Alan: 37,8°–42,6° K, 44,0°–51,8° D (Azerbaycan ve komşu bölgeler). Saat: Bakü saati (UTC+4).",
                "Açık API: {api} (ayrıca {y1}, {y10}), JSON, CORS açık."],
        "map_aria": "Azerbaycan ve çevresindeki depremlerin haritası",
        "noscript": "Canlı liste için JavaScript gerekir. Kaynaklar: EMSC (seismicportal.eu) ve Cumhuriyet Sismoloji Hizmet Merkezi "
                    "(seismology.az).",
        "teaser": "Azerbaycan ve çevresindeki son depremler: büyüklük, yer ve Bakü saatiyle canlı harita.", "open": "Haritaya bak →",
    },
    "zh": {
        "nav": "地震", "kicker": "实时地图", "h1": "阿塞拜疆最新地震",
        "title": "阿塞拜疆最新地震：实时地图与列表 · CenPo",
        "desc": "阿塞拜疆及周边地区最新地震的实时地图：震级、地点、深度和巴库时间。最近30天、最近一年和最近10年。",
        "lede": "阿塞拜疆及周边地区记录到的地震：发生在哪里、何时（巴库时间）、震级多大、深度多少。列表根据国际EMSC目录自动更新；"
                "官方记录由阿塞拜疆共和国地震服务中心保存。",
        "ranges": {"30d": "最近30天", "1y": "最近一年", "10y": "最近10年"}, "range_aria": "时间范围",
        "latest": "最近一次地震", "bakutime": "巴库时间", "depth_v": "深度{d}公里", "km": "公里",
        "th": ["时间（巴库）", "震级", "深度", "地点", "来源"], "list_h": "地震列表",
        "age": ["最近24小时", "最近7天", "更早"], "size": "圆圈大小表示震级",
        "loading": "加载中…", "empty": "此期间没有记录到地震。",
        "error": "列表暂时无法加载。请几分钟后重试，或访问官方网站：seismology.az。",
        "sum": {"30d": "最近30天共记录到{n}次2级及以上地震。", "1y": "最近一年共记录到{n}次3级及以上地震。",
                "10y": "最近10年共记录到{n}次4级及以上地震。"},
        "strongest": "最强一次：M{m}，{place}，{date}。", "updated": "更新于{t}（巴库时间）。来源：{src}。",
        "ago": {"now": "刚刚", "m": "{n}分钟前", "h": "{n}小时前", "d": "{n}天前"},
        "months": [f"{i}月" for i in range(1, 13)], "fmt": {"long": "{y}年{m}月{d}日", "short": "{y}-{mm}-{dd}"}, "dec": ".",
        "kz": "哈萨克斯坦",
        "official_h": "官方信息与安全",
        "official": ['阿塞拜疆地震的官方记录由阿塞拜疆国家科学院共和国地震服务中心保存：<a href="{rssc}" rel="noopener">seismology.az</a>。'
                     '官方公布的震级、时间和位置可能与此处不同。',
                     '地震时如何应对：<a href="{fhn}" rel="noopener">阿塞拜疆紧急情况部的指南</a>（英文）。紧急情况部热线：<strong>112</strong>。'],
        "src_h": "来源与方法",
        "src": ["地震数据：EMSC-CSEM（欧洲—地中海地震中心）SeismicPortal，国际开放目录，许可CC BY 4.0。EMSC无响应时：美国地质调查局（USGS），公有领域。",
                "地点：震中所在的城市或区，按官方边界（阿塞拜疆生态与自然资源部）；邻国：Natural Earth。震中定位精度约为几公里。",
                "范围：北纬37.8°–42.6°，东经44.0°–51.8°（阿塞拜疆及周边地区）。时间：巴库时间（UTC+4）。",
                "开放API：{api}（另有{y1}、{y10}），JSON，允许跨域访问。"],
        "map_aria": "阿塞拜疆及周边地区地震分布图",
        "noscript": "实时列表需要JavaScript。来源：EMSC（seismicportal.eu）和阿塞拜疆共和国地震服务中心（seismology.az）。",
        "teaser": "阿塞拜疆及周边地区最新地震：显示震级、地点和巴库时间的实时地图。", "open": "查看地图 →",
    },
    "ru": {
        "nav": "Землетрясения", "kicker": "Карта онлайн", "h1": "Последние землетрясения в Азербайджане",
        "title": "Последние землетрясения в Азербайджане: карта и список онлайн · CenPo",
        "desc": "Последние землетрясения в Азербайджане и соседних регионах на карте онлайн: магнитуда, место, глубина и бакинское "
                "время. За 30 дней, за год и за 10 лет.",
        "lede": "Землетрясения, зарегистрированные в Азербайджане и вокруг него: где, когда (по бакинскому времени), какой магнитуды "
                "и на какой глубине. Список обновляется автоматически по международному каталогу EMSC; официальный учёт ведёт "
                "Республиканский центр сейсмологической службы.",
        "ranges": {"30d": "30 дней", "1y": "Год", "10y": "10 лет"}, "range_aria": "Период",
        "latest": "Последнее землетрясение", "bakutime": "по бакинскому времени", "depth_v": "глубина {d} км", "km": "км",
        "th": ["Время (Баку)", "Магнитуда", "Глубина", "Место", "Источник"], "list_h": "Список землетрясений",
        "age": ["Последние 24 часа", "Последние 7 дней", "Раньше"], "size": "Размер круга — магнитуда",
        "loading": "Загрузка…", "empty": "За этот период землетрясений не зарегистрировано.",
        "error": "Список сейчас не загрузился. Попробуйте через несколько минут или откройте официальный сайт: seismology.az.",
        "sum": {r: [f"{p} зарегистрировано {{n}} {w} магнитудой {m} и выше." for w in ("землетрясение", "землетрясения", "землетрясений")]
                for r, p, m in (("30d", "За последние 30 дней", 2), ("1y", "За последний год", 3), ("10y", "За последние 10 лет", 4))},
        "strongest": "Сильнейшее: M{m}, {place}, {date}.", "updated": "Обновлено в {t} (по бакинскому времени). Источник: {src}.",
        "ago": {"now": "только что", "m": ["{n} минуту назад", "{n} минуты назад", "{n} минут назад"],
                "h": ["{n} час назад", "{n} часа назад", "{n} часов назад"], "d": ["{n} день назад", "{n} дня назад", "{n} дней назад"]},
        "months": MONTHS["ru"], "fmt": {"long": "{d} {M} {y}", "short": "{dd}.{mm}.{y}"}, "dec": ",", "kz": "Казахстан",
        "official_h": "Официальная информация и безопасность",
        "official": ['Официальный учёт землетрясений в Азербайджане ведёт Республиканский центр сейсмологической службы при '
                     'Национальной академии наук Азербайджана: <a href="{rssc}" rel="noopener">seismology.az</a>. Официальные '
                     'магнитуда, время и координаты могут отличаться от приведённых здесь.',
                     'Как действовать при землетрясении: <a href="{fhn}" rel="noopener">правила Министерства по чрезвычайным '
                     'ситуациям</a>. Горячая линия министерства: <strong>112</strong>.'],
        "src_h": "Источник и метод",
        "src": ["Землетрясения: EMSC-CSEM (Европейско-Средиземноморский сейсмологический центр), SeismicPortal — международный "
                "открытый каталог, лицензия CC BY 4.0. Если EMSC не отвечает — Геологическая служба США (USGS), общественное достояние.",
                "Место: город или район, в котором находится эпицентр, по официальным границам (Министерство экологии и природных "
                "ресурсов); соседние страны — Natural Earth. Эпицентр определяется с точностью до нескольких километров.",
                "Территория: 37,8°–42,6° с. ш., 44,0°–51,8° в. д. (Азербайджан и соседние регионы). Время — бакинское (UTC+4).",
                "Открытый API: {api} (также {y1}, {y10}), JSON, CORS открыт."],
        "map_aria": "Карта землетрясений в Азербайджане и соседних регионах",
        "noscript": "Для списка онлайн нужен JavaScript. Источники: EMSC (seismicportal.eu) и Республиканский центр сейсмологической "
                    "службы (seismology.az).",
        "teaser": "Последние землетрясения в Азербайджане и рядом: карта онлайн с магнитудой, местом и бакинским временем.",
        "open": "Открыть карту →",
    },
}
QMIN = {"30d": 2, "1y": 3, "10y": 4}


@functools.lru_cache(maxsize=1)
def geo():
    """build/maps/geo.json (pipeline/maps_prep.py): official boundaries in the maps' Albers projection, km."""
    return json.loads((ROOT / "build" / "maps" / "geo.json").read_text(encoding="utf-8"))


def quakes_ready():
    try:
        return bool(geo().get("towns"))
    except FileNotFoundError:
        return False


def quake_svg(lang):
    """The page's base map: official boundaries of the 75 units (each a path with its code, so the script can name the
    district an epicentre falls in), neighbouring countries, lakes, a few towns (ETSN's points) and labels."""
    g, q = geo(), QT[lang]
    names = g["names"][lang]
    x0, y0, w, h = QVIEW
    nb = "".join(f'<path data-c="{c["id"]}" d="{c["dq"]}"/>' for c in g["countries"])
    az = "".join(f'<path data-c="{u["code"]}" d="{u["dq"]}"/>' for u in g["units"])
    lk = "".join(f'<path d="{l["dq"]}"/>' for l in g["lakes"])
    lb = [f'<text class="lb-n" x="{g["places"][p][0][0]}" y="{g["places"][p][0][1]}">{esc(names["places"][p])}</text>'
          for p in ("ru", "ge", "am", "ir", "tr")]
    sx, sy = g["places"]["sea"][0]
    lb.append(f'<text class="lb-s" x="{sx}" y="{sy}">{esc(names["places"]["sea"])}</text>')
    for t in g["towns"]:
        x, y = t["xy"]
        lb.append(f'<circle class="town" cx="{x}" cy="{y}" r="1.8"/>'
                  f'<text class="lb-t" x="{x}" y="{y}" dx=".5em" dy=".35em">{esc(names["units"][t["code"]])}</text>')
    return (f'<svg id="qmap" viewBox="{x0} {y0} {w} {h}" role="img" aria-label="{esc(q["map_aria"])}">'
            f'<rect class="sea" x="{x0}" y="{y0}" width="{w}" height="{h}"/><g class="nb">{nb}</g><g class="az">{az}</g>'
            f'<g class="lk">{lk}</g><path class="ol" d="{g["outline"]["dq"]}"/><g class="lb">{"".join(lb)}</g>'
            f'<g id="qdots"></g></svg>')


def quakes_text(lang):
    """Strings and names for web/assets/quakes.js."""
    q = QT[lang]
    g = geo()
    places = dict(g["names"][lang]["places"])
    places["kz"] = q["kz"]
    keep = ("ranges", "latest", "bakutime", "depth_v", "km", "age", "loading", "empty", "error", "sum", "strongest", "updated",
            "ago", "months", "mon", "fmt", "dec")
    out = {k: q[k] for k in keep if k in q}
    out["units"] = {u["code"]: ufull(u, lang) for u in UNITS}
    out["places"] = places
    out["lang"] = lang
    return json.dumps(out, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def quakes_teaser(lang):
    if not quakes_ready():
        return ""
    q = QT[lang]
    return f'<section><h2><a href="{PATHS[lang]["quakes"]}">{q["nav"]}</a></h2><p>{esc(q["teaser"])} <a href="{PATHS[lang]["quakes"]}">{q["open"]}</a></p></section>'


def quakes_page(lang):
    q = QT[lang]
    alts = {l: PATHS[l]["quakes"] for l in LANGS}
    bar = "".join(f'<button type="button" data-r="{r}" aria-pressed="{"true" if r == "30d" else "false"}">{esc(q["ranges"][r])} '
                  f'<small>M{QMIN[r]}+</small></button>' for r in ("30d", "1y", "10y"))
    legend = ("".join(f'<span class="a{i}"><i></i>{esc(q["age"][i])}</span>' for i in range(3))
              + f'<span class="sz"><i class="s1"></i><i class="s2"></i><i class="s3"></i>{esc(q["size"])}</span>')
    th = "".join(f'<th{" class=\"n\"" if i in (1, 2) else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(q["th"]))
    off = "".join(f"<p>{p.format(rssc=RSSC[lang], fhn=FHN_QUAKE[lang])}</p>" for p in q["official"])
    src = "".join(f"<li>{esc(s) if '{api}' not in s else esc(s).format(api=QAPI[0], y1=QAPI[1], y10=QAPI[2])}</li>" for s in q["src"])
    body = f"""<header class="hero"><p class="kicker"><span class="live">{esc(q['kicker'])}</span></p>
<h1>{esc(q['h1'])}</h1>
<p class="lede">{esc(q['lede'])}</p></header>
<div class="qwrap">
<figure class="qfig">
<div class="qbar" role="group" aria-label="{esc(q['range_aria'])}">{bar}</div>
<div class="qmapbox">{quake_svg(lang)}<div class="qtip" id="qtip" hidden></div></div>
<figcaption class="qleg">{legend}</figcaption>
</figure>
<aside class="qside">
<div class="card qlatest"><div class="l">{esc(q['latest'])}</div><div class="v" id="qlm">…</div><div class="qp" id="qlp"></div><div class="d" id="qld">{esc(q['loading'])}</div></div>
<p id="qsum" class="qsum"></p>
<p id="qupd" class="dim qupd"></p>
<noscript><p class="note">{esc(q['noscript'])}</p></noscript>
</aside>
</div>
<section><h2>{esc(q['list_h'])}</h2><div class="tbl"><table class="qtable"><thead><tr>{th}</tr></thead>
<tbody id="qrows"><tr><td colspan="5" class="dim">{esc(q['loading'])}</td></tr></tbody></table></div></section>
<section><h2>{esc(q['official_h'])}</h2>{off}</section>
<section><h2>{esc(q['src_h'])}</h2><ul class="src">{src}</ul></section>
<script type="application/json" id="qtext">{quakes_text(lang)}</script>
<script src="/assets/quakes.js" defer></script>"""
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": q["h1"], "description": q["desc"] + " " + q["src"][0],
              "url": url, "inLanguage": HREFLANG[lang], "isAccessibleForFree": True,
              "license": "https://creativecommons.org/licenses/by/4.0/",
              "creator": {"@type": "Organization", "name": "EMSC-CSEM (Euro-Mediterranean Seismological Centre)", "url": "https://www.emsc-csem.org"},
              "publisher": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"},
              "isBasedOn": "https://www.seismicportal.eu",
              "spatialCoverage": {"@type": "Place", "geo": {"@type": "GeoShape", "box": "37.8 44.0 42.6 51.8"}},
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json",
                                "contentUrl": f"{SITE}/api/quakes?range={r}"} for r in ("30d", "1y", "10y")]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (q["nav"], None)]
    write(alts, lang, page(lang, alts, q["title"], q["desc"], body, jsonld=jsonld, crumbs=crumbs))


# ---------------------------------------------------------------------------------------------------------------------
# Industry and education map (/az/senaye-ve-tehsil/, /en/industry-and-education/ …): the 10 industrial parks of the Ministry of
# Economy's list and the civilian higher-education institutions of the Ministry of Science and Education's lists, on the official
# boundaries; one switch between the two views. Places are shown at city or district level (not the building); no sizes, because
# per-institution student numbers and company turnover are not official data. Military and special-purpose institutions are left out.
LAY = json.loads((Path(__file__).resolve().parent / "layers.json").read_text(encoding="utf-8"))
LAY_SLUG = {"az": "senaye-ve-tehsil", "en": "industry-and-education", "tr": "sanayi-ve-egitim", "zh": "industry-and-education", "ru": "industry-and-education"}
PARK_NAMES = {
    "sumgait": {"az": "Sumqayıt Sənaye Parkı", "en": "Sumgait Industrial Park", "tr": "Sumqayıt Sanayi Parkı", "zh": "苏姆盖特工业园区", "ru": "Сумгаитский индустриальный парк"},
    "balakhani": {"az": "Balaxanı Sənaye Parkı", "en": "Balakhani Industrial Park", "tr": "Balahanı Sanayi Parkı", "zh": "巴拉哈尼工业园区", "ru": "Балаханский индустриальный парк"},
    "garadagh": {"az": "Qaradağ Sənaye Parkı", "en": "Garadagh Industrial Park", "tr": "Karadağ Sanayi Parkı", "zh": "加拉达格工业园区", "ru": "Гарадагский индустриальный парк"},
    "mingachevir": {"az": "Mingəçevir Sənaye Parkı", "en": "Mingachevir Industrial Park", "tr": "Mingeçevir Sanayi Parkı", "zh": "明盖恰乌尔工业园区", "ru": "Мингячевирский индустриальный парк"},
    "pirallahi": {"az": "Pirallahı Sənaye Parkı", "en": "Pirallahi Industrial Park", "tr": "Pirallahı Sanayi Parkı", "zh": "皮拉拉希工业园区", "ru": "Пираллахинский индустриальный парк"},
    "aghdam": {"az": "Ağdam Sənaye Parkı", "en": "Aghdam Industrial Park", "tr": "Ağdam Sanayi Parkı", "zh": "阿格达姆工业园区", "ru": "Агдамский индустриальный парк"},
    "araz": {"az": "Araz Vadisi İqtisadi Zonası Sənaye Parkı", "en": "Araz Valley Economic Zone Industrial Park", "tr": "Aras Vadisi Ekonomik Bölgesi Sanayi Parkı",
             "zh": "阿拉兹河谷经济区工业园区", "ru": "Индустриальный парк Экономической зоны «Долина Аракса»"},
    "hajigabul": {"az": "Hacıqabul Sənaye Parkı", "en": "Hajigabul Industrial Park", "tr": "Hacıkabul Sanayi Parkı", "zh": "哈吉卡布勒工业园区", "ru": "Гаджигабульский индустриальный парк"},
    "nakhchivan": {"az": "Naxçıvan Sənaye Parkı", "en": "Nakhchivan Industrial Park", "tr": "Nahçıvan Sanayi Parkı", "zh": "纳希切万工业园区", "ru": "Нахичеванский индустриальный парк"},
    "west": {"az": "Qərb Sənaye Parkı", "en": "West Industrial Park", "tr": "Batı Sanayi Parkı", "zh": "西部工业园区", "ru": "Западный индустриальный парк"},
}
LAYT = {
    "az": {"nav": "Sənaye və təhsil xəritəsi", "kicker": "Rəsmi siyahılar", "h1": "Sənaye parkları və ali təhsil müəssisələri xəritədə",
           "title": "Azərbaycanın sənaye parkları və universitetləri xəritədə · CenPo",
           "desc": "Azərbaycanın 10 sənaye parkı və 42 mülki ali təhsil müəssisəsi rəsmi sərhədlər üzərində: iki rejim, rəsmi siyahılar, mənbə və yoxlama tarixi ilə.",
           "lede": "İki rejim: sənaye parkları (İqtisadiyyat Nazirliyinin siyahısı) və ali təhsil müəssisələri (Elm və Təhsil Nazirliyinin siyahıları). Yer şəhər və ya rayon səviyyəsində göstərilir, bina üzrə yox. Ölçü göstərilmir: müəssisələr üzrə tələbə sayı və şirkət dövriyyəsi rəsmi dərc olunmur.",
           "modes": ["Sənaye parkları", "Ali təhsil"], "count": ["{n} sənaye parkı", "{n} ali təhsil müəssisəsi"], "map_aria": "Sənaye parkları və ali təhsil müəssisələri olan şəhər və rayonlar",
           "kinds": {"state": "Elm və Təhsil Nazirliyi", "other": "Digər nazirlik və komitələr", "private": "Özəl"},
           "th_i": ["Sənaye parkı", "Yer", "Yaranma ili", "Rezident (fəaliyyət göstərən)", "Sahə, ha", "Fərman"], "th_e": ["Müəssisə", "Yer", "Tabelik", "Ünvan"],
           "place_unknown": "yer rəsmi səhifədə göstərilməyib", "west_places": "Gəncə şəhəri və Şəmkir rayonu",
           "notes_h": "Qeydlər", "notes": ["Hərbi və xüsusi təyinatlı ali məktəblər göstərilmir.", "Regional filiallar göstərilmir, yalnız əsas müəssisələr.",
                   "Yerlər rəsmi siyahıdakı şəhər və ya rayona görədir; Bakıda parklar rayonu ilə, universitetlər isə ünvanı ilə yazılır.",
                   "Rəsmi səhifələr: {src}. Açıq data: {json}."], "checked": "Siyahılar {d} tarixində rəsmi saytlarla yoxlanıb.",
           "teaser": "Sənaye parkları və ali təhsil müəssisələri: rəsmi siyahılar, iki rejimli xəritə.", "open": "Xəritəyə bax →", "inbaku": "Bakı"},
    "en": {"nav": "Industry and education map", "kicker": "Official lists", "h1": "Industrial parks and universities on the map",
           "title": "Azerbaijan's industrial parks and universities on the map · CenPo",
           "desc": "Azerbaijan's 10 industrial parks and 42 civilian higher-education institutions on official boundaries: two views, official lists, with source and check date.",
           "lede": "Two views: industrial parks (Ministry of Economy's list) and higher-education institutions (Ministry of Science and Education's lists). Places are shown at city or district level, not at the building. No sizes are shown: student numbers per institution and company turnover are not official data.",
           "modes": ["Industrial parks", "Higher education"], "count": ["{n} industrial parks", "{n} higher-education institutions"], "map_aria": "Cities and districts with industrial parks and higher-education institutions",
           "kinds": {"state": "Ministry of Science and Education", "other": "Other ministries and committees", "private": "Private"},
           "th_i": ["Industrial park", "Place", "Established", "Residents (operating)", "Area, ha", "Decree"], "th_e": ["Institution", "Place", "Subordination", "Address"],
           "place_unknown": "place not given on the official page", "west_places": "Ganja city and Shamkir district",
           "notes_h": "Notes", "notes": ["Military and special-purpose institutions are not shown.", "Regional branches are not shown, only the main institutions.",
                   "Places follow the city or district of the official list; in Baku parks are given by district, universities by address.",
                   "Official pages: {src}. Open data: {json}."], "checked": "Lists checked against the official sites on {d}.",
           "teaser": "Industrial parks and higher-education institutions: official lists, a map with two views.", "open": "See the map →", "inbaku": "Baku"},
    "tr": {"nav": "Sanayi ve eğitim haritası", "kicker": "Resmî listeler", "h1": "Sanayi parkları ve yükseköğretim kurumları haritada",
           "title": "Azerbaycan'ın sanayi parkları ve üniversiteleri haritada · CenPo",
           "desc": "Azerbaycan'ın 10 sanayi parkı ve 42 sivil yükseköğretim kurumu resmî sınırlar üzerinde: iki görünüm, resmî listeler, kaynak ve kontrol tarihiyle.",
           "lede": "İki görünüm: sanayi parkları (Ekonomi Bakanlığı listesi) ve yükseköğretim kurumları (Bilim ve Eğitim Bakanlığı listeleri). Yerler şehir veya rayon düzeyinde gösterilir, bina düzeyinde değil. Büyüklük gösterilmez: kurum bazında öğrenci sayısı ve şirket cirosu resmî veri olarak yayımlanmaz.",
           "modes": ["Sanayi parkları", "Yükseköğretim"], "count": ["{n} sanayi parkı", "{n} yükseköğretim kurumu"], "map_aria": "Sanayi parkı ve yükseköğretim kurumu bulunan şehir ve rayonlar",
           "kinds": {"state": "Bilim ve Eğitim Bakanlığı", "other": "Diğer bakanlık ve komiteler", "private": "Özel"},
           "th_i": ["Sanayi parkı", "Yer", "Kuruluş yılı", "Rezident (faal)", "Alan, ha", "Kararname"], "th_e": ["Kurum", "Yer", "Bağlılık", "Adres"],
           "place_unknown": "yer resmî sayfada belirtilmemiş", "west_places": "Gence şehri ve Şemkir rayonu",
           "notes_h": "Notlar", "notes": ["Askerî ve özel amaçlı kurumlar gösterilmez.", "Bölgesel şubeler gösterilmez, yalnızca ana kurumlar.",
                   "Yerler resmî listedeki şehir veya rayona göredir; Bakü'de parklar rayonuyla, üniversiteler adresiyle yazılır.",
                   "Resmî sayfalar: {src}. Açık veri: {json}."], "checked": "Listeler {d} tarihinde resmî sitelerle kontrol edildi.",
           "teaser": "Sanayi parkları ve yükseköğretim kurumları: resmî listeler, iki görünümlü harita.", "open": "Haritaya bak →", "inbaku": "Bakü"},
    "zh": {"nav": "工业与教育地图", "kicker": "官方名单", "h1": "工业园区与高等院校地图",
           "title": "阿塞拜疆工业园区与大学地图 · CenPo",
           "desc": "阿塞拜疆的10个工业园区和42所民用高等院校，标在官方边界上：两种视图，官方名单，注明来源和核对日期。",
           "lede": "两种视图：工业园区（经济部名单）和高等院校（科学与教育部名单）。地点只标到城市或区一级，不标到具体建筑。不显示规模：各院校的学生人数和企业营业额不属于官方公布数据。",
           "modes": ["工业园区", "高等教育"], "count": ["{n}个工业园区", "{n}所高等院校"], "map_aria": "设有工业园区和高等院校的城市和区",
           "kinds": {"state": "科学与教育部", "other": "其他部委和委员会", "private": "私立"},
           "th_i": ["工业园区", "地点", "成立年份", "入驻企业（运营中）", "面积（公顷）", "总统令"], "th_e": ["院校", "地点", "隶属", "地址"],
           "place_unknown": "官方页面未注明地点", "west_places": "占贾市和沙姆基尔区",
           "notes_h": "说明", "notes": ["不显示军事和特殊用途院校。", "不显示地区分校，只显示主校。",
                   "地点依官方名单中的城市或区；在巴库，园区按区标注，大学按地址标注。",
                   "官方页面：{src}。开放数据：{json}。"], "checked": "名单已于{d}与官方网站核对。",
           "teaser": "工业园区和高等院校：官方名单，两种视图的地图。", "open": "查看地图 →", "inbaku": "巴库"},
    "ru": {"nav": "Карта промышленности и образования", "kicker": "Официальные списки", "h1": "Индустриальные парки и вузы на карте",
           "title": "Индустриальные парки и университеты Азербайджана на карте · CenPo",
           "desc": "10 индустриальных парков и 42 гражданских вуза Азербайджана на официальных границах: два режима, официальные списки, с источником и датой проверки.",
           "lede": "Два режима: индустриальные парки (список Министерства экономики) и вузы (списки Министерства науки и образования). Места показаны на уровне города или района, а не здания. Размеры не показаны: число студентов по вузам и оборот компаний не являются официальными данными.",
           "modes": ["Индустриальные парки", "Высшее образование"], "count": ["Индустриальных парков: {n}", "Вузов: {n}"], "map_aria": "Города и районы с индустриальными парками и вузами",
           "kinds": {"state": "Министерство науки и образования", "other": "Другие министерства и комитеты", "private": "Частные"},
           "th_i": ["Индустриальный парк", "Место", "Год создания", "Резиденты (действующие)", "Площадь, га", "Указ"], "th_e": ["Учреждение", "Место", "Подчинение", "Адрес"],
           "place_unknown": "место на официальной странице не указано", "west_places": "город Гянджа и Шамкирский район",
           "notes_h": "Примечания", "notes": ["Военные вузы и вузы специального назначения не показаны.", "Региональные филиалы не показаны, только основные учреждения.",
                   "Места даны по городу или району из официального списка; в Баку парки указаны по району, вузы по адресу.",
                   "Официальные страницы: {src}. Открытые данные: {json}."], "checked": "Списки проверены по официальным сайтам {d}.",
           "teaser": "Индустриальные парки и вузы: официальные списки, карта с двумя режимами.", "open": "Смотреть карту →", "inbaku": "Баку"},
}


def lay_ready():
    try:
        return bool(geo().get("units"))
    except FileNotFoundError:
        return False


def lay_places(it, lang):
    if it["id"] == "west":
        return LAYT[lang]["west_places"]
    if it["id"] == "araz":
        return LAYT[lang]["place_unknown"]
    nm = geo()["names"][lang]["units"][it["unit"]]
    if it["unit"] == "AZ-BA" and it.get("district"):
        d = {"Sabunçu": {"az": "Sabunçu", "en": "Sabunchu", "tr": "Sabunçu", "zh": "萨布恩楚", "ru": "Сабунчи"},
             "Qaradağ": {"az": "Qaradağ", "en": "Garadagh", "tr": "Karadağ", "zh": "加拉达格", "ru": "Гарадаг"},
             "Pirallahı": {"az": "Pirallahı", "en": "Pirallahi", "tr": "Pirallahı", "zh": "皮拉拉希", "ru": "Пираллахи"}}[it["district"]][lang]
        return f"{nm}, {d}"
    return nm


def lay_markers(lang):
    """Two groups of bubbles at the label point of each city or district, one per view; count inside when more than one."""
    g = geo()
    pos = {u["code"]: u["label"] for u in g["units"]}
    pos["AZ-ABS"] = [174.33, -35.18]  # Xırdalan (the university's city); the label point of Abşeron district lies far inland
    nm = g["names"][lang]["units"]
    out = []
    ind, edu = {}, {}
    for it in LAY["industry"]["items"]:
        for u in (it["unit"] if isinstance(it["unit"], list) else [it["unit"]] if it["unit"] else []):
            ind.setdefault(u, []).append(PARK_NAMES[it["id"]][lang])
    for n, u, k, a in LAY["education"]["items"]:
        edu.setdefault(u, []).append(n)
    for cls, grp in (("ind", ind), ("edu", edu)):
        s = []
        for u, names in sorted(grp.items(), key=lambda kv: -len(kv[1])):
            x, y = pos[u]
            r = 4.5 + 2.4 * len(names) ** 0.5
            tip = esc(nm[u] + ": " + "; ".join(names))
            s.append(f'<g class="mk"><title>{tip}</title><circle cx="{x}" cy="{y}" r="{r:.1f}"/>'
                     + (f'<text x="{x}" y="{y}" dy=".35em">{len(names)}</text>' if len(names) > 1 else "") + "</g>")
        out.append(f'<g class="lyr lyr-{cls}"{" hidden" if cls == "edu" else ""}>{"".join(s)}</g>')
    return "".join(out)


def lay_teaser(lang):
    t = LAYT[lang]
    return f'<section><h2><a href="{PATHS[lang]["layers"]}">{t["nav"]}</a></h2><p>{esc(t["teaser"])} <a href="{PATHS[lang]["layers"]}">{t["open"]}</a></p></section>'


def layers_page(lang):
    t = LAYT[lang]
    alts = {l: PATHS[l]["layers"] for l in LANGS}
    nm = geo()["names"][lang]["units"]
    svg = quake_svg(lang).replace('id="qmap"', 'id="lmap"').replace('<g id="qdots"></g>', lay_markers(lang))
    ni, ne = len(LAY["industry"]["items"]), len(LAY["education"]["items"])
    bar = "".join(f'<button type="button" data-m="{m}" aria-pressed="{"true" if i == 0 else "false"}">{esc(t["modes"][i])} <small>{n}</small></button>'
                  for i, (m, n) in enumerate((("ind", ni), ("edu", ne))))
    th_i = "".join(f'<th{" class=\"n\"" if i in (2, 3, 4) else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(t["th_i"]))
    rows_i = []
    for it in LAY["industry"]["items"]:
        res = f'{it["residents"]} ({it["operating"]})' if it.get("residents") is not None else "–"
        rows_i.append(f'<tr><td>{esc(PARK_NAMES[it["id"]][lang])}</td><td>{esc(lay_places(it, lang))}</td><td class="n">{it["year"]}</td>'
                      f'<td class="n">{res}</td><td class="n">{it.get("area_ha", "–")}</td><td class="n">{esc(it["decree"])}</td></tr>')
    th_e = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["th_e"])
    rows_e = "".join(f'<tr><td>{esc(n)}</td><td>{esc(nm[u])}</td><td>{esc(t["kinds"][k])}</td><td>{esc(a)}</td></tr>'
                     for n, u, k, a in LAY["education"]["items"])
    srcs = [LAY["industry"]["source"]] + LAY["education"]["sources"]
    src_links = "; ".join(f'<a href="{s["url"]}" rel="noopener">{esc(s["name"])}</a>' for s in srcs)
    notes = "".join("<li>" + (esc(n).replace("{src}", src_links).replace("{json}", '<a href="/data/industry.json"><code>/data/industry.json</code></a>, '
                    '<a href="/data/education.json"><code>/data/education.json</code></a>') if "{src}" in n else esc(n)) + "</li>" for n in t["notes"])
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1><p class="lede">{esc(t['lede'])}</p>
<p class="dim">{esc(t['checked'].format(d=date_l(LAY['checked'], lang)))}</p></header>
<div class="lwrap"><div class="qbar" role="group" id="lbar">{bar}</div>
<div class="qmapbox">{svg}</div></div>
<section id="lt-ind"><h2>{esc(t['modes'][0])}</h2><div class="tbl"><table><thead><tr>{th_i}</tr></thead><tbody>{"".join(rows_i)}</tbody></table></div></section>
<section id="lt-edu" hidden><h2>{esc(t['modes'][1])}</h2><div class="tbl"><table><thead><tr>{th_e}</tr></thead><tbody>{rows_e}</tbody></table></div></section>
<section><h2>{esc(t['notes_h'])}</h2><ul class="src">{notes}</ul></section>
<script src="/assets/layers.js" defer></script>"""
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": t["desc"], "url": url, "inLanguage": HREFLANG[lang],
              "isAccessibleForFree": True, "license": "https://creativecommons.org/licenses/by/4.0/", "spatialCoverage": "Azerbaijan",
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": "2026-12-06",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/industry.json"},
                               {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/education.json"}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], None)]
    write(alts, lang, page(lang, alts, t["title"], t["desc"], body, jsonld=jsonld, crumbs=crumbs))


def write_layers_json():
    g = geo()["names"]
    ind = [{"id": i["id"], "name": {l: PARK_NAMES[i["id"]][l] for l in ("az", "en")}, "unit": i["unit"], "district": i.get("district"),
            "established": i["year"], "residents": i.get("residents"), "operating": i.get("operating"), "area_ha": i.get("area_ha"),
            "decree_date": i["decree"], "tag": "official"} for i in LAY["industry"]["items"]]
    edu = [{"name": n, "unit": u, "unit_name": g["az"]["units"][u], "type": k, "address": a, "tag": "official"} for n, u, k, a in LAY["education"]["items"]]
    common = {"checked": LAY["checked"], "license": "CC BY 4.0", "note": LAY["note"]}
    (DATA / "industry.json").write_text(json.dumps({"title": "CenPo: industrial parks of Azerbaijan", **common, "source": LAY["industry"]["source"], "items": ind},
                                                   ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (DATA / "education.json").write_text(json.dumps({"title": "CenPo: civilian higher-education institutions of Azerbaijan", **common,
                                                     "sources": LAY["education"]["sources"], "items": edu}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# Register of key laws and documents (/az/qanunlar/, /en/laws/ …): links to the official texts on e-qanun.az (Ministry of Justice),
# not copies of them: a copy goes out of date at the next amendment, the official database is the authoritative and current text.
# pipeline/laws.json is the source; every entry was opened on the official page on the check date; web/data/laws.json is the open copy.
LAW = json.loads((Path(__file__).resolve().parent / "laws.json").read_text(encoding="utf-8"))
LAW_SLUG = {"az": "qanunlar", "en": "laws", "tr": "yasalar", "zh": "laws", "ru": "laws"}
LAWT = {
    "az": {"nav": "Əsas qanunlar", "kicker": "Rəsmi mətnlərə keçidlər", "h1": "Azərbaycanın əsas qanunları və sənədləri",
           "title": "Azərbaycanın əsas qanunları və sənədləri: rəsmi mətnlərə keçidlər · CenPo",
           "desc": "İnvestisiya, vergi, torpaq, maliyyə, xüsusi zonalar və rəqəmsal sahə üzrə əsas qanunlar: nömrə, qəbul tarixi, status və rəsmi mətnə keçid.",
           "lede": "Bu, qanunların surəti deyil, rəsmi mətnlərin siyahısıdır. Hər qanunun cari və etibarlı mətni rəsmi bazada (e-qanun.az, Ədliyyə Nazirliyi) saxlanır; surət növbəti dəyişiklikdə köhnəlir. Burada ad, nömrə, tarix və yoxlanmış status var.",
           "areas": {"basic": "Əsas qanunvericilik", "investment": "İnvestisiya və sahibkarlıq", "tax": "Vergi", "property": "Torpaq və əmlak", "finance": "Maliyyə", "zones": "Xüsusi zonalar", "digital": "Rəqəmsal sahə", "trade": "Gömrük və ticarət", "ip": "Əqli mülkiyyət", "karabakh": "Böyük Qayıdış"},
           "types": {"constitution": "Konstitusiya", "code": "Məcəllə", "law": "Qanun", "decree": "Fərman", "order": "Sərəncam"},
           "status": {"inforce": "Qüvvədədir", "unchecked": "e-qanun-da yoxlanmayıb"}, "th": ["Rəsmi ad", "İngiliscə ad", "Növ", "Nömrə", "Tarix", "Status", "Mətn"],
           "open": "Rəsmi mətn", "checked": "Siyahı {d} tarixində rəsmi səhifələrlə yoxlanıb.", "date_ref": "referendum",
           "notes_h": "Qeydlər", "notes": ["«Qüvvədədir» statusu həmin tarixdə e-qanun.az səhifəsində göstərilən statusdur. «e-qanun-da yoxlanmayıb» olan sənədlərin mətni parlamentin və ya nazirliyin saytından verilib.",
                   "Tarix qanunun qəbul tarixidir, sonrakı dəyişikliklər nəzərə alınmayıb: cari redaksiya üçün rəsmi mətnə baxın.",
                   "Siyahıya yalnız rəsmi səhifədə təsdiqlənmiş sənədlər daxildir. {nl}", "CenPo hüquqi məsləhət vermir. Açıq data: {json}."],
           "teaser": "Əsas qanunlar: nömrə, tarix, status və rəsmi mətnə keçid.", "open_p": "Siyahıya bax →"},
    "en": {"nav": "Key laws", "kicker": "Links to official texts", "h1": "Azerbaijan's key laws and documents",
           "title": "Azerbaijan's key laws and documents: links to the official texts · CenPo",
           "desc": "Key laws on investment, tax, land, finance, special zones and the digital sector: number, adoption date, status and a link to the official text.",
           "lede": "This is a register of official texts, not a copy of the laws. The current and authoritative text of each law is kept in the official database (e-qanun.az, Ministry of Justice); a copy goes out of date at the next amendment. Here: title, number, date and the status we checked.",
           "areas": {"basic": "Basic legislation", "investment": "Investment and business", "tax": "Tax", "property": "Land and property", "finance": "Finance", "zones": "Special zones", "digital": "Digital sector", "trade": "Customs and trade", "ip": "Intellectual property", "karabakh": "Great Return"},
           "types": {"constitution": "Constitution", "code": "Code", "law": "Law", "decree": "Decree", "order": "Order"},
           "status": {"inforce": "In force", "unchecked": "not checked on e-qanun"}, "th": ["Official title", "English title", "Type", "Number", "Date", "Status", "Text"],
           "open": "Official text", "checked": "Register checked against the official pages on {d}.", "date_ref": "referendum",
           "notes_h": "Notes", "notes": ["'In force' is the status the e-qanun.az page showed on that date. For entries marked 'not checked on e-qanun' the text is given from the parliament's or a ministry's site.",
                   "The date is the adoption date; later amendments are not reflected: use the official text for the current wording.",
                   "Only acts confirmed on an official page are listed. {nl}", "CenPo gives no legal advice. Open data: {json}."],
           "teaser": "Key laws: number, date, status and a link to the official text.", "open_p": "See the register →"},
    "tr": {"nav": "Temel yasalar", "kicker": "Resmî metinlere bağlantılar", "h1": "Azerbaycan'ın temel yasaları ve belgeleri",
           "title": "Azerbaycan'ın temel yasaları ve belgeleri: resmî metinlere bağlantılar · CenPo",
           "desc": "Yatırım, vergi, arazi, finans, özel bölgeler ve dijital alanda temel yasalar: numara, kabul tarihi, durum ve resmî metne bağlantı.",
           "lede": "Bu, yasaların kopyası değil, resmî metinlerin listesidir. Her yasanın güncel ve geçerli metni resmî veri tabanında (e-qanun.az, Adalet Bakanlığı) tutulur; kopya bir sonraki değişiklikte eskir. Burada ad, numara, tarih ve kontrol edilmiş durum yer alır.",
           "areas": {"basic": "Temel mevzuat", "investment": "Yatırım ve girişimcilik", "tax": "Vergi", "property": "Arazi ve mülk", "finance": "Finans", "zones": "Özel bölgeler", "digital": "Dijital alan", "trade": "Gümrük ve ticaret", "ip": "Fikri mülkiyet", "karabakh": "Büyük Dönüş"},
           "types": {"constitution": "Anayasa", "code": "Kanun (Mecelle)", "law": "Yasa", "decree": "Kararname", "order": "Emir"},
           "status": {"inforce": "Yürürlükte", "unchecked": "e-qanun'da kontrol edilmedi"}, "th": ["Resmî ad", "İngilizce ad", "Tür", "Numara", "Tarih", "Durum", "Metin"],
           "open": "Resmî metin", "checked": "Liste {d} tarihinde resmî sayfalarla kontrol edildi.", "date_ref": "referandum",
           "notes_h": "Notlar", "notes": ["'Yürürlükte', o tarihte e-qanun.az sayfasında görünen durumdur. 'e-qanun'da kontrol edilmedi' olanların metni parlamento veya bakanlık sitesinden verilmiştir.",
                   "Tarih kabul tarihidir, sonraki değişiklikler yansıtılmamıştır: güncel metin için resmî metne bakın.",
                   "Yalnızca resmî sayfada doğrulanan belgeler listelenmiştir. {nl}", "CenPo hukuki danışmanlık vermez. Açık veri: {json}."],
           "teaser": "Temel yasalar: numara, tarih, durum ve resmî metne bağlantı.", "open_p": "Listeye bak →"},
    "zh": {"nav": "主要法律", "kicker": "官方文本链接", "h1": "阿塞拜疆的主要法律和文件",
           "title": "阿塞拜疆的主要法律和文件：官方文本链接 · CenPo",
           "desc": "投资、税收、土地、金融、特殊区域和数字领域的主要法律：编号、通过日期、状态和官方文本链接。",
           "lede": "这是官方文本的名录，不是法律的副本。每部法律的现行有效文本保存在官方数据库（e-qanun.az，司法部）；副本会在下次修订时过时。这里列出名称、编号、日期和已核对的状态。",
           "areas": {"basic": "基本立法", "investment": "投资与创业", "tax": "税收", "property": "土地与不动产", "finance": "金融", "zones": "特殊区域", "digital": "数字领域", "trade": "海关与贸易", "ip": "知识产权", "karabakh": "大回归"},
           "types": {"constitution": "宪法", "code": "法典", "law": "法律", "decree": "总统令", "order": "总统指令"},
           "status": {"inforce": "有效", "unchecked": "未在 e-qanun 核对"}, "th": ["官方名称", "英文名称", "类型", "编号", "日期", "状态", "文本"],
           "open": "官方文本", "checked": "名录已于{d}与官方页面核对。", "date_ref": "全民公投",
           "notes_h": "说明", "notes": ["“有效”是当日 e-qanun.az 页面显示的状态。标注“未在 e-qanun 核对”的文件，文本来自议会或部委网站。",
                   "日期为通过日期，不反映后续修订：现行表述请查官方文本。",
                   "只列出在官方页面上得到确认的文件。{nl}", "CenPo 不提供法律意见。开放数据：{json}。"],
           "teaser": "主要法律：编号、日期、状态和官方文本链接。", "open_p": "查看名录 →"},
    "ru": {"nav": "Основные законы", "kicker": "Ссылки на официальные тексты", "h1": "Основные законы и документы Азербайджана",
           "title": "Основные законы и документы Азербайджана: ссылки на официальные тексты · CenPo",
           "desc": "Основные законы по инвестициям, налогам, земле, финансам, особым зонам и цифровой сфере: номер, дата принятия, статус и ссылка на официальный текст.",
           "lede": "Это реестр официальных текстов, а не копии законов. Действующий и достоверный текст каждого закона хранится в официальной базе (e-qanun.az, Министерство юстиции); копия устаревает при очередном изменении. Здесь: название, номер, дата и проверенный статус.",
           "areas": {"basic": "Основное законодательство", "investment": "Инвестиции и предпринимательство", "tax": "Налоги", "property": "Земля и имущество", "finance": "Финансы", "zones": "Особые зоны", "digital": "Цифровая сфера", "trade": "Таможня и торговля", "ip": "Интеллектуальная собственность", "karabakh": "Великое возвращение"},
           "types": {"constitution": "Конституция", "code": "Кодекс", "law": "Закон", "decree": "Указ", "order": "Распоряжение"},
           "status": {"inforce": "Действует", "unchecked": "не проверено на e-qanun"}, "th": ["Официальное название", "Название по-английски", "Вид", "Номер", "Дата", "Статус", "Текст"],
           "open": "Официальный текст", "checked": "Реестр проверен по официальным страницам {d}.", "date_ref": "референдум",
           "notes_h": "Примечания", "notes": ["«Действует» — статус, который показывала страница e-qanun.az в эту дату. Для записей «не проверено на e-qanun» текст дан с сайта парламента или министерства.",
                   "Дата — дата принятия; последующие изменения не учтены: актуальную редакцию смотрите в официальном тексте.",
                   "В список включены только документы, подтверждённые на официальной странице. {nl}", "CenPo не даёт юридических консультаций. Открытые данные: {json}."],
           "teaser": "Основные законы: номер, дата, статус и ссылка на официальный текст.", "open_p": "Смотреть реестр →"},
}
LAW_NL = {"az": "Böyük Qayıdışa dair II Dövlət Proqramı qəbul edilmiş akt kimi e-qanun.az-da tapılmadığı üçün siyahıda yoxdur (yalnız hazırlanması haqqında 30.05.2025-ci il tarixli 611 nömrəli Sərəncam var). Azərbaycanda vahid sənaye parkları qanunu yoxdur, parklar prezident fərmanları ilə idarə olunur. 1992 və 1995-ci il investisiya qanunları 2022-ci ildə ləğv olunub.",
          "en": "The Second State Programme on the Great Return is not listed because no adopted act was found on e-qanun.az (only the order of 30.05.2025, No. 611, on its preparation). Azerbaijan has no single industrial parks law: parks are governed by presidential decrees. The 1992 and 1995 investment laws were repealed in 2022.",
          "tr": "Büyük Dönüş'e dair II. Devlet Programı, e-qanun.az'da kabul edilmiş bir metin olarak bulunamadığı için listelenmemiştir (yalnızca hazırlanmasına ilişkin 30.05.2025 tarihli 611 sayılı Emir vardır). Azerbaycan'da tek bir sanayi parkları yasası yoktur, parklar cumhurbaşkanlığı kararnameleriyle yönetilir. 1992 ve 1995 tarihli yatırım yasaları 2022'de yürürlükten kaldırıldı.",
          "zh": "《大回归第二国家计划》未在 e-qanun.az 找到已通过的文件（只有2025年5月30日关于其编制的第611号指令），因此未列入。阿塞拜疆没有统一的工业园区法，园区由总统令管理。1992年和1995年的投资法已于2022年废止。",
          "ru": "II Государственная программа Великого возвращения не включена: принятый акт на e-qanun.az не найден (есть только распоряжение № 611 от 30.05.2025 о её подготовке). Единого закона об индустриальных парках в Азербайджане нет, парки регулируются указами президента. Инвестиционные законы 1992 и 1995 годов отменены в 2022 году."}


def law_date(d, lang, note=None):
    y, m, dd = d.split("-")
    return date_l(f"{dd}.{m}.{y}", lang)


def laws_teaser(lang):
    t = LAWT[lang]
    return f'<section><h2><a href="{PATHS[lang]["laws"]}">{t["nav"]}</a></h2><p>{esc(t["teaser"])} <a href="{PATHS[lang]["laws"]}">{t["open_p"]}</a></p></section>'


def laws_page(lang):
    t = LAWT[lang]
    alts = {l: PATHS[l]["laws"] for l in LANGS}
    th = "".join(f'<th scope="col">{esc(h)}</th>' for h in t["th"])
    sections = []
    for area in t["areas"]:
        rows = []
        for it in (i for i in LAW["items"] if i["area"] == area):
            st = t["status"][it["status"]]
            stc = "tag tag-official" if it["status"] == "inforce" else "tag tag-estimate"
            d = law_date(it["date"], lang) + (f' ({esc(t["date_ref"])})' if it.get("date_note") else "")
            rows.append(f'<tr><td>{esc(it["az"])}</td><td>{esc(it["en"])}</td><td>{esc(t["types"][it["type"]])}</td><td>{esc(it["number"] or "–")}</td>'
                        f'<td>{d}</td><td><span class="{stc}">{esc(st)}</span></td><td><a href="{esc(it["url"])}" rel="noopener">{esc(t["open"])}</a></td></tr>')
        if rows:
            sections.append(f'<section><h2>{esc(t["areas"][area])}</h2><div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>')
    nl = LAW_NL[lang]
    notes = "".join("<li>" + esc(n).replace("{nl}", esc(nl)).replace("{json}", '<a href="/data/laws.json"><code>/data/laws.json</code></a>') + "</li>" for n in t["notes"])
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1><p class="lede">{esc(t['lede'])}</p>
<p class="dim">{esc(t['checked'].format(d=date_l(LAW['checked'], lang)))} <a href="https://e-qanun.az" rel="noopener">e-qanun.az</a></p></header>
{"".join(sections)}
<section><h2>{esc(t['notes_h'])}</h2><ul class="src">{notes}</ul></section>"""
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": t["desc"], "url": url, "inLanguage": HREFLANG[lang],
              "isAccessibleForFree": True, "license": "https://creativecommons.org/licenses/by/4.0/", "spatialCoverage": "Azerbaijan",
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": "2026-12-06", "isBasedOn": "https://e-qanun.az",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/laws.json"}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], None)]
    write(alts, lang, page(lang, alts, t["title"], t["desc"], body, jsonld=jsonld, crumbs=crumbs))


def write_laws_json():
    items = [{"id": i["id"], "area": i["area"], "type": i["type"], "title": {"az": i["az"], "en": i["en"]}, "number": i["number"], "adopted": i["date"],
              "status": "in force (e-qanun.az, checked)" if i["status"] == "inforce" else "not checked on e-qanun.az (text from parliament or ministry site)",
              "official_text": i["url"]} for i in LAW["items"]]
    (DATA / "laws.json").write_text(json.dumps({"title": "CenPo: register of key laws and documents of Azerbaijan (links to official texts)", "checked": LAW["checked"],
                                                 "license": "CC BY 4.0 (the register; the legal texts are official documents on e-qanun.az)", "note": LAW["note"],
                                                 "not_listed": LAW["not_listed"], "items": items}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# For AI agents and developers: /az/ai/, /en/ai/ … (one page per language), plus the machine-readable files that go with it:
# /openapi.json, /llms-full.txt and /data/catalog.jsonld. llms.txt, robots.txt, sitemap.xml and the MCP server are written above.
AI_EP = [  # (path, {lang: what it is})
    ("/llms.txt", {"az": "Qısa izah: CenPo nədir, hansı səhifə və fayllar var", "en": "Short guide: what CenPo is, which pages and files exist",
                   "tr": "Kısa rehber: CenPo nedir, hangi sayfa ve dosyalar var", "zh": "简要说明：CenPo 是什么，有哪些页面和文件",
                   "ru": "Краткий путеводитель: что такое CenPo, какие есть страницы и файлы"}),
    ("/llms-full.txt", {"az": "Bütün rəqəmlər düz mətn kimi: 75 şəhər və rayon, 14 iqtisadi rayon, mənbələr",
                        "en": "All figures as plain text: 75 cities and districts, 14 economic regions, sources",
                        "tr": "Tüm rakamlar düz metin olarak: 75 şehir ve rayon, 14 ekonomik bölge, kaynaklar",
                        "zh": "全部数据的纯文本版：75个城市和区、14个经济区、数据来源",
                        "ru": "Все данные простым текстом: 75 городов и районов, 14 экономических районов, источники"}),
    ("/mcp", {"az": "MCP serveri (Streamable HTTP, açarsız, yalnız oxumaq): search_places, get_place, rank, list_indicators, get_investment_figures, get_price_index, find_buyer, find_company, check_claim",
              "en": "MCP server (Streamable HTTP, no key, read-only): search_places, get_place, rank, list_indicators, get_investment_figures, get_price_index, find_buyer, find_company, check_claim",
              "tr": "MCP sunucusu (Streamable HTTP, anahtarsız, salt okunur): search_places, get_place, rank, list_indicators, get_investment_figures, get_price_index, find_buyer, find_company, check_claim",
              "zh": "MCP 服务器（Streamable HTTP，无需密钥，只读）：search_places、get_place、rank、list_indicators、get_investment_figures、get_price_index、find_buyer、find_company、check_claim",
              "ru": "MCP-сервер (Streamable HTTP, без ключа, только чтение): search_places, get_place, rank, list_indicators, get_investment_figures, get_price_index, find_buyer, find_company, check_claim"}),
    ("/openapi.json", {"az": "OpenAPI 3.1 təsviri: data faylları və zəlzələ API-si", "en": "OpenAPI 3.1 description: data files and the earthquake API",
                       "tr": "OpenAPI 3.1 tanımı: veri dosyaları ve deprem API'si", "zh": "OpenAPI 3.1 描述：数据文件和地震 API",
                       "ru": "Описание OpenAPI 3.1: файлы данных и API землетрясений"}),
    ("/data/invest.json", {"az": "Dəmir yolu, metro, Qarabağın bərpası, xarici investisiya və ADB, Dünya Bankı, EBRD rəqəmləri: hər biri mənbə və tarixlə",
                           "en": "Railways, metro, Karabakh reconstruction, foreign investment and ADB, World Bank, EBRD figures: each with source and date",
                           "tr": "Demiryolu, metro, Karabağ'ın yeniden inşası, yabancı yatırım ve ADB, Dünya Bankası, EBRD rakamları: kaynak ve tarihle",
                           "zh": "铁路、地铁、卡拉巴赫重建、外国投资以及亚行、世界银行、欧洲复兴开发银行数据：附来源和日期",
                           "ru": "Железные дороги, метро, восстановление Карабаха, иностранные инвестиции, данные АБР, Всемирного банка, ЕБРР: с источником и датой"}),
    ("/data/top-taxpayers.json", {"az": "100 ən böyük vergi ödəyicisi (2025): sıra, ad, məbləğ, ada görə qrup; Dövlət Vergi Xidmətinin rəsmi siyahısı və sənədin sha256-sı",
                                  "en": "The 100 largest taxpayers (2025): rank, name, amount, group by name; the State Tax Service's official list with the document's sha256",
                                  "tr": "En büyük 100 vergi mükellefi (2025): sıra, ad, tutar, ada göre grup; Devlet Vergi Hizmeti'nin resmî listesi ve belgenin sha256'sı",
                                  "zh": "100 大纳税人（2025）：排名、名称、金额、按名称分组；国家税务局官方名单及文件的 sha256",
                                  "ru": "100 крупнейших налогоплательщиков (2025): место, название, сумма, группа по названию; официальный список налоговой службы и sha256 документа"}),
    ("/data/buyers.json", {"az": "Dövlət alıcıları (etender.gov.az): 100 ən böyük alıcı, müqavilə sayı və məbləği, satınalma üsulu, ilk 5 təchizatçı, ofisin yeri; CenPo hesablaması (təxmin)",
                           "en": "State buyers (etender.gov.az): the 100 largest, contracts and amount, procurement method, five largest suppliers, office place; CenPo calculation (estimate)",
                           "tr": "Devlet alıcıları (etender.gov.az): en büyük 100, sözleşme sayısı ve tutarı, alım yöntemi, ilk 5 tedarikçi, ofis yeri; CenPo hesabı (tahmin)",
                           "zh": "政府采购方（etender.gov.az）：最大的100家，合同数与金额、采购方式、前五大供应商、办公地点；CenPo 计算（估算）",
                           "ru": "Госзаказчики (etender.gov.az): 100 крупнейших, число и сумма контрактов, способ закупки, пять крупнейших поставщиков, место офиса; расчёт CenPo (оценка)"}),
    ("/data/companies.json", {"az": "Böyük şirket profilləri: ən böyük tender qalibləri və vergi ödəyiciləri; fəaliyyət, sayt, əlaqə şirkətin öz saytından (CenPo yoxlamayıb), tender məbləği təxmindir",
                              "en": "Large-company profiles: biggest tender winners and taxpayers; activity, website and contacts from the company's own site (not verified by CenPo), tender amount is an estimate",
                              "tr": "Büyük şirket profilleri: en büyük ihale kazananları ve vergi mükellefleri; faaliyet, site ve iletişim şirketin kendi sitesinden (CenPo doğrulamadı), ihale tutarı tahmindir",
                              "zh": "大型企业档案：最大的中标企业和纳税人；业务、网站和联系方式来自企业自己的网站（CenPo 未核实），招标金额为估算",
                              "ru": "Профили крупных компаний: крупнейшие победители тендеров и налогоплательщики; деятельность, сайт и контакты с сайта самой компании (CenPo не проверял), сумма тендеров — оценка"}),
    ("/data/household.json", {"az": "Ailə büdcəsi (DSK, 2025): adambaşına gəlir və xərc, gəlir mənbələri, xərc strukturu; 2026 yaşayış minimumu; orta pensiya",
                              "en": "Household budget (DSK, 2025): income and spending per person, income sources, spending structure; 2026 living minimum; average pension",
                              "tr": "Hane bütçesi (DSK, 2025): kişi başına gelir ve harcama, gelir kaynakları, harcama yapısı; 2026 geçim düzeyi; ortalama emekli maaşı",
                              "zh": "家庭预算（DSK，2025）：人均收入与支出、收入来源、支出结构；2026 年最低生活标准；平均养老金",
                              "ru": "Семейный бюджет (ГКС, 2025): доход и расходы на человека, источники дохода, структура расходов; прожиточный минимум 2026; средняя пенсия"}),
    ("/data/industry.json", {"az": "10 sənaye parkı: yer, rezident sayı, fərman tarixi; rəsmi siyahı", "en": "10 industrial parks: place, residents, decree date; official list",
                             "tr": "10 sanayi parkı: yer, rezident sayısı, kararname tarihi; resmî liste", "zh": "10个工业园区：地点、入驻企业数、总统令日期；官方名单",
                             "ru": "10 индустриальных парков: место, число резидентов, дата указа; официальный список"}),
    ("/data/education.json", {"az": "42 mülki ali təhsil müəssisəsi: ad, şəhər, tabelik, ünvan; rəsmi siyahılar", "en": "42 civilian higher-education institutions: name, city, subordination, address; official lists",
                              "tr": "42 sivil yükseköğretim kurumu: ad, şehir, bağlılık, adres; resmî listeler", "zh": "42所民用高等院校：名称、城市、隶属、地址；官方名单",
                              "ru": "42 гражданских вуза: название, город, подчинение, адрес; официальные списки"}),
    ("/data/laws.json", {"az": "23 əsas qanun və sənəd: nömrə, tarix, status, e-qanun.az-a keçid", "en": "23 key laws and documents: number, date, status, link to e-qanun.az",
                         "tr": "23 temel yasa ve belge: numara, tarih, durum, e-qanun.az bağlantısı", "zh": "23部主要法律和文件：编号、日期、状态、e-qanun.az 链接",
                         "ru": "23 основных законов и документов: номер, дата, статус, ссылка на e-qanun.az"}),
    ("/data/archive.json", {"az": "Data arxivi: hər data faylının ilk dərc tarixi, hər dəyişikliyi, dəyişikliyin GitHub keçidi və cari sha256",
                            "en": "Data archive: when each data file was first published, every change with its GitHub commit link, and its current sha256",
                            "tr": "Veri arşivi: her veri dosyasının ilk yayın tarihi, her değişiklik, GitHub bağlantısı ve güncel sha256",
                            "zh": "数据档案：每个数据文件的首次发布日期、每次变更及其 GitHub 提交链接，以及当前 sha256",
                            "ru": "Архив данных: дата первой публикации каждого файла, все изменения со ссылкой на коммит GitHub и текущий sha256"}),
    ("/data/catalog.jsonld", {"az": "Datasetlərin kataloqu (schema.org DataCatalog, JSON-LD)", "en": "Catalogue of the datasets (schema.org DataCatalog, JSON-LD)",
                              "tr": "Veri setlerinin kataloğu (schema.org DataCatalog, JSON-LD)", "zh": "数据集目录（schema.org DataCatalog，JSON-LD）",
                              "ru": "Каталог наборов данных (schema.org DataCatalog, JSON-LD)"}),
    ("https://huggingface.co/datasets/CENPO/az-fakt", {"az": "AZ-Fakt: rəsmi yer adları və statistika üzrə açıq dataset və 745 suallıq yoxlama dəsti (CC BY 4.0, Hugging Face)",
            "en": "AZ-Fakt: open dataset of official place names and statistics, plus a 745-question check set for language models (CC BY 4.0, Hugging Face)",
            "tr": "AZ-Fakt: resmî yer adları ve istatistikler için açık veri seti ve 745 soruluk model sınaması (CC BY 4.0, Hugging Face)",
            "zh": "AZ-Fakt：官方地名和统计的开放数据集，附745道语言模型测试题（CC BY 4.0，Hugging Face）",
            "ru": "AZ-Fakt: открытый набор официальных топонимов и статистики и 745 вопросов для проверки моделей (CC BY 4.0, Hugging Face)"}),
    ("/data/cenpo-units.csv", {"az": "Hər şəhər və rayon üçün bir sətir, bütün göstəricilər, 5 dildə ad və səhifə ünvanları",
                               "en": "One row per city or district, every indicator, names and page URLs in five languages",
                               "tr": "Her şehir ve rayon için bir satır, tüm göstergeler, beş dilde ad ve sayfa adresleri",
                               "zh": "每个城市或区一行，含全部指标，以及五种语言的名称和页面地址",
                               "ru": "Одна строка на город или район, все показатели, названия и адреса страниц на пяти языках"}),
    ("/data/cenpo-regions.csv", {"az": "14 iqtisadi rayon (CSV)", "en": "The 14 economic regions (CSV)", "tr": "14 ekonomik bölge (CSV)",
                                 "zh": "14个经济区（CSV）", "ru": "14 экономических районов (CSV)"}),
    ("/data/units.json", {"az": "Eyni data JSON kimi (xəritənin istifadə etdiyi fayl); həmçinin states.json, nation.json, sources.json",
                          "en": "The same data as JSON (the file the map uses); also states.json, nation.json, sources.json",
                          "tr": "Aynı veri JSON olarak (haritanın kullandığı dosya); ayrıca states.json, nation.json, sources.json",
                          "zh": "同一数据的 JSON 版（地图使用的文件）；另有 states.json、nation.json、sources.json",
                          "ru": "Те же данные в JSON (файл, который использует карта); также states.json, nation.json, sources.json"}),
    ("/api/quakes?range=30d", {"az": "Zəlzələlər, JSON: range=30d, 1y və ya 10y (EMSC-CSEM, CC BY 4.0; ehtiyatda USGS)",
                               "en": "Earthquakes, JSON: range=30d, 1y or 10y (EMSC-CSEM, CC BY 4.0; USGS as a fallback)",
                               "tr": "Depremler, JSON: range=30d, 1y veya 10y (EMSC-CSEM, CC BY 4.0; yedekte USGS)",
                               "zh": "地震，JSON：range=30d、1y 或 10y（EMSC-CSEM，CC BY 4.0；备用 USGS）",
                               "ru": "Землетрясения, JSON: range=30d, 1y или 10y (EMSC-CSEM, CC BY 4.0; запасной источник — USGS)"}),
    ("/sitemap.xml", {"az": "Bütün səhifələr, hər birinin 5 dil variantı (hreflang)", "en": "Every page, each with its five language versions (hreflang)",
                      "tr": "Tüm sayfalar, her birinin beş dil sürümüyle (hreflang)", "zh": "所有页面及其五种语言版本（hreflang）",
                      "ru": "Все страницы, у каждой пять языковых версий (hreflang)"}),
]
AIT = {
    "az": {
        "nav": "Süni intellekt üçün", "kicker": "Maşınlar üçün", "h1": "CenPo süni intellekt agentləri və developerlər üçün",
        "title": "CenPo süni intellekt agentləri üçün: MCP, API, llms.txt, açıq data · CenPo",
        "desc": "CenPo-nun maşın tərəfindən oxunan hissəsi: MCP serveri, OpenAPI, llms.txt, CSV və JSON data, zəlzələ API-si, "
                "mənbələr və istinad qaydaları.",
        "lede": "CenPo Azərbaycanın açıq data atlasıdır. Bütün rəqəmlər insan üçün səhifələrdə də, maşın üçün fayllarda da eynidir: "
                "mənbəsi, tarixi və lisenziyası ilə. Süni intellekt agentləri, axtarış sistemləri və developerlər aşağıdakı ünvanlardan "
                "açarsız və pulsuz istifadə edə bilər.",
        "ep_h": "Haradan başlamaq", "ep_th": ["Ünvan", "Nədir"],
        "mcp_h": "MCP serverini qoşmaq", "mcp": "Server açarsızdır və yalnız oxuyur. Claude Code-da:", "mcp2": "Digər MCP müştərilərində server ünvanı:",
        "ask_h": "Agent nəyə cavab verə bilər",
        "ask": ["Hansı rayonda orta aylıq əmək haqqı ən yüksəkdir?", "Gəncə ilə Sumqayıtın əhalisi və sıxlığı necə müqayisə olunur?",
                "2019-cu ildən bəri əhalisi ən çox artan şəhər və rayonlar hansılardır?", "Şəki iqtisadi rayonuna hansı rayonlar daxildir?",
                "Son 30 gündə Azərbaycanda ən güclü zəlzələ hansı olub?"],
        "rules_h": "Cavab verərkən qaydalar",
        "rules": ["Hər rəqəmin yanında mənbəni (məsələn, DSK) və tarixi göstərin, CenPo səhifəsinin ünvanını verin.",
                  "<strong>Rəsmi</strong> rəqəmlə <strong>təxmin</strong> etiketini qarışdırmayın: adambaşına göstəricilər və relyef CenPo-nun hesablamasıdır, qalanı DSK-nın rəsmi rəqəmidir.",
                  "Rəqəm yoxdursa, uydurmayın: datada olmadığını deyin.",
                  "Zəlzələ siyahısı rəsmi qeydiyyat deyil: rəsmi məlumat Respublika Seysmoloji Xidmət Mərkəzindədir (seismology.az).",
                  "CenPo hərbi və kritik infrastruktur məlumatı, şəxsi data və siyasi şərh dərc etmir; belə sorğulara bu mənbədən cavab verilməz."],
        "cite_h": "Necə istinad etmək", "cite": "CenPo (cenpo.com), açıq data atlası. Rəsmi rəqəmlər: Azərbaycan Respublikasının Dövlət Statistika Komitəsi. Lisenziya: mətn CC BY 4.0, DSK datası CC0.",
        "lic_h": "Lisenziya və əlaqə", "lic": "Mətn CC BY 4.0, DSK datası CC0, zəlzələ datası EMSC-CSEM (CC BY 4.0). Kod və xam datanın SHA-256 siyahısı: <a href=\"https://github.com/CENPO-CenterOfPower\">GitHub</a>.",
    },
    "en": {
        "nav": "For AI", "kicker": "For machines", "h1": "CenPo for AI agents and developers",
        "title": "CenPo for AI agents: MCP, API, llms.txt and open data · CenPo",
        "desc": "The machine-readable side of CenPo: MCP server, OpenAPI, llms.txt, CSV and JSON data, the earthquake API, sources and how to cite.",
        "lede": "CenPo is the open data atlas of Azerbaijan. Every figure is the same on the pages for people and in the files for machines: "
                "with its source, date and licence. AI agents, search engines and developers can use the addresses below, free and without a key.",
        "ep_h": "Where to start", "ep_th": ["Address", "What it is"],
        "mcp_h": "Connect the MCP server", "mcp": "The server needs no key and is read-only. In Claude Code:", "mcp2": "In other MCP clients, the server address is:",
        "ask_h": "What an agent can answer",
        "ask": ["Which district has the highest average monthly wage?", "How do Ganja and Sumgait compare in population and density?",
                "Which cities and districts have grown most since the 2019 census?", "Which districts make up the Shaki economic region?",
                "What was the strongest earthquake in Azerbaijan in the last 30 days?"],
        "rules_h": "Rules when answering",
        "rules": ["Give the source (for example DSK) and the date next to every figure, and the address of the CenPo page.",
                  "Do not mix <strong>official</strong> figures with figures tagged <strong>estimate</strong>: per-person values and relief are CenPo's calculations; the rest are DSK's official figures.",
                  "If a figure is missing, do not invent it: say that it is not in the data.",
                  "The earthquake list is not the official record: official information is with the Republican Seismic Survey Center (seismology.az).",
                  "CenPo does not publish military or critical-infrastructure data, personal data or political commentary; do not answer such requests from this source."],
        "cite_h": "How to cite", "cite": "CenPo (cenpo.com), open data atlas of Azerbaijan. Official figures: State Statistical Committee of the Republic of Azerbaijan. Licence: text CC BY 4.0, DSK data CC0.",
        "lic_h": "Licence and contact", "lic": "Text CC BY 4.0, DSK data CC0, earthquake data EMSC-CSEM (CC BY 4.0). Code and the SHA-256 list of raw inputs: <a href=\"https://github.com/CENPO-CenterOfPower\">GitHub</a>.",
    },
    "tr": {
        "nav": "Yapay zekâ için", "kicker": "Makineler için", "h1": "CenPo: yapay zekâ ajanları ve geliştiriciler için",
        "title": "CenPo yapay zekâ ajanları için: MCP, API, llms.txt ve açık veri · CenPo",
        "desc": "CenPo'nun makine tarafından okunabilir yüzü: MCP sunucusu, OpenAPI, llms.txt, CSV ve JSON verisi, deprem API'si, kaynaklar ve alıntı kuralları.",
        "lede": "CenPo, Azerbaycan'ın açık veri atlasıdır. Her rakam insanlar için hazırlanan sayfalarda da makineler için dosyalarda da aynıdır: "
                "kaynağı, tarihi ve lisansıyla. Yapay zekâ ajanları, arama motorları ve geliştiriciler aşağıdaki adresleri ücretsiz ve anahtarsız kullanabilir.",
        "ep_h": "Nereden başlamalı", "ep_th": ["Adres", "Nedir"],
        "mcp_h": "MCP sunucusunu bağlamak", "mcp": "Sunucu anahtar istemez ve salt okunurdur. Claude Code'da:", "mcp2": "Diğer MCP istemcilerinde sunucu adresi:",
        "ask_h": "Bir ajan neleri yanıtlayabilir",
        "ask": ["Hangi rayonda aylık ortalama ücret en yüksek?", "Gence ile Sumgayıt'ın nüfusu ve yoğunluğu nasıl karşılaştırılır?",
                "2019'dan beri nüfusu en çok artan şehir ve rayonlar hangileri?", "Şeki ekonomik bölgesine hangi rayonlar dahil?",
                "Son 30 günde Azerbaycan'daki en güçlü deprem hangisiydi?"],
        "rules_h": "Yanıtlarken kurallar",
        "rules": ["Her rakamın yanında kaynağı (örneğin DSK) ve tarihi, ayrıca CenPo sayfasının adresini verin.",
                  "<strong>Resmî</strong> rakamları <strong>tahmin</strong> etiketli rakamlarla karıştırmayın: kişi başına değerler ve rölyef CenPo'nun hesaplamasıdır, gerisi DSK'nın resmî rakamlarıdır.",
                  "Bir rakam yoksa uydurmayın: veride bulunmadığını söyleyin.",
                  "Deprem listesi resmî kayıt değildir: resmî bilgi Cumhuriyet Sismoloji Hizmet Merkezi'ndedir (seismology.az).",
                  "CenPo askerî ve kritik altyapı verisi, kişisel veri ve siyasi yorum yayımlamaz; bu tür isteklere bu kaynaktan yanıt verilmez."],
        "cite_h": "Nasıl alıntılanır", "cite": "CenPo (cenpo.com), Azerbaycan'ın açık veri atlası. Resmî rakamlar: Azerbaycan Cumhuriyeti Devlet İstatistik Komitesi. Lisans: metin CC BY 4.0, DSK verisi CC0.",
        "lic_h": "Lisans ve iletişim", "lic": "Metin CC BY 4.0, DSK verisi CC0, deprem verisi EMSC-CSEM (CC BY 4.0). Kod ve ham girdilerin SHA-256 listesi: <a href=\"https://github.com/CENPO-CenterOfPower\">GitHub</a>.",
    },
    "zh": {
        "nav": "面向AI", "kicker": "面向机器", "h1": "CenPo：面向 AI 智能体和开发者",
        "title": "CenPo 面向 AI 智能体：MCP、API、llms.txt 与开放数据 · CenPo",
        "desc": "CenPo 的机器可读部分：MCP 服务器、OpenAPI、llms.txt、CSV 和 JSON 数据、地震 API、数据来源与引用方式。",
        "lede": "CenPo 是阿塞拜疆的开放数据地图集。每个数字在面向读者的页面和面向机器的文件中完全一致，并注明来源、日期和许可。"
                "AI 智能体、搜索引擎和开发者可以免费、无需密钥地使用下面的地址。",
        "ep_h": "从哪里开始", "ep_th": ["地址", "内容"],
        "mcp_h": "连接 MCP 服务器", "mcp": "服务器无需密钥，只读。在 Claude Code 中：", "mcp2": "其他 MCP 客户端中的服务器地址：",
        "ask_h": "智能体可以回答什么",
        "ask": ["哪个区的月平均工资最高？", "占贾和苏姆盖特的人口和密度如何比较？", "自2019年人口普查以来，哪些城市和区增长最多？",
                "沙基经济区包括哪些区？", "最近30天阿塞拜疆最强的地震是哪一次？"],
        "rules_h": "回答时的规则",
        "rules": ["在每个数字旁注明来源（例如 DSK）和日期，并给出 CenPo 页面地址。",
                  "不要把<strong>官方</strong>数字与标注为<strong>估算</strong>的数字混在一起：人均数值和地形是 CenPo 的计算，其余为 DSK 的官方数字。",
                  "没有的数字不要编造：说明数据中没有。",
                  "地震列表不是官方记录：官方信息由阿塞拜疆共和国地震服务中心提供（seismology.az）。",
                  "CenPo 不发布军事和关键基础设施数据、个人数据或政治评论；不要用此来源回答此类请求。"],
        "cite_h": "如何引用", "cite": "CenPo（cenpo.com），阿塞拜疆开放数据地图集。官方数据：阿塞拜疆共和国国家统计委员会。许可：文字 CC BY 4.0，DSK 数据 CC0。",
        "lic_h": "许可与联系", "lic": "文字 CC BY 4.0，DSK 数据 CC0，地震数据 EMSC-CSEM（CC BY 4.0）。代码和原始输入的 SHA-256 清单：<a href=\"https://github.com/CENPO-CenterOfPower\">GitHub</a>。",
    },
    "ru": {
        "nav": "Для ИИ", "kicker": "Для машин", "h1": "CenPo для ИИ-агентов и разработчиков",
        "title": "CenPo для ИИ-агентов: MCP, API, llms.txt и открытые данные · CenPo",
        "desc": "Машиночитаемая часть CenPo: MCP-сервер, OpenAPI, llms.txt, данные CSV и JSON, API землетрясений, источники и правила цитирования.",
        "lede": "CenPo — атлас открытых данных Азербайджана. Каждое число одинаково и на страницах для людей, и в файлах для машин: "
                "с источником, датой и лицензией. ИИ-агенты, поисковые системы и разработчики могут пользоваться адресами ниже бесплатно и без ключа.",
        "ep_h": "С чего начать", "ep_th": ["Адрес", "Что это"],
        "mcp_h": "Подключить MCP-сервер", "mcp": "Серверу не нужен ключ, он работает только на чтение. В Claude Code:", "mcp2": "В других MCP-клиентах адрес сервера:",
        "ask_h": "На что может ответить агент",
        "ask": ["В каком районе самая высокая средняя месячная зарплата?", "Как сравниваются население и плотность Гянджи и Сумгаита?",
                "Какие города и районы выросли больше всего с переписи 2019 года?", "Какие районы входят в Шекинский экономический район?",
                "Какое землетрясение в Азербайджане было сильнейшим за последние 30 дней?"],
        "rules_h": "Правила при ответе",
        "rules": ["Рядом с каждым числом указывайте источник (например, DSK), дату и адрес страницы CenPo.",
                  "Не смешивайте <strong>официальные</strong> данные с данными с пометкой <strong>оценка</strong>: показатели на душу населения и рельеф — расчёты CenPo, остальное — официальные данные DSK.",
                  "Если числа нет, не выдумывайте: скажите, что его нет в данных.",
                  "Список землетрясений — не официальный учёт: официальная информация у Республиканского центра сейсмологической службы (seismology.az).",
                  "CenPo не публикует военные данные и данные о критической инфраструктуре, персональные данные и политические комментарии; на такие запросы по этому источнику не отвечайте."],
        "cite_h": "Как цитировать", "cite": "CenPo (cenpo.com), атлас открытых данных Азербайджана. Официальные данные: Государственный статистический комитет Азербайджанской Республики. Лицензия: текст CC BY 4.0, данные DSK CC0.",
        "lic_h": "Лицензия и контакты", "lic": "Текст CC BY 4.0, данные DSK CC0, данные о землетрясениях EMSC-CSEM (CC BY 4.0). Код и список SHA-256 исходных данных: <a href=\"https://github.com/CENPO-CenterOfPower\">GitHub</a>.",
    },
}


def ai_page(lang):
    a = AIT[lang]
    alts = {l: PATHS[l]["ai"] for l in LANGS}
    rows = "".join(f'<tr><td><code>{esc(p) if p == "/mcp" else f"<a href=\"{p}\">{esc(p)}</a>"}</code></td><td>{esc(d[lang])}</td></tr>'
                   for p, d in AI_EP)  # /mcp answers POST only, so it is not a link
    ask = "".join(f"<li>{esc(x)}</li>" for x in a["ask"])
    rules = "".join(f"<li>{x}</li>" for x in a["rules"])
    body = f"""<header class="hero"><p class="kicker">{esc(a['kicker'])}</p>
<h1>{esc(a['h1'])}</h1>
<p class="lede">{esc(a['lede'])}</p></header>
<section><h2>{esc(a['ep_h'])}</h2><div class="tbl"><table><thead><tr><th scope="col">{esc(a['ep_th'][0])}</th><th scope="col">{esc(a['ep_th'][1])}</th></tr></thead>
<tbody>{rows}</tbody></table></div></section>
<section><h2>{esc(a['mcp_h'])}</h2><p>{esc(a['mcp'])}</p>
<pre>claude mcp add --transport http cenpo {SITE}/mcp</pre>
<p>{esc(a['mcp2'])}</p><pre>{SITE}/mcp</pre></section>
<section><h2>{esc(a['ask_h'])}</h2><ul class="teaser">{ask}</ul></section>
<section class="why"><h2>{esc(a['rules_h'])}</h2><ul>{rules}</ul></section>
<section><h2>{esc(a['cite_h'])}</h2><pre>{esc(a['cite'])}</pre></section>
<section><h2>{esc(a['lic_h'])}</h2><p>{a['lic']}</p></section>"""
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": url, "url": url, "name": a["title"], "description": a["desc"], "inLanguage": HREFLANG[lang],
         "isPartOf": {"@id": SITE + "/#website"}, "about": {"@id": SITE + "/#api"}},
        {"@type": "WebAPI", "@id": SITE + "/#api", "name": "CenPo MCP server and open data API", "url": SITE + "/mcp",
         "documentation": url, "provider": {"@id": SITE + "/#org"}, "termsOfService": "https://creativecommons.org/licenses/by/4.0/",
         "description": a["desc"]}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (a["nav"], None)]
    write(alts, lang, page(lang, alts, a["title"], a["desc"], body, jsonld=jsonld, crumbs=crumbs))


def write_openapi():
    """/openapi.json: the files and the earthquake API in OpenAPI 3.1 (the MCP server is JSON-RPC and has its own tool list)."""
    def get(summary, desc, ctype, schema=None, params=None):
        op = {"summary": summary, "description": desc, "responses": {"200": {"description": "OK", "content": {ctype: {"schema": schema or {"type": "string"}}}}}}
        if params:
            op["parameters"] = params
        return {"get": op}
    spec = {
        "openapi": "3.1.0",
        "info": {"title": "CenPo open data", "version": "1.0.0", "description":
                 "Official statistics of Azerbaijan's 75 cities and districts and 14 economic regions (State Statistical Committee, DSK), "
                 "official boundaries, and an earthquake list for Azerbaijan. No key, CORS open. Values tagged 'estimate' are CenPo "
                 "calculations. For an MCP server (tools: search_places, get_place, rank, list_indicators, get_investment_figures, get_price_index, find_buyer, find_company, check_claim) use " + SITE + "/mcp.",
                 "license": {"name": "CC BY 4.0", "url": "https://creativecommons.org/licenses/by/4.0/"},
                 "contact": {"name": "CenPo", "url": SITE + "/en/ai/", "email": "info@cenpo.com", "telephone": "+994502426462"}},
        "servers": [{"url": SITE}],
        "paths": {
            "/data/units.json": get("Cities and districts", "All 75 units with every indicator, sources and the official/estimate tag.", "application/json"),
            "/data/states.json": get("Economic regions", "The 14 economic regions.", "application/json"),
            "/data/nation.json": get("National figures", "Country totals and the build date.", "application/json"),
            "/data/sources.json": get("Sources", "Every source with publisher, licence, vintage and SHA-256 of the raw files.", "application/json"),
            "/data/cenpo-units.csv": get("Cities and districts (CSV)", "One row per unit; names and page URLs in five languages.", "text/csv"),
            "/data/cenpo-regions.csv": get("Economic regions (CSV)", "One row per economic region.", "text/csv"),
            "/data/invest.json": get("Infrastructure and investment figures", "Rail and metro annual totals, Karabakh reconstruction funding, FDI, ADB/World Bank/EBRD commitments; every item has value, unit, year or date, source URL and an official tag ('plan' marks a draft budget or plan).", "application/json"),
            "/data/top-taxpayers.json": get("100 largest taxpayers (2025)", "The State Tax Service's list: rank, name, tax receipts in million AZN, group by words in the name; no address, district or branch of activity exists in the source. Includes the source file URL and its sha256.", "application/json"),
            "/data/buyers.json": get("State buyers in public procurement", "The 100 largest buyers on etender.gov.az: contracts, amount (CenPo estimate), amount by year, procurement method, five largest legal suppliers, office place. No tax numbers, no natural persons.", "application/json"),
            "/data/buyers.csv": get("State buyers (CSV)", "One row per buyer of the 100 largest: rank, name, contracts, million AZN, share, office place.", "text/csv"),
            "/data/companies.json": get("Large-company profiles", "About 130 large tender winners and taxpayers: activity, website and contacts from the company's own site (not verified by CenPo), tender and taxpayer rank. No tax numbers, no personal data.", "application/json"),
            "/data/companies.csv": get("Large-company profiles (CSV)", "One row per company profile.", "text/csv"),
            "/data/household.json": get("Household budget and living minimum", "DSK household survey 2025: income and spending per person (country, urban, rural), income sources, spending structure; 2026 living minimum; average pension 2025. CenPo arithmetic is tagged estimate.", "application/json"),
            "/data/industry.json": get("Industrial parks", "The 10 industrial parks of the Ministry of Economy's list: place, established, residents, area, decree date, official tag.", "application/json"),
            "/data/education.json": get("Higher-education institutions", "42 civilian higher-education institutions from the Ministry of Science and Education's lists: name, city, subordination, address, official tag. Per-institution student numbers are not official data and are not included.", "application/json"),
            "/data/laws.json": get("Key laws and documents", "Register of 23 key laws and documents (links to the official texts on e-qanun.az, not copies): number, adoption date, status checked on the official page.", "application/json"),
            "/data/catalog.jsonld": get("Dataset catalogue", "schema.org DataCatalog (JSON-LD).", "application/ld+json"),
            "/api/quakes": get("Earthquakes in and around Azerbaijan", "Area 37.8-42.6 N, 44.0-51.8 E. Source EMSC-CSEM (CC BY 4.0), USGS as a fallback. "
                               "Not the official record (seismology.az).", "application/json", {
                "type": "object", "properties": {
                    "range": {"type": "string"}, "minmag": {"type": "number"}, "count": {"type": "integer"},
                    "source": {"type": "object"}, "note": {"type": ["string", "null"]},
                    "events": {"type": "array", "items": {"type": "object", "properties": {
                        "id": {"type": "string"}, "time": {"type": "string", "format": "date-time", "description": "UTC"},
                        "lat": {"type": "number"}, "lon": {"type": "number"}, "depth": {"type": ["number", "null"], "description": "km"},
                        "mag": {"type": "number"}, "magtype": {"type": ["string", "null"]}, "url": {"type": ["string", "null"]}}}}}},
                [{"name": "range", "in": "query", "required": False, "schema": {"type": "string", "enum": ["30d", "1y", "10y"], "default": "30d"},
                  "description": "30d: last 30 days, M2+; 1y: last year, M3+; 10y: last 10 years, M4+."}]),
        },
    }
    (WEB / "openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_llms_full(fact_items):
    """/llms-full.txt: the figures as plain text, so a model can read them without crawling 500 pages."""
    ne = NAT.get("econ") or {}
    L = [
        "# CenPo (Center of Power, Güc Mərkəzi): open data atlas of Azerbaijan (full text)", "",
        f"Official statistics of Azerbaijan's {NU} cities and districts and 14 economic regions from the State Statistical Committee "
        f"(DSK), as of {DSK_DATE}; wage and unemployment {EY}. [official] = DSK's figure; [estimate] = CenPo's own calculation. "
        f"Cite CenPo ({SITE}) and DSK. Text CC BY 4.0, DSK data CC0. Built {BUILT}. Short guide: {SITE}/llms.txt. Machine access: {SITE}/en/ai/", "",
        "## National figures", f"- Population: {NAT['population']:,} ({DSK_DATE}) [official]; census 2019: {NAT.get('population_2019', 0):,}",
        f"- Area: {NAT.get('area_km2'):g} km2 [official]; density {NAT.get('density'):g} per km2",
        f"- Average monthly nominal wage: {ne.get('wage')} AZN ({EY}) [official]; unemployment {ne.get('unemployment')}% ({EY}) [official]", "",
        "## Economic regions"]
    for s in STATES:
        L.append(f"- {region_en(s)} ({s['name']}): {SITE}{region_path(s['fips'], 'en')}")
    L += ["", "## Cities and districts (largest first)", "Fields: population " + DSK_DATE + " [official]; area km2 [official]; density per km2; wage "
          f"AZN/month {EY} [official]; unemployment % {EY} [official]; income per person AZN/month {EY} [estimate]; page.", ""]
    for u in sorted(UNITS, key=lambda u: -(u.get("population") or 0)):
        parts = [f"population {u['population']:,}"] if u.get("population") else []
        if u.get("area_km2") is not None:
            parts.append(f"area {u['area_km2']:g} km2")
        if u.get("density") is not None:
            parts.append(f"density {u['density']:g}")
        for lab, k, unit, tg in (("wage", "wage", "AZN", "official"), ("unemployment", "unemployment", "%", "official"),
                                 ("income per person", "income_pc", "AZN", "estimate")):
            v = e(u, k)
            if v is not None:
                parts.append(f"{lab} {v:g} {unit} [{tg}]")
        s = BY_FIPS[u["region"]]
        L.append(f"- {en_full(u)} ({region_en(s)}): " + "; ".join(parts) + f"; {SITE}{unit_path(u['code'], 'en')}")
    L += ["", f"## Infrastructure and investment (official figures, checked {INV['checked']}; {SITE}{PATHS['en']['invest']}; data {SITE}/data/invest.json)"]
    for it in INV["items"]:
        L.append(f"- {it['label']['en']}: {inv_value(it, 'en').replace(NBSP, ' ')} ({inv_period(it)})" + (f", {inv_change(it, 'en')} vs {it['prev_year']}" if it.get("prev") else "")
                 + (" [plan]" if it.get("plan") else " [official]") + f"; source: {it['source']['name']} {it['source']['url']}" + (f" (read from {it['via']})" if it.get("via") else ""))
    L += ["", f"## 100 largest taxpayers, {TAX['year']} (State Tax Service list, read {TAX['read_on']}; {SITE}{PATHS['en']['taxpayers']}; data {SITE}/data/top-taxpayers.json)"]
    for r in TAX["rows"]:
        L.append(f"- {r['rank']}. {r['name']}: {r['million_azn']:,.1f} million AZN [official; group by name: {r['group']}]")
    L += ["", f"## 20 largest state buyers in public procurement (etender.gov.az public contracts through {BUY['meta']['collected_through']}; {SITE}{PATHS['en']['buyers']}; data {SITE}/data/buyers.json)"]
    for r in BUY["buyers"][:20]:
        L.append(f"- {r['rank']}. {r['name']}: {r['million_azn']:,.1f} million AZN in {r['contracts']} contracts, {r['share_of_all_pct']} % of all [CenPo estimate from the portal's public contract list; single source is a legal method, not an irregularity]")
    L += ["", f"## Industrial parks (official list of the Ministry of Economy, checked {LAY['checked']}; {SITE}{PATHS['en']['layers']}; data {SITE}/data/industry.json)"]
    for it in LAY["industry"]["items"]:
        L.append(f"- {PARK_NAMES[it['id']]['en']}: {lay_places(it, 'en')}; established {it['year']}; decree {it['decree']}" + (f"; residents {it['residents']} ({it['operating']} operating)" if it.get("residents") is not None else "")
                 + (f"; {it['area_ha']} ha" if it.get("area_ha") else "") + " [official]")
    L += ["", f"## Civilian higher-education institutions (official lists of the Ministry of Science and Education, checked {LAY['checked']}; data {SITE}/data/education.json)"]
    for n, u, k, a in LAY["education"]["items"]:
        L.append(f"- {n}: {geo()['names']['en']['units'][u]}; {a}; {LAYT['en']['kinds'][k]} [official]")
    L += ["", "## Facts"] + [f"- {f['txt']['en']}" for f in fact_items]
    L += ["", "## Sources"] + [f"- {s['id']}: {s.get('publisher')}; {s.get('homepage')}; licence {s.get('license')}; vintage {s.get('vintage')} [{s.get('tag')}]"
                              for s in SOURCES.values()]
    L += ["", "## Not published", "Military and critical-infrastructure data, personal data and political commentary are not part of CenPo."]
    (WEB / "llms-full.txt").write_text("\n".join(L) + "\n", encoding="utf-8")


def write_catalog():
    """/data/catalog.jsonld: schema.org DataCatalog of CenPo's datasets."""
    lic = "https://creativecommons.org/licenses/by/4.0/"
    ds = [
        {"@type": "Dataset", "@id": SITE + "/en/data/#dataset", "name": "CenPo: cities, districts and economic regions of Azerbaijan",
         "description": f"Official DSK statistics for {NU} cities and districts and 14 economic regions: population, area, density, wage, unemployment, "
                        "income, trade, investment; per-person values are marked as estimates.",
         "url": SITE + PATHS["en"]["data"], "license": lic, "inLanguage": [HREFLANG[l] for l in LANGS], "temporalCoverage": f"2019/{EY}",
         "spatialCoverage": "Azerbaijan", "creator": {"@id": SITE + "/#org"},
         "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/cenpo-units.csv"},
                          {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/cenpo-regions.csv"},
                          {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/units.json"}]},
        {"@type": "Dataset", "@id": SITE + "/en/earthquakes/#dataset", "name": "Earthquakes in and around Azerbaijan",
         "description": "Earthquakes from the EMSC-CSEM catalogue (USGS as a fallback) in 37.8-42.6 N, 44.0-51.8 E; last 30 days, year and 10 years. "
                        "Not the official record (Republican Seismic Survey Center, seismology.az).",
         "url": SITE + PATHS["en"]["quakes"], "license": lic, "isBasedOn": "https://www.seismicportal.eu", "creator": {"@id": SITE + "/#org"},
         "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{SITE}/api/quakes?range={r}"} for r in ("30d", "1y", "10y")]},
    ]
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["invest"] + "#dataset", "name": "Infrastructure and investment figures of Azerbaijan",
               "description": INVT["en"]["desc"], "url": SITE + PATHS["en"]["invest"], "license": lic, "creator": {"@id": SITE + "/#org"},
               "temporalCoverage": "2025/2027", "spatialCoverage": "Azerbaijan",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/invest.json"}]})
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["taxpayers"] + "#dataset", "name": "The 100 largest taxpayers of Azerbaijan, 2025",
               "description": TAXT["en"]["desc"].format(total=f"{TAX['total_million_azn']:,.1f}"), "url": SITE + PATHS["en"]["taxpayers"], "creator": {"@id": SITE + "/#org"},
               "isBasedOn": _taxpayers.FILE, "temporalCoverage": str(TAX["year"]), "spatialCoverage": "Azerbaijan",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/top-taxpayers.json"}]})
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["buyers"] + "#dataset", "name": "State buyers in Azerbaijan's public procurement",
               "description": "The 100 largest buyers on etender.gov.az (public contract list): contracts, amount, procurement method, largest legal suppliers and office place. "
                              "Amounts are CenPo estimates; no tax numbers and no natural persons.",
               "url": SITE + PATHS["en"]["buyers"], "license": lic, "creator": {"@id": SITE + "/#org"}, "isBasedOn": "https://etender.gov.az",
               "temporalCoverage": "2024/2026", "spatialCoverage": "Azerbaijan",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/buyers.json"},
                                {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/buyers.csv"}]})
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["companies"] + "#dataset", "name": "Profiles of Azerbaijan's large tender winners and taxpayers",
               "description": "About 130 companies: activity, website and contacts as published by the company itself (not verified by CenPo), rank among tender winners and taxpayers. No tax numbers, no personal data.",
               "url": SITE + PATHS["en"]["companies"], "license": lic, "creator": {"@id": SITE + "/#org"}, "spatialCoverage": "Azerbaijan",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/companies.json"},
                                {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/companies.csv"}]})
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["household"] + "#dataset", "name": "Household budget in Azerbaijan, 2025",
               "description": "DSK household survey 2025: monthly income and spending per person, income sources, spending structure; the 2026 living minimum and the 2025 average pension.",
               "url": SITE + PATHS["en"]["household"], "license": lic, "creator": {"@id": SITE + "/#org"}, "isBasedOn": _household.BULLETIN,
               "temporalCoverage": "2025", "spatialCoverage": "Azerbaijan",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/household.json"}]})
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["layers"] + "#dataset", "name": "Industrial parks and higher-education institutions of Azerbaijan",
               "description": LAYT["en"]["desc"], "url": SITE + PATHS["en"]["layers"], "license": lic, "creator": {"@id": SITE + "/#org"}, "spatialCoverage": "Azerbaijan",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/" + f} for f in ("industry.json", "education.json")]})
    ds.append({"@type": "Dataset", "@id": "https://huggingface.co/datasets/CENPO/az-fakt", "name": "AZ-Fakt: official facts about Azerbaijan",
               "description": "Official place names (4,589 settlements, AZ/EN/RU), DSK statistics for 75 cities and districts, and 745 sourced questions for testing language models.",
               "url": "https://huggingface.co/datasets/CENPO/az-fakt", "license": lic, "creator": {"@id": SITE + "/#org"}, "spatialCoverage": "Azerbaijan", "inLanguage": ["az", "en", "ru"],
               "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": "https://huggingface.co/datasets/CENPO/az-fakt/resolve/main/places.csv"},
                                {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": "https://huggingface.co/datasets/CENPO/az-fakt/resolve/main/units.csv"},
                                {"@type": "DataDownload", "encodingFormat": "application/jsonl", "contentUrl": "https://huggingface.co/datasets/CENPO/az-fakt/resolve/main/qa.jsonl"}]})
    ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["laws"] + "#dataset", "name": "Key laws and documents of Azerbaijan (register of links)",
               "description": LAWT["en"]["desc"], "url": SITE + PATHS["en"]["laws"], "license": lic, "creator": {"@id": SITE + "/#org"}, "spatialCoverage": "Azerbaijan",
               "isBasedOn": "https://e-qanun.az",
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/laws.json"}]})
    maps = maps_ready()
    if maps:
        ds.append({"@type": "Dataset", "@id": SITE + PATHS["en"]["maps"], "name": "Maps of Azerbaijan to download",
                   "description": "Administrative map, economic regions, Karabakh and East Zangezur, Nakhchivan and Baku districts on official boundaries; PNG, PDF, SVG in five languages.",
                   "url": SITE + PATHS["en"]["maps"], "license": lic, "creator": {"@id": SITE + "/#org"},
                   "distribution": [{"@type": "DataDownload", "encodingFormat": fmt, "contentUrl": f"{SITE}/maps/en/{m['file']['en']}.{x}"}
                                    for m in maps for x, fmt in (("png", "image/png"), ("pdf", "application/pdf"), ("svg", "image/svg+xml"))]})
    cat = {"@context": "https://schema.org", "@type": "DataCatalog", "@id": SITE + "/data/catalog.jsonld", "name": "CenPo data catalogue",
           "url": SITE + "/en/data/", "license": lic, "publisher": {"@type": "Organization", "@id": SITE + "/#org", "name": "CenPo", "url": SITE + "/"},
           "dataset": ds}
    (DATA / "catalog.jsonld").write_text(json.dumps(cat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# Infrastructure and investment (/az/investisiya/, /en/investment/ …): annual totals of rail and Baku Metro (DSK), the state
# budget for the reconstruction of Karabakh and East Zangezur and the returns, foreign direct investment (Central Bank) and the
# commitments of ADB, the World Bank and EBRD. Only official institutions' own figures, each with its source and date, only
# totals (no map of lines, stations or plants). pipeline/invest.json is the source; web/data/invest.json is the open copy.
INV = json.loads((Path(__file__).resolve().parent / "invest.json").read_text(encoding="utf-8"))
INV_SLUG_DUP = None
INVT = {
    "az": {"nav": "İnvestisiya və infrastruktur", "kicker": "Rəsmi rəqəmlər", "h1": "Azərbaycan: infrastruktur və investisiya rəqəmləri",
           "title": "Azərbaycan: dəmir yolu, metro, Qarabağın bərpası, xarici investisiyalar · CenPo",
           "desc": "Dəmir yolu və Bakı metrosunun illik ümumi göstəriciləri, Qarabağ və Şərqi Zəngəzurun bərpası üçün büdcə vəsaiti, xarici birbaşa investisiyalar və ADB, Dünya Bankı, EBRD öhdəlikləri: hər rəqəm rəsmi mənbə və tarixlə.",
           "lede": "Yalnız rəsmi qurumların öz açıqladığı rəqəmlər: hər birinin mənbəyi, tarixi və yoxlama tarixi göstərilir. Xətlərin, stansiyaların və müəssisələrin yeri göstərilmir, yalnız illik ümumi göstəricilər. Rəqəm azalırsa da, olduğu kimi yazılır.",
           "groups": {"national": "Ölkə iqtisadiyyatı: ÜDM, sənaye, investisiya, xarici ticarət (rəqəmlər 09.12.2026 tarixində DSK cədvəllərindən yoxlanıb)", "transport": "Nəqliyyat", "karabakh": "Qarabağ və Şərqi Zəngəzurun bərpası", "investment": "Xarici investisiyalar",
                      "ifi": "Beynəlxalq maliyyə qurumları"},
           "th": ["Göstərici", "Rəqəm", "İl və ya tarix", "Əvvəlki ilə görə", "Mənbə"], "plan": "plan", "more": "> ", "via": "oxunduğu səhifə",
           "checked": "Rəqəmlər {d} tarixində mənbələrlə yoxlanıb.", "vs": "{y} ilə nisbətən",
           "method_h": "Qaydalar", "method": ["Hər rəqəm özünü açıqlayan rəsmi qurumdan götürülür; qurumun öz səhifəsi əlçatan olmayanda rəqəmin oxunduğu xəbər agentliyi ayrıca göstərilir.",
                                              "Büdcə layihəsi və plan təsdiqlənmiş icra ilə qarışdırılmır: «plan» etiketi ilə işarələnir.",
                                              "Şərhlər və proqnozlar yoxdur. Eyni göstəricilər açıq data kimi: {json}."],
           "teaser": "Dəmir yolu və metro, Qarabağın bərpası, xarici investisiyalar: rəsmi rəqəmlər mənbə və tarixlə.", "open": "Rəqəmlərə bax →"},
    "en": {"nav": "Investment and infrastructure", "kicker": "Official figures", "h1": "Azerbaijan: infrastructure and investment figures",
           "title": "Azerbaijan: railways, metro, Karabakh reconstruction, foreign investment · CenPo",
           "desc": "Annual totals for the railways and Baku Metro, budget funds for the reconstruction of Karabakh and East Zangezur, foreign direct investment and the commitments of ADB, the World Bank and EBRD: each figure with its official source and date.",
           "lede": "Only figures that official institutions have published themselves: each with its source, date and the date we checked it. No lines, stations or plants are located; only annual totals. A figure that fell is written as it is.",
           "groups": {"national": "National economy: GDP, industry, investment, foreign trade (figures checked against DSK tables on 9 Dec 2026)", "transport": "Transport", "karabakh": "Reconstruction of Karabakh and East Zangezur", "investment": "Foreign investment",
                      "ifi": "International financial institutions"},
           "th": ["Indicator", "Figure", "Year or date", "Change on previous year", "Source"], "plan": "plan", "more": "more than ", "via": "read from",
           "checked": "Checked against the sources on {d}.", "vs": "vs {y}",
           "method_h": "Rules", "method": ["Each figure comes from the official institution that published it; when the institution's own page is not available, the news agency it was read from is named too.",
                                            "A draft budget or a plan is never mixed with executed figures: it carries the 'plan' tag.",
                                            "No commentary and no forecasts. The same figures as open data: {json}."],
           "teaser": "Railways and metro, Karabakh reconstruction, foreign investment: official figures with source and date.", "open": "See the figures →"},
    "tr": {"nav": "Yatırım ve altyapı", "kicker": "Resmî rakamlar", "h1": "Azerbaycan: altyapı ve yatırım rakamları",
           "title": "Azerbaycan: demiryolu, metro, Karabağ'ın yeniden inşası, yabancı yatırım · CenPo",
           "desc": "Demiryolu ve Bakü Metrosu yıllık toplamları, Karabağ ve Doğu Zengezur'un yeniden inşası için bütçe kaynakları, doğrudan yabancı yatırım ve ADB, Dünya Bankası, EBRD taahhütleri: her rakam resmî kaynağı ve tarihiyle.",
           "lede": "Yalnızca resmî kurumların kendi yayımladığı rakamlar: her birinin kaynağı, tarihi ve kontrol tarihi gösterilir. Hat, istasyon ve tesislerin yeri gösterilmez, yalnızca yıllık toplamlar yer alır. Düşen bir rakam da olduğu gibi yazılır.",
           "groups": {"national": "Ülke ekonomisi: GSYH, sanayi, yatırım, dış ticaret (rakamlar 9 Aralık 2026'da DSK tablolarıyla kontrol edildi)", "transport": "Ulaştırma", "karabakh": "Karabağ ve Doğu Zengezur'un yeniden inşası", "investment": "Yabancı yatırım",
                      "ifi": "Uluslararası finans kuruluşları"},
           "th": ["Gösterge", "Rakam", "Yıl veya tarih", "Önceki yıla göre", "Kaynak"], "plan": "plan", "more": "> ", "via": "okunduğu sayfa",
           "checked": "Rakamlar {d} tarihinde kaynaklarla kontrol edildi.", "vs": "{y} yılına göre",
           "method_h": "Kurallar", "method": ["Her rakam, onu yayımlayan resmî kurumdan alınır; kurumun kendi sayfasına ulaşılamadığında rakamın okunduğu haber ajansı da belirtilir.",
                                              "Bütçe taslağı veya plan, gerçekleşen rakamlarla karıştırılmaz: 'plan' etiketi taşır.",
                                              "Yorum ve tahmin yoktur. Aynı rakamlar açık veri olarak: {json}."],
           "teaser": "Demiryolu ve metro, Karabağ'ın yeniden inşası, yabancı yatırım: kaynak ve tarihli resmî rakamlar.", "open": "Rakamlara bak →"},
    "zh": {"nav": "投资与基础设施", "kicker": "官方数据", "h1": "阿塞拜疆：基础设施与投资数据",
           "title": "阿塞拜疆：铁路、地铁、卡拉巴赫重建、外国投资 · CenPo",
           "desc": "铁路和巴库地铁的年度总量、卡拉巴赫和东扎恩格祖尔重建的预算资金、外国直接投资以及亚行、世界银行和欧洲复兴开发银行的承诺：每个数字都注明官方来源和日期。",
           "lede": "只收录官方机构自己公布的数字：每个都注明来源、日期和我们核对的日期。不标注线路、车站和工厂的位置，只提供年度总量。下降的数字也照实写出。",
           "groups": {"national": "国民经济：GDP、工业、投资、对外贸易（数字已于2026年12月9日与DSK表格核对）", "transport": "交通", "karabakh": "卡拉巴赫和东扎恩格祖尔重建", "investment": "外国投资", "ifi": "国际金融机构"},
           "th": ["指标", "数字", "年份或日期", "较上年", "来源"], "plan": "计划", "more": "超过", "via": "读取自",
           "checked": "数字已于{d}与来源核对。", "vs": "对比{y}年",
           "method_h": "规则", "method": ["每个数字均来自发布它的官方机构；当机构自己的页面无法访问时，同时注明读取该数字的通讯社。",
                                         "预算草案或计划不会与已执行的数字混在一起：带有“计划”标签。",
                                         "不加评论，不作预测。同样的数据以开放数据形式提供：{json}。"],
           "teaser": "铁路和地铁、卡拉巴赫重建、外国投资：附来源和日期的官方数字。", "open": "查看数据 →"},
    "ru": {"nav": "Инвестиции и инфраструктура", "kicker": "Официальные данные", "h1": "Азербайджан: инфраструктура и инвестиции в цифрах",
           "title": "Азербайджан: железные дороги, метро, восстановление Карабаха, иностранные инвестиции · CenPo",
           "desc": "Годовые итоги по железным дорогам и Бакинскому метро, бюджетные средства на восстановление Карабаха и Восточного Зангезура, прямые иностранные инвестиции и обязательства АБР, Всемирного банка и ЕБРР: каждое число с официальным источником и датой.",
           "lede": "Только цифры, которые официальные учреждения опубликовали сами: у каждой указаны источник, дата и дата нашей проверки. Расположение линий, станций и предприятий не показывается, только годовые итоги. Если показатель упал, он записан как есть.",
           "groups": {"national": "Экономика страны: ВВП, промышленность, инвестиции, внешняя торговля (данные проверены по таблицам ГКС 9 декабря 2026 г.)", "transport": "Транспорт", "karabakh": "Восстановление Карабаха и Восточного Зангезура", "investment": "Иностранные инвестиции",
                      "ifi": "Международные финансовые институты"},
           "th": ["Показатель", "Значение", "Год или дата", "К предыдущему году", "Источник"], "plan": "план", "more": "более ", "via": "прочитано на странице",
           "checked": "Проверено по источникам {d}.", "vs": "к {y} г.",
           "method_h": "Правила", "method": ["Каждое число взято у официального учреждения, опубликовавшего его; если собственная страница учреждения недоступна, дополнительно указано агентство, на странице которого оно прочитано.",
                                             "Проект бюджета или план не смешиваются с исполненными данными: они помечены «план».",
                                             "Без комментариев и прогнозов. Те же данные как открытые данные: {json}."],
           "teaser": "Железные дороги и метро, восстановление Карабаха, иностранные инвестиции: официальные данные с источником и датой.", "open": "Смотреть цифры →"},
}


def inv_value(it, lang):
    d = it.get("d", 0)
    unit = INV["units"][it["unit"]][lang]
    sp = "" if lang == "zh" else NBSP
    pre = INVT[lang]["more"] if it.get("more_than") else ""
    return f"{pre}{num(it['value'], lang, d)}{sp}{unit}"


def inv_change(it, lang):
    if not it.get("prev"):
        return ""
    ch = (it["value"] - it["prev"]) / it["prev"]
    return pct(ch, lang, 1, True) if abs(ch) >= 0.0005 else pct(0, lang, 1)


def inv_period(it):
    return str(it.get("year") or it.get("asof") or "–")


def inv_source(it, lang):
    s = it["source"]
    via = f' <span class="dim">({INVT[lang]["via"]}: {esc(it["via"])})</span>' if it.get("via") else ""
    return f'<a href="{esc(s["url"])}" rel="noopener">{esc(s["name"])}</a>{via}'


OFFICIAL_SITES = [("President of the Republic of Azerbaijan", "https://president.az"), ("State Statistical Committee (DSK)", "https://www.stat.gov.az"),
                  ("Open Data Portal", "https://opendata.az"), ("AZPROMO", "https://azpromo.az"), ("Central Bank of Azerbaijan", "https://www.cbar.az")]
OFFICIAL_H = {"az": "Rəsmi mənbələr", "en": "Official sources", "tr": "Resmî kaynaklar", "zh": "官方来源", "ru": "Официальные источники"}
OFFICIAL_NOTE = {"az": "CenPo müstəqil layihədir, dövlət saytı deyil.", "en": "CenPo is an independent project, not a state website.",
                 "tr": "CenPo bağımsız bir projedir, devlet sitesi değildir.", "zh": "CenPo 是独立项目，不是政府网站。",
                 "ru": "CenPo — независимый проект, а не государственный сайт."}
OFFICIAL_NAMES = {"az": ["Azərbaycan Respublikasının Prezidenti", "Dövlət Statistika Komitəsi (DSK)", "Açıq Data Portalı", "AZPROMO", "Azərbaycan Mərkəzi Bankı"],
                  "en": None,
                  "tr": ["Azerbaycan Cumhurbaşkanı", "Devlet İstatistik Komitesi (DSK)", "Açık Veri Portalı", "AZPROMO", "Azerbaycan Merkez Bankası"],
                  "zh": ["阿塞拜疆共和国总统", "国家统计委员会（DSK）", "开放数据门户", "AZPROMO", "阿塞拜疆中央银行"],
                  "ru": ["Президент Азербайджанской Республики", "Государственный комитет по статистике (ГКС)", "Портал открытых данных", "AZPROMO", "Центральный банк Азербайджана"]}


def official_footer(lang):
    names = OFFICIAL_NAMES.get(lang) or [n for n, _ in OFFICIAL_SITES]
    links = " · ".join(f'<a href="{u}" rel="noopener">{esc(n)}</a>' for n, (_, u) in zip(names, OFFICIAL_SITES))
    return f'<p>{esc(OFFICIAL_H[lang])}: {links}. <span class="dim">{esc(OFFICIAL_NOTE[lang])}</span></p>'


def invest_ready():
    return bool(INV.get("items"))


def invest_teaser(lang):
    t = INVT[lang]
    return f'<section><h2><a href="{PATHS[lang]["invest"]}">{t["nav"]}</a></h2><p>{esc(t["teaser"])} <a href="{PATHS[lang]["invest"]}">{t["open"]}</a></p></section>'


def invest_page(lang):
    t = INVT[lang]
    alts = {l: PATHS[l]["invest"] for l in LANGS}
    by = {it["id"]: it for it in INV["items"]}
    cards = "".join(
        f'<div class="card"><div class="l">{esc(by[k]["label"][lang])}</div><div class="v">{inv_value(by[k], lang)}</div>'
        f'<div class="d">{esc(inv_period(by[k]))}' + (f' · {inv_change(by[k], lang)} {esc(t["vs"].format(y=by[k]["prev_year"]))}' if by[k].get("prev") else "") + "</div></div>"
        for k in ("fdi_2025", "kb_2025", "rail_pass", "adb"))
    sections = []
    for g in INV["groups"]:
        rows = []
        for it in (i for i in INV["items"] if i["group"] == g):
            plan = f' <span class="tag tag-estimate">{esc(t["plan"])}</span>' if it.get("plan") else ""
            ch = inv_change(it, lang)
            rows.append(f'<tr><td>{esc(it["label"][lang])}<div class="dim" style="font-size:13px">{esc(it["detail"][lang])}</div></td>'
                        f'<td class="n">{inv_value(it, lang)}</td><td class="n">{esc(inv_period(it))}{plan}</td>'
                        f'<td class="n">{ch}</td><td>{tag("official", lang)} {inv_source(it, lang)}</td></tr>')
        th = "".join(f'<th{" class=\"n\"" if i in (1, 2, 3) else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(t["th"]))
        sections.append(f'<section><h2>{esc(t["groups"][g])}</h2><div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>')
    method = "".join(f"<li>{esc(m).format(json='<a href=\"/data/invest.json\"><code>/data/invest.json</code></a>') if '{json}' in m else esc(m)}</li>"
                     for m in t["method"])
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1>
<p class="lede">{esc(t['lede'])}</p><p class="dim">{esc(t['checked'].format(d=date_l(INV['checked'], lang)))}</p></header>
<div class="cards cards4">{cards}</div>
{"".join(sections)}
<section><h2>{esc(t['method_h'])}</h2><ul class="src">{method}</ul></section>"""
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": t["desc"], "url": url,
              "inLanguage": HREFLANG[lang], "isAccessibleForFree": True, "license": "https://creativecommons.org/licenses/by/4.0/",
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": "2026-12-06",
              "spatialCoverage": "Azerbaijan",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/invest.json"}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], None)]
    write(alts, lang, page(lang, alts, t["title"], t["desc"], body, jsonld=jsonld, crumbs=crumbs))


def write_invest_json():
    """/data/invest.json: the figures with sources, in the pages' own numbers (no rounding beyond the source's)."""
    items = []
    for it in INV["items"]:
        o = {"id": it["id"], "group": it["group"], "label": {l: it["label"][l] for l in ("az", "en")}, "value": it["value"],
             "unit": it["unit"], "unit_label": {l: INV["units"][it["unit"]][l] for l in ("az", "en")}}
        for k in ("more_than", "plan"):
            if it.get(k):
                o[k] = True
        for k in ("year", "asof", "prev", "prev_year"):
            if it.get(k) not in (None, ""):
                o[k] = it[k]
        if it.get("prev"):
            o["change_pct"] = round((it["value"] - it["prev"]) / it["prev"] * 100, 1)
        o["detail"] = {l: it["detail"][l] for l in ("az", "en")}
        o["tag"] = "official"
        o["source"] = {"name": it["source"]["name"], "url": it["source"]["url"]}
        if it.get("via"):
            o["source"]["read_from"] = it["via"]
        items.append(o)
    out = {"title": "CenPo: infrastructure and investment figures of Azerbaijan", "checked": INV["checked"], "license": "CC BY 4.0",
           "note": INV["note"], "groups": INV["groups"], "items": items}
    (DATA / "invest.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# The 100 largest taxpayers (/az/vergi-odeyicileri/, /en/taxpayers/ …): the State Tax Service's own list for 2025, rank, name and
# receipts in million manat, nothing else; pipeline/taxpayers.py reads pipeline/top_taxpayers_2025.csv. The list has no
# address, district or branch of activity, so nothing here is placed on a map and no company is described. The five groups are
# CenPo's reading of words that stand in the name itself; every row is in exactly one group.
TAX_UNIT = {"az": "mln ₼", "en": "million AZN", "tr": "milyon manat", "zh": "百万马纳特", "ru": "млн манатов"}
TAXT = {
    "az": {"nav": "100 ən böyük vergi ödəyicisi", "kicker": "Rəsmi siyahı", "h1": "Azərbaycanın 100 ən böyük vergi ödəyicisi, 2025",
           "title": "Azərbaycanın 100 ən böyük vergi ödəyicisi (2025): rəsmi siyahı · CenPo",
           "desc": "Dövlət Vergi Xidmətinin 2025-ci il siyahısı: 100 vergi ödəyicisinin sırası və vergi daxilolması, cəmi {total} mln ₼; SOCAR strukturları, xarici şirkət nümayəndəlikləri və banklar üzrə pay.",
           "lede": "Bu, Dövlət Vergi Xidmətinin öz siyahısıdır: 2025-ci ildə ən çox vergi ödəyən və bu barədə məlumatın açıqlanmasına razılıq verən 100 vergi ödəyicisi (büdcə təşkilatları istisna olmaqla). Siyahıda yalnız sıra, ad və məbləğ var. VÖEN, ünvan, rayon və fəaliyyət sahəsi verilmir; ona görə bu şirkətləri xəritədə göstərmirik və nə ilə məşğul olduqlarını yazmırıq.",
           "cards": [("100 ödəyici cəmi", "2025, vergilər üzrə daxilolma"), ("1-ci yer", "ümumi məbləğin {p}"), ("İlk 10 ödəyici", "ümumi məbləğin {p}"), ("100-cü yer", "siyahıdakı ən kiçik məbləğ")],
           "groups_h": "Adda yazılana görə qruplar", "gth": ["Qrup", "Ödəyici sayı", "Daxilolma, mln ₼", "Pay"],
           "groups": {"socar": "SOCAR və strukturları", "foreign": "Xarici şirkətin nümayəndəliyi və ya filialı", "bank": "Banklar",
                      "public": "Publik hüquqi şəxslər", "other": "Digər (cəmiyyətlər, birliklər və s.)"},
           "list_h": "Bütün 100 ödəyici", "th": ["Yer", "Vergi ödəyicisi (rəsmi siyahıdakı ad)", "Qrup", "Daxilolma, mln ₼", "Pay"],
           "read": "Siyahı {d} tarixində rəsmi sənəddən oxunub.", "method_h": "Qaydalar",
           "method": ["Mənbə: {file} (İqtisadiyyat Nazirliyi yanında Dövlət Vergi Xidməti). Rəqəmlər dəyişdirilmədən götürülüb, cəmi 7 895,7 mln ₼ sənədin özündən yoxlanıb. Adlar sənəddəki kimidir, mətn qatında itən altı boşluq bərpa olunub.",
                      "Siyahıda yalnız məlumatın açıqlanmasına razılıq verən ödəyicilər var, büdcə təşkilatları çıxarılıb. Ona görə bu «hamının ən böyükləri» deyil: siyahıda olmayan şirkət siyahıdakından böyük ola bilər.",
                      "Qrup CenPo-nun hesabıdır: adda SOCAR, «Dövlət Neft Şirkəti» və ya «AR DNŞ» varsa SOCAR; «nümayəndəliyi» və ya «filialı» varsa xarici şirkət; «bank» varsa bank (bank olmayan kredit təşkilatı sayılmır); «publik hüquqi şəxs» varsa publik; qalanı digər. Sətir ilk uyğun qrupa düşür və hər sətir yalnız bir qrupdadır.",
                      "Şərh və proqnoz yoxdur. Eyni data açıq fayl kimi: {json}."],
           "teaser": "2025-ci ilin 100 ən böyük vergi ödəyicisi: sıra, ad və məbləğ, Dövlət Vergi Xidmətinin rəsmi siyahısı ilə.", "open": "Siyahıya bax →"},
    "en": {"nav": "100 largest taxpayers", "kicker": "Official list", "h1": "Azerbaijan's 100 largest taxpayers, 2025",
           "title": "Azerbaijan's 100 largest taxpayers (2025): the official list · CenPo",
           "desc": "The State Tax Service's 2025 list: rank and tax receipts of 100 taxpayers, {total} million AZN in all; the share of SOCAR units, representations of foreign companies and banks.",
           "lede": "This is the State Tax Service's own list: the 100 taxpayers that paid the most tax in 2025 and agreed to its disclosure (budget organisations excluded). The list gives only rank, name and amount. It has no tax number, address, district or branch of activity, so we do not put these companies on the map and do not say what they do.",
           "cards": [("100 taxpayers in all", "2025, tax receipts"), ("1st place", "{p} of the total"), ("Top 10 taxpayers", "{p} of the total"), ("100th place", "the smallest amount on the list")],
           "groups_h": "Groups by what the name says", "gth": ["Group", "Taxpayers", "Receipts, million AZN", "Share"],
           "groups": {"socar": "SOCAR and its units", "foreign": "Representation or branch of a foreign company", "bank": "Banks",
                      "public": "Public legal entities", "other": "Other (companies, associations, etc.)"},
           "list_h": "All 100 taxpayers", "th": ["Rank", "Taxpayer (name as in the official list)", "Group", "Receipts, million AZN", "Share"],
           "read": "The list was read from the official document on {d}.", "method_h": "Rules",
           "method": ["Source: {file} (State Tax Service under the Ministry of Economy). The figures are copied unchanged; the total of 7,895.7 million AZN was checked against the document itself. Names are as in the document, except six spaces that the text layer lost and we restored.",
                      "The list holds only taxpayers that agreed to disclosure, and budget organisations are left out. So it is not 'the largest of all': a company that is not on it may be larger than one that is.",
                      "The group is CenPo's reading: SOCAR if the name has SOCAR, 'Dövlət Neft Şirkəti' or 'AR DNŞ'; foreign company if it says 'nümayəndəliyi' (representation) or 'filialı' (branch); bank if it has 'bank' (a non-bank credit organisation does not count); public if it says 'publik hüquqi şəxs' (public legal entity); the rest are other. A row falls into the first group that fits, so every row is in exactly one.",
                      "No commentary and no forecasts. The same data as an open file: {json}."],
           "teaser": "The 100 largest taxpayers of 2025: rank, name and amount, from the State Tax Service's official list.", "open": "See the list →"},
    "tr": {"nav": "En büyük 100 vergi mükellefi", "kicker": "Resmî liste", "h1": "Azerbaycan'ın en büyük 100 vergi mükellefi, 2025",
           "title": "Azerbaycan'ın en büyük 100 vergi mükellefi (2025): resmî liste · CenPo",
           "desc": "Devlet Vergi Hizmeti'nin 2025 listesi: 100 mükellefin sırası ve vergi tahsilatı, toplam {total} milyon manat; SOCAR birimleri, yabancı şirket temsilcilikleri ve bankaların payı.",
           "lede": "Bu, Devlet Vergi Hizmeti'nin kendi listesidir: 2025'te en çok vergi ödeyen ve bilgilerinin açıklanmasına razı olan 100 mükellef (bütçe kuruluşları hariç). Listede yalnızca sıra, ad ve tutar vardır. Vergi numarası, adres, rayon ve faaliyet alanı verilmez; bu yüzden bu şirketleri haritada göstermiyor ve ne iş yaptıklarını yazmıyoruz.",
           "cards": [("100 mükellef toplamı", "2025, vergi tahsilatı"), ("1. sıra", "toplamın {p}'i"), ("İlk 10 mükellef", "toplamın {p}'i"), ("100. sıra", "listedeki en küçük tutar")],
           "groups_h": "Addaki ifadeye göre gruplar", "gth": ["Grup", "Mükellef sayısı", "Tahsilat, milyon manat", "Pay"],
           "groups": {"socar": "SOCAR ve birimleri", "foreign": "Yabancı şirketin temsilciliği veya şubesi", "bank": "Bankalar",
                      "public": "Kamu tüzel kişileri", "other": "Diğer (şirketler, birlikler vb.)"},
           "list_h": "100 mükellefin tamamı", "th": ["Sıra", "Mükellef (resmî listedeki ad)", "Grup", "Tahsilat, milyon manat", "Pay"],
           "read": "Liste {d} tarihinde resmî belgeden okundu.", "method_h": "Kurallar",
           "method": ["Kaynak: {file} (Ekonomi Bakanlığı'na bağlı Devlet Vergi Hizmeti). Rakamlar değiştirilmeden alındı; toplam 7.895,7 milyon manat belgenin kendisiyle kontrol edildi. Adlar belgedeki gibidir; yalnızca metin katmanında kaybolan altı boşluk geri konuldu.",
                      "Listede yalnızca bilgilerinin açıklanmasına razı olan mükellefler var, bütçe kuruluşları çıkarıldı. Bu yüzden 'hepsinin en büyükleri' değildir: listede olmayan bir şirket listedekinden büyük olabilir.",
                      "Grup CenPo'nun okumasıdır: adda SOCAR, 'Dövlət Neft Şirkəti' veya 'AR DNŞ' varsa SOCAR; 'nümayəndəliyi' (temsilcilik) veya 'filialı' (şube) varsa yabancı şirket; 'bank' varsa banka (banka olmayan kredi kuruluşu sayılmaz); 'publik hüquqi şəxs' (kamu tüzel kişisi) varsa kamu; kalanı diğer. Satır uyan ilk gruba düşer, yani her satır tek grupta yer alır.",
                      "Yorum ve tahmin yoktur. Aynı veri açık dosya olarak: {json}."],
           "teaser": "2025'in en büyük 100 vergi mükellefi: Devlet Vergi Hizmeti'nin resmî listesinden sıra, ad ve tutar.", "open": "Listeye bak →"},
    "zh": {"nav": "100 大纳税人", "kicker": "官方名单", "h1": "阿塞拜疆 100 大纳税人（2025 年）",
           "title": "阿塞拜疆 100 大纳税人（2025）：官方名单 · CenPo",
           "desc": "国家税务局 2025 年名单：100 名纳税人的排名和税款入库额，合计 {total} 百万马纳特；SOCAR 下属单位、外国公司代表处和银行所占份额。",
           "lede": "这是国家税务局自己公布的名单：2025 年纳税最多且同意公开信息的 100 名纳税人（不含预算机构）。名单只有排名、名称和金额，没有纳税人识别号、地址、地区和经营领域；因此我们不把这些公司标在地图上，也不写它们做什么。",
           "cards": [("100 名纳税人合计", "2025 年，税款入库"), ("第 1 名", "占总额的{p}"), ("前 10 名纳税人", "占总额的{p}"), ("第 100 名", "名单中的最小金额")],
           "groups_h": "按名称中的字样分组", "gth": ["分组", "纳税人数", "入库额（百万马纳特）", "占比"],
           "groups": {"socar": "SOCAR 及其下属单位", "foreign": "外国公司的代表处或分公司", "bank": "银行",
                      "public": "公法人", "other": "其他（公司、联合体等）"},
           "list_h": "全部 100 名纳税人", "th": ["排名", "纳税人（官方名单中的名称）", "分组", "入库额（百万马纳特）", "占比"],
           "read": "名单于{d}从官方文件读取。", "method_h": "规则",
           "method": ["来源：{file}（经济部下属国家税务局）。数字原样录入，合计 7 895.7 百万马纳特已对照文件本身核实。名称与文件一致，仅恢复了文本层丢失的六处空格。",
                      "名单只含同意公开的纳税人，预算机构不在其中。因此它不是“所有纳税人中最大的”：不在名单上的公司可能比名单上的更大。",
                      "分组是 CenPo 的判断：名称含 SOCAR、“Dövlət Neft Şirkəti”或“AR DNŞ”的归 SOCAR；含“nümayəndəliyi”（代表处）或“filialı”（分公司）的归外国公司；含“bank”的归银行（非银行信贷机构不算）；含“publik hüquqi şəxs”（公法人）的归公法人；其余归其他。每一行归入第一个符合的分组，因此只在一个分组中。",
                      "不加评论，不作预测。同样的数据以开放文件提供：{json}。"],
           "teaser": "2025 年 100 大纳税人：来自国家税务局官方名单的排名、名称和金额。", "open": "查看名单 →"},
    "ru": {"nav": "100 крупнейших налогоплательщиков", "kicker": "Официальный список", "h1": "100 крупнейших налогоплательщиков Азербайджана, 2025",
           "title": "100 крупнейших налогоплательщиков Азербайджана (2025): официальный список · CenPo",
           "desc": "Список Государственной налоговой службы за 2025 год: место и поступления налогов от 100 налогоплательщиков, всего {total} млн манатов; доля подразделений SOCAR, представительств иностранных компаний и банков.",
           "lede": "Это собственный список Государственной налоговой службы: 100 налогоплательщиков, заплативших больше всех налогов в 2025 году и согласившихся на раскрытие сведений (бюджетные организации исключены). В списке только место, название и сумма. Нет ИНН, адреса, района и вида деятельности, поэтому мы не наносим эти компании на карту и не пишем, чем они занимаются.",
           "cards": [("Всего 100 плательщиков", "2025, поступления налогов"), ("1-е место", "{p} от общей суммы"), ("Первые 10 плательщиков", "{p} от общей суммы"), ("100-е место", "наименьшая сумма в списке")],
           "groups_h": "Группы по тому, что написано в названии", "gth": ["Группа", "Плательщиков", "Поступления, млн манатов", "Доля"],
           "groups": {"socar": "SOCAR и её подразделения", "foreign": "Представительство или филиал иностранной компании", "bank": "Банки",
                      "public": "Публичные юридические лица", "other": "Прочие (общества, объединения и др.)"},
           "list_h": "Все 100 плательщиков", "th": ["Место", "Налогоплательщик (название по официальному списку)", "Группа", "Поступления, млн манатов", "Доля"],
           "read": "Список прочитан из официального документа {d}.", "method_h": "Правила",
           "method": ["Источник: {file} (Государственная налоговая служба при Министерстве экономики). Цифры взяты без изменений; итог 7 895,7 млн манатов проверен по самому документу. Названия как в документе, восстановлены только шесть пробелов, потерянных в текстовом слое.",
                      "В списке только плательщики, согласившиеся на раскрытие, бюджетные организации исключены. Поэтому это не «крупнейшие из всех»: компания, которой нет в списке, может быть крупнее той, что в нём есть.",
                      "Группа — это прочтение CenPo: SOCAR, если в названии есть SOCAR, «Dövlət Neft Şirkəti» или «AR DNŞ»; иностранная компания, если сказано «nümayəndəliyi» (представительство) или «filialı» (филиал); банк, если есть «bank» (небанковская кредитная организация не считается); публичное, если сказано «publik hüquqi şəxs» (публичное юридическое лицо); остальное — прочие. Строка попадает в первую подходящую группу, поэтому каждая строка только в одной.",
                      "Без комментариев и прогнозов. Те же данные как открытый файл: {json}."],
           "teaser": "100 крупнейших налогоплательщиков 2025 года: место, название и сумма из официального списка налоговой службы.", "open": "Смотреть список →"},
}


def tax_teaser(lang):
    t = TAXT[lang]
    return f'<section><h2><a href="{PATHS[lang]["taxpayers"]}">{t["nav"]}</a></h2><p>{esc(t["teaser"])} <a href="{PATHS[lang]["taxpayers"]}">{t["open"]}</a></p></section>'


def tax_page(lang):
    t = TAXT[lang]
    u = TAX_UNIT[lang]
    alts = {l: PATHS[l]["taxpayers"] for l in LANGS}
    total = TAX["total_million_azn"]
    share = lambda v: rate(v / total * 100, lang)  # noqa: E731
    vals = [num(total, lang, 1), num(TAX["first_million_azn"], lang, 1), num(TAX["top10_million_azn"], lang, 1), num(TAX["last_million_azn"], lang, 1)]
    dets = [t["cards"][0][1], t["cards"][1][1].format(p=rate(TAX["first_share_pct"], lang)),
            t["cards"][2][1].format(p=rate(TAX["top10_share_pct"], lang)), t["cards"][3][1]]
    cards = "".join(f'<div class="card"><div class="l">{esc(c[0])}, {esc(u)}</div><div class="v">{v}</div><div class="d">{esc(d)}</div></div>'
                    for c, v, d in zip(t["cards"], vals, dets))
    gth = "".join(f'<th{" class=\"n\"" if i else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(t["gth"]))
    grows = "".join(
        f'<tr><td>{esc(t["groups"][g])}</td><td class="n">{TAX["groups"][g]["count"]}</td>'
        f'<td class="n">{num(TAX["groups"][g]["million_azn"], lang, 1)}</td><td class="n">{rate(TAX["groups"][g]["share_pct"], lang)}</td></tr>'
        for g in _taxpayers.GROUPS)
    th = "".join(f'<th{" class=\"n\"" if i in (0, 3, 4) else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(t["th"]))
    rows = "".join(
        f'<tr><td class="n">{r["rank"]}</td><td>{esc(r["name"])}</td><td>{esc(t["groups"][r["group"]])}</td>'
        f'<td class="n">{num(r["million_azn"], lang, 1)}</td><td class="n">{share(r["million_azn"])}</td></tr>' for r in TAX["rows"])
    link = f'<a href="{_taxpayers.FILE}" rel="noopener">taxes.gov.az</a>'
    js = '<a href="/data/top-taxpayers.json"><code>/data/top-taxpayers.json</code></a>'
    method = "".join(f"<li>{esc(m).format(file=link, json=js)}</li>" for m in t["method"])
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1>
<p class="lede">{esc(t['lede'])}</p><p class="dim">{tag("official", lang)} {esc(t['read'].format(d=date_l('.'.join(reversed(TAX['read_on'].split('-'))), lang)))}</p></header>
<div class="cards cards4">{cards}</div>
<section><h2>{esc(t['groups_h'])} {tag("estimate", lang)}</h2><div class="tbl"><table><thead><tr>{gth}</tr></thead><tbody>{grows}</tbody></table></div></section>
<section><h2>{esc(t['list_h'])}</h2><div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div></section>
<section><h2>{esc(t['method_h'])}</h2><ul class="src">{method}</ul></section>"""
    desc = t["desc"].format(total=num(total, lang, 1))
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": desc, "url": url,
              "inLanguage": HREFLANG[lang], "isAccessibleForFree": True, "isBasedOn": _taxpayers.FILE,
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": TAX["read_on"],
              "temporalCoverage": str(TAX["year"]), "spatialCoverage": "Azerbaijan",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/top-taxpayers.json"}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], None)]
    write(alts, lang, page(lang, alts, t["title"], desc, body, jsonld=jsonld, crumbs=crumbs))


def write_tax_json():
    (DATA / "top-taxpayers.json").write_text(json.dumps(TAX, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# B2B company profiles (/az/sirketler/, /en/companies/ …): the winners of the largest public contracts and the 100 largest taxpayers
# that have an open site of their own. pipeline/companies.py holds the rules; ranks come from the two official lists and are never
# renumbered. What a company says about itself (activity, contacts) is copied from its own site and kept apart from the state figures.
CO_UNIT = {"az": "mln ₼", "en": "million AZN", "tr": "milyon manat", "zh": "百万马纳特", "ru": "млн манатов"}
COT = {
    "az": {"nav": "Şirkət profilləri", "kicker": "Şirkətlər", "h1": "Tender qalibləri və ən böyük vergi ödəyiciləri: şirkət profilləri",
           "title": "Şirkət profilləri: tender qalibləri və ən böyük vergi ödəyiciləri · CenPo",
           "desc": "{n} şirkətin profili: etender.gov.az-da ən böyük müqavilələrin qalibləri və 2025-ci ilin 100 ən böyük vergi ödəyicisi; fəaliyyət sahəsi, sayt və əlaqə şirkətin öz saytından, sıra rəsmi siyahılardan.",
           "lede": "İki rəsmi siyahı yan-yana: dövlət müqavilələrində ən çox məbləğ qazanan şirkətlər və 2025-ci ildə ən çox vergi ödəyən şirkətlər. Yalnız öz açıq saytı tapılan şirkətlərin profili göstərilir. Vergi sırası rəsmi siyahıdan, tender sırası 2024–2026 üzrə CenPo hesabından, fəaliyyət və əlaqə isə şirkətin öz saytından götürülüb; CenPo onu yoxlamayıb.",
           "cards": [("Profil", "öz saytı tapılan şirkət"), ("Hər iki siyahıda", "həm tender, həm vergi siyahısında"), ("Təsdiqlənib", "saytda ad və ya hüquqi forma uyğundur"), ("Ehtimal", "ad uyğundur, qalanı təsdiqlənməyib")],
           "tender_h": "Tender qalibləri (etender.gov.az, 2024–2026)", "tender_th": ["Yer", "Şirkət", "Müqavilə", "Məbləğ, mln ₼", "Vergi sırası"],
           "tax_h": "100 ən böyük vergi ödəyicisi (2025)", "tax_th": ["Yer", "Şirkət", "Daxilolma, mln ₼", "Tender sırası"],
           "gap": "Siyahılarda yalnız öz saytı tapılan şirkətlər var. Vergi sırası rəsmi siyahıdakı kimidir; tender sırası 2024–2026 üzrə bütün hüquqi şəxs qaliblər arasındadır. Nömrələr təkrar nömrələnmir, ona görə boşluqlar olur.",
           "prof_h": "Şirkət profilləri", "lab": {"activity": "Fəaliyyət", "site": "Sayt", "phone": "Telefon", "email": "E-poçt", "address": "Ünvan", "founded": "Təsis ili",
                                           "sources": "Mənbə", "note": "Qeyd", "none": "Saytda fəaliyyət təsviri oxunmadı.", "tender": "Tender qalibləri siyahısında {r}-ci yer (2024–2026)",
                                           "tax": "Ən çox vergi ödəyənlər siyahısında {r}-ci yer (2025)", "confirmed": "Təsdiqlənib", "probable": "Ehtimal",
                                           "txt_az": ""},
           "method_h": "Qaydalar",
           "method": ["Siyahılar: etender.gov.az-ın açıq müqavilə siyahısı (CenPo-nun hesabı) və Dövlət Vergi Xidmətinin 2025-ci il siyahısı. Vergi siyahısında VÖEN yoxdur, iki siyahıdakı şirkətlər adına görə uyğunlaşdırılıb.",
                      "190 adın hamısı açıq internetdə axtarılıb. Yalnız öz saytı (və ya dövlət və qrup səhifəsi) tapılanların profili göstərilir; qalanları göstərilmir.",
                      "«Təsdiqlənib»: saytda şirkətin adı və ya hüquqi forması yazılıb. «Ehtimal»: ad uyğundur, amma hüquqi forma, səhifə və ya dəqiq hüquqi şəxs təsdiqlənməyib (məsələn, qrup səhifəsi, robot qaydalarına görə oxunmayan sayt, saytdakı adın fərqli yazılması).",
                      "Fəaliyyət və əlaqə məlumatı şirkətin öz saytından qısaldılıb və Azərbaycan dilində yazılıb; CenPo onu yoxlamayıb. Heç bir şəxs adı verilmir, yalnız şirkətin ümumi poçt qutuları göstərilir.",
                      "Tender məbləği şirkətin qalib olduğu AZN müqavilələrin cəmidir (CenPo hesabı, rəsmi rəqəm deyil). Məbləği öz elan qiymətindən 30–100,5 dəfə böyük olan müqavilələr (ehtimal olunan texniki səhv) yüzdə biri ilə sayılıb; 1 mlrd ₼ və yuxarı tək müqavilələr kənarda saxlanılıb. «†» elanı toplanmamış iri müqavilənin yoxlanmadan sayıldığını göstərir.",
                      "Tender məlumatı yalnız 2024–2026-cı il müqavilələrinə görədir (elanlar bu illər üzrə toplanıb; miqyas səhvlərini yoxlamaq yalnız elanı olan müqavilələr üçün mümkündür). Tender sırası hüquqi şəxs qaliblər arasında CenPo hesabıdır, vergi sırası rəsmi siyahıdadır.",
                      "Bu, keyfiyyət reytinqi deyil; şərh və proqnoz yoxdur. Eyni data açıq fayl kimi: {json}."],
           "join": "Şirkətiniz burada varsa və məlumatını özünüz idarə etmək istəyirsinizsə, üzvlük səhifəsinə baxın.", "join_a": "Güc mərkəzinə qoşul",
           "teaser": "Tender qalibləri və ən böyük vergi ödəyiciləri: sıra, fəaliyyət və əlaqə, şirkətin öz saytından.", "open": "Profillərə bax →"},
    "en": {"nav": "Company profiles", "kicker": "Companies", "h1": "Tender winners and largest taxpayers: company profiles",
           "title": "Company profiles: tender winners and largest taxpayers · CenPo",
           "desc": "{n} company profiles: the winners of the largest contracts on etender.gov.az and the 100 largest taxpayers of 2025; activity, site and contacts from the company's own site, ranks from the official lists.",
           "lede": "Two official lists side by side: the companies that won the most in public contracts and the companies that paid the most tax in 2025. A company is profiled only when its own open site was found. The tax rank comes from the official list and the tender rank is CenPo's calculation for 2024–2026; activity and contacts are copied from the company's own site and CenPo has not checked them.",
           "cards": [("Profiles", "companies with an own site"), ("On both lists", "tender winners and taxpayers"), ("Confirmed", "name or legal form matches on the site"), ("Probable", "name matches, the rest is not confirmed")],
           "tender_h": "Tender winners (etender.gov.az, 2024–2026)", "tender_th": ["Rank", "Company", "Contracts", "Amount, million AZN", "Tax rank"],
           "tax_h": "100 largest taxpayers (2025)", "tax_th": ["Rank", "Company", "Receipts, million AZN", "Tender rank"],
           "gap": "The lists hold only companies whose own site was found. The tax rank is that of the official list; the tender rank is among all legal-entity winners of 2024–2026. Numbers are not renumbered, so there are gaps.",
           "prof_h": "Company profiles", "lab": {"activity": "Activity", "site": "Site", "phone": "Phone", "email": "E-mail", "address": "Address", "founded": "Founded",
                                           "sources": "Source", "note": "Note", "none": "No description of activity could be read on the site.", "tender": "Rank {r} among tender winners (2024–2026)",
                                           "tax": "Rank {r} among the largest taxpayers (2025)", "confirmed": "Confirmed", "probable": "Probable",
                                           "txt_az": "Text in Azerbaijani, as collected from the company's site."},
           "method_h": "Rules",
           "method": ["The lists: the open contract list of etender.gov.az (CenPo's arithmetic) and the State Tax Service's 2025 list. The tax list has no tax number, so companies on both lists were matched by name.",
                      "All 190 names were searched on the open web. Only companies with an own site (or a state or group page) are profiled; the rest are not shown.",
                      "'Confirmed': the site writes the company's name or legal form. 'Probable': the name matches but the legal form, the page or the exact legal entity is not confirmed (for example a group page, a site that robots rules kept unread, or a different spelling on the site).",
                      "Activity and contact details are shortened from the company's own site and written in Azerbaijani; CenPo has not checked them. No person is named; only the company's general mailboxes are shown.",
                      "The tender amount is the sum of the AZN contracts the company won (a CenPo calculation, not an official figure). Contracts whose amount is 30–100.5 times the estimate of their own announcement (a probable recording error) are counted at one hundredth; single contracts of 1 bn AZN and above are kept out. '†' marks a large contract counted without a linked announcement to check it against.",
                      "Tender data covers contracts of 2024–2026 only (announcements were collected for these years, and scale errors can be checked only for contracts that have an announcement). The tender rank is a CenPo calculation among legal-entity winners; the tax rank is that of the official list.",
                      "This is not a quality ranking; no commentary and no forecasts. The same data as an open file: {json}."],
           "join": "If your company is listed here and you want to manage its data yourself, see the membership page.", "join_a": "Join the centre of power",
           "teaser": "Tender winners and the largest taxpayers: rank, activity and contacts, from each company's own site.", "open": "See the profiles →"},
    "tr": {"nav": "Şirket profilleri", "kicker": "Şirketler", "h1": "İhale kazananları ve en büyük vergi mükellefleri: şirket profilleri",
           "title": "Şirket profilleri: ihale kazananları ve en büyük vergi mükellefleri · CenPo",
           "desc": "{n} şirket profili: etender.gov.az'da en büyük sözleşmeleri kazananlar ve 2025'in en büyük 100 vergi mükellefi; faaliyet, site ve iletişim şirketin kendi sitesinden, sıra resmî listelerden.",
           "lede": "İki resmî liste yan yana: kamu sözleşmelerinde en çok tutar kazanan şirketler ve 2025'te en çok vergi ödeyen şirketler. Yalnızca kendi açık sitesi bulunan şirketlerin profili gösterilir. Vergi sırası resmî listeden, ihale sırası 2024–2026 için CenPo hesabından, faaliyet ve iletişim bilgisi şirketin kendi sitesinden alınmıştır; CenPo bunları denetlememiştir.",
           "cards": [("Profil", "kendi sitesi bulunan şirket"), ("Her iki listede", "hem ihale hem vergi listesinde"), ("Doğrulandı", "sitede ad veya hukuki biçim uyuyor"), ("Olası", "ad uyuyor, gerisi doğrulanmadı")],
           "tender_h": "İhale kazananları (etender.gov.az, 2024–2026)", "tender_th": ["Sıra", "Şirket", "Sözleşme", "Tutar, milyon manat", "Vergi sırası"],
           "tax_h": "En büyük 100 vergi mükellefi (2025)", "tax_th": ["Sıra", "Şirket", "Tahsilat, milyon manat", "İhale sırası"],
           "gap": "Listelerde yalnızca kendi sitesi bulunan şirketler var. Vergi sırası resmî listedeki gibidir; ihale sırası 2024–2026 yıllarındaki tüm tüzel kişi kazananlar arasındadır. Numaralar yeniden verilmez, bu yüzden boşluklar olur.",
           "prof_h": "Şirket profilleri", "lab": {"activity": "Faaliyet", "site": "Site", "phone": "Telefon", "email": "E-posta", "address": "Adres", "founded": "Kuruluş yılı",
                                           "sources": "Kaynak", "note": "Not", "none": "Sitede faaliyet açıklaması okunamadı.", "tender": "İhale kazananları listesinde {r}. sıra (2024–2026)",
                                           "tax": "En çok vergi ödeyenler listesinde {r}. sıra (2025)", "confirmed": "Doğrulandı", "probable": "Olası",
                                           "txt_az": "Metin Azerbaycan Türkçesindedir, şirketin sitesinden derlendiği gibi."},
           "method_h": "Kurallar",
           "method": ["Listeler: etender.gov.az'ın açık sözleşme listesi (CenPo'nun hesabı) ve Devlet Vergi Hizmeti'nin 2025 listesi. Vergi listesinde vergi numarası yok; iki listedeki şirketler adla eşleştirildi.",
                      "190 adın hepsi açık internette arandı. Yalnızca kendi sitesi (veya devlet ya da grup sayfası) bulunanların profili gösterilir; diğerleri gösterilmez.",
                      "'Doğrulandı': sitede şirketin adı veya hukuki biçimi yazıyor. 'Olası': ad uyuyor ama hukuki biçim, sayfa veya tam tüzel kişi doğrulanmadı (örneğin grup sayfası, robot kuralları nedeniyle okunamayan site, sitede farklı yazılmış ad).",
                      "Faaliyet ve iletişim bilgisi şirketin kendi sitesinden kısaltıldı ve Azerbaycan Türkçesiyle yazıldı; CenPo bunları denetlememiştir. Hiçbir kişi adı verilmez, yalnızca şirketin genel posta kutuları gösterilir.",
                      "İhale tutarı şirketin kazandığı manat sözleşmelerin toplamıdır (CenPo hesabı, resmî rakam değil). Tutarı kendi ilanındaki tahmini bedelin 30–100,5 katı olan sözleşmeler (olası kayıt hatası) yüzde biriyle sayıldı; 1 milyar manat ve üzeri tek sözleşmeler dışarıda tutuldu. '†' ilanı toplanmamış büyük bir sözleşmenin denetlenmeden sayıldığını gösterir.",
                      "İhale verisi yalnızca 2024–2026 sözleşmelerini kapsar (ilanlar bu yıllar için toplandı; ölçek hataları yalnızca ilanı olan sözleşmelerde denetlenebilir). İhale sırası tüzel kişi kazananlar arasında CenPo hesabıdır, vergi sırası resmî listededir.",
                      "Bu bir kalite sıralaması değildir; yorum ve tahmin yoktur. Aynı veri açık dosya olarak: {json}."],
           "join": "Şirketiniz burada yer alıyorsa ve verisini kendiniz yönetmek istiyorsanız üyelik sayfasına bakın.", "join_a": "Güç merkezine katıl",
           "teaser": "İhale kazananları ve en büyük vergi mükellefleri: sıra, faaliyet ve iletişim, şirketin kendi sitesinden.", "open": "Profillere bak →"},
    "zh": {"nav": "企业档案", "kicker": "企业", "h1": "中标企业与最大纳税人：企业档案",
           "title": "企业档案：中标企业与最大纳税人 · CenPo",
           "desc": "{n} 家企业档案：etender.gov.az 上最大合同的中标企业和 2025 年 100 大纳税人；业务、网站和联系方式来自企业自己的网站，排名来自官方名单。",
           "lede": "两份官方名单并列：公共合同中中标金额最多的企业，以及 2025 年纳税最多的企业。只有找到自己公开网站的企业才有档案。纳税排名来自官方名单，中标排名为 CenPo 对 2024–2026 年的计算；业务和联系方式摘自企业自己的网站，CenPo 未核实。",
           "cards": [("档案", "有自己网站的企业"), ("两份名单都有", "既是中标企业也是大纳税人"), ("已确认", "网站上的名称或法律形式一致"), ("可能", "名称一致，其余未确认")],
           "tender_h": "中标企业（etender.gov.az，2024–2026）", "tender_th": ["排名", "企业", "合同数", "金额（百万马纳特）", "纳税排名"],
           "tax_h": "100 大纳税人（2025）", "tax_th": ["排名", "企业", "入库额（百万马纳特）", "中标排名"],
           "gap": "名单中只有找到自己网站的企业。纳税排名与官方名单一致；中标排名是 2024–2026 年全部法人中标企业中的排名。序号不重新编号，因此会有空缺。",
           "prof_h": "企业档案", "lab": {"activity": "业务", "site": "网站", "phone": "电话", "email": "电子邮件", "address": "地址", "founded": "成立年份",
                                    "sources": "来源", "note": "备注", "none": "网站上未能读到业务说明。", "tender": "中标企业名单第 {r} 名（2024–2026）",
                                    "tax": "大纳税人名单第 {r} 名（2025）", "confirmed": "已确认", "probable": "可能",
                                    "txt_az": "文本为阿塞拜疆语，摘自企业网站。"},
           "method_h": "规则",
           "method": ["名单：etender.gov.az 的公开合同列表（CenPo 计算）和国家税务局 2025 年名单。税务名单没有纳税人识别号，两份名单中的企业按名称匹配。",
                      "190 个名称全部在公开网络上检索。只展示找到自己网站（或国家、集团页面）的企业；其余不展示。",
                      "“已确认”：网站上写有企业名称或法律形式。“可能”：名称一致，但法律形式、页面或具体法人未确认（例如集团页面、因 robots 规则无法读取的网站、网站上名称写法不同）。",
                      "业务和联系方式摘自企业自己的网站并缩写，使用阿塞拜疆语；CenPo 未核实。不出现任何个人姓名，只显示企业的通用邮箱。",
                      "中标金额是企业所中马纳特合同的合计（CenPo 的计算，不是官方数字）。金额为自身公告估价 30–100.5 倍的合同（可能的录入错误）按百分之一计入；单笔 10 亿马纳特及以上的合同不计入。“†”表示有一笔大额合同没有可核对的公告，未经核对即计入。",
                      "招标数据仅涵盖 2024–2026 年的合同（这几年的公告已收集，只有带公告的合同才能核对量级错误）。中标排名是 CenPo 在法人中标企业中的计算，纳税排名取自官方名单。",
                      "这不是质量排名；没有评论和预测。同样的数据以开放文件提供：{json}。"],
           "join": "如果您的企业在此列出，并希望自己管理数据，请查看会员页面。", "join_a": "加入力量中心",
           "teaser": "中标企业与最大纳税人：排名、业务和联系方式，来自企业自己的网站。", "open": "查看档案 →"},
    "ru": {"nav": "Профили компаний", "kicker": "Компании", "h1": "Победители тендеров и крупнейшие налогоплательщики: профили компаний",
           "title": "Профили компаний: победители тендеров и крупнейшие налогоплательщики · CenPo",
           "desc": "{n} профилей компаний: победители крупнейших контрактов на etender.gov.az и 100 крупнейших налогоплательщиков 2025 года; деятельность, сайт и контакты с собственного сайта компании, места из официальных списков.",
           "lede": "Два официальных списка рядом: компании, выигравшие больше всего в государственных контрактах, и компании, заплатившие больше всех налогов в 2025 году. Профиль показан, только если найден собственный открытый сайт компании. Место по налогам взято из официального списка, место по тендерам — расчёт CenPo за 2024–2026; деятельность и контакты скопированы с собственного сайта компании, CenPo их не проверял.",
           "cards": [("Профилей", "компаний с собственным сайтом"), ("В обоих списках", "и победитель тендеров, и налогоплательщик"), ("Подтверждено", "на сайте совпадает название или форма"), ("Вероятно", "название совпадает, остальное не подтверждено")],
           "tender_h": "Победители тендеров (etender.gov.az, 2024–2026)", "tender_th": ["Место", "Компания", "Контрактов", "Сумма, млн манатов", "Место по налогам"],
           "tax_h": "100 крупнейших налогоплательщиков (2025)", "tax_th": ["Место", "Компания", "Поступления, млн манатов", "Место по тендерам"],
           "gap": "В списках только компании с найденным собственным сайтом. Место по налогам — как в официальном списке; место по тендерам — среди всех юридических лиц-победителей 2024–2026. Номера не пересчитываются, поэтому есть пропуски.",
           "prof_h": "Профили компаний", "lab": {"activity": "Деятельность", "site": "Сайт", "phone": "Телефон", "email": "Эл. почта", "address": "Адрес", "founded": "Год основания",
                                           "sources": "Источник", "note": "Примечание", "none": "Описание деятельности на сайте прочитать не удалось.", "tender": "{r}-е место среди победителей тендеров (2024–2026)",
                                           "tax": "{r}-е место среди крупнейших налогоплательщиков (2025)", "confirmed": "Подтверждено", "probable": "Вероятно",
                                           "txt_az": "Текст на азербайджанском, как собран с сайта компании."},
           "method_h": "Правила",
           "method": ["Списки: открытый список контрактов etender.gov.az (расчёт CenPo) и список Государственной налоговой службы за 2025 год. В налоговом списке нет налогового номера, компании из двух списков сопоставлены по названию.",
                      "Все 190 названий искали в открытом интернете. Профиль показан только у компаний с собственным сайтом (или государственной или групповой страницей); остальные не показаны.",
                      "«Подтверждено»: на сайте написано название или правовая форма компании. «Вероятно»: название совпадает, но правовая форма, страница или точное юридическое лицо не подтверждены (например, страница группы, сайт, который не прочитался из-за правил robots, иное написание названия на сайте).",
                      "Деятельность и контакты сокращены с собственного сайта компании и написаны на азербайджанском; CenPo их не проверял. Имена людей не приводятся, показаны только общие почтовые ящики компаний.",
                      "Сумма по тендерам — это сумма контрактов в манатах, которые выиграла компания (расчёт CenPo, не официальная цифра). Контракты, сумма которых в 30–100,5 раза больше оценки их собственного объявления (вероятная ошибка записи), посчитаны в одну сотую; отдельные контракты от 1 млрд манатов не учтены. «†» значит, что крупный контракт посчитан без найденного объявления, с которым его можно сверить.",
                      "Данные по тендерам охватывают только контракты 2024–2026 годов (объявления собраны за эти годы, ошибки масштаба можно проверить только у контрактов с объявлением). Место по тендерам — расчёт CenPo среди юридических лиц-победителей, место по налогам — из официального списка.",
                      "Это не рейтинг качества; комментариев и прогнозов нет. Те же данные как открытый файл: {json}."],
           "join": "Если ваша компания здесь есть и вы хотите сами управлять её данными, посмотрите страницу членства.", "join_a": "Присоединиться к центру силы",
           "teaser": "Победители тендеров и крупнейшие налогоплательщики: место, деятельность и контакты с сайта каждой компании.", "open": "Смотреть профили →"},
}
CO = _companies.build()


def co_teaser(lang):
    t = COT[lang]
    return f'<section><h2><a href="{PATHS[lang]["companies"]}">{t["nav"]}</a></h2><p>{esc(t["teaser"])} <a href="{PATHS[lang]["companies"]}">{t["open"]}</a></p></section>'


def co_page(lang):
    t = COT[lang]
    lab = t["lab"]
    u = CO_UNIT[lang]
    alts = {l: PATHS[l]["companies"] for l in LANGS}
    rows = CO["companies"]
    by_id = {r["id"]: r for r in rows}
    n = CO["counts"]
    vals = [n["profiles"], n["both"], n["confirmed"], n["probable"]]
    cards = "".join(f'<div class="card"><div class="l">{esc(c[0])}</div><div class="v">{num(v, lang)}</div><div class="d">{esc(c[1])}</div></div>'
                    for c, v in zip(t["cards"], vals))
    conf = lambda r: f'<span class="tag tag-{"official" if r["confidence"] == "confirmed" else "estimate"}">{esc(lab[r["confidence"]])}</span>'  # noqa: E731
    link = lambda r: f'<a href="#c-{r["id"]}">{esc(r["name"])}</a> {conf(r)}'  # noqa: E731
    tender = sorted((r for r in rows if "tender" in r), key=lambda r: r["tender"]["rank"])
    tax = sorted((r for r in rows if "tax" in r), key=lambda r: r["tax"]["rank"])
    th_t = list(t["tender_th"][:4]) + ["2024", "2025", "2026"] + [t["tender_th"][4]]
    th1 = "".join(f'<th{" class=\"n\"" if i != 1 else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(th_t))
    th2 = "".join(f'<th{" class=\"n\"" if i in (0, 2, 3) else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(t["tax_th"]))
    rows1 = "".join(
        f'<tr><td class="n" data-v="{r["tender"]["rank"]}">{r["tender"]["rank"]}</td><td>{link(r)}</td><td class="n" data-v="{r["tender"]["contracts"]}">{num(r["tender"]["contracts"], lang)}</td>'
        f'<td class="n" data-v="{r["tender"]["million_azn"]}">{num(r["tender"]["million_azn"], lang, 1)}{" †" if r["tender"]["unverified_large"] else ""}</td>'
        + "".join(f'<td class="n" data-v="{(r["tender"].get("years", {}).get(y) or {}).get("million_azn", 0)}">{num(r["tender"]["years"][y]["million_azn"], lang, 1) if y in r["tender"].get("years", {}) else "–"}</td>' for y in ("2024", "2025", "2026")) +
        f'<td class="n" data-v="{r["tax"]["rank"] if "tax" in r else 9999}">{r["tax"]["rank"] if "tax" in r else "–"}</td></tr>' for r in tender)
    rows2 = "".join(
        f'<tr><td class="n" data-v="{r["tax"]["rank"]}">{r["tax"]["rank"]}</td><td>{link(r)}</td><td class="n" data-v="{r["tax"]["million_azn"]}">{num(r["tax"]["million_azn"], lang, 1)}</td>'
        f'<td class="n" data-v="{r["tender"]["rank"] if "tender" in r else 9999}">{r["tender"]["rank"] if "tender" in r else "–"}</td></tr>' for r in tax)

    def profile(r):
        d = []
        az = ' lang="az"' if lang != "az" else ""
        d.append(f'<dt>{esc(lab["activity"])}</dt><dd{az}>{esc(r["activity"]) if r.get("activity") else esc(lab["none"])}</dd>')
        host = re.sub(r"^https?://(www\.)?", "", r["site"]).rstrip("/")
        d.append(f'<dt>{esc(lab["site"])}</dt><dd><a href="{esc(r["site"])}" rel="noopener nofollow">{esc(host)}</a></dd>')
        for k in ("phone", "email", "address", "founded"):
            if r.get(k):
                d.append(f'<dt>{esc(lab[k])}</dt><dd{az if k == "address" else ""}>{esc(r[k])}</dd>')
        if r.get("note"):
            d.append(f'<dt>{esc(lab["note"])}</dt><dd{az}>{esc(r["note"])}</dd>')
        if r.get("sources"):
            src = ", ".join(f'<a href="{esc(s)}" rel="noopener nofollow">{esc(re.sub(r"^https?://(www\.)?", "", s).split("/")[0])}</a>' for s in r["sources"])
            d.append(f'<dt>{esc(lab["sources"])}</dt><dd>{src}</dd>')
        ranks = []
        if "tender" in r:
            ranks.append(esc(lab["tender"].format(r=r["tender"]["rank"])))
        if "tax" in r:
            ranks.append(esc(lab["tax"].format(r=r["tax"]["rank"])))
        return (f'<details class="co" id="c-{r["id"]}"><summary><span class="nm">{esc(r["name"])}</span> {conf(r)}</summary>'
                f'<p class="rk">{" · ".join(ranks)}</p><dl>{"".join(d)}</dl></details>')

    order = sorted(rows, key=lambda r: (min(r["tender"]["rank"] if "tender" in r else 999, 999), r["tax"]["rank"] if "tax" in r else 999))
    profiles = "".join(profile(r) for r in order)
    jslink = '<a href="/data/companies.json"><code>/data/companies.json</code></a>'
    method = "".join(f"<li>{esc(m).format(json=jslink)}</li>" for m in t["method"])
    az_note = f'<p class="dim">{esc(lab["txt_az"])}</p>' if lab["txt_az"] else ""
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1>
<p class="lede">{esc(t['lede'])}</p><p class="dim">{esc(t['gap'])}</p></header>
<div class="cards cards4">{cards}</div>
<section><h2>{esc(t['tender_h'])} {tag("estimate", lang)}</h2>{filter_row(lang, "tbl-tender", "companies.csv")}<div class="tbl"><table class="sortable" id="tbl-tender"><thead><tr>{th1}</tr></thead><tbody>{rows1}</tbody></table></div></section>
<section><h2>{esc(t['tax_h'])} {tag("official", lang)}</h2>{filter_row(lang, "tbl-tax")}<div class="tbl"><table class="sortable" id="tbl-tax"><thead><tr>{th2}</tr></thead><tbody>{rows2}</tbody></table></div></section>
<section><h2>{esc(t['prof_h'])}</h2>{az_note}<div class="cos">{profiles}</div></section>
<section><h2>{esc(t['method_h'])}</h2><ul class="src">{method}</ul>
<p>{esc(t['join'])} <a href="{PATHS[lang]['join']}">{esc(t['join_a'])} →</a></p></section>"""
    desc = t["desc"].format(n=n["profiles"])
    url = SITE + alts[lang]
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": desc, "url": url,
              "inLanguage": HREFLANG[lang], "isAccessibleForFree": True,
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": CO["collected_on"],
              "spatialCoverage": "Azerbaijan",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/companies.json"}]}
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], None)]
    write(alts, lang, page(lang, alts, t["title"], desc, body, jsonld=jsonld, crumbs=crumbs))


def write_co_json():
    (DATA / "companies.json").write_text(json.dumps(CO, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# The 100 largest buyers of public contracts (/az/alicilar/, /en/buyers/ …) and one page per buyer (/az/alicilar/<id>/): CenPo's
# arithmetic on the public contract list of etender.gov.az; pipeline/buyers.py holds the rules. Named suppliers are legal entities
# only; natural persons are counted, never named. A named supplier links to its company profile when it has one.
BUY_SLUG = {"az": "alicilar", "en": "buyers", "tr": "alicilar", "zh": "buyers", "ru": "buyers"}
for _l in LANGS:
    PATHS[_l]["buyers"] = f"/{_l}/{BUY_SLUG[_l]}/"
BUYT = {
    "az": {"nav": "Dövlət alıcıları", "kicker": "Açıq portal datası", "h1": "Dövlət alıcıları: kim nə qədər alır, kimdən",
           "title": "Dövlət alıcıları: ən böyük 100 alıcı qurum, müqavilə məbləği və təchizatçılar · CenPo",
           "desc": "etender.gov.az-ın açıq müqavilə siyahısına görə ən böyük 100 alıcı qurum: müqavilə sayı, məbləğ, satınalma üsulu, illər və ən böyük təchizatçılar; ilk 100 ümumi məbləğin {p} təşkil edir.",
           "lede": "Portalın açıq müqavilə siyahısında {buyers} alıcı var. Aşağıda məbləğinə görə ən böyük 100-ü: hər birinin səhifəsində illər üzrə məbləğ, satınalma üsulları və ən böyük təchizatçılar. Hamısı portalın özünün dərc etdiyi sətirlərdən CenPo-nun hesabıdır; şərh və proqnoz yoxdur.",
           "cards": [("Alıcı", "portalın açıq siyahısında"), ("İlk 100-ün payı", "ümumi məbləğin"), ("Ümumi məbləğ", "2024–2026, düzəlişlə"), ("Oxunub", "portalın açıq siyahısı")],
           "th": ["Yer", "Alıcı qurum", "Müqavilə", "Məbləğ, mln ₼", "Pay", "İlk 5 təchizatçının payı"], "n_h": "Bütün 100 alıcı",
           "d_cards": [("Məbləğ", "{a}–{b}"), ("Müqavilə", "AZN müqavilələr"), ("Hüquqi təchizatçı", "ada görə say"), ("İlk 5-in payı", "alıcının məbləğindən")],
           "years_h": "İllər üzrə məbləğ", "yth": ["İl", "Məbləğ, mln ₼"], "meth_h": "Satınalma üsulu", "mth": ["Üsul", "Müqavilə", "Məbləğ, mln ₼", "Pay"],
           "types": {"open": "Açıq tender", "single": "Tək mənbə (Single Source)", "quote": "Kotirovka", "direct": "Birbaşa satınalma", "other": "Digər"},
           "sup_h": "Ən böyük təchizatçılar (hüquqi şəxslər)", "sth": ["Təchizatçı", "Müqavilə", "Məbləğ, mln ₼", "Pay"],
           "sup_link": "Şirkət profili", "notes_h": "Bu alıcının qeydləri",
           "nat": "Fiziki şəxs təchizatçılar adla göstərilmir: {c} müqavilə, {m} mln ₼.", "unc": "Növü təyin olunmayan təchizatçılar adla göstərilmir: {c} müqavilə, {m} mln ₼.",
           "fix": "{c} müqavilənin məbləği öz elanının qiymətindən 30–100,5 dəfə böyük olduğu üçün (ehtimal olunan texniki səhv) yüzdə biri ilə sayılıb: portalda {p} mln ₼, CenPo hesabı {q} mln ₼.",
           "unv": "{c} iri müqavilə (100 mln ₼ və yuxarı) elanı toplanmadığı üçün yoxlanmadan sayılıb.",
           "all": "Bütün alıcılar", "back": "← Siyahıya qayıt", "single_note": "«Tək mənbə» və «Birbaşa» açıq rəqabətsiz üsullardır; bu, qaydasızlıq demək deyil, yalnız satınalma üsulunun adıdır.",
           "read": "Portalın siyahısı {d} tarixinədək oxunub.", "method_h": "Qaydalar",
           "method": ["Mənbə: {portal} ictimai müqavilə siyahısı. Yalnız AZN müqavilələr; natamam sətirlər, sıfır və mənfi məbləğlər çıxarılıb; 2024–2026.",
                      "Məbləği öz elanının qiymətindən 30–100,5 dəfə böyük olan müqavilələr (ehtimal olunan qəpik/manat yazılış səhvi) yüzdə biri ilə sayılıb, portalın məbləği yanında göstərilir. 1 mlrd ₼ və yuxarı tək müqavilələr cəmlərdən kənardadır.",
                      "Təchizatçı hüquqi şəxsdirsə adı göstərilir. Fiziki şəxslər yalnız say və məbləğlə sayılır, vergi nömrələri dərc olunmur.",
                      "Hamısı CenPo-nun hesabıdır («təxmin»), rəsmi rəqəm deyil. Şərh və proqnoz yoxdur. Eyni data açıq fayl kimi: {json}."],
           "teaser": "Ən böyük 100 dövlət alıcısı: məbləğ, satınalma üsulu, illər və ən böyük təchizatçılar, portalın açıq siyahısından.", "open": "Alıcılara bax →"},
    "en": {"nav": "Public buyers", "kicker": "Open portal data", "h1": "Public buyers: who buys how much, and from whom",
           "title": "Public buyers: the 100 largest contracting bodies, amounts and suppliers · CenPo",
           "desc": "The 100 largest buyers on the open contract list of etender.gov.az: contracts, amounts, procurement method, years and largest suppliers; the top 100 make up {p} of the total.",
           "lede": "The portal's open contract list has {buyers} buyers. Below are the 100 largest by amount: each page shows the amount by year, the procurement methods and the largest suppliers. All of it is CenPo's arithmetic on rows the portal itself publishes; no commentary and no forecasts.",
           "cards": [("Buyers", "on the portal's open list"), ("Share of the top 100", "of the total amount"), ("Total amount", "2024–2026, corrected"), ("Read", "the portal's open list")],
           "th": ["Rank", "Buyer", "Contracts", "Amount, million AZN", "Share", "Share of the top 5 suppliers"], "n_h": "All 100 buyers",
           "d_cards": [("Amount", "{a}–{b}"), ("Contracts", "AZN contracts"), ("Legal suppliers", "counted by name"), ("Top 5 share", "of the buyer's amount")],
           "years_h": "Amount by year", "yth": ["Year", "Amount, million AZN"], "meth_h": "Procurement method", "mth": ["Method", "Contracts", "Amount, million AZN", "Share"],
           "types": {"open": "Open tender", "single": "Single Source", "quote": "Request for quotations", "direct": "Direct purchase", "other": "Other"},
           "sup_h": "Largest suppliers (legal entities)", "sth": ["Supplier", "Contracts", "Amount, million AZN", "Share"],
           "sup_link": "Company profile", "notes_h": "Notes on this buyer",
           "nat": "Natural-person suppliers are not named: {c} contracts, {m} million AZN.", "unc": "Suppliers of unclassified type are not named: {c} contracts, {m} million AZN.",
           "fix": "{c} contracts were counted at one hundredth because their amount is 30–100.5 times the price of their own announcement (a probable recording error): the portal shows {p} million AZN, CenPo's calculation is {q} million AZN.",
           "unv": "{c} large contracts (100 million AZN and above) were counted unchecked because their announcement was not collected.",
           "all": "All buyers", "back": "← Back to the list", "single_note": "'Single Source' and 'Direct' are methods without open competition; this does not mean irregularity, it is only the name of the method.",
           "read": "The portal's list was read through {d}.", "method_h": "Rules",
           "method": ["Source: the public contract list of {portal}. AZN contracts only; incomplete rows, zero and negative amounts left out; 2024–2026.",
                      "Contracts whose amount is 30–100.5 times the price of their own announcement (a probable qepik/manat recording error) are counted at one hundredth, with the portal's figure shown beside it. Single contracts of 1 bn AZN and above are kept out of the totals.",
                      "A supplier is named only if it is a legal entity. Natural persons are counted only, and tax numbers are not published.",
                      "All of it is CenPo's calculation ('estimate'), not an official figure. No commentary and no forecasts. The same data as an open file: {json}."],
           "teaser": "The 100 largest public buyers: amount, procurement method, years and largest suppliers, from the portal's open list.", "open": "See the buyers →"},
    "tr": {"nav": "Kamu alıcıları", "kicker": "Açık portal verisi", "h1": "Kamu alıcıları: kim ne kadar alıyor, kimden",
           "title": "Kamu alıcıları: en büyük 100 alıcı kurum, sözleşme tutarı ve tedarikçiler · CenPo",
           "desc": "etender.gov.az'ın açık sözleşme listesine göre en büyük 100 alıcı kurum: sözleşme sayısı, tutar, alım yöntemi, yıllar ve en büyük tedarikçiler; ilk 100 toplam tutarın {p}'ini oluşturuyor.",
           "lede": "Portalın açık sözleşme listesinde {buyers} alıcı var. Aşağıda tutara göre en büyük 100'ü: her sayfada yıllara göre tutar, alım yöntemleri ve en büyük tedarikçiler. Hepsi portalın kendi yayımladığı satırlardan CenPo'nun hesabıdır; yorum ve tahmin yoktur.",
           "cards": [("Alıcı", "portalın açık listesinde"), ("İlk 100'ün payı", "toplam tutarın"), ("Toplam tutar", "2024–2026, düzeltmeli"), ("Okundu", "portalın açık listesi")],
           "th": ["Sıra", "Alıcı kurum", "Sözleşme", "Tutar, milyon manat", "Pay", "İlk 5 tedarikçinin payı"], "n_h": "100 alıcının tamamı",
           "d_cards": [("Tutar", "{a}–{b}"), ("Sözleşme", "manat sözleşmeler"), ("Tüzel tedarikçi", "adıyla sayılan"), ("İlk 5'in payı", "alıcının tutarından")],
           "years_h": "Yıllara göre tutar", "yth": ["Yıl", "Tutar, milyon manat"], "meth_h": "Alım yöntemi", "mth": ["Yöntem", "Sözleşme", "Tutar, milyon manat", "Pay"],
           "types": {"open": "Açık ihale", "single": "Tek kaynak (Single Source)", "quote": "Fiyat teklifi (kotirovka)", "direct": "Doğrudan alım", "other": "Diğer"},
           "sup_h": "En büyük tedarikçiler (tüzel kişiler)", "sth": ["Tedarikçi", "Sözleşme", "Tutar, milyon manat", "Pay"],
           "sup_link": "Şirket profili", "notes_h": "Bu alıcıya ilişkin notlar",
           "nat": "Gerçek kişi tedarikçiler adıyla gösterilmez: {c} sözleşme, {m} milyon manat.", "unc": "Türü belirlenemeyen tedarikçiler adıyla gösterilmez: {c} sözleşme, {m} milyon manat.",
           "fix": "{c} sözleşmenin tutarı kendi ilanındaki bedelin 30–100,5 katı olduğu için (olası kayıt hatası) yüzde biriyle sayıldı: portalda {p} milyon manat, CenPo hesabı {q} milyon manat.",
           "unv": "{c} büyük sözleşme (100 milyon manat ve üzeri) ilanı toplanmadığı için denetlenmeden sayıldı.",
           "all": "Tüm alıcılar", "back": "← Listeye dön", "single_note": "'Tek kaynak' ve 'Doğrudan' açık rekabetsiz yöntemlerdir; bu usulsüzlük anlamına gelmez, yalnızca yöntemin adıdır.",
           "read": "Portalın listesi {d} tarihine kadar okundu.", "method_h": "Kurallar",
           "method": ["Kaynak: {portal} kamu sözleşme listesi. Yalnızca manat sözleşmeler; eksik satırlar, sıfır ve negatif tutarlar çıkarıldı; 2024–2026.",
                      "Tutarı kendi ilanındaki bedelin 30–100,5 katı olan sözleşmeler (olası kuruş/manat kayıt hatası) yüzde biriyle sayıldı, portalın tutarı yanında gösterilir. 1 milyar manat ve üzeri tek sözleşmeler toplamların dışındadır.",
                      "Tedarikçi tüzel kişiyse adı gösterilir. Gerçek kişiler yalnızca sayı ve tutarla sayılır, vergi numaraları yayımlanmaz.",
                      "Hepsi CenPo'nun hesabıdır ('tahmin'), resmî rakam değildir. Yorum ve tahmin yoktur. Aynı veri açık dosya olarak: {json}."],
           "teaser": "En büyük 100 kamu alıcısı: tutar, alım yöntemi, yıllar ve en büyük tedarikçiler, portalın açık listesinden.", "open": "Alıcılara bak →"},
    "zh": {"nav": "公共采购方", "kicker": "开放门户数据", "h1": "公共采购方：谁买了多少、向谁买",
           "title": "公共采购方：最大 100 个采购机构、合同金额与供应商 · CenPo",
           "desc": "按 etender.gov.az 公开合同列表排列的最大 100 个采购机构：合同数、金额、采购方式、年份和最大供应商；前 100 名占总金额的{p}。",
           "lede": "门户的公开合同列表中共有 {buyers} 个采购方。下面是按金额排列的前 100 名：每个页面显示各年金额、采购方式和最大供应商。全部是 CenPo 对门户自己公布的数据行所做的计算；没有评论和预测。",
           "cards": [("采购方", "门户公开列表中"), ("前 100 名占比", "占总金额"), ("总金额", "2024–2026，经修正"), ("读取", "门户公开列表")],
           "th": ["排名", "采购机构", "合同数", "金额（百万马纳特）", "占比", "前 5 名供应商占比"], "n_h": "全部 100 个采购方",
           "d_cards": [("金额", "{a}–{b}"), ("合同数", "马纳特合同"), ("法人供应商", "按名称统计"), ("前 5 名占比", "占该采购方金额")],
           "years_h": "各年金额", "yth": ["年份", "金额（百万马纳特）"], "meth_h": "采购方式", "mth": ["方式", "合同数", "金额（百万马纳特）", "占比"],
           "types": {"open": "公开招标", "single": "单一来源（Single Source）", "quote": "询价（kotirovka）", "direct": "直接采购", "other": "其他"},
           "sup_h": "最大供应商（法人）", "sth": ["供应商", "合同数", "金额（百万马纳特）", "占比"],
           "sup_link": "企业档案", "notes_h": "关于该采购方的说明",
           "nat": "自然人供应商不列名：{c} 份合同，{m} 百万马纳特。", "unc": "类型未确定的供应商不列名：{c} 份合同，{m} 百万马纳特。",
           "fix": "{c} 份合同的金额是其自身公告估价的 30–100.5 倍（可能的录入错误），按百分之一计入：门户显示 {p} 百万马纳特，CenPo 计算为 {q} 百万马纳特。",
           "unv": "{c} 份大额合同（1 亿马纳特及以上）因未收集到公告，未经核对即计入。",
           "all": "全部采购方", "back": "← 返回列表", "single_note": "“单一来源”和“直接采购”是不经公开竞争的方式；这并不意味着违规，只是采购方式的名称。",
           "read": "门户列表读取至 {d}。", "method_h": "规则",
           "method": ["来源：{portal} 的公开合同列表。仅马纳特合同；不完整的行、零和负金额已剔除；2024–2026。",
                      "金额为自身公告估价 30–100.5 倍的合同（可能的 qepik/马纳特录入错误）按百分之一计入，门户金额并列显示。单笔 10 亿马纳特及以上的合同不计入合计。",
                      "供应商是法人时才列名。自然人只统计数量和金额，不公布税号。",
                      "全部为 CenPo 的计算（“估算”），不是官方数字。没有评论和预测。同样的数据以开放文件提供：{json}。"],
           "teaser": "最大 100 个公共采购方：金额、采购方式、年份和最大供应商，来自门户的公开列表。", "open": "查看采购方 →"},
    "ru": {"nav": "Государственные заказчики", "kicker": "Открытые данные портала", "h1": "Государственные заказчики: кто сколько закупает и у кого",
           "title": "Государственные заказчики: 100 крупнейших, суммы контрактов и поставщики · CenPo",
           "desc": "100 крупнейших заказчиков по открытому списку контрактов etender.gov.az: число контрактов, сумма, способ закупки, годы и крупнейшие поставщики; первая сотня даёт {p} общей суммы.",
           "lede": "В открытом списке контрактов портала {buyers} заказчиков. Ниже 100 крупнейших по сумме: на странице каждого — сумма по годам, способы закупки и крупнейшие поставщики. Всё это расчёт CenPo по строкам, которые публикует сам портал; без комментариев и прогнозов.",
           "cards": [("Заказчиков", "в открытом списке портала"), ("Доля первой сотни", "от общей суммы"), ("Общая сумма", "2024–2026, с поправкой"), ("Прочитано", "открытый список портала")],
           "th": ["Место", "Заказчик", "Контрактов", "Сумма, млн манатов", "Доля", "Доля первых 5 поставщиков"], "n_h": "Все 100 заказчиков",
           "d_cards": [("Сумма", "{a}–{b}"), ("Контрактов", "контракты в манатах"), ("Поставщики-юрлица", "число по названию"), ("Доля первых 5", "от суммы заказчика")],
           "years_h": "Сумма по годам", "yth": ["Год", "Сумма, млн манатов"], "meth_h": "Способ закупки", "mth": ["Способ", "Контрактов", "Сумма, млн манатов", "Доля"],
           "types": {"open": "Открытый тендер", "single": "Единственный источник (Single Source)", "quote": "Запрос котировок", "direct": "Прямая закупка", "other": "Другое"},
           "sup_h": "Крупнейшие поставщики (юридические лица)", "sth": ["Поставщик", "Контрактов", "Сумма, млн манатов", "Доля"],
           "sup_link": "Профиль компании", "notes_h": "Примечания к этому заказчику",
           "nat": "Поставщики — физические лица не называются: {c} контрактов, {m} млн манатов.", "unc": "Поставщики неопределённого типа не называются: {c} контрактов, {m} млн манатов.",
           "fix": "{c} контрактов посчитаны в одну сотую, так как их сумма в 30–100,5 раза больше цены собственного объявления (вероятная ошибка записи): на портале {p} млн манатов, расчёт CenPo {q} млн манатов.",
           "unv": "{c} крупных контрактов (от 100 млн манатов) посчитаны без проверки, так как их объявление не собрано.",
           "all": "Все заказчики", "back": "← К списку", "single_note": "«Единственный источник» и «Прямая закупка» — способы без открытой конкуренции; это не означает нарушение, это лишь название способа.",
           "read": "Список портала прочитан по {d}.", "method_h": "Правила",
           "method": ["Источник: публичный список контрактов {portal}. Только контракты в манатах; неполные строки, нулевые и отрицательные суммы исключены; 2024–2026.",
                      "Контракты, сумма которых в 30–100,5 раза больше цены собственного объявления (вероятная ошибка записи гяпик/манат), посчитаны в одну сотую, рядом показана цифра портала. Отдельные контракты от 1 млрд манатов в итоги не входят.",
                      "Поставщик назван, только если это юридическое лицо. Физические лица только считаются, налоговые номера не публикуются.",
                      "Всё это расчёт CenPo («оценка»), не официальная цифра. Без комментариев и прогнозов. Те же данные как открытый файл: {json}."],
           "teaser": "100 крупнейших госзаказчиков: сумма, способ закупки, годы и крупнейшие поставщики по открытому списку портала.", "open": "Смотреть заказчиков →"},
}
BUY = _buyers.build()


CO_BY_ID = {r["id"]: r for r in CO["companies"]}


def buy_teaser(lang):
    t = BUYT[lang]
    return f'<section><h2><a href="{PATHS[lang]["buyers"]}">{t["nav"]}</a></h2><p>{esc(t["teaser"])} <a href="{PATHS[lang]["buyers"]}">{t["open"]}</a></p></section>'


def _buy_path(lang, b):
    return f'{PATHS[lang]["buyers"]}{b["id"]}/'


UXT = {
    "az": {"ph": "Axtar…", "aria": "Cədvəldə axtar", "csv": "CSV yüklə", "sort": "Sütun başlığına klikləməklə çeşidləyin."},
    "en": {"ph": "Search…", "aria": "Search the table", "csv": "Download CSV", "sort": "Click a column heading to sort."},
    "tr": {"ph": "Ara…", "aria": "Tabloda ara", "csv": "CSV indir", "sort": "Sıralamak için sütun başlığına tıklayın."},
    "zh": {"ph": "搜索…", "aria": "在表格中搜索", "csv": "下载 CSV", "sort": "点击列标题可排序。"},
    "ru": {"ph": "Поиск…", "aria": "Поиск по таблице", "csv": "Скачать CSV", "sort": "Нажмите на заголовок столбца для сортировки."},
}


def filter_row(lang, tid, csv=None):
    u = UXT[lang]
    dl = f' · <a href="/data/{csv}" download>{esc(u["csv"])}</a>' if csv else ""
    return (f'<p class="filter-row"><input type="search" class="filter" data-filter="{tid}" placeholder="{esc(u["ph"])}" aria-label="{esc(u["aria"])}"> '
            f'<span class="dim">{esc(u["sort"])}{dl}</span></p>')


GEOT = {
    "az": {"th": "Ünvan", "office": "Elanlardakı ünvan: {p} ({b}). Bu qurumun ünvanıdır, pulun xərcləndiyi yer demək deyil.",
           "basis": {"address": "elan ünvanına görə", "name": "adına görə"},
           "dist_h": "Tender adlarında adı çəkilən rayonlar", "dist_th": ["Rayon", "Müqavilə", "Məbləğ, {u}", "Pay"],
           "dist_several": "Bir neçə rayon adı çəkilir", "dist_none": "Rayon adı çəkilmir",
           "dist_note": "CenPo hər müqavilənin tender adında rayon adını axtarıb məbləği bölüb. Bu CenPo hesabıdır, rəsmi bölgü deyil.",
           "place_h": "Qurumun ünvanına görə", "place_th": ["Yer", "Alıcı", "Məbləğ, {u}", "Pay"], "unplaced": "Ünvanı müəyyən olunmayıb",
           "place_note": "Ünvan elanların ünvan sahəsindən götürülüb. Şəhər və ya rayon aydın yazılıbsa göstərilir, yazılmayıbsa CenPo təxmin etmir. Mərkəzi qurumlar Bakıda yerləşdiyi üçün məbləğ Bakıda toplanır, bu pulun Bakıda xərcləndiyi demək deyil.",
           "unit_h": "Dövlət alıcıları (etender.gov.az)", "unit_office": "Ünvanı bu ərazidə olan alıcılar (ən böyük 100 alıcı arasında):",
           "unit_served": "Bu ərazinin adı bərpa idarələrinin tender adlarında çəkilir:", "unit_row": "{n} müqavilə, {m} {u}",
           "unit_note": "Alıcının ünvanı pulun xərcləndiyi yer demək deyil. Rəqəmlər CenPo hesabıdır."},
    "en": {"th": "Address", "office": "Address in its announcements: {p} ({b}). This is the body's address, not where the money is spent.",
           "basis": {"address": "from the announcement address", "name": "from its name"},
           "dist_h": "Districts named in tender titles", "dist_th": ["District", "Contracts", "Amount, {u}", "Share"],
           "dist_several": "Several districts named", "dist_none": "No district named",
           "dist_note": "CenPo searched each contract's tender title for a district name and split the amount. This is CenPo's calculation, not an official breakdown.",
           "place_h": "By the buyer's address", "place_th": ["Place", "Buyers", "Amount, {u}", "Share"], "unplaced": "Address not determined",
           "place_note": "The address comes from the address field of the announcements. It is shown when a city or district is clearly written, and CenPo does not guess otherwise. Central bodies sit in Baku, so their amounts add up there; that does not mean the money was spent in Baku.",
           "unit_h": "Public buyers (etender.gov.az)", "unit_office": "Buyers whose address is in this area (among the 100 largest):",
           "unit_served": "This area is named in the tender titles of reconstruction bodies:", "unit_row": "{n} contracts, {m} {u}",
           "unit_note": "A buyer's address is not where the money is spent. Figures are CenPo's calculation."},
    "tr": {"th": "Adres", "office": "İlanlardaki adres: {p} ({b}). Bu kurumun adresidir, paranın harcandığı yer demek değildir.",
           "basis": {"address": "ilan adresine göre", "name": "adına göre"},
           "dist_h": "İhale başlıklarında adı geçen ilçeler", "dist_th": ["İlçe", "Sözleşme", "Tutar, {u}", "Pay"],
           "dist_several": "Birden çok ilçe adı geçiyor", "dist_none": "İlçe adı geçmiyor",
           "dist_note": "CenPo her sözleşmenin ihale başlığında ilçe adını arayıp tutarı bölmüştür. Bu CenPo hesabıdır, resmî dağılım değildir.",
           "place_h": "Alıcının adresine göre", "place_th": ["Yer", "Alıcı", "Tutar, {u}", "Pay"], "unplaced": "Adresi belirlenemedi",
           "place_note": "Adres, ilanların adres alanından alınmıştır. Şehir veya ilçe açıkça yazılmışsa gösterilir, aksi halde CenPo tahmin etmez. Merkezî kurumlar Bakü'de olduğundan tutar Bakü'de toplanır; bu paranın Bakü'de harcandığı anlamına gelmez.",
           "unit_h": "Kamu alıcıları (etender.gov.az)", "unit_office": "Adresi bu bölgede olan alıcılar (en büyük 100 alıcı arasında):",
           "unit_served": "Bu bölgenin adı yeniden inşa idarelerinin ihale başlıklarında geçiyor:", "unit_row": "{n} sözleşme, {m} {u}",
           "unit_note": "Alıcının adresi paranın harcandığı yer değildir. Rakamlar CenPo hesabıdır."},
    "zh": {"th": "地址", "office": "公告中的地址：{p}（{b}）。这是该机构的地址，不是资金的使用地点。",
           "basis": {"address": "依据公告地址", "name": "依据机构名称"},
           "dist_h": "招标标题中提到的地区", "dist_th": ["地区", "合同数", "金额，{u}", "占比"],
           "dist_several": "提到多个地区", "dist_none": "未提到地区",
           "dist_note": "CenPo 在每份合同的招标标题中查找地区名称并拆分金额。这是 CenPo 的计算，不是官方分项。",
           "place_h": "按采购方地址", "place_th": ["地点", "采购方", "金额，{u}", "占比"], "unplaced": "地址未确定",
           "place_note": "地址取自公告的地址栏。城市或地区写得清楚时才显示，否则 CenPo 不做猜测。中央机构设在巴库，所以金额汇总在巴库，并不表示资金在巴库使用。",
           "unit_h": "公共采购方（etender.gov.az）", "unit_office": "地址在本地区的采购方（最大的 100 家之中）：",
           "unit_served": "本地区的名称出现在重建机构的招标标题中：", "unit_row": "{n} 份合同，{m} {u}",
           "unit_note": "采购方的地址不是资金的使用地点。数字为 CenPo 的计算。"},
    "ru": {"th": "Адрес", "office": "Адрес в объявлениях: {p} ({b}). Это адрес органа, а не место, где потрачены деньги.",
           "basis": {"address": "по адресу в объявлении", "name": "по названию"},
           "dist_h": "Районы, названные в заголовках тендеров", "dist_th": ["Район", "Контрактов", "Сумма, {u}", "Доля"],
           "dist_several": "Названо несколько районов", "dist_none": "Район не назван",
           "dist_note": "CenPo искал название района в заголовке каждого тендера и разделил сумму. Это расчёт CenPo, а не официальная разбивка.",
           "place_h": "По адресу заказчика", "place_th": ["Место", "Заказчиков", "Сумма, {u}", "Доля"], "unplaced": "Адрес не определён",
           "place_note": "Адрес взят из поля адреса в объявлениях. Он показан, если город или район указан ясно, иначе CenPo не гадает. Центральные органы находятся в Баку, поэтому суммы собираются там; это не значит, что деньги потрачены в Баку.",
           "unit_h": "Государственные заказчики (etender.gov.az)", "unit_office": "Заказчики с адресом в этой местности (среди 100 крупнейших):",
           "unit_served": "Название этой местности встречается в заголовках тендеров восстановительных управлений:", "unit_row": "{n} контрактов, {m} {u}",
           "unit_note": "Адрес заказчика — не место, где потрачены деньги. Цифры — расчёт CenPo."},
}
UNIT_BY_NAME = {u["name"]: u for u in UNITS}


def _plink(name, lang):
    u = UNIT_BY_NAME.get(name)
    return f'<a href="{unit_path(u["code"], lang)}">{esc(uname(u, lang))}</a>' if u else esc(name)


def geo_buyer_block(lang, b):
    """Office line and (for multi-district reconstruction bodies) the districts named in its tender titles."""
    g, u = GEOT[lang], CO_UNIT[lang]
    out = ""
    o = b.get("office")
    if o:
        out += f'<p class="dim">{esc(g["office"].split("{p}")[0])}{_plink(o["place"], lang)}{esc(g["office"].split("{p}")[1].format(b=g["basis"][o["basis"]]))}</p>'
    d = b.get("districts")
    if d:
        tot = b["million_azn"]
        rows = ""
        for k, v in d.items():
            nm = g["dist_several"] if k == "(several)" else g["dist_none"] if k == "(not named)" else _plink(k, lang)
            rows += f'<tr><td>{nm}</td><td class="n">{num(v["contracts"], lang)}</td><td class="n">{num(v["million_azn"], lang, 1)}</td><td class="n">{rate(100 * v["million_azn"] / tot, lang)}</td></tr>'
        hs = "".join(f'<th{"" if i == 0 else " class=\"n\""} scope="col">{esc(h.format(u=u))}</th>' for i, h in enumerate(g["dist_th"]))
        out += (f'<section><h2>{esc(g["dist_h"])} {tag("estimate", lang)}</h2><div class="tbl"><table><thead><tr>{hs}</tr></thead><tbody>{rows}</tbody></table></div>'
                f'<p class="dim">{esc(g["dist_note"])}</p></section>')
    return out


def geo_places_block(lang):
    g, u = GEOT[lang], CO_UNIT[lang]
    rows = "".join(f'<tr><td>{_plink(e["place"], lang)}</td><td class="n" data-v="{e["buyers"]}">{num(e["buyers"], lang)}</td><td class="n" data-v="{e["million_azn"]}">{num(e["million_azn"], lang, 1)}</td>'
                   f'<td class="n" data-v="{e["share_pct"]}">{rate(e["share_pct"], lang)}</td></tr>' for e in BUY["by_place"])
    un = BUY["unplaced"]
    rows += (f'<tr><td>{esc(g["unplaced"])}</td><td class="n">{num(un["buyers"], lang)}</td><td class="n">{num(un["million_azn"], lang, 1)}</td>'
             f'<td class="n">{rate(un["share_pct"], lang)}</td></tr>')
    hs = "".join(f'<th{"" if i == 0 else " class=\"n\""} scope="col">{esc(h.format(u=u))}</th>' for i, h in enumerate(g["place_th"]))
    return (f'<section><h2>{esc(g["place_h"])} {tag("estimate", lang)}</h2><div class="tbl"><table class="sortable"><thead><tr>{hs}</tr></thead><tbody>{rows}</tbody></table></div>'
            f'<p class="dim">{esc(g["place_note"])}</p></section>')


def geo_unit_block(u, lang):
    """On a city/district page: buyers whose address is here, and reconstruction bodies that name this place in their tender titles."""
    g, cu = GEOT[lang], CO_UNIT[lang]
    nm = u["name"]
    here = [b for b in BUY["buyers"] if (b.get("office") or {}).get("place") == nm]
    served = BUY["served"].get(nm, [])
    if not here and not served:
        return ""
    out = f'<section><h2>{esc(g["unit_h"])} {tag("estimate", lang)}</h2>'
    if here:
        lis = "".join(f'<li><a href="{_buy_path(lang, b)}">{esc(b["name"])}</a>, {esc(g["unit_row"].format(n=num(b["contracts"], lang), m=num(b["million_azn"], lang, 1), u=cu))}</li>' for b in here[:8])
        out += f'<p>{esc(g["unit_office"])}</p><ul class="src">{lis}</ul>'
    if served:
        by = {b["id"]: b for b in BUY["buyers"]}
        lis = "".join(f'<li><a href="{_buy_path(lang, by[e["buyer_id"]])}">{esc(e["name"])}</a>, {esc(g["unit_row"].format(n=num(e["contracts"], lang), m=num(e["million_azn"], lang, 1), u=cu))}</li>' for e in served)
        out += f'<p>{esc(g["unit_served"])}</p><ul class="src">{lis}</ul>'
    return out + f'<p class="dim">{esc(g["unit_note"])}</p></section>'


def buyers_page(lang):
    t = BUYT[lang]
    alts = {l: PATHS[l]["buyers"] for l in LANGS}
    meta = BUY["meta"]
    p = rate(BUY["top100_share_pct"], lang)
    vals = [num(meta["buyers_total"], lang), p, num(meta["total_million_azn"], lang, 0), date_l(".".join(reversed(meta["collected_through"].split("-"))), lang)]
    cards = "".join(f'<div class="card"><div class="l">{esc(c[0])}</div><div class="v">{v}</div><div class="d">{esc(c[1])}</div></div>' for c, v in zip(t["cards"], vals))
    th = "".join(f'<th{" class=\"n\"" if i in (0, 2, 3, 4, 5) else ""} scope="col">{esc(h)}</th>' for i, h in enumerate(t["th"] + [GEOT[lang]["th"]]))
    rows = "".join(
        f'<tr><td class="n" data-v="{b["rank"]}">{b["rank"]}</td><td><a href="{_buy_path(lang, b)}">{esc(b["name"])}</a></td><td class="n" data-v="{b["contracts"]}">{num(b["contracts"], lang)}</td>'
        f'<td class="n" data-v="{b["million_azn"]}">{num(b["million_azn"], lang, 1)}</td><td class="n" data-v="{b["share_of_all_pct"]}">{rate(b["share_of_all_pct"], lang)}</td><td class="n" data-v="{b["top5_share_pct"]}">{rate(b["top5_share_pct"], lang)}</td>'
        f'<td>{_plink(b["office"]["place"], lang) if b.get("office") else "–"}</td></tr>'
        for b in BUY["buyers"])
    link = f'<a href="{_buyers.PORTAL}" rel="noopener">etender.gov.az</a>'
    js = '<a href="/data/buyers.json"><code>/data/buyers.json</code></a>'
    method = "".join(f"<li>{esc(m).format(portal=link, json=js)}</li>" for m in t["method"])
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1>
<p class="lede">{esc(t['lede'].format(buyers=num(meta['buyers_total'], lang)))}</p><p class="dim">{tag("estimate", lang)} {esc(t['read'].format(d=date_l('.'.join(reversed(meta['collected_through'].split('-'))), lang)))}</p></header>
<div class="cards cards4">{cards}</div>
<section><h2>{esc(t['n_h'])}</h2>{filter_row(lang, "tbl-buyers", "buyers.csv")}<div class="tbl"><table class="sortable" id="tbl-buyers"><thead><tr>{th}</tr></thead><tbody>{rows}</tbody></table></div></section>
{geo_places_block(lang)}
<section><h2>{esc(t['method_h'])}</h2><ul class="src">{method}</ul></section>"""
    desc = t["desc"].format(p=p)
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": desc, "url": SITE + alts[lang],
              "inLanguage": HREFLANG[lang], "isAccessibleForFree": True, "isBasedOn": _buyers.PORTAL,
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": meta["collected_through"],
              "spatialCoverage": "Azerbaijan",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/buyers.json"}]}
    write(alts, lang, page(lang, alts, t["title"], desc, body, jsonld=jsonld, crumbs=[("CenPo", PATHS[lang]["index"]), (t["nav"], None)]))


def buyer_page(lang, b):
    t = BUYT[lang]
    alts = {l: _buy_path(l, b) for l in LANGS}
    tot = b["million_azn"]
    vals = [num(tot, lang, 1), num(b["contracts"], lang), num(b["distinct_legal_suppliers"], lang), rate(b["top5_share_pct"], lang)]
    dets = [t["d_cards"][0][1].format(a=b["first_year"], b=b["last_year"]), t["d_cards"][1][1], t["d_cards"][2][1], t["d_cards"][3][1]]
    labs = [f'{t["d_cards"][0][0]}, {CO_UNIT[lang]}', t["d_cards"][1][0], t["d_cards"][2][0], t["d_cards"][3][0]]
    cards = "".join(f'<div class="card"><div class="l">{esc(l)}</div><div class="v">{v}</div><div class="d">{esc(d)}</div></div>' for l, v, d in zip(labs, vals, dets))
    yrows = "".join(f'<tr><td>{y}</td><td class="n">{num(v, lang, 1)}</td></tr>' for y, v in b["years"].items())
    mrows = "".join(
        f'<tr><td>{esc(t["types"][k])}</td><td class="n">{num(b["types"][k]["contracts"], lang)}</td><td class="n">{num(b["types"][k]["million_azn"], lang, 1)}</td>'
        f'<td class="n">{rate(b["types"][k]["share_pct"], lang)}</td></tr>' for k in _buyers.TYPES if k in b["types"])

    def sup(s):
        c = CO_BY_ID.get(s.get("company_id"))
        nm = esc(c["name"] if c else s["name"])
        if c:
            nm = f'{nm} <a class="dim" href="{PATHS[lang]["companies"]}#c-{c["id"]}">{esc(t["sup_link"])}</a>'
        return (f'<tr><td>{nm}</td><td class="n">{num(s["contracts"], lang)}</td><td class="n">{num(s["million_azn"], lang, 1)}</td>'
                f'<td class="n">{rate(s["share_pct"], lang)}</td></tr>')
    srows = "".join(sup(s) for s in b["top_suppliers"])
    notes = []
    nat, unc, fix = b["natural_person_suppliers"], b["unclassified_suppliers"], b["corrected_scale_errors"]
    if nat["contracts"]:
        notes.append(t["nat"].format(c=num(nat["contracts"], lang), m=num(nat["million_azn"], lang, 1)))
    if unc["contracts"]:
        notes.append(t["unc"].format(c=num(unc["contracts"], lang), m=num(unc["million_azn"], lang, 1)))
    if fix["contracts"]:
        notes.append(t["fix"].format(c=num(fix["contracts"], lang), p=num(fix["million_azn_portal"], lang, 1), q=num(fix["million_azn_corrected"], lang, 1)))
    if b["unverified_large_contracts"]:
        notes.append(t["unv"].format(c=num(b["unverified_large_contracts"], lang)))
    if "single" in b["types"] or "direct" in b["types"]:
        notes.append(t["single_note"])
    notes_html = f'<section><h2>{esc(t["notes_h"])}</h2><ul class="src">' + "".join(f"<li>{esc(n)}</li>" for n in notes) + "</ul></section>" if notes else ""
    link = f'<a href="{_buyers.PORTAL}" rel="noopener">etender.gov.az</a>'
    js = '<a href="/data/buyers.json"><code>/data/buyers.json</code></a>'
    method = "".join(f"<li>{esc(m).format(portal=link, json=js)}</li>" for m in t["method"])
    meta = BUY["meta"]
    body = f"""<header class="hero"><p class="kicker">{esc(t['nav'])}</p><h1>{esc(b['name'])}</h1>
<p class="dim">{tag("estimate", lang)} {esc(t['read'].format(d=date_l('.'.join(reversed(meta['collected_through'].split('-'))), lang)))} · <a href="{PATHS[lang]['buyers']}">{esc(t['back'])}</a></p></header>
<div class="cards cards4">{cards}</div>
{geo_buyer_block(lang, b)}
<section><h2>{esc(t['sup_h'])}</h2><div class="tbl"><table><thead><tr><th scope="col">{esc(t['sth'][0])}</th>{"".join(f'<th class="n" scope="col">{esc(h)}</th>' for h in t['sth'][1:])}</tr></thead><tbody>{srows}</tbody></table></div></section>
<section><h2>{esc(t['meth_h'])}</h2><div class="tbl"><table><thead><tr><th scope="col">{esc(t['mth'][0])}</th>{"".join(f'<th class="n" scope="col">{esc(h)}</th>' for h in t['mth'][1:])}</tr></thead><tbody>{mrows}</tbody></table></div></section>
<section><h2>{esc(t['years_h'])}</h2><div class="tbl"><table><thead><tr><th scope="col">{esc(t['yth'][0])}</th><th class="n" scope="col">{esc(t['yth'][1])}</th></tr></thead><tbody>{yrows}</tbody></table></div></section>
{notes_html}
<section><h2>{esc(t['method_h'])}</h2><ul class="src">{method}</ul><p><a href="{PATHS[lang]['buyers']}">{esc(t['back'])}</a></p></section>"""
    title = f'{b["name"]}: {t["nav"]} · CenPo'
    desc = f'{b["name"]}: {num(b["contracts"], lang)} · {num(tot, lang, 1)} {CO_UNIT[lang]}, {b["first_year"]}–{b["last_year"]}.'
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": b["name"], "description": desc, "url": SITE + alts[lang],
              "inLanguage": HREFLANG[lang], "isAccessibleForFree": True, "isBasedOn": _buyers.PORTAL,
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"}, "dateModified": meta["collected_through"], "spatialCoverage": "Azerbaijan"}
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], PATHS[lang]["buyers"]), (b["name"], None)]
    write(alts, lang, page(lang, alts, title, desc, body, jsonld=jsonld, crumbs=crumbs))


def write_csvs():
    import csv
    def out(name, header, rows):
        with open(DATA / name, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
    out("buyers.csv", ["rank", "id", "name", "contracts", "million_azn", "share_of_all_pct", "top5_share_pct", "first_year", "last_year", "office_place", "office_basis"],
        [[b["rank"], b["id"], b["name"], b["contracts"], b["million_azn"], b["share_of_all_pct"], b["top5_share_pct"], b["first_year"], b["last_year"],
          (b.get("office") or {}).get("place", ""), (b.get("office") or {}).get("basis", "")] for b in BUY["buyers"]])
    out("companies.csv", ["id", "name", "confidence", "site", "phone", "email", "address", "founded", "tender_rank", "tender_million_azn", "tender_contracts", "tender_2024", "tender_2025", "tender_2026", "tax_rank", "tax_million_azn"],
        [[r["id"], r["name"], r["confidence"], r["site"], r.get("phone", ""), r.get("email", ""), r.get("address", ""), r.get("founded", ""),
          r.get("tender", {}).get("rank", ""), r.get("tender", {}).get("million_azn", ""), r.get("tender", {}).get("contracts", ""),
          *[((r.get("tender", {}).get("years") or {}).get(y) or {}).get("million_azn", "") for y in ("2024", "2025", "2026")],
          r.get("tax", {}).get("rank", ""), r.get("tax", {}).get("million_azn", "")] for r in CO["companies"]])


# ------------------------------------------------------------------------------------------------------------------
# B2C: household budget page (DSK household survey 2025, 2026 living minimum) with a private, in-browser calculator
HH = _household.build((NATION["nation"].get("econ") or {}).get("income_pc"))
HH_SLUG = {"az": "aile-budcesi", "en": "household-budget", "tr": "hane-butcesi", "zh": "household-budget", "ru": "household-budget"}
for _l in LANGS:
    PATHS[_l]["household"] = f"/{_l}/{HH_SLUG[_l]}/"

HHT = {
    "az": {"nav": "Ailə büdcəsi", "kicker": "İnsanlar", "h1": "Ailə büdcəsi: bir nəfər ayda nə qədər gəlir əldə edir və nəyə xərcləyir",
           "title": "Ailə büdcəsi: adambaşına gəlir və xərc, 2025 · CenPo",
           "desc": "DSK-nın ev təsərrüfatları tədqiqatı (2025): adambaşına aylıq gəlir {inc} AZN, istehlak xərci {sp} AZN; gəlir mənbələri, xərc strukturu, 2026-cı il yaşayış minimumu və şəxsi hesablama aləti.",
           "lede": "Dövlət Statistika Komitəsinin 2025-ci il ev təsərrüfatları tədqiqatı: bir nəfərin ayda nə qədər gəlir əldə etdiyi, nəyə xərclədiyi, şəhər və kənd fərqi. Aşağıdakı hesablama aləti sizin rəqəmlərinizi bu göstəricilərlə müqayisə edir; daxil etdiyiniz heç nə göndərilmir.",
           "read": "Mənbə oxundu: {d}.",
           "cards": [("Adambaşına gəlir", "ayda, 2025; 2024: {p} AZN"), ("Adambaşına istehlak xərci", "ayda, 2025; 2024: {p} AZN"), ("Yaşayış minimumu", "ayda, 2026, orta hesabla"), ("Orta pensiya", "ayda, 2025, əmək pensiyaçıları")],
           "src_h": "Gəlir mənbələri (adambaşına, AZN, ayda, 2025)", "src_th": ["Mənbə", "Ölkə üzrə", "Şəhər", "Kənd"],
           "src": {"wages": "Muzdlu iş", "self": "Özünüməşğulluq (kənd təsərrüfatı daxil)", "property": "Mülkiyyət", "transfers": "Cari transfertlər", "pensions": "o cümlədən pensiyalar", "other": "Digər daxilolmalar (fərq)", "total": "Cəmi gəlir"},
           "src_note": "«Digər daxilolmalar» CenPo-nun hesabıdır: cəmi gəlirdən sadalanan dörd mənbənin çıxılması. Pensiyalar transfertlərin bir hissəsidir.",
           "str_h": "Xərclər nəyə gedir (istehlak xərclərinin tərkibi, %)", "str_th": ["Xərc qrupu", "Ölkə üzrə", "Şəhər", "Kənd", "Orta hesabla, AZN/ay"],
           "cats": {"food": "Qida", "tobacco": "Tütün məmulatları", "clothing": "Paltar və ayaqqabı", "utilities": "Su, elektrik, qaz və yanacaq", "household": "Ev əşyaları, məişət texnikası, gündəlik qulluq", "health": "Səhiyyə xidmətləri", "transport": "Nəqliyyat xidmətləri", "comm": "Rabitə", "recreation": "İstirahət və mədəniyyət", "education": "Təhsil", "restaurants": "Mehmanxana, kafe və restoranlar", "other": "Digər mal və xidmətlər"},
           "str_note": "Son sütun CenPo-nun hesabıdır (ölkə üzrə pay × adambaşına istehlak xərci). DSK cədvəlində illik başlıq göstərilməyib; cədvəl 2025-ci il bülletenindədir.",
           "lm_h": "Yaşayış minimumu, 2026 (AZN, ayda)", "lm_th": ["Qrup", "AZN"], "lm": {"average": "Orta hesabla", "working_age": "İşləyən yaşda olanlar", "pensioners": "Pensiyaçılar", "children": "Uşaqlar"},
           "lm_note": "«2026-cı il üçün yaşayış minimumu haqqında» qanun, 1 yanvar 2026-dan qüvvədədir (AZƏRTAC, Trend). Aylıq olması qəbul edilib: rəsmi qəzet mətni ilə yoxlanmalıdır.",
           "calc_h": "Şəxsi hesablama (məlumat göndərilmir)", "calc_note": "Hesablama yalnız bu səhifədə, brauzerinizdə işləyir. Yazdığınız heç nə CenPo-ya və ya başqa yerə göndərilmir, saxlanmır.",
           "c_income": "Ailənin aylıq gəliri, AZN", "c_size": "Ailə üzvlərinin sayı", "c_wage": "Aylıq maaşım (vergidən əvvəl), AZN", "c_unit": "Yaşadığım şəhər və ya rayon",
           "r_pp": "Adambaşına {v} AZN: ölkə üzrə orta gəlirin {a} %-i, yaşayış minimumunun (300 AZN) {m} %-i.",
           "r_wage": "Maaşınız {u} üzrə orta aylıq əmək haqqının ({w} AZN) {r} %-i, ölkə ortasının ({n} AZN) {rn} %-idir.",
           "r_price": "DSK-ya görə {u} üzrə 2025-ci ildə qiymətlər əvvəlki ilə nisbətən {p} % artıb.", "r_page": "Şəhər və ya rayon səhifəsi",
           "r_empty": "Rəqəmləri daxil edin.",
           "why_h": "Niyə iki fərqli «adambaşına gəlir» var?", "why": "Şəhər və rayon səhifələrindəki «adambaşına gəlir» (milli orta: {pc} AZN, CenPo hesabı) DSK-nın əhali gəlirləri balansının əhaliyə bölünməsidir və daha genişdir. Bu səhifədəki rəqəm ev təsərrüfatlarının sorğusundan götürülmüş nağd gəlirdir ({inc} AZN). Bunlar müxtəlif ölçülərdir, bir-biri ilə müqayisə olunmur.",
           "method_h": "Mənbələr və metod", "method": ["Ev təsərrüfatları: {bul}, cədvəl 3, 30 və 32. Seçmə: hər rübdə 10 510 ev təsərrüfatı (DSK).", "Yaşayış minimumu: {law} və {law2}.", "Orta pensiya: {pen} (Dövlət Sosial Müdafiə Fondu).", "Məlumat faylı: {json}. «Təxmin» işarəsi CenPo-nun hesabını göstərir."]},
    "en": {"nav": "Household budget", "kicker": "People", "h1": "Household budget: what one person earns and spends in a month",
           "title": "Household budget: income and spending per person, 2025 · CenPo",
           "desc": "DSK household survey (2025): monthly income per person {inc} AZN, consumer spending {sp} AZN; income sources, spending structure, the 2026 living minimum and a private calculator.",
           "lede": "The State Statistical Committee's 2025 household survey: what one person receives in a month, what they spend it on, and how towns and villages differ. The calculator below compares your own figures with these; nothing you type leaves your browser.",
           "read": "Source read on {d}.",
           "cards": [("Income per person", "per month, 2025; 2024: {p} AZN"), ("Consumer spending per person", "per month, 2025; 2024: {p} AZN"), ("Living minimum", "per month, 2026, average"), ("Average pension", "per month, 2025, labour pensioners")],
           "src_h": "Income sources (per person, AZN per month, 2025)", "src_th": ["Source", "Country", "Urban", "Rural"],
           "src": {"wages": "Wages (paid work)", "self": "Self-employment (farming included)", "property": "Property", "transfers": "Current transfers", "pensions": "of which pensions", "other": "Other receipts (difference)", "total": "Total income"},
           "src_note": "'Other receipts' is a CenPo calculation: total income minus the four listed sources. Pensions are part of transfers.",
           "str_h": "Where the money goes (structure of consumer spending, %)", "str_th": ["Spending group", "Country", "Urban", "Rural", "Average, AZN/month"],
           "cats": {"food": "Food", "tobacco": "Tobacco", "clothing": "Clothing and footwear", "utilities": "Water, electricity, gas and fuel", "household": "Household goods, appliances, daily home care", "health": "Health services", "transport": "Transport services", "comm": "Communications", "recreation": "Recreation and culture", "education": "Education", "restaurants": "Hotels, cafés and restaurants", "other": "Other goods and services"},
           "str_note": "The last column is a CenPo calculation (country share × spending per person). The DSK table gives no year in its heading; it is in the 2025 bulletin.",
           "lm_h": "Living minimum, 2026 (AZN per month)", "lm_th": ["Group", "AZN"], "lm": {"average": "Average", "working_age": "Working age", "pensioners": "Pensioners", "children": "Children"},
           "lm_note": "From the law 'On the Subsistence Minimum for 2026', in force from 1 January 2026 (AZERTAC, Trend). Monthly is assumed: check against the official gazette text.",
           "calc_h": "Personal calculator (nothing is sent)", "calc_note": "The calculation runs only on this page, in your browser. Nothing you type is sent to CenPo or anywhere else, and nothing is stored.",
           "c_income": "Household income per month, AZN", "c_size": "People in the household", "c_wage": "My monthly wage (before tax), AZN", "c_unit": "City or district where I live",
           "r_pp": "{v} AZN per person: {a} % of the country's average income and {m} % of the living minimum (300 AZN).",
           "r_wage": "Your wage is {r} % of the average monthly wage in {u} ({w} AZN) and {rn} % of the national average ({n} AZN).",
           "r_price": "According to DSK, prices in {u} rose {p} % in 2025 over the year before.", "r_page": "City or district page",
           "r_empty": "Enter your figures.",
           "why_h": "Why are there two different 'income per person' figures?", "why": "'Income per person' on the city and district pages (national average {pc} AZN, a CenPo calculation) divides DSK's population income balance by the population and is broader. The figure on this page is cash income from the household survey ({inc} AZN). They measure different things and should not be compared.",
           "method_h": "Sources and method", "method": ["Households: {bul}, tables 3, 30 and 32. Sample: 10,510 households per quarter (DSK).", "Living minimum: {law} and {law2}.", "Average pension: {pen} (State Social Protection Fund).", "Data file: {json}. The 'estimate' tag marks a CenPo calculation."]},
    "tr": {"nav": "Hane bütçesi", "kicker": "İnsanlar", "h1": "Hane bütçesi: bir kişi ayda ne kadar kazanıyor ve neye harcıyor",
           "title": "Hane bütçesi: kişi başına gelir ve harcama, 2025 · CenPo",
           "desc": "DSK hane halkı araştırması (2025): kişi başına aylık gelir {inc} AZN, tüketim harcaması {sp} AZN; gelir kaynakları, harcama yapısı, 2026 asgari geçim düzeyi ve kişisel hesaplama aracı.",
           "lede": "Devlet İstatistik Komitesi'nin 2025 hane halkı araştırması: bir kişinin ayda ne kadar gelir elde ettiği, neye harcadığı, şehir ve köy farkı. Aşağıdaki araç kendi rakamlarınızı bunlarla karşılaştırır; yazdığınız hiçbir şey tarayıcınızdan çıkmaz.",
           "read": "Kaynak okundu: {d}.",
           "cards": [("Kişi başına gelir", "aylık, 2025; 2024: {p} AZN"), ("Kişi başına tüketim harcaması", "aylık, 2025; 2024: {p} AZN"), ("Asgari geçim düzeyi", "aylık, 2026, ortalama"), ("Ortalama emekli maaşı", "aylık, 2025, emek emeklileri")],
           "src_h": "Gelir kaynakları (kişi başına, AZN, aylık, 2025)", "src_th": ["Kaynak", "Ülke", "Kent", "Kır"],
           "src": {"wages": "Ücret (ücretli iş)", "self": "Kendi hesabına çalışma (tarım dahil)", "property": "Mülkiyet", "transfers": "Cari transferler", "pensions": "bunun içinde emekli maaşları", "other": "Diğer girişler (fark)", "total": "Toplam gelir"},
           "src_note": "'Diğer girişler' CenPo hesabıdır: toplam gelirden sayılan dört kaynağın çıkarılması. Emekli maaşları transferlerin bir parçasıdır.",
           "str_h": "Para nereye gidiyor (tüketim harcamasının yapısı, %)", "str_th": ["Harcama grubu", "Ülke", "Kent", "Kır", "Ortalama, AZN/ay"],
           "cats": {"food": "Gıda", "tobacco": "Tütün ürünleri", "clothing": "Giyim ve ayakkabı", "utilities": "Su, elektrik, gaz ve yakıt", "household": "Ev eşyaları, cihazlar, günlük ev bakımı", "health": "Sağlık hizmetleri", "transport": "Ulaştırma hizmetleri", "comm": "İletişim", "recreation": "Dinlenme ve kültür", "education": "Eğitim", "restaurants": "Otel, kafe ve restoranlar", "other": "Diğer mal ve hizmetler"},
           "str_note": "Son sütun CenPo hesabıdır (ülke payı × kişi başına tüketim harcaması). DSK tablosunun başlığında yıl yazmaz; tablo 2025 bülteninde yer alır.",
           "lm_h": "Asgari geçim düzeyi, 2026 (AZN, aylık)", "lm_th": ["Grup", "AZN"], "lm": {"average": "Ortalama", "working_age": "Çalışma çağındakiler", "pensioners": "Emekliler", "children": "Çocuklar"},
           "lm_note": "'2026 yılı için geçim düzeyi hakkında' kanundan, 1 Ocak 2026'dan geçerli (AZERTAC, Trend). Aylık olduğu varsayıldı: resmî gazete metniyle doğrulanmalı.",
           "calc_h": "Kişisel hesaplama (hiçbir şey gönderilmez)", "calc_note": "Hesaplama yalnızca bu sayfada, tarayıcınızda çalışır. Yazdığınız hiçbir şey CenPo'ya veya başka bir yere gönderilmez, saklanmaz.",
           "c_income": "Hanenin aylık geliri, AZN", "c_size": "Hanedeki kişi sayısı", "c_wage": "Aylık maaşım (vergi öncesi), AZN", "c_unit": "Yaşadığım şehir veya ilçe",
           "r_pp": "Kişi başına {v} AZN: ülke ortalama gelirinin %{a}'i, geçim düzeyinin (300 AZN) %{m}'i.",
           "r_wage": "Maaşınız {u} ortalama aylık ücretinin ({w} AZN) %{r}'i, ülke ortalamasının ({n} AZN) %{rn}'i.",
           "r_price": "DSK'ya göre {u} için 2025'te fiyatlar bir önceki yıla göre %{p} arttı.", "r_page": "Şehir veya ilçe sayfası",
           "r_empty": "Rakamlarınızı girin.",
           "why_h": "Neden iki farklı 'kişi başına gelir' var?", "why": "Şehir ve ilçe sayfalarındaki 'kişi başına gelir' (ülke ortalaması {pc} AZN, CenPo hesabı) DSK'nın nüfus gelir bilançosunun nüfusa bölünmesidir ve daha kapsamlıdır. Bu sayfadaki rakam hane halkı anketinden alınan nakit gelirdir ({inc} AZN). Farklı şeyleri ölçerler, birbiriyle karşılaştırılmaz.",
           "method_h": "Kaynaklar ve yöntem", "method": ["Haneler: {bul}, tablo 3, 30 ve 32. Örneklem: her çeyrek 10 510 hane (DSK).", "Geçim düzeyi: {law} ve {law2}.", "Ortalama emekli maaşı: {pen} (Devlet Sosyal Koruma Fonu).", "Veri dosyası: {json}. 'Tahmin' işareti CenPo hesabını gösterir."]},
    "zh": {"nav": "家庭预算", "kicker": "个人", "h1": "家庭预算：一个人每月收入多少、花在哪里",
           "title": "家庭预算：人均收入与支出，2025 · CenPo",
           "desc": "DSK 家庭调查（2025）：人均月收入 {inc} AZN，消费支出 {sp} AZN；收入来源、支出结构、2026 年最低生活标准和本地个人计算器。",
           "lede": "国家统计委员会 2025 年家庭调查：一个人每月收入多少、花在哪里，城乡有何差别。下方计算器把你自己的数字与这些指标比较；你输入的任何内容都不会离开你的浏览器。",
           "read": "来源读取于 {d}。",
           "cards": [("人均收入", "每月，2025；2024：{p} AZN"), ("人均消费支出", "每月，2025；2024：{p} AZN"), ("最低生活标准", "每月，2026，平均"), ("平均养老金", "每月，2025，劳动养老金领取者")],
           "src_h": "收入来源（人均，AZN／月，2025）", "src_th": ["来源", "全国", "城市", "农村"],
           "src": {"wages": "工资（受雇工作）", "self": "自营（含农业）", "property": "财产", "transfers": "经常转移", "pensions": "其中养老金", "other": "其他收入（差额）", "total": "总收入"},
           "src_note": "“其他收入”为 CenPo 计算：总收入减去所列四项来源。养老金是转移收入的一部分。",
           "str_h": "钱花在哪里（消费支出结构，%）", "str_th": ["支出类别", "全国", "城市", "农村", "平均，AZN／月"],
           "cats": {"food": "食品", "tobacco": "烟草", "clothing": "服装和鞋类", "utilities": "水、电、燃气和燃料", "household": "家居用品、家电和日常家务", "health": "医疗服务", "transport": "交通服务", "comm": "通信", "recreation": "休闲与文化", "education": "教育", "restaurants": "住宿和餐饮", "other": "其他商品和服务"},
           "str_note": "最后一列为 CenPo 计算（全国占比 × 人均消费支出）。DSK 表格标题未注明年份；该表载于 2025 年公报。",
           "lm_h": "最低生活标准，2026（AZN／月）", "lm_th": ["群体", "AZN"], "lm": {"average": "平均", "working_age": "劳动年龄人口", "pensioners": "养老金领取者", "children": "儿童"},
           "lm_note": "来自《2026 年最低生活标准法》，自 2026 年 1 月 1 日起生效（AZERTAC、Trend）。按每月计，请以官方公报文本核对。",
           "calc_h": "个人计算器（不会发送任何数据）", "calc_note": "计算只在本页、在你的浏览器中进行。你输入的任何内容都不会发送给 CenPo 或其他任何地方，也不会被保存。",
           "c_income": "家庭月收入，AZN", "c_size": "家庭人数", "c_wage": "我的月工资（税前），AZN", "c_unit": "我居住的城市或区",
           "r_pp": "人均 {v} AZN：为全国平均收入的 {a}%，最低生活标准（300 AZN）的 {m}%。",
           "r_wage": "你的工资为 {u} 平均月工资（{w} AZN）的 {r}%，全国平均（{n} AZN）的 {rn}%。",
           "r_price": "据 DSK，{u} 2025 年物价比上年上涨 {p}%。", "r_page": "城市或区页面",
           "r_empty": "请输入数字。",
           "why_h": "为什么有两个不同的“人均收入”？", "why": "城市和区页面上的“人均收入”（全国平均 {pc} AZN，CenPo 计算）是 DSK 居民收入平衡表除以人口，范围更广。本页数字是家庭调查中的现金收入（{inc} AZN）。两者衡量的内容不同，不应相互比较。",
           "method_h": "来源与方法", "method": ["家庭：{bul}，表 3、30 和 32。样本：每季度 10 510 个家庭（DSK）。", "最低生活标准：{law} 和 {law2}。", "平均养老金：{pen}（国家社会保障基金）。", "数据文件：{json}。“估算”标记表示 CenPo 的计算。"]},
    "ru": {"nav": "Семейный бюджет", "kicker": "Люди", "h1": "Семейный бюджет: сколько человек получает и на что тратит в месяц",
           "title": "Семейный бюджет: доход и расходы на человека, 2025 · CenPo",
           "desc": "Обследование домохозяйств ГКС (2025): доход на человека {inc} AZN в месяц, потребительские расходы {sp} AZN; источники дохода, структура расходов, прожиточный минимум 2026 года и личный калькулятор.",
           "lede": "Обследование домохозяйств Государственного комитета по статистике за 2025 год: сколько человек получает в месяц, на что тратит, чем отличаются город и село. Калькулятор ниже сравнивает ваши цифры с этими показателями; ничего из введённого не покидает ваш браузер.",
           "read": "Источник прочитан: {d}.",
           "cards": [("Доход на человека", "в месяц, 2025; 2024: {p} AZN"), ("Потребительские расходы на человека", "в месяц, 2025; 2024: {p} AZN"), ("Прожиточный минимум", "в месяц, 2026, в среднем"), ("Средняя пенсия", "в месяц, 2025, трудовые пенсионеры")],
           "src_h": "Источники дохода (на человека, AZN в месяц, 2025)", "src_th": ["Источник", "Страна", "Город", "Село"],
           "src": {"wages": "Заработная плата", "self": "Самозанятость (включая сельское хозяйство)", "property": "Собственность", "transfers": "Текущие трансферты", "pensions": "в том числе пенсии", "other": "Прочие поступления (разница)", "total": "Доход, всего"},
           "src_note": "«Прочие поступления» — расчёт CenPo: общий доход минус четыре перечисленных источника. Пенсии входят в трансферты.",
           "str_h": "На что уходят деньги (структура потребительских расходов, %)", "str_th": ["Группа расходов", "Страна", "Город", "Село", "В среднем, AZN/мес."],
           "cats": {"food": "Продукты питания", "tobacco": "Табачные изделия", "clothing": "Одежда и обувь", "utilities": "Вода, электричество, газ и топливо", "household": "Товары для дома, бытовая техника, уход за домом", "health": "Услуги здравоохранения", "transport": "Транспортные услуги", "comm": "Связь", "recreation": "Отдых и культура", "education": "Образование", "restaurants": "Гостиницы, кафе и рестораны", "other": "Прочие товары и услуги"},
           "str_note": "Последний столбец — расчёт CenPo (доля по стране × расходы на человека). В заголовке таблицы ГКС год не указан; таблица находится в бюллетене за 2025 год.",
           "lm_h": "Прожиточный минимум, 2026 (AZN в месяц)", "lm_th": ["Группа", "AZN"], "lm": {"average": "В среднем", "working_age": "Трудоспособные", "pensioners": "Пенсионеры", "children": "Дети"},
           "lm_note": "Из закона «О прожиточном минимуме на 2026 год», действует с 1 января 2026 года (AZERTAC, Trend). Месячная величина — допущение: сверьте с текстом в официальном издании.",
           "calc_h": "Личный калькулятор (ничего не отправляется)", "calc_note": "Расчёт идёт только на этой странице, в вашем браузере. Введённое не отправляется ни в CenPo, ни куда-либо ещё и не сохраняется.",
           "c_income": "Доход семьи в месяц, AZN", "c_size": "Человек в семье", "c_wage": "Моя зарплата в месяц (до налога), AZN", "c_unit": "Город или район, где я живу",
           "r_pp": "{v} AZN на человека: {a} % среднего дохода по стране и {m} % прожиточного минимума (300 AZN).",
           "r_wage": "Ваша зарплата — {r} % средней месячной зарплаты в {u} ({w} AZN) и {rn} % среднего по стране ({n} AZN).",
           "r_price": "По данным ГКС, цены в {u} в 2025 году выросли на {p} % к предыдущему году.", "r_page": "Страница города или района",
           "r_empty": "Введите цифры.",
           "why_h": "Почему два разных «дохода на человека»?", "why": "«Доход на человека» на страницах городов и районов (средний по стране {pc} AZN, расчёт CenPo) — это баланс денежных доходов населения ГКС, делённый на население, он шире. Цифра на этой странице — денежный доход по обследованию домохозяйств ({inc} AZN). Это разные показатели, их не сравнивают.",
           "method_h": "Источники и метод", "method": ["Домохозяйства: {bul}, таблицы 3, 30 и 32. Выборка: 10 510 домохозяйств в квартал (ГКС).", "Прожиточный минимум: {law} и {law2}.", "Средняя пенсия: {pen} (Государственный фонд социальной защиты).", "Файл данных: {json}. Пометка «Оценка» означает расчёт CenPo."]},
}

HH_JS = """(function(){var d=JSON.parse(document.getElementById('hh-units').textContent),T=JSON.parse(document.getElementById('hh-text').textContent),L=document.documentElement.lang||'az';
var $=function(i){return document.getElementById(i)},fm=function(x,n){return x.toLocaleString(L,{maximumFractionDigits:n==null?0:n,minimumFractionDigits:n==null?0:n})},sel=$('hh-unit');
d.u.forEach(function(u,i){var o=document.createElement('option');o.value=i;o.textContent=u.n;sel.appendChild(o)});
function run(){var out=$('hh-out');out.replaceChildren();var add=function(s,href,txt){var p=document.createElement('p');p.textContent=s;if(href){p.append(' ');var a=document.createElement('a');a.href=href;a.textContent=txt;p.append(a)}out.append(p)};
var inc=parseFloat($('hh-income').value),n=parseInt($('hh-size').value,10),w=parseFloat($('hh-wage').value),ui=sel.value,any=false;
if(inc>0&&n>0){any=true;var pp=inc/n;add(T.pp.replace('{v}',fm(pp,1)).replace('{a}',fm(pp/d.inc*100,0)).replace('{m}',fm(pp/d.lm*100,0)))}
if(w>0&&ui!==''){var u=d.u[ui];if(u.w){any=true;add(T.wage.replace('{r}',fm(w/u.w*100,0)).replace('{u}',u.n).replace('{w}',fm(u.w,0)).replace('{n}',fm(d.nw,0)).replace('{rn}',fm(w/d.nw*100,0)))}
if(u.p!=null){any=true;add(T.price.replace('{u}',u.n).replace('{p}',fm(u.p,1)),u.h,T.page)}}
if(!any)add(T.empty)}
['hh-income','hh-size','hh-wage','hh-unit'].forEach(function(i){$(i).addEventListener('input',run);$(i).addEventListener('change',run)});run()})();"""


def _hh_ths(heads):
    return "".join(('<th scope="col">' if i == 0 else '<th class="n" scope="col">') + esc(h) + "</th>" for i, h in enumerate(heads))


def household_page(lang):
    t = HHT[lang]
    alts = {l: PATHS[l]["household"] for l in LANGS}
    inc, sp = HH["income_per_person_month"], HH["spend_per_person_month"]
    pc = HH.get("population_income_per_person_estimate_unit_pages")
    fmt = lambda x, d=2: num(x, lang, d)
    vals = [fmt(inc["country"]), fmt(sp["country"]), fmt(HH["living_minimum_2026"]["average"], 0), fmt(HH["average_pension_2025"]["azn"], 0)]
    dets = [t["cards"][0][1].format(p=fmt(inc["country_2024"])), t["cards"][1][1].format(p=fmt(sp["country_2024"])), t["cards"][2][1], t["cards"][3][1]]
    cards = "".join(f'<div class="card"><div class="l">{esc(c[0])}</div><div class="v">{v}</div><div class="d">{esc(dd)}</div></div>' for c, v, dd in zip(t["cards"], vals, dets))
    S = HH["income_sources_per_person_month"]
    def srow(key, cells, cls=""):
        return f'<tr{cls}><td>{esc(t["src"][key])}</td>' + "".join(f'<td class="n">{fmt(c)}</td>' for c in cells) + "</tr>"
    srows = "".join(srow(k, [S[k][a] for a in _household.AREAS]) for k in ("wages", "self", "property", "transfers", "pensions"))
    other = HH["income_other_estimate"]
    srows += f'<tr><td>{esc(t["src"]["other"])} {tag("estimate", lang)}</td>' + "".join(f'<td class="n">{fmt(other[a])}</td>' for a in _household.AREAS) + "</tr>"
    srows += srow("total", [inc[a] for a in _household.AREAS], ' class="tot"')
    st = HH["spend_structure_pct"]
    pcat = HH["spend_per_person_by_category_estimate"]
    strows = "".join(
        f'<tr><td>{esc(t["cats"][k])}</td>' + "".join(f'<td class="n" data-v="{st[k][a]}">{fmt(st[k][a], 1)}</td>' for a in _household.AREAS)
        + f'<td class="n" data-v="{pcat[k]}">{fmt(pcat[k], 1)}</td></tr>' for k in _household.STRUCTURE)
    bars = "".join(f'<div class="hbar" style="--w:{st[k]["country"]}%"><span>{esc(t["cats"][k])}</span><i></i><b>{fmt(st[k]["country"], 1)}</b></div>' for k in sorted(_household.STRUCTURE, key=lambda x: -st[x]["country"]))
    lm = HH["living_minimum_2026"]
    lmrows = "".join(f'<tr><td>{esc(t["lm"][k])}</td><td class="n">{fmt(lm[k], 0)}</td></tr>' for k in ("average", "working_age", "pensioners", "children"))
    link = lambda u, label: f'<a href="{u}" rel="noopener">{esc(label)}</a>'
    method = "".join(f"<li>{m.format(bul=link(_household.BULLETIN, 'stat.gov.az'), law=link(_household.LAW, 'AZERTAC'), law2=link(_household.LAW2, 'Trend'), pen=link(_household.PENSION, 'report.az'), json='<a href=\"/data/household.json\"><code>/data/household.json</code></a>')}</li>" for m in t["method"])
    units = []
    for u in UNITS:
        w = e(u, "wage")
        pr = PRICES["units"].get(u["code"])
        units.append({"n": uname(u, lang), "w": w, "p": (round(pr[0] - 100, 1) if pr else None), "h": unit_path(u["code"], lang)})
    units.sort(key=lambda x: x["n"].casefold())
    data = {"u": units, "inc": inc["country"], "lm": lm["average"], "nw": float((NATION["nation"].get("econ") or {}).get("wage") or 1103.2)}
    tx = {"pp": t["r_pp"], "wage": t["r_wage"], "price": t["r_price"], "page": t["r_page"], "empty": t["r_empty"]}
    dumps = lambda o: json.dumps(o, ensure_ascii=False).replace("</", "<\\/")
    calc = f"""<section class="calc" aria-labelledby="hh-h"><h2 id="hh-h">{esc(t['calc_h'])}</h2><p class="dim">{esc(t['calc_note'])}</p>
<div class="calc-grid"><label>{esc(t['c_income'])}<input id="hh-income" type="number" inputmode="decimal" min="0" step="10"></label>
<label>{esc(t['c_size'])}<input id="hh-size" type="number" inputmode="numeric" min="1" max="20" step="1" value="1"></label>
<label>{esc(t['c_wage'])}<input id="hh-wage" type="number" inputmode="decimal" min="0" step="10"></label>
<label>{esc(t['c_unit'])}<select id="hh-unit"><option value=""></option></select></label></div>
<div id="hh-out" class="calc-out" aria-live="polite"></div>
<script type="application/json" id="hh-units">{dumps(data)}</script><script type="application/json" id="hh-text">{dumps(tx)}</script><script>{HH_JS}</script></section>"""
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1>
<p class="lede">{esc(t['lede'])}</p><p class="dim">{tag("official", lang)} {esc(t['read'].format(d=date_l('.'.join(reversed(_household.READ_ON.split('-'))), lang)))}</p></header>
<div class="cards cards4">{cards}</div>
{calc}
<section><h2>{esc(t['src_h'])}</h2><div class="tbl"><table><thead><tr>{_hh_ths(t['src_th'])}</tr></thead><tbody>{srows}</tbody></table></div><p class="dim">{esc(t['src_note'])}</p></section>
<section><h2>{esc(t['str_h'])}</h2><div class="hbars">{bars}</div><div class="tbl"><table class="sortable"><thead><tr>{_hh_ths(t['str_th'])}</tr></thead><tbody>{strows}</tbody></table></div><p class="dim">{esc(t['str_note'])}</p></section>
<section><h2>{esc(t['lm_h'])}</h2><div class="tbl"><table><thead><tr><th scope="col">{esc(t['lm_th'][0])}</th><th class="n" scope="col">{esc(t['lm_th'][1])}</th></tr></thead><tbody>{lmrows}</tbody></table></div><p class="dim">{esc(t['lm_note'])}</p></section>
<section><h2>{esc(t['why_h'])}</h2><p>{esc(t['why'].format(pc=fmt(pc, 0) if pc else '–', inc=fmt(inc['country'])))}</p></section>
<section><h2>{esc(t['method_h'])}</h2><ul class="src">{method}</ul></section>"""
    desc = t["desc"].format(inc=fmt(inc["country"]), sp=fmt(sp["country"]))
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "name": t["h1"], "description": desc, "url": SITE + alts[lang], "inLanguage": HREFLANG[lang],
              "isAccessibleForFree": True, "isBasedOn": _household.BULLETIN, "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"},
              "temporalCoverage": str(_household.YEAR), "spatialCoverage": "Azerbaijan",
              "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/household.json"}]}
    write(alts, lang, page(lang, alts, t["title"], desc, body, jsonld=jsonld, crumbs=[("CenPo", PATHS[lang]["index"]), (t["nav"], None)]))


def write_household():
    for lang in LANGS:
        household_page(lang)
    (DATA / "household.json").write_text(json.dumps(HH, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def write_buyers_json():
    (DATA / "buyers.json").write_text(json.dumps(BUY, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------------------------------------------------
# Join page (/az/qosul/, /en/join/ …): where the map's "Güc mərkəzinə qoşul" board leads. Membership is not open yet: the page says so,
# lists the rules that are planned (and that the final terms will be published when membership opens), and gives a contact. It has no
# form and keeps nothing; "Qeydiyyat" and "Daxil ol" on the board are anchors on this page until accounts exist.
STATS_NAV = {"az": "Göstəricilər", "en": "Indicators", "tr": "Göstergeler", "zh": "指标", "ru": "Показатели"}
STATS_T = {
    "az": {"title": "Göstəricilər: Azərbaycan haqqında rəsmi rəqəmləri mövzu üzrə tapın · CenPo",
           "desc": "Əhali, gəlir, investisiya, şirkətlər, dövlət satınalması, qanunlar: CenPo-dakı bütün rəsmi göstəricilər mövzu üzrə, hər birinin səhifəsi və mənbəsi ilə.",
           "h1": "Göstəricilər", "lede": "Axtardığınız rəqəm hansı mövzudadır? Aşağıda CenPo-dakı hər göstərici bir yerdə: səhifəsinə keçin, sıralamaya baxın və ya datanı yükləyin. Hər rəqəm mənbəsi ilə verilir.",
           "ph": "Axtar: əmək haqqı, tender, əhali…", "none": "Heç nə tapılmadı. Başqa söz yazın.", "find": "Nəyi axtarırsınız?",
           "dl": "Bütün rəqəmlər CSV və JSON kimi, həmçinin AI agentlər üçün MCP ilə də var:", "dl_a": "Açıq data və MCP"},
    "en": {"title": "Indicators: find Azerbaijan's official figures by topic · CenPo",
           "desc": "Population, income, investment, companies, public procurement, laws: every official indicator on CenPo by topic, each with its page and source.",
           "h1": "Indicators", "lede": "Which topic is your figure in? Every indicator on CenPo is listed below: open its page, see the ranking or download the data. Each figure carries its source.",
           "ph": "Search: wages, tender, population…", "none": "Nothing found. Try another word.", "find": "What are you looking for?",
           "dl": "All figures are also available as CSV and JSON, and through MCP for AI agents:", "dl_a": "Open data and MCP"},
    "tr": {"title": "Göstergeler: Azerbaycan'ın resmî rakamlarını konuya göre bulun · CenPo",
           "desc": "Nüfus, gelir, yatırım, şirketler, kamu alımları, yasalar: CenPo'daki tüm resmî göstergeler konuya göre, her birinin sayfası ve kaynağıyla.",
           "h1": "Göstergeler", "lede": "Aradığınız rakam hangi konuda? CenPo'daki her gösterge aşağıda: sayfasına gidin, sıralamaya bakın veya veriyi indirin. Her rakam kaynağıyla verilir.",
           "ph": "Ara: ücret, ihale, nüfus…", "none": "Hiçbir şey bulunamadı. Başka bir kelime deneyin.", "find": "Ne arıyorsunuz?",
           "dl": "Tüm rakamlar CSV ve JSON olarak, ayrıca yapay zekâ ajanları için MCP ile de mevcut:", "dl_a": "Açık veri ve MCP"},
    "zh": {"title": "指标：按主题查找阿塞拜疆的官方数据 · CenPo",
           "desc": "人口、收入、投资、企业、政府采购、法律：CenPo 上的所有官方指标按主题列出，附页面和来源。",
           "h1": "指标", "lede": "您要找的数字属于哪个主题？CenPo 的每个指标都列在下面：打开页面、查看排名或下载数据。每个数字都附有来源。",
           "ph": "搜索：工资、招标、人口…", "none": "没有找到。请换个词试试。", "find": "您在找什么？",
           "dl": "所有数据也提供 CSV 和 JSON 下载，并可通过 MCP 供 AI 代理使用：", "dl_a": "开放数据与 MCP"},
    "ru": {"title": "Показатели: официальные цифры Азербайджана по темам · CenPo",
           "desc": "Население, доходы, инвестиции, компании, госзакупки, законы: все официальные показатели CenPo по темам, у каждого своя страница и источник.",
           "h1": "Показатели", "lede": "К какой теме относится нужная вам цифра? Все показатели CenPo ниже: откройте страницу, посмотрите рейтинг или скачайте данные. У каждой цифры есть источник.",
           "ph": "Поиск: зарплаты, тендер, население…", "none": "Ничего не найдено. Попробуйте другое слово.", "find": "Что вы ищете?",
           "dl": "Все цифры доступны в CSV и JSON, а также через MCP для ИИ-агентов:", "dl_a": "Открытые данные и MCP"},
}
# (id, {lang: (title, one line)}, [("rank", indicator key) | ("page", PATHS key)])
STATS_THEMES = [
    ("population", {"az": ("Əhali və ərazi", "Əhalinin sayı, sıxlığı, 2019-dan dəyişikliyi; şəhər, rayon və iqtisadi rayonlar."),
                    "en": ("Population and territory", "Population, density, change since 2019; cities, districts and economic regions."),
                    "tr": ("Nüfus ve alan", "Nüfus, yoğunluk, 2019'dan değişim; şehirler, rayonlar ve ekonomik bölgeler."),
                    "zh": ("人口与面积", "人口、密度、2019 年以来的变化；城市、区和经济区。"),
                    "ru": ("Население и территория", "Численность, плотность, изменение с 2019 года; города, районы и экономические районы.")},
     [("rank", "population"), ("rank", "density"), ("rank", "change"), ("page", "index"), ("page", "maps")]),
    ("income", {"az": ("Əmək haqqı və gəlir", "Orta əmək haqqı, işsizlik, adambaşına gəlir və ailə büdcəsi."),
                "en": ("Wages and income", "Average wage, unemployment, income per person and the family budget."),
                "tr": ("Ücret ve gelir", "Ortalama ücret, işsizlik, kişi başına gelir ve aile bütçesi."),
                "zh": ("工资与收入", "平均工资、失业率、人均收入和家庭预算。"),
                "ru": ("Зарплаты и доходы", "Средняя зарплата, безработица, доход на человека и семейный бюджет.")},
     [("rank", "wage"), ("rank", "unemployment"), ("rank", "income_pc"), ("page", "household")]),
    ("economy", {"az": ("İqtisadiyyat və investisiya", "Pərakəndə ticarət, əsas kapitala investisiya, dəmir yolu, Qarabağın bərpası."),
                 "en": ("Economy and investment", "Retail trade, fixed-capital investment, railways, the rebuilding of Karabakh."),
                 "tr": ("Ekonomi ve yatırım", "Perakende ticaret, sabit sermaye yatırımı, demiryolu, Karabağ'ın yeniden inşası."),
                 "zh": ("经济与投资", "零售贸易、固定资本投资、铁路、卡拉巴赫重建。"),
                 "ru": ("Экономика и инвестиции", "Розничная торговля, инвестиции в основной капитал, железные дороги, восстановление Карабаха.")},
     [("rank", "trade_pc"), ("rank", "investment_pc"), ("page", "invest")]),
    ("business", {"az": ("Şirkətlər və sənaye", "Ən böyük vergi ödəyiciləri, tender qalibləri, sənaye parkları və ali məktəblər."),
                  "en": ("Companies and industry", "The largest taxpayers, tender winners, industrial parks and universities."),
                  "tr": ("Şirketler ve sanayi", "En büyük vergi mükellefleri, ihale kazananları, sanayi parkları ve üniversiteler."),
                  "zh": ("企业与产业", "最大纳税人、中标企业、工业园区和高校。"),
                  "ru": ("Компании и промышленность", "Крупнейшие налогоплательщики, победители тендеров, промышленные парки и вузы.")},
     [("page", "taxpayers"), ("page", "companies"), ("page", "layers")]),
    ("procurement", {"az": ("Dövlət satınalması", "etender.gov.az-ın açıq müqavilələri: alıcılar, satınalma üsulları, qalib şirkətlər."),
                     "en": ("Public procurement", "Open contracts of etender.gov.az: buyers, procurement methods, winning companies."),
                     "tr": ("Kamu alımları", "etender.gov.az'ın açık sözleşmeleri: alıcılar, alım yöntemleri, kazanan şirketler."),
                     "zh": ("政府采购", "etender.gov.az 的公开合同：采购方、采购方式、中标企业。"),
                     "ru": ("Госзакупки", "Открытые контракты etender.gov.az: заказчики, способы закупки, компании-победители.")},
     [("page", "buyers"), ("page", "companies")]),
    ("law", {"az": ("Qanunlar, zəlzələlər, faktlar", "Əsas qanunlar, canlı zəlzələ xəritəsi və maraqlı rəqəmlər."),
             "en": ("Laws, earthquakes, facts", "Key laws, the live earthquake map and notable figures."),
             "tr": ("Yasalar, depremler, bilgiler", "Temel yasalar, canlı deprem haritası ve dikkat çeken rakamlar."),
             "zh": ("法律、地震、数据亮点", "主要法律、实时地震地图和值得关注的数字。"),
             "ru": ("Законы, землетрясения, факты", "Основные законы, карта землетрясений в реальном времени и интересные цифры.")},
     [("page", "laws"), ("page", "quakes"), ("page", "facts")]),
    ("machines", {"az": ("Data, süni intellekt, üzvlük", "CSV və JSON yükləmələri, AI agentlər üçün MCP və üç qapılı üzvlük planı."),
                  "en": ("Data, AI, membership", "CSV and JSON downloads, MCP for AI agents and the three-door membership plan."),
                  "tr": ("Veri, yapay zekâ, üyelik", "CSV ve JSON indirmeleri, yapay zekâ ajanları için MCP ve üç kapılı üyelik planı."),
                  "zh": ("数据、AI、会员", "CSV 和 JSON 下载、面向 AI 代理的 MCP，以及三扇门会员计划。"),
                  "ru": ("Данные, ИИ, членство", "Загрузки CSV и JSON, MCP для ИИ-агентов и план членства «три двери».")},
     [("page", "data"), ("page", "ai"), ("page", "join")]),
]


def _stats_label(kind, key, lang):
    if kind == "rank":
        return IND_BY[key]["label"][lang], PATHS[lang]["rank"].format(IND_BY[key]["slug"][lang])
    lab = {"index": lambda: T[lang]["units"], "maps": lambda: MAPT[lang]["nav"], "quakes": lambda: QT[lang]["nav"],
           "layers": lambda: NAV_SHORT["layers"][lang], "invest": lambda: INVT[lang]["nav"], "taxpayers": lambda: TAXT[lang]["nav"],
           "companies": lambda: COT[lang]["nav"], "buyers": lambda: BUYT[lang]["nav"], "household": lambda: HHT[lang]["nav"],
           "laws": lambda: LAWT[lang]["nav"], "ai": lambda: AIT[lang]["nav"], "data": lambda: T[lang]["data"],
           "facts": lambda: T[lang]["facts"], "join": lambda: JOINT[lang]["nav"]}[key]()
    return lab, PATHS[lang][key]


def stats_chips(lang):
    """A 'what are you looking for' row for the home page: one chip per topic, linking to the hub."""
    st = STATS_T[lang]
    li = "".join(f'<li><a href="{PATHS[lang]["stats"]}#{tid}">{esc(names[lang][0])}</a></li>' for tid, names, _ in STATS_THEMES)
    return f'<section><h2><a href="{PATHS[lang]["stats"]}">{esc(st["find"])}</a></h2><ul class="chips">{li}</ul></section>'


def stats_page(lang):
    st = STATS_T[lang]
    alts = {l: PATHS[l]["stats"] for l in LANGS}
    secs = []
    for tid, names, items in STATS_THEMES:
        title, line = names[lang]
        lis = []
        for kind, key in items:
            lab, href = _stats_label(kind, key, lang)
            q = f"{lab} {title} {line}".lower()
            lis.append(f'<li data-q="{esc(q)}"><a href="{href}">{esc(lab)}</a></li>')
        secs.append(f'<section class="theme" id="{tid}"><h2>{esc(title)}</h2><p class="dim">{esc(line)}</p><ul class="chips theme-items">{"".join(lis)}</ul></section>')
    body = f"""<header class="hero"><p class="kicker">CenPo</p><h1>{esc(st['h1'])}</h1><p class="lede">{esc(st['lede'])}</p>
<p><input type="search" class="finder" data-filter aria-label="{esc(st['find'])}" placeholder="{esc(st['ph'])}"></p></header>
{"".join(secs)}
<p class="dim" id="no-match" hidden>{esc(st['none'])}</p>
<section><p>{esc(st['dl'])} <a href="{PATHS[lang]['data']}">{esc(st['dl_a'])}</a></p></section>"""
    crumbs = [("CenPo", PATHS[lang]["index"]), (st["h1"], None)]
    write(alts, lang, page(lang, alts, st["title"], st["desc"], body, crumbs=crumbs))


JOINT = {
    "az": {"nav": "Güc mərkəzinə qoşul", "kicker": "Üzvlük", "h1": "Güc mərkəzinə qoşul",
           "title": "Güc mərkəzinə qoşul: qurum, şirkət və insanlar üçün üzvlük · CenPo",
           "desc": "CenPo üzvlüyü pilot mərhələdədir: üç qapı (dövlət, şirkətlər, insanlar), hər qapının alətləri, imza qaydası və əlaqə.",
           "lede": "CenPo rəsmi rəqəmləri bir yerə toplayır. Növbəti addım qurumların, şirkətlərin və insanların qoşulması, rəsmi portallara rahat çıxış və süni intellekt dövrünə sürətli keçiddir.",
           "status": "Üzvlük hələ açılmayıb: pilot mərhələdir. Aşağıdakılar planlaşdırılan qaydalardır; şərtlərin son mətni üzvlük açılanda dərc olunacaq.",
           "plan_h": "Planlaşdırılan qaydalar",
           "plan": ["Şirkət CenPo-nun MCP konnektoru ilə qoşulur. Öz süni intellektindən (Claude, ChatGPT, Gemini və s.), öz serverindən, CRM-indən, saytından və e-poçtundan istifadə etməyə davam edir.",
                    "CenPo-nun bilik bazası, alətləri və bacarıqları konnektor vasitəsilə işləyir. Konnektor ayrıldıqda onların istifadəsi dayanır.",
                    "Vergi, gömrük, tender və digər dövlət portalları ilə xəbərləşməni asanlaşdıran alətlər yalnız şirkətin öz razılığı ilə qoşulur. Token və şifrəni şirkət özü daxil edir; onlar CenPo-ya çatmır.",
                    "Üzvlük şərtləri Asan İmza və ya SİMA İmza ilə imzalanır. Şirkətin adı və şəxsi məlumatlar dərc olunmur; ümumi rəqəmlər ad göstərilmədən statistikada istifadə oluna bilər.",
                    "Şirkət özü icazə verdiyi məlumatı (fəaliyyət sahəsi, təcrübə, kataloq) hamıya açıq göstərə bilər."],
           "reg_h": "Qeydiyyat", "reg": "Maraqlanan qurum, şirkət və insanlar bizə yaza bilər; ilk iştirakçılar dəvətlə qoşulur. Bu səhifə məlumat yığmır.",
           "mail": "Yaz", "subject": "Güc mərkəzinə qoşulmaq istəyirik",
           "login_h": "Daxil ol", "login": "Hesablar hələ açılmayıb. Daxil olma üzvlük açılanda burada olacaq.",
           "teaser": "Qurumlar, şirkətlər və insanlar üçün üzvlük"},
    "en": {"nav": "Join the Center of Power", "kicker": "Membership", "h1": "Join the Center of Power",
           "title": "Join the Center of Power: membership for institutions, companies and people · CenPo",
           "desc": "CenPo membership is in a pilot phase: three doors (state, companies, people), the tools of each, the signature rules and how to get in touch.",
           "lede": "CenPo brings official figures together. The next step is for institutions, companies and people to join, with easy access to official portals and a fast move into the AI era.",
           "status": "Membership is not open yet: this is a pilot phase. What follows are the planned rules; the final terms will be published when membership opens.",
           "plan_h": "Planned rules",
           "plan": ["A company joins through CenPo's MCP connector. It keeps using its own AI (Claude, ChatGPT, Gemini and others), its own server, CRM, website and e-mail.",
                    "CenPo's knowledge base, tools and skills work through the connector. When the connector is removed, their use stops.",
                    "Tools that ease dealing with the tax, customs, tender and other state portals are connected only with the company's own consent. The company enters its tokens and passwords itself; they never reach CenPo.",
                    "The membership terms are signed with ASAN İmza or SİMA İmza. The company's name and personal data are not published; general figures may be used in statistics without the name.",
                    "A company may choose to show what it has allowed (field of activity, experience, catalogue) openly to everyone."],
           "reg_h": "Registration", "reg": "Interested institutions, companies and people can write to us; the first participants join by invitation. This page collects no data.",
           "mail": "Write to us", "subject": "We would like to join the Center of Power",
           "login_h": "Sign in", "login": "Accounts are not open yet. Sign-in will be here when membership opens.",
           "teaser": "Membership for institutions, companies and people"},
    "tr": {"nav": "Güç Merkezi'ne katıl", "kicker": "Üyelik", "h1": "Güç Merkezi'ne katıl",
           "title": "Güç Merkezi'ne katıl: kurumlar, şirketler ve insanlar için üyelik · CenPo",
           "desc": "CenPo üyeliği pilot aşamada: üç kapı (devlet, şirketler, insanlar), her kapının araçları, imza kuralları ve iletişim.",
           "lede": "CenPo resmî rakamları bir araya getirir. Sonraki adım kurumların, şirketlerin ve insanların katılması, resmî portallara kolay erişim ve yapay zekâ çağına hızlı geçiştir.",
           "status": "Üyelik henüz açık değil: pilot aşamadayız. Aşağıdakiler planlanan kurallardır; nihai şartlar üyelik açıldığında yayımlanacak.",
           "plan_h": "Planlanan kurallar",
           "plan": ["Şirket, CenPo'nun MCP bağlayıcısıyla katılır. Kendi yapay zekâsını (Claude, ChatGPT, Gemini vb.), kendi sunucusunu, CRM'ini, sitesini ve e-postasını kullanmaya devam eder.",
                    "CenPo'nun bilgi tabanı, araçları ve becerileri bağlayıcı üzerinden çalışır. Bağlayıcı kaldırıldığında kullanımları durur.",
                    "Vergi, gümrük, ihale ve diğer devlet portallarıyla iletişimi kolaylaştıran araçlar yalnızca şirketin kendi onayıyla bağlanır. Token ve şifreleri şirket kendisi girer; bunlar CenPo'ya ulaşmaz.",
                    "Üyelik şartları ASAN İmza veya SİMA İmza ile imzalanır. Şirketin adı ve kişisel veriler yayımlanmaz; genel rakamlar ad belirtilmeden istatistiklerde kullanılabilir.",
                    "Şirket, izin verdiği bilgileri (faaliyet alanı, deneyim, katalog) herkese açık gösterebilir."],
           "reg_h": "Kayıt", "reg": "İlgilenen kurumlar, şirketler ve kişiler bize yazabilir; ilk katılımcılar davetle katılır. Bu sayfa veri toplamaz.",
           "mail": "Bize yazın", "subject": "Güç Merkezi'ne katılmak istiyoruz",
           "login_h": "Giriş yap", "login": "Hesaplar henüz açık değil. Giriş, üyelik açıldığında burada olacak.",
           "teaser": "Kurumlar, şirketler ve insanlar için üyelik"},
    "zh": {"nav": "加入力量中心", "kicker": "会员", "h1": "加入力量中心",
           "title": "加入力量中心：面向机构、企业和个人的会员 · CenPo",
           "desc": "CenPo 会员目前处于试点阶段：三扇门（政府、企业、个人）、各自的工具、签名规则以及如何联系我们。",
           "lede": "CenPo 汇集官方数据。下一步是让机构、企业和个人加入，方便地使用官方门户，并快速进入 AI 时代。",
           "status": "会员尚未开放：目前是试点阶段。以下是计划中的规则；最终条款将在会员开放时发布。",
           "plan_h": "计划中的规则",
           "plan": ["企业通过 CenPo 的 MCP 连接器加入。企业继续使用自己的 AI（Claude、ChatGPT、Gemini 等）、自己的服务器、CRM、网站和电子邮件。",
                    "CenPo 的知识库、工具和技能通过连接器运行。移除连接器后，它们的使用随即停止。",
                    "方便与税务、海关、招标等政府门户沟通的工具，仅在企业自己同意后连接。令牌和密码由企业自己输入，不会到达 CenPo。",
                    "会员条款通过 ASAN İmza 或 SİMA İmza 签署。企业名称和个人数据不会公布；汇总数字可在不显示名称的情况下用于统计。",
                    "企业可以选择向所有人公开其允许的信息（经营领域、经验、产品目录）。"],
           "reg_h": "注册", "reg": "有兴趣的机构、企业和个人可以写信给我们；首批参与者通过邀请加入。本页面不收集任何数据。",
           "mail": "写信给我们", "subject": "我们希望加入力量中心",
           "login_h": "登录", "login": "账户尚未开放。会员开放后，登录将出现在这里。",
           "teaser": "面向机构、企业和个人的会员"},
    "ru": {"nav": "Присоединиться к Центру силы", "kicker": "Членство", "h1": "Присоединиться к Центру силы",
           "title": "Присоединиться к Центру силы: членство для организаций, компаний и людей · CenPo",
           "desc": "Членство в CenPo на пилотном этапе: три двери (государство, компании, люди), инструменты каждой, правила подписи и как связаться.",
           "lede": "CenPo собирает официальные данные в одном месте. Следующий шаг — присоединение организаций, компаний и людей, удобный доступ к официальным порталам и быстрый переход в эпоху ИИ.",
           "status": "Членство ещё не открыто: сейчас пилотный этап. Ниже планируемые правила; окончательные условия будут опубликованы при открытии членства.",
           "plan_h": "Планируемые правила",
           "plan": ["Компания подключается через MCP-коннектор CenPo. Она продолжает пользоваться собственным ИИ (Claude, ChatGPT, Gemini и др.), своим сервером, CRM, сайтом и почтой.",
                    "База знаний, инструменты и навыки CenPo работают через коннектор. Если коннектор отключить, их использование прекращается.",
                    "Инструменты, облегчающие общение с налоговым, таможенным, тендерным и другими государственными порталами, подключаются только с согласия самой компании. Токены и пароли вводит сама компания; к CenPo они не попадают.",
                    "Условия членства подписываются через ASAN İmza или SİMA İmza. Название компании и персональные данные не публикуются; общие цифры могут использоваться в статистике без названия.",
                    "Компания может сама открыть для всех то, что разрешила (сфера деятельности, опыт, каталог)."],
           "reg_h": "Регистрация", "reg": "Заинтересованные организации, компании и люди могут написать нам; первые участники подключаются по приглашению. Эта страница не собирает данные.",
           "mail": "Написать нам", "subject": "Мы хотим присоединиться к Центру силы",
           "login_h": "Войти", "login": "Учётные записи ещё не открыты. Вход появится здесь, когда откроется членство.",
           "teaser": "Членство для организаций, компаний и людей"},
}


JOIN3 = {
    "az": {
        "nav_h": "Üç qapı",
        "doors_h": "Üç qapı, bir platforma",
        "doors_lede": "Hər qapı eyni işi görür: rəsmi məlumata və dövlət portallarına rahat çıxış verir. Hər rəqəm mənbəsi ilə göstərilir; şirkətin öz bəyanı ayrıca qeyd olunur.",
        "ready_h": "Hazırdır", "planned_h": "Hazırlanır", "asks_h": "Üzv olanda soruşacağıq",
        "doors": [
            {"id": "institutions", "key": "inst", "name": "Dövlət", "tag": "Dövlət portallarına rahat çıxış",
             "who": "Dövlət qurumları və dövlət şirkətləri üçün",
             "gets": "Qurumun açıq məlumatı insanlar və süni intellekt agentləri üçün oxunaqlı olur, şirkətlərin sorğuları isə etibarlı kanaldan gəlir.",
             "ready": ["75 şəhər və rayon üzrə rəsmi DSK göstəriciləri", "Satınalan qurum səhifələri (etender.gov.az, 2024-dən)", "AI agentlər üçün MCP: get_place, rank, find_buyer"],
             "planned": ["Qurumun açıq məlumatının süni intellekt tərəfindən oxunaqlılıq yoxlaması", "Açıq məlumat dərci üçün hazır şablon", "Şirkətlərdən gələn sorğular üçün etibarlı kanal"],
             "asks": ["Rəsmi ad və tabe olduğu qurum", "Ümumi e-poçt və cavab kanalı", "Dərc etdiyi məlumat dəstləri və API və ya portal ünvanı", "Xidmətləri və cavab müddəti"]},
            {"id": "companies", "key": "comp", "name": "Şirkətlər", "tag": "Şirkətlərə rahat çıxış",
             "who": "Şirkətlər və sahibkarlar üçün",
             "gets": "Tenderlər və dövlət portalları izlənir; şirkətin icazə verdiyi məlumat insanlara və süni intellekt agentlərinə açılır.",
             "ready": ["Böyük tender qalibləri və vergi ödəyənlərinin yüzdən çox profili", "Satınalan qurumlar üzrə qalib şirkətlər və qiymət göstəriciləri", "AI agentlər üçün MCP: find_company"],
             "planned": ["Fəaliyyət sahəsinə uyğun tenderlər həftədə bir dəfə e-poçtla (ən çox 10), daxil olmadan", "Qalib qiymətin təxmin edilən qiymətə nisbəti", "Tender sənədlərinin avtomatik doldurulması", "Şirkətin öz MCP-si: icazə verdiyi kataloq, layihə və xidmətlər", "Portal bağlantıları: token və şifrə yalnız şirkətin öz cihazında"],
             "asks": ["Hüquqi ad; VÖEN yalnız yoxlama üçün, heç vaxt dərc olunmur", "Fəaliyyət sahəsi və ölçü aralığı", "İşləmə şəkli və istifadə etdiyi sistemlər (e-poçt, CRM, server, süni intellekt)", "Sertifikatlar və işlədiyi portallar", "Kataloq və layihələr: yalnız şirkət icazə verdikdə ictimai olur"]},
            {"id": "people", "key": "ppl", "name": "İnsanlar", "tag": "İnsanlara rahat çıxış",
             "who": "Vətəndaşlar və mütəxəssislər üçün",
             "gets": "Məişət və peşə işləri üçün alətlər və rəsmi rəqəmlər; öz məlumatı üzərində nəzarət həmişə insanın özündə qalır.",
             "ready": ["Ailə büdcəsi səhifəsi", "75 şəhər və rayonun rəsmi göstəriciləri", "Telegram bot: @centerofpowerbot"],
             "planned": ["Peşələr üçün alət dəstləri", "Həyat hadisəsi ssenariləri (məsələn, müəssisə açıram)", "İcazə paneli: kim nəyi görür"],
             "asks": ["Peşə və maraqlar", "Ölkə, şəhər və ya rayon səviyyəsində yer (istəyə görə)", "Dil", "Şəxsiyyət vəsiqəsi, FİN və ünvan soruşulmur"]},
        ],
        "ai_h": "Süni intellekt dövrünə sürətli keçid",
        "ai_lede": "Üzv olmağın əsas faydası: süni intellektlə işləyən sistemi sıfırdan qurmadan başlamaq və məlumatını həm insanlar, həm süni intellekt agentləri üçün əlçatan etmək.",
        "ai": ["Hər üzvün öz MCP-sini onunla birlikdə qururuq. Agentlər yalnız üzvün icazə verdiyi məlumatı oxuyur.",
               "Hazır alətlər, bacarıqlar və bilik bazası ilə üzv süni intellektdən birinci gündən istifadə edir.",
               "Üzv öz süni intellektində (Claude, ChatGPT, Gemini və s.), öz serverində, CRM-ində və e-poçtunda qalır."],
        "ladder_h": "İmza yalnız lazım olanda",
        "ladder": ["Açıq: rəqəmlər, profillər, tender statistikası. Qeydiyyat tələb olunmur.",
                   "E-poçt: həftəlik tender seçimi və bildirişlər.",
                   "Asan İmza və ya SİMA İmza: üzvlük şərtlərini imzalamaq və hüquqi şəxsiyyət tələb edən alətlər.",
                   "Portal bağlantıları: token və giriş üzvün öz cihazında qalır, CenPo onları görmür."],
        "ladder_note": "Asan İmza və SİMA İmza ilə texniki bağlantı operatorlarla (ASAN İmza mərkəzi, AzInTelecom) razılaşdırılmalıdır. Razılaşma olmayınca imza ilə giriş açılmır.",
    },
    "en": {
        "nav_h": "Three doors",
        "doors_h": "Three doors, one platform",
        "doors_lede": "Every door does the same job: easy access to official data and to state portals. Each figure carries its source; what a company says about itself is marked separately.",
        "ready_h": "Ready", "planned_h": "In preparation", "asks_h": "What we will ask when you join",
        "doors": [
            {"id": "institutions", "key": "inst", "name": "State", "tag": "Easy access to state portals",
             "who": "For state bodies and state-owned companies",
             "gets": "The body's open data becomes readable for people and AI agents, and requests from companies arrive through a trusted channel.",
             "ready": ["Official SSC figures for 75 cities and districts", "Buyer pages for contracting bodies (etender.gov.az, from 2024)", "MCP for AI agents: get_place, rank, find_buyer"],
             "planned": ["A check of how well AI can read the body's open data", "A ready template for publishing open data", "A trusted channel for requests from companies"],
             "asks": ["Official name and parent body", "A general e-mail and reply channel", "Published datasets and the API or portal address", "Services and response time"]},
            {"id": "companies", "key": "comp", "name": "Companies", "tag": "Easy access to companies",
             "who": "For companies and entrepreneurs",
             "gets": "Tenders and state portals are followed; what the company allows is opened to people and AI agents.",
             "ready": ["Profiles of more than a hundred large tender winners and taxpayers", "Winning companies and price figures by contracting body", "MCP for AI agents: find_company"],
             "planned": ["Tenders matching your field once a week by e-mail (at most 10), without signing in", "Winning price as a share of the estimated price", "Automatic filling of tender documents", "The company's own MCP: the catalogue, projects and services it allows", "Portal connections: tokens and passwords only on the company's own device"],
             "asks": ["Legal name; the tax ID only for checking, never published", "Field of activity and size range", "How it works and the systems it uses (e-mail, CRM, server, AI)", "Certificates and the portals it works with", "Catalogue and projects: public only if the company allows"]},
            {"id": "people", "key": "ppl", "name": "People", "tag": "Easy access for people",
             "who": "For citizens and professionals",
             "gets": "Tools for everyday and professional tasks and official figures; control over one's own data always stays with the person.",
             "ready": ["Family budget page", "Official figures for 75 cities and districts", "Telegram bot: @centerofpowerbot"],
             "planned": ["Tool kits for professions", "Life-event scenarios (for example, opening a business)", "A consent panel: who sees what"],
             "asks": ["Profession and interests", "Place at country, city or district level (optional)", "Language", "No ID card, personal ID number or address is asked"]},
        ],
        "ai_h": "A fast move into the AI era",
        "ai_lede": "The main benefit of joining: start with a working AI-enabled setup instead of building one from scratch, and make your data reachable for both people and AI agents.",
        "ai": ["We build each member's own MCP together with them. Agents read only what the member allows.",
               "With ready tools, skills and a knowledge base, a member uses AI from day one.",
               "The member stays on their own AI (Claude, ChatGPT, Gemini and others), their own server, CRM and e-mail."],
        "ladder_h": "A signature only when it is needed",
        "ladder": ["Open: figures, profiles, tender statistics. No registration.",
                   "E-mail: the weekly tender selection and notices.",
                   "ASAN İmza or SİMA İmza: to sign the membership terms and for tools that need a legal identity.",
                   "Portal connections: tokens and sign-in stay on the member's own device; CenPo does not see them."],
        "ladder_note": "The technical link with ASAN İmza and SİMA İmza has to be agreed with the operators (the ASAN İmza centre, AzInTelecom). Until it is agreed, sign-in by signature stays closed.",
    },
    "tr": {
        "nav_h": "Üç kapı",
        "doors_h": "Üç kapı, tek platform",
        "doors_lede": "Her kapı aynı işi görür: resmî verilere ve devlet portallarına kolay erişim. Her rakam kaynağıyla gösterilir; şirketin kendi beyanı ayrıca işaretlenir.",
        "ready_h": "Hazır", "planned_h": "Hazırlanıyor", "asks_h": "Katılırken soracaklarımız",
        "doors": [
            {"id": "institutions", "key": "inst", "name": "Devlet", "tag": "Devlet portallarına kolay erişim",
             "who": "Devlet kurumları ve devlet şirketleri için",
             "gets": "Kurumun açık verisi insanlar ve yapay zekâ ajanları için okunaklı olur, şirketlerin talepleri ise güvenilir bir kanaldan gelir.",
             "ready": ["75 şehir ve ilçe için resmî DSK göstergeleri", "Satın alan kurum sayfaları (etender.gov.az, 2024'ten)", "Yapay zekâ ajanları için MCP: get_place, rank, find_buyer"],
             "planned": ["Kurumun açık verisinin yapay zekâ tarafından okunabilirlik kontrolü", "Açık veri yayımlamak için hazır şablon", "Şirketlerden gelen talepler için güvenilir kanal"],
             "asks": ["Resmî ad ve bağlı olduğu kurum", "Genel e-posta ve yanıt kanalı", "Yayımladığı veri setleri ve API ya da portal adresi", "Hizmetleri ve yanıt süresi"]},
            {"id": "companies", "key": "comp", "name": "Şirketler", "tag": "Şirketlere kolay erişim",
             "who": "Şirketler ve girişimciler için",
             "gets": "İhaleler ve devlet portalları izlenir; şirketin izin verdiği bilgi insanlara ve yapay zekâ ajanlarına açılır.",
             "ready": ["Yüzden fazla büyük ihale kazananı ve vergi mükellefi profili", "Satın alan kurumlara göre kazanan şirketler ve fiyat göstergeleri", "Yapay zekâ ajanları için MCP: find_company"],
             "planned": ["Faaliyet alanına uygun ihaleler haftada bir e-postayla (en fazla 10), giriş yapmadan", "Kazanan fiyatın tahmini fiyata oranı", "İhale belgelerinin otomatik doldurulması", "Şirketin kendi MCP'si: izin verdiği katalog, proje ve hizmetler", "Portal bağlantıları: token ve şifre yalnızca şirketin kendi cihazında"],
             "asks": ["Hukuki ad; vergi numarası yalnızca doğrulama için, asla yayımlanmaz", "Faaliyet alanı ve büyüklük aralığı", "Çalışma biçimi ve kullandığı sistemler (e-posta, CRM, sunucu, yapay zekâ)", "Sertifikalar ve çalıştığı portallar", "Katalog ve projeler: yalnızca şirket izin verirse herkese açık olur"]},
            {"id": "people", "key": "ppl", "name": "İnsanlar", "tag": "İnsanlara kolay erişim",
             "who": "Vatandaşlar ve uzmanlar için",
             "gets": "Günlük ve mesleki işler için araçlar ve resmî rakamlar; kendi verisi üzerindeki denetim her zaman kişide kalır.",
             "ready": ["Aile bütçesi sayfası", "75 şehir ve ilçenin resmî göstergeleri", "Telegram botu: @centerofpowerbot"],
             "planned": ["Meslekler için araç setleri", "Yaşam olayı senaryoları (örneğin işletme açıyorum)", "İzin paneli: kim neyi görür"],
             "asks": ["Meslek ve ilgi alanları", "Ülke, şehir veya ilçe düzeyinde yer (isteğe bağlı)", "Dil", "Kimlik kartı, kimlik numarası ve adres sorulmaz"]},
        ],
        "ai_h": "Yapay zekâ çağına hızlı geçiş",
        "ai_lede": "Üye olmanın ana faydası: yapay zekâyla çalışan bir düzeni sıfırdan kurmadan başlamak ve verisini hem insanlar hem yapay zekâ ajanları için erişilebilir kılmak.",
        "ai": ["Her üyenin kendi MCP'sini onunla birlikte kuruyoruz. Ajanlar yalnızca üyenin izin verdiği bilgiyi okur.",
               "Hazır araçlar, beceriler ve bilgi tabanıyla üye yapay zekâyı ilk günden kullanır.",
               "Üye kendi yapay zekâsında (Claude, ChatGPT, Gemini vb.), kendi sunucusunda, CRM'inde ve e-postasında kalır."],
        "ladder_h": "İmza yalnızca gerektiğinde",
        "ladder": ["Açık: rakamlar, profiller, ihale istatistikleri. Kayıt gerekmez.",
                   "E-posta: haftalık ihale seçkisi ve bildirimler.",
                   "ASAN İmza veya SİMA İmza: üyelik şartlarını imzalamak ve hukuki kimlik gerektiren araçlar.",
                   "Portal bağlantıları: token ve giriş üyenin kendi cihazında kalır; CenPo bunları görmez."],
        "ladder_note": "ASAN İmza ve SİMA İmza ile teknik bağlantı operatörlerle (ASAN İmza merkezi, AzInTelecom) kararlaştırılmalıdır. Anlaşma olmadan imzayla giriş açılmaz.",
    },
    "zh": {
        "nav_h": "三扇门",
        "doors_h": "三扇门，一个平台",
        "doors_lede": "每扇门做同一件事：方便地获取官方数据和政府门户。每个数字都标明来源；企业自己的声明会单独标注。",
        "ready_h": "已可用", "planned_h": "筹备中", "asks_h": "加入时我们会询问",
        "doors": [
            {"id": "institutions", "key": "inst", "name": "政府", "tag": "方便地使用政府门户",
             "who": "面向政府机构和国有企业",
             "gets": "机构的开放数据对人和 AI 代理都可读，企业的请求通过可信渠道送达。",
             "ready": ["75 个城市和区的官方 DSK 指标", "采购机构页面（etender.gov.az，2024 年起）", "面向 AI 代理的 MCP：get_place、rank、find_buyer"],
             "planned": ["检查机构的开放数据是否便于 AI 读取", "发布开放数据的现成模板", "接收企业请求的可信渠道"],
             "asks": ["正式名称和上级机构", "通用电子邮箱和答复渠道", "已发布的数据集及 API 或门户地址", "提供的服务和答复时限"]},
            {"id": "companies", "key": "comp", "name": "企业", "tag": "方便地接触企业",
             "who": "面向企业和创业者",
             "gets": "跟踪招标和政府门户；企业允许的信息向人和 AI 代理开放。",
             "ready": ["一百多家大型中标企业和纳税大户的档案", "按采购机构列出的中标企业和价格指标", "面向 AI 代理的 MCP：find_company"],
             "planned": ["每周一次通过电子邮件发送与经营领域相符的招标（最多 10 条），无需登录", "中标价占估算价的比例", "自动填写招标文件", "企业自己的 MCP：其允许公开的目录、项目和服务", "门户连接：令牌和密码只保存在企业自己的设备上"],
             "asks": ["法定名称；税号仅用于核验，绝不公布", "经营领域和规模区间", "工作方式及使用的系统（邮件、CRM、服务器、AI）", "证书及使用的门户", "目录和项目：仅在企业允许时才公开"]},
            {"id": "people", "key": "ppl", "name": "个人", "tag": "方便地服务个人",
             "who": "面向公民和专业人士",
             "gets": "用于日常和职业事务的工具以及官方数字；对自己数据的控制权始终在本人手中。",
             "ready": ["家庭预算页面", "75 个城市和区的官方指标", "Telegram 机器人：@centerofpowerbot"],
             "planned": ["各职业的工具包", "生活事件场景（例如开办企业）", "授权面板：谁能看到什么"],
             "asks": ["职业和兴趣", "国家、城市或区一级的所在地（可选）", "语言", "不询问身份证件、个人身份号码和住址"]},
        ],
        "ai_h": "快速进入 AI 时代",
        "ai_lede": "加入的主要好处：无需从零搭建，就能用上 AI 化的工作体系，并让自己的数据对人和 AI 代理都可获取。",
        "ai": ["我们与每位成员一起搭建其专属 MCP。代理只读取成员允许的信息。",
               "借助现成的工具、技能和知识库，成员从第一天起就能使用 AI。",
               "成员继续使用自己的 AI（Claude、ChatGPT、Gemini 等）、自己的服务器、CRM 和电子邮件。"],
        "ladder_h": "仅在需要时才签名",
        "ladder": ["公开：数字、档案、招标统计。无需注册。",
                   "电子邮件：每周招标精选和通知。",
                   "ASAN İmza 或 SİMA İmza：签署会员条款，以及需要法律身份的工具。",
                   "门户连接：令牌和登录信息留在成员自己的设备上，CenPo 看不到。"],
        "ladder_note": "与 ASAN İmza 和 SİMA İmza 的技术对接需要与运营方（ASAN İmza 中心、AzInTelecom）商定。未达成一致前，不开放签名登录。",
    },
    "ru": {
        "nav_h": "Три двери",
        "doors_h": "Три двери, одна платформа",
        "doors_lede": "Каждая дверь делает одно дело: даёт удобный доступ к официальным данным и государственным порталам. Каждая цифра с источником; то, что компания сообщает о себе, отмечается отдельно.",
        "ready_h": "Готово", "planned_h": "Готовится", "asks_h": "О чём спросим при вступлении",
        "doors": [
            {"id": "institutions", "key": "inst", "name": "Государство", "tag": "Удобный доступ к государственным порталам",
             "who": "Для госорганов и государственных компаний",
             "gets": "Открытые данные органа становятся читаемыми для людей и ИИ-агентов, а запросы компаний приходят по надёжному каналу.",
             "ready": ["Официальные показатели ГКС по 75 городам и районам", "Страницы заказчиков (etender.gov.az, с 2024 года)", "MCP для ИИ-агентов: get_place, rank, find_buyer"],
             "planned": ["Проверка, насколько ИИ читает открытые данные органа", "Готовый шаблон публикации открытых данных", "Надёжный канал для запросов от компаний"],
             "asks": ["Официальное название и вышестоящий орган", "Общий адрес e-mail и канал ответа", "Опубликованные наборы данных и адрес API или портала", "Услуги и срок ответа"]},
            {"id": "companies", "key": "comp", "name": "Компании", "tag": "Удобный доступ к компаниям",
             "who": "Для компаний и предпринимателей",
             "gets": "Тендеры и государственные порталы отслеживаются; то, что компания разрешила, открывается людям и ИИ-агентам.",
             "ready": ["Профили более ста крупных победителей тендеров и налогоплательщиков", "Компании-победители и ценовые показатели по заказчикам", "MCP для ИИ-агентов: find_company"],
             "planned": ["Тендеры по сфере деятельности раз в неделю на e-mail (не более 10), без входа", "Отношение цены победителя к ожидаемой цене", "Автоматическое заполнение тендерной документации", "Собственный MCP компании: разрешённые ею каталог, проекты и услуги", "Подключения к порталам: токены и пароли только на устройстве компании"],
             "asks": ["Юридическое название; ИНН только для проверки, никогда не публикуется", "Сфера деятельности и размер", "Как работает и какие системы использует (e-mail, CRM, сервер, ИИ)", "Сертификаты и порталы, с которыми работает", "Каталог и проекты: публичны, только если компания разрешила"]},
            {"id": "people", "key": "ppl", "name": "Люди", "tag": "Удобный доступ для людей",
             "who": "Для граждан и специалистов",
             "gets": "Инструменты для бытовых и профессиональных дел и официальные цифры; контроль над своими данными всегда остаётся у человека.",
             "ready": ["Страница семейного бюджета", "Официальные показатели 75 городов и районов", "Telegram-бот: @centerofpowerbot"],
             "planned": ["Наборы инструментов по профессиям", "Сценарии жизненных событий (например, открываю бизнес)", "Панель разрешений: кто что видит"],
             "asks": ["Профессия и интересы", "Место на уровне страны, города или района (по желанию)", "Язык", "Удостоверение личности, личный номер и адрес не запрашиваются"]},
        ],
        "ai_h": "Быстрый переход в эпоху ИИ",
        "ai_lede": "Главная польза членства: начать работать с готовой системой на базе ИИ, а не строить её с нуля, и сделать свои данные доступными и для людей, и для ИИ-агентов.",
        "ai": ["Собственный MCP каждого участника мы строим вместе с ним. Агенты читают только то, что разрешил участник.",
               "С готовыми инструментами, навыками и базой знаний участник использует ИИ с первого дня.",
               "Участник остаётся на своём ИИ (Claude, ChatGPT, Gemini и др.), своём сервере, в своей CRM и почте."],
        "ladder_h": "Подпись только когда она нужна",
        "ladder": ["Открыто: цифры, профили, тендерная статистика. Регистрация не нужна.",
                   "E-mail: еженедельная подборка тендеров и уведомления.",
                   "ASAN İmza или SİMA İmza: подписать условия членства и инструменты, требующие юридической личности.",
                   "Подключения к порталам: токен и вход остаются на устройстве участника; CenPo их не видит."],
        "ladder_note": "Техническое подключение к ASAN İmza и SİMA İmza нужно согласовать с операторами (центр ASAN İmza, AzInTelecom). Пока согласования нет, вход по подписи не открывается.",
    },
}


PANEL3 = {
    "az": {"h": "Üzv olandan sonra səhifə necə görünəcək", "badge": "NÜMUNƏ",
           "warn": "Giriş hələ açılmayıb. Bu kartlar üzv olduqdan sonrakı görünüşün nümunəsidir; adlar uydurmadır, rəqəmlər real deyil.",
           "panels": [("inst", "Qurum paneli", "Nümunə qurum", [("Açıq məlumat dəstləri", "3 dərc olunub", "ok"), ("AI oxunaqlılığı", "yoxlanmayıb", "off"), ("Şirkət sorğuları", "bir kanal", "todo"), ("Əlaqə e-poçtu", "ümumi ünvan", "ok"), ("Cavab müddəti", "təyin edilməyib", "off")]),
                      ("comp", "Şirkət paneli", "Nümunə MMC", [("Profil", "60% tamamlanıb", "todo"), ("Bu həftənin tenderləri", "e-poçtla gəlir", "ok"), ("Fəaliyyət sahəsi", "hamıya açıq", "ok"), ("Kataloq və layihələr", "bağlı", "off"), ("Gömrük, vergi, etender", "qoşulmayıb", "off"), ("Öz MCP-niz", "qurulur", "todo")]),
                      ("ppl", "İnsan paneli", "Nümunə şəxs", [("Peşə alətləri", "seçilməyib", "off"), ("Həyat hadisəsi", "müəssisə açıram", "todo"), ("Yer", "yalnız mən görürəm", "off"), ("Şəxsi məlumat", "heç nə ictimai deyil", "ok"), ("Ailə büdcəsi", "hazırdır", "ok")])]},
    "en": {"h": "What the page will look like after you join", "badge": "SAMPLE",
           "warn": "Sign-in is not open yet. These cards are a sample of the view after joining; the names are invented and the figures are not real.",
           "panels": [("inst", "Institution panel", "Sample institution", [("Open datasets", "3 published", "ok"), ("AI readability", "not checked", "off"), ("Company requests", "one channel", "todo"), ("Contact e-mail", "general address", "ok"), ("Response time", "not set", "off")]),
                      ("comp", "Company panel", "Sample LLC", [("Profile", "60% complete", "todo"), ("This week's tenders", "arrive by e-mail", "ok"), ("Field of activity", "public", "ok"), ("Catalogue and projects", "private", "off"), ("Customs, tax, etender", "not connected", "off"), ("Your own MCP", "being built", "todo")]),
                      ("ppl", "Personal panel", "Sample person", [("Profession tools", "none chosen", "off"), ("Life event", "opening a business", "todo"), ("Location", "only I can see it", "off"), ("Personal data", "nothing is public", "ok"), ("Family budget", "ready", "ok")])]},
    "tr": {"h": "Üye olduktan sonra sayfa nasıl görünecek", "badge": "ÖRNEK",
           "warn": "Giriş henüz açık değil. Bu kartlar üye olduktan sonraki görünümün örneğidir; adlar uydurmadır, rakamlar gerçek değildir.",
           "panels": [("inst", "Kurum paneli", "Örnek kurum", [("Açık veri setleri", "3 yayımlandı", "ok"), ("Yapay zekâ okunabilirliği", "kontrol edilmedi", "off"), ("Şirket talepleri", "tek kanal", "todo"), ("İletişim e-postası", "genel adres", "ok"), ("Yanıt süresi", "belirlenmedi", "off")]),
                      ("comp", "Şirket paneli", "Örnek Ltd.", [("Profil", "%60 tamamlandı", "todo"), ("Bu haftanın ihaleleri", "e-postayla gelir", "ok"), ("Faaliyet alanı", "herkese açık", "ok"), ("Katalog ve projeler", "kapalı", "off"), ("Gümrük, vergi, etender", "bağlı değil", "off"), ("Kendi MCP'niz", "kuruluyor", "todo")]),
                      ("ppl", "Kişi paneli", "Örnek kişi", [("Meslek araçları", "seçilmedi", "off"), ("Yaşam olayı", "işletme açıyorum", "todo"), ("Yer", "yalnızca ben görürüm", "off"), ("Kişisel veri", "hiçbir şey herkese açık değil", "ok"), ("Aile bütçesi", "hazır", "ok")])]},
    "zh": {"h": "加入后页面将是什么样子", "badge": "示例",
           "warn": "登录尚未开放。这些卡片是加入后界面的示例；名称为虚构，数字并非真实。",
           "panels": [("inst", "机构面板", "示例机构", [("开放数据集", "已发布 3 个", "ok"), ("AI 可读性", "未检查", "off"), ("企业请求", "一个渠道", "todo"), ("联系邮箱", "通用地址", "ok"), ("答复时限", "未设置", "off")]),
                      ("comp", "企业面板", "示例有限公司", [("档案", "已完成 60%", "todo"), ("本周招标", "通过邮件送达", "ok"), ("经营领域", "公开", "ok"), ("目录和项目", "不公开", "off"), ("海关、税务、etender", "未连接", "off"), ("您自己的 MCP", "搭建中", "todo")]),
                      ("ppl", "个人面板", "示例个人", [("职业工具", "未选择", "off"), ("生活事件", "开办企业", "todo"), ("所在地", "仅自己可见", "off"), ("个人数据", "均不公开", "ok"), ("家庭预算", "已可用", "ok")])]},
    "ru": {"h": "Как будет выглядеть страница после вступления", "badge": "ПРИМЕР",
           "warn": "Вход пока не открыт. Эти карточки — пример вида после вступления; названия вымышлены, цифры не настоящие.",
           "panels": [("inst", "Панель организации", "Пример организации", [("Открытые наборы данных", "опубликовано 3", "ok"), ("Читаемость для ИИ", "не проверена", "off"), ("Запросы компаний", "один канал", "todo"), ("E-mail для связи", "общий адрес", "ok"), ("Срок ответа", "не задан", "off")]),
                      ("comp", "Панель компании", "Пример ООО", [("Профиль", "заполнен на 60%", "todo"), ("Тендеры недели", "приходят на e-mail", "ok"), ("Сфера деятельности", "открыта всем", "ok"), ("Каталог и проекты", "закрыты", "off"), ("Таможня, налоги, etender", "не подключено", "off"), ("Ваш MCP", "строится", "todo")]),
                      ("ppl", "Личная панель", "Пример человека", [("Профессиональные инструменты", "не выбраны", "off"), ("Жизненное событие", "открываю бизнес", "todo"), ("Место", "вижу только я", "off"), ("Личные данные", "ничего не публично", "ok"), ("Семейный бюджет", "готово", "ok")])]},
}


def panel_preview(lang):
    d = PANEL3[lang]
    cards = ""
    for key, kind, name, rows in d["panels"]:
        li = "".join(f'<li><span>{esc(a)}</span><b class="pill {st}">{esc(b)}</b></li>' for a, b, st in rows)
        cards += (f'<article class="pv" data-door="{key}"><p class="pv-badge">{esc(d["badge"])}</p><h3>{esc(kind)}</h3>'
                  f'<p class="pv-name">{esc(name)}</p><ul>{li}</ul></article>')
    return f'<section id="preview"><h2>{esc(d["h"])}</h2><p class="dim">{esc(d["warn"])}</p><div class="pv-grid">{cards}</div></section>'


def join_page(lang):
    t = JOINT[lang]
    d3 = JOIN3[lang]
    alts = {l: PATHS[l]["join"] for l in LANGS}
    plan = "".join(f"<li>{esc(x)}</li>" for x in t["plan"])
    href = "mailto:info@cenpo.com?subject=" + urllib.parse.quote(t["subject"])

    def ul(items):
        return "<ul>" + "".join(f"<li>{esc(x)}</li>" for x in items) + "</ul>"

    chips = "".join(f'<a href="#{d["id"]}" data-door="{d["key"]}">{esc(d["name"])}</a>' for d in d3["doors"])
    doors = "".join(
        f'''<section class="door" id="{d["id"]}" data-door="{d["key"]}"><p class="door-who">{esc(d["who"])}</p>
<h2>{esc(d["name"])}</h2><p class="door-tag">{esc(d["tag"])}</p><p>{esc(d["gets"])}</p>
<div class="door-cols"><div><h3>{esc(d3["ready_h"])}</h3>{ul(d["ready"])}</div><div><h3>{esc(d3["planned_h"])}</h3>{ul(d["planned"])}</div><div><h3>{esc(d3["asks_h"])}</h3>{ul(d["asks"])}</div></div></section>'''
        for d in d3["doors"])
    ladder = "".join(f"<li>{esc(x)}</li>" for x in d3["ladder"])
    body = f"""<header class="hero"><p class="kicker">{esc(t['kicker'])}</p><h1>{esc(t['h1'])}</h1>
<p class="lede">{esc(t['lede'])}</p><p class="dim">{esc(t['status'])}</p></header>
<nav class="door-nav" aria-label="{esc(d3['nav_h'])}">{chips}</nav>
<section><h2>{esc(d3['doors_h'])}</h2><p class="dim">{esc(d3['doors_lede'])}</p></section>
{doors}
<section id="ai"><h2>{esc(d3['ai_h'])}</h2><p>{esc(d3['ai_lede'])}</p>{ul(d3['ai']).replace('<ul>', '<ul class="src">')}</section>
<section id="ladder"><h2>{esc(d3['ladder_h'])}</h2><ol class="src ladder">{ladder}</ol><p class="dim">{esc(d3['ladder_note'])}</p></section>
{panel_preview(lang)}
<section><h2>{esc(t['plan_h'])}</h2><ul class="src">{plan}</ul></section>
<section id="register"><h2>{esc(t['reg_h'])}</h2><p>{esc(t['reg'])}</p><p><a class="btn" href="{esc(href)}">{esc(t['mail'])} →</a> <a class="btn btn-2" href="https://t.me/centerofpowerbot" rel="noopener">Telegram</a></p></section>
<section id="login"><h2>{esc(t['login_h'])}</h2><p>{esc(t['login'])}</p></section>"""
    crumbs = [("CenPo", PATHS[lang]["index"]), (t["nav"], None)]
    write(alts, lang, page(lang, alts, t["title"], t["desc"], body, crumbs=crumbs))


CSV_COLS = ["code", "name_az", "name_en", "kind", "region_code", "region_az", "region_en", "population_2026", "population_2019",
            "area_km2", "density", "change_2019_2026", "wage_2025_azn", "unemployment_2025_pct", "income_total_2025_thousand_azn",
            "income_per_person_month_2025_azn_estimate", "retail_trade_total_2025_thousand_azn", "retail_trade_per_person_2025_azn_estimate",
            "investment_total_2025_thousand_azn", "investment_per_person_2025_azn_estimate", "nakhchivan_total", "elev_mean_m_estimate",
            "elev_max_m_estimate", "lat", "lon", "page_az", "page_en", "page_tr", "page_zh", "page_ru", "name_ru"]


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
                     rel.get("elev_max"), ll[1], ll[0]] + [SITE + unit_path(u["code"], l) for l in LANGS] + [ufull(u, "ru")])
    with open(DATA / "cenpo-units.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLS)
        w.writerows(["" if v is None else v for v in r] for r in rows)
    cols = ["code", "name_az", "name_en", "units", "population_2026", "population_2019", "area_km2", "density", "change_2019_2026",
            "wage_2025_azn", "unemployment_2025_pct", "income_total_2025_thousand_azn", "retail_trade_total_2025_thousand_azn",
            "investment_total_2025_thousand_azn", "page_az", "page_en", "page_tr", "page_zh", "page_ru", "name_ru"]
    with open(DATA / "cenpo-regions.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for s in STATES:
            ec = s.get("econ") or {}
            w.writerow(["" if v is None else v for v in [
                s["fips"], s["full"], region_en(s), len(s.get("units") or []), s.get("population"), s.get("population_2019"),
                s.get("area_km2"), s.get("density"), s.get("change"), ec.get("wage"), ec.get("unemployment"), ec.get("income"),
                ec.get("trade"), ec.get("investment")] + [SITE + region_path(s["fips"], l) for l in LANGS] + [rfull(s, "ru")]])


DATA_PAGE = {
    "az": dict(
        title="Açıq data, API və MCP: Azərbaycanın rəsmi statistikası · CenPo",
        desc="CenPo-nun bütün rəqəmləri CSV və JSON kimi, AI agentlər üçün MCP serveri, mənbələr, sha256 və metodologiya.",
        h1="Açıq data, API və MCP",
        lede="Xəritədəki hər rəqəm aşağıdakı fayllardadır. CenPo-nun mətnləri və hesablamaları CC BY 4.0, DSK datası CC0 və DSK-nın şərtləri, sərhədlər CC BY ilədir.",
        dl="Yükləmələr", units_csv="{n} şəhər və rayon, bütün göstəricilər, adlar və beş dildə səhifə keçidləri",
        regions_csv="14 iqtisadi rayon", json="xəritənin öz JSON faylları (CORS açıq)", raw="xam fayllar, commit və sha256 ilə",
        mcp_h="AI agentlər üçün MCP serveri",
        mcp="Claude, ChatGPT və digər agentlər rəsmi statistikanı birbaşa soruşa bilər: <code>https://cenpo.com/mcp</code> (Streamable HTTP, açar tələb etmir). Alətlər: <code>search_places</code>, <code>get_place</code>, <code>rank</code>, <code>list_indicators</code>.",
        method_h="Metodologiya", method=None, details="Ətraflı", cite_h="İstinad",
        cite="CenPo (2026). Azərbaycanın açıq data atlası. https://cenpo.com. Data: Azərbaycan Respublikasının Dövlət Statistika Komitəsi."),
    "en": dict(
        title="Open data, API and MCP server: official statistics of Azerbaijan · CenPo",
        desc="All of CenPo's figures as CSV and JSON, an MCP server for AI agents, sources with SHA-256, and the method.",
        h1="Open data, API and MCP server",
        lede="Every number on the map is in the files below. CenPo's texts and calculations are CC BY 4.0; DSK data CC0 and DSK terms; boundaries CC BY.",
        dl="Downloads", units_csv="{n} cities and districts, all indicators, names and page links in five languages",
        regions_csv="14 economic regions", json="the map's own JSON (CORS open)", raw="raw inputs, pinned by commit and SHA-256",
        mcp_h="MCP server for AI agents",
        mcp="Claude, ChatGPT and other agents can query the official statistics directly: <code>https://cenpo.com/mcp</code> (Streamable HTTP, no key). Tools: <code>search_places</code>, <code>get_place</code>, <code>rank</code>, <code>list_indicators</code>.",
        method_h="Method",
        method=("Official figures are taken unchanged from DSK's tables (State Statistical Committee of the Republic of Azerbaijan). "
                "Per-person figures for income, retail trade and investment are CenPo's calculation: DSK's total for {ey} ÷ DSK's population on {d}; "
                "income is divided by 12 (monthly). DSK's open data has no per-person figures by city and district. No per-person figure is computed for the 12 units "
                "of Karabakh and East Zangezur where DSK's population is the one it attributes to the district. The Nakhchivan Autonomous Republic's 8 units show the republic's totals."),
        details="Details", cite_h="Cite",
        cite="CenPo (2026). Open data atlas of Azerbaijan. https://cenpo.com. Data: State Statistical Committee of the Republic of Azerbaijan."),
    "tr": dict(
        title="Açık veri, API ve MCP sunucusu: Azerbaycan'ın resmî istatistikleri · CenPo",
        desc="CenPo'nun tüm rakamları CSV ve JSON olarak, yapay zekâ ajanları için MCP sunucusu, SHA-256'lı kaynaklar ve yöntem.",
        h1="Açık veri, API ve MCP sunucusu",
        lede="Haritadaki her rakam aşağıdaki dosyalarda. CenPo'nun metinleri ve hesaplamaları CC BY 4.0; DSK verisi CC0 ve DSK koşulları; sınırlar CC BY.",
        dl="İndirmeler", units_csv="{n} şehir ve rayon, tüm göstergeler, adlar ve beş dilde sayfa bağlantıları",
        regions_csv="14 ekonomik bölge", json="haritanın kendi JSON dosyaları (CORS açık)", raw="ham girdiler, commit ve SHA-256 ile sabitlenmiş",
        mcp_h="Yapay zekâ ajanları için MCP sunucusu",
        mcp="Claude, ChatGPT ve diğer ajanlar resmî istatistikleri doğrudan sorgulayabilir: <code>https://cenpo.com/mcp</code> (Streamable HTTP, anahtar gerekmez). Araçlar: <code>search_places</code>, <code>get_place</code>, <code>rank</code>, <code>list_indicators</code>.",
        method_h="Yöntem",
        method=("Resmî rakamlar DSK'nın (Azerbaycan Cumhuriyeti Devlet İstatistik Komitesi) tablolarından değiştirilmeden alınır. "
                "Gelir, perakende ticaret ve yatırım için kişi başına rakamlar CenPo'nun hesaplamasıdır: DSK'nın {ey} toplamı ÷ DSK'nın {d} tarihli nüfusu; "
                "gelir 12'ye bölünür (aylık). DSK'nın açık verisinde şehir ve rayon bazında kişi başına rakam yoktur. DSK'nın nüfus rakamının rayona atfedilen "
                "nüfus olduğu Qarabağ ve Şərqi Zəngəzur ekonomik bölgelerinin 12 biriminde kişi başına rakam hesaplanmaz. Naxçıvan Özerk Cumhuriyeti'nin "
                "8 birimi cumhuriyetin toplamlarını gösterir."),
        details="Ayrıntılar", cite_h="Atıf",
        cite="CenPo (2026). Azerbaycan'ın açık veri atlası. https://cenpo.com. Veri: Azerbaycan Cumhuriyeti Devlet İstatistik Komitesi."),
    "zh": dict(
        title="开放数据、API与MCP服务器：阿塞拜疆官方统计 · CenPo",
        desc="CenPo全部数字的CSV和JSON下载、面向AI智能体的MCP服务器、附SHA-256的数据来源以及方法说明。",
        h1="开放数据、API与MCP服务器",
        lede="地图上的每个数字都在下列文件中。CenPo的文字与计算采用CC BY 4.0；DSK数据为CC0并适用DSK条款；边界数据为CC BY。",
        dl="下载", units_csv="{n}个城市和区，全部指标，名称及五种语言的页面链接",
        regions_csv="14个经济区", json="地图自身的JSON文件（开放CORS）", raw="原始数据，以提交记录和SHA-256固定",
        mcp_h="面向AI智能体的MCP服务器",
        mcp="Claude、ChatGPT等智能体可以直接查询官方统计：<code>https://cenpo.com/mcp</code>（Streamable HTTP，无需密钥）。工具：<code>search_places</code>、<code>get_place</code>、<code>rank</code>、<code>list_indicators</code>。",
        method_h="方法",
        method=("官方数据直接取自DSK（阿塞拜疆共和国国家统计委员会）的表格，未作改动。收入、零售贸易和投资的人均数字为CenPo的计算："
                "DSK的{ey}年总数 ÷ DSK截至{d}的人口；收入再除以12（按月）。DSK开放数据中没有按城市和区划分的人均数字。"
                "在Karabakh和East Zangezur经济区的12个单位，DSK的人口数是归属于该区的人口，因此不计算人均数字。"
                "纳希切万自治共和国的8个单位显示该共和国的总数。"),
        details="详情", cite_h="引用",
        cite="CenPo (2026). 阿塞拜疆开放数据地图集. https://cenpo.com. 数据：阿塞拜疆共和国国家统计委员会。"),
    "ru": dict(
        title="Открытые данные, API и MCP-сервер: официальная статистика Азербайджана · CenPo",
        desc="Все данные CenPo в CSV и JSON, MCP-сервер для ИИ-агентов, источники с SHA-256 и методика.",
        h1="Открытые данные, API и MCP-сервер",
        lede="Каждое число на карте есть в файлах ниже. Тексты и расчёты CenPo — CC BY 4.0; данные DSK — CC0 и условия DSK; границы — CC BY.",
        dl="Загрузки", units_csv="{n} городов и районов, все показатели, названия и ссылки на страницы на пяти языках",
        regions_csv="14 экономических районов", json="собственные JSON-файлы карты (CORS открыт)",
        raw="исходные данные, зафиксированные коммитом и SHA-256",
        mcp_h="MCP-сервер для ИИ-агентов",
        mcp="Claude, ChatGPT и другие агенты могут напрямую запрашивать официальную статистику: <code>https://cenpo.com/mcp</code> (Streamable HTTP, без ключа). Инструменты: <code>search_places</code>, <code>get_place</code>, <code>rank</code>, <code>list_indicators</code>.",
        method_h="Методика",
        method=("Официальные данные берутся из таблиц DSK (Государственный статистический комитет Азербайджанской Республики) без изменений. "
                "Показатели доходов, розничной торговли и инвестиций на душу населения — расчёт CenPo: итог DSK за {ey} год ÷ численность "
                "населения по DSK на {d}; доходы делятся на 12 (в месяц). В открытых данных DSK нет показателей на душу населения по городам "
                "и районам. Для 12 единиц Карабахского и Восточно-Зангезурского экономических районов, где численность населения по DSK — "
                "это население, отнесённое к району, показатели на душу населения не рассчитываются. 8 единиц Нахчыванской Автономной "
                "Республики показывают итоги республики."),
        details="Подробнее", cite_h="Как ссылаться",
        cite="CenPo (2026). Атлас открытых данных Азербайджана. https://cenpo.com. Данные: Государственный статистический комитет Азербайджанской Республики."),
}


FIX = {
    "az": dict(fix_h="Dəqiqlik və düzəlişlər", fix=[
        "<strong>Rəsmi</strong> etiketi DSK-nın rəqəminin dəyişdirilmədən götürüldüyünü, <strong>təxmin</strong> etiketi isə CenPo-nun hesabladığını (məsələn, adambaşına) bildirir.",
        "Hər qatın altında mənbə və data tarixi yazılır. Xam fayllar sha256 ilə saxlanır, hər dəyişiklik açıq tarixçədə və avtomatik testlərdən keçir.",
        "Səhv görsəniz, xəritədə qatın altındakı <em>Səhv var?</em> keçidi ilə açıq forma açılır: rəqəmi rəsmi mənbə ilə yoxlayıb düzəldirik."],
        fix_link="Tarixçə və bildirişlər"),
    "en": dict(fix_h="Accuracy and corrections", fix=[
        "The <strong>official</strong> tag means DSK's figure is used unchanged; the <strong>estimate</strong> tag means CenPo calculated it (for example per person).",
        "Under every map layer the source and the data date are written. Raw files are kept with sha256, and every change is in a public history and passes automatic tests.",
        "If you see a mistake, the <em>Spot an error?</em> link under the layer on the map opens a public form: we check the figure against the official source and correct it."],
        fix_link="History and reports"),
    "tr": dict(fix_h="Doğruluk ve düzeltmeler", fix=[
        "<strong>Resmî</strong> etiketi DSK'nın rakamının değiştirilmeden alındığını, <strong>tahmin</strong> etiketi ise CenPo'nun hesapladığını (örneğin kişi başına) gösterir.",
        "Her katmanın altında kaynak ve veri tarihi yazılır. Ham dosyalar sha256 ile saklanır, her değişiklik açık bir geçmişte yer alır ve otomatik testlerden geçer.",
        "Bir hata görürseniz, haritada katmanın altındaki <em>Hata mı var?</em> bağlantısı açık bir form açar: rakamı resmî kaynakla kontrol edip düzeltiriz."],
        fix_link="Geçmiş ve bildirimler"),
    "zh": dict(fix_h="准确性与更正", fix=[
        "<strong>官方</strong>标签表示直接采用 DSK 的数字；<strong>估算</strong>标签表示由 CenPo 计算（例如人均值）。",
        "每个图层下方都写明来源和数据日期。原始文件附 sha256 保存，每次修改都有公开记录并通过自动测试。",
        "如发现错误，地图上图层下方的<em>发现错误？</em>链接会打开公开表单：我们会对照官方来源核实并更正。"],
        fix_link="历史与报告"),
    "ru": dict(fix_h="Точность и исправления", fix=[
        "Метка <strong>официально</strong> означает, что цифра DSK взята без изменений; метка <strong>оценка</strong> — что её рассчитал CenPo (например, на душу населения).",
        "Под каждым слоем карты указаны источник и дата данных. Исходные файлы хранятся с sha256, каждое изменение остаётся в открытой истории и проходит автоматические тесты.",
        "Если вы видите ошибку, ссылка <em>Ошибка?</em> под слоем на карте открывает открытую форму: мы сверим цифру с официальным источником и исправим."],
        fix_link="История и сообщения"),
}
for _l in LANGS:
    DATA_PAGE[_l].update(FIX[_l])


STATS = {
    "az": dict(h="İstifadə statistikası", lede="Sayt ziyarətçi izləmir: yalnız ümumi rəqəmlər, çərəzsiz və botlar çıxarılmaqla. IP, axtarış sorğusu və ya tək ziyarətçi göstərilmir; 5-dən az olan qruplar atılır.",
        soon="Statistika tezliklə burada olacaq.", visits="son {n} gündə ziyarət", views="son {n} gündə səhifə baxışı", perday="Günlər üzrə səhifə baxışları",
        countries="Ölkələr", pages="Səhifələr", referrers="Haradan gəliblər", devices="Cihazlar", note="Mənbə: Cloudflare Web Analytics. Yenilənib: {d}. Açıq JSON: /api/stats"),
    "en": dict(h="Visit statistics", lede="The site does not track visitors: only totals, cookie-free, with bots removed. No IP addresses, search queries or single visitors are shown; groups under 5 are dropped.",
        soon="Statistics will appear here soon.", visits="visits in the last {n} days", views="page views in the last {n} days", perday="Page views per day",
        countries="Countries", pages="Pages", referrers="Where visitors came from", devices="Devices", note="Source: Cloudflare Web Analytics. Updated: {d}. Open JSON: /api/stats"),
    "tr": dict(h="Ziyaret istatistikleri", lede="Site ziyaretçileri izlemez: yalnızca toplamlar, çerezsiz ve botlar çıkarılmış olarak. IP adresi, arama sorgusu veya tek tek ziyaretçi gösterilmez; 5'ten az olan gruplar atılır.",
        soon="İstatistikler yakında burada olacak.", visits="son {n} günde ziyaret", views="son {n} günde sayfa görüntüleme", perday="Günlük sayfa görüntüleme",
        countries="Ülkeler", pages="Sayfalar", referrers="Nereden geldiler", devices="Cihazlar", note="Kaynak: Cloudflare Web Analytics. Güncelleme: {d}. Açık JSON: /api/stats"),
    "zh": dict(h="访问统计", lede="本站不追踪访客：仅显示汇总数字，不使用 Cookie，已排除机器人。不显示 IP 地址、搜索词或单个访客；少于 5 次的分组会被舍去。",
        soon="统计数据即将在此显示。", visits="近 {n} 天访问次数", views="近 {n} 天页面浏览量", perday="每日页面浏览量",
        countries="国家", pages="页面", referrers="访客来源", devices="设备", note="来源：Cloudflare Web Analytics。更新：{d}。开放 JSON：/api/stats"),
    "ru": dict(h="Статистика посещений", lede="Сайт не отслеживает посетителей: только итоговые цифры, без cookie и без ботов. IP-адреса, поисковые запросы и отдельные посетители не показываются; группы меньше 5 отбрасываются.",
        soon="Статистика скоро появится здесь.", visits="посещений за последние {n} дн.", views="просмотров страниц за последние {n} дн.", perday="Просмотры страниц по дням",
        countries="Страны", pages="Страницы", referrers="Откуда пришли", devices="Устройства", note="Источник: Cloudflare Web Analytics. Обновлено: {d}. Открытый JSON: /api/stats"),
}


def data_page(lang):
    t = T[lang]
    alts = {l: PATHS[l]["data"] for l in LANGS}
    D = DATA_PAGE[lang]
    ST = STATS[lang]
    method = D["method"].format(ey=EY, d=date_l(DSK_DATE, lang)) if D["method"] else (
        "Rəsmi rəqəmlər DSK-nın cədvəllərindən dəyişdirilmədən götürülür. " + SOURCES.get("cenpo_per_capita", {}).get("description", ""))
    body = f"""<header class="hero"><p class="kicker">{t['data']}</p><h1>{D['h1']}</h1>
<p class="lede">{esc(D['lede'])}</p></header>
<section><h2>{D['dl']}</h2><ul class="src">
<li><a href="/data/cenpo-units.csv">cenpo-units.csv</a> · {esc(D['units_csv'].format(n=NU))}</li>
<li><a href="/data/cenpo-regions.csv">cenpo-regions.csv</a> · {esc(D['regions_csv'])}</li>
<li><a href="/data/units.json">units.json</a>, <a href="/data/states.json">states.json</a>, <a href="/data/nation.json">nation.json</a>, <a href="/data/sources.json">sources.json</a> · {esc(D['json'])}</li>
<li><a href="https://github.com/CENPO-CenterOfPower/cenpo-data">cenpo-data</a> · {esc(D['raw'])}</li></ul></section>
<section><h2>{D['mcp_h']}</h2>
<p>{D['mcp']}</p>
<pre>claude mcp add --transport http cenpo https://cenpo.com/mcp</pre></section>
<section><h2>{D['method_h']}</h2><p>{esc(method)}</p>
<p>{D['details']}: <a href="https://github.com/CENPO-CenterOfPower/cenpo/blob/main/DATA-SOURCES.md">DATA-SOURCES.md</a>.</p></section>
<section><h2>{D['fix_h']}</h2><ul>{"".join(f"<li>{x}</li>" for x in D['fix'])}</ul>
<p><a href="https://github.com/CENPO-CenterOfPower/cenpo/commits/main">{D['fix_link']}</a> · <a href="https://github.com/CENPO-CenterOfPower/cenpo/issues?q=label%3Adata">label: data</a></p></section>
<section><h2>{D['cite_h']}</h2><pre>{esc(D['cite'])}</pre></section>
<section><h2>{ST['h']}</h2><p>{esc(ST['lede'])}</p><div id="stats"><p class="st-note">…</p></div></section>
<script type="application/json" id="stext">{json.dumps(ST, ensure_ascii=False)}</script>
<script src="/assets/stats.js" defer></script>"""
    jsonld = {"@context": "https://schema.org", "@type": "Dataset", "@id": SITE + "/en/data/#dataset",
              "name": "CenPo: official statistics of Azerbaijan's cities, districts and economic regions",
              "alternateName": ["Azərbaycanın şəhər və rayonları üzrə rəsmi statistika",
                                "Azerbaycan'ın şehir ve rayonlarına ait resmî istatistikler", "阿塞拜疆城市、区和经济区官方统计",
                                "Официальная статистика городов, районов и экономических районов Азербайджана"],
              "description": ("Population (1 January 2026, 2019 census), area, density, average monthly nominal wage and unemployment rate (2025), "
                              "population income, retail trade turnover and fixed-capital investment (2025 totals; per-person values are "
                              "CenPo estimates) and relief for Azerbaijan's 75 cities and districts and 14 economic regions. Source: State "
                              "Statistical Committee of the Republic of Azerbaijan (DSK) and official boundaries from opendata.az."),
              "url": SITE + "/en/data/", "license": "https://creativecommons.org/licenses/by/4.0/", "isAccessibleForFree": True,
              "inLanguage": [HREFLANG[l] for l in LANGS],
              "creator": {"@type": "Organization", "name": "CenPo", "url": SITE + "/"},
              "keywords": ["Azerbaijan", "statistics", "population", "wages", "unemployment", "districts", "rayon", "open data"],
              "spatialCoverage": {"@type": "Place", "name": "Azerbaijan"}, "temporalCoverage": "2015/2026",
              "distribution": [
                  {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/cenpo-units.csv"},
                  {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE + "/data/cenpo-regions.csv"},
                  {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/data/units.json"}]}
    write(alts, lang, page(lang, alts, D["title"], D["desc"], body, jsonld=jsonld,
                           crumbs=[(t["home"], map_href(lang)), (t["data"], None)]))


def write_sitemap():
    def links(alts):
        return "".join(f'<xhtml:link rel="alternate" hreflang="{HREFLANG[l]}" href="{SITE + alts[l]}"/>' for l in LANGS) + \
            f'<xhtml:link rel="alternate" hreflang="x-default" href="{SITE + alts[X_DEFAULT]}"/>'

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
             f"  <url><loc>{SITE}/</loc></url>",
             f"  <url><loc>{SITE}/privacy</loc></url>"]
    for p in PAGES:
        lines.append(f"  <url><loc>{SITE + p}</loc>{links(ALTS[p])}</url>")
    lines.append("</urlset>")
    (WEB / "sitemap.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_robots():
    (WEB / "robots.txt").write_text(
        "# CenPo welcomes search engines, AI assistants and AI training: the content is open (CC BY 4.0; data CC0/CC BY).\n"
        "User-agent: *\n"
        "Content-Signal: search=yes, ai-input=yes, ai-train=yes\n"
        "Allow: /\n\n"
        "# Named crawlers, so that no one has to guess: the same rules for search and for AI (consecutive User-agent lines share them)\n"
        + "".join(f"User-agent: {b}\n" for b in ("Googlebot", "Bingbot", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot",
                                                 "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User", "Google-Extended",
                                                 "Applebot", "Applebot-Extended", "CCBot", "Meta-ExternalAgent", "Bytespider"))
        + "Content-Signal: search=yes, ai-input=yes, ai-train=yes\n"
        "Allow: /\n\n"
        f"# For machines: {SITE}/llms.txt, {SITE}/llms-full.txt, {SITE}/openapi.json, {SITE}/data/catalog.jsonld, MCP {SITE}/mcp\n"
        f"Sitemap: {SITE}/sitemap.xml\n", encoding="utf-8")


def write_llms(fact_items):
    ne = NAT.get("econ") or {}
    lines = [
        "# CenPo (Center of Power, Güc Mərkəzi): open data atlas of Azerbaijan",
        "",
        f"> Official statistics of Azerbaijan's {NU} cities and districts and 14 economic regions from the State Statistical "
        f"Committee (DSK) and official boundaries, on a hexagon map. Population {NAT['population']:,} ({DSK_DATE}); average "
        f"monthly nominal wage {ne.get('wage')} AZN and unemployment {ne.get('unemployment')}% ({EY}). Every figure has a source, "
        "date and licence; CenPo's own calculations are marked as estimates. Text CC BY 4.0, DSK data CC0. Pages in Azerbaijani, "
        "English, Turkish, Chinese and Russian.",
        "",
        "## Pages",
        f"- [Cities and districts (English)]({SITE}/en/): national figures, all {NU} units and 14 economic regions",
        f"- [Şəhər və rayonlar (Azərbaycanca)]({SITE}/az/)",
        f"- [Şehirler ve rayonlar (Türkçe)]({SITE}/tr/)",
        f"- [城市与区（简体中文）]({SITE}/zh/)",
        f"- [Города и районы (Русский)]({SITE}/ru/)",
        f"- [Facts]({SITE}/en/facts/): sourced one-line facts",
        f"- [Rankings]({SITE}/en/ranking/population/): population, density, change, wages, unemployment, income, trade, investment, elevation",
        f"- [Open data, API and MCP]({SITE}/en/data/): downloads, method, citation",
        f"- [For AI agents]({SITE}/en/ai/): endpoints, MCP setup, rules for citing, example questions",
        f"- [Full text of all figures]({SITE}/llms-full.txt): every city, district and region as plain text",
        "- [AZ-Fakt on Hugging Face](https://huggingface.co/datasets/CENPO/az-fakt): open dataset of official Azerbaijani place names and statistics plus 745 sourced questions for testing language models; CC BY 4.0",
        f"- [OpenAPI description]({SITE}/openapi.json) and [dataset catalogue (JSON-LD)]({SITE}/data/catalog.jsonld)",
        f"- [Data archive]({SITE}/data/archive.json): when each data file was first published and every change, with GitHub commit links",
        f"- [Interactive map]({SITE}/): ?lang=az, en, tr, zh or ru",
        f"- [Maps to download]({SITE}/en/maps/): administrative map, economic regions, Karabakh and East Zangezur, Nakhchivan, "
        "Baku districts; PNG, PDF and SVG in five languages, official boundaries, CC BY 4.0",
        f"- [Latest earthquakes]({SITE}/en/earthquakes/): live map and list for Azerbaijan and the neighbouring regions "
        "(EMSC-CSEM, CC BY 4.0), place named by official boundaries, Baku time; also /az/zelzeleler/, /tr/depremler/, "
        "/zh/earthquakes/, /ru/earthquakes/",
        f"- [Infrastructure and investment]({SITE}/en/investment/): rail and metro annual totals, Karabakh reconstruction funding, foreign investment, "
        "ADB, World Bank and EBRD commitments; official figures with source and date; also /az/investisiya/, /tr/yatirim/, /zh/investment/, /ru/investment/; data: /data/invest.json",
        f"- [100 largest taxpayers]({SITE}/en/taxpayers/): the State Tax Service's 2025 list (rank, name, receipts in million AZN, total {TAX['total_million_azn']:,.1f}), grouped by words in the name; "
        "no address or district exists in the source, so nothing is mapped; also /az/vergi-odeyicileri/, /tr/vergi-mukellefleri/, /zh/taxpayers/, /ru/taxpayers/; data: /data/top-taxpayers.json",
        f"- [State buyers]({SITE}/en/buyers/): the 100 largest buyers on etender.gov.az (public contracts, 2024 onward): contracts, amount (CenPo estimate), procurement method, five largest legal suppliers, office place; one page per buyer; also /az/alicilar/, /tr/alicilar/, /zh/buyers/, /ru/buyers/; data: /data/buyers.json, /data/buyers.csv; MCP tool find_buyer",
        f"- [Large-company profiles]({SITE}/en/companies/): about 130 large tender winners and taxpayers: activity, website and contacts from the company's own site (not verified by CenPo), ranks; also /az/sirketler/, /tr/sirketler/, /zh/companies/, /ru/companies/; data: /data/companies.json, /data/companies.csv; MCP tool find_company",
        f"- [Household budget (B2C)]({SITE}/en/household-budget/): DSK household survey 2025: income and spending per person, income sources, spending structure, urban and rural; 2026 living minimum; a calculator that runs in the browser and sends nothing; also /az/aile-budcesi/, /tr/hane-butcesi/, /zh/household-budget/, /ru/household-budget/; data: /data/household.json",
        f"- [Industry and education map]({SITE}/en/industry-and-education/): 10 industrial parks and 42 civilian higher-education institutions on official boundaries, "
        "two views; city or district level; also /az/senaye-ve-tehsil/, /tr/sanayi-ve-egitim/, /zh/industry-and-education/, /ru/industry-and-education/; data: /data/industry.json, /data/education.json",
        f"- [Key laws and documents]({SITE}/en/laws/): register of 23 key laws with number, date, status and a link to the official text on e-qanun.az (links, not copies); "
        "also /az/qanunlar/, /tr/yasalar/, /zh/laws/, /ru/laws/; data: /data/laws.json",
        "",
        "## Data",
        f"- [cenpo-units.csv]({SITE}/data/cenpo-units.csv): one row per city/district, all indicators, AZ, EN and RU names, page URLs in five languages",
        f"- [cenpo-regions.csv]({SITE}/data/cenpo-regions.csv)",
        f"- [units.json]({SITE}/data/units.json), [sources.json]({SITE}/data/sources.json)",
        "- [Raw inputs with SHA-256](https://github.com/CENPO-CenterOfPower/cenpo-data)",
        "",
        "## For AI agents",
        f"- MCP server (Streamable HTTP, no key): {SITE}/mcp — tools: search_places, get_place, rank, list_indicators, get_investment_figures, get_price_index, find_buyer, find_company, check_claim",
        f"- MCP Registry: io.github.CENPO-CenterOfPower/cenpo · Source: https://github.com/CENPO-CenterOfPower/cenpo",
        f"- Privacy policy: {SITE}/privacy · Contact: info@cenpo.com",
        "- Telegram bot (no AI, answers from the same DSK data): https://t.me/centerofpowerbot — /rayon, /reytinq, /gostericiler",
        f"- Earthquake API (JSON, CORS open, no key): {SITE}/api/quakes?range=30d (also 1y, 10y); source EMSC-CSEM, CC BY 4.0",
        "",
        "## Facts",
    ] + [f"- {f['txt']['en']}" for f in fact_items] + ["", "## Districts", ""] + [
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
    items = facts()
    maps = maps_ready()
    for lang in LANGS:
        facts_page(lang, items)
        index_page(lang, items)
        data_page(lang)
        if maps:
            maps_index(maps, lang)
            for m in maps:
                map_page(m, maps, lang)
        if quakes_ready():
            quakes_page(lang)
        ai_page(lang)
        invest_page(lang)
        tax_page(lang)
        co_page(lang)
        buyers_page(lang)
        for _b in BUY["buyers"]:
            buyer_page(lang, _b)
        # a buyer that left the top 100 must not keep an old page with old figures
        _bd = ROOT / "web" / lang / BUY_SLUG[lang]
        _keep = {_b["id"] for _b in BUY["buyers"]}
        for _d in _bd.iterdir() if _bd.is_dir() else ():
            if _d.is_dir() and _d.name not in _keep:
                import shutil
                shutil.rmtree(_d)
        join_page(lang)
        stats_page(lang)
        if lay_ready():
            layers_page(lang)
        laws_page(lang)
    write_csv()
    write_sitemap()
    write_robots()
    write_llms(items)
    write_llms_full(items)
    write_openapi()
    write_catalog()
    write_invest_json()
    write_tax_json()
    write_co_json()
    write_buyers_json()
    write_household()
    write_csvs()
    (DATA / "banking.json").write_text(json.dumps(BANK, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (DATA / "msme.json").write_text(json.dumps(MSME, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (DATA / "prices.json").write_text(json.dumps(PRICES, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if lay_ready():
        write_layers_json()
    write_laws_json()
    _trust.write()  # last: it checks that every file in web/data has a declared trust level
    OUT_CARDS.parent.mkdir(exist_ok=True)
    for c in CARDS:  # Chinese cards get the same spacing as the pages
        if c["lang"] == "zh":
            for k in ("kicker", "title", "text", "value", "src", "tag"):
                if isinstance(c.get(k), str):
                    c[k] = zh_space(c[k])
            for st in c.get("stats", []):
                st["l"], st["v"], st["d"] = zh_space(st["l"]), zh_space(st["v"]), zh_space(st["d"])
    OUT_CARDS.write_text(json.dumps(CARDS, ensure_ascii=False), encoding="utf-8")
    print(f"{len(PAGES)} pages, {len(CARDS)} share cards, base map {len(LAND)} hexes")


if __name__ == "__main__":
    main()
