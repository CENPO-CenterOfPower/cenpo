"""B2C data: the State Statistical Committee's household survey (2025) and the 2026 living minimum.

Household figures: DSK bulletin "Ev təsərrüfatları tədqiqatının əsas yekunları, 2025-ci il" (tables 3, 30 and 32), read on 2026-12-15.
Living minimum: the law "On the Subsistence Minimum for 2026" (AZERTAC and Trend reports). Average pension: State Social Protection Fund (report.az, 15 Jan 2026).
Every number below was copied from those sources; CenPo's own calculations are in build() and carry the 'estimate' tag.
"""
BULLETIN = "https://www.stat.gov.az/source/budget_households/az/bul/Bulleten_2025_IL.pdf"
LAW = "https://azertag.az/ru/xeber/zakon_azerbaidzhanskoi_respubliki__o_prozhitochnom_minimume_v_azerbaidzhanskoi_respublike_na_2026_god-3944339"
LAW2 = "https://www.trend.az/azerbaijan/society/4137323.html"
PENSION = "https://report.az/en/finance/sspf-average-monthly-pension-in-azerbaijan-rises-to-azn543"
READ_ON = "2026-12-15"
YEAR = 2025
AREAS = ("country", "urban", "rural")

INCOME = {"country": 388.93, "urban": 404.74, "rural": 370.04, "country_2024": 359.21}
SPEND = {"country": 384.43, "urban": 398.04, "rural": 368.16, "country_2024": 363.52}
# monthly per person, AZN: (country, urban, rural)
SOURCES = {
    "wages": (146.21, 184.57, 100.36),
    "self": (126.16, 98.26, 159.50),
    "property": (1.39, 1.78, 0.93),
    "transfers": (80.97, 84.53, 76.72),
    "pensions": (68.60, 74.76, 61.23),  # part of transfers
}
# share of consumer expenditure, %: (country, urban, rural), bulletin table 32
STRUCTURE = {
    "food": (42.9, 42.5, 43.4), "tobacco": (2.0, 2.0, 2.0), "clothing": (5.8, 5.7, 5.9), "utilities": (7.7, 7.6, 7.9),
    "household": (7.4, 7.4, 7.5), "health": (5.2, 5.3, 5.1), "transport": (7.0, 6.9, 7.1), "comm": (3.4, 3.7, 3.1),
    "recreation": (4.2, 4.3, 4.0), "education": (1.7, 1.8, 1.4), "restaurants": (7.3, 7.3, 7.3), "other": (5.4, 5.5, 5.3),
}
LIVING_MIN_2026 = {"average": 300, "working_age": 317, "pensioners": 245, "children": 260}
AVG_PENSION_2025 = {"azn": 543, "pensioners": 1098651, "note": "labour pensioners; State Social Protection Fund"}


def build(nation_income_pc=None):
    for i, a in enumerate(AREAS):  # integrity: shares add to 100, sources never exceed the total
        assert abs(sum(v[i] for v in STRUCTURE.values()) - 100) < 0.11, a
        listed = sum(SOURCES[k][i] for k in ("wages", "self", "property", "transfers"))
        assert listed < (INCOME[a]) and INCOME[a] - listed < 60, a
        assert SOURCES["pensions"][i] <= SOURCES["transfers"][i]
    other = {a: round(INCOME[a] - sum(SOURCES[k][i] for k in ("wages", "self", "property", "transfers")), 2) for i, a in enumerate(AREAS)}
    per_person = {k: round(v[0] / 100 * SPEND["country"], 1) for k, v in STRUCTURE.items()}
    return {
        "year": YEAR, "read_on": READ_ON,
        "income_per_person_month": INCOME, "spend_per_person_month": SPEND,
        "income_sources_per_person_month": {k: dict(zip(AREAS, v)) for k, v in SOURCES.items()},
        "income_other_estimate": other,
        "spend_structure_pct": {k: dict(zip(AREAS, v)) for k, v in STRUCTURE.items()},
        "spend_per_person_by_category_estimate": per_person,
        "living_minimum_2026": LIVING_MIN_2026, "average_pension_2025": AVG_PENSION_2025,
        "population_income_per_person_estimate_unit_pages": nation_income_pc,
        "tags": {"official": "income, spending, structure, living minimum, pension: copied from the sources",
                 "estimate": "income_other_estimate, spend_per_person_by_category_estimate: CenPo calculations"},
        "sources": {"bulletin": BULLETIN, "living_minimum": [LAW, LAW2], "pension": PENSION},
        "note": "Household survey, 10,510 households per quarter (DSK). Income is cash income per person; it is not the 'population income' used on city and district pages.",
    }
