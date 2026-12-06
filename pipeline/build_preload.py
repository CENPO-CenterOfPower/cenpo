"""Writes <link rel=modulepreload> for every JS module reachable from main.js, and preload for the data files the map needs at
start, into web/index.html (between the PRELOAD markers). The browser then fetches all of them at once instead of discovering
imports one level at a time. Run after changing the JS modules; pipeline/tests/test_data.py fails if the list is stale.

run: python3 -I pipeline/build_preload.py web
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

IMPORT = re.compile(r'''(?:import|export)\s[^'"`;]*?from\s*['"](\.[^'"]+)['"]|import\s*['"](\.[^'"]+)['"]''')
DATA = ["world", "cities", "nation", "lenses", "sources", "states", "units"]
START, END = "<!-- PRELOAD:start -->", "<!-- PRELOAD:end -->"


def modules(web: Path) -> list[str]:
    seen: list[str] = []
    web = web.resolve()
    todo = [web / "js" / "main.js"]
    while todo:
        f = todo.pop(0)
        rel = f.relative_to(web).as_posix()
        if rel in seen:
            continue
        seen.append(rel)
        for m in IMPORT.finditer(f.read_text(encoding="utf-8")):
            todo.append((f.parent / (m.group(1) or m.group(2))).resolve())
    return seen


def block(web: Path) -> str:
    lines = [START]
    lines += [f'<link rel="modulepreload" href="{m}">' for m in modules(web)]
    lines += [f'<link rel="preload" as="fetch" href="data/{d}.json" crossorigin>' for d in DATA]
    lines.append(END)
    return "\n".join(lines)


def main(web: Path) -> None:
    p = web / "index.html"
    s = p.read_text(encoding="utf-8")
    new = block(web)
    if START in s:
        s = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: new, s, flags=re.S)
    else:
        s = s.replace('  <script type="module" src="js/main.js"></script>', new + '\n  <script type="module" src="js/main.js"></script>', 1)
    p.write_text(s, encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "web"))
