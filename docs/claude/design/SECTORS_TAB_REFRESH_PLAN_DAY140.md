# Sectors tab: true footer, late answers cannot win, failed Refresh says so

## Context
Follow-up to commit 14017d2d. Sectors test report (`docs/test/SectorsTab_20261203/REPORT.md`) still open:
W2 footer says "Data from yfinance" but sub-industry prices come from STA's provider chain; W7 an older answer that
arrives late replaces a newer one; M4 a Refresh whose cache clear fails looks successful. Mostly frontend, plus one
small backend change so the server cannot hand an old answer to a newer request (found by the Opus review).

## Changes

### 1. Footer (`SectorRotationTab.jsx` ~599)
"Sectors and cap size: prices from Yahoo · Sub-industry: STA's price sources · weekly closes vs SPY · cached per
trading day". No provider order is named (it can change).
Refresh tooltip made true too: sectors are downloaded again; sub-industry is recalculated from STA's saved daily
prices (a market-cache clear leaves the saved daily prices alone).

### 2. Only the newest request may set the data
- New pure `frontend/src/utils/latestOnly.js`: `createLatestGuard()` with `next()` (start a request, returns a token),
  `token()` (current), `isCurrent(token)`.
- Sector list, `App.jsx`: one guard in a ref. `loadSectorRotation` (mount, Retry, Refresh Session) and
  `handleSectorRefresh` (token taken at the click, before the clear) call `next()`; success and error are applied
  only if current. Analyze (`~443`, `~491`) reads `token()` before `fetchFullAnalysisData` and applies
  `data.sectorRotation` only if no newer sector request started meanwhile. `setSectorRefreshing(false)` always runs.
- Sub-industry, `SubIndustryWatchSection`: own guard. `load()` calls `next()` and ignores a superseded answer or error.
  The refresh-signal effect also calls `next()` and `setLoading(false)` before discarding data, so an in-flight answer
  cannot fill a collapsed section; the next expand loads again.

### 3. Failed Refresh is visible (`App.jsx` `handleSectorRefresh`, `SectorRotationTab.jsx`)
- If `clearMarketCache()` throws: still refetch, and set `sectorRefreshWarning`. Shown under the header:
  "Refresh did not work: the saved lists could not be cleared. These may be the same numbers as before."
- Cleared at the start of the next Refresh, Retry or Refresh Session. No server error text on screen (console only).

### 4. A clear also cancels older saves on the server (`cache_manager.py`, both rotation routes)
A request that started before the clear can finish after it and save the old list, which the next request then gets.
- `cache_manager`: a process counter `market_generation()`, raised by `clear_cache` whenever it deletes market rows.
- `set_cached_market(..., generation=None)`: if a generation is given and the counter has moved, do not save (log it).
  Check, save and clear share one lock. Each rotation route reads the counter before fetching and passes it.
- Other callers are unchanged.

## Rules for the guard (from review)
- Analyze: read `token()` before its fetch; apply only if still current, then call `next()` so an older request still
  in flight (e.g. the startup fetch failing late) cannot replace good data with the error page.
- `handleSectorRefresh`: set the warning only if the click's token is still current; the refresh signal and
  `setSectorRefreshing(false)` always run.
- Sub-industry guard lives in a `useRef`. A superseded `load()` touches nothing, including `loading`. The signal effect
  also runs on mount (value starts at 0, twice under StrictMode); `next()` + `setLoading(false)` is harmless there.
- Collapse then expand while loading, with no Refresh, keeps waiting for the same request (correct, not stuck).
- One-line TODO at `SHOW_PULLBACK_SCREENERS`: same race pattern there.

## Not in this change
`?period=` cache key (W5), bar cap (M3), chart label overlap, Scan-tab sentence, hidden screeners
(they have the same race pattern but are not rendered).

## Tests
- `frontend/scripts/test_latest_only.mjs` (picked up by `run_all_checks.sh`).
- Backend, in `test_rotation_status.py`: a clear during a fetch -> that list is not saved, the next request fetches
  again; no clear -> saved; callers without a generation unchanged.
- Extend `scripts/test_sectors_tab_states.js` with per-request control (hold or delay each answer; fail only
  `/api/cache/clear?type=market`; plant the Analyze data requests): footer text; clear fails ->
  warning, same page still shows data; next good Refresh removes it; slow first sector answer + Refresh -> newest
  stays; slow first sub-industry answer + Refresh while open -> newest stays; same while collapsed -> expand shows
  newest; superseded error does not replace good data; Refresh button re-enabled in every case; no console errors
  other than the planted failure; Analyze answer then late startup error -> data stays; Refresh Session during a
  pending clear that then fails -> no warning; leave the tab while sub-industry loads, return, expand -> loads.
- Mutation checks: remove each guard check and the warning; tests must fail.
- Full `./run_all_checks.sh` (the page test is skipped by `--quick`), restart backend, real page at 390 and 1280px (cache clear intercepted).

## After approval
Copy to `docs/claude/design/SECTORS_TAB_REFRESH_PLAN_DAY140.md`, build, `/three-pass`, stamp with `--plan`.
No commit unless the user asks.

## Opus review (2026-12-03): GO WITH CHANGES, all applied
1. Server could still return an old answer -> change 4. 2. Late startup error could wipe Analyze data -> `next()`.
3. Warning could return after being cleared -> token check. 4. Guard in a ref; effect runs on mount; superseded load
touches nothing. 5-6. Page test needs per-request control, full run, four more cases. Optional taken: keep "cached per
trading day", true tooltip, TODO for hidden screeners.

## Build result (2026-12-03)
Built as planned, plus one fix from the edge-case pass: an Analyze started while the tab's Refresh was still running
could apply the list from before the clear and cancel the Refresh. Analyze now leaves the sector list alone in that
case (`sectorRefreshBusyRef`). Mutation checks: removing each guard, the warning, or the server-side save cancel
makes tests fail. Final full `run_all_checks.sh`: ALL OK (page checker 85/85, Sectors page 47/47, smoke audit 0 WRONG).
An earlier full run failed 2 page-checker rows (A12, RIVN and F: ladder gap differs by 0.1 from rounding, Analyze
page, not touched here); both reruns passed. Real page read at 390 and 1280px: no console errors.
