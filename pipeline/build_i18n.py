"""The map app in English, Turkish, Chinese and Russian: interface strings and data texts.

Writes
  web/js/i18n/<lang>.js      interface strings (pipeline/i18n_ui.py), keyed by the Azerbaijani text
  web/data/i18n/<lang>.json  place names, lens and source descriptions, notes, terrain tables, page paths

The data texts are rebuilt from web/data/*.json with the same numbers as the Azerbaijani ones (build_rest.py writes
those); the script rebuilds the Azerbaijani lens texts too and stops if they differ, so a change in build_rest.py cannot
leave the translations saying something else. Source descriptions are translated by hand: if an Azerbaijani one
changes, the script names it.

    python3 -I pipeline/build_i18n.py web       (after build_rest.py and build_pages.py)

Place names follow build_pages.py: official Azerbaijani names in AZ and TR, the official English romanisation in EN
and ZH, 巴库 for Bakı in ZH, the official Azerbaijani-Russian usage in RU (Шекинский район, Ханкенди).

Hand-written tables below hold one text per language in LANGS order: (en, tr, zh, ru).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pages as P  # noqa: E402  (names, paths, number formats; reads the same web/data)
import i18n_keys  # noqa: E402
from i18n_ui import RU, UI  # noqa: E402

WEB = P.WEB
DATA = P.DATA
LANGS = ("en", "tr", "zh", "ru")
LENSES = json.loads((DATA / "lenses.json").read_text(encoding="utf-8"))
SRC = json.loads((DATA / "sources.json").read_text(encoding="utf-8"))
SRC = SRC["sources"] if isinstance(SRC, dict) else SRC
WORLD = P.WORLD
NAT = P.NAT
EY = P.EY
DSK_DATE = P.DSK_DATE
BY_NAME = {u["name"]: u for u in P.UNITS}


def fmt_int_az(v):  # build_rest.py's fmt_int: "4 589"
    return f"{v:,}".replace(",", " ")


def n(v, lang):
    return fmt_int_az(v) if lang == "az" else P.num(v, lang)


def names(codes, lang):
    sep = {"az": ", ", "en": ", ", "tr": ", ", "zh": "、", "ru": ", "}[lang]
    return sep.join(P.uname(P.BY_CODE[c], lang) for c in codes)


def date(d, lang):
    return P.date_l(d, lang)


# ---------------------------------------------------------------------------------------------------------------------
# lenses: the Azerbaijani texts of build_rest.py, rebuilt from the data, and their translations

PC_EXCLUDED = [u["code"] for u in P.UNITS if (u.get("econ") or {}).get("pc") is False]
_order = ["AZ-XA", "AZ-AGM", "CP-AGD", "AZ-FUZ", "AZ-XCI", "AZ-XVD", "AZ-SUS"]  # build_rest.py's order, then East Zangezur
PC_EXCLUDED = [c for c in _order if c in PC_EXCLUDED] + [c for c in PC_EXCLUDED if c not in _order]

NMR = {
    "az": "Naxçıvan Muxtar Respublikasının 8 şəhər və rayonu üçün DSK yalnız ümumi rəqəm verir: onlar bu rəqəmlə eyni rəngdədir.",
    "en": "For the 8 cities and districts of the Nakhchivan Autonomous Republic DSK gives only the total: they share its colour.",
    "tr": "Naxçıvan Özerk Cumhuriyeti'nin 8 şehir ve rayonu için DSK yalnızca toplam rakamı verir: hepsi bu rakamın rengindedir.",
    "zh": "纳希切万自治共和国的8个城市和区，DSK 只公布总数：它们都以该数值的颜色显示。",
    "ru": "По 8 городам и районам Нахчыванской Автономной Республики DSK приводит только общий итог: они окрашены по нему.",
}


def pc_note(lang):
    k, nm = len(PC_EXCLUDED), names(PC_EXCLUDED, lang)
    return {
        "az": f" Qarabağ və Şərqi Zəngəzurun {k} vahidində ({nm}) adambaşına rəqəm hesablanmır: DSK-nın əhali rəqəmi orada rayona "
              "aid edilən əhalidir və faktiki yaşayanların sayından çox fərqlənə bilər.",
        "en": f" In the {k} units of Karabakh and East Zangezur ({nm}) no per-person figure is computed: DSK's population there is "
              "the one attributed to the district and may be far from the number of residents.",
        "tr": f" Qarabağ ve Şərqi Zəngəzur'un {k} biriminde ({nm}) kişi başına rakam hesaplanmaz: DSK'nın oradaki nüfus rakamı "
              "rayona atfedilen nüfustur ve fiilen yaşayanların sayısından çok farklı olabilir.",
        "zh": f"在 Karabakh 和 East Zangezur 的{k}个单位（{nm}），不计算人均数字：DSK 在那里的人口数是归属于该区的人口，"
              "可能与实际居民人数相差很大。",
        "ru": f" В {k} {P.ru_plural(k, ('единице', 'единицах', 'единицах'))} Карабаха и Восточного Зангезура ({nm}) показатель "
              "на душу населения не рассчитывается: численность населения по DSK там — это население, отнесённое к району, "
              "и она может сильно отличаться от числа фактически проживающих.",
    }[lang]


def above(key, hi):
    """Units over the top of the colour range, highest first (build_rest.py's order: units.json, by value)."""
    vals = [(u["code"], (u.get("econ") or {}).get(key)) for u in P.UNITS]
    return [c for c, v in sorted(vals, key=lambda kv: -(kv[1] or 0)) if v is not None and v > hi]


def lens_texts(lens, lang):
    lid, (lo, hi) = lens["id"], lens["domain"]
    d = date(DSK_DATE, lang)
    ne = NAT.get("econ") or {}
    if lid == "density":
        return {
            "az": dict(name="Əhali sıxlığı", unit="nəfər/km²",
                       description=f"Hər şəhər və rayon üzrə 1 km²-ə düşən əhali, {d} vəziyyətinə. Rəqəm DSK-nındır (əhali ÷ ərazi); bir inzibati vahidin bütün altıbucaqlıları eyni rəngdədir. Rənglər altıbucaqlıların 2–98 faizil aralığını əhatə edir, kənar qiymətlər son rənglə çəkilir.",
                       note="Qarabağ və Şərqi Zəngəzurda rəqəm rayona aid edilən əhalidir."),
            "en": dict(name="Population density", unit="people/km²",
                       description=f"People per km² in each city and district on {d}. The figure is DSK's (population ÷ area); all hexagons of an administrative unit share its colour. The colours span the 2nd–98th percentile of hexagons; values beyond are drawn in the end colours.",
                       note="In Karabakh and East Zangezur the figure is the population attributed to the district."),
            "tr": dict(name="Nüfus yoğunluğu", unit="kişi/km²",
                       description=f"Her şehir ve rayonda kilometrekare başına düşen nüfus, {d} itibarıyla. Rakam DSK'nındır (nüfus ÷ yüzölçümü); bir idari birimin tüm altıgenleri aynı renktedir. Renkler altıgenlerin %2–98 yüzdelik aralığını kapsar; dışında kalan değerler uç renklerle çizilir.",
                       note="Qarabağ ve Şərqi Zəngəzur'da rakam, rayona atfedilen nüfustur."),
            "zh": dict(name="人口密度", unit="人/km²",
                       description=f"截至{d}，各城市和区每平方公里的人口。数字来自 DSK（人口 ÷ 面积）；同一行政单位的所有六边形颜色相同。颜色覆盖六边形数值的第2至98百分位，超出范围的值以两端的颜色绘制。",
                       note="在 Karabakh 和 East Zangezur，数字为归属于该区的人口。"),
            "ru": dict(name="Плотность населения", unit="чел./км²",
                       description=f"Число жителей на 1 км² в каждом городе и районе (на {d}). Показатель DSK (население ÷ площадь); все шестиугольники одной административной единицы окрашены одинаково. Цвета охватывают диапазон от 2-го до 98-го процентиля шестиугольников; значения за его пределами рисуются крайними цветами.",
                       note="В Карабахе и Восточном Зангезуре показатель — это население, отнесённое к району."),
        }[lang]
    if lid == "change":
        return {
            "az": dict(name="Əhali dəyişikliyi", unit="%, 2019 → 2026",
                       description=f"2019-cu il siyahıyaalması ilə {d} arasında əhalinin dəyişməsi, faizlə. Hər iki rəqəm DSK-nındır. Şkala −10% ilə +10% arasıdır; ortadakı boz rəng dəyişikliyin olmamasıdır.",
                       note="Ağdam, Ağdərə, Kəlbəcər və Tərtər birlikdə hesablanır: 2019-cu il rəqəmləri 2023-cü il sərhəd dəyişikliyindən əvvəlkidir. Qarabağ və Şərqi Zəngəzurda rəqəmlər rayona aid edilən əhalidir."),
            "en": dict(name="Population change", unit="%, 2019 → 2026",
                       description=f"Change in population between the 2019 census and {d}, in percent. Both figures are DSK's. The scale runs from −10% to +10%; the grey in the middle means no change.",
                       note="Aghdam, Aghdara, Kalbajar and Tartar are computed together: the 2019 figures predate the 2023 boundary change. In Karabakh and East Zangezur the figures are the population attributed to the district."),
            "tr": dict(name="Nüfus değişimi", unit="%, 2019 → 2026",
                       description=f"2019 nüfus sayımı ile {d} arasındaki nüfus değişimi, yüzde olarak. İki rakam da DSK'nındır. Ölçek −%10 ile +%10 arasındadır; ortadaki gri, değişim olmadığını gösterir.",
                       note="Ağdam, Ağdərə, Kəlbəcər ve Tərtər birlikte hesaplanır: 2019 rakamları 2023 sınır değişikliğinden öncesine aittir. Qarabağ ve Şərqi Zəngəzur'da rakamlar rayona atfedilen nüfustur."),
            "zh": dict(name="人口变化", unit="%, 2019 → 2026",
                       description=f"2019年人口普查至{d}之间的人口变化（百分比）。两个数字均来自 DSK。色标范围为−10%至+10%；中间的灰色表示没有变化。",
                       note="Aghdam、Aghdara、Kalbajar 和 Tartar 合并计算：2019年的数字早于2023年的边界调整。在 Karabakh 和 East Zangezur，数字为归属于该区的人口。"),
            "ru": dict(name="Изменение численности населения", unit="%, 2019 → 2026",
                       description=f"Изменение численности населения между переписью 2019\u00a0г. и {d}, в процентах. Оба показателя — DSK. Шкала — от −10% до +10%; серый цвет в середине означает, что изменений нет.",
                       note="Агдам, Агдере, Кельбаджар и Тертер рассчитываются вместе: данные 2019\u00a0г. относятся ко времени до изменения границ в 2023\u00a0г. В Карабахе и Восточном Зангезуре показатели — это население, отнесённое к району."),
        }[lang]
    if lid == "wage":
        nat = n(round(ne["wage"]), lang)
        ab = names(above("wage", hi), lang)
        rng = f"{n(int(lo), lang)}–{n(int(hi), lang)} ₼"
        return {
            "az": dict(name="Orta aylıq əmək haqqı", unit=f"₼, {EY}",
                       description=f"Muzdla işləyənlərin orta aylıq nominal əmək haqqı, {EY}, manatla. Rəqəm DSK-nındır (açıq data, cədvəl DT_AB_080); ölkə üzrə {nat} ₼. Bir inzibati vahidin bütün altıbucaqlıları eyni rəngdədir. Rənglər şəhər və rayonların 5–95 faizil aralığını ({rng}) əhatə edir; daha yüksək olanlar ({ab}) son rənglə çəkilir.",
                       note=NMR["az"] + " Xankəndi və Ağdərə üçün rəqəmlər 2024-cü ildən başlayır."),
            "en": dict(name="Average monthly wage", unit=f"₼, {EY}",
                       description=f"Average monthly nominal wage of employees, {EY}, in manat. The figure is DSK's (open data, table DT_AB_080); national: {nat} ₼. All hexagons of an administrative unit share its colour. The colours span the 5th–95th percentile of cities and districts ({rng}); higher ones ({ab}) are drawn in the end colour.",
                       note=NMR["en"] + " For Khankandi and Aghdara the figures start in 2024."),
            "tr": dict(name="Ortalama aylık ücret", unit=f"₼, {EY}",
                       description=f"Ücretli çalışanların ortalama aylık nominal ücreti, {EY}, manat olarak. Rakam DSK'nındır (açık veri, tablo DT_AB_080); ülke geneli {nat} ₼. Bir idari birimin tüm altıgenleri aynı renktedir. Renkler şehir ve rayonların %5–95 yüzdelik aralığını ({rng}) kapsar; daha yüksek olanlar ({ab}) uç renkle çizilir.",
                       note=NMR["tr"] + " Xankəndi ve Ağdərə için rakamlar 2024'ten başlar."),
            "zh": dict(name="月均工资", unit=f"₼, {EY}年",
                       description=f"受雇人员的月均名义工资，{EY}年，单位为马纳特。数字来自 DSK（开放数据，表 DT_AB_080）；全国为{nat} ₼。同一行政单位的所有六边形颜色相同。颜色覆盖各城市和区的第5至95百分位（{rng}）；更高的（{ab}）以最末端的颜色绘制。",
                       note=NMR["zh"] + "Khankandi 和 Aghdara 的数字从2024年开始。"),
            "ru": dict(name="Средняя месячная зарплата", unit=f"₼, {EY}",
                       description=f"Средняя месячная номинальная заработная плата наёмных работников, {EY}\u00a0г., в манатах. Показатель DSK (открытые данные, таблица DT_AB_080); по стране — {nat} ₼. Все шестиугольники одной административной единицы окрашены одинаково. Цвета охватывают диапазон от 5-го до 95-го процентиля городов и районов ({rng}); более высокие значения ({ab}) рисуются крайним цветом.",
                       note=NMR["ru"] + " Данные по Ханкенди и Агдере начинаются с 2024\u00a0г."),
        }[lang]
    if lid == "unemployment":
        nu = ne["unemployment"]
        nat = {"az": f"{nu:.1f}".replace(".", ",") + "%", "en": f"{nu:.1f}%", "tr": "%" + f"{nu:.1f}".replace(".", ","), "zh": f"{nu:.1f}%",
               "ru": f"{nu:.1f}".replace(".", ",") + "%"}[lang]
        return {
            "az": dict(name="İşsizlik səviyyəsi", unit=f"%, {EY}",
                       description=f"İşçi qüvvəsində işsizlərin payı, {EY}, faizlə. Rəqəm DSK-nındır (açıq data, cədvəl DT_AB_076). Ortadakı boz rəng ölkə üzrə səviyyədir ({nat}): mavi rənglər ondan aşağı, narıncı rənglər yuxarıdır. Şkala ±3 faiz bəndidir.",
                       note=NMR["az"] + " Xankəndi və Ağdərə üçün DSK işsizlik rəqəmi vermir."),
            "en": dict(name="Unemployment rate", unit=f"%, {EY}",
                       description=f"Share of the unemployed in the labour force, {EY}, in percent. The figure is DSK's (open data, table DT_AB_076). The grey in the middle is the national level ({nat}): blue below it, orange above. The scale spans ±3 percentage points.",
                       note=NMR["en"] + " DSK gives no unemployment figure for Khankandi and Aghdara."),
            "tr": dict(name="İşsizlik oranı", unit=f"%, {EY}",
                       description=f"İşsizlerin işgücü içindeki payı, {EY}, yüzde olarak. Rakam DSK'nındır (açık veri, tablo DT_AB_076). Ortadaki gri ülke genelindeki düzeydir ({nat}): maviler bunun altında, turuncular üstündedir. Ölçek ±3 yüzde puandır.",
                       note=NMR["tr"] + " DSK, Xankəndi ve Ağdərə için işsizlik rakamı vermez."),
            "zh": dict(name="失业率", unit=f"%, {EY}年",
                       description=f"失业人员占劳动力的比例，{EY}年，百分比。数字来自 DSK（开放数据，表 DT_AB_076）。中间的灰色为全国水平（{nat}）：蓝色低于全国，橙色高于全国。色标范围为±3个百分点。",
                       note=NMR["zh"] + "DSK 未公布 Khankandi 和 Aghdara 的失业率。"),
            "ru": dict(name="Уровень безработицы", unit=f"%, {EY}",
                       description=f"Доля безработных в рабочей силе, {EY}\u00a0г., в процентах. Показатель DSK (открытые данные, таблица DT_AB_076). Серый цвет в середине — уровень по стране ({nat}): синие цвета ниже него, оранжевые — выше. Шкала — ±3 процентных пункта.",
                       note=NMR["ru"] + " По Ханкенди и Агдере DSK не приводит уровень безработицы."),
        }[lang]
    if lid in ("income", "trade", "investment"):
        nat_v = ne.get(lid + "_pc")
        over = above(lid + "_pc", hi)
        rng = f"{n(round(lo), lang)}–{n(round(hi), lang)} ₼"
        per12 = lid == "income"
        T = {
            "income": {"az": ("Adambaşına gəlir", "ayda", "Əhalinin gəlirləri adambaşına, ayda", "DSK-nın gəlirlər cəmi (açıq data, cədvəl DT_BA_362)", ""),
                       "en": ("Income per person", "a month", "Population income per person, a month", "DSK's income total (open data, table DT_BA_362)", ""),
                       "tr": ("Kişi başına gelir", "aylık", "Nüfusun gelirleri kişi başına, aylık", "DSK'nın gelir toplamı (açık veri, tablo DT_BA_362)", ""),
                       "zh": ("人均收入", "每月", "居民人均收入（每月）", "DSK 的收入总额（开放数据，表 DT_BA_362）", ""),
                       "ru": ("Доход на душу населения", "в месяц", "Доходы населения в расчёте на одного человека, в месяц",
                              "итог доходов по DSK (открытые данные, таблица DT_BA_362)", "")},
            "trade": {"az": ("Adambaşına pərakəndə ticarət", "ildə", "Pərakəndə ticarət dövriyyəsi adambaşına", "DSK-nın dövriyyə cəmi (açıq data, cədvəl DT_BG_025)", ""),
                      "en": ("Retail trade per person", "a year", "Retail trade turnover per person", "DSK's turnover total (open data, table DT_BG_025)", ""),
                      "tr": ("Kişi başına perakende ticaret", "yıllık", "Perakende ticaret hacmi kişi başına", "DSK'nın ticaret hacmi toplamı (açık veri, tablo DT_BG_025)", ""),
                      "zh": ("人均零售额", "每年", "人均零售贸易额", "DSK 的零售贸易总额（开放数据，表 DT_BG_025）", ""),
                      "ru": ("Розничная торговля на душу населения", "в год", "Оборот розничной торговли на душу населения",
                             "итог оборота по DSK (открытые данные, таблица DT_BG_025)", "")},
            "investment": {"az": ("Adambaşına investisiya", "ildə", "Əsas kapitala yönəldilmiş investisiyalar adambaşına",
                                  "DSK-nın investisiya cəmi (açıq data, hər ərazi üçün ayrıca cədvəl, DT_BE_039–118)",
                                  " Bir böyük layihə kiçik rayonun rəqəmini bir neçə dəfə artırır, ona görə rəqəm ildən-ilə kəskin dəyişir; şkala loqarifmikdir."),
                           "en": ("Investment per person", "a year", "Fixed-capital investment per person",
                                  "DSK's investment total (open data, a separate table for each area, DT_BE_039–118)",
                                  " One large project can multiply a small district's figure, so it swings sharply from year to year; the scale is logarithmic."),
                           "tr": ("Kişi başına yatırım", "yıllık", "Sabit sermayeye yapılan yatırımlar kişi başına",
                                  "DSK'nın yatırım toplamı (açık veri, her bölge için ayrı tablo, DT_BE_039–118)",
                                  " Tek bir büyük proje küçük bir rayonun rakamını birkaç kat artırabilir, bu yüzden rakam yıldan yıla sert değişir; ölçek logaritmiktir."),
                           "zh": ("人均投资", "每年", "人均固定资产投资",
                                  "DSK 的投资总额（开放数据，每个地区一张表，DT_BE_039–118）",
                                  "一个大型项目就能让小区的数字成倍增长，因此数字逐年大幅波动；色标为对数刻度。"),
                           "ru": ("Инвестиции на душу населения", "в год", "Инвестиции в основной капитал на душу населения",
                                  "итог инвестиций по DSK (открытые данные, отдельная таблица по каждой территории, DT_BE_039–118)",
                                  " Один крупный проект может в несколько раз увеличить показатель небольшого района, поэтому он резко меняется от года к году; шкала логарифмическая.")},
        }[lid][lang]
        name, per, head, method, extra = T
        ov = names(over, lang)
        if lang == "az":
            desc = (f"{head}, {EY}, manatla. CenPo hesablamasıdır: {method} ÷ DSK-nın əhalisi ({d})" + (" ÷ 12" if per12 else "")
                    + "; DSK-nın açıq datasında şəhər və rayonlar üzrə adambaşına rəqəm yoxdur."
                    + (f" Ölkə üzrə {n(round(nat_v), lang)} ₼." if nat_v else "") + extra
                    + f" Rənglər şəhər və rayonların 5–95 faizil aralığını ({rng}) əhatə edir"
                    + (f"; daha yüksək olanlar ({ov}) son rənglə çəkilir." if over else "."))
            unit = f"₼ {per}, {EY}"
        elif lang == "en":
            desc = (f"{head}, {EY}, in manat. A CenPo calculation: {method} ÷ DSK's population ({d})" + (" ÷ 12" if per12 else "")
                    + "; DSK's open data has no per-person figures by city and district."
                    + (f" National: {n(round(nat_v), lang)} ₼." if nat_v else "") + extra
                    + f" The colours span the 5th–95th percentile of cities and districts ({rng})"
                    + (f"; higher ones ({ov}) are drawn in the end colour." if over else "."))
            unit = f"₼ {per}, {EY}"
        elif lang == "tr":
            desc = (f"{head}, {EY}, manat olarak. CenPo hesaplamasıdır: {method} ÷ DSK'nın nüfusu ({d})" + (" ÷ 12" if per12 else "")
                    + "; DSK'nın açık verisinde şehir ve rayon bazında kişi başına rakam yoktur."
                    + (f" Ülke geneli {n(round(nat_v), lang)} ₼." if nat_v else "") + extra
                    + f" Renkler şehir ve rayonların %5–95 yüzdelik aralığını ({rng}) kapsar"
                    + (f"; daha yüksek olanlar ({ov}) uç renkle çizilir." if over else "."))
            unit = f"₼ {per}, {EY}"
        elif lang == "ru":
            desc = (f"{head}, {EY}\u00a0г., в манатах. Расчёт CenPo: {method} ÷ население по DSK (на {d})" + (" ÷ 12" if per12 else "")
                    + "; в открытых данных DSK нет показателей на душу населения по городам и районам."
                    + (f" По стране — {n(round(nat_v), lang)} ₼." if nat_v else "") + extra
                    + f" Цвета охватывают диапазон от 5-го до 95-го процентиля городов и районов ({rng})"
                    + (f"; более высокие значения ({ov}) рисуются крайним цветом." if over else "."))
            unit = f"₼ {per}, {EY}"
        else:
            desc = (f"{head}，{EY}年，单位为马纳特。CenPo 的计算：{method} ÷ DSK 的人口（{d}）" + (" ÷ 12" if per12 else "")
                    + "；DSK 开放数据中没有按城市和区划分的人均数字。"
                    + (f"全国为{n(round(nat_v), lang)} ₼。" if nat_v else "") + extra
                    + f"颜色覆盖各城市和区的第5至95百分位（{rng}）"
                    + (f"；更高的（{ov}）以最末端的颜色绘制。" if over else "。"))
            unit = f"₼/{per[1:] if per.startswith('每') else per}, {EY}年"
        return dict(name=name, unit=unit, description=desc, note=NMR[lang] + pc_note(lang))
    if lid in ("industry", "firms", "pupils", "libraries", "bookfund", "clubs"):
        Yr = lens.get("year", EY)
        dec = 1 if lid in ("firms", "libraries", "bookfund", "clubs") else 0
        nat_v = ne.get(lid + "_pc")

        def f(x):
            if lang == "az":
                return f"{x:.{dec}f}".replace(".", ",") if dec else fmt_int_az(round(x))
            return P.num(x, lang, dec) if dec else n(round(x), lang)

        sym = " ₼" if lid == "industry" else ""
        rng = f"{f(lo)}–{f(hi)}{sym}"
        ov = names(above(lid + "_pc", hi), lang)
        over = bool(ov)
        # name, unit, head, method, extra, noun
        T = {
            "industry": {
                "az": ("Adambaşına sənaye məhsulu", f"₼ ildə, {Yr}", "Sənaye məhsulunun (işlərin, xidmətlərin) həcmi adambaşına",
                       "DSK-nın sənaye məhsulu cəmi (açıq data, cədvəl DT_BC_019)",
                       " Hasilat sənayesi (neft və qaz) rəqəmi kəskin artırır, ona görə şkala loqarifmikdir.", "manatla"),
                "en": ("Industrial output per person", f"₼ a year, {Yr}", "Industrial output (works and services) per person",
                       "DSK's industrial output total (open data, table DT_BC_019)",
                       " Extractive industry (oil and gas) multiplies the figure, so the scale is logarithmic.", "in manat"),
                "tr": ("Kişi başına sanayi üretimi", f"₼ yıllık, {Yr}", "Sanayi üretiminin (iş ve hizmetler) hacmi kişi başına",
                       "DSK'nın sanayi üretimi toplamı (açık veri, tablo DT_BC_019)",
                       " Çıkarma sanayisi (petrol ve gaz) rakamı sert biçimde artırır, bu yüzden ölçek logaritmiktir.", "manat olarak"),
                "zh": ("人均工业产值", f"₼/年, {Yr}年", "人均工业产值（含工作和服务）",
                       "DSK 的工业产值总额（开放数据，表 DT_BC_019）",
                       "采掘业（石油和天然气）会大幅拉高数字，因此色标为对数刻度。", "单位为马纳特"),
                "ru": ("Промышленная продукция на душу населения", f"₼ в год, {Yr}",
                       "Объём промышленной продукции (работ и услуг) на душу населения",
                       "итог промышленной продукции по DSK (открытые данные, таблица DT_BC_019)",
                       " Добывающая промышленность (нефть и газ) резко увеличивает показатель, поэтому шкала логарифмическая.", "в манатах"),
            },
            "firms": {
                "az": ("Sənaye müəssisələri", f"10 000 nəfərə, {Yr}", "Fəaliyyət göstərən sənaye müəssisələrinin sayı 10 000 nəfərə",
                       "DSK-nın müəssisə sayı (açıq data, cədvəl DT_BC_018)", "", "vahidlə"),
                "en": ("Industrial enterprises", f"per 10,000 people, {Yr}", "Operating industrial enterprises per 10,000 people",
                       "DSK's enterprise count (open data, table DT_BC_018)", "", "in units"),
                "tr": ("Sanayi işletmeleri", f"10.000 kişiye, {Yr}", "Faaliyet gösteren sanayi işletmelerinin sayısı 10.000 kişiye",
                       "DSK'nın işletme sayısı (açık veri, tablo DT_BC_018)", "", "adet olarak"),
                "zh": ("工业企业", f"每万人, {Yr}年", "每万人拥有的在营工业企业数",
                       "DSK 的企业数量（开放数据，表 DT_BC_018）", "", "单位为家"),
                "ru": ("Промышленные предприятия", f"на 10 000 чел., {Yr}", "Число действующих промышленных предприятий на 10 000 человек",
                       "число предприятий по DSK (открытые данные, таблица DT_BC_018)", "", "в единицах"),
            },
            "pupils": {
                "az": ("Şagirdlər, 1000 nəfərə", f"nəfər 1000 nəfərə, {Yr}", "Ümumi təhsil müəssisələrində təhsilalanlar 1000 nəfərə",
                       "DSK-nın təhsilalanların sayı (açıq data, cədvəl DT_AC_127, T002; tədris ilinin əvvəlinə)", "", "nəfərlə"),
                "en": ("Pupils per 1,000 people", f"people per 1,000, {Yr}", "Pupils in general education per 1,000 people",
                       "DSK's pupil count (open data, table DT_AC_127, T002; at the start of the school year)", "", "in people"),
                "tr": ("Öğrenciler, 1000 kişiye", f"kişi 1000 kişiye, {Yr}", "Genel eğitim kurumlarındaki öğrenciler 1000 kişiye",
                       "DSK'nın öğrenci sayısı (açık veri, tablo DT_AC_127, T002; öğretim yılı başında)", "", "kişi olarak"),
                "zh": ("每千人学生数", f"人/千人, {Yr}年", "每千人中普通教育机构的在校学生数",
                       "DSK 的在校学生人数（开放数据，表 DT_AC_127，T002；学年初）", "", "单位为人"),
                "ru": ("Школьники на 1000 жителей", f"чел. на 1000, {Yr}", "Учащиеся общеобразовательных учреждений на 1000 жителей",
                       "число учащихся по DSK (открытые данные, таблица DT_AC_127, T002; на начало учебного года)", "", "в людях"),
            },
            "libraries": {
                "az": ("Kütləvi kitabxanalar, 10 000 nəfərə", f"10 000 nəfərə, {Yr}", "Kütləvi kitabxanaların sayı 10 000 nəfərə",
                       "DSK-nın kitabxana sayı (açıq data, cədvəl DT_AE_045)", "", "vahidlə"),
                "en": ("Public libraries per 10,000 people", f"per 10,000 people, {Yr}", "Public libraries per 10,000 people",
                       "DSK's library count (open data, table DT_AE_045)", "", "in units"),
                "tr": ("Halk kütüphaneleri, 10.000 kişiye", f"10.000 kişiye, {Yr}", "Halk kütüphanelerinin sayısı 10.000 kişiye",
                       "DSK'nın kütüphane sayısı (açık veri, tablo DT_AE_045)", "", "adet olarak"),
                "zh": ("每万人公共图书馆数", f"每万人, {Yr}年", "每万人拥有的公共图书馆数",
                       "DSK 的图书馆数量（开放数据，表 DT_AE_045）", "", "单位为家"),
                "ru": ("Массовые библиотеки на 10 000 жителей", f"на 10 000 чел., {Yr}", "Число массовых библиотек на 10 000 человек",
                       "число библиотек по DSK (открытые данные, таблица DT_AE_045)", "", "в единицах"),
            },
            "bookfund": {
                "az": ("Kitabxana fondu, adambaşına", f"nüsxə adambaşına, {Yr}", "Kütləvi kitabxanaların fondu adambaşına",
                       "DSK-nın kitabxana fondu, min nüsxə (açıq data, cədvəl DT_AE_045, T002)", "", "nüsxə ilə"),
                "en": ("Library holdings per person", f"copies per person, {Yr}", "Public library holdings per person",
                       "DSK's library holdings in thousand copies (open data, table DT_AE_045, T002)", "", "in copies"),
                "tr": ("Kütüphane koleksiyonu, kişi başına", f"nüsha kişi başına, {Yr}", "Halk kütüphanelerinin koleksiyonu kişi başına",
                       "DSK'nın kütüphane koleksiyonu, bin nüsha (açık veri, tablo DT_AE_045, T002)", "", "nüsha olarak"),
                "zh": ("人均图书馆藏量", f"册/人, {Yr}年", "公共图书馆人均藏量",
                       "DSK 的图书馆藏量，单位为千册（开放数据，表 DT_AE_045，T002）", "", "单位为册"),
                "ru": ("Библиотечный фонд на душу населения", f"экз. на человека, {Yr}", "Фонд массовых библиотек на душу населения",
                       "фонд библиотек по DSK, тыс. экз. (открытые данные, таблица DT_AE_045, T002)", "", "в экземплярах"),
            },
            "clubs": {
                "az": ("Klub müəssisələri, 10 000 nəfərə", f"10 000 nəfərə, {Yr}", "Klub müəssisələrinin sayı 10 000 nəfərə",
                       "DSK-nın klub müəssisələrinin sayı (açıq data, cədvəl DT_AE_046, T002)", "", "vahidlə"),
                "en": ("Club institutions per 10,000 people", f"per 10,000 people, {Yr}", "Club institutions (houses of culture and clubs) per 10,000 people",
                       "DSK's count of club institutions (open data, table DT_AE_046, T002)", "", "in units"),
                "tr": ("Kulüp kurumları, 10.000 kişiye", f"10.000 kişiye, {Yr}", "Kulüp kurumlarının sayısı 10.000 kişiye",
                       "DSK'nın kulüp kurumları sayısı (açık veri, tablo DT_AE_046, T002)", "", "adet olarak"),
                "zh": ("每万人文化俱乐部数", f"每万人, {Yr}年", "每万人拥有的文化俱乐部机构数",
                       "DSK 的俱乐部机构数量（开放数据，表 DT_AE_046，T002）", "", "单位为家"),
                "ru": ("Клубные учреждения на 10 000 жителей", f"на 10 000 чел., {Yr}", "Число клубных учреждений на 10 000 человек",
                       "число клубных учреждений по DSK (открытые данные, таблица DT_AE_046, T002)", "", "в единицах"),
            },
        }[lid][lang]
        name, unit, head, method, extra, noun = T
        if lang == "az":
            desc = (f"{head}, {Yr}, {noun}. CenPo hesablamasıdır: {method} ÷ DSK-nın əhalisi ({d}); DSK-nın açıq datasında şəhər və "
                    "rayonlar üzrə adambaşına rəqəm yoxdur."
                    + (f" Ölkə üzrə {f(nat_v)}{sym}." if nat_v else "") + extra
                    + f" Rənglər şəhər və rayonların 5–95 faizil aralığını ({rng}) əhatə edir"
                    + (f"; daha yüksək olanlar ({ov}) son rənglə çəkilir." if over else "."))
        elif lang == "en":
            desc = (f"{head}, {Yr}, {noun}. A CenPo calculation: {method} ÷ DSK's population ({d}); DSK's open data has no "
                    "per-person figures by city and district."
                    + (f" National: {f(nat_v)}{sym}." if nat_v else "") + extra
                    + f" The colours span the 5th–95th percentile of cities and districts ({rng})"
                    + (f"; higher ones ({ov}) are drawn in the end colour." if over else "."))
        elif lang == "tr":
            desc = (f"{head}, {Yr}, {noun}. CenPo hesaplamasıdır: {method} ÷ DSK'nın nüfusu ({d}); DSK'nın açık verisinde şehir ve "
                    "rayon bazında kişi başına rakam yoktur."
                    + (f" Ülke geneli {f(nat_v)}{sym}." if nat_v else "") + extra
                    + f" Renkler şehir ve rayonların %5–95 yüzdelik aralığını ({rng}) kapsar"
                    + (f"; daha yüksek olanlar ({ov}) uç renkle çizilir." if over else "."))
        elif lang == "ru":
            desc = (f"{head}, {Yr}\u00a0г., {noun}. Расчёт CenPo: {method} ÷ население по DSK (на {d}); в открытых данных DSK нет "
                    "показателей на душу населения по городам и районам."
                    + (f" По стране — {f(nat_v)}{sym}." if nat_v else "") + extra
                    + f" Цвета охватывают диапазон от 5-го до 95-го процентиля городов и районов ({rng})"
                    + (f"; более высокие значения ({ov}) рисуются крайним цветом." if over else "."))
        else:
            desc = (f"{head}，{Yr}年，{noun}。CenPo 的计算：{method} ÷ DSK 的人口（{d}）；DSK 开放数据中没有按城市和区划分的人均数字。"
                    + (f"全国为{f(nat_v)}{sym}。" if nat_v else "") + extra
                    + f"颜色覆盖各城市和区的第5至95百分位（{rng}）"
                    + (f"；更高的（{ov}）以最末端的颜色绘制。" if over else "。"))
        return dict(name=name, unit=unit, description=desc, note=NMR[lang] + pc_note(lang))
    if lid in ("doctors", "nurses", "beds"):
        HY = lens["year"]
        nat_h = ne.get(lid)
        ov = names(above(lid, hi), lang)
        fh = lambda x: (f"{x:.1f}".replace(".", ",") if lang in ("az", "tr", "ru") else f"{x:.1f}") if x < 10 else n(round(x), lang)  # noqa: E731
        GAPH = {"az": "Qarabağ və Şərqi Zəngəzurda əhali azdır və DSK-nın rəqəmi rayona aid edilən əhaliyə görə hesablanıb, ona görə rəqəm kəskin dəyişə bilər. Xankəndi üçün çarpayı rəqəmi yoxdur, Ağdərə üçün heç bir rəqəm yoxdur.",
                "en": "Karabakh and East Zangezur have few residents and DSK's rate is based on the population attributed to the district, so the figure can swing sharply. There is no bed figure for Khankandi and no figure at all for Aghdara.",
                "tr": "Karabağ ve Doğu Zengezur'da nüfus azdır ve DSK'nın rakamı rayona atfedilen nüfusa göre hesaplanmıştır; bu yüzden rakam sert biçimde dalgalanabilir. Xankəndi için yatak rakamı, Ağdərə için hiçbir rakam yoktur.",
                "zh": "卡拉巴赫和东扎恩格祖尔居民很少，DSK 的数字按归属于该区的人口计算，因此数字可能剧烈波动。Khankandi 没有床位数字，Aghdara 没有任何数字。",
                "ru": "В Карабахе и Восточном Зангезуре мало жителей, а показатель DSK рассчитан по населению, отнесённому к району, поэтому цифра может резко колебаться. По Ханкенди нет цифры по койкам, по Агдере нет никаких цифр."}[lang]
        T = {
            "doctors": {"az": ("Həkimlər, 10 000 nəfərə", f"nəfər 10 000 nəfərə, {HY}", "Həkimlərin sayı"),
                        "en": ("Doctors per 10,000 people", f"people per 10,000, {HY}", "Number of doctors"),
                        "tr": ("Doktorlar, 10.000 kişiye", f"kişi 10.000 kişiye, {HY}", "Doktor sayısı"),
                        "zh": ("每万人医生数", f"人/万人, {HY}年", "医生人数"),
                        "ru": ("Врачи на 10 000 жителей", f"чел. на 10 000, {HY}", "Число врачей")},
            "nurses": {"az": ("Orta tibb işçiləri, 10 000 nəfərə", f"nəfər 10 000 nəfərə, {HY}", "Orta tibb işçilərinin sayı"),
                       "en": ("Nurses and paramedics per 10,000 people", f"people per 10,000, {HY}", "Number of mid-level medical workers"),
                       "tr": ("Orta düzey sağlık çalışanları, 10.000 kişiye", f"kişi 10.000 kişiye, {HY}", "Orta düzey sağlık çalışanı sayısı"),
                       "zh": ("每万人中级医务人员数", f"人/万人, {HY}年", "中级医务人员人数"),
                       "ru": ("Средний медперсонал на 10 000 жителей", f"чел. на 10 000, {HY}", "Число работников среднего медицинского звена")},
            "beds": {"az": ("Xəstəxana çarpayıları, 10 000 nəfərə", f"çarpayı 10 000 nəfərə, {HY}", "Xəstəxana çarpayılarının sayı"),
                     "en": ("Hospital beds per 10,000 people", f"beds per 10,000, {HY}", "Number of hospital beds"),
                     "tr": ("Hastane yatakları, 10.000 kişiye", f"yatak 10.000 kişiye, {HY}", "Hastane yatağı sayısı"),
                     "zh": ("每万人医院床位数", f"张/万人, {HY}年", "医院床位数"),
                     "ru": ("Больничные койки на 10 000 жителей", f"коек на 10 000, {HY}", "Число больничных коек")},
        }[lid][lang]
        nm, unit, what = T
        if lang == "az":
            desc = (f"{what} əhalinin 10 000 nəfərinə, 01.01.{HY} vəziyyətinə. Rəqəm DSK-nındır (açıq data, cədvəl DT_AF_045); CenPo özü hesablamır. "
                    + (f"Ölkə üzrə {fh(nat_h)}. " if nat_h else "")
                    + f"Rənglər şəhər və rayonların 5–95 faizil aralığını ({lo}–{hi}) əhatə edir"
                    + (f"; daha yüksək olanlar ({ov}) son rənglə çəkilir." if ov else "."))
        elif lang == "en":
            desc = (f"{what} per 10,000 residents on 1 January {HY}. The figure is DSK's (open data, table DT_AF_045); CenPo does not calculate it. "
                    + (f"National: {fh(nat_h)}. " if nat_h else "")
                    + f"The colours span the 5th–95th percentile of cities and districts ({lo}–{hi})"
                    + (f"; higher ones ({ov}) are drawn in the end colour." if ov else "."))
        elif lang == "tr":
            desc = (f"{what}, nüfusun 10.000 kişisine, 01.01.{HY} itibarıyla. Rakam DSK'nındır (açık veri, tablo DT_AF_045); CenPo kendisi hesaplamaz. "
                    + (f"Ülke geneli {fh(nat_h)}. " if nat_h else "")
                    + f"Renkler şehir ve rayonların %5–95 yüzdelik aralığını ({lo}–{hi}) kapsar"
                    + (f"; daha yüksek olanlar ({ov}) uç renkle çizilir." if ov else "."))
        elif lang == "ru":
            desc = (f"{what} на 10 000 жителей на 1 января {HY}\u00a0г. Показатель DSK (открытые данные, таблица DT_AF_045); CenPo его не рассчитывает. "
                    + (f"По стране — {fh(nat_h)}. " if nat_h else "")
                    + f"Цвета охватывают диапазон от 5-го до 95-го процентиля городов и районов ({lo}–{hi})"
                    + (f"; более высокие значения ({ov}) рисуются крайним цветом." if ov else "."))
        else:
            desc = (f"{what}，每万名居民，{HY}年1月1日。数字来自 DSK（开放数据，表 DT_AF_045）；CenPo 不自行计算。"
                    + (f"全国为{fh(nat_h)}。" if nat_h else "")
                    + f"颜色覆盖各城市和区的第5至95百分位（{lo}–{hi}）"
                    + (f"；更高的（{ov}）以最末端的颜色绘制。" if ov else "。"))
        return dict(name=nm, unit=unit, description=desc, note=GAPH)
    if lid in ("agri", "cropshare"):
        AY = lens["year"]
        GAP = {"az": "DSK Xankəndi üçün kənd təsərrüfatı rəqəmi vermir; Ağdərə üçün 2023-cü il rəqəmi yoxdur, 2024-cü il rəqəmi var.",
               "en": "DSK gives no agriculture figure for Khankandi; for Aghdara there is no 2023 figure, only 2024.",
               "tr": "DSK Xankəndi için tarım rakamı vermez; Ağdərə için 2023 rakamı yoktur, yalnızca 2024 vardır.",
               "zh": "DSK 未公布 Khankandi 的农业数字；Aghdara 没有2023年的数字，只有2024年。",
               "ru": "По Ханкенди DSK не приводит данные по сельскому хозяйству; по Агдере нет цифры за 2023 год, есть только за 2024-й."}[lang]
        if lid == "agri":
            nat_v = ne.get("agri_pc")
            _ua = [(u.get("econ") or {}).get("agri") for u in P.UNITS]
            ua = round((1 - sum(v for v in _ua if v) / ne["agri"]) * 100, 1)
            uas = {"az": f"{ua:.1f}".replace(".", ","), "en": f"{ua:.1f}", "tr": f"{ua:.1f}".replace(".", ","),
                   "zh": f"{ua:.1f}", "ru": f"{ua:.1f}".replace(".", ",")}[lang]
            rng = f"{n(round(lo), lang)}–{n(round(hi), lang)} ₼"
            ov = names(above("agri_pc", hi), lang)
            T = {
                "az": ("Adambaşına kənd təsərrüfatı məhsulu", f"₼ ildə, {AY}"),
                "en": ("Agricultural output per person", f"₼ a year, {AY}"),
                "tr": ("Kişi başına tarımsal üretim", f"₼ yıllık, {AY}"),
                "zh": ("人均农业产值", f"₼/年, {AY}年"),
                "ru": ("Сельскохозяйственная продукция на душу населения", f"₼ в год, {AY}"),
            }[lang]
            src = {"az": "DSK-nın kənd təsərrüfatı ümumi məhsulu cəmi (faktiki qiymətlərlə; \"Azərbaycanın kənd təsərrüfatı\" məcmuəsi, 2025, cədvəl 2.2)",
                   "en": "DSK's gross agricultural output total (actual prices; yearbook \"The Agriculture of Azerbaijan\", 2025, table 2.2)",
                   "tr": "DSK'nın tarımsal brüt üretim toplamı (cari fiyatlarla; \"Azərbaycanın kənd təsərrüfatı\" yıllığı, 2025, tablo 2.2)",
                   "zh": "DSK 的农业总产值（现价；《阿塞拜疆农业》统计年鉴2025，表2.2）",
                   "ru": "итог валовой продукции сельского хозяйства по DSK (в фактических ценах; сборник «Сельское хозяйство Азербайджана», 2025, таблица 2.2)"}[lang]
            if lang == "az":
                desc = (f"Kənd təsərrüfatının ümumi məhsulu (bitkiçilik və heyvandarlıq) adambaşına, {AY}, manatla. CenPo hesablamasıdır: {src} ÷ DSK-nın əhalisi ({d}); "
                        "DSK-nın açıq datasında şəhər və rayonlar üzrə adambaşına rəqəm yoxdur."
                        + (f" Ölkə üzrə {n(round(nat_v), lang)} ₼." if nat_v else "")
                        + f" Ölkə rəqəminə şəhər və rayonlara aid edilməyən məhsul da daxildir (təxminən {uas} faiz); ona görə şəhər və rayonların cəmi ölkə cəmindən azdır."
                        " Bakı və şəhərlərdə rəqəm kiçikdir, çünki əhali çoxdur, torpaq azdır; şkala loqarifmikdir."
                        + f" Rənglər şəhər və rayonların 5–95 faizil aralığını ({rng}) əhatə edir"
                        + (f"; daha yüksək olanlar ({ov}) son rənglə çəkilir." if ov else "."))
            elif lang == "en":
                desc = (f"Gross agricultural output (crops and livestock) per person, {AY}, in manat. A CenPo calculation: {src} ÷ DSK's population ({d}); "
                        "DSK's open data has no per-person figures by city and district."
                        + (f" National: {n(round(nat_v), lang)} ₼." if nat_v else "")
                        + f" The national figure includes output not attributed to any city or district (about {uas}%), so the cities and districts add up to less than the national total."
                        " The figure is small in Baku and the cities because there are many people and little farmland; the scale is logarithmic."
                        + f" The colours span the 5th–95th percentile of cities and districts ({rng})"
                        + (f"; higher ones ({ov}) are drawn in the end colour." if ov else "."))
            elif lang == "tr":
                desc = (f"Tarımsal brüt üretim (bitkisel ve hayvansal) kişi başına, {AY}, manat olarak. CenPo hesaplamasıdır: {src} ÷ DSK'nın nüfusu ({d}); "
                        "DSK'nın açık verisinde şehir ve rayon bazında kişi başına rakam yoktur."
                        + (f" Ülke geneli {n(round(nat_v), lang)} ₼." if nat_v else "")
                        + f" Ülke rakamına şehir ve rayonlara atfedilmeyen üretim de dahildir (yaklaşık %{uas}); bu yüzden şehir ve rayonların toplamı ülke toplamından azdır."
                        " Bakü ve şehirlerde rakam küçüktür, çünkü nüfus çok, tarım arazisi azdır; ölçek logaritmiktir."
                        + f" Renkler şehir ve rayonların %5–95 yüzdelik aralığını ({rng}) kapsar"
                        + (f"; daha yüksek olanlar ({ov}) uç renkle çizilir." if ov else "."))
            elif lang == "ru":
                desc = (f"Валовая продукция сельского хозяйства (растениеводство и животноводство) на душу населения, {AY}\u00a0г., в манатах. Расчёт CenPo: {src} ÷ население по DSK (на {d}); "
                        "в открытых данных DSK нет показателей на душу населения по городам и районам."
                        + (f" По стране — {n(round(nat_v), lang)} ₼." if nat_v else "")
                        + f" В показатель по стране входит продукция, не отнесённая ни к одному городу или району (около {uas}%), поэтому сумма по городам и районам меньше итога по стране."
                        " В Баку и городах показатель мал, потому что много людей и мало земли; шкала логарифмическая."
                        + f" Цвета охватывают диапазон от 5-го до 95-го процентиля городов и районов ({rng})"
                        + (f"; более высокие значения ({ov}) рисуются крайним цветом." if ov else "."))
            else:
                desc = (f"人均农业总产值（种植业和畜牧业），{AY}年，单位为马纳特。CenPo 的计算：{src} ÷ DSK 的人口（{d}）；DSK 开放数据中没有按城市和区划分的人均数字。"
                        + (f"全国为{n(round(nat_v), lang)} ₼。" if nat_v else "")
                        + f"全国数字包含未归属于任何城市或区的产值（约{uas}%），因此各城市和区之和小于全国总数。巴库和城市的数字较小，因为人口多、农地少；色标为对数刻度。"
                        + f"颜色覆盖各城市和区的第5至95百分位（{rng}）"
                        + (f"；更高的（{ov}）以最末端的颜色绘制。" if ov else "。"))
            return dict(name=T[0], unit=T[1], description=desc, note=GAP + pc_note(lang))
        nat_c = round(ne["crop"] / ne["agri"] * 100, 1)
        nc = {"az": f"{nat_c:.1f}".replace(".", ","), "en": f"{nat_c:.1f}", "tr": f"{nat_c:.1f}".replace(".", ","),
              "zh": f"{nat_c:.1f}", "ru": f"{nat_c:.1f}".replace(".", ",")}[lang]
        T = {
            "az": ("Bitkiçiliyin payı", f"%, {AY}",
                   f"Kənd təsərrüfatının ümumi məhsulunda bitkiçiliyin payı, {AY}, faizlə; qalanı heyvandarlıqdır. CenPo hesablamasıdır: "
                   "DSK-nın bitkiçilik məhsulu ÷ ümumi məhsul (\"Azərbaycanın kənd təsərrüfatı\" məcmuəsi, 2025, cədvəl 2.2); "
                   f"hər iki rəqəm DSK-nındır. Ölkə üzrə {nc}%. Rənglər şəhər və rayonların 5–95 faizil aralığını ({lo}–{hi}%) əhatə edir."),
            "en": ("Crop share of agriculture", f"%, {AY}",
                   f"Crop farming's share of gross agricultural output, {AY}, in percent; the rest is livestock. A CenPo calculation: "
                   "DSK's crop output ÷ total output (yearbook \"The Agriculture of Azerbaijan\", 2025, table 2.2); both figures are DSK's. "
                   f"National: {nc}%. The colours span the 5th–95th percentile of cities and districts ({lo}–{hi}%)."),
            "tr": ("Bitkisel üretimin payı", f"%, {AY}",
                   f"Tarımsal brüt üretimde bitkisel üretimin payı, {AY}, yüzde olarak; kalanı hayvancılıktır. CenPo hesaplamasıdır: "
                   "DSK'nın bitkisel üretimi ÷ toplam üretim (\"Azərbaycanın kənd təsərrüfatı\" yıllığı, 2025, tablo 2.2); "
                   f"her iki rakam da DSK'nındır. Ülke geneli %{nc}. Renkler şehir ve rayonların %5–95 yüzdelik aralığını (%{lo}–{hi}) kapsar."),
            "zh": ("种植业占比", f"%, {AY}年",
                   f"种植业在农业总产值中的占比，{AY}年，百分比；其余为畜牧业。CenPo 的计算：DSK 的种植业产值 ÷ 总产值"
                   "（《阿塞拜疆农业》统计年鉴2025，表2.2）；两个数字均来自 DSK。"
                   f"全国为{nc}%。颜色覆盖各城市和区的第5至95百分位（{lo}–{hi}%）。"),
            "ru": ("Доля растениеводства", f"%, {AY}",
                   f"Доля растениеводства в валовой продукции сельского хозяйства, {AY}\u00a0г., в процентах; остальное — животноводство. Расчёт CenPo: "
                   "продукция растениеводства по DSK ÷ валовая продукция (сборник «Сельское хозяйство Азербайджана», 2025, таблица 2.2); "
                   f"обе цифры — DSK. По стране — {nc}%. Цвета охватывают диапазон от 5-го до 95-го процентиля городов и районов ({lo}–{hi}%)."),
        }[lang]
        return dict(name=T[0], unit=T[1], description=T[2], note=GAP)
    if lid == "elev":
        return {
            "az": dict(name="Hündürlük", unit="m",
                       description="Altıbucaqlının orta hündürlüyü, dəniz səviyyəsindən metrlə. NASA Visible Earth (GEBCO_08, 1′) üzrə hər altıbucaqlıda 81 nöqtə ölçülür; dəniz səviyyəsinə yaxın düzənliklər ETOPO1 (10′) ilə dəqiqləşdirilir. Şkala −28 m ilə 3 000 m arasıdır; daha yüksək altıbucaqlılar son rənglə çəkilir.",
                       note="Təxmini: 1′ (≈1,5–1,9 km) şəbəkə, 8 bitlik mənbə (pillə ≈ 25 m)."),
            "en": dict(name="Elevation", unit="m",
                       description="Mean elevation of the hexagon above sea level, in metres. 81 points are sampled in each hexagon on NASA Visible Earth (GEBCO_08, 1′); lowlands near sea level are refined with ETOPO1 (10′). The scale runs from −28 m to 3,000 m; higher hexagons are drawn in the end colour.",
                       note="Estimate: 1′ (≈1.5–1.9 km) grid, 8-bit source (step ≈ 25 m)."),
            "tr": dict(name="Rakım", unit="m",
                       description="Altıgenin deniz seviyesinden ortalama yüksekliği, metre olarak. NASA Visible Earth (GEBCO_08, 1′) üzerinde her altıgende 81 nokta ölçülür; deniz seviyesine yakın ovalar ETOPO1 (10′) ile iyileştirilir. Ölçek −28 m ile 3.000 m arasındadır; daha yüksek altıgenler uç renkle çizilir.",
                       note="Tahmin: 1′ (≈1,5–1,9 km) ızgara, 8 bitlik kaynak (adım ≈ 25 m)."),
            "zh": dict(name="海拔", unit="m",
                       description="六边形的平均海拔（米）。在 NASA Visible Earth（GEBCO_08，1′）上每个六边形取81个点；接近海平面的低地用 ETOPO1（10′）细化。色标范围为−28米至3,000米；更高的六边形以最末端的颜色绘制。",
                       note="估算：1′（约1.5–1.9公里）网格，8位数据源（步长约25米）。"),
            "ru": dict(name="Высота", unit="м",
                       description="Средняя высота шестиугольника над уровнем моря, в метрах. В каждом шестиугольнике по NASA Visible Earth (GEBCO_08, 1′) берётся 81 точка; низменности у уровня моря уточняются по ETOPO1 (10′). Шкала — от −28 м до 3\u00a0000 м; более высокие шестиугольники рисуются крайним цветом.",
                       note="Оценка: сетка 1′ (≈1,5–1,9 км), 8-битный источник (шаг ≈ 25 м)."),
        }[lang]
    raise SystemExit(f"build_i18n.py: no texts for lens {lid!r}; add them")


GROUPS = {"people": ("Population", "Nüfus", "人口", "Население"), "prosperity": ("Economy", "Ekonomi", "经济", "Экономика"),
          "land": ("Land", "Arazi", "地形", "Территория"),
          "industry": ("Industry", "Sanayi", "工业", "Промышленность"), "knowledge": ("Education", "Eğitim", "教育", "Образование"),
          "agri": ("Agriculture", "Tarım", "农业", "Сельское хозяйство"),
          "health": ("Health", "Sağlık", "医疗卫生", "Здравоохранение"),
          "culture": ("Culture", "Kültür", "文化", "Культура")}

# ---------------------------------------------------------------------------------------------------------------------
# terrain tables (world.json), by id; rivers by name

TABLES = {
    "water": {0: (("Land", None), ("Kara", None), ("陆地", None), ("Суша", None)),
              1: (("Sea", "Caspian Sea: away from the shore and deeper than 200 m (ETOPO1, measured from the sea surface)."),
                  ("Deniz", "Hazar Denizi: kıyıdan uzak ve 200 m'den derin (ETOPO1, deniz yüzeyinden hesaplanır)."),
                  ("海", "里海：远离海岸且深于200米（ETOPO1，从海面起算）。"),
                  ("Море", "Каспийское море: вдали от берега и глубже 200 м (ETOPO1, от поверхности моря).")),
              2: (("Coastal water", "Caspian water next to land or shallower than 200 m."),
                  ("Kıyı suyu", "Karaya bitişik veya 200 m'den sığ Hazar suyu."),
                  ("近岸水域", "与陆地相邻或浅于200米的里海水域。"),
                  ("Прибрежные воды", "Воды Каспия у суши или мельче 200 м.")),
              3: (("Lake, reservoir", "More than 7 of the hexagon's points lie inside a Natural Earth lake outline."),
                  ("Göl, baraj gölü", "Altıgenin 7'den fazla noktası Natural Earth göl sınırının içindedir."),
                  ("湖泊、水库", "六边形的7个以上取样点位于 Natural Earth 湖泊轮廓内。"),
                  ("Озеро, водохранилище", "Более 7 точек шестиугольника лежат внутри контура озера Natural Earth."))},
    "relief": {0: (("Plain", "Ruggedness (standard deviation of elevation over the hexagon and its 6 neighbours) is under 75 m."),
                   ("Ova", "Engebelilik (altıgen ve 6 komşusu üzerinden yüksekliğin standart sapması) 75 m'den azdır."),
                   ("平原", "起伏度（六边形及其6个相邻六边形的海拔标准差）小于75米。"),
                   ("Равнина", "Расчленённость (стандартное отклонение высоты по шестиугольнику и 6 соседним) меньше 75 м.")),
               1: (("Hills", "Ruggedness ≥ 75 m, or mean elevation ≥ 500 m and ruggedness ≥ 35 m."),
                   ("Tepelik", "Engebelilik ≥ 75 m ya da ortalama yükseklik ≥ 500 m ve engebelilik ≥ 35 m."),
                   ("丘陵", "起伏度 ≥ 75米，或平均海拔 ≥ 500米且起伏度 ≥ 35米。"),
                   ("Холмы", "Расчленённость ≥ 75 м или средняя высота ≥ 500 м и расчленённость ≥ 35 м.")),
               2: (("Mountains", "Ruggedness ≥ 180 m or mean elevation ≥ 1,700 m."),
                   ("Dağ", "Engebelilik ≥ 180 m ya da ortalama yükseklik ≥ 1.700 m."),
                   ("山地", "起伏度 ≥ 180米或平均海拔 ≥ 1,700米。"),
                   ("Горы", "Расчленённость ≥ 180 м или средняя высота ≥ 1\u00a0700 м.")),
               3: (("High mountains", "Mean elevation ≥ 2,700 m (alpine belt)."),
                   ("Yüksek dağ", "Ortalama yükseklik ≥ 2.700 m (alpin kuşak)."),
                   ("高山", "平均海拔 ≥ 2,700米（高山带）。"),
                   ("Высокогорье", "Средняя высота ≥ 2\u00a0700 м (альпийский пояс)."))},
    "cover": {0: (("No data", "This prototype has no land-cover data; land is coloured by elevation."),
                  ("Veri yok", "Bu prototipte arazi örtüsü verisi yoktur; arazi yüksekliğe göre renklendirilir."),
                  ("无数据", "本原型没有土地覆盖数据；地面按海拔着色。"),
                  ("Нет данных", "В этом прототипе нет данных о растительном покрове; территория окрашена по высоте.")),
              9: (("Urban area", "≥ 30% of the hexagon's land points lie inside a Natural Earth urban-area outline."),
                  ("Kentsel alan", "Altıgenin kara noktalarının en az %30'u Natural Earth kentsel alan sınırının içindedir."),
                  ("城市区域", "六边形陆地取样点中至少30%位于 Natural Earth 城市区域轮廓内。"),
                  ("Городская территория", "Не менее 30% точек суши шестиугольника лежат внутри контура городской территории Natural Earth."))},
}
TABLE_NOTES = {
    "water": ("The coastline comes from the official boundaries, lakes from Natural Earth 1:10m outlines. The Caspian's depth is from ETOPO1 (10′).",
              "Kıyı çizgisi resmî sınırlardan, göller Natural Earth 1:10m sınırlarından alınmıştır. Hazar'ın derinliği ETOPO1 (10′) verisine göredir.",
              "海岸线来自官方边界，湖泊来自 Natural Earth 1:10m 轮廓。里海深度依据 ETOPO1（10′）。",
              "Береговая линия взята из официальных границ, озёра — из контуров Natural Earth 1:10m. Глубина Каспия — по ETOPO1 (10′)."),
    "relief": ("Elevation is from NASA Visible Earth (GEBCO_08, 1′, 8-bit): each step ≈ 25.1 m. Lowlands near sea level are refined with ETOPO1 (10′); the lowest value is −28 m. 81 points are sampled in each hexagon.",
               "Yükseklik NASA Visible Earth (GEBCO_08, 1′, 8 bit) verisine göredir: her adım ≈ 25,1 m. Deniz seviyesine yakın ovalar ETOPO1 (10′) ile iyileştirilmiştir; en düşük değer −28 m'dir. Her altıgende 81 nokta ölçülür.",
               "海拔依据 NASA Visible Earth（GEBCO_08，1′，8位）：每级约25.1米。接近海平面的低地用 ETOPO1（10′）细化；最低值为−28米。每个六边形取81个点。",
               "Высота — по NASA Visible Earth (GEBCO_08, 1′, 8 бит): шаг ≈ 25,1 м. Низменности у уровня моря уточнены по ETOPO1 (10′); наименьшее значение — −28 м. В каждом шестиугольнике берётся 81 точка."),
    "cover": ("Land cover (forest, cropland, pasture) is not part of this prototype.",
              "Arazi örtüsü (orman, tarım alanı, mera) bu prototipe dahil değildir.",
              "土地覆盖（森林、耕地、牧场）不在本原型之内。",
              "Растительный покров (леса, пашни, пастбища) в этот прототип не входит."),
}
RIVERS = {"Kür": ("Kura", "Kura", "库拉河", "Кура"), "Araz": ("Aras", "Aras", "阿拉斯河", "Аракс"),
          "Bərgüşad": ("Bargushad", "Bərgüşad", "Bargushad", "Баргюшад"), "Qabırrı": ("Gabirri", "Qabırrı", "Gabirri", "Габырры"),
          "Qanıx": ("Ganikh", "Qanıx", "Ganikh", "Ганых"), "Tərtər": ("Tartar", "Tərtər", "Tartar", "Тертер")}

# ---------------------------------------------------------------------------------------------------------------------
# sources (sources.json), by hand; az_check is the Azerbaijani description they translate (stale → a warning)

DSK_PUB = ("State Statistical Committee of the Republic of Azerbaijan", "Azerbaycan Cumhuriyeti Devlet İstatistik Komitesi",
           "阿塞拜疆共和国国家统计委员会", "Государственный статистический комитет Азербайджанской Республики")
ETSN_PUB = ("Ministry of Ecology and Natural Resources of the Republic of Azerbaijan", "Azerbaycan Cumhuriyeti Ekoloji ve Doğal Kaynaklar Bakanlığı",
            "阿塞拜疆共和国生态与自然资源部", "Министерство экологии и природных ресурсов Азербайджанской Республики")
PD = ("Public domain", "Kamu malı", "公有领域", "Общественное достояние")
USED = {  # Azerbaijani "used for" labels
    "Əhali": ("Population", "Nüfus", "人口", "Население"), "Ərazi": ("Area", "Yüzölçümü", "面积", "Площадь"),
    "Əhali sıxlığı": ("Population density", "Nüfus yoğunluğu", "人口密度", "Плотность населения"),
    "Əhali dəyişikliyi": ("Population change", "Nüfus değişimi", "人口变化", "Изменение численности населения"),
    "İqtisadi rayonlar": ("Economic regions", "Ekonomik bölgeler", "经济区", "Экономические районы"),
    "Orta aylıq əmək haqqı": ("Average monthly wage", "Ortalama aylık ücret", "月均工资", "Средняя месячная зарплата"),
    "İşsizlik səviyyəsi": ("Unemployment rate", "İşsizlik oranı", "失业率", "Уровень безработицы"),
    "Adambaşına gəlir": ("Income per person", "Kişi başına gelir", "人均收入", "Доход на душу населения"),
    "Adambaşına pərakəndə ticarət": ("Retail trade per person", "Kişi başına perakende ticaret", "人均零售额", "Розничная торговля на душу населения"),
    "Adambaşına investisiya": ("Investment per person", "Kişi başına yatırım", "人均投资", "Инвестиции на душу населения"),
    "Panellərdə İqtisadiyyat": ("Economy in the panels", "Panellerde Ekonomi", "面板中的经济", "«Экономика» в панелях"),
    "Sərhədlər": ("Boundaries", "Sınırlar", "边界", "Границы"), "Sahil xətti": ("Coastline", "Kıyı çizgisi", "海岸线", "Береговая линия"),
    "Rayon mərkəzləri": ("District centres", "Rayon merkezleri", "区中心", "Районные центры"),
    "Qonşu ölkələr": ("Neighbouring countries", "Komşu ülkeler", "邻国", "Соседние страны"), "Göllər": ("Lakes", "Göller", "湖泊", "Озёра"),
    "Çaylar": ("Rivers", "Nehirler", "河流", "Реки"), "Şəhər əraziləri": ("Urban areas", "Kentsel alanlar", "城市区域", "Городские территории"),
    "Sahil və göllər": ("Coast and lakes", "Kıyı ve göller", "海岸与湖泊", "Берег и озёра"),
    "Relyef": ("Relief", "Rölyef", "地形", "Рельеф"), "Hündürlük": ("Elevation", "Rakım", "海拔", "Высота"),
    "Xəzərin dərinliyi": ("Caspian depth", "Hazar'ın derinliği", "里海深度", "Глубина Каспия"),
    "Aran düzənlikləri": ("Aran lowlands", "Aran ovaları", "Aran 低地", "Низменности Арана"),
    "Şəhərlərin yeri": ("City locations", "Şehirlerin konumu", "城市位置", "Расположение городов"),
    "Xəritə mühərriki": ("Map engine", "Harita motoru", "地图引擎", "Движок карты"),
    "Adambaşına sənaye məhsulu": ("Industrial output per person", "Kişi başına sanayi üretimi", "人均工业产值", "Промышленная продукция на душу населения"),
    "Sənaye müəssisələri": ("Industrial enterprises", "Sanayi işletmeleri", "工业企业", "Промышленные предприятия"),
    "Şagirdlər, 1000 nəfərə": ("Pupils per 1,000 people", "Öğrenciler, 1000 kişiye", "每千人学生数", "Школьники на 1000 жителей"),
    "Adambaşına kənd təsərrüfatı məhsulu": ("Agricultural output per person", "Kişi başına tarımsal üretim", "人均农业产值", "Сельхозпродукция на душу населения"),
    "Bitkiçiliyin payı": ("Crop share of agriculture", "Tarımda bitkisel üretimin payı", "种植业占农业比重", "Доля растениеводства в сельском хозяйстве"),
    "Həkimlər, 10 000 nəfərə": ("Doctors per 10,000 people", "Doktorlar, 10.000 kişiye", "每万人医生数", "Врачи на 10 000 жителей"),
    "Orta tibb işçiləri, 10 000 nəfərə": ("Nurses and paramedics per 10,000 people", "Orta düzey sağlık çalışanları, 10.000 kişiye", "每万人中级医务人员数", "Средний медперсонал на 10 000 жителей"),
    "Xəstəxana çarpayıları, 10 000 nəfərə": ("Hospital beds per 10,000 people", "Hastane yatakları, 10.000 kişiye", "每万人医院床位数", "Больничные койки на 10 000 жителей"),
    "Kütləvi kitabxanalar, 10 000 nəfərə": ("Public libraries per 10,000 people", "Halk kütüphaneleri, 10.000 kişiye", "每万人公共图书馆数", "Массовые библиотеки на 10 000 жителей"),
    "Kitabxana fondu, adambaşına": ("Library holdings per person", "Kütüphane koleksiyonu, kişi başına", "人均图书馆藏量", "Библиотечный фонд на душу населения"),
    "Klub müəssisələri, 10 000 nəfərə": ("Club institutions per 10,000 people", "Kulüp kurumları, 10.000 kişiye", "每万人文化俱乐部数", "Клубные учреждения на 10 000 жителей"),
}


def source_texts(s, i):
    """(title, publisher, license, vintage, description) in language i (0 en, 1 tr, 2 zh, 3 ru), or None for an unknown id."""
    L = LANGS[i]
    d26 = date(DSK_DATE, L)
    sid, desc = s["id"], s.get("description", "")
    if sid == "dsk":
        return (("Area, population and density (by economic region and administrative-territorial unit), table 2.4",
                 "Yüzölçümü, nüfus ve nüfus yoğunluğu (ekonomik bölgeler ve idari-bölgesel birimler bazında), tablo 2.4",
                 "面积、人口与人口密度（按经济区和行政区划单位），表2.4",
                 "Площадь, численность и плотность населения (по экономическим районам и административно-территориальным единицам), таблица 2.4")[i],
                DSK_PUB[i],
                ("DSK terms of use", "DSK kullanım koşulları", "DSK 使用条款", "Условия использования DSK")[i],
                (f"{d26}; 2019 census", f"{d26}; 2019 nüfus sayımı", f"{d26}；2019年人口普查", f"{d26}; перепись 2019\u00a0г.")[i],
                ("Area of every city and district (including the Caspian islands), population at the 2019 census and at the start of 2026, and population density. All population figures in the panels and the Population density and Population change layers come from this table. In the districts of Karabakh and East Zangezur the figure is the population DSK attributes to the district.",
                 "Her şehir ve rayonun yüzölçümü (Hazar'daki adalar dahil), 2019 nüfus sayımına ve 2026 başına göre nüfusu ve nüfus yoğunluğu. Panellerdeki tüm nüfus rakamları ile Nüfus yoğunluğu ve Nüfus değişimi katmanları bu tablodan gelir. Qarabağ ve Şərqi Zəngəzur rayonlarında rakam, DSK'nın o rayona atfettiği nüfustur.",
                 "每个城市和区的面积（含里海岛屿）、2019年普查和2026年初的人口以及人口密度。面板中的全部人口数字以及“人口密度”和“人口变化”图层均来自此表。在 Karabakh 和 East Zangezur 的各区，数字为 DSK 归属于该区的人口。",
                 "Площадь каждого города и района (включая острова в Каспийском море), население по переписи 2019\u00a0г. и на начало 2026\u00a0г., плотность населения. Все данные о населении в панелях и слои «Плотность населения» и «Изменение численности населения» взяты из этой таблицы. В районах Карабаха и Восточного Зангезура цифра — это население, которое DSK относит к району.")[i])
    if sid == "decree_2021":
        return (("Presidential Decree on the new division of economic regions in the Republic of Azerbaijan",
                 "Azerbaycan Cumhuriyeti'nde ekonomik bölgelerin yeni bölünüşü hakkında Cumhurbaşkanlığı Kararnamesi",
                 "关于阿塞拜疆共和国经济区新划分的总统令",
                 "Указ Президента Азербайджанской Республики о новом делении экономических районов в Азербайджанской Республике")[i],
                ("President of the Republic of Azerbaijan", "Azerbaycan Cumhuriyeti Cumhurbaşkanı", "阿塞拜疆共和国总统", "Президент Азербайджанской Республики")[i],
                ("Official document", "Resmî belge", "官方文件", "Официальный документ")[i], date("07.07.2021", L),
                ("The 14 economic regions and the cities and districts in them. The map's division follows item 1 of this decree; Aghdara District, re-established in 2023, is in the Karabakh economic region in DSK's table.",
                 "14 ekonomik bölge ve bunlara bağlı şehir ve rayonlar. Haritadaki bölünüş bu Kararnamenin 1. maddesine uygundur; 2023'te yeniden kurulan Ağdərə rayonu DSK tablosunda Qarabağ ekonomik bölgesindedir.",
                 "14个经济区及其所辖城市和区。地图的划分依据该总统令第1条；2023年恢复设立的 Aghdara 区在 DSK 表中属于 Karabakh 经济区。",
                 "14 экономических районов и входящие в них города и районы. Деление на карте соответствует пункту 1 этого Указа; восстановленный в 2023\u00a0г. Агдеринский район в таблице DSK входит в Карабахский экономический район.")[i])
    if sid == "dsk_open_data":
        m = re.match(r"(\d{4})–(\d{4});", s.get("vintage", ""))
        y0, y1 = (m.group(1), m.group(2)) if m else ("2015", str(EY))
        return (("DSK open data: wages, unemployment, population income, retail trade, investment, industry, general education (by economic region and administrative-territorial unit)",
                 "DSK açık verisi: ücretler, işsizlik, nüfusun gelirleri, perakende ticaret, yatırımlar, sanayi, genel eğitim (ekonomik bölgeler ve idari-bölgesel birimler bazında)",
                 "DSK 开放数据：工资、失业、居民收入、零售贸易、投资、工业、普通教育（按经济区和行政区划单位）",
                 "Открытые данные DSK: заработная плата, безработица, доходы населения, розничная торговля, инвестиции, промышленность, общее образование (по экономическим районам и административно-территориальным единицам)")[i],
                DSK_PUB[i], s.get("license", ""),
                (f"{y0}–{y1}; downloaded {date('04.12.2026', L)}–{date('06.12.2026', L)}", f"{y0}–{y1}; {date('04.12.2026', L)}–{date('06.12.2026', L)} tarihlerinde indirildi",
                 f"{y0}–{y1}；{date('04.12.2026', L)}至{date('06.12.2026', L)}下载", f"{y0}–{y1}; загружено {date('04.12.2026', L)}–{date('06.12.2026', L)}")[i],
                ("From DSK's open data API: DT_AB_080 — average monthly nominal wage by economic region and administrative-territorial unit, manat (2015–2025); DT_AB_076 — unemployment rate of the population by economic region and administrative-territorial unit, percent (2015–2025); DT_BA_362 — population income by economic region and administrative-territorial unit, thousand manat (2015–2025 used); DT_BG_025 — retail trade turnover by economic region and administrative-territorial unit, thousand manat (2015–2025 used); DT_BE_039…DT_BE_118 — fixed-capital investment and the value of construction work by area, 80 tables; item used 002001: investment, thousand manat (2016–2025). The API's JSON answer is converted to CSV with the numbers unchanged: one row per DSK item (name and a value per year); for investment one row from each area's table. The Nakhchivan Autonomous Republic is given only as a total. Industry and education tables (downloaded 06.12.2026): DT_BC_019 — industrial output (works and services) by economic region and administrative-territorial unit, thousand manat (2022–2025); DT_BC_018 — operating industrial enterprises, units (2022–2025); DT_AC_127 (T002) — pupils in general education by area, people, at the start of the school year (2024–2025).",
                 "DSK'nın açık veri API'sinden: DT_AB_080 — ekonomik bölgeler ve idari-bölgesel birimler bazında ortalama aylık nominal ücret, manat (2015–2025); DT_AB_076 — ekonomik bölgeler ve idari-bölgesel birimler bazında nüfusun işsizlik oranı, yüzde (2015–2025); DT_BA_362 — ekonomik bölgeler ve idari-bölgesel birimler bazında nüfusun gelirleri, bin manat (2015–2025 alındı); DT_BG_025 — ekonomik bölgeler ve idari-bölgesel birimler bazında perakende ticaret hacmi, bin manat (2015–2025 alındı); DT_BE_039…DT_BE_118 — bölgelere göre sabit sermaye yatırımları ve inşaat işlerinin değeri, 80 tablo; alınan kalem 002001: yatırımlar, bin manat (2016–2025). API'nin JSON yanıtı rakamlar değiştirilmeden CSV'ye dönüştürüldü: her DSK kalemi bir satırdır (ad ve yıllara göre değer); yatırım için her bölgenin tablosundan bir satır. Naxçıvan Özerk Cumhuriyeti yalnızca toplam rakamla verilir. Sanayi ve eğitim tabloları (06.12.2026'da indirildi): DT_BC_019 — ekonomik bölgeler ve idari-bölgesel birimler bazında sanayi üretimi (iş ve hizmetler), bin manat (2022–2025); DT_BC_018 — faaliyet gösteren sanayi işletmeleri, adet (2022–2025); DT_AC_127 (T002) — bölgelere göre genel eğitimdeki öğrenciler, kişi, öğretim yılı başında (2024–2025).",
                 "来自 DSK 开放数据 API：DT_AB_080 — 按经济区和行政区划单位的月均名义工资，马纳特（2015–2025）；DT_AB_076 — 按经济区和行政区划单位的人口失业率，百分比（2015–2025）；DT_BA_362 — 按经济区和行政区划单位的居民收入，千马纳特（采用2015–2025）；DT_BG_025 — 按经济区和行政区划单位的零售贸易额，千马纳特（采用2015–2025）；DT_BE_039…DT_BE_118 — 按地区的固定资产投资和建筑工程价值，共80张表；采用项目002001：投资，千马纳特（2016–2025）。API 的 JSON 响应已转换为 CSV，数字未作改动：每个 DSK 项目一行（名称及各年数值）；投资取每个地区表中的一行。纳希切万自治共和国只有总数。工业和教育表（2026年12月6日下载）：DT_BC_019 — 按经济区和行政区划单位的工业产值（工作和服务），千马纳特（2022–2025）；DT_BC_018 — 在营工业企业数，家（2022–2025）；DT_AC_127（T002）— 按地区的普通教育在校学生数，人，学年初（2024–2025）。",
                 "Из API открытых данных DSK: DT_AB_080 — средняя месячная номинальная заработная плата по экономическим районам и административно-территориальным единицам, в манатах (2015–2025); DT_AB_076 — уровень безработицы населения по экономическим районам и административно-территориальным единицам, в процентах (2015–2025); DT_BA_362 — доходы населения по экономическим районам и административно-территориальным единицам, тыс. манатов (использованы 2015–2025); DT_BG_025 — оборот розничной торговли по экономическим районам и административно-территориальным единицам, тыс. манатов (использованы 2015–2025); DT_BE_039…DT_BE_118 — инвестиции в основной капитал и стоимость строительных работ по территориям, 80 таблиц; использована позиция 002001: инвестиции, тыс. манатов (2016–2025). JSON-ответ API преобразован в CSV без изменения чисел: одна строка на каждую позицию DSK (название и значение за каждый год); для инвестиций — по одной строке из таблицы каждой территории. Нахчыванская Автономная Республика дана только общим итогом. Таблицы по промышленности и образованию (загружены 06.12.2026): DT_BC_019 — объём промышленной продукции (работ и услуг) по экономическим районам и административно-территориальным единицам, тыс. манатов (2022–2025); DT_BC_018 — действующие промышленные предприятия, единиц (2022–2025); DT_AC_127 (T002) — учащиеся общеобразовательных учреждений по территориям, человек, на начало учебного года (2024–2025).")[i])
    if sid == "dsk_culture":
        return (("Public libraries and club institutions by economic region and administrative-territorial unit (2022–2025)",
                 "Halk kütüphaneleri ve kulüp kurumları, ekonomik bölgeler ve idari-bölgesel birimler bazında (2022–2025)",
                 "按经济区和行政区划单位的公共图书馆和俱乐部机构（2022–2025年）",
                 "Массовые библиотеки и клубные учреждения по экономическим районам и административно-территориальным единицам (2022–2025)")[i],
                DSK_PUB[i],
                ("CC0 (opendata.az)", "CC0 (opendata.az)", "CC0 (opendata.az)", "CC0 (opendata.az)")[i],
                (f"2024–2025; downloaded {date('06.12.2026', L)}", f"2024–2025; {date('06.12.2026', L)} tarihinde indirildi",
                 f"2024–2025；{date('06.12.2026', L)}下载", f"2024–2025; загружено {date('06.12.2026', L)}")[i],
                ("DSK open data API, tables DT_AE_045 (public libraries: number and holdings) and DT_AE_046 (club institutions), at year end, for 75 cities and districts, the economic regions and the country. The counts are DSK's; CenPo calculates the per-person figures by dividing by DSK's population. In Karabakh and East Zangezur DSK's figures cover units with few residents or with a population attributed to the district, so no per-person figure is shown there. There is no library figure for Pirallahi and no figure at all for Aghdara.",
                 "DSK açık veri API'si, tablolar DT_AE_045 (halk kütüphaneleri: sayı ve koleksiyon) ve DT_AE_046 (kulüp kurumları), yıl sonu itibarıyla, 75 şehir ve rayon, ekonomik bölgeler ve ülke. Sayılar DSK'nındır; kişi başına rakamları CenPo, DSK'nın nüfusuna bölerek hesaplar. Karabağ ve Doğu Zengezur'da DSK'nın rakamları nüfusu az olan veya nüfusu rayona atfedilen birimleri kapsar, bu yüzden orada kişi başına rakam gösterilmez. Pirallahı için kütüphane rakamı, Ağdərə için hiçbir rakam yoktur.",
                 "DSK 开放数据 API，表 DT_AE_045（公共图书馆：数量和藏量）和 DT_AE_046（俱乐部机构），年末数据，涵盖75个城市和区、各经济区及全国。数量来自 DSK；人均数字由 CenPo 除以 DSK 的人口计算。在卡拉巴赫和东扎恩格祖尔，DSK 的数字涵盖居民很少或人口归属于该区的单位，因此那里不显示人均数字。Pirallahi 没有图书馆数字，Aghdara 没有任何数字。",
                 "API открытых данных DSK, таблицы DT_AE_045 (массовые библиотеки: число и фонд) и DT_AE_046 (клубные учреждения), на конец года, по 75 городам и районам, экономическим районам и стране. Числа принадлежат DSK; показатели на душу населения CenPo рассчитывает делением на население по DSK. В Карабахе и Восточном Зангезуре цифры DSK охватывают единицы с малым числом жителей или с населением, отнесённым к району, поэтому показателя на душу населения там нет. По Пираллахы нет цифры по библиотекам, по Агдере нет никаких цифр.")[i])
    if sid == "dsk_health":
        return (("Main indicators of health care by economic region and administrative-territorial unit (2013–2026)",
                 "Ekonomik bölgeler ve idari-bölgesel birimler bazında sağlığın temel göstergeleri (2013–2026)",
                 "按经济区和行政区划单位的卫生主要指标（2013–2026年）",
                 "Основные показатели здравоохранения по экономическим районам и административно-территориальным единицам (2013–2026)")[i],
                DSK_PUB[i],
                ("CC0 (opendata.az)", "CC0 (opendata.az)", "CC0 (opendata.az)", "CC0 (opendata.az)")[i],
                (f"2025–2026; downloaded {date('06.12.2026', L)}", f"2025–2026; {date('06.12.2026', L)} tarihinde indirildi",
                 f"2025–2026；{date('06.12.2026', L)}下载", f"2025–2026; загружено {date('06.12.2026', L)}")[i],
                ("DSK open data API, table DT_AF_045: doctors, mid-level medical workers and hospital beds per 10,000 residents on 1 January 2025 and 1 January 2026, for 75 cities and districts, 14 economic regions and the country. DSK publishes the calculated rates itself; CenPo does not change them. There is no bed figure for Khankandi and no figure at all for Aghdara.",
                 "DSK açık veri API'si, tablo DT_AF_045: 1 Ocak 2025 ve 1 Ocak 2026 itibarıyla nüfusun 10.000 kişisine düşen doktor, orta düzey sağlık çalışanı ve hastane yatağı; 75 şehir ve rayon, 14 ekonomik bölge ve ülke. DSK hesaplanmış oranları kendisi yayımlar, CenPo bunları değiştirmez. Xankəndi için yatak rakamı, Ağdərə için hiçbir rakam yoktur.",
                 "DSK 开放数据 API，表 DT_AF_045：2025年1月1日和2026年1月1日每万名居民的医生、中级医务人员和医院床位，涵盖75个城市和区、14个经济区及全国。DSK 自行发布计算好的比率，CenPo 不作改动。Khankandi 没有床位数字，Aghdara 没有任何数字。",
                 "API открытых данных DSK, таблица DT_AF_045: врачи, средний медперсонал и больничные койки на 10 000 жителей на 1 января 2025 и 1 января 2026 года, по 75 городам и районам, 14 экономическим районам и стране. DSK публикует рассчитанные показатели сама, CenPo их не меняет. По Ханкенди нет цифры по койкам, по Агдере нет никаких цифр.")[i])
    if sid == "dsk_agriculture":
        ay = 2024
        return (("The Agriculture of Azerbaijan, 2025 (DSK statistical yearbook), table 2.2: gross agricultural output by city and district",
                 "Azərbaycanın kənd təsərrüfatı, 2025 (DSK istatistik yıllığı), tablo 2.2: şehir ve rayonlara göre tarımsal brüt üretim",
                 "《阿塞拜疆农业》2025（DSK 统计年鉴），表2.2：按城市和区划分的农业总产值",
                 "Сельское хозяйство Азербайджана, 2025 (статистический сборник DSK), таблица 2.2: валовая продукция сельского хозяйства по городам и районам")[i],
                DSK_PUB[i],
                ("Official DSK statistical publication", "DSK'nın resmî istatistik yayını", "DSK 官方统计出版物", "Официальное статистическое издание DSK")[i],
                (f"2023–{ay}; taken {date('06.12.2026', L)}", f"2023–{ay}; {date('06.12.2026', L)} tarihinde alındı",
                 f"2023–{ay}；{date('06.12.2026', L)}获取", f"2023–{ay}; получено {date('06.12.2026', L)}")[i],
                ("Table 2.2 of the yearbook (PDF), section \"The data on regions\", \"Gross output of agriculture, actual prices, thousand manats\": total, crop farming and livestock, 2023 and 2024, 75 cities and districts, 13 economic regions and the country. This table is not in DSK's open data API. The three columns were copied from the PDF into CSV with the numbers unchanged; in every row total = crop farming + livestock, and each economic region's total equals the sum of its cities and districts (checked). The cities and districts add up to less than the national total: the difference is output not attributed to any territorial unit. DSK gives no figure for Khankandi (…) and none for Aghdara in 2023.",
                 "Yıllığın (PDF) \"Bölgeler verileri\" bölümündeki tablo 2.2, \"Tarımsal brüt üretim, cari fiyatlarla, bin manat\": toplam, bitkisel üretim ve hayvancılık, 2023 ve 2024, 75 şehir ve rayon, 13 ekonomik bölge ve ülke. Bu tablo DSK'nın açık veri API'sinde yoktur. Üç sütun PDF'den CSV'ye rakamlar değiştirilmeden aktarıldı; her satırda toplam = bitkisel üretim + hayvancılık, her ekonomik bölgenin toplamı onun şehir ve rayonlarının toplamına eşittir (kontrol edildi). Şehir ve rayonların toplamı ülke toplamından azdır: fark hiçbir idari-bölgesel birime atfedilmeyen üretimdir. DSK Xankəndi için rakam vermez (…), Ağdərə için 2023 yoktur.",
                 "年鉴（PDF）“地区数据”部分的表2.2，“农业总产值，现价，千马纳特”：总计、种植业和畜牧业，2023年和2024年，75个城市和区、13个经济区及全国。该表不在 DSK 开放数据 API 中。三列数据从 PDF 抄入 CSV，数字未作改动；每一行都满足总计 = 种植业 + 畜牧业，每个经济区的总计等于其城市和区之和（已核对）。各城市和区之和小于全国总数：差额是未归属于任何行政区划单位的产值。DSK 未给出 Khankandi 的数字（…），Aghdara 没有2023年的数字。",
                 "Таблица 2.2 сборника (PDF), раздел «Данные по регионам», «Валовая продукция сельского хозяйства, в фактических ценах, тыс. манатов»: итог, растениеводство и животноводство, 2023 и 2024 годы, 75 городов и районов, 13 экономических районов и страна. Этой таблицы нет в API открытых данных DSK. Три столбца перенесены из PDF в CSV без изменения цифр; в каждой строке итог = растениеводство + животноводство, а итог каждого экономического района равен сумме его городов и районов (проверено). Сумма по городам и районам меньше итога по стране: разница — продукция, не отнесённая ни к одной территориальной единице. По Ханкенди DSK цифр не приводит (…), по Агдере за 2023 год их нет.")[i])
    if sid == "cenpo_per_capita":
        note = pc_note(L).strip()
        return (("Income, trade, investment, industry and education indicators per person (CenPo calculation)", "Kişi başına gelir, ticaret, yatırım, sanayi ve eğitim göstergeleri (CenPo hesaplaması)",
                 "人均收入、贸易、投资、工业和教育指标（CenPo 计算）", "Доходы, торговля, инвестиции, промышленность и образование на душу населения (расчёт CenPo)")[i],
                "CenPo", "CC BY 4.0",
                (f"{EY}; population {d26}", f"{EY}; nüfus {d26}", f"{EY}年；人口{d26}", f"{EY}\u00a0г.; население на {d26}")[i],
                (f"DSK's open data has no per-person figures by city and district, so CenPo computes them from two official figures: DSK's annual total ({EY}; population income, retail trade turnover, fixed-capital investment) ÷ DSK's population on {d26}; income is divided by 12 (monthly), the others are yearly. DSK divides its per-person figures by the year's average population; the difference from the end-of-year population is usually under 1%. The Nakhchivan AR's units show the AR's figure. {note} No per-person figure is given for these two economic regions either. Industrial output (DT_BC_019) is computed per person, the number of industrial enterprises (DT_BC_018) per 10,000 people, and pupils in general education (DT_AC_127) per 1,000 people; these are annual too.",
                 f"DSK'nın açık verisinde şehir ve rayon bazında kişi başına rakam yoktur; bu yüzden CenPo bunu iki resmî rakamdan hesaplar: DSK'nın yıllık toplamı ({EY}; nüfusun gelirleri, perakende ticaret hacmi, sabit sermaye yatırımları) ÷ DSK'nın {d26} tarihli nüfusu; gelir 12'ye bölünür (aylık), diğerleri yıllıktır. DSK kişi başına rakamları yılın ortalama nüfusuna böler; yıl sonu nüfusuyla fark genellikle %1'den azdır. Naxçıvan Özerk Cumhuriyeti'nin birimleri cumhuriyetin rakamını gösterir. {note} Bu iki ekonomik bölge için de kişi başına rakam verilmez. Sanayi üretimi (DT_BC_019) kişi başına, sanayi işletmelerinin sayısı (DT_BC_018) 10.000 kişiye, genel eğitimdeki öğrenciler (DT_AC_127) 1000 kişiye hesaplanır; bunlar da yıllıktır.",
                 f"DSK 开放数据中没有按城市和区划分的人均数字，因此 CenPo 用两个官方数字计算：DSK 的年度总数（{EY}年；居民收入、零售贸易额、固定资产投资）÷ DSK 截至{d26}的人口；收入再除以12（按月），其余按年。DSK 的人均数字按全年平均人口计算；与年末人口的差异通常小于1%。纳希切万自治共和国的各单位显示该共和国的数字。{note}这两个经济区也不提供人均数字。工业产值（DT_BC_019）按人均计算，工业企业数（DT_BC_018）按每万人计算，普通教育在校学生数（DT_AC_127）按每千人计算；它们同样为年度数据。",
                 f"В открытых данных DSK нет показателей на душу населения по городам и районам, поэтому CenPo рассчитывает их из двух официальных цифр: годовой итог DSK ({EY}\u00a0г.; доходы населения, оборот розничной торговли, инвестиции в основной капитал) ÷ население по DSK на {d26}; доходы делятся на 12 (в месяц), остальные показатели — годовые. DSK делит свои показатели на душу населения на среднегодовую численность населения; разница с численностью на конец года обычно меньше 1%. Для единиц Нахчыванской АР показана цифра по АР. {note} Для этих двух экономических районов показатель на душу населения также не приводится. Промышленная продукция (DT_BC_019) считается на душу населения, число промышленных предприятий (DT_BC_018) — на 10 000 человек, учащиеся общеобразовательных учреждений (DT_AC_127) — на 1000 человек; эти данные тоже годовые.")[i])
    if sid == "official_boundaries":
        m = re.search(r"(\d+) vahiddə xəritədəki sahə DSK rəqəmindən 10%-dən çox fərqlənir: (.+?)\. Bu, iki", desc)
        diffs = ""
        if m:
            items = []
            for part in m.group(2).split(", "):
                nm, v = part.rsplit(" ", 1)
                u = BY_NAME.get(nm)
                sign, num_ = v[0], float(v[1:].rstrip("%").replace(",", "."))
                pv = P.num(num_, L, 1)
                items.append(f"{P.uname(u, L) if u else nm} {sign}{'%' + pv if L == 'tr' else pv + '%'}")
            sep = "、" if L == "zh" else ", "
            k = m.group(1)
            diffs = (f" In {k} units the area on the map differs from DSK's figure by more than 10%: {sep.join(items)}. This is a difference between two official sources; the panels show DSK's figure.",
                     f" {k} birimde haritadaki alan DSK rakamından %10'dan fazla farklıdır: {sep.join(items)}. Bu, iki resmî kaynak arasındaki farktır; panellerde DSK'nın rakamı gösterilir.",
                     f"有{k}个单位的地图面积与 DSK 数字相差超过10%：{sep.join(items)}。这是两个官方来源之间的差异；面板中显示 DSK 的数字。",
                     f" В {k} {P.ru_plural(int(k), ('единице', 'единицах', 'единицах'))} площадь на карте отличается от цифры DSK более чем на 10%: {sep.join(items)}. Это разница между двумя официальными источниками; в панелях показана цифра DSK.")[i]
        return (("Districts of Azerbaijan (Geodesy and Cartography Agency)", "Azerbaycan'ın rayonları (Jeodezi ve Kartografya Ajansı)",
                 "阿塞拜疆各区（大地测量与制图局）", "Районы Азербайджана (Агентство геодезии и картографии)")[i],
                ETSN_PUB[i], s.get("license", ""), date(s.get("vintage") or "", L),
                ("Boundaries of cities and districts, the country outline and the coastline. Each unit's area is checked automatically against DSK's official area (ingest_official.py).",
                 "Şehir ve rayon sınırları, ülke sınırı ve kıyı çizgisi. Her birimin alanı DSK'nın resmî yüzölçümü rakamıyla otomatik olarak karşılaştırılır (ingest_official.py).",
                 "城市和区的边界、国界轮廓和海岸线。每个单位的面积都自动与 DSK 的官方面积核对（ingest_official.py）。",
                 "Границы городов и районов, контур страны и береговая линия. Площадь каждой единицы автоматически сверяется с официальной площадью DSK (ingest_official.py).")[i] + diffs)
    if sid == "etsn_places":
        m = re.match(r"([\d\s]+) yaşayış məntəqəsi \(([\d\s]+) şəhər, ([\d\s]+) qəsəbə, ([\d\s]+) kənd\)", desc)
        c = [int(re.sub(r"\D", "", x)) for x in m.groups()] if m else [0, 0, 0, 0]
        cn = re.search(r"Xəritədə hələlik (.+?) rayonunun mərkəzi", desc)
        centres = [x.strip() for x in cn.group(1).split(",")] if cn else []
        cnames = ("、" if L == "zh" else ", ").join(P.uname(BY_NAME[x], L) if x in BY_NAME else x for x in centres)
        f = [P.num(x, L) for x in c]
        rp = [P.ru_plural(x, w) for x, w in zip(c, (("населённый пункт", "населённых пункта", "населённых пунктов"),
                                                   ("город", "города", "городов"), ("посёлок", "посёлка", "посёлков"),
                                                   ("село", "села", "сёл")))]
        return (("Cities and administrative-territorial units of Azerbaijan (Geodesy and Cartography Agency)",
                 "Azerbaycan'ın şehirleri ve idari-bölgesel birimleri (Jeodezi ve Kartografya Ajansı)",
                 "阿塞拜疆的城市和行政区划单位（大地测量与制图局）",
                 "Города и административно-территориальные единицы Азербайджана (Агентство геодезии и картографии)")[i],
                ETSN_PUB[i], s.get("license", ""), date(s.get("vintage") or "", L),
                (f"{f[0]} settlements ({f[1]} cities, {f[2]} urban-type settlements, {f[3]} villages) with their official names. On the map, for now, the centre of {cnames} District comes from this list (it is not in GeoNames).",
                 f"{f[0]} yerleşim yeri ({f[1]} şehir, {f[2]} kasaba, {f[3]} köy) resmî adlarıyla. Haritada şimdilik {cnames} rayonunun merkezi bu listeden alınmıştır (GeoNames'te yoktur).",
                 f"{f[0]}个居民点（{f[1]}个城市、{f[2]}个镇、{f[3]}个村），附官方名称。目前地图上 {cnames} 区的中心取自此列表（GeoNames 中没有）。",
                 f"{f[0]} {rp[0]} ({f[1]} {rp[1]}, {f[2]} {rp[2]}, {f[3]} {rp[3]}) с официальными названиями. Пока что центр района {cnames} на карте взят из этого списка (его нет в GeoNames).")[i])
    if sid == "natural_earth":
        return (("Natural Earth 1:10m: countries, administrative units, lakes, rivers, urban areas", "Natural Earth 1:10m: ülkeler, idari birimler, göller, nehirler, kentsel alanlar",
                 "Natural Earth 1:10m：国家、行政单位、湖泊、河流、城市区域",
                 "Natural Earth 1:10m: страны, административные единицы, озёра, реки, городские территории")[i],
                "Natural Earth", PD[i], s.get("vintage", ""),
                ("Neighbouring countries, lakes, rivers and urban areas. The boundaries are from the official source.",
                 "Komşu ülkeler, göller, nehirler ve kentsel alanlar. Sınırlar resmî kaynaktandır.",
                 "邻国、湖泊、河流和城市区域。边界来自官方来源。",
                 "Соседние страны, озёра, реки и городские территории. Границы взяты из официального источника.")[i]
                if "Sərhədlər rəsmi mənbədəndir" in desc else
                ("Country and district outlines, coastline, lakes, rivers and urban areas. For the prototype, not official boundary data. Natural Earth's old names are replaced with the official names here. Aghdara District, re-established in 2023, is not in these outlines.",
                 "Ülke ve rayon sınırları, kıyı çizgisi, göller, nehirler ve kentsel alanlar. Prototip içindir, resmî sınır verisi değildir. Natural Earth'ün eski adları burada resmî adlarla değiştirilmiştir. 2023'te yeniden kurulan Ağdərə rayonu bu sınırlarda yoktur.",
                 "国家和区的轮廓、海岸线、湖泊、河流和城市区域。仅用于原型，并非官方边界数据。Natural Earth 的旧名称在此已替换为官方名称。2023年恢复设立的 Aghdara 区不在这些轮廓中。",
                 "Контуры страны и районов, береговая линия, озёра, реки и городские территории. Только для прототипа, это не официальные данные о границах. Старые названия Natural Earth здесь заменены официальными. Восстановленного в 2023\u00a0г. Агдеринского района в этих контурах нет.")[i])
    if sid == "nasa_gebco":
        return (("NASA Visible Earth: Topography (based on GEBCO_08, 21600×10800)", "NASA Visible Earth: Topografya (GEBCO_08 tabanlı, 21600×10800)",
                 "NASA Visible Earth：地形（基于 GEBCO_08，21600×10800）", "NASA Visible Earth: Topography (на основе GEBCO_08, 21600×10800)")[i],
                s.get("publisher", ""), PD[i], s.get("vintage", ""),
                ("Land elevation on a 1′ grid as an 8-bit image (0 = sea level, 255 = 6,400 m). The step size was checked against ETOPO1 (24.4–24.9 m).",
                 "Kara yüksekliği 1′ ızgarada, 8 bitlik görüntü olarak (0 = deniz seviyesi, 255 = 6.400 m). Adım büyüklüğü ETOPO1 ile doğrulandı (24,4–24,9 m).",
                 "1′网格的陆地海拔，8位图像（0 = 海平面，255 = 6,400米）。步长已用 ETOPO1 核对（24.4–24.9米）。",
                 "Высота суши на сетке 1′ в виде 8-битного изображения (0 = уровень моря, 255 = 6\u00a0400 м). Шаг проверен по ETOPO1 (24,4–24,9 м).")[i])
    if sid == "etopo1":
        return (("ETOPO1 (ice surface), 10′ grid", "ETOPO1 (buz yüzeyi), 10′ ızgara", "ETOPO1（冰面），10′网格", "ETOPO1 (поверхность льда), сетка 10′")[i],
                s.get("publisher", ""), PD[i],
                ("2009 (10′ version 2021)", "2009 (10′ sürümü 2021)", "2009（10′版本2021）", "2009 (версия 10′ — 2021)")[i],
                ("Depth of the Caspian and refinement of the lowlands near sea level.", "Hazar'ın derinliği ve deniz seviyesine yakın ovaların iyileştirilmesi.",
                 "里海深度及接近海平面低地的细化。", "Глубина Каспия и уточнение низменностей у уровня моря.")[i])
    if sid == "geonames":
        return (("GeoNames: coordinates of city and district centres", "GeoNames: şehir ve rayon merkezlerinin koordinatları", "GeoNames：城市和区中心的坐标",
                 "GeoNames: координаты центров городов и районов")[i],
                "GeoNames", "CC BY 4.0", s.get("vintage", ""),
                ("Location of city and district centres. Names follow the official Azerbaijani names.",
                 "Şehir ve rayon merkezlerinin konumu. Adlar resmî Azerbaycanca adlarıyla yazılmıştır.",
                 "城市和区中心的位置。名称以官方阿塞拜疆语名称为准。",
                 "Расположение центров городов и районов. Названия соответствуют официальным.")[i])
    if sid == "usaciv":
        return (("usaciv: map engine", "usaciv: harita motoru", "usaciv：地图引擎", "usaciv: движок карты")[i], "Andrej Karpathy", "MIT", s.get("vintage", ""),
                ("Drawing of the hexagon map, the camera, the layers and the panels are adapted from this open-source engine.",
                 "Altıgen haritanın çizimi, kamera, katmanlar ve paneller bu açık kaynaklı motordan uyarlanmıştır.",
                 "六边形地图的绘制、镜头、图层和面板均改编自这一开源引擎。",
                 "Отрисовка шестиугольной карты, камера, слои и панели адаптированы из этого движка с открытым исходным кодом.")[i])
    return None


# the Azerbaijani descriptions the hand translations above were made from (a change → warning)
SOURCE_AZ_SEEN = {
    "dsk": "Hər şəhər və rayonun ərazisi (Xəzərdəki adalar daxil), 2019-cu il siyahıyaalmasına və 2026-cı ilin əvvəlinə əhalisi",
    "decree_2021": "14 iqtisadi rayon və onlara daxil olan şəhər və rayonlar.",
    "dsk_open_data": "DSK-nın açıq data API-sindən: DT_AB_080",
    "cenpo_per_capita": "DSK-nın açıq datasında şəhər və rayonlar üzrə adambaşına rəqəm yoxdur",
    "official_boundaries": "Şəhər və rayonların sərhədləri, ölkə konturu və sahil xətti.",
    "etsn_places": "yaşayış məntəqəsi",
    "natural_earth": "Qonşu ölkələr, göllər, çaylar və şəhər əraziləri.",
    "nasa_gebco": "Qurunun hündürlüyü 1′ şəbəkədə",
    "etopo1": "Xəzərin dərinliyi və dəniz səviyyəsinə yaxın düzənliklərin dəqiqləşdirilməsi.",
    "geonames": "Şəhər və rayon mərkəzlərinin yeri.",
    "usaciv": "Altıbucaqlı xəritənin çəkilməsi",
}


# ---------------------------------------------------------------------------------------------------------------------

def check_lenses():
    """The rebuilt Azerbaijani lens texts must equal lenses.json, or the translations would say something else."""
    bad = []
    for lens in LENSES["lenses"]:
        az = lens_texts(lens, "az")
        for k in ("name", "unit", "description", "note"):
            if az[k] != lens.get(k):
                bad.append(f"{lens['id']}.{k}:\n  lenses.json: {lens.get(k)!r}\n  rebuilt:     {az[k]!r}")
    if bad:
        raise SystemExit("build_i18n.py: lens texts differ from lenses.json (update lens_texts):\n" + "\n".join(bad))


def check_ui(web):
    have = {r[0] for r in UI}
    missing = [k for k in i18n_keys.keys(web) if k not in have]
    if missing:
        raise SystemExit("build_i18n.py: no translation for:\n" + "\n".join(json.dumps(k, ensure_ascii=False) for k in missing))
    no_ru, extra_ru = [k for k in have if k not in RU], [k for k in RU if k not in have]
    if no_ru or extra_ru:
        raise SystemExit("build_i18n.py: the Russian table (i18n_ui.RU) must have exactly the rows of UI:\n"
                         + "\n".join([f"  missing {k!r}" for k in no_ru] + [f"  not in UI {k!r}" for k in extra_ru]))
    for r in UI:
        for x in (*r[1:], RU[r[0]]):
            if set(re.findall(r"\{\w+\}", r[0])) != set(re.findall(r"\{\w+\}", x)):
                raise SystemExit(f"build_i18n.py: placeholders differ: {r[0]!r} → {x!r}")


def data_file(lang):
    i = LANGS.index(lang)
    out = {"lang": lang, "names": {"units": {}, "regions": {}, "baku": {}, "rivers": {}}, "notes": {}, "tables": {}, "lenses": {},
           "groups": {}, "sources": {}, "pages": {"units": {}, "regions": {}}}
    for u in P.UNITS:
        out["names"]["units"][u["code"]] = {"name": P.uname(u, lang), "full": P.ufull(u, lang)}
        out["pages"]["units"][u["code"]] = P.unit_path(u["code"], lang)
        for nt in u.get("notes") or []:
            out["notes"][nt] = P.note_text(nt, lang)
    for s in P.STATES:
        out["names"]["regions"][s["fips"]] = {"name": P.rname(s, lang), "full": P.rfull(s, lang)}
        out["pages"]["regions"][s["fips"]] = P.region_path(s["fips"], lang)
        for nt in s.get("notes") or []:
            out["notes"][nt] = P.note_text(nt, lang)
    for b in P.U.get("baku_districts") or []:
        out["names"]["baku"][b["name"]] = (b["name"] if lang == "tr" else P.RU_BAKU[b["name"]] if lang == "ru"
                                           else re.sub(r"\s+district$", "", b["name_en"], flags=re.I))
    for az, tx in RIVERS.items():
        out["names"]["rivers"][az] = tx[i]
    for kind, rows in TABLES.items():
        out["tables"][kind] = {str(k): {"name": v[i][0], **({"rule": v[i][1]} if v[i][1] else {})} for k, v in rows.items()}
    out["tables"]["notes"] = {k: v[i] for k, v in TABLE_NOTES.items()}
    for lens in LENSES["lenses"]:
        out["lenses"][lens["id"]] = lens_texts(lens, lang)
    for g in LENSES.get("groups") or []:
        out["groups"][g["id"]] = GROUPS.get(g["id"], (g["name"],) * len(LANGS))[i]
    vint = LENSES.get("vintage", "")
    out["vintage"] = re.sub(r"\d\d\.\d\d\.\d{4}", lambda m: date(m.group(0), lang), vint).replace(", ", "，" if lang == "zh" else ", ")
    for s in SRC:
        tx = source_texts(s, i)
        if not tx:
            print(f"  warning: source {s['id']!r} has no {lang} text")
            continue
        title, pub, lic, vin, desc = tx
        out["sources"][s["id"]] = {"title": title, "publisher": pub, "license": lic, "vintage": vin, "description": desc,
                                   "used_for": [USED.get(x, (x,) * len(LANGS))[i] for x in s.get("used_for") or []]}
    b = P.BOUND
    if b:
        out["boundaries"] = {"publisher": ETSN_PUB[i], "short": ("Ministry of Ecology and Natural Resources", "Ekoloji ve Doğal Kaynaklar Bakanlığı",
                                                                "生态与自然资源部", "Министерство экологии и природных ресурсов")[i],
                             "date": date(b.get("date") or "", lang)}
    out["date"] = date(DSK_DATE, lang)
    return out


def ui_file(lang):
    if lang == "ru":
        d = {r[0]: RU[r[0]] for r in UI}
    else:
        i = ("en", "tr", "zh").index(lang) + 1
        d = {r[0]: r[i] for r in UI}
    body = json.dumps(d, ensure_ascii=False, indent=1)
    return (f"// CenPo map interface, {P.LANG_NAME[lang]}: Azerbaijani source text → translation.\n"
            f"// Generated by pipeline/build_i18n.py from pipeline/i18n_ui.py; edit the table there, not this file.\n"
            f"export default {body};\n")


def main():
    check_lenses()
    check_ui(WEB)
    for s in SRC:
        seen = SOURCE_AZ_SEEN.get(s["id"])
        if seen and seen not in s.get("description", ""):
            print(f"  warning: the Azerbaijani description of source {s['id']!r} changed; check its translations")
    (WEB / "js" / "i18n").mkdir(exist_ok=True)
    (DATA / "i18n").mkdir(exist_ok=True)
    for lang in LANGS:
        (WEB / "js" / "i18n" / f"{lang}.js").write_text(ui_file(lang), encoding="utf-8")
        (DATA / "i18n" / f"{lang}.json").write_text(json.dumps(data_file(lang), ensure_ascii=False, separators=(",", ":")) + "\n",
                                                    encoding="utf-8")
    print(f"i18n: {len(UI)} interface strings, data texts for {', '.join(LANGS)}")


if __name__ == "__main__":
    main()
