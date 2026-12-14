"""Where a public buyer is: the place named in its own announcements' address field, else the place its name starts with.

Usage: python3 pipeline/buyer_geo.py <buyers-draft.json> <buyer-addresses.json>   (both from the collector, stats/*.mjs)
Writes pipeline/buyer_places.json: {buyer id: {"place": "Bakı", "basis": "address" | "name"}}; a buyer whose address has no city
and whose name has no place is left out (CenPo does not guess). This is the office's place, not where the money is spent:
buyers that serve several districts carry their own `districts` split in etender_buyers.json, taken from the tender names.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STREET = {"kucesi", "kuc", "prospekti", "pr", "yolu", "sosesi", "sose", "meydani", "ses"}
NOT_PLACE = {"dovlet", "beynelxalq", "texniki", "biznes", "sehiyye", "mehkemesi", "sirketi", "neft", "universiteti"}
MARK = {"rayonu", "rayon", "rayonunda", "rayonlarinda", "sheheri", "seheri", "seher", "seherinde", "seherinin", "mr", "sehri", "sh", "s",
        "qes", "qesebesi"}
COMPANY = re.compile(r"CƏMİYYƏTİ|MÜƏSSİSƏSİ|FİRMASI", re.I)


def fold(s: str) -> str:
    s = s.lower()
    for a, b in (("i̇", "i"), ("ə", "e"), ("ı", "i"), ("ö", "o"), ("ü", "u"), ("ş", "s"), ("ç", "c"), ("ğ", "g")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def main(draft: Path, addresses: Path) -> None:
    units = json.loads((HERE.parent / "web/data/units.json").read_text(encoding="utf-8"))
    place = {fold(u["name"]): u["name"] for u in units["units"]}
    place["baki"] = place["baku"] = "Bakı"
    place.update({fold(d["name"]): "Bakı" for d in units["baku_districts"]})
    ids = {x["rank"]: x["id"] for x in json.loads((HERE / "etender_buyers.json").read_text(encoding="utf-8"))["buyers"]}
    buyers = json.loads(draft.read_text(encoding="utf-8"))["buyers"]
    addr = {x["rank"]: x for x in json.loads(addresses.read_text(encoding="utf-8"))}

    def mentions(text, name_mode=False):
        toks = fold(text).split()
        out = []
        for i, w in enumerate(toks):
            p = place.get(w)
            nxt = toks[i + 1] if i + 1 < len(toks) else ""
            if not p or nxt in STREET:
                continue
            explicit = nxt in MARK or (name_mode and i == 0 and (nxt not in NOT_PLACE or w in ("baki", "gence", "naxcivan"))) \
                or (name_mode and i > 0 and toks[i - 1] == "ve")
            out.append((p, explicit))
        return out

    out = {}
    for b in buyers:
        names = list(dict.fromkeys(p for p, e in mentions(b["name"], True) if e))
        cand = collections.Counter()
        for a, n in addr[b["rank"]]["addresses"]:
            hs = mentions(a)
            ex = [p for p, e in hs if e] or [p for p, _ in hs[:1]]
            if ex:
                cand[ex[0]] += n
        eco = "iqtisadi rayon" in fold(b["name"]) or len(names) >= 2
        if eco:                                   # serves several districts: no single office place is claimed from the name
            if cand:
                out[ids[b["rank"]]] = {"place": cand.most_common(1)[0][0], "basis": "address"}
            continue
        if cand and (COMPANY.search(b["name"]) or not names):   # a company's name is a brand, its address is its place
            out[ids[b["rank"]]] = {"place": cand.most_common(1)[0][0], "basis": "address"}
        elif cand and names and cand.most_common(1)[0][0] != names[0]:
            out[ids[b["rank"]]] = {"place": cand.most_common(1)[0][0], "basis": "address"}   # e.g. Laçın reconstruction office sits in Ağcabədi
        elif names:
            out[ids[b["rank"]]] = {"place": names[0], "basis": "name"}
        elif cand:
            out[ids[b["rank"]]] = {"place": cand.most_common(1)[0][0], "basis": "address"}
    (HERE / "buyer_places.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    c = collections.Counter(v["place"] for v in out.values())
    print(len(out), "of", len(buyers), "buyers placed;", c.most_common(8))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
