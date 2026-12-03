# PREVIEW — AI Cash Flow Forecaster (Wed 2 Dec 2026, 21:00 PST = Thu 3 Dec 10:00 PKT)

Prepared 2026-12-01 ~09:00 PST (proactivity research run). Deliver to Fahad TONIGHT
(Tue 1 Dec ~21:01 PST) ONLY AFTER the Contract Renewal Watcher post is confirmed
live — do not deliver at midday, tonight's post comes first. Objection window closes
Wed 2 Dec morning build; silence = build Wed morning, test, post on time.

## The pick

**AI Cash Flow Forecaster — CTA DM "CASH" (verified fresh 2026-12-01: 0 hits for
"CASH" / "FLOW" / "FORECAST" in posts-log; the used-CTA list has no CASH).**

A small business can be profitable on paper and still bounce a payment on the 15th —
because the money arrives on the 21st and the rent leaves on the 8th. The workflow
forecasts that gap weeks before it happens.

## Concept (trigger / input / output)

- **Trigger:** weekly scheduled scan (Monday morning; second scheduled-trigger
  showcase after Price Watcher and Renewal Watcher — but different input and maths).
- **Input:** opening bank balance + dated money events (JSON): customer invoices owed
  to the business (amount, expected pay date), recurring bills (rent, payroll,
  supplier, utilities with due dates), one-off costs.
- **Mechanism:** Code nodes bucket every dated event into calendar weeks and compute
  the running balance deterministically (opening + inflows − outflows per week) —
  never AI arithmetic. Bands: OK (balance ≥ $1,000 floor), WATCH ($0–$999),
  SHORTFALL (below $0). An invoice with no pay date is excluded and flagged UNKNOWN
  — its date is never guessed. AI reviews only flagged weeks and writes an action
  brief (chase which invoice, ask which supplier for a few days, what to delay) —
  never invents an amount or a date.
- **Output:** a dated 6-week cash forecast document + action brief. Nobody is
  messaged, no money moves.
- **Firsts:** first forward-looking forecast (not an audit of the past); first
  running-balance / time-series money maths; first shortfall-week detection.

## Distinctness check (vs all used projects)

Used, never repeat: Router, Chaser, Booker, Triage, Order-Taker, Hiring-Screener,
Quote-Estimator, Warranty-Checker, Review-Reply, Stock-Reorder (dropped),
Invoice-Auditor, Rota-Builder, Waste-Saver, Price-Watcher, Route-Optimizer,
Payroll-Checker, Renewal-Watcher (tonight).
Closest neighbours: (1) Invoice Payment Chaser — chases overdue invoices by message;
this never messages anyone and never chases, it forecasts. (2) Invoice Auditor —
audits past invoices line by line; this looks forward at dated cash events.
(3) Payroll Checker — settles one week's pay backward; this forecasts six weeks
forward across all cash, pay included. (4) The 2026-10-24 invoice-reminder post
used a cash-flow ANGLE ("Your cash flow problem might just be a forgotten email",
CTA INVOICES) — that was a reminder workflow, not a forecast; this is a different
workflow, and its CTA (CASH) is fresh. Distinct on all three axes: trigger
(weekly schedule), input (balance + dated receivables/payables), maths
(weekly running balance), output (forecast document + action brief).

## Hook + stats (verified 2026-12-01)

Hook: "Your business made a profit last month. So why is the account empty on the 15th?"

- **USE (primary source):** JPMorgan Chase Institute, "Cash Is King: Flows, Balances,
  and Buffer Days" (597,000 small businesses, 470M transactions, Feb–Oct 2015): the
  median small business holds only **27 cash buffer days** — about four weeks of
  typical outflows if inflows stopped. A quarter held fewer than 13 days; the median
  restaurant held 16 days. Frame as a 2015–2016 historical benchmark, not a current
  promise. Source page: https://www.jpmorganchase.com/institute/all-topics/business-growth-and-entrepreneurship/report-small-business-payroll
- **USE as supporting stat:** Federal Reserve 2024 Small Business Credit Survey
  (fielded Sep–Nov 2024): **51% of small employer firms cited uneven cash flows**
  as a financial challenge.
- **DO NOT USE — DROPPED 2026-12-01 ~14:55 PST (second independent verification, after Fahad's "research achi karo" order):** the U.S. Bank / SCORE "82% of small business failures" figure. The staged file itself noted its sample/methodology are inconsistently documented — that is not good enough for a published post after the WorldCC 11% correction. Drop it entirely; the JPMorgan 27-day and Fed 51% stats below are enough. Do not re-add it in the build run.
- **Framing guard (same check):** JPMorgan 27 days is the ALL-firms median (Feb–Oct 2015, 597,000 Chase firms); the employer-only median is 18 days — so say "median small business", never "median employer business", and always label it a 2015 historical benchmark, not a current figure.
- **Mechanism (widely corroborated):** profit is not cash — invoices arrive weeks
  after the work, while rent and payroll leave on fixed dates; the gap is a timing
  problem, and timing is forecastable.

## Workflow sketch (~13 nodes + sticky)

Schedule Trigger (weekly, Mon) → Load Cash Ledger (Webhook POST JSON — NOT Google
Sheets; VM egress proxy blocks Sheets) → Bucket Events by Week (Code, date maths)
→ Compute Running Balance (Code) → Band Weeks (Code: OK / WATCH / SHORTFALL) →
Route Flagged Weeks (IF) → Review Flagged Weeks (AI/Groq) → Draft Action Brief
(Code template + AI) → Build Forecast Document (HTML) → Respond — Forecast
Document + Groq Chat Model. Plain Webhook + Respond to Webhook. No Gmail/Sheets
nodes. Groq calls spaced 70s+ (free-tier 8K TPM). Per-item Code nodes return ONE
object {json: ...}, not an array.

## Test plan (5, demo: Spice House cafe; forecast weeks Mon–Sun from Mon 7 Dec 2026;
## safety floor $1,000; all numbers in cashflow-tests.json, verified in Python)

- A: healthy 3 weeks (opening $8,400; W1 +$3,200/−$5,100 → $6,500; W2
  +$1,850/−$4,970 → $3,380; W3 +$4,600/−$2,900 → $5,080) → CLEAN, lowest $3,380.
- B: shortfall (opening $2,000; W1 +$1,500/−$2,800 → $700 WATCH; W2 $0/−$2,200
  rent → −$1,500 SHORTFALL) → SHORTFALL in W2 (week of 14 Dec), $1,500 short.
- C: thin week (opening $3,000; W1 +$2,000/−$2,500 → $2,500; W2 $0/−$1,800 →
  $700) → WATCH, never negative.
- D: $1,200 invoice with NO pay date → excluded from the forecast, UNKNOWN flag
  raised, its date never guessed.
- E: payroll crunch + recovery (opening $6,000; W1 $0/−$5,100 → $900 WATCH; W2
  +$4,600/−$2,900 → $2,600) → WATCH in W1, recovered in W2.
Post text must use ACTUAL results only.

## Build-run notes

- Re-verified 2026-12-01 ~13:56 PST (proactivity research run, after Fahad's
  "research achi karo" note): all 5 test fixtures recomputed independently in
  Python from cashflow-tests.json — every inflow/outflow/closing balance and
  band matches exactly (A $6,500/$3,380/$5,080; B $700 WATCH then −$1,500
  SHORTFALL; C $2,500 then $700 WATCH; D $1,200 dateless invoice excluded;
  E $900 WATCH then $2,600), week bucketing (Mon 7 Dec start) correct.
  JPMorgan 27 cash buffer days re-confirmed from the Institute's own pages
  (597,000 businesses, 470M transactions, Feb–Oct 2015); Fed 51% uneven-cash-flow
  figure also corroborated. No correction needed — build as staged.
- Second independent check 2026-12-01 ~14:55 PST (this run): JPMorgan 27 days
  confirmed from the Institute's own payroll-report page (median overall; employer
  median is 18 days — use "median small business" only, 2015 benchmark); Fed 51%
  confirmed from fedcommunities.org / 2025 Report on Employer Firms (2024 SBCS,
  Sep–Nov 2024, 7,600+ employer firms; 75% rising costs, 56% operating expenses,
  51% uneven cash flows). All 5 fixtures recomputed in Python — every balance and
  band matches. One change made: the 82% failure stat DROPPED from the preview
  (see above) — do not use it in the post.

- Build Wed 2 Dec morning from this file; objection window closes at the morning
  build. Silence = build, test, post on time at 21:00 PST.
- Single wide 1080-height white/light screenshot, NO close-ups; same-day public
  FahadAIForge repo ai-cash-flow-forecaster (GitHub sign-in always Continue with
  Google, ff9559644@gmail.com — never the password form).
- No dual-source (ChatGPT + Claude) ideation for this pick — do not claim it.
- Watch out: running-balance maths must be deterministic Code, never AI arithmetic;
  a week with no events keeps the previous balance (do not reset to zero).
