"""Central Bank of Azerbaijan: credit and deposit portfolio, rates, POS terminals and ATMs by city and district, October 2026.

Source: https://navigation.e-cbar.az/ (the Bank's macroeconomic navigation panel, "Dinamik xəritə"), read on 2026-12-10 by
selecting each of the 75 cities and districts on the map. Values were copied unchanged into data_raw/cbar/regional_banking_2026-10.csv.
Check: the 75 rows add up to the panel's national figures (credit 34,260,476 vs 34,260.5 million manat; deposits 19,094,831 vs
19,094.8 million manat; POS terminals 137,010 vs 136,993; ATMs 3,597 vs 3,596 - the last two differ slightly, the panel does not say why).
The panel does not state whether a portfolio is counted by the borrower's residence or by the bank branch's location, so no
per-person figure is calculated. Where there are no deposits the deposit rate is empty.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV = ROOT / "data_raw" / "cbar" / "regional_banking_2026-10.csv"
PAGE = "https://navigation.e-cbar.az/"
PERIOD = "2026-10"
READ = "2026-12-10"
ALIAS = {"Ağcəbədi": "Ağcabədi", "Beylaqan": "Beyləqan"}  # the map spells these two differently from DSK and CenPo
NATIONAL = {"credit_portfolio": 34260.5, "deposit_portfolio": 19094.8, "unit": "million AZN", "reserves_bn_usd": 15.43,
            "pos_terminals": 136993, "atms": 3596, "avg_credit_rate_pct": 14, "avg_term_deposit_rate_pct": 8, "overdue_credit_pct": 1.5,
            "usd_azn": 1.7000, "eur_azn": 1.8471}


def build(units: list[dict]) -> dict:
    rows = list(csv.DictReader(CSV.open(encoding="utf-8")))
    by = {ALIAS.get(r["name_az_on_map"], r["name_az_on_map"]): r for r in rows}
    f = lambda s: float(s) if s != "" else None  # noqa: E731
    out, missing = {}, []
    for u in units:
        r = by.get(u["name"])
        if r is None:
            missing.append(u["code"])
            continue
        out[u["code"]] = [f(r["credit_portfolio_thousand_azn"]), f(r["avg_credit_rate_pct"]), f(r["overdue_credit_pct"]),
                          f(r["deposit_portfolio_thousand_azn"]), f(r["avg_term_deposit_rate_pct"]),
                          int(r["pos_terminals"]), int(r["atms"])]
    used = {u["name"] for u in units}
    unused = [k for k in by if k not in used]
    if unused:
        raise SystemExit("banking: map rows that match no unit: " + ", ".join(unused))
    return {
        "title": "CenPo: bank credit and deposits, POS terminals and ATMs of Azerbaijan by city and district (Central Bank)",
        "note": "Official figures of the Central Bank of Azerbaijan for end of October 2026, unchanged. Portfolios are in thousand manat. "
                "The panel does not say whether a portfolio is counted by borrower residence or by branch location, so no per-person figure is given.",
        "period": PERIOD,
        "units_order": ["credit_portfolio_thousand_azn", "avg_credit_rate_pct", "overdue_credit_pct", "deposit_portfolio_thousand_azn",
                        "avg_term_deposit_rate_pct", "pos_terminals", "atms"],
        "units": out,
        "national": NATIONAL,
        "missing": missing,
        "tables": {"CB_REG": {"url": PAGE, "read": READ, "sha256": hashlib.sha256(CSV.read_bytes()).hexdigest(),
                              "sha256_of": "data_raw/cbar/regional_banking_2026-10.csv"}},
    }


if __name__ == "__main__":
    u = json.load(open(ROOT / "web" / "data" / "units.json", encoding="utf-8"))["units"]
    b = build(u)
    print(len(b["units"]), b["missing"])
