// fetchStockData rebuilds the stock object field by field (Golden Rule 30). priceFreshness must survive that, or the saved-prices line never reaches the page (Day 135).
//   cd frontend && node scripts/test_api_stock_passthrough.mjs
import { fetchStockData, fetchLeveragedCheck } from '../src/services/api.js';

let pass = 0, fail = 0;
const expect = (got, want, m) => { const g = JSON.stringify(got), w = JSON.stringify(want); if (g === w) { pass++; console.log(`ok ${m}`); } else { fail++; console.log(`FAIL ${m}: got ${g}, want ${w}`); } };

const pf = { newestDate: '2026-11-24', expectedDate: '2026-11-25', sessionsBehind: 1, behindLevel: 'PASS', servedFromStaleCache: true, maybePartial: true };
const body = { ticker: 'VFV.TO', name: 'x', currentPrice: 182.31, priceHistory: [{ date: '2026-11-24', close: 182.31 }], dataPoints: 1, oldestDate: '2026-11-24', newestDate: '2026-11-24', priceFreshness: pf, dataNotes: { integrity: { level: 'FAIL', note: 'n', bars: 5, since: '2024-11-25' }, tracking: null } };
globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => body });
const out = await fetchStockData('vfv.to');
expect(out.priceFreshness, pf, 'priceFreshness reaches the page object unchanged');
expect(out.dataNotes, body.dataNotes, 'dataNotes reaches the page object unchanged');
expect(out.newestDate, '2026-11-24', 'existing fields still pass through');

const { priceFreshness, dataNotes, ...old } = body;                      // an older backend without the field
globalThis.fetch = async () => ({ ok: true, status: 200, json: async () => old });
const oldOut = await fetchStockData('AAPL');
expect(oldOut.priceFreshness, null, 'an answer without priceFreshness gives null, not undefined or a crash');
expect(oldOut.dataNotes, null, 'an answer without dataNotes gives null, not undefined or a crash');

// Day 137: fetchLeveragedCheck returns the payload WHOLE (a field list would drop new fields), builds the URL from the upper-cased ticker, and says why on failure.
const lev = { applicable: true, ticker: 'SOXL.NE', multiple: 3, extra_future_field: { a: 1 }, recovery: [] };
let seen = null;
globalThis.fetch = async (u) => { seen = u; return { ok: true, status: 200, json: async () => lev }; };
expect(await fetchLeveragedCheck('soxl.ne'), lev, 'leveraged payload passes through unchanged, including fields the page does not know yet');
expect(/\/leveraged\/SOXL\.NE$/.test(seen), true, 'leveraged URL uses the upper-cased ticker');
globalThis.fetch = async () => ({ ok: false, status: 500, json: async () => ({ error: 'ValueError' }) });
expect((await fetchLeveragedCheck('X')).error, 'Leveraged check failed: ValueError', 'HTTP 500: error text names the class from the backend');
globalThis.fetch = async () => ({ ok: false, status: 503, json: async () => { throw new Error('not json'); } });
expect((await fetchLeveragedCheck('X')).error, 'Leveraged check failed: HTTP 503', 'non-JSON error body: falls back to the status');
globalThis.fetch = async () => { throw new Error('network down'); };
expect((await fetchLeveragedCheck('X')).error, 'Leveraged check failed: network down', 'network failure: an error object, never a throw');

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
