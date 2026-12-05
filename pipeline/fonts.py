"""Brand fonts served from cenpo.com itself: web/fonts/*.woff2 and web/fonts/fonts.css.

A stylesheet from fonts.googleapis.com blocks the first paint and the map's scripts until it answers; where Google is
slow or blocked (some networks, mainland China) the page stayed blank for about 30 seconds. The same faces are copied
from the Fontsource packages (the Google Fonts files, SIL Open Font License 1.1) and served from our own origin.

Only the faces the site uses, and only the Latin, Latin Extended (Ə, ş, ğ, ₼) and Cyrillic subsets: the browser
downloads a subset only when the page has a character in its unicode-range. Chinese keeps Noto Sans SC from Google,
loaded without blocking (the system's PingFang SC or Microsoft YaHei shows meanwhile).

    npm i --prefix build @fontsource/montserrat@5.1.0 @fontsource/ibm-plex-sans@5.1.0 @fontsource/ibm-plex-mono@5.1.0
    python3 -I pipeline/fonts.py web
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "build" / "node_modules" / "@fontsource"
# package, CSS family name, (weight, style) pairs the app (web/css) and the pages (web/assets) use
FACES = [
    ("montserrat", "Montserrat", [(500, "normal"), (600, "normal"), (700, "normal")]),
    ("ibm-plex-sans", "IBM Plex Sans", [(400, "normal"), (500, "normal"), (600, "normal"), (500, "italic")]),
    ("ibm-plex-mono", "IBM Plex Mono", [(400, "normal"), (500, "normal")]),
]
SUBSETS = ("latin", "latin-ext", "cyrillic", "cyrillic-ext")
BLOCK = re.compile(r"/\* (?P<id>[a-z0-9-]+) \*/\s*@font-face\s*\{(?P<body>[^}]*)\}")


def faces(pkg: str, weight: int, style: str):
    """(file stem, unicode-range) for each wanted subset, from Fontsource's CSS for this weight and style."""
    css = (SRC / pkg / f"{weight}{'-italic' if style == 'italic' else ''}.css").read_text(encoding="utf-8")
    for m in BLOCK.finditer(css):
        stem = m.group("id")  # montserrat-latin-ext-700-normal
        subset = stem[len(pkg) + 1:].rsplit("-", 2)[0]
        if subset not in SUBSETS:
            continue
        rng = re.search(r"unicode-range:\s*([^;]+);", m.group("body"))
        yield stem, subset, rng.group(1).strip() if rng else None


def main(web: Path):
    if not SRC.exists():
        raise SystemExit(f"fonts.py: {SRC} is missing; run the npm command in this file's docstring first")
    out = web / "fonts"
    out.mkdir(exist_ok=True)
    rules, files = [], set()
    for pkg, family, styles in FACES:
        version = __import__("json").loads((SRC / pkg / "package.json").read_text())["version"]
        for weight, style in styles:
            for stem, subset, rng in sorted(faces(pkg, weight, style), key=lambda f: SUBSETS.index(f[1])):
                shutil.copyfile(SRC / pkg / "files" / f"{stem}.woff2", out / f"{stem}.woff2")
                files.add(f"{stem}.woff2")
                rules.append(f"/* {stem} (Fontsource {version}) */\n@font-face {{\n  font-family: \"{family}\";\n"
                             f"  font-style: {style};\n  font-weight: {weight};\n  font-display: swap;\n"
                             f"  src: url(\"{stem}.woff2\") format(\"woff2\");\n" + (f"  unicode-range: {rng};\n" if rng else "") + "}")
        shutil.copyfile(SRC / pkg / "LICENSE", out / f"OFL-{pkg}.txt")
    for old in out.glob("*.woff2"):  # faces no longer used
        if old.name not in files:
            old.unlink()
    head = ("/* CenPo brand fonts, served from cenpo.com (pipeline/fonts.py writes this file).\n"
            "   Montserrat, IBM Plex Sans and IBM Plex Mono: SIL Open Font License 1.1 (OFL-*.txt in this folder). */\n\n")
    (out / "fonts.css").write_text(head + "\n\n".join(rules) + "\n", encoding="utf-8")
    size = sum((out / f).stat().st_size for f in files)
    print(f"fonts: {len(files)} files, {size / 1024:.0f} KB, {len(rules)} @font-face rules")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "web").resolve())
