# Sectors tab: fix 1-week/1-month, show data dates, warn on missing or old funds

## Context
Sectors tab test (`docs/test/SectorsTab_20261203/REPORT.md`): strength/momentum/corners are right, but
(1) "1 week / 1 month" counts 4 and 20 sessions (all 11 rows wrong, 3 flip sign; W1, W6),
(2) the two lists are as of different dates and neither date is shown (M1, M2),
(3) a failed fund disappears silently and the short list is cached until 16:30 (W4).
User approved fixing these three. Strength/momentum maths (`rrg.compute_rrg`) is NOT changed.

## Changes

### 1. Week / month (`backend/rrg.py`, `backend/backend.py:2699-2707`)
- New pure `session_change(close, sessions)` in `rrg.py`: `close[-1] / close[-1-sessions] - 1` in %, rounded 2.
  Returns None when `len <= sessions`, or either value is not finite or the base is <= 0 (fixes the
  `Infinity` -> invalid JSON case). Week = 5, month = 21.
- Frontend `SectorLeaderboard.jsx:92`: show the line when either value exists; a missing one reads "—" (no "—%").

### 2. Data dates (one builder used by both routes, new `backend/rotation_status.py`)
- Reuse `data_quality.price_freshness` (sessions behind, tolerant 3+ rule, saved-copy, maybe-partial) and
  `market_time.is_forming_bar`. No new threshold.
- Each row (sector, size, cluster) gets `asOf` = last date its numbers are measured to (last common date with SPY),
  `finishedAsOf` = the same after `market_time.drop_forming_bar`, and `unfinished`. Numbers are not changed.
  **All "old" and "behind" comparisons use finished days only**, so a normal morning raises no warning.
- Each response gets `dataStatus`: `asOf` (newest row asOf), `unfinished` (that day was still trading when
  fetched), `fetchedAt` (New York time with offset), `spyEnds`, `newestFundDate`, `sessionsBehind`,
  `behindLevel`, `savedCopy` (symbols served from expired cache; read `df.attrs` BEFORE `df['close']`),
  `maybePartial`.
- Page: one date line per list (sector block incl. Cap Size; sub-industry block), e.g.
  "Prices to Dec 3, day not finished (fetched 11:14 ET)" / "Prices to Dec 2 close (fetched 11:22 ET)".
  Extra lines only when true: SPY's finished days end before the funds' do; 3+ trading days behind; saved copy
  used; "N rows include today's unfinished day" when only some do.
  A row whose `finishedAsOf` is older than the list's gets "Prices only to Nov 27" (reuse the existing row `note`).
- This line replaces "Last refreshed Nm ago" (it is frozen, W3).
- Pure text builder `frontend/src/utils/rotationNotes.js`; no date maths in the page (Golden Rule 59). Dates are
  written from the `YYYY-MM-DD` string itself (never `new Date('YYYY-MM-DD')`, which shows the day before in the
  Americas); fetch time is shown in `America/New_York` with "ET". `fetchedAt` is New York time with offset (the old
  `timestamp` is local with none; left as is).

### 3. Missing funds, no long-lived short list
- Sector route: instead of silent `continue`, collect `missing: [{etf, name, group, reason}]` for sectors and size
  funds. `reason` is one of fixed plain strings (no prices returned / not enough history / could not calculate);
  details go to the server log only. Zero sectors resolved -> HTTP 500 with an error, nothing cached.
- Page: "9 of 11 sector funds" in the header; a warning line naming missing funds and reason; a missing size fund
  keeps its card with "no data". `App.jsx:996,1602` rank tooltips use `sectorRotation.sectorCount` instead of 11.
- Sub-industry: errored clusters already show, but print the raw provider error (`backend.py:2948`). Use the same
  fixed reasons from one helper in `rotation_status.py`; full text to the log only. Add `retryable: true` when the
  price fetch itself failed (not for "only N bars"). All clusters errored -> still returns the list, short cache.
- How long a list is kept: one helper in `cache_manager.py` that reuses the existing TTL writer
  (`_set_cached_market_ttl`, `cache_manager.py:513`) and never goes past the normal expiry:
  - 10 minutes when a fund failed to download / calculate (retryable) or a saved copy was used (every source failed);
  - not past today 16:30 ET when the list includes today's unfinished day (else a 16:05 fetch is kept, and
    labelled "not finished", until the next day);
  - normal otherwise. "Not enough history" alone never shortens it (it would refetch every 10 minutes).
  Not "never cache": that would refetch on every page load (Analyze calls this route too) and spend provider limits.
- A fund whose data is merely old is shown and labelled (item 2), cached normally.

### Cache version
`RRG_CACHE_VERSION` 3 -> 4 (`backend.py:113`) so the stored wrong week/month values are dropped.
Effect: one fresh fetch of both lists after restart.

## Not in this change
`?period=` cache poisoning (W5), Refresh race (W7), silent failed cache clear (M4), bar capped at 100 +/- 6 (M3),
footer "Data from yfinance" (W2), chart label overlap, Scan-tab sentence. Strength maths, the sector/sub-industry
date mismatch itself (we show it, not change how prices are cached), hidden pullback screeners.

## Tests
- New offline `backend/test_rotation_status.py`: fake `yf.download` and `get_data_provider`, stub
  `get_cycles_endpoint` and `get_econ_endpoint` (FRED calls); redirect
  `cache_manager.DB_PATH`, `rate_limiter`, `circuit_breaker`, `attempt_log.DB_PATH` to temp before importing
  `backend`. Cases: week/month exact 5 and 21 sessions (hand-built series); too short -> None; zero base -> None
  and strict-JSON; one/size/all funds failing; SPY failing; short cache vs normal expiry (incl. ttl never longer
  than normal); stale fund asOf; SPY lagging; saved copy; unfinished day with injected clock; 16:05 fetch;
  Saturday; Monday before open; Friday 17:00 fetch read Monday; Christmas Eve; early-close day (says "not finished"
  until 16:30, known limit in `market_time.py`); mixed sub-industry rows; 20-bar fund keeps normal expiry.
- New `frontend/scripts/test_rotation_notes.mjs` (also run under `TZ=America/Los_Angeles` and `Asia/Kolkata`); extend `test_leaderboard_rows.mjs` if the row note changes.
- New headless page test `frontend/scripts/test_sectors_tab_states.js` (all API answers intercepted, incl. cache
  clear): complete, one sector missing, size fund missing, old row, SPY lag, saved copy, null month, 390 + 1280px,
  no console errors.
- `run_all_checks.sh`: add `test_rotation_status` to the backend name list; the `.mjs` test is picked up; add the
  page test as its own line in the full (not `--quick`) part. Add `dataStatus`, `asOf`, `missing` to the key check in
  `test_sector_rotation.py`.
- Mutation checks: put back -5/-21, drop the missing list, drop the 10-minute limit, drop the 16:30 limit; tests
  must fail.
- Live (before 16:30 ET effects noted): restart backend, one fetch of each route, recompute week/month for all 11
  independently (reuse the scratchpad oracle), read the real page at 390 and 1280px. `audit_cards.py` HB1 still passes.

## Files
`backend/rrg.py`, `backend/rotation_status.py` (new), `backend/backend.py` (two routes, version), `backend/cache_manager.py`,
`frontend/src/components/SectorRotationTab.jsx`, `SectorLeaderboard.jsx`, `frontend/src/utils/rotationNotes.js` (new),
`frontend/src/App.jsx` (2 tooltips), tests, `run_all_checks.sh`, API contract doc at session close.

## After approval
Copy to `docs/claude/design/SECTORS_TAB_FIX_PLAN_DAY140.md`, build, `/three-pass`, stamp with `--plan`.
No commit unless the user asks.

## Opus review (2026-12-03): GO WITH CHANGES, all applied
1. 16:05 fetch would stay "not finished" next day -> expiry capped at today 16:30. 2. Sub-industry morning false
warnings -> compare finished days only. 3. Dates one day early in browser -> build from string. 4. Raw provider
error on screen -> fixed reasons. 5. Saved copy kept all day -> 10 minutes; short history must not. 6. Reuse the
existing TTL writer; fetch time with offset. 7. Test must not make live calls; check-runner and key list.
Optional, not taken: Analyze "sector data missing" note, "partial" on Data Sources, size_signal wording.

## Build result (2026-12-03)
Built as planned. Full `run_all_checks.sh`: ALL OK (page checker 85/85, smoke audit 0 WRONG, Sectors rare states 27/27).
`test_rotation_status.py` 63 checks; mutation checks fail when each fix is removed (one gap found and closed: sector
absent from the download). Week/month recomputed independently for all 11: 0 differences. Edge pass found and fixed:
a repeated "today" row would count today as finished (`rotation_status._naive` now keeps one row per day); after that fix
the quick suite, the Sectors page test and the page checker (68/68, 4 tickers) passed again.
