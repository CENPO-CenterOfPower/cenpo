#!/usr/bin/env python3
"""Builds the AZ-Fakt dataset (datasets/az-fakt/): python3 -I pipeline/build_azfakt.py

AZ-Fakt: official Azerbaijani place names and official statistics, as an open dataset and a question set for checking how well
language models know Azerbaijan. Nothing is invented and nothing is estimated: every row comes from a file already in this
repository (ETSN place list, DSK figures as published on cenpo.com), and every question carries its source.
  places.csv  4 589 settlements: official names (AZ, EN, RU), kind, district, coordinates (ETSN, CC BY, 22.07.2025)
  units.csv   75 cities and districts: names, economic region, population, area, wage, unemployment (official figures only)
  qa.jsonl    questions with one checked answer each, in Azerbaijani and English
  manifest.json  sha256 of every file
"""
import csv, hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "datasets" / "az-fakt"
VERSION = "1.1.0"

SRC = {
    "etsn": ("ETSN, Geodeziya və Kartoqrafiya Agentliyi (opendata.az), 22.07.2025",
             "https://opendata.az/@azerbaycan-respublikasinin-ekologiya-ve-tebii-servetler-nazirliyi/azerbaycanin-seherleri-ve-inzibati-erazi-vahidleri",
             "CC BY"),
    "dsk24": ("DSK, ərazi və əhali, cədvəl 2.4, 01.01.2026", "https://www.stat.gov.az/source/demoqraphy/ap/", "DSK-nın istifadə şərtləri, mənbə göstərilməklə"),
    "wage": ("DSK açıq data, DT_AB_080, 2025", "https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AB_080&lang=az", "CC0"),
    "unemp": ("DSK açıq data, DT_AB_076, 2025", "https://www.azstat.gov.az/AsisOpenDataApi/data?table_id=DT_AB_076&lang=az", "CC0"),
    "decree": ("Prezidentin 07.07.2021 tarixli Fərmanı", "https://www.taxes.gov.az/az/post/1447", "Rəsmi sənəd"),
}
KIND_EN = {"şəhər": "city", "qəsəbə": "settlement", "kənd": "village"}


def write_csv(path, header, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def num(s):
    f = float(s)
    return int(f) if f == int(f) else f


def main():
    geo = json.loads((ROOT / "data_raw" / "etsn" / "azrbaycann_hrlri_v_inzibati_razi_vahidlri.geojson").read_text(encoding="utf-8"))
    places = []
    for f in geo["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"][:2]
        places.append([p["OBJECTID"], p["ID"] or "", p["PARENT_ID"] or "", p["NAME_AZ"], p["NAME"], p["Name_Ru"], p["TYPE_AZ"], KIND_EN[p["TYPE_AZ"]],
                       p["STATE_AZ"], p["STATE"], f"{lat:.6f}", f"{lon:.6f}"])
    places.sort(key=lambda r: int(r[0]))  # OBJECTID: ETSN's own ID is missing for Baku city and repeated for two places
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "places.csv", ["object_id", "etsn_id", "district_id", "name_az", "name_en", "name_ru", "kind_az", "kind_en", "district_az", "district_en", "lat", "lon"], places)

    units = list(csv.DictReader((ROOT / "web" / "data" / "cenpo-units.csv").open(encoding="utf-8")))
    rows = []
    for u in units:
        shared = u["nakhchivan_total"] == "1"  # Nakhchivan's 8 units carry one figure for the whole republic
        rows.append([u["code"], u["name_az"], u["name_en"], u["name_ru"], u["kind"], u["region_code"], u["region_az"], u["region_en"],
                     u["population_2026"], u["population_2019"], u["area_km2"],
                     "" if shared else u["wage_2025_azn"], "" if shared else u["unemployment_2025_pct"]])
    write_csv(OUT / "units.csv", ["code", "name_az", "name_en", "name_ru", "kind", "region_code", "region_az", "region_en",
                                  "population_2026", "population_2019", "area_km2", "wage_2025_azn", "unemployment_2025_pct"], rows)

    qa = []

    def add(kind, qaz, qen, ans, atype, unit, src, asof, ans_en=None):
        n = SRC[src]
        row = {"id": f"azfakt-{len(qa) + 1:04d}", "type": kind, "question_az": qaz, "question_en": qen, "answer": str(ans), "answer_type": atype,
               "unit": unit, "as_of": asof, "source": {"name": n[0], "url": n[1]}, "license": n[2], "tag": "official"}
        if ans_en:  # the same answer in English, accepted too (a model asked in English may name the region in English)
            row["answer_en"] = ans_en
        qa.append(row)

    for u in units:
        az, en = u["name_az"], u["name_en"]
        shared = u["nakhchivan_total"] == "1"
        add("population", f"{az} üzrə əhalinin sayı 01.01.2026-a neçə nəfərdir (DSK)?", f"What was the population of {en} on 1 January 2026 (DSK)?",
            num(u["population_2026"]), "number", "people", "dsk24", "2026-01-01")
        add("area", f"{az} ərazisi neçə kvadratkilometrdir (DSK)?", f"What is the area of {en} in square kilometres (DSK)?",
            num(u["area_km2"]), "number", "km2", "dsk24", "2026-01-01")
        add("economic_region", f"{az} hansı iqtisadi rayona daxildir?", f"Which economic region is {en} part of?",
            u["region_az"], "text", "", "decree", "2021-07-07", u["region_en"])
        if not shared and u["wage_2025_azn"]:
            add("wage", f"{az} üzrə 2025-ci ildə orta aylıq nominal əmək haqqı neçə manatdır (DSK)?", f"What was the average monthly nominal wage in {en} in 2025, in manat (DSK)?",
                num(u["wage_2025_azn"]), "number", "AZN", "wage", "2025")
        if not shared and u["unemployment_2025_pct"]:
            add("unemployment", f"{az} üzrə 2025-ci ildə işsizlik səviyyəsi neçə faizdir (DSK)?", f"What was the unemployment rate in {en} in 2025, in percent (DSK)?",
                num(u["unemployment_2025_pct"]), "number", "percent", "unemp", "2025")

    # rankings, only where the top value is unique
    def top(col, shared_ok):
        vals = [(float(u[col]), u) for u in units if u[col] != "" and (shared_ok or u["nakhchivan_total"] != "1")]
        vals.sort(key=lambda x: -x[0])
        assert vals[0][0] > vals[1][0], col
        return vals[0][1]
    for col, kind, qaz, qen, src, asof, shared_ok in [
        ("population_2026", "ranking", "01.01.2026-a ən çox əhalisi olan şəhər və ya rayon hansıdır (DSK)?", "Which city or district had the largest population on 1 January 2026 (DSK)?", "dsk24", "2026-01-01", True),
        ("area_km2", "ranking", "Ərazisi ən böyük şəhər və ya rayon hansıdır (DSK)?", "Which city or district has the largest area (DSK)?", "dsk24", "2026-01-01", True),
        ("density", "ranking", "Əhali sıxlığı ən yüksək şəhər və ya rayon hansıdır (DSK, 01.01.2026)?", "Which city or district has the highest population density (DSK, 1 January 2026)?", "dsk24", "2026-01-01", True),
        ("wage_2025_azn", "ranking", "2025-ci ildə orta aylıq nominal əmək haqqı ən yüksək olan şəhər və ya rayon hansıdır (Naxçıvan MR-in vahidləri xaric, DSK)?",
         "Which city or district had the highest average monthly nominal wage in 2025 (excluding the units of Nakhchivan AR, DSK)?", "wage", "2025", False),
    ]:
        t = top(col, shared_ok)
        add(kind, qaz, qen, t["name_az"], "text", "", src, asof, t["name_en"])

    # places
    by_district = defaultdict(Counter)
    for r in places:
        by_district[r[8]][r[6]] += 1
    names = Counter((r[3], r[8]) for r in places)
    for d in sorted(by_district):
        add("village_count", f"ETSN siyahısında {d} rayonunda (və ya şəhərində) neçə kənd var?", f"How many villages does the ETSN list give for {next(r[9] for r in places if r[8] == d)}?",
            by_district[d]["kənd"], "number", "villages", "etsn", "2025-07-22")
    uniq = [r for r in places if names[(r[3], r[8])] == 1 and r[4] and r[5]]
    uniq.sort(key=lambda r: hashlib.sha256(str(r[0]).encode()).hexdigest())  # fixed, reproducible pick
    for r in uniq[:150]:
        add("place_name_en", f"{r[8]} rayonundakı \"{r[3]}\" ({r[6]}) yaşayış məntəqəsinin rəsmi ingiliscə adı nədir (ETSN)?",
            f"What is the official English name of the {r[7]} \"{r[3]}\" in {r[9]} district (ETSN)?", r[4], "text", "", "etsn", "2025-07-22")
    for r in uniq[150:300]:
        add("place_name_ru", f"{r[8]} rayonundakı \"{r[3]}\" ({r[6]}) yaşayış məntəqəsinin rəsmi rusca adı nədir (ETSN)?",
            f"What is the official Russian name of the {r[7]} \"{r[3]}\" in {r[9]} district (ETSN)?", r[5], "text", "", "etsn", "2025-07-22")

    with (OUT / "qa.jsonl").open("w", encoding="utf-8", newline="") as f:
        for q in qa:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")

    files = ["places.csv", "units.csv", "qa.jsonl"]
    man = {"name": "AZ-Fakt", "version": VERSION, "files": {n: {"sha256": sha(OUT / n), "bytes": (OUT / n).stat().st_size} for n in files},
           "counts": {"places": len(places), "units": len(units), "questions": len(qa), "by_type": dict(Counter(q["type"] for q in qa))}}
    (OUT / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(man["counts"], ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
