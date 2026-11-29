# API Contracts — Day 137

> Changes since `API_CONTRACTS_DAY136.md`. Backend v2.62 -> v2.64. Plans: `LEVERAGED_FUND_CHECK_PLAN_DAY137.md`, `LEVERAGED_CARD_V2_PLAN_DAY137.md`.

## New — `GET /api/leveraged/<ticker>` (backend v2.63, extended v2.64)
Facts for a leveraged fund listed in `backend/reference/leveraged_underlyings.json`. `{"applicable": false, "ticker": T}` for any other ticker (no provider call). Errors: 503 `{error:'data provider unavailable'}`, 500 `{error: <exception class name>}` (never a message or URL; a traceback is not logged). Every number that can be NaN/inf is `null` (valid JSON). A missing input is `null`, never 0.
- Top: `applicable, ticker, chain[{symbol,multiple,twin,basis}], multiple` (product of the chain's multiples; null when any is unknown), `hold_sessions` (15), `vol_window` (20), `map_error` (cycle or more than 2 hops), `notes[]`.
- `fund`: `symbol, newest_date, error, bars, close, vol` (percent a day, population std of simple returns, last 20 completed sessions), `median_range_pct` (median of (high-low)/close, last 20), `vol_rank`.
- `underlying`: `symbol` (the first symbol reached that is not itself a fund in the map; null when none), `newest_date, error, bars, close, sma20, sma50, sma200, sma50_rising, adx, di_plus, di_minus` (rounded as the page shows them), `vol`, `vol_rank`, `checklist`. `checklist` / `vol_rank` are absent when the underlying's prices failed.
- `vol_rank`: `{current_pct, median_pct, rank_pct, windows, is_max, first_date, span_days}` or null (fewer than 60 rolling windows, or the current window did not move). `rank_pct` = share of the OTHER rolling 20-session windows strictly below the current; `is_max` = strictly above every other; `current_pct` equals `vol` exactly.
- `checklist`: four `{id, label, met}` (`above_rising_50`, `sma20_over_sma50`, `adx_di`, `above_200`), `met` true / false / null (unknown). The user's Reddit-notes rules, not tested by STA; `ADX_MIN = 25` is a constant in `leveraged_check.py`.
- `drag`: `{log, percent, sigma_pct, window, hold_sessions}` = 1/2 L(L-1) sigma_underlying^2 n and (1-exp(-D))*100; null without a multiple or an underlying swing.
- `recovery[]`: `{window (20/60/252), level, gain_pct, smooth_underlying_pct, with_drag_underlying_pct}` for each highest CLOSE (split-adjusted frame) above the last close; smooth = (1+G)^(1/L)-1; with drag = ((1+G) e^D)^(1/L)-1.
- Consumers: `services/api.js` `fetchLeveragedCheck` (returns the payload whole), `utils/leveragedCheck.js`, `components/LeveragedCheck.jsx`, page check A19, `backend/audit_leveraged_card.py`, `design/artifacts_src/leveraged_board/build_board.py`.

## Changed (no API shape change)
- `calculate_adx` moved to `backend/indicators.py` and is re-exported by `backend.py`; `/api/sr` `meta.adx` is unchanged. The Technical Read now also shows `di_plus` / `di_minus` from that block.
- `backend/reference/leveraged_underlyings.json` now has 31 funds (10 sector funds added); `data_audit_latest.json` covers 134 tickers; `providers/fallback_policy.NO_TRADIER` gained the same 10 funds.
