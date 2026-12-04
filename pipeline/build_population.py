"""Parse the State Statistics Committee table 2.4 (territory, population, density by economic regions and
administrative units) into data_raw/dsk/dsk_units.json for build_rest.py.

usage: python3 -I build_population.py <2_4en.xls> <out json>

Source: https://www.stat.gov.az/source/demoqraphy/ap/en/2_4en.xls (DSK; population at the beginning of 2026 and
the 2019 census, thousand persons; territory thousand km², islands included).
"""
from __future__ import annotations

import json
import re
import sys

import xlrd

SRC, OUT = sys.argv[1], sys.argv[2]

# DSK English name → unit code (ISO 3166-2:AZ where it exists). "CP-AGD": Ağdərə rayonu, re-established in 2023,
# has no ISO code; CenPo uses an internal one.
NAME_TO_CODE = {
    "Baku city - total": "AZ-BA",
    "Nakhchivan city": "AZ-NV", "Babak district": "AZ-BAB", "Julfa district": "AZ-CUL", "Kangarli district": "AZ-KAN",
    "Ordubad district": "AZ-ORD", "Sadarak district": "AZ-SAD", "Shahbuz district": "AZ-SAH", "Sharur district": "AZ-SAR",
    "Sumgayit city": "AZ-SM", "Absheron district": "AZ-ABS", "Khizi district": "AZ-XIZ",
    "Aghsu district": "AZ-AGU", "Ismayilli district": "AZ-ISM", "Gobustan district": "AZ-QOB", "Shamakhi district": "AZ-SMI",
    "Ganja city": "AZ-GA", "Naftalan city": "AZ-NA", "Dashkasan district": "AZ-DAS", "Goranboy district": "AZ-GOR",
    "Goygol district": "AZ-GYG", "Samukh district": "AZ-SMX",
    "Khankandi city": "AZ-XA", "Aghjabadi district": "AZ-AGC", "Aghdam district": "AZ-AGM", "Aghdara district": "CP-AGD",
    "Barda district": "AZ-BAR", "Fuzuli district": "AZ-FUZ", "Khojaly district": "AZ-XCI", "Khojavand district": "AZ-XVD",
    "Shusha district": "AZ-SUS", "Tartar district": "AZ-TAR",
    "Aghstafa region": "AZ-AGA", "Gadabay region": "AZ-GAD", "Gazakh region": "AZ-QAZ", "Shamkir region": "AZ-SKR",
    "Tovuz region": "AZ-TOV",
    "Khachmaz district": "AZ-XAC", "Guba district": "AZ-QBA", "Gusar district": "AZ-QUS", "Siyazan district": "AZ-SIY",
    "Shabran district": "AZ-SBN",
    "Astara district": "AZ-AST", "Jalilabad district": "AZ-CAL", "Lerik district": "AZ-LER", "Lankaran district": "AZ-LAN",
    "Masalli district": "AZ-MAS", "Yardimli district": "AZ-YAR",
    "Mingachevir city": "AZ-MI", "Aghdash district": "AZ-AGS", "Goychay district": "AZ-GOY", "Kurdamir district": "AZ-KUR",
    "Ujar district": "AZ-UCA", "Yevlakh district": "AZ-YEV", "Zardab district": "AZ-ZAR",
    "Beylagan district": "AZ-BEY", "Imishli district": "AZ-IMI", "Saatli district": "AZ-SAT", "Sabirabad district": "AZ-SAB",
    "Balakan district": "AZ-BAL", "Gakh district": "AZ-QAX", "Gabala district": "AZ-QAB", "Oghuz district": "AZ-OGU",
    "Shaki district": "AZ-SAK", "Zagatala district": "AZ-ZAQ",
    "Jabrayil district": "AZ-CAB", "Kalbajar district": "AZ-KAL", "Gubadli district": "AZ-QBI", "Lachin district": "AZ-LAC",
    "Zangilan district": "AZ-ZAN",
    "Shirvan city": "AZ-SR", "Bilasuvar district": "AZ-BIL", "Hajigabul district": "AZ-HAC", "Neftchala district": "AZ-NEF",
    "Salyan district": "AZ-SAL",
}
BAKU_DISTRICTS = {
    "Binagadi district": "Binəqədi", "Khatai district": "Xətai", "Khazar district": "Xəzər", "Garadagh district": "Qaradağ",
    "Narimanov district": "Nərimanov", "Nasimi district": "Nəsimi", "Nizami district": "Nizami", "Pirallahi district": "Pirallahı",
    "Sabunchu district": "Sabunçu", "Sabail district": "Səbail", "Surakhani district": "Suraxanı", "Yasamal district": "Yasamal",
}

sh = xlrd.open_workbook(SRC).sheet_by_index(0)


def num(v):
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip()
    if not s or s in ("...", "-", "–"):
        return None
    return float(s.replace(",", "."))


units, regions, baku = {}, [], []
nation = None
current_region = None
for r in range(sh.nrows):
    name = re.sub(r"\s+", " ", str(sh.cell_value(r, 1))).strip()
    if not name or name.startswith("including") or name.startswith("Names of") or name[0].isdigit():
        continue
    vals = [sh.cell_value(r, c) for c in range(2, 6)]
    if not any(str(v).strip() for v in vals):
        continue
    area, p19, p26, dens = (num(v) for v in vals)
    row = {"name_en": name, "area_km2": round(area * 1000, 1) if area is not None else None,
           "population_2019": round(p19 * 1000) if p19 is not None else None,
           "population": round(p26 * 1000) if p26 is not None else None,
           "density": round(dens, 1) if dens is not None else None}
    if name == "Republic of Azerbaijan":
        nation = row
    elif name in BAKU_DISTRICTS:
        baku.append({"name": BAKU_DISTRICTS[name], **row})
    elif name.endswith("total") and name != "Baku city - total":
        current_region = name
        regions.append(row)
    elif name in NAME_TO_CODE:
        code = NAME_TO_CODE[name]
        units[code] = {**row, "region_en": current_region if code != "AZ-BA" else "Baku"}
    else:
        raise SystemExit(f"unmapped row {r}: {name!r}")

missing = sorted(set(NAME_TO_CODE.values()) - set(units))
assert not missing, missing
tot = sum(u["population"] for u in units.values())
print(f"units {len(units)}; sum of unit populations {tot:,} vs national {nation['population']:,} (diff {tot - nation['population']:+,})")
reg_sum = sum(r_["population"] for r_ in regions) + units["AZ-BA"]["population"]
print(f"regions {len(regions)} + Baku: {reg_sum:,}")
bsum = sum(d["population"] for d in baku)
print(f"Baku districts {len(baku)}: {bsum:,} vs Baku {units['AZ-BA']['population']:,}")
out = {
    "vintage": "DSK, 01.01.2026", "date": "01.01.2026", "census": "2019",
    "source": "https://www.stat.gov.az/source/demoqraphy/ap/en/2_4en.xls",
    "table": "2.4. Territories, number and density of population by economic regions and administrative territorial units of the Republic of Azerbaijan",
    "nation": nation, "regions": regions, "units": units, "baku_districts": baku,
    "notes": ["Territory includes the areas of islands in the Caspian Sea.",
              "2019 census: with the exception of the population living in the occupied territories during the census."],
}
json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("wrote", OUT)
