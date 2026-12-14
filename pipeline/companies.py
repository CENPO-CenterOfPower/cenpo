"""B2B company profiles: the companies on two official lists that have an open website of their own.

The two lists: the largest winners of public contracts on etender.gov.az (CenPo arithmetic on the portal's public contract list, see
procurement.py) and the 100 largest taxpayers of 2025 (State Tax Service list, see taxpayers.py). The 190 names on the two lists were
looked up on the open web on 2026-12-14/15. A company is profiled only when its own site (or an official group or state page) was
found; the 51 without one are not shown at all (decision of 15.12.2026).

Each profile says what the company's own site says (activity, contacts), and nothing the site does not say. Every row carries one of
two labels: confirmed (the site names the company or its legal form) or probable (the name matches but the legal form, the page or the
exact entity could not be confirmed). The ranks come from the official lists and are never renumbered, so gaps are expected. No person
is named: no directors, no natural-person suppliers, no personal e-mail addresses. CenPo has not checked what a company says about
itself; the file is declared-level text beside state figures, each kept apart.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SRC = Path(__file__).resolve().parent / "companies_2026.json"
CONFIDENCE = ("confirmed", "probable")
# Only company mailboxes: a generic name or one of the two official corporate boxes listed here; never a person's address.
EMAIL_OK = re.compile(r"^(info|office|contact|sales\.office|mail|hello|bank|caspian\.geo|reception|export|customer\.care|office\.azerigas)@[a-z0-9.-]+\.[a-z]{2,}$")


def build() -> dict:
    raw = json.loads(SRC.read_text(encoding="utf-8"))
    rows = raw["companies"]
    ids = [r["id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate company id"
    for r in rows:
        assert r["confidence"] in CONFIDENCE, (r["id"], "only confirmed or probable companies are published")
        assert r.get("site") and r["site"].startswith(("http://", "https://")), (r["id"], "a profile needs an own site")
        assert "tender" in r or "tax" in r, (r["id"], "on neither list")
        if r.get("email"):
            assert EMAIL_OK.match(r["email"]), (r["id"], "e-mail looks personal", r["email"])
    tender = sorted((r for r in rows if "tender" in r), key=lambda r: r["tender"]["rank"])
    tax = sorted((r for r in rows if "tax" in r), key=lambda r: r["tax"]["rank"])
    both = [r for r in rows if "tender" in r and "tax" in r]
    return {
        "collected_on": raw["collected_on"],
        "counts": {"profiles": len(rows), "confirmed": sum(r["confidence"] == "confirmed" for r in rows),
                   "probable": sum(r["confidence"] == "probable" for r in rows), "tender": len(tender), "tax": len(tax), "both": len(both)},
        "companies": rows,
    }
