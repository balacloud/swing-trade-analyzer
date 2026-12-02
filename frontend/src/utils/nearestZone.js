/**
 * nearestZone: the ONE place that finds the "nearest" support or resistance zone in /api/sr's `meta.zones` (Day 139, Golden Rule 59).
 * Before, utils/planStatus.js and utils/keyLevels.js each had their own copy of this lookup; the Leveraged Fund Check card needs it too.
 * Returns the zone object ({ low, high, swings, side, nearest, ... }) or null. A zone without finite low and high is not usable.
 */
const isNum = (x) => typeof x === 'number' && Number.isFinite(x);

export function nearestZone(zones, side) {
  return (Array.isArray(zones) ? zones : []).find((z) => z && z.nearest === true && z.side === side && isNum(z.low) && isNum(z.high)) || null;
}
