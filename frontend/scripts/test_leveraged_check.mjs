// Leveraged Fund Check view builder tests, v2 (Day 137). Run: cd frontend && node scripts/test_leveraged_check.mjs
import { describeLeveragedCheck, spanLabel } from '../src/utils/leveragedCheck.js';
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) pass++; else { fail++; console.log('FAIL', m); } };
const M = '−';
const chk = (m) => [
  { id: 'above_rising_50', label: 'Price above a rising 50-day', met: m[0] }, { id: 'sma20_over_sma50', label: '20-day above 50-day', met: m[1] },
  { id: 'adx_di', label: `ADX above 25, +DI above ${M}DI`, met: m[2] }, { id: 'above_200', label: 'Price above 200-day', met: m[3] }];
const base = () => ({
  applicable: true, ticker: 'SOXL.NE', multiple: 3, hold_sessions: 15, vol_window: 20, map_error: null, notes: [],
  fund: { symbol: 'SOXL.NE', newest_date: '2026-11-27', error: null, bars: 321, close: 9.1, vol: 17.86, median_range_pct: 6.2, vol_rank: { current_pct: 17.86, median_pct: 7.2, rank_pct: 98.7, windows: 301, is_max: false, first_date: '2025-08-18', span_days: 466 } },
  underlying: { symbol: 'SOXX', newest_date: '2026-11-27', error: null, bars: 504, close: 134.07, sma20: 142.59, sma50: 165.28, sma200: 161.16, sma50_rising: false, adx: 32.9, di_plus: 20.8, di_minus: 39.8, vol: 6.2,
    checklist: chk([false, false, false, false]), vol_rank: { current_pct: 6.2, median_pct: 2.27, rank_pct: 100, windows: 484, is_max: true, first_date: '2024-11-22', span_days: 735 } },
  drag: { log: 0.173, percent: 15.9, sigma_pct: 6.198, window: 20, hold_sessions: 15 },
  recovery: [{ window: 20, level: 18.27, gain_pct: 100.76, smooth_underlying_pct: 26.15, with_drag_underlying_pct: 33.63 }, { window: 60, level: 40.79, gain_pct: 348.2, smooth_underlying_pct: 64.88, with_drag_underlying_pct: 74.66 }],
});
const PLAN = { state: 'ok', entry: 10, stop: 7.94 };
const all = (v) => JSON.stringify(v);
let v = describeLeveragedCheck(base(), PLAN);

// ---- tiles ----
ok(v && v.trend.big === '0 of 4' && v.trend.unit === 'rules met' && v.trend.chips.length === 4 && v.trend.chips.every((c) => c.met === false), 'trend tile: 0 of 4, four chips, all not met');
ok(v.trend.title.includes('SOXX'), 'trend tile names the underlying (Rule 63: label with the symbol)');
ok(v.swing.big === '6.2%' && v.swing.unit === 'a day' && v.swing.ruler && v.swing.ruler.usualPos === 50, 'swing tile: 6.2% a day with a ruler and the usual tick at 50');
ok(/Wilder than every other 20-day stretch in the last 2 years\./.test(v.swing.caption) && /Usual: 2\.3%/.test(v.swing.caption) && /The fund moves 17\.9% a day/.test(v.swing.caption), 'swing caption: "every" when is_max, usual, fund swing');
ok(v.cost.big === `${M}15.9%` && v.cost.unit === 'in 15 sessions' && /resets every day/.test(v.cost.caption) && /Rough estimate/.test(v.cost.caption), 'cost tile: U+2212 minus, hold, plain reason, rough estimate');
ok(v.recovery.first.window === 20 && v.recovery.first.name === '20-day high' && v.recovery.first.gain === '+101%' && v.recovery.first.smooth === '+26%' && v.recovery.first.withDrag === '+34%' && v.recovery.more.length === 1 && v.recovery.from === '9.10', 'recovery: first row 20-day, one more folded, from 9.10');
ok(v.stop.kind === 'ratio' && /The stop is 20\.6% below the buy price\. A normal day's high-to-low range is 6\.2%\. That is 3\.3 times a normal day's range\./.test(v.stop.text), 'stop line: plain ratio wording');
ok(!/days of room/.test(all(v)), 'the removed "days of room" wording is gone');
ok(v.details.some(([k, val]) => k === `SOXX ADX, +DI, ${M}DI` && val === '32.9, 20.8, 39.8') && v.details.some(([k]) => /20 \/ 50 \/ 200-day/.test(k)), 'details: underlying ADX row labelled with the symbol; averages');
ok(/not tested/.test(v.footer), 'footer says "not tested"');

// ---- rank caption: both sides of is_max, real span ----
let d = base(); d.underlying.vol_rank.is_max = false; d.underlying.vol_rank.rank_pct = 99.7; v = describeLeveragedCheck(d);
ok(/Wilder than 99% of the other 20-day stretches/.test(v.swing.caption) && !/every other/.test(v.swing.caption), 'rank 99.7 and not max: "99%" (floored), never "every"');
d = base(); d.underlying.vol_rank = { ...d.underlying.vol_rank, span_days: 239, windows: 146 }; v = describeLeveragedCheck(d);
ok(/in the last 8 months/.test(v.swing.caption) && !/2 years/.test(v.swing.caption) && v.swing.ruler.span === 'the last 8 months', 'short history says the real span (239 days = 8 months)');
ok(spanLabel(735) === 'the last 2 years' && spanLabel(700) === 'the last 2 years' && spanLabel(699) === 'the last 23 months' && spanLabel(20) === 'the last 1 month' && spanLabel(null) === 'the saved history' && spanLabel(-5) === 'the saved history', 'spanLabel boundaries');
d = base(); d.underlying.vol_rank = null; v = describeLeveragedCheck(d);
ok(v.swing.ruler === null && /Not enough history to rank/.test(v.swing.caption) && v.swing.big === '6.2%', 'no ranking: the swing stays, no ruler, says why');
d = base(); d.underlying.vol = 0; d.underlying.vol_rank = null; v = describeLeveragedCheck(d);
ok(v.swing.big === '0.0%', 'zero swing is shown as 0.0%, not dropped');
d = base(); d.underlying.vol_rank.rank_pct = 0; d.underlying.vol_rank.is_max = false; v = describeLeveragedCheck(d);
ok(/Wilder than 0% of/.test(v.swing.caption) && v.swing.ruler.pos === 2, 'rank 0: shown as 0%, pin clamped inside the track');

// ---- rules: three-valued ----
d = base(); d.underlying.checklist = chk([true, true, null, true]); v = describeLeveragedCheck(d);
ok(v.trend.big === '3 of 4' && /1 could not be checked/.test(v.trend.note) && v.trend.chips[2].met === null, 'one unknown: 3 of 4 plus a note, chip unknown');
d = base(); d.underlying.checklist = chk([null, null, null, null]); v = describeLeveragedCheck(d);
ok(v.trend.big === '—' && v.trend.unit === 'not enough history' && !/0 of 4/.test(all(v.trend)), 'all four unknown: no "0 of 4"');
d = base(); d.underlying.checklist = chk([true, true, true, true]); v = describeLeveragedCheck(d); ok(v.trend.big === '4 of 4', '4 of 4');
d = base(); d.underlying.checklist = undefined; v = describeLeveragedCheck(d); ok(/not available from this server version/.test(v.trend.note), 'old backend without checklist: says so');

// ---- cost tile states ----
d = base(); d.multiple = null; d.drag = { log: null, percent: null }; v = describeLeveragedCheck(d);
ok(v.cost.big === '—' && /multiple isn't set/.test(v.cost.caption) && /Set it in the leveraged map/.test(v.cost.caption), 'multiple unknown: dash and how to fix it');
d = base(); d.multiple = 1; d.drag = { log: 0, percent: 0 }; v = describeLeveragedCheck(d); ok(v.cost.big === '—' && /same leverage/.test(v.cost.caption), 'twin L=1: no drag of its own');
d = base(); d.drag = { log: null, percent: null }; d.underlying.vol = null; d.underlying.vol_rank = null; v = describeLeveragedCheck(d);
ok(v.cost.big === '—' && /Not enough price history in SOXX/.test(v.cost.caption) && v.swing.big === '—', 'multiple known but the underlying has no swing: dash, says why');
d = base(); d.drag.percent = 0; v = describeLeveragedCheck(d); ok(v.cost.big === `${M}0.0%`, 'zero drag is shown');

// ---- no underlying (QPUX shape): fund-only swing, labelled with the fund ----
d = base(); d.ticker = 'QPUX'; d.fund.symbol = 'QPUX'; d.multiple = 2; d.underlying = { symbol: null, error: null, vol: null }; d.drag = { log: null, percent: null };
v = describeLeveragedCheck(d, PLAN);
ok(/No underlying matched/.test(v.trend.note) && v.trend.big === '—' && v.swing.title.includes('QPUX') && v.swing.big === '17.9%' && v.head.sub.includes('no underlying matched'), 'no underlying: trend says so; swing tile shows the FUND, labelled QPUX');
ok(v.swing.ruler !== null && /Wilder than 98%/.test(v.swing.caption), 'no underlying: the fund ranking drives the ruler');
ok(v.recovery.first.smooth === '+26%', 'no underlying: recovery rows still carry what the payload has');
d.recovery = [{ window: 20, level: 12, gain_pct: 30, smooth_underlying_pct: 14, with_drag_underlying_pct: null }]; v = describeLeveragedCheck(d);
ok(v.recovery.first.withDrag === null && v.recovery.first.smooth === '+14%', 'drag missing, smooth present: with-drag is null (the card omits it)');
d.fund.vol_rank = null; v = describeLeveragedCheck(d); ok(v.swing.ruler === null && v.swing.big === '17.9%', 'fund without a ranking: swing, no ruler');

// ---- failures ----
d = base(); d.underlying = { symbol: 'SOXX', error: 'RuntimeError', vol: null }; d.drag = { log: null, percent: null }; v = describeLeveragedCheck(d);
ok(/could not be loaded \(RuntimeError\)/.test(v.trend.note) && v.swing.big === '—' && /could not be loaded/.test(v.swing.caption) && v.cost.big === '—', 'underlying failed: all three tiles say so, no numbers');
d = base(); d.fund = { symbol: 'SOXL.NE', error: 'RuntimeError', close: null, vol: null, median_range_pct: null, vol_rank: null }; d.recovery = []; v = describeLeveragedCheck(d);
ok(v.notes.some((n) => /prices could not be loaded \(RuntimeError\)/.test(n)) && v.recovery.first === null && v.recovery.none === null && v.stop.text === '', 'fund failed: a note, no recovery block, no stop line');
d = base(); d.map_error = 'cycle in leveraged_underlyings.json at A'; v = describeLeveragedCheck(d); ok(v.footnotes.some((f) => /map problem/.test(f)), 'map error shown');

// ---- recovery states ----
d = base(); d.recovery = []; v = describeLeveragedCheck(d);
ok(v.recovery.first === null && /highest close of the last 20 sessions/.test(v.recovery.none), 'price at its high: says so, no table');
d = base(); d.recovery = [{ window: 60, level: 40.79, gain_pct: 348.2, smooth_underlying_pct: 64.88, with_drag_underlying_pct: 74.66 }]; v = describeLeveragedCheck(d);
ok(v.recovery.first.name === '60-day high' && v.recovery.more.length === 0, 'first row not the 20-day one: the label comes from the window');
d = base(); d.recovery = [{ window: 252, level: 74.21, gain_pct: 716, smooth_underlying_pct: 101, with_drag_underlying_pct: 113 }]; v = describeLeveragedCheck(d); ok(v.recovery.first.name === '1-year high', '252 -> 1-year high');
d = base(); d.recovery = [{ window: 20, level: NaN, gain_pct: 5 }, { window: 60, level: 10, gain_pct: Infinity }]; v = describeLeveragedCheck(d); ok(v.recovery.first === null, 'NaN / Infinity rows are skipped');
d = base(); d.multiple = null; d.recovery = [{ window: 20, level: 30, gain_pct: 25, smooth_underlying_pct: null, with_drag_underlying_pct: null }]; v = describeLeveragedCheck(d);
ok(v.recovery.first.smooth === null && v.recovery.first.withDrag === null && v.recovery.first.gain === '+25%', 'no multiple: fund gain kept, implied moves null');

// ---- stop line states ----
v = describeLeveragedCheck(base(), null); ok(v.stop.kind === 'range' && /no Trade Setup stop/i.test(v.stop.text) && !/times a normal/.test(v.stop.text), 'no plan: the range alone');
v = describeLeveragedCheck(base(), { state: 'no_atr' }); ok(v.stop.kind === 'range', 'plan not ok: range alone');
v = describeLeveragedCheck(base(), { state: 'ok', entry: 0, stop: -1 }); ok(v.stop.kind === 'range' && v, 'entry 0: no divide');
v = describeLeveragedCheck(base(), PLAN, true); ok(v.stop.kind === 'void' && /plan is void/.test(v.stop.text) && !/times a normal/.test(v.stop.text), 'void plan: said, no ratio');
d = base(); d.fund.median_range_pct = null; v = describeLeveragedCheck(d, PLAN); ok(v.stop.kind === 'norange' && /close only/.test(v.stop.text), 'close-only fund: says so, no ratio');
d = base(); d.fund.median_range_pct = 0; v = describeLeveragedCheck(d, PLAN); ok(v.stop.kind === 'norange' && v.stop.ratio === null && !/Infinity/.test(all(v)), 'range 0 is no range: no ratio, no Infinity');

// ---- guards ----
ok(describeLeveragedCheck(null) === null && describeLeveragedCheck({ applicable: false }) === null && describeLeveragedCheck('x') === null && describeLeveragedCheck({}) === null, 'null / false / garbage -> null');
d = base(); d.underlying.close = NaN; d.underlying.adx = 'x'; d.underlying.vol = Infinity; v = describeLeveragedCheck(d);
ok(v && !/NaN|Infinity|undefined|\bnull\b/.test(all(v).replace(/"[a-zA-Z]+":null/g, '').replace(/"met":null/g, '')), 'NaN / Infinity / strings never printed');
const words = describeLeveragedCheck(base(), PLAN); const text = [words.trend.title, words.trend.note, words.swing.caption, words.cost.caption, words.stop.text, words.footer, ...words.trend.chips.map((c) => c.label)].join(' ');
ok(!/\b(too choppy|avoid|should buy|strong|weak|bullish|bearish|safe|danger)\b/i.test(text), 'no verdict words in any tile text');
d = base(); d.underlying.sma200 = null; d.underlying.sma50 = null; d.underlying.sma50_rising = null; v = describeLeveragedCheck(d); ok(v.details.some(([k, val]) => /20 \/ 50 \/ 200/.test(k) && /—/.test(val)), 'missing averages show a dash in the details, not 0');
d = base(); d.fund.newest_date = '2026-11-26'; v = describeLeveragedCheck(d); ok(v.details.some(([k, val]) => k === 'Newest bars' && /different exchange calendars/.test(val)), 'differing newest dates in the details');

// ---- underlying read (Day 139): rows name the symbol, facts only, nothing invented ----
const READ = () => ({ levels: { support: { low: 130.75, high: 130.75, swings: 1 }, resistance: { low: 154.59, high: 162.96, swings: 5 }, support_window_pct: 20, resistance_window_pct: 30 },
  breakout: { level: 198.81, pct_from_level: -27.14, date: null }, rsi2: 91.0485, errors: {} });
d = base(); d.underlying.read = READ(); v = describeLeveragedCheck(d, PLAN);
ok(v.read && v.read.title === 'What SOXX shows (the fund follows it)' && v.read.rows.map((r) => r.id).join() === 'levels,breakout,rsi2', 'read: three rows, titled with the underlying');
ok(v.read.rows.every((r) => r.label.startsWith('SOXX ')), 'read: every row label names the symbol (Rule 63)');
ok(v.read.rows[0].text === 'Support 130.75 (turned 1×) · Resistance 154.59–162.96 (turned 5×)', 'read: levels text (single swing = a price, zone = a range, turn counts)');
ok(v.read.rows[1].text === '198.81. SOXX is 27.1% under it. No close above it in the last 10 sessions.', 'read: breakout text, plain facts');
ok(v.read.rows[2].text === '91', 'read: RSI(2) is a whole number');
ok(/Common trader rules, not tested\./.test(v.read.note) && /Saved bars to Nov 27\./.test(v.read.note), 'read: note says not tested and the bar date');
ok(!/NOT_READY|FAILED_BREAKOUT|EXTENDED|don't chase|failed|oversold|strong|weak|buy|sell|avoid/i.test(all(v.read)), 'read: no engine status code, no advice or verdict words');
d = base(); d.underlying.read = READ(); d.underlying.read.levels.support = null; d.underlying.read.levels.resistance = null; v = describeLeveragedCheck(d, PLAN);
ok(v.read.rows[0].text === 'No support zone within 20% below · No resistance zone within 30% above', 'read: no zones -> says so with the real window');
d = base(); d.underlying.read = READ(); d.underlying.read.breakout = { level: 41.59, pct_from_level: 2.5, date: '2026-11-24' }; v = describeLeveragedCheck(d, PLAN);
ok(v.read.rows[1].text === 'Closed above the 60-day high (41.59) on Nov 24. SOXX is now 2.5% above it.', 'read: a breakout in the last 10 sessions, dated');
d = base(); d.underlying.read = READ(); d.underlying.read.breakout.pct_from_level = 0; d.underlying.read.breakout.date = '2026-11-24'; v = describeLeveragedCheck(d, PLAN);
ok(/SOXX is now 0\.0% above it\./.test(v.read.rows[1].text), 'read: exactly at the high reads "above" (0.0%), never "under"');
d = base(); d.underlying.read = { levels: null, breakout: null, rsi2: null, errors: { levels: 'Need at least 60 completed daily bars, got 59', breakout: 'Need at least 80 bars, got 59', rsi2: 'not enough movement or history' } }; v = describeLeveragedCheck(d, PLAN);
ok(v.read.rows.length === 3 && v.read.rows.every((r) => /^Not shown: /.test(r.text)) && /got 59/.test(v.read.rows[0].text), 'read: every failed part says why, none is a number');
d = base(); d.underlying.read = READ(); delete d.underlying.read.levels.support.swings; v = describeLeveragedCheck(d, PLAN);
ok(v.read.rows[0].text.startsWith('Support 130.75 · Resistance') && !/undefined|NaN/.test(all(v.read)), 'read: a zone without a turn count prints no "undefined×"');
d = base(); d.underlying.read = READ(); d.underlying.read.rsi2 = 0; v = describeLeveragedCheck(d, PLAN);
ok(v.read.rows[2].text === '0', 'read: RSI(2) of 0 is shown (zero is not missing)');
d = base(); v = describeLeveragedCheck(d, PLAN); ok(v.read && /not available from this server version/.test(v.read.note) && v.read.rows.length === 0, 'read: old server without the field says so');
d = base(); d.underlying.symbol = null; d.underlying.read = READ(); v = describeLeveragedCheck(d, PLAN); ok(v.read === null, 'read: no underlying matched -> no block');
d = base(); d.underlying.error = 'RuntimeError'; d.underlying.read = READ(); v = describeLeveragedCheck(d, PLAN); ok(v.read === null, 'read: underlying failed -> no block');

// ---- stop line: structure fact and gap sentence (Day 139) ----
const Z = { low: 9.5, high: 10, swings: 3, side: 'support', nearest: true };
d = base(); v = describeLeveragedCheck(d, PLAN, false, Z);
ok(v.stop.zone === "The support zone's low edge is 9.50, 5.0% below the buy (10.00)." && v.stop.kind === 'ratio' && /The stop is 20\.6% below/.test(v.stop.text), 'stop: zone-low line added, the stop text is unchanged');
ok(v.stop.gap === 'A 3x fund can gap through a stop, so a loss can be bigger than planned.', 'stop: gap sentence uses the fund multiple');
d = base(); d.multiple = null; v = describeLeveragedCheck(d, PLAN, false, Z); ok(/^A leveraged fund can gap/.test(v.stop.gap), 'stop: gap sentence without a multiple');
v = describeLeveragedCheck(base(), PLAN, true, Z); ok(v.stop.zone === '', 'stop: zone line hidden when the plan is void');
v = describeLeveragedCheck(base(), PLAN, false, null); ok(v.stop.zone === '', 'stop: no zone -> no line');
v = describeLeveragedCheck(base(), PLAN, false, { low: 9, high: 9, swings: 1 }); ok(v.stop.zone === '', 'stop: a single-price zone below the buy has no low edge to show');
v = describeLeveragedCheck(base(), PLAN, false, { low: 10.5, high: 11, swings: 2 }); ok(v.stop.zone === '', 'stop: a zone above the buy is not shown (never a negative distance)');
v = describeLeveragedCheck(base(), { state: 'no_support' }, false, Z); ok(v.stop.zone === '', 'stop: no plan -> no zone line');
ok(!/buy it|sell|avoid|should/i.test(all(v.stop)), 'stop: no advice wording');

console.log(`${pass} passed, ${fail} failed`); process.exit(fail ? 1 : 0);
