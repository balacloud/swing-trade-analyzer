/**
 * Leveraged Fund Check view builder, v2 (Day 137). Plans: docs/claude/design/LEVERAGED_FUND_CHECK_PLAN_DAY137.md and LEVERAGED_CARD_V2_PLAN_DAY137.md
 * (design: docs/claude/design/mockups/leveraged_fund_check_mockup.html, approved by the user).
 * Input: /api/leveraged/<ticker> payload (backend/leveraged_check.py), the Trade Setup plan from utils/riskRewardCalc.calculateRiskReward(srData)
 * (the ONE place the stop is computed, Golden Rule 59) and `planVoid` (utils/planStatus.planStatusFromSr(...).void).
 * Output: null when nothing should be shown, else a view model for components/LeveragedCheck.jsx. Three tiles answer three questions
 * (trend rules met, how wild, what holding costs), then one recovery row, one stop line, and folded details.
 * Facts only: counts, positions on the fund's own history and plain arithmetic. No verdict words. Every number is derived here from the payload
 * (the backend owns the maths); a missing number is skipped or says why, never shown as 0 (Number.isFinite guards, never `value &&`). Pure, never throws.
 */
const fin = (x) => typeof x === 'number' && Number.isFinite(x);
const p1 = (x) => `${x.toFixed(1)}%`;
const money = (x) => (fin(x) ? x.toFixed(2) : null);
const MINUS = '−';

const LEVEL_NAMES = { 20: '20-day high', 60: '60-day high', 252: '1-year high' };

function dayLabel(iso) {
  if (typeof iso !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return null;
  const d = new Date(`${iso}T12:00:00`);
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

/** "the last 2 years" only when the series really spans about that long; otherwise the real number of months. */
export function spanLabel(spanDays) {
  if (!fin(spanDays) || spanDays <= 0) return 'the saved history';
  if (spanDays >= 700) return 'the last 2 years';
  const months = Math.max(1, Math.round(spanDays / 30.4));
  return `the last ${months} month${months === 1 ? '' : 's'}`;
}

function swingTile(sym, vol, rank, fundSym, fundVol) {
  const t = { title: `2 · How wild is it? (${sym})`, big: fin(vol) ? p1(vol) : null, unit: fin(vol) ? 'a day' : null, ruler: null, caption: '', ariaLabel: null, spanText: null };
  if (!fin(vol)) {
    t.big = '—';
    t.caption = `Not enough price history to measure the last 20 sessions of ${sym}.`;
    return t;
  }
  const parts = [];
  if (rank && fin(rank.rank_pct) && fin(rank.median_pct)) {
    const span = spanLabel(rank.span_days);
    const wild = rank.is_max === true ? `Wilder than every other 20-day stretch in ${span}.` : `Wilder than ${Math.floor(rank.rank_pct)}% of the other 20-day stretches in ${span}.`;
    const pos = Math.max(2, Math.min(98, rank.rank_pct));
    t.ruler = { pos, usualPos: 50, left: 'calmest', right: 'wildest', span };
    parts.push(wild, `Usual: ${p1(rank.median_pct)} (grey tick).`);
    t.ariaLabel = `${sym} swing ${p1(vol)} a day. ${wild} Usual ${p1(rank.median_pct)}.`;
  } else {
    parts.push('Not enough history to rank this swing against its past.');
  }
  if (fundSym && fin(fundVol)) parts.push(`The fund moves ${p1(fundVol)} a day.`);
  t.caption = parts.join(' ');
  return t;
}

export function describeLeveragedCheck(data, plan = null, planVoid = false, supportZone = null) {
  try {
    if (!data || typeof data !== 'object' || data.applicable !== true) return null;
    const fund = data.fund || {};
    const und = data.underlying || {};
    const fSym = fund.symbol || data.ticker || 'the fund';
    const L = fin(data.multiple) ? data.multiple : null;
    const hold = fin(data.hold_sessions) ? data.hold_sessions : 15;
    const hasUnd = !!und.symbol;
    const undOk = hasUnd && !und.error && fin(und.close);
    const view = { ticker: data.ticker, notes: [], footnotes: [] };

    view.head = { title: 'Leveraged Fund Check', sub: `${fSym} · ${hasUnd ? `${L ? `${L}x of ` : 'follows '}${und.symbol}${L ? '' : ' · multiple not set'}` : 'no underlying matched'}` };
    if (fund.error) view.notes.push(`The fund's prices could not be loaded (${fund.error}), so its own numbers are not shown.`);

    // ---- tile 1: the user's four trend rules on the underlying ----
    const trend = { title: hasUnd ? `1 · Is the trend there? (${und.symbol})` : '1 · Is the trend there?', big: '—', unit: '', chips: [], note: '' };
    if (!hasUnd) {
      trend.note = 'No underlying matched for this fund, so there is no trend to check.';
    } else if (und.error) {
      trend.note = `${und.symbol}'s prices could not be loaded (${und.error}), so its trend is not shown.`;
    } else if (Array.isArray(und.checklist) && und.checklist.length) {
      const chips = und.checklist.map((r) => ({ id: r.id, label: r.label, met: r.met === true ? true : r.met === false ? false : null }));
      const metN = chips.filter((c) => c.met === true).length;
      const unk = chips.filter((c) => c.met === null).length;
      trend.chips = chips;
      if (unk === chips.length) { trend.big = '—'; trend.unit = 'not enough history'; trend.note = `${und.symbol} has too little history for any of the four rules.`; }
      else { trend.big = `${metN} of ${chips.length}`; trend.unit = 'rules met'; if (unk > 0) trend.note = `${unk} could not be checked (not enough history).`; }
    } else {
      trend.note = 'The trend rules are not available from this server version.';
    }
    view.trend = trend;

    // ---- tile 2: how wild ----
    if (undOk && fin(und.vol)) view.swing = swingTile(und.symbol, und.vol, und.vol_rank, fSym, fund.vol);
    else if (hasUnd && !und.error && !fin(und.vol)) view.swing = swingTile(und.symbol, null, null, fSym, fund.vol);
    else if (!hasUnd && fin(fund.vol)) view.swing = swingTile(fSym, fund.vol, fund.vol_rank, null, null);
    else view.swing = { title: `2 · How wild is it?`, big: '—', unit: '', ruler: null, caption: und.error ? `${und.symbol}'s prices could not be loaded, so its swing is not shown.` : 'Not enough price history to measure the swing.' };

    // ---- tile 3: what holding costs ----
    const dg = data.drag || {};
    const cost = { title: '3 · What does holding cost?', big: '—', unit: '', caption: '' };
    if (L !== null && L > 1 && fin(dg.percent)) {
      cost.big = `${MINUS}${p1(dg.percent)}`; cost.unit = `in ${hold} sessions`;
      cost.caption = `The fund ends this much lower than a smooth path would give, because it resets every day. Only if swings stay like the last ${fin(data.vol_window) ? data.vol_window : 20} sessions. Rough estimate: it ignores fees and financing.`;
    } else if (L === null) {
      cost.caption = "This fund's leverage multiple isn't set (2x or 3x?), so the cost can't be worked out. Set it in the leveraged map and this fills in.";
    } else if (L === 1) {
      cost.caption = 'This fund follows another fund with the same leverage, so it has no daily-reset cost of its own.';
    } else if (!hasUnd) {
      cost.caption = 'No underlying matched, so the cost of daily resetting cannot be worked out.';
    } else {
      cost.caption = `Not enough price history in ${und.symbol} to work out the cost.`;
    }
    view.cost = cost;

    // ---- recovery: one row, the rest folded ----
    const rows = [];
    for (const r of Array.isArray(data.recovery) ? data.recovery : []) {
      if (!fin(r.level) || !fin(r.gain_pct)) continue;
      rows.push({
        window: r.window,
        name: LEVEL_NAMES[r.window] || `${r.window}-session high`,
        level: money(r.level),
        gain: `+${r.gain_pct.toFixed(0)}%`,
        smooth: fin(r.smooth_underlying_pct) ? `+${r.smooth_underlying_pct.toFixed(0)}%` : null,
        withDrag: fin(r.with_drag_underlying_pct) ? `+${r.with_drag_underlying_pct.toFixed(0)}%` : null,
      });
    }
    view.recovery = { from: fin(fund.close) ? money(fund.close) : null, uSym: hasUnd ? und.symbol : null, first: rows[0] || null, more: rows.slice(1),
      none: !fund.error && fin(fund.close) && rows.length === 0 ? `${fSym} is at its highest close of the last 20 sessions, so there is no higher recent close to recover to.` : null };

    // ---- underlying read (Day 139): STA's own levels / breakout / RSI(2) engines run on the underlying; facts only, each row names the symbol ----
    view.read = null;
    if (hasUnd && !und.error) {
      const rd = und.read && typeof und.read === 'object' ? und.read : null;
      const sym = und.symbol;
      const read = { title: `What ${sym} shows (the fund follows it)`, rows: [], note: '' };
      if (!rd) {
        read.note = 'The underlying read is not available from this server version.';
      } else {
        const er = rd.errors || {};
        const zoneText = (z) => `${z.low === z.high ? money(z.high) : `${money(z.low)}–${money(z.high)}`}${fin(z.swings) ? ` (turned ${z.swings}×)` : ''}`;
        const lv = rd.levels;
        if (lv && typeof lv === 'object') {
          const wp = fin(lv.support_window_pct) ? Math.round(lv.support_window_pct) : null;
          const rp = fin(lv.resistance_window_pct) ? Math.round(lv.resistance_window_pct) : null;
          const sup = lv.support && fin(lv.support.low) && fin(lv.support.high) ? `Support ${zoneText(lv.support)}` : `No support zone${wp !== null ? ` within ${wp}% below` : ' in the window'}`;
          const res = lv.resistance && fin(lv.resistance.low) && fin(lv.resistance.high) ? `Resistance ${zoneText(lv.resistance)}` : `No resistance zone${rp !== null ? ` within ${rp}% above` : ' in the window'}`;
          read.rows.push({ id: 'levels', label: `${sym} levels`, text: `${sup} · ${res}` });
        } else {
          read.rows.push({ id: 'levels', label: `${sym} levels`, text: `Not shown: ${er.levels || 'no answer'}` });
        }
        const b = rd.breakout;
        if (b && typeof b === 'object' && fin(b.level) && fin(b.pct_from_level)) {
          const rel = `${p1(Math.abs(b.pct_from_level))} ${b.pct_from_level >= 0 ? 'above' : 'under'} it`;
          const bd = dayLabel(b.date);
          read.rows.push({ id: 'breakout', label: `${sym} 60-day high`, text: bd
            ? `Closed above the 60-day high (${money(b.level)}) on ${bd}. ${sym} is now ${rel}.`
            : `${money(b.level)}. ${sym} is ${rel}. No close above it in the last 10 sessions.` });
        } else {
          read.rows.push({ id: 'breakout', label: `${sym} 60-day high`, text: `Not shown: ${er.breakout || 'no answer'}` });
        }
        read.rows.push({ id: 'rsi2', label: `${sym} RSI(2)`, text: fin(rd.rsi2) ? `${Math.round(rd.rsi2)}` : `Not shown: ${er.rsi2 || 'no answer'}` });
        const ud0 = dayLabel(und.newest_date);
        read.note = `Common trader rules, not tested. The same engines as the Breakout and Mean Reversion cards, run on ${sym} instead of the fund.${ud0 ? ` Saved bars to ${ud0}.` : ''}`;
      }
      view.read = read;
    }

    // ---- stop line ----
    const range = fin(fund.median_range_pct) && fund.median_range_pct > 0 ? fund.median_range_pct : null;   // a zero range is no range (never divide by it)
    const stop = { kind: 'none', text: '', range, stopPct: null, ratio: null };
    const planOk = plan && plan.state === 'ok' && fin(plan.entry) && plan.entry > 0 && fin(plan.stop);
    const stopPct = planOk ? Math.abs((plan.entry - plan.stop) / plan.entry) * 100 : null;
    if (range === null) {
      stop.kind = 'norange';
      stop.text = fund.error ? '' : `No daily high and low in ${fSym}'s saved data (close only), so a stop can't be compared with its normal movement.`;
    } else if (planVoid) {
      stop.kind = 'void';
      stop.text = `A normal day's high-to-low range is ${p1(range)}. The Trade Setup plan is void (price is below its support zone), so its stop is not compared here.`;
    } else if (planOk && fin(stopPct) && stopPct > 0) {
      stop.kind = 'ratio'; stop.stopPct = stopPct; stop.ratio = stopPct / range;
      stop.text = `The stop is ${p1(stopPct)} below the buy price. A normal day's high-to-low range is ${p1(range)}. That is ${stop.ratio.toFixed(1)} times a normal day's range.`;
    } else {
      stop.kind = 'range';
      stop.text = `A normal day's high-to-low range is ${p1(range)}. There is no Trade Setup stop to compare it with.`;
    }
    // Day 139: the structure fact (the support zone's low edge, read from /api/sr's nearest zone by utils/nearestZone) and the gap sentence.
    // The stop NUMBER is untouched (utils/riskRewardCalc.js stays the one place). The zone line is hidden when the plan is void or has no stop.
    stop.zone = '';
    if (planOk && !planVoid && supportZone && fin(supportZone.low) && fin(supportZone.high) && supportZone.low < supportZone.high && plan.entry > supportZone.low) {
      stop.zone = `The support zone's low edge is ${money(supportZone.low)}, ${p1(((plan.entry - supportZone.low) / plan.entry) * 100)} below the buy (${money(plan.entry)}).`;
    }
    stop.gap = `${L ? `A ${L}x fund` : 'A leveraged fund'} can gap through a stop, so a loss can be bigger than planned.`;
    view.stop = stop;

    // ---- details (folded; stays in the page for the checks) ----
    const det = [];
    if (hasUnd && !und.error) {
      if (fin(und.close)) det.push([`${und.symbol} close`, money(und.close)]);
      const avgs = [und.sma20, und.sma50, und.sma200].map((v) => (fin(v) ? money(v) : '—'));
      if (avgs.some((a) => a !== '—')) det.push([`${und.symbol} 20 / 50 / 200-day average`, avgs.join(' / ')]);
      if (und.sma50_rising === true || und.sma50_rising === false) det.push(['50-day average rising', und.sma50_rising ? 'yes' : 'no']);
      if (fin(und.adx)) det.push([`${und.symbol} ADX, +DI, ${MINUS}DI`, `${und.adx.toFixed(1)}, ${fin(und.di_plus) ? und.di_plus.toFixed(1) : '—'}, ${fin(und.di_minus) ? und.di_minus.toFixed(1) : '—'}`]);
      if (fin(und.vol)) det.push([`${und.symbol} swing, last 20 days`, `${p1(und.vol)} a day`]);
    }
    if (fin(fund.vol)) det.push([`${fSym} swing, last 20 days`, `${p1(fund.vol)} a day`]);
    if (range !== null) det.push([`${fSym} typical daily range`, p1(range)]);
    const fd = dayLabel(fund.newest_date), ud = dayLabel(und.newest_date);
    if (fd && ud && fund.newest_date !== und.newest_date) det.push(['Newest bars', `${fSym} ${fd}, ${und.symbol} ${ud} (different exchange calendars)`]);
    else if (fd) det.push(['Newest bar', fd]);
    view.details = det;

    view.footer = 'Rules of thumb from your Reddit notes, not tested by STA. Closing prices, split-adjusted. Swing = the typical size of a daily move.';
    if (data.map_error) view.footnotes.push(`Underlying map problem: ${data.map_error}.`);
    return view;
  } catch (e) {
    return null;
  }
}
