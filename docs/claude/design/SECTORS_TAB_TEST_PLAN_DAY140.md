# Sectors tab test plan (Day 140, 2026-12-03)

Request (user): "create a test plan for this entire page, be very skeptical and do detailed testing of data which is showing in this screen, matches backend code etc".

**Scope:** testing and reporting only. No app code changes. Anything found goes in the report; fixes get their own plan.

## 1. What is on the page

| Block | Source | Code |
|---|---|---|
| Header: title, "11 SPDR sector ETFs", "Last refreshed N ago", Refresh button | `sectorRotation.timestamp` | `SectorRotationTab.jsx` |
| Cap Size strip: QQQ, MDY, IWM (name, strength, momentum, arrow, corner) | `/api/sectors/rotation` `size_rotation` | `backend.py` `get_sector_rotation` |
| Sector table: 11 rows (name, ETF, strength bar and number, momentum, 5-week line, corner pill, "Moved" note, short-history note) | `sectors[]` | `SectorLeaderboard.jsx`, `leaderboardRows.js` |
| Opened row: 5 weekly strength boxes, "1 week / 1 month", "Scan stocks in X" | `tail`, `weekChange`, `monthChange` | same |
| "Show chart": RRG chart with trails | same rows | `RrgChart.jsx`, `rrgChart.js` |
| Sub-Industry Watch (lazy): rows, chart, "Unavailable", "Same fund as a sector row", "No thematic proxy" | `/api/sectors/sub-industry` | `get_sub_industry_rotation`, `sub_industry_clusters.py` |
| Footer: "Data from yfinance · weekly closes vs SPY · cached per trading day" (really: kept until the next weekday 16:30 ET, holidays not skipped) | static text | `SectorRotationTab.jsx` |
| Two pullback screeners | hidden (`SHOW_PULLBACK_SCREENERS = false`) | only checked to be hidden |

Other consumers of `/api/sectors/rotation`: the Analyze page sector line, the Scan tab sector filter and banner, and rank tooltips (`getSectorContext`). Analyze also WRITES the tab's data (`App.jsx` `data.sectorRotation`). Size-fund entries have no `tail`, `price`, `weekChange` or `monthChange`.

## 2. Rules for the test

1. **Independent oracle.** The expected strength and momentum are re-implemented in the test from the written rule (weekly Friday closes of fund/SPY; 10-week over 26-week average x 100; momentum = ratio over ratio 4 weeks ago x 100 - 100; short window scaled when history is short). The oracle does not import `rrg.py`.
2. **Reproduce the exact snapshot.** First work out from the answer's `timestamp` (local, no zone) whether it holds an unfinished bar (fetched during a session) or not (before the open, after the close, non-trading day). If it does, the oracle uses fresh history up to the day before plus the cached `price` as today's close, and takes SPY (and each size fund, which has no `price`) from a Yahoo 1-minute bar at that time; if no minute bar, today's point gets the wider tolerance and is marked so. The oracle copies two details of the written rule exactly: long window = min(26, weeks - 4) counting the unfinished week, short window = max(3, round(long x 10/26)) with Python rounding; values are rounded to 2 decimals before the corner is decided.
3. **Tolerances, fixed before running:**
   - Same source (Yahoo), weekly trail points that use completed weeks only: within 0.02.
   - Same source, current point and week/month change: within 0.05 with SPY at fetch time, else within 0.20.
   - Second source (Alpaca, completed days only, adjustment `all` to match Yahoo's dividend-adjusted prices): strength and momentum within 0.5; corners must agree unless the value is within 0.5 of a corner line (then FRAGILE). A fund over 0.5 is first checked for a dividend or split before it is called WRONG.
   - The oracle shares Yahoo's data, so it proves the maths only; bad data can only be caught by B4/C7/B7.
4. **Verdicts:** PASS, WRONG (number or sentence does not match), MISLEADING (matches code but a reader would conclude something false), FRAGILE, UNVERIFIED (with reason). A check that could not run is never a pass.
5. **Exhaustive:** all 11 sectors, all 3 size funds, all 21 sub-industry clusters. No sampling.
6. **Safety:**
   - A GET is not harmless: on a cold cache the rotation route downloads, calls FRED and writes `market_cache`; the sub-industry route makes about 22 provider-chain calls (Twelve Data first, 8/min). So before every phase that touches the live backend or the real page, read `market_cache.expires_at` for `SECTOR_ROTATION` and `SUB_INDUSTRY_ROTATION` from SQLite opened read-only; if missing or expired, do not call that route. Amended after a read-only check (11:22 ET): `SECTOR_ROTATION` is cached; `SUB_INDUSTRY_ROTATION` is not. The provider chain is Alpaca first (`orchestrator.py:107`), 13 of the proxies and SPY already hold today's bars and 8 need an Alpaca call, so ONE normal sub-industry fill (what opening that section does) is allowed. A cache hit still writes one `cache_stats` row; accepted and stated.
   - No test imports STA's provider chain. The second source calls Alpaca's data API directly with the key from `.env` (header only, never printed, no breaker or cache writes); no Twelve Data or Tradier calls.
   - Fault injection runs the Flask function in a separate process with `yf.download`, the cache read/write functions and the macro calls replaced by fakes, and cache / provider-state / attempt-log paths redirected to a temp folder.
   - In the browser every `POST /api/cache/clear` is intercepted. Analyze-page checks (E13) are served from intercepted copies for the sector call; if that is not possible, E13 is done by code and API reading only.
   - All live-cache checks must finish before 16:30 ET (cache expiry).

## 3. Test cases

### A. Existing tests (baseline)
`test_rrg.py`, `test_sector_rotation.py`, `test_sub_industry_rotation.py`, `test_leaderboard_rows.mjs`, `test_rrg_chart.mjs`. Note what each does NOT check.

### B. Data: sectors and size funds (14 tickers + SPY)
- B1 strength, momentum, corner, 5 trail points: oracle vs API.
- B1/B2 scope: size funds have only strength, momentum and corner.
- B2 `price`, `weekChange`, `monthChange` (sectors only): against 5 and 21 sessions back (expected from the labels), and against what the code does (4 and 20). Show both for all 11.
- B3 on-screen order equals strength order (the screen sorts by `rsRatio` itself); tie handling; `rank` checked only where it is shown (Analyze and Scan tooltips, Scan banner, which hard-code "/11").
- B4 second source (Alpaca): same numbers, same corners.
- B5 Yahoo data quality: bar count, last bar date per ticker, gaps, duplicated dates, zero or NaN closes, any single-day move over 8% (split or bad print check), dividend adjustment on or off (`auto_adjust`).
- B6 date alignment: every fund and SPY end on the same date.
- B7 IBKR spot check (already run today for XLV, QQQ, MDY, IWM, SPY); extend with IBKR only where B1 or B4 disagree.

### C. Data: sub-industry (21 clusters)
- C1 oracle vs API for every resolved proxy.
- C2 which provider served each proxy and SPY (read from the cache, read-only). A proxy and SPY on different adjustment bases is WRONG, not a note.
- C3 proxy history length vs `shortHistory`, `weeks`, `usableDays`.
- C4 covered-by-sector list equals clusters whose proxy is a sector ETF; two clusters on XLK; rows shown + covered + (errored and not covered) equals 21; a covered cluster that failed appears only in the covered line (note it).
- C5 an XLK cluster's numbers vs the XLK sector row (same fund, two data paths: same number expected; "One label, one number").
- C6 error text shown on screen: no key, no URL, understandable.
- C7 second source for each proxy where one exists.
- C8 proxy honesty: does each proxy still match its theme label (read the list; flag disclosed loose fits that the page does not disclose).

### D. Backend behaviour (fault injection, fakes only)
- D1 one sector or size fund fails to download: dropped silently, page still says 11, "/11" tooltips wrong, partial answer cached.
- D2 SPY fails; all fail; empty frame.
- D3 one fund is one day (or one week) stale: is it labelled.
- D4 short history (20, 40, 60 bars), NaN rows, zero price (a zero 5th- or 21st-back close gives Infinity: invalid JSON).
- D5 `?period=` on a cold cache (both routes): is a different-history answer stored under the shared key and served to everyone.
- D6 cache: expiry for fetches at 09:45, 16:05, Friday, and a holiday; `rrgVersion` mismatch is a miss; a cached answer carries `cached`.
- D7 timestamp: local time without zone; what the browser shows.
- D8 JSON validity (no NaN) in both live answers.
- D9 exact boundaries: strength 100.00, momentum 0.00, and values that round onto the line.
- D10 `size_signal` and `macro_alignment`: computed (with FRED calls) but not shown on this tab.
- D11 `?type=market` clear: what else it wipes (Context tab caches) compared with the Refresh tooltip.

### E. Frontend vs API (real page, headless browser, port 3000)
- E1 every visible number, name, ticker, corner, arrow and colour equals the API: size strip, 11 rows, opened rows (trail boxes, week/month line), sub-industry rows.
- E2 bar side and width; clamping at +/-6 (how many rows look identical because they are clamped).
- E3 5-week line shape follows the trail values.
- E4 "Moved" note appears exactly when raw API `tail[-2].quadrant` differs from `quadrant` (oracle reads the raw answer, not `leaderboardRows`).
- E5 chart: every dot's position recomputed from its values; corner colour; trail order; overlapping labels; labels past the right edge.
- E6 "Last refreshed": after time passes without new data, does the text update; does it describe fetch time, not data date.
- E7 Refresh button: calls market-cache clear then refetches; sub-industry refetches when open; clear FAILS (does the page look refreshed); Refresh during a sub-industry load (older answer arriving last); Analyze run overwriting the tab's data, and an Analyze run whose sector call fails.
- E8 rare states (intercepted answers): 500 error, backend unreachable, non-JSON error body, 10 sectors only, missing size fund, unknown corner (size strip falls back to Lagging red), null momentum (row hidden with no trace), null month change with a week change, empty clusters.
- E9 widths 390px and 1280px: no clipping or horizontal scroll caused by this tab.
- E10 console errors.
- E11 hidden screeners are not rendered and are not requested.
- E12 "Scan stocks in X": lands on Scan with the right filter for all 11 sectors; mapping sends each GICS and TradingView sector name to one ETF; Scan sentence "Run a new scan with the sector filter active" against what the scan request sends; banner corner/rank after new data.
- E13 Analyze page sector line for one stock equals the Sectors tab values for that sector.

### F. Words on the page (every sentence graded)
Each fixed sentence and label is graded against the code and data: header ("11 SPDR sector ETFs"), "Large, mid and small caps against SPY" (QQQ is Nasdaq-100), leaderboard help text ("stronger than its own recent level", "Line = last 5 weeks"), "1 week", "1 month", "N wk ago" / "now", "this week", chart caption ("Built like the Bloomberg / StockCharts rotation chart"), footer ("Data from yfinance" while sub-industry uses STA's provider chain; "cached per trading day"), Refresh tooltip.

### G. Does the number mean what a reader thinks (reported, not pass/fail)
- G1 for each sector: corner vs the fund's own 5- and 21-session move relative to SPY (how often "Leading" sits next to a recent underperformance).
- G2 how many corners change if today's unfinished week is dropped (all 14 + sub-industry).
- G3 how many rows are within 0.25 of a corner line.

## 4. Suspected before testing (to be proven or cleared)
1. `weekChange` / `monthChange` use `iloc[-5]` / `iloc[-21]`: 4 and 20 sessions (already measured on XLV).
2. Footer data source is wrong for the sub-industry section.
3. A failed sector download is silently dropped and cached.
4. `?period=` can poison the shared cache.
5. "Last refreshed" text freezes at its first value.

## 5. Output
`docs/test/SectorsTab_20261203/REPORT.md`: counts by verdict, every WRONG and MISLEADING item with evidence and file:line, UNVERIFIED list with reasons, and a short plain-English summary for the user. Known Issues updated only if the user asks.

## 6. Opus review (2026-12-03)

**Verdict: GO WITH CHANGES.** All changes below are applied above.

1. Safety: a GET can fill the cache and spend quota (cache check added, 16:30 limit); the second source no longer goes through STA's provider chain; clear-failure path added.
2. Oracle: size funds lack tail/price/week/month; a cached answer may have no unfinished bar; window rounding and round-before-corner copied exactly; Alpaca adjustment basis matched.
3. Criteria fixed: B3 (screen sorts itself), C4 count, E4 oracle, C2 verdict.
4. Added targets: Analyze overwriting the tab, "/11" tooltips, Scan sentence and frozen banner, silently hidden rows, unknown corner shown red, unused size signal and macro calls, Refresh wiping the whole market cache, zero close giving invalid JSON, late answers winning, cache expiry ignoring holidays.
