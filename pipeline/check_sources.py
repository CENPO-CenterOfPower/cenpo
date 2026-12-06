#!/usr/bin/env python3
"""Source control for CenPo: python3 -I pipeline/check_sources.py [--online] [--max-age DAYS]

Offline (default, also safe in CI): checks pipeline/invest.json and web/data/sources.json for structure and staleness:
  every item has value, unit, year or date, a source name and https URL, five-language labels; a plan is never untagged;
  'checked' is not older than --max-age days (default 45); each source file has a retrieval date.
--online additionally asks every source URL (HEAD, then GET) and reports status; a site that refuses automated requests is
reported as 'unreachable', never as 'changed'. Exit code 1 if an error is found (warnings do not fail)."""
import argparse, datetime as dt, json, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("az", "en", "tr", "zh", "ru")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--max-age", type=int, default=45)
    a = ap.parse_args()
    err, warn, urls = [], [], {}
    inv = json.loads((ROOT / "pipeline" / "invest.json").read_text(encoding="utf-8"))
    today = dt.date.today()
    try:
        chk = dt.datetime.strptime(inv["checked"], "%d.%m.%Y").date()
        age = (today - chk).days
        if age > a.max_age:
            warn.append(f"invest.json: figures were checked {age} days ago ({inv['checked']}); re-check against the sources")
    except Exception:
        err.append("invest.json: 'checked' is missing or not DD.MM.YYYY")
    ids = set()
    for it in inv["items"]:
        i = it.get("id", "?")
        if i in ids:
            err.append(f"{i}: duplicate id")
        ids.add(i)
        if it.get("group") not in inv["groups"]:
            err.append(f"{i}: unknown group")
        if not isinstance(it.get("value"), (int, float)):
            err.append(f"{i}: value is not a number")
        if it.get("unit") not in inv["units"]:
            err.append(f"{i}: unknown unit")
        if not (it.get("year") or it.get("asof")):
            warn.append(f"{i}: no year or date (the page shows a dash)")
        if it.get("prev") and not it.get("prev_year"):
            err.append(f"{i}: prev without prev_year")
        for k in ("label", "detail"):
            miss = [l for l in LANGS if not (it.get(k) or {}).get(l)]
            if miss:
                err.append(f"{i}: {k} missing in {', '.join(miss)}")
        s = it.get("source") or {}
        if not s.get("name") or not str(s.get("url", "")).startswith("https://"):
            err.append(f"{i}: source needs a name and an https URL")
        else:
            urls.setdefault(s["url"], []).append(i)
        if it.get("year") and int(str(it["year"])[:4]) > today.year + 1:
            err.append(f"{i}: year {it['year']} is in the future")
        if int(str(it.get("year") or 0)[:4] or 0) > today.year and not it.get("plan"):
            err.append(f"{i}: a figure for {it['year']} must be tagged plan")
    lp = ROOT / "pipeline" / "layers.json"
    if lp.exists():
        lay = json.loads(lp.read_text(encoding="utf-8"))
        for s in [lay["industry"]["source"]] + lay["education"]["sources"]:
            urls.setdefault(s["url"], []).append("layers")
        try:
            age = (today - dt.datetime.strptime(lay["checked"], "%d.%m.%Y").date()).days
            if age > a.max_age:
                warn.append(f"layers.json: lists were checked {age} days ago ({lay['checked']}); re-check the official lists")
        except Exception:
            err.append("layers.json: 'checked' is missing or not DD.MM.YYYY")
        for n, u, k, ad in lay["education"]["items"]:
            if k not in ("state", "other", "private"):
                err.append(f"layers.json: {n}: unknown type {k}")
    wp = ROOT / "pipeline" / "laws.json"
    if wp.exists():
        law = json.loads(wp.read_text(encoding="utf-8"))
        try:
            age = (today - dt.datetime.strptime(law["checked"], "%d.%m.%Y").date()).days
            if age > a.max_age:
                warn.append(f"laws.json: register checked {age} days ago ({law['checked']}); open each official page again")
        except Exception:
            err.append("laws.json: 'checked' is missing or not DD.MM.YYYY")
        for it in law["items"]:
            if it["status"] not in ("inforce", "unchecked"):
                err.append(f"laws.json {it['id']}: unknown status {it['status']}")
            if not it["url"].startswith("https://"):
                err.append(f"laws.json {it['id']}: url must be https")
            urls.setdefault(it["url"], []).append("laws")
    sp = ROOT / "web" / "data" / "sources.json"
    if sp.exists():
        for s in json.loads(sp.read_text(encoding="utf-8")):
            for f in s.get("files", []):
                if not f.get("retrieved"):
                    err.append(f"sources.json {s['id']}: {f.get('file')} has no retrieval date")
                else:
                    age = (today - dt.date.fromisoformat(f["retrieved"])).days
                    if age > 120:
                        warn.append(f"sources.json {s['id']}: {f['file']} retrieved {age} days ago")
                urls.setdefault(f.get("url", ""), []).append(s["id"])
    urls.pop("", None)
    if a.online:
        for u, who in sorted(urls.items()):
            code = None
            req_url = u.split()[0]  # a range such as '<url of first table> … DT_BE_118' is requested by its first URL
            for m in ("HEAD", "GET"):
                try:
                    r = urllib.request.urlopen(urllib.request.Request(req_url, method=m, headers={"User-Agent": "CenPo-source-check/1.0 (+https://cenpo.com)"}), timeout=20)
                    code = r.status
                    break
                except urllib.error.HTTPError as e:
                    code = e.code
                except Exception as e:
                    code = type(e).__name__
            ok = code == 200
            print(f"{'ok ' if ok else 'ERR'} {code} {u} ({', '.join(who)})")
            if not ok:
                warn.append(f"{u}: {code} (unreachable is not the same as changed; check by hand)")
    for w in warn:
        print("WARN", w)
    for e in err:
        print("ERROR", e)
    print(f"{len(inv['items'])} figures, {len(urls)} source URLs, {len(err)} errors, {len(warn)} warnings")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    main()
