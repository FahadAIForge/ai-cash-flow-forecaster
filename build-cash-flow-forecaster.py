#!/usr/bin/env python3
"""Build the AI Cash Flow Forecaster workflow JSON (n8n 2.47.7).

Pattern source: build-renewal-watcher.py (same stack, live-tested 6/6).
Design: CASHFLOWPREVIEW.md for 2026-12-02 — a small business POSTs its opening
bank balance + dated money events (JSON): customer invoices owed to the business
(amount, expected pay date), recurring bills (rent, payroll, supplier, utilities
with due dates), one-off costs. Code nodes bucket every dated event into calendar
weeks (Mon-Sun from forecast_start) and compute the running balance
deterministically (opening + inflows - outflows per week) — never AI arithmetic.
A week with no events keeps the previous balance, never resets to zero. Bands:
OK (closing >= $1,000 floor) / WATCH ($0-$999) / SHORTFALL (below $0). An
invoice with no pay date is excluded and flagged UNKNOWN — its date is never
guessed. AI reviews ONLY flagged weeks and writes an action brief (chase which
invoice, ask which supplier for a few days, what to delay) — never invents an
amount or a date. Output is a dated 6-week forecast document + action brief.
Nobody is messaged, no money moves. No Gmail/Sheets nodes (VM egress proxy
blocks them). No Form Trigger. Running-balance maths is deterministic Code,
NEVER AI arithmetic.
"""
import json
import uuid

STAGED = "/home/hatch/workspace/linkedin/staged/2026-12-02-cash-flow-forecaster"
OUT = STAGED + "/cashflow.json"
WEBHOOK_ID = 'b7e3f1a2-4c8d-4e5f-9a6b-1c2d3e4f5a6b'


def uid():
    return str(uuid.uuid4())


BUCKET_JS = r"""const body = $json.body || $json;
const business = body.business || 'Business';
const asOfStr = body.as_of || '2026-12-02';
const startStr = body.forecast_start || '2026-12-07';
const floor = Number(body.safety_floor_usd) || 1000;
const opening = Number(body.opening_balance_usd);
const horizon = Number(body.forecast_horizon_weeks) || 6;
const eventsIn = Array.isArray(body.events) ? body.events : [];
function parseDate(s) {
  if (typeof s !== 'string') return null;
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return null;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return isNaN(d.getTime()) ? null : d;
}
function fmt(d) { return d.toISOString().slice(0, 10); }
function round2(x) { return Math.round(x * 100) / 100; }
const start = parseDate(startStr);
if (!start) throw new Error('Invalid forecast_start: ' + startStr);
if (!isFinite(opening)) throw new Error('Invalid opening_balance_usd: ' + body.opening_balance_usd);
if (horizon < 1 || horizon > 12) throw new Error('Invalid forecast_horizon_weeks: ' + horizon);
const weeks = [];
for (let w = 0; w < horizon; w++) {
  const weekStart = new Date(start.getTime() + w * 7 * 86400000);
  weeks.push({week: w + 1, week_of: fmt(weekStart), inflows_usd: 0, outflows_usd: 0, events: []});
}
const unknownEvents = [];
const beyondHorizon = [];
let dropped = 0;
for (const e of eventsIn) {
  const amt = Number(e.amount_usd);
  if (!e.label || !isFinite(amt) || amt < 0 || (e.kind !== 'receivable' && e.kind !== 'payable')) { dropped++; continue; }
  const d = parseDate(e.date);
  if (!d) { unknownEvents.push({label: String(e.label), kind: e.kind, amount_usd: round2(amt)}); continue; }
  const dayOffset = Math.round((d.getTime() - start.getTime()) / 86400000);
  let wi;
  if (dayOffset < 0) wi = 0;
  else wi = Math.floor(dayOffset / 7);
  if (wi >= horizon) { beyondHorizon.push({label: String(e.label), kind: e.kind, amount_usd: round2(amt), date: fmt(d)}); continue; }
  const wk = weeks[wi];
  if (e.kind === 'receivable') wk.inflows_usd = round2(wk.inflows_usd + amt);
  else wk.outflows_usd = round2(wk.outflows_usd + amt);
  wk.events.push({label: String(e.label), kind: e.kind, amount_usd: round2(amt), date: fmt(d)});
}
return [{json: {business, as_of: asOfStr, forecast_start: startStr, safety_floor_usd: floor, opening_balance_usd: round2(opening), weeks, unknownEvents, beyondHorizon, dropped}}];"""

COMPUTE_JS = r"""const d = $json;
let balance = d.opening_balance_usd;
const weeks = d.weeks.map(w => {
  balance = Math.round((balance + w.inflows_usd - w.outflows_usd) * 100) / 100;
  return Object.assign({}, w, {closing_balance_usd: balance});
});
return [{json: Object.assign({}, d, {weeks})}];"""

BAND_JS = r"""const d = $json;
const floor = d.safety_floor_usd;
const weeks = d.weeks.map(w => {
  const b = w.closing_balance_usd;
  const band = b >= floor ? 'OK' : b >= 0 ? 'WATCH' : 'SHORTFALL';
  return Object.assign({}, w, {band});
});
const flaggedWeeks = weeks.filter(w => w.band !== 'OK');
let totalShortfall = 0;
for (const w of flaggedWeeks) if (w.band === 'SHORTFALL') totalShortfall = Math.max(totalShortfall, -w.closing_balance_usd);
totalShortfall = Math.round(totalShortfall * 100) / 100;
const lowestBalance = Math.min.apply(null, weeks.map(w => w.closing_balance_usd));
const hasFlags = flaggedWeeks.length > 0 || d.unknownEvents.length > 0;
return [{json: Object.assign({}, d, {weeks, flaggedWeeks, flagCount: flaggedWeeks.length, unknownCount: d.unknownEvents.length, hasFlags, totalShortfallUsd: totalShortfall, lowestBalanceUsd: lowestBalance})}];"""

PARSE_REVIEW_JS = r"""// The AI Agent outputs {output: '<json>'} only — recover the actions via paired item.
const base = $('Band Weeks').first().json;
const raw = $json.output;
let rec = null, text = '';
if (raw && typeof raw === 'object') { rec = raw; text = JSON.stringify(raw); }
else if (typeof raw === 'string') {
  text = raw.trim().replace(/^```(?:json)?\s*/i, '').replace(/\s*```$/, '').trim();
  try { rec = JSON.parse(text); }
  catch (e) {
    const m = text.match(/\{[\s\S]*\}/);
    if (m) { try { rec = JSON.parse(m[0]); } catch (e2) { rec = null; } }
  }
}
let actions = (rec && Array.isArray(rec.actions)) ? rec.actions : [];
let summary = (rec && typeof rec.summary === 'string' && rec.summary) ? rec.summary : '';
if (!actions.length) {
  // Deterministic fallback: one action per flagged week, from computed data only.
  actions = base.flaggedWeeks.map(w => {
    if (w.band === 'SHORTFALL') return {week: w.week, week_of: w.week_of, band: w.band, action: 'chase', detail: 'Week of ' + w.week_of + ' ends $' + Math.abs(w.closing_balance_usd).toFixed(2) + ' short. Chase the invoices due before the money leaves, and ask the biggest supplier for a few extra days.'};
    return {week: w.week, week_of: w.week_of, band: w.band, action: 'delay', detail: 'Week of ' + w.week_of + ' closes at $' + w.closing_balance_usd.toFixed(2) + ', below the $' + base.safety_floor_usd + ' safety floor. Hold any non-essential payment that week until the next inflow lands.'};
  });
  if (base.unknownEvents.length) actions.push({week: 0, week_of: base.forecast_start, band: 'UNKNOWN', action: 'confirm', detail: base.unknownEvents.length + ' invoice(s) with no pay date (' + base.unknownEvents.map(e => e.label + ' $' + e.amount_usd.toFixed(2)).join(', ') + ') are excluded from this forecast — confirm their pay dates and re-run.'});
}
if (!summary) summary = actions.length ? 'Flagged weeks need action before the money runs short — see the actions below.' : 'No action needed.';
return {json: Object.assign({}, base, {actions, summary, aiRawReview: text})};"""

DRAFT_BRIEF_JS = r"""const d = $('Parse Review').first().json;
let actionBrief = null;
if (d.actions && d.actions.length) {
  const lines = d.actions.map(a => '- Week ' + (a.week || '—') + ' (' + (a.week_of || d.forecast_start) + ', ' + a.band + ') — ' + String(a.action).toUpperCase() + ': ' + a.detail);
  actionBrief = 'Action brief — ' + d.business + ' (scan ' + d.as_of + ')\n' + d.summary + '\n' + lines.join('\n');
}
return [{json: Object.assign({}, d, {actionBrief})}];"""

CLEAN_JS = r"""return {json: Object.assign({}, $json, {actions: [], summary: 'No weeks fall below the floor — every week stays OK.', actionBrief: null, reviewNote: 'All ' + $json.weeks.length + ' forecast weeks stay at or above the $' + $json.safety_floor_usd + ' floor — lowest balance $' + $json.lowestBalanceUsd.toFixed(2) + '.'})};"""

BUILD_REPORT_JS = r"""// Report data comes from the Merge node (Parse Review + Draft Brief, or Clean Review).
const d = $('Merge').first().json;
function money(n) { return '$' + Number(n).toFixed(2); }
const rows = d.weeks.map(w => '<tr><td>W' + w.week + ' (' + w.week_of + ')</td><td>' + money(w.inflows_usd) + '</td><td>' + money(w.outflows_usd) + '</td><td><b>' + money(w.closing_balance_usd) + '</b></td><td><b>' + w.band + '</b></td></tr>').join('');
const unknownRows = d.unknownEvents.length ? d.unknownEvents.map(e => '<li>' + e.label + ' — ' + e.kind + ' ' + money(e.amount_usd) + ' — no pay date given, excluded from the forecast (date never guessed).</li>').join('') : '<li>None — every dated event was placed in a week.</li>';
const beyondRows = d.beyondHorizon.length ? d.beyondHorizon.map(e => '<li>' + e.label + ' (' + e.date + ') falls after the ' + d.weeks.length + '-week forecast window and is not counted.</li>').join('') : '';
const actionRows = d.actions.length ? d.actions.map(a => '<li><b>Week ' + (a.week || '—') + ' (' + (a.week_of || d.forecast_start) + ', ' + a.band + ') — ' + String(a.action).toUpperCase() + ':</b> ' + a.detail + '</li>').join('') : '<li>No actions — nothing flagged.</li>';
const briefBlock = d.actionBrief ? '<h2>Action brief</h2><pre>' + d.actionBrief.replace(/</g, '&lt;') + '</pre>' : '';
const shortfallNote = d.totalShortfallUsd > 0 ? '<p><b>Shortfall shown, never hidden:</b> the balance falls $' + d.totalShortfallUsd.toFixed(2) + ' below zero in the worst week — the owner sees the gap weeks before it happens.</p>' : '';
const html = '<!DOCTYPE html><html><head><meta charset="utf-8"><title>Cash Flow Forecast</title><style>body{font-family:Arial,sans-serif;margin:32px;color:#222}table{border-collapse:collapse;width:100%}th,td{border:1px solid #ccc;padding:8px;text-align:left}th{background:#f2f2f2}pre{background:#f7f7f7;padding:16px;white-space:pre-wrap}</style></head><body><h1>Cash Flow Forecast — ' + d.business + '</h1><p>Scan date: ' + d.as_of + ' · Forecast from ' + d.forecast_start + ' (' + d.weeks.length + ' weeks) · Opening balance ' + money(d.opening_balance_usd) + ' · Safety floor ' + money(d.safety_floor_usd) + ' · OK ' + d.weeks.filter(w => w.band === 'OK').length + ' · WATCH ' + d.weeks.filter(w => w.band === 'WATCH').length + ' · SHORTFALL ' + d.weeks.filter(w => w.band === 'SHORTFALL').length + ' · Lowest balance <b>' + money(d.lowestBalanceUsd) + '</b></p><table><tr><th>Week</th><th>Money in</th><th>Money out</th><th>Closing balance</th><th>Band</th></tr>' + rows + '</table><h2>Actions</h2><ul>' + actionRows + '</ul>' + briefBlock + '<h2>Invoices with no pay date (excluded, never guessed)</h2><ul>' + unknownRows + '</ul>' + (beyondRows ? '<h2>After the forecast window</h2><ul>' + beyondRows + '</ul>' : '') + shortfallNote + '<p>Bands: OK = closing balance at or above the $' + d.safety_floor_usd + ' floor, WATCH = $0–$999, SHORTFALL = below $0. A week with no events keeps the previous balance. Nobody was messaged and no money moves — this is a forecast for the owner to act on.</p></body></html>';
return [{json: {html, business: d.business, as_of: d.as_of, forecast_start: d.forecast_start, opening_balance_usd: d.opening_balance_usd, safety_floor_usd: d.safety_floor_usd, weeks: d.weeks, flaggedWeeks: d.flaggedWeeks, flagCount: d.flagCount, unknownEvents: d.unknownEvents, unknownCount: d.unknownCount, totalShortfallUsd: d.totalShortfallUsd, lowestBalanceUsd: d.lowestBalanceUsd, actions: d.actions, summary: d.summary, actionBrief: d.actionBrief, reviewNote: d.reviewNote || null}}];"""


def code_node(name, js, pos, mode=None):
    params = {"jsCode": js}
    if mode:
        params["mode"] = mode
    return {
        "id": uid(), "name": name, "type": "n8n-nodes-base.code",
        "typeVersion": 2, "position": pos, "parameters": params,
    }


def agent_node(name, text_expr, system_msg, pos):
    return {
        "id": uid(), "name": name, "type": "@n8n/n8n-nodes-langchain.agent",
        "typeVersion": 3.1, "position": pos,
        "parameters": {
            "promptType": "define",
            "text": text_expr,
            "options": {"systemMessage": system_msg},
        },
    }


REVIEW_TEXT = """={{ '<context>You are a cash-flow assistant for a small cafe. A deterministic checker has already bucketed every dated event into weeks, computed the running balance and banded each week — your job is only to say what the owner should DO about the flagged weeks.</context>' + '<task>Return ONE JSON object.</task>' + '<input>Business: ' + $json.business + '. Scan date: ' + $json.as_of + '. Forecast from: ' + $json.forecast_start + '. Safety floor: $' + $json.safety_floor_usd + '. Opening balance: $' + $json.opening_balance_usd + '. Weeks: ' + JSON.stringify($json.weeks) + '. Flagged weeks: ' + JSON.stringify($json.flaggedWeeks) + '. Invoices with no pay date (excluded, never guessed): ' + JSON.stringify($json.unknownEvents) + '.</input>' + '<format>Return ONLY this JSON, no other text: {"actions": [{"week": 1, "week_of": "2026-12-14", "band": "SHORTFALL", "action": "chase", "detail": "..."}], "summary": "..."}. One action per flagged week, plus one action with week 0 and band UNKNOWN if any invoice has no pay date. Action is one of chase, ask supplier, delay, confirm. The summary is one or two sentences for the owner.</format>' + '<rules>Use only the numbers given — never invent an amount, a date or a pay date. A SHORTFALL week means the balance goes below zero that week: say which invoice to chase and which payment to delay or ask more time for. A WATCH week is below the safety floor but not negative: say what to hold until the next inflow. An invoice with no pay date stays UNKNOWN: never guess its date, say confirm the date and re-run. Never recommend spending money the forecast does not have.</rules>' }}"""

nodes = [
    {
        "id": uid(), "name": "README Note", "type": "n8n-nodes-base.stickyNote",
        "typeVersion": 1, "position": [0, 0],
        "parameters": {
            "color": 4,
            "content": "## AI Cash Flow Forecaster (demo cafe, Spice House)\nA small business POSTs its opening bank balance + dated money events (JSON): customer invoices owed to the business (amount, expected pay date), recurring bills (rent, payroll, supplier, utilities with due dates), one-off costs. Code buckets every event into calendar weeks (Mon–Sun from forecast_start) and computes the running balance deterministically (opening + inflows − outflows) — never AI arithmetic. A week with no events keeps the previous balance. Bands: OK (closing ≥ $1,000 floor) / WATCH ($0–$999) / SHORTFALL (below $0). An invoice with no pay date is excluded and flagged UNKNOWN — its date is never guessed. AI reviews ONLY flagged weeks and writes an action brief (chase which invoice, ask which supplier for a few days, what to delay). Output is a dated 6-week forecast document + action brief. Nobody is messaged and no money moves. Demo ledger — Spice House Cafe, forecast from Mon 7 Dec 2026. No email/sheet step (no Google APIs on this VM).",
            "height": 300, "width": 460,
        },
    },
    {
        "id": uid(), "name": "Submit Cash Ledger", "type": "n8n-nodes-base.webhook",
        "typeVersion": 2, "position": [0, 320],
        "notes": "POST the cash ledger here (JSON): {business, as_of: '2026-12-02', forecast_start: '2026-12-07', safety_floor_usd: 1000, opening_balance_usd: 8400, events: [{label, kind: 'receivable'|'payable', amount_usd, date: 'YYYY-MM-DD' or null}]}.",
        "parameters": {"httpMethod": "POST", "options": {}, "path": "cashflow", "responseMode": "responseNode"},
        "webhookId": WEBHOOK_ID,
    },
    code_node("Bucket Events by Week", BUCKET_JS, [260, 320]),
    code_node("Compute Running Balance", COMPUTE_JS, [520, 320]),
    code_node("Band Weeks", BAND_JS, [780, 320]),
    {
        "id": uid(), "name": "Route Flagged Weeks", "type": "n8n-nodes-base.if",
        "typeVersion": 2.2, "position": [1040, 320],
        "parameters": {
            "conditions": {
                "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                "conditions": [{
                    "id": uid(),
                    "leftValue": "={{ $json.hasFlags }}",
                    "rightValue": True,
                    "operator": {"type": "boolean", "operation": "equals"},
                }],
                "combinator": "and",
            },
            "looseTypeValidation": False, "options": {},
        },
    },
    agent_node("Review Flagged Weeks", REVIEW_TEXT,
               "You are a cash-flow assistant for a small cafe. Return ONLY the JSON object in the requested format — no other text, no markdown.",
               [1300, 160]),
    code_node("Parse Review", PARSE_REVIEW_JS, [1560, 160], mode="runOnceForEachItem"),
    code_node("Draft Action Brief", DRAFT_BRIEF_JS, [1820, 160]),
    code_node("Clean Review", CLEAN_JS, [1300, 480], mode="runOnceForEachItem"),
    {
        "id": uid(), "name": "Merge", "type": "n8n-nodes-base.merge",
        "typeVersion": 3, "position": [2080, 320],
        "parameters": {"mode": "append", "numberInputs": 2, "options": {}},
    },
    {
        "id": uid(), "name": "Groq Chat Model", "type": "@n8n/n8n-nodes-langchain.lmChatGroq",
        "typeVersion": 1, "position": [2340, 160],
        "parameters": {"model": "openai/gpt-oss-120b", "options": {"temperature": 0.3, "maxTokensToSample": 8000}},
        "credentials": {"groqApi": {"id": "7JX1ltl0qs1xrSEY", "name": "Groq account"}},
    },
    code_node("Build Forecast Document", BUILD_REPORT_JS, [2340, 320]),
    {
        "id": uid(), "name": "Respond — Forecast Document", "type": "n8n-nodes-base.respondToWebhook",
        "typeVersion": 1.1, "position": [2600, 320],
        "parameters": {
            "respondWith": "text",
            "responseBody": "={{ JSON.stringify($json) }}",
            "options": {"responseHeaders": {"entries": [{"name": "Content-Type", "value": "application/json; charset=utf-8"}]}},
        },
    },
]

connections = {
    "Submit Cash Ledger": {"main": [[{"index": 0, "node": "Bucket Events by Week", "type": "main"}]]},
    "Bucket Events by Week": {"main": [[{"index": 0, "node": "Compute Running Balance", "type": "main"}]]},
    "Compute Running Balance": {"main": [[{"index": 0, "node": "Band Weeks", "type": "main"}]]},
    "Band Weeks": {"main": [[{"index": 0, "node": "Route Flagged Weeks", "type": "main"}]]},
    "Route Flagged Weeks": {"main": [
        [{"index": 0, "node": "Review Flagged Weeks", "type": "main"}],
        [{"index": 0, "node": "Clean Review", "type": "main"}],
    ]},
    "Review Flagged Weeks": {"main": [[{"index": 0, "node": "Parse Review", "type": "main"}]]},
    "Parse Review": {"main": [[{"index": 0, "node": "Draft Action Brief", "type": "main"}]]},
    "Draft Action Brief": {"main": [[{"index": 0, "node": "Merge", "type": "main"}]]},
    "Clean Review": {"main": [[{"index": 1, "node": "Merge", "type": "main"}]]},
    "Merge": {"main": [[{"index": 0, "node": "Build Forecast Document", "type": "main"}]]},
    "Build Forecast Document": {"main": [[{"index": 0, "node": "Respond — Forecast Document", "type": "main"}]]},
    "Groq Chat Model": {"ai_languageModel": [[
        {"index": 0, "node": "Review Flagged Weeks", "type": "ai_languageModel"},
    ]]},
}

wf = {
    "id": "M4NmHfJVKkbMOCxO",
    "active": False,
    "connections": connections,
    "name": "AI Cash Flow Forecaster",
    "nodes": nodes,
    "pinData": {},
    "settings": {"executionOrder": "v1"},
}

with open(OUT, "w") as f:
    json.dump(wf, f, indent=1)

print("wrote", OUT, "nodes:", len(nodes), "webhookId:", WEBHOOK_ID)
