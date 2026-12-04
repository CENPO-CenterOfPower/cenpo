"""List the UI strings the map app translates: every t("…") literal in web/js (and help.js / cpPanel.js tables that
reach t() through a variable). Used by build_i18n.py to check that each language has every string.

    python3 -I pipeline/i18n_keys.py web      # prints the keys, one JSON string per line
"""
import json
import re
import sys
from pathlib import Path

CALL = re.compile(r'(?<![\w$.])t\(\s*"((?:[^"\\]|\\.)*)"')
# strings that reach t() indirectly: help.js ROWS, cpPanel.js ECON_TOTALS, pedia.js page names, index.html markup
INDIRECT = {
    "js/app/help.js": re.compile(r'"((?:[^"\\]|\\.)*)"'),
}


def keys(web: Path):
    out = []
    for p in sorted((web / "js").rglob("*.js")):
        if "/i18n/" in p.as_posix():
            continue
        src = p.read_text(encoding="utf-8")
        out += [json.loads(f'"{m}"') for m in CALL.findall(src)]
        rel = p.relative_to(web).as_posix()
        if rel == "js/app/help.js":
            rows = src.split("const ROWS = [", 1)[1].split("\n];", 1)[0]
            out += [json.loads(f'"{m}"') for m in INDIRECT[rel].findall(rows) if re.search(r"[A-Za-zƏəİı]", m)]
        if rel == "js/ui/cpPanel.js":
            block = src.split("const ECON_TOTALS = [", 1)[1].split("];", 1)[0]
            out += [json.loads(f'"{m}"') for m in re.findall(r'"((?:[^"\\]|\\.)*)"', block) if m not in ("income", "trade", "investment")]
        if rel == "js/ui/pedia.js":
            out += re.findall(r'^\s{4}"([^"]+)": \(\) =>', src, flags=re.M)
    html = (web / "index.html").read_text(encoding="utf-8")
    for m in re.finditer(r"<(\w+)([^>]*)>", html):
        tag, attrs = m.group(1), m.group(2)
        if "data-i18n" not in attrs:
            continue
        a = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
        for name in (a.get("data-i18n-attr") or "").split(","):
            if name.strip() and a.get(name.strip()):
                out.append(a[name.strip()])
        if re.search(r"\sdata-i18n(\s|>|$)", attrs + " "):
            text = html[m.end():].split("<", 1)[0].strip()
            if text:
                out.append(text)
    seen, uniq = set(), []
    for k in out:
        if k not in seen and re.search(r"[^\W\d_]", k):
            seen.add(k)
            uniq.append(k)
    return uniq


if __name__ == "__main__":
    for k in keys(Path(sys.argv[1] if len(sys.argv) > 1 else "web")):
        print(json.dumps(k, ensure_ascii=False))
