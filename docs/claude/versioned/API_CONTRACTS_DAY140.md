# API Contracts — Day 140 (changes since API_CONTRACTS_DAY139.md; everything else there and in DAY137 still holds)

## Changed — `GET /api/sectors/rotation` (Backend v2.66, `rrgVersion` 4)
- `sectors[].weekChange` / `monthChange`: change over **5** and **21** trading days (percent), `null` when there are not enough bars or the base is zero or not a number.
- Every sector row and `size_rotation` row gains `asOf` (YYYY-MM-DD, last date shared with SPY), `finishedAsOf` (last such date that is not today's unfinished bar) and `unfinished` (bool).
- New `missing[]`: `{etf, name, group: "sector"|"size", reason}`. `reason` is one of "no prices returned", "not enough history", "could not calculate".
- New `dataStatus`: `{asOf, finishedAsOf, unfinished, unfinishedRows, rows, fetchedAt, spyEnds, newestFundDate, sessionsBehind, behindLevel, savedCopy[], maybePartial}`. "Behind" is judged on finished days with `data_quality.price_freshness`.
- No sector fund usable: HTTP 500 `{error: "No sector fund could be loaded (<reasons>)"}`, not cached.

## Changed — `GET /api/sectors/sub-industry`
- Cluster rows gain `asOf`, `finishedAsOf`, `unfinished`, `retryable`. `error` is now a plain reason ("price download failed", "not enough history", "could not calculate"); provider text goes to the log only.
- New `dataStatus` (same shape; rows describe the themes the page shows, `savedCopy` lists any symbol served from an expired saved copy).
- SPY failure: `{error: "Failed to fetch SPY data: price download failed"}`.

## Caching (both routes, `cache_manager`)
- A list with a retryable failure or a saved copy is kept `RETRY_MINUTES` = 10; a list holding today's unfinished day expires no later than today's close time.
- `clear_cache` for market data raises `market_generation()`; a request that started before the clear does not save its answer.

New module `backend/rotation_status.py` (one place for the date and reason rules). Consumers: `utils/rotationNotes.js`, `components/SectorRotationTab.jsx`, `components/SectorLeaderboard.jsx`, `App.jsx`. No other endpoint changed.

## Changed after the Day 140 close — `GET /api/sr/<ticker>` (simple engine), plan `TQQQ_FUND_AND_LEVELS_PRICE_PLAN_DAY140.md`
- New `meta.levelsPrice`: the last **completed** close (2 dp). Zone sides, nearest zone, the 20% / 30% window and `meta.proximityFilter` are placed around it. Before, the live price placed them.
- `currentPrice`, `change` and `volume` stay live. Legacy engine unchanged (no `levelsPrice`).
- `GET /api/leveraged/<ticker>` now applies to `TQQQ` (3x, QQQ) and `TQQQ.TO` (CAD twin of TQQQ, then QQQ).
