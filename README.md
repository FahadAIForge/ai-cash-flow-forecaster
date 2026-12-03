# AI Cash Flow Forecaster

A small business can be profitable on paper and still bounce a payment on the
15th — because the money arrives on the 21st and the rent leaves on the 8th.
This n8n workflow forecasts that gap weeks before it happens.

## What it does

A business POSTs its opening bank balance plus its dated money events
(customer invoices owed to it, rent, payroll, supplier bills, utilities, each
with a due date). The workflow:

1. **Buckets every dated event into calendar weeks** (Mon–Sun from
   `forecast_start`) and **computes the running balance deterministically** —
   opening balance + inflows − outflows per week (Code node, never AI
   arithmetic). A week with no events keeps the previous balance, never resets
   to zero.
2. **Bands each week** — OK (closing balance ≥ $1,000 floor) / WATCH ($0–$999) /
   SHORTFALL (below $0).
3. **Excludes undated invoices and flags them UNKNOWN** — an invoice with no pay
   date is never placed in a week and its date is never guessed.
4. **AI reviews only the flagged weeks** (Groq) and writes an action brief —
   which invoice to chase, which supplier to ask for a few days, what to delay —
   never inventing an amount or a date.
5. **Outputs a dated 6-week forecast document + action brief** (HTML document +
   JSON). Nobody is messaged, no money moves.

## Workflow

14 nodes (13 + sticky note): Webhook → Bucket Events by Week → Compute Running
Balance → Band Weeks → Route Flagged Weeks → Review Flagged Weeks (AI/Groq) →
Parse Review → Draft Action Brief → Merge → Build Forecast Document → Respond,
plus a Clean Review branch for the no-flags case and a Groq Chat Model node
(`openai/gpt-oss-120b`).

No Gmail/Sheets nodes (the VM's egress proxy blocks Google APIs).

## Live tests — 5/5 PASS

Demo cafe (Spice House Cafe), scan date 2026-12-02, forecast from Mon 2026-12-07,
public webhook. Full results in `cashflow-TESTS.md`.

| Test | Ledger | Result |
| --- | --- | --- |
| A | Healthy month, opening $8,400 | CLEAN — W1 $6,500, W2 $3,380, W3 $5,080, all 6 weeks OK, lowest $3,380 |
| B | Shortfall, opening $2,000 | W1 $700 WATCH, W2 −$1,500 SHORTFALL (week of 14 Dec) — stays $1,500 short through W6. AI: ask the landlord to defer/split the $2,200 rent due 15 Dec |
| C | Thin week, opening $3,000 | W1 $2,500 OK, W2 $700 WATCH, never negative. AI: hold discretionary spending |
| D | $1,200 invoice, no pay date | Excluded from the forecast, UNKNOWN flag raised, date never guessed. AI: confirm the pay date and re-run |
| E | Crunch + recovery, opening $6,000 | W1 $900 WATCH, W2 $2,600 OK — recovered. AI: ask the landlord for a brief rent extension |

## Why it matters

- JPMorgan Chase Institute (2015–16 benchmark): the median small business holds
  only **27 cash buffer days** — about four weeks of typical outflows if inflows
  stopped.
- Federal Reserve 2024 Small Business Credit Survey: **51%** of small employer
  firms cited uneven cash flows as a financial challenge.

## Files

- `cashflow.json` — the n8n workflow (import with `n8n import:workflow`)
- `build-cash-flow-forecaster.py` — builds `cashflow.json`
- `gen-tests.py` — generates the 5 test payloads from `cashflow-tests.json` and
  re-verifies every expected value independently in Python
- `test-logic.js` — runs the workflow's own deterministic Code JS offline in Node
  against all 5 fixtures
- `run-cashflow-tests.sh` — live tests B–E against the public webhook (75s apart)
- `cashflow-TESTS.md` — full live-test results
- `post-text-cashflow.txt` — the LinkedIn post text
- `tests/` — 5 test payloads + 5 live responses

## LinkedIn

Posted Wed 2 Dec 2026, 21:00 PST. DM **"CASH"** for a walkthrough.
