# Sectors tab test report (2026-12-03)

Plan: `docs/claude/design/SECTORS_TAB_TEST_PLAN_DAY140.md` (Opus review: GO WITH CHANGES, applied). No app code was changed.

## Summary

- The strength, momentum, corner, 5-week line, bar, "Moved" note and chart positions are correct.
- The "1 week / 1 month" line is wrong on all 11 sectors.
- Several failures are silent, and the two halves of the page are as of different dates with no date shown.

## What passed

| Check | Result |
|---|---|
| 11 sectors + 3 size funds: strength, momentum, corner, completed-week trail, against independent code on the same snapshot | match (largest difference 0.01) |
| 21 sub-industry themes: same, on the price frames STA had cached | 21 of 21 match |
| Second price source (Alpaca, dividend-adjusted, completed days to Dec 2), 29 funds + SPY | strength/momentum within 0.01, same corner, closes within 0.02% |
| Yahoo data quality, 30 tickers | all end Dec 3; no duplicate, zero or negative closes; no gap over 5 days. Moves over 8% are confirmed by Alpaca |
| Screen against backend answer (headless browser) | 362 checks, 0 failed. Includes all 11 Scan buttons and both charts |
| Refresh button | sends cache clear, then refetches both blocks |
| Hidden pullback screeners | not shown, not requested |
| Sector-name mapping | 49 names, none mapped twice |
| Existing tests (`test_rrg`, `test_sector_rotation`, `test_sub_industry_rotation`, leaderboard rows, RRG chart) | all pass; none catches the week/month error |

## WRONG

| # | Finding | Evidence | Where |
|---|---|---|---|
| W1 | "1 week" is 4 sessions, "1 month" is 20. All 11 rows. Three change sign: XLB week -0.29 -> +1.54; XLP month -0.80 -> +2.54; XLY month -1.46 -> +2.74. Largest gap XLE month -0.59 vs -5.29 | recompute; XLV also against IBKR weekly data | `backend.py:2704,2706` |
| W2 | Footer says "Data from yfinance". All sub-industry prices came from Alpaca | cache source column | `SectorRotationTab.jsx:576` |
| W3 | "Last refreshed N ago" never updates while the tab stays open | clock moved +3 h and waited 65 s: text unchanged | `SectorRotationTab.jsx:494-503` |
| W4 | A failed sector or size fund vanishes. HTTP 200, no note, header still says 11, and the partial answer is cached until 16:30. All 11 failing also returns 200 and is cached | fault injection D1, D2; browser E8 | `backend.py:2686-2723, 2738-2755`; `SectorRotationTab.jsx:543` |
| W5 | `?period=` is not part of the cache key. `/api/sectors/rotation?period=3mo` on a cold cache stores 0 sectors for everyone until 16:30. Same for sub-industry. No button sends this; only a direct URL | fault injection D5 | `backend.py:2652-2658, 2865-2874` |
| W6 | A zero close 5 or 21 bars back writes `Infinity`; the whole tab then fails to load. No zero close in today's data | D4; browser E8 | `backend.py:2704-2706` |
| W7 | Refresh while Sub-Industry is loading: the older answer can arrive last and win | browser E7c: older value stayed on screen | `SectorRotationTab.jsx:69-108` |

## MISLEADING

| # | Finding |
|---|---|
| M1 | **Two dates on one page, neither shown.** Sector rows: Dec 3 at 11:14 (unfinished day). Sub-industry rows: Dec 2 close, although fetched at 11:22, because SPY's cached prices were from Dec 2 evening. XLK would read 97.40 above and 97.29 below (the XLK themes are not repeated as rows) |
| M2 | A fund, or SPY, with old prices (1, 5 or 30 sessions) is shown with no label. The sub-industry route also ignores the "served from expired cache" marker (`orchestrator.py` sets it; code reading only) |
| M3 | The strength bar stops at 100 +/- 6. In Sub-Industry **11 of 15 bars are full length**, so WGMI at 67 looks like a fund at 94. In the sector list XLV and XLE are full |
| M4 | Refresh with a failed cache clear shows no warning and looks refreshed |
| M5 | A row with missing momentum disappears with no note. A size fund with no corner shows a red dot (Lagging colour). A missing month shows "1 month —%" |
| M6 | Sub-industry chart: KWEB, BOTZ and GRID labels stack; two labels sit over the GRID dot |
| M7 | "Stronger than its own recent level": the number is the 10-week average of fund/SPY against the 26-week average. Today all five "Leading" sectors trail SPY over the last 5 days (SPY +2.95%), and all five are ahead of it over 21 days. XLK is "Lagging" while up 7.2% in 5 days |
| M8 | Theme names are looser than their funds, and the page does not say so: "Crypto" is WGMI (bitcoin miners), "Critical Materials" is COPX (copper miners) |
| M9 | "Cap Size / Large Cap Growth" is QQQ, the Nasdaq-100 |
| M10 | Scan tab says "Run a new scan with the sector filter active"; the scan request sends no sector (code reading: `App.jsx` ~707 and ~1568). The Scan tab is already proposed for removal (ROADMAP #31) |

## Smaller

- IWM momentum is +0.05; at last Friday's close it was Lagging. XLE (-0.23) and XLB (strength 100.16) are also close to a line.
- Refresh clears the whole market cache, including the Context tab's, not only this tab's.
- `size_signal` and `macro_alignment` are computed on every cold fetch (with FRED calls) and shown nowhere on this tab.
- Sub-industry error text from the backend is printed on screen as is.
- At 390 px the page scrolls sideways (tab bar, known: ROADMAP #26). The sector table fits; "Large Cap Growth" and "Small Cap (R2000)" are cut off.
- Cache expiry is the next weekday 16:30 ET and does not know holidays.
- Code comment says Twelve Data is first for sub-industry; Alpaca is first.

## UNVERIFIED

- IBKR comparison done for XLV, SPY, QQQ, MDY, IWM only; the rest rest on Yahoo and Alpaca agreeing.
- No comparison with Bloomberg or StockCharts; their formula is private.
- Analyze page sector badge, Analyze overwriting the tab's data, and a failed sector call during Analyze: code reading only (same state object; `App.jsx` ~348, ~491; `api.js` ~459).
- Whether any real provider error message could contain a key.
- Whether TradingView sends a sector name missing from the mapping.
- The older/newer race for Analyze against Refresh.

## Safety record

Live `SECTOR_ROTATION` cache timestamp unchanged (11:14:27). `SUB_INDUSTRY_ROTATION` was filled once, at 11:22, by the existing `test_sub_industry_rotation.py` (the one fill the plan allowed). Browser cache-clear requests were intercepted. Fault tests used fake data with the cache functions replaced. The Alpaca check called the data API directly.

Evidence in this folder: `fault_results.txt` (ignore its `?period=5d` and `banana` lines: the fake downloader did not model them) and screenshots. The raw data files and the sub-industry screenshots are kept locally only (this repo is public and they come from Alpaca prices).

After this report: W1, W4, W6, M1, M2 and W3 were fixed, see `docs/claude/design/SECTORS_TAB_FIX_PLAN_DAY140.md`.
