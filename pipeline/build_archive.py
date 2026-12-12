"""Data archive: when each public data file was first published and every time it changed.

    python3 -I pipeline/build_archive.py            # writes web/data/archive.json from the git history

Run it on a clean checkout of main (the history is read with `git log`; Cloudflare Pages builds are shallow, so the file
is committed instead of being built there). Every entry has the file's current sha256, first publication and last change
dates, and each change with its commit (a public GitHub link), so anyone can see which version of a number was online on
a given day and fetch that exact version from the repository.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "https://github.com/CENPO-CenterOfPower/cenpo"
SKIP = {"web/data/archive.json"}
MAX_HISTORY = 40


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout


def tracked_files() -> list[str]:
    out = git("ls-files", "web/data").splitlines()
    return sorted(p for p in out if p not in SKIP and p.endswith((".json", ".csv", ".jsonld")))


def history(path: str) -> list[dict]:
    rows = []
    for line in git("log", "--follow", "--format=%H|%aI|%s", "--", path).splitlines():
        h, when, subject = line.split("|", 2)
        subject = re.sub(r"\s*\(#\d+\)\s*$", "", subject).strip()
        pr = re.search(r"\(#(\d+)\)\s*$", line)
        rows.append({"date": when[:10], "commit": h[:8], "url": f"{REPO}/commit/{h}", "change": subject,
                     **({"pr": int(pr.group(1))} if pr else {})})
    return rows


def build() -> dict:
    dirty = [l for l in git("status", "--porcelain", "--", "web/data").splitlines() if not l.endswith("web/data/archive.json")]
    if dirty:
        sys.exit("web/data has uncommitted changes: commit them first, the archive reads the committed history")
    files = []
    for path in tracked_files():
        p = ROOT / path
        hist = history(path)
        files.append({
            "path": path[len("web"):], "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
            "first_published": hist[-1]["date"], "last_changed": hist[0]["date"], "versions": len(hist),
            "history": hist[:MAX_HISTORY],
        })
    return {
        "about": "When each CenPo data file was first published and every time it changed. Each change links to the exact commit; "
                 "the file as it was that day can be fetched from the repository at that commit.",
        "repository": REPO, "generated_from_commit": git("rev-parse", "--short=8", "HEAD").strip(), "files": files,
    }


if __name__ == "__main__":
    out = ROOT / "web" / "data" / "archive.json"
    out.write_text(json.dumps(build(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", out.relative_to(ROOT), len(json.loads(out.read_text())["files"]), "files")
