"""Download the pipeline's raw inputs listed in data/manifest.json and check each file's sha256.

usage: python3 pipeline/fetch_raw.py [--base URL] [--only ne,nasa]

  --base  where the files are served (default: the manifest's base_url, the repo's GitHub release raw-v1,
          https://github.com/CENPO-CenterOfPower/cenpo/releases/download/raw-v1); each file is fetched from
          <base>/<asset>, so any mirror that serves the same asset names works
  --only  comma-separated top folders to fetch (ne, nasa, etopo10, geonames, dsk, gb)

Files already in data_raw/ with the right hash are skipped. A download whose hash differs from the manifest is
deleted and reported: the pipeline only ever runs on the exact bytes the manifest names.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    man = json.load(open(ROOT / "data" / "manifest.json", encoding="utf-8"))
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", default=man["base_url"])
    ap.add_argument("--only")
    a = ap.parse_args()
    only = set(a.only.split(",")) if a.only else None
    bad = 0
    for f in man["files"]:
        if only and f["path"].split("/")[0] not in only:
            continue
        dest = ROOT / "data_raw" / f["path"]
        if dest.exists() and sha256(dest) == f["sha256"]:
            print(f"ok    {f['path']}")
            continue
        url = f"{a.base.rstrip('/')}/{f['asset']}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_suffix(dest.suffix + ".part")
        print(f"get   {f['path']} ({f['bytes'] / 1e6:.1f} MB) ← {url}")
        try:
            with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as out:
                while chunk := r.read(1 << 20):
                    out.write(chunk)
        except OSError as e:
            print(f"FAIL  {f['path']}: {e}")
            tmp.unlink(missing_ok=True)
            bad += 1
            continue
        if sha256(tmp) != f["sha256"]:
            print(f"FAIL  {f['path']}: sha256 manifestlə üst-üstə düşmür, fayl silindi")
            tmp.unlink()
            bad += 1
            continue
        tmp.replace(dest)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
