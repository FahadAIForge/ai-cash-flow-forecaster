# AI Cash Flow Forecaster — Live Tests

Workflow: **AI Cash Flow Forecaster** (`M4NmHfJVKkbMOCxO`)
Webhook: POST `https://chuck-jumbo-compress.ngrok-free.dev/webhook/cashflow`
Scan date (fixed in every payload): **2026-12-02** — forecast from Mon **2026-12-07**,
6 weeks, Mon–Sun. Running-balance maths is deterministic Code, never AI
arithmetic. Opening balance + inflows − outflows per week; a week with no
events keeps the previous balance. Bands: **OK** (closing ≥ $1,000 floor) /
**WATCH** ($0–$999) / **SHORTFALL** (below $0). An invoice with no pay date is
excluded and flagged UNKNOWN — its date is never guessed. Groq calls spaced
75s apart.

Fixtures: `cashflow-tests.json` (re-verified independently in Python + by running
the workflow's own Code JS offline in Node before import). Payloads:
`tests/test-{a..e}.json`. Responses: `tests/test-{a..e}.response.json`.

## A — healthy, CLEAN, 0 flags — PASS
- Input: Opening $8,400; W1 +$3,200/−$5,100; W2 +$1,850/−$4,970; W3 +$4,600/−$2,900.
- Live result (HTTP 200, 1.14s): W1 **$6,500** OK, W2 **$3,380** OK, W3 **$5,080**
  OK; W4–W6 carry $5,080 forward, all OK. flagCount 0, lowest balance $3,380.
  Review note: "All 6 forecast weeks stay at or above the $1000 floor."
  Clean branch ran (no Groq call).

## B — shortfall, WATCH then SHORTFALL — PASS
- Input: Opening $2,000; W1 +$1,500/−$2,800; W2 $0/−$2,200 rent.
- Live result (HTTP 200, 6.23s, re-run after a workflow fix): W1 **$700** WATCH,
  W2 **−$1,500** SHORTFALL (week of 14 Dec). With no inflow coming, the balance
  stays −$1,500 through W6 — the shortfall persists, it is not a one-week dip.
  Deepest single-week shortfall $1,500.
- AI (real Groq call): ask the landlord to defer or split the **$2,200 rent due
  15 Dec**; chase the pending receivable; summary names short-term financing to
  bridge the gap.

## C — thin week, WATCH, never negative — PASS
- Input: Opening $3,000; W1 +$2,000/−$2,500; W2 $0/−$1,800 rent share.
- Live result (HTTP 200, 3.53s): W1 **$2,500** OK, W2 **$700** WATCH, stays $700
  through W6. Never negative. Lowest balance $700.
- AI (real Groq call): hold discretionary spending; defer non-essential outflows
  until new cash comes in.

## D — $1,200 invoice, NO pay date → excluded + UNKNOWN — PASS
- Input: Opening $8,400; W1 +$3,200/−$5,100; plus a $1,200 invoice with no pay date.
- Live result (HTTP 200, 2.39s, re-run after a workflow fix): W1 **$6,500** OK,
  all weeks OK, lowest $6,500. The $1,200 invoice is excluded from the forecast
  (unknownCount 1) — its date was never guessed.
- AI (real Groq call): confirm the payment date for the R2 invoice before
  finalising the forecast; action brief now shows the forecast start date
  (2026-12-07) instead of a blank week.

## E — payroll crunch + recovery — PASS
- Input: Opening $6,000; W1 $0/−$5,100 (payroll + rent); W2 +$4,600/−$2,900.
- Live result (HTTP 200, 2.65s): W1 **$900** WATCH, W2 **$2,600** OK — recovered.
  Lowest balance $900.
- AI (real Groq call): ask the landlord for a brief rent extension until the
  contract payment lands next week.

## Summary
5/5 live tests PASS on the public webhook (Wed 2 Dec 2026, 17:06–17:17 PST).
Every inflow/outflow/closing balance and band matches the fixtures exactly.
AI action briefs came from real Groq calls (tests B, C, D, E); test A took the
clean branch with no AI call. No Gmail/Sheets nodes. Nobody messaged, no money
moves.

## Build notes (for the next run)
- `totalShortfallUsd` is the DEEPEST single-week shortfall (max over SHORTFALL
  weeks), not the sum: B's first build summed the five −$1,500 weeks into
  $7,500, which misstates the gap — the business needs $1,500 once to fix it,
  not $7,500. Fixed in build-cash-flow-forecaster.py and re-tested live (B).
- The AI sometimes returns `week_of: null` for a week-0 UNKNOWN action; the
  Draft Action Brief and the HTML report now fall back to `forecast_start`
  instead of printing "(null, UNKNOWN)". Fixed and re-tested live (D).
- The agent prompt `text` expression MUST NOT contain a literal `}}` inside a
  string: n8n's expression parser ends the expression at the first `}}`. The
  action-brief format is specified with flat action objects only
  (`{"actions": [{...}], "summary": "..."}` — no nested objects).
- `n8n import:workflow` with an `id` in the JSON updates that workflow in place
  (new version); without an `id` it creates a duplicate. The import wipes the
  workflow's `webhook_entity` row and deactivates it — re-insert the row and
  re-activate after every import, then restart n8n (repair.sh) and verify the
  row survived.
- The 6-week forecast carries balances forward: a SHORTFALL or WATCH week with
  no later events stays flagged through W6. Post text must describe the
  persistence honestly (B stays $1,500 short through W6), not as a one-week dip.
