# Remove the Scan Market tab (Day 137)

> **STATUS: PARKED (user, Day 137). Not built.** The Opus review was started and stopped before it returned: there is NO verdict yet, so `--plan-check` will refuse this plan until the review is run (Golden Rule 55). Next time: run the Opus review, apply its changes, then build.

## Context
User (Day 137): "the scan tab is not helpful at all, I want to totally remove it". The tab lives inline in `frontend/src/App.jsx` (no component file). It holds: strategy + market-index pickers, a "Scan" button (TradingView screener, plus watchlist strategies nirmal / masterFramework / hub), an "MR Signals" button, a sector-filter banner, a results table with a Breakout badge column, and an empty state. Removing it also removes the only consumer of the Sectors tab's "Scan stocks in <sector> →" button, so that button goes too (it would otherwise switch to a tab that no longer exists).

Per Golden Rules 55/64: this plan -> `docs/claude/design/REMOVE_SCAN_TAB_PLAN_DAY137.md` -> Opus review (ask user first) -> build -> `/three-pass` -> stamp with `--plan`.

## Decision for the user (default in bold)
Backend routes `/api/scan/tradingview`, `/api/scan/strategies`, `/api/mr/scan` become unused by the app. **Leave them in place this session** (zero risk to `daily_job.py`, `/breakout-watch`, backtests; list them as dead routes next to ROADMAP #19(c)). `/api/breakout/batch` stays regardless (the `/breakout-watch` skill calls it). Deleting the backend routes is a separate, small follow-up if wanted.

## Changes (frontend only)
1. `frontend/src/App.jsx`
   - Delete the tab button (`setActiveTab('scan')`, "🔍 Scan Market", ~L815) and the whole `{activeTab === 'scan' && (...)}` block (~L1362-1705, ends before the SECTORS TAB comment).
   - Delete scan-only state and handlers: `scanLoading/scanError/scanResults`, `mrScanLoading/mrScanError/mrScanResults`, `selectedStrategy/strategies/selectedMarketIndex`, `breakoutBadges/breakoutBadgesLoading/breakoutBadgesRequested`, `scanRequestIdRef`, `sectorFilter`, `handleScanForSector`, `loadBreakoutBadges`, `runScan`, `runMrScan`, the mount effect that calls `fetchScanStrategies`, and the resets of scan state (~L282-284).
   - Update the `activeTab` comment; trim the import line (`fetchScanStrategies, fetchScanResults, fetchBreakoutBatch, fetchMRScan`).
   - Keep `getSectorContext` (used by the Analyze header, L975). Check each deleted item with grep for other readers before removing (Golden Rule 54; ENGINEER "find every copy").
   - Footer version -> v4.75.
2. `frontend/src/components/SectorRotationTab.jsx`: remove the `onScanForSector` prop and the `onScan` field on rows; `SectorLeaderboard.jsx` (~L95): drop the "Scan stocks in ... →" button; `utils/leaderboardRows.js`: drop `onScan` from the doc comment / pass-through (check its test).
3. `frontend/src/services/api.js`: delete `fetchScanStrategies`, `fetchScanResults`, `fetchBreakoutBatch`, `fetchMRScan` (only App.jsx used them; re-grep first). Keep the rest.
4. Tests/scripts: grep `frontend/scripts`, `test_*` and `run_all_checks.sh` for scan-tab references (none found in a first grep except the Data Sources reader's unrelated word "scan"); fix any that appear. Check `leaderboardRows` test for `onScan`.
5. Docs (at close): ROADMAP/README (README documents the Scan tab and its three endpoints: mark the tab removed, endpoints "unused by the app"), KNOWN_ISSUES (Medium "Sectors batch ... bypass" unaffected), CLAUDE_CONTEXT, status Day 137, memory. The "Scan, Sectors, Context data audit" priority becomes "Sectors, Context" (Scan is gone).
6. Other places that mention the Scan tab: `/breakout-watch` skill text mentions "the Scan tab's badge column" in ROADMAP #15 and README; update wording (the skill itself is unchanged and still works).

## Not changed
`/api/breakout/*` routes and the skill; the three scan routes (see decision); `tradingview_screener` backend module; paper-trading and backtests.

## Verification
- `cd frontend && npm run build` (or the dev server compiles with no unused-variable or missing-reference errors).
- Frontend tests: `test_analyze_checks`, `test_data_sources_view`, leaderboard tests; backend tests unaffected (re-run `run_all_checks.sh` anyway).
- Real page (Puppeteer, headless 'shell'): tab bar has no "Scan Market"; Analyze, Sectors (no "Scan stocks" link, leaderboard still renders), Context, Value, Data Sources, Settings tabs open with no console errors; `node scripts/ui-verify-checklist.js AAPL SOXL.NE NVDA RIVN` passes; screenshot of the tab bar at 390 px and desktop.
- Mutation-style check: grep the built bundle for `Market Scanner`, `scan/tradingview` (should be absent).
- Three passes + stamp with `--plan`.
