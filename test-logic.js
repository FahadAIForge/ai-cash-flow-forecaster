// Offline check: run the workflow's own deterministic Code JS (Bucket, Compute, Band)
// against all 5 fixtures, assert expected inflows/outflows/balances/bands.
const fs = require('fs');
const wf = JSON.parse(fs.readFileSync('/home/hatch/workspace/linkedin/staged/2026-12-02-cash-flow-forecaster/cashflow.json', 'utf8'));
const fx = JSON.parse(fs.readFileSync('/home/hatch/workspace/linkedin/staged/2026-12-02-cash-flow-forecaster/cashflow-tests.json', 'utf8'));
const byName = {};
for (const n of wf.nodes) byName[n.name] = n.parameters.jsCode;
function run(js, json) {
  const $json = json;
  const wrapped = new Function('$json', '$', js);
  return wrapped($json, () => { throw new Error('no $() in this node'); });
}
let fails = 0;
for (const [key, t] of Object.entries(fx.tests)) {
  const payload = {business: 'Spice House Cafe', as_of: '2026-12-02', forecast_start: '2026-12-07', safety_floor_usd: 1000, opening_balance_usd: t.opening_balance_usd, events: t.input};
  const c1 = run(byName['Bucket Events by Week'], {body: payload})[0].json;
  const c2 = run(byName['Compute Running Balance'], c1)[0].json;
  const c3 = run(byName['Band Weeks'], c2)[0].json;
  for (const exp of t.expected) {
    const got = c3.weeks.find(w => w.week === exp.week);
    const checks = [
      ['week_of', got.week_of, exp.week_of],
      ['inflows', got.inflows_usd, exp.inflows_usd],
      ['outflows', got.outflows_usd, exp.outflows_usd],
      ['closing', got.closing_balance_usd, exp.closing_balance_usd],
      ['band', got.band, exp.band],
    ];
    for (const [name, a, b] of checks) {
      if (a !== b) { console.log('FAIL', key, 'W' + exp.week, name, 'got', a, 'want', b); fails++; }
    }
  }
  // unknown-event checks
  const dateless = t.input.filter(e => !e.date).length;
  if (c3.unknownCount !== dateless) { console.log('FAIL', key, 'unknownCount got', c3.unknownCount, 'want', dateless); fails++; }
  if (dateless > 0 && !c3.hasFlags) { console.log('FAIL', key, 'hasFlags should be true (unknown events)'); fails++; }
  if (key === 'A_healthy' && (c3.flagCount !== 0 || c3.hasFlags !== false)) { console.log('FAIL A flags', c3.flagCount, c3.hasFlags); fails++; }
  console.log(key, '-> weeks', c3.weeks.map(w => 'W' + w.week + ':' + w.band + ' $' + w.closing_balance_usd).join(' '), '| flags', c3.flagCount, '| unknown', c3.unknownCount, '| lowest $' + c3.lowestBalanceUsd);
}
console.log(fails === 0 ? 'ALL OFFLINE CHECKS PASS' : 'FAILURES: ' + fails);
process.exit(fails ? 1 : 0);
