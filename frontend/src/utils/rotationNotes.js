/**
 * Plain-fact lines for the Sectors tab: the date a list's numbers are measured to, and what is missing or old.
 * Input: `dataStatus`, `missing` and row dates from /api/sectors/rotation and /api/sectors/sub-industry
 * (backend/rotation_status.py). Every judgement (unfinished day, days behind, saved copy) is made there; this file
 * only writes it out (Golden Rule 59). Pure, never throws; anything missing gives null or [].
 */
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "Dec 3" from "2026-12-03", written from the string itself: new Date('2026-12-03') is Dec 2 in the Americas. */
export function dayText(iso) {
  const m = typeof iso === 'string' ? /^\d{4}-(\d{2})-(\d{2})/.exec(iso) : null;
  if (!m || !MONTHS[Number(m[1]) - 1]) return null;
  return `${MONTHS[Number(m[1]) - 1]} ${Number(m[2])}`;
}

/** "Dec 3, 11:14 ET" from an ISO time with an offset, always on the New York clock. */
export function fetchedText(iso) {
  if (typeof iso !== 'string' || !/([+-]\d{2}:\d{2}|Z)$/.test(iso)) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  const f = new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/New_York', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  });
  const p = Object.fromEntries(f.formatToParts(d).map((x) => [x.type, x.value]));
  return `${p.month} ${p.day}, ${p.hour}:${p.minute} ET`;
}

/** { dateLine: string|null, warnings: string[] } for one list. */
export function listNotes(status) {
  const out = { dateLine: null, warnings: [] };
  if (!status || typeof status !== 'object') return out;
  const day = dayText(status.asOf);
  if (day) {
    const at = fetchedText(status.fetchedAt);
    const base = status.unfinished ? `Prices to ${day}, day not finished` : `Prices to ${day} close`;
    out.dateLine = at ? `${base} (fetched ${at})` : base;
    if (status.unfinished && status.unfinishedRows < status.rows) {
      out.warnings.push(`${status.unfinishedRows} of ${status.rows} rows include the unfinished day, ${day}.`);
    }
  }
  const spy = dayText(status.spyEnds);
  const funds = dayText(status.newestFundDate);
  if (spy && funds && status.spyEnds < status.newestFundDate) {
    out.warnings.push(`SPY prices end ${spy}, fund prices go to ${funds}.`);
  }
  if ((status.behindLevel === 'WARN' || status.behindLevel === 'FAIL') && Number.isFinite(status.sessionsBehind)) {
    out.warnings.push(`These prices are ${status.sessionsBehind} trading days behind.`);
  }
  if (Array.isArray(status.savedCopy) && status.savedCopy.length > 0) {
    const partial = status.maybePartial ? ' Its last day may be unfinished.' : '';
    out.warnings.push(`Saved prices used for ${status.savedCopy.join(', ')}: every price source failed.${partial}`);
  }
  return out;
}

/** "Prices only to Nov 27" for a row whose finished days end before the list's. */
export function rowDateNote(row, status) {
  if (!row?.finishedAsOf || !status?.finishedAsOf || !(row.finishedAsOf < status.finishedAsOf)) return null;
  return `Prices only to ${dayText(row.finishedAsOf)}`;
}

/** One line naming the funds that could not be shown, or null. */
export function missingText(missing) {
  if (!Array.isArray(missing) || missing.length === 0) return null;
  return `Not shown: ${missing.map((m) => `${m.name} (${m.etf}), ${m.reason}`).join('; ')}.`;
}

/** Joins the notes a row already has with its date note. */
export const joinNotes = (...notes) => notes.filter(Boolean).join('. ') || null;
