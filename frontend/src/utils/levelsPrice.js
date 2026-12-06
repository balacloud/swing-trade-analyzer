/**
 * The one price the support/resistance zones, the Trade Setup card and Key Levels measure from (Day 140,
 * plan TQQQ_FUND_AND_LEVELS_PRICE_PLAN_DAY140.md): /api/sr `meta.levelsPrice`, the last COMPLETED close.
 * `currentPrice` stays the live price. Fallback for a payload without the field (legacy engine, old response):
 * the previous bar's close while today's bar forms, else currentPrice. Null when nothing usable. Pure.
 */
const usable = (v) => typeof v === 'number' && Number.isFinite(v) && v > 0;

export function levelsPrice(srData) {
  const meta = srData?.meta;
  if (usable(meta?.levelsPrice)) return meta.levelsPrice;
  if (meta?.candle?.barComplete === false && usable(meta?.prevBar?.close)) return meta.prevBar.close;
  return usable(srData?.currentPrice) ? srData.currentPrice : null;
}
