"""The 100 largest buyers of public contracts on etender.gov.az (by contract amount, 2024 to 12 December 2026).

pipeline/etender_buyers.json is the aggregate that CenPo's collector script produced from the portal's public contract list
(the portal's public contract list read on 13.12.2026 and filtered to 2024-2026; stats/build-buyers.mjs). This module checks it and shapes it for the pages. Rules the pages repeat:
AZN contracts only; incomplete rows and zero or negative amounts left out; single contracts of 1 bn AZN and above kept out; contracts
whose amount is 30-100.5 times the estimate of their own announcement (a probable qepik/manat recording error) are counted at one
hundredth ("CenPo's calculation", never an official figure); natural-person suppliers are counted, never named, and no tax number
leaves the collector. Everything here is CenPo arithmetic on rows the portal itself publishes, so it is tagged as an estimate.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent / "etender_buyers.json"
PLACES = Path(__file__).resolve().parent / "buyer_places.json"
UNITS = Path(__file__).resolve().parent.parent / "web" / "data" / "units.json"
PORTAL = "https://etender.gov.az/"
TYPES = ["open", "single", "quote", "direct", "other"]
PERSON = re.compile(r"(?<![^\W\d_])(oğlu|qızı|oglu|qizi)(?![^\W\d_])", re.I)


def build() -> dict:
    d = json.loads(SRC.read_text(encoding="utf-8"))
    b = d["buyers"]
    assert len(b) == 100 and [x["rank"] for x in b] == list(range(1, 101)), "expected the 100 largest buyers, ranked"
    assert len({x["id"] for x in b}) == 100, "duplicate buyer id"
    for x in b:
        assert set(x["types"]) <= set(TYPES), x["id"]
        assert abs(sum(t["million_azn"] for t in x["types"].values()) - x["million_azn"]) < 0.5, (x["id"], "methods do not add up")
        assert abs(sum(x["years"].values()) - x["million_azn"]) < 0.5, (x["id"], "years do not add up")
        for s in x["top_suppliers"]:
            assert not PERSON.search(s["name"]), (x["id"], "a natural person among the named suppliers", s["name"])
            assert "company_id" not in s or re.fullmatch(r"[a-z0-9-]+", s["company_id"]), (x["id"], "bad company_id", s.get("company_id"))
        assert len({s.get("company_id") or s["name"] for s in x["top_suppliers"]}) == len(x["top_suppliers"]), (x["id"], "a supplier is listed twice")
    # where each buyer's office is (pipeline/buyer_geo.py) and which districts the multi-district reconstruction bodies name in their tenders
    unit_names = {u["name"] for u in json.loads(UNITS.read_text(encoding="utf-8"))["units"]}
    places = json.loads(PLACES.read_text(encoding="utf-8"))
    by_id = {x["id"]: x for x in b}
    assert set(places) <= set(by_id), "buyer_places.json names an unknown buyer"
    agg: dict[str, dict] = {}
    for x in b:
        o = places.get(x["id"])
        if o:
            assert o["place"] in unit_names and o["basis"] in ("address", "name"), (x["id"], o)
            x["office"] = o
            e = agg.setdefault(o["place"], {"place": o["place"], "buyers": 0, "contracts": 0, "million_azn": 0.0})
            e["buyers"] += 1
            e["contracts"] += x["contracts"]
            e["million_azn"] = round(e["million_azn"] + x["million_azn"], 2)
        if "districts" in x:
            assert abs(sum(v["million_azn"] for v in x["districts"].values()) - x["million_azn"]) < 0.5, (x["id"], "districts do not add up")
            assert all(k.startswith("(") or k in unit_names for k in x["districts"]), (x["id"], "unknown district", list(x["districts"]))
    top = sum(x["million_azn"] for x in b)
    d["by_place"] = sorted(agg.values(), key=lambda e: -e["million_azn"])
    for e in d["by_place"]:
        e["share_pct"] = round(100 * e["million_azn"] / top, 1)
    unplaced = [x for x in b if "office" not in x]
    d["unplaced"] = {"buyers": len(unplaced), "million_azn": round(sum(x["million_azn"] for x in unplaced), 2), "share_pct": round(100 * sum(x["million_azn"] for x in unplaced) / top, 1)}
    served: dict[str, list] = {}
    for x in b:
        for k, v in (x.get("districts") or {}).items():
            if not k.startswith("("):
                served.setdefault(k, []).append({"buyer_id": x["id"], "name": x["name"], "contracts": v["contracts"], "million_azn": v["million_azn"]})
    d["served"] = {k: sorted(v, key=lambda e: -e["million_azn"]) for k, v in sorted(served.items())}
    d["top100_million_azn"] = round(sum(x["million_azn"] for x in b), 2)
    d["top100_share_pct"] = round(100 * d["top100_million_azn"] / d["meta"]["total_million_azn"], 1)
    return d
