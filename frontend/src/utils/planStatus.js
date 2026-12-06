/**
 * Is the Trade Setup plan already behind the live price? (Day 133)
 * Plan: docs/claude/design/PLAN_VOID_BELOW_SUPPORT_PLAN_DAY133.md (Opus review applied).
 *
 * The plan (Buy / Stop / Target) is built from completed bars and does NOT move with live ticks
 * (Day 126 decision). That fails when the price falls THROUGH the plan: a "wait for a dip to support"
 * Buy that sits above the market cannot be filled. This helper says so, in numbers only: no verdict
 * words, and no new threshold (only the plan's own levels are used).
 *
 * Rule (one place, Golden Rule 59):
 *   - void 'below_support': a usable live price is strictly below the nearest support zone's LOW.
 *   - void 'below_stop':    no support zone is known (legacy payload) and the live price is strictly below the plan's stop.
 *   - only the `live` and `recent` quote states can void a plan. `pre` / `post` quotes are thin and have no
 *     age limit, so they give `factOnly` (a muted line, no void styling).
 * Equal to the zone low is NOT void. A missing or unusable input returns void:false, never throws.
 *
 * Day 140: the opposite case. A usable (or pre/post) price strictly ABOVE the plan's target gives `aboveTarget`
 * (a muted fact line; the plan is not void and sizing stays on). Needed since the levels no longer follow the live price.
 */
import { calculateRiskReward } from './riskRewardCalc';
import { basisLabel, formatCloseDate } from './liveQuote';
import { levelsPrice } from './levelsPrice.js';

import { nearestZone } from './nearestZone.js';
const isNum = (v) => typeof v === 'number' && Number.isFinite(v);
const NONE = { void: false, factOnly: false, reason: null, zoneLow: null, zoneHigh: null, belowStop: false, livePrice: null, aboveTarget: false, target: null };

/**
 * @param {{stop:?number, target:?number, zones:?Array, livePrice:?number, liveState:?string}} args
 * @returns {{void:boolean, factOnly:boolean, reason:?('below_support'|'below_stop'), zoneLow:?number, zoneHigh:?number, belowStop:boolean, livePrice:?number, aboveTarget:boolean, target:?number}}
 */
export function planStatus(args) {
  try {
    const { stop = null, target = null, zones = null, livePrice = null, liveState = null } = args || {};
    if (!isNum(livePrice) || livePrice <= 0) return NONE;
    const usable = liveState === 'live' || liveState === 'recent';
    const thin = liveState === 'pre' || liveState === 'post';
    if (!usable && !thin) return NONE;                     // closed / unavailable / unknown: the card stays as it was

    const zone = nearestZone(zones, 'support');
    const belowStop = isNum(stop) && livePrice < stop;
    let reason = null;
    if (zone && livePrice < zone.low) reason = 'below_support';
    else if (!zone && belowStop) reason = 'below_stop';
    if (!reason) return isNum(target) && livePrice > target ? { ...NONE, aboveTarget: true, target, livePrice } : NONE;

    return {
      void: usable, factOnly: thin, reason,
      zoneLow: zone ? zone.low : null, zoneHigh: zone ? zone.high : null,
      belowStop, livePrice, aboveTarget: false, target: null,
    };
  } catch (e) {
    console.warn('[STA][planStatus] could not evaluate, plan shown as before', e);
    return NONE;
  }
}

/**
 * The card's own "last close": the price the levels were placed around (utils/levelsPrice.js), with its date.
 * Taken from /api/sr, not from the quote, so the card and its note agree to the cent (Golden Rule 63).
 */
export function lastCompletedClose(srData) {
  const meta = srData?.meta;
  const date = meta?.candle?.barComplete === false ? meta?.prevBar?.date : meta?.candle?.date;
  return { price: levelsPrice(srData), dateLabel: formatCloseDate(date) };
}

/**
 * Everything the two cards need, computed once in App.jsx.
 * `showLevelsNote`: Key Levels says what price it measured at when the live price is beyond the plan, or when today's
 * bar is forming and there is no live quote to compare with. With no plan there is nothing to be "beyond", so the note
 * shows whenever today's bar is forming or the live price differs from that close (Day 140, seen on NVDL).
 * @param {object|null} srData /api/sr answer
 * @param {object|null} live   useLiveQuote() result (utils/liveQuote.describeLiveQuote)
 */
export function planStatusFromSr(srData, live) {
  const plan = calculateRiskReward(srData);
  const close = lastCompletedClose(srData);
  const hasQuote = ['live', 'recent', 'pre', 'post'].includes(live?.state) && isNum(live?.price);
  const formingNoQuote = srData?.meta?.candle?.barComplete === false && !hasQuote && close.price != null;
  const none = { ...NONE, close: null, tradeTime: null, basis: null, levelsPrice: formingNoQuote ? close.price : null, showLevelsNote: formingNoQuote };
  // The card shows no plan in these states (PullbackPlan.jsx: no_data / no_support / no_price): the plan is never void or "above target" there
  // (Day 133 edge pass). With no support the Key Levels rows still exist, so they say what price they were measured at (Day 140).
  if (plan.state === 'no_data' || close.price == null) return none;
  if (plan.state === 'no_support') {
    const differs = hasQuote && live.price.toFixed(2) !== close.price.toFixed(2);
    const show = differs || srData?.meta?.candle?.barComplete === false;
    return { ...none, levelsPrice: show ? close.price : null, showLevelsNote: show };
  }
  const st = planStatus({
    stop: isNum(plan.stop) ? plan.stop : null,
    target: isNum(plan.target) ? plan.target : null,
    zones: srData?.meta?.zones,
    livePrice: live?.price,
    liveState: live?.state,
  });
  if (!st.void && !st.factOnly && !st.aboveTarget) return { ...st, ...none };
  const showLevelsNote = st.void || st.aboveTarget;
  return {
    ...st,
    close,
    tradeTime: live?.tradeTime || null,
    basis: basisLabel(live),
    levelsPrice: showLevelsNote ? close.price : null,
    showLevelsNote,
  };
}
