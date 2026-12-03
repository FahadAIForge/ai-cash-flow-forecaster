#!/usr/bin/env python3
"""Generate the 5 live-test payloads for the AI Cash Flow Forecaster
from cashflow-tests.json, and independently re-verify every expected value
(week bucketing, inflows/outflows, closing balance, band) in Python before
writing anything. Fixed as_of 2026-12-02, forecast_start Mon 2026-12-07.
"""
import json
from datetime import date, timedelta

STAGED = "/home/hatch/workspace/linkedin/staged/2026-12-02-cash-flow-forecaster"
BUSINESS = "Spice House Cafe"

with open(STAGED + "/cashflow-tests.json") as f:
    fx = json.load(f)

assert fx["anchor_scan_date"] == "2026-12-02"
assert fx["safety_floor_usd"] == 1000
start = date(2026, 12, 7)

LETTERS = {
    "A_healthy": "a", "B_shortfall": "b", "C_thin_week": "c",
    "D_unknown_pay_date": "d", "E_crunch_and_recovery": "e",
}


def band(closing, floor=1000):
    if closing >= floor:
        return "OK"
    if closing >= 0:
        return "WATCH"
    return "SHORTFALL"


for key, letter in LETTERS.items():
    t = fx["tests"][key]
    payload = {
        "business": BUSINESS, "as_of": "2026-12-02",
        "forecast_start": "2026-12-07", "safety_floor_usd": 1000,
        "opening_balance_usd": t["opening_balance_usd"], "events": t["input"],
    }
    # Independent re-verification of every expected week.
    balance = t["opening_balance_usd"]
    for exp in t["expected"]:
        week_start = start + timedelta(days=(exp["week"] - 1) * 7)
        assert week_start.isoformat() == exp["week_of"], (key, exp["week"], week_start, exp["week_of"])
        inflows = sum(e["amount_usd"] for e in t["input"]
                      if e["date"] and week_start <= date.fromisoformat(e["date"]) < week_start + timedelta(days=7)
                      and e["kind"] == "receivable")
        outflows = sum(e["amount_usd"] for e in t["input"]
                       if e["date"] and week_start <= date.fromisoformat(e["date"]) < week_start + timedelta(days=7)
                       and e["kind"] == "payable")
        balance = round(balance + inflows - outflows, 2)
        assert inflows == exp["inflows_usd"], (key, exp["week"], "in", inflows, exp["inflows_usd"])
        assert outflows == exp["outflows_usd"], (key, exp["week"], "out", outflows, exp["outflows_usd"])
        assert balance == exp["closing_balance_usd"], (key, exp["week"], "bal", balance, exp["closing_balance_usd"])
        assert band(balance) == exp["band"], (key, exp["week"], band(balance), exp["band"])
    # Dateless invoices must be excluded from every week.
    dateless = [e for e in t["input"] if not e["date"]]
    for e in dateless:
        assert e["amount_usd"] not in [w["inflows_usd"] for w in t["expected"]], (key, e)
    with open(f"{STAGED}/tests/test-{letter}.json", "w") as f:
        json.dump(payload, f, indent=1)
    print(f"test {letter} ({key}): opening ${t['opening_balance_usd']} -> {t['expected_summary']}")

print("all 5 fixtures re-verified in Python, payloads written")
