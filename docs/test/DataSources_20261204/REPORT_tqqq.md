# Data source audit: truth-free checks (2026-12-04)

Plan: `docs/claude/design/DATA_SOURCE_TESTING_PLAN_DAY126.md` step 1. Script: `backend/backtest/audit_data_sources.py`.
Checks C2 fresh, C4 integrity, C5 jumps, C6 history, C8 tab honest, C9 cross-source. **Not yet checked (needs IBKR, step 2): identity, close accuracy vs broker, volume vs broker.**
"STA uses" = the first source in the real chain that returned data. ✅ pass ⚠️ warn ❌ fail — not applicable.

## Matrix

| Class | Ticker | STA uses | Bars | C2 | C4 | C5 | C6 | C8 | C9 |
|---|---|---|---|---|---|---|---|---|---|
| US ETF | `QQQ` | alpaca | 504 | ⚠️ | ✅ | ✅ | ✅ | ✅ | ✅ |
| US leveraged | `TQQQ` | alpaca | 504 | ⚠️ | ✅ | ✅ | ✅ | ✅ | ✅ |
| CA leveraged | `TQQQ.TO` | yfinance | 370 | ⚠️ | ✅ | ✅ | ✅ | ✅ | — |

## Leveraged funds: tracks its underlying (C11, facts only, not graded)

The fund's daily move compared with `declared multiple x the underlying's move`. Dates are joined first. The underlying map is `backend/reference/leveraged_underlyings.json` (some entries identified by measurement, not by prospectus).

- `TQQQ`: vs QQQ x3 (measured): 503 days, corr 1.0, fitted beta 2.95 (declared x3) | biggest gaps to the declared move: 2026-11-23 fund +19.2% vs +21.0%, 2026-11-20 fund -15.9% vs -17.0%, 2025-04-09 fund +35.3% vs +36.0% | facts only, not graded
- `TQQQ.TO`: vs TQQQ x1 (measured): 361 days, corr 0.999, fitted beta 1.01 (declared x1) | biggest gaps to the declared move: 2025-06-20 fund -2.2% vs -1.4%, 2025-06-26 fund +3.5% vs +2.7%, 2025-06-25 fund +0.1% vs +0.8% | facts only, not graded

## Verdict per class

- **US ETF** (1): no failures; warnings: QQQ C2
- **US leveraged** (1): no failures; warnings: TQQQ C2
- **CA leveraged** (1): no failures; warnings: TQQQ.TO C2

## Every finding (warn and fail), with evidence

**QQQ** (US ETF); sources {'alpaca': 504, 'twelvedata': 'ERROR: [twelvedata] Circuit breaker OPEN', 'yfinance': 502, 'tradier': 502}
- ⚠️ C2: alpaca: last bar is today and the session is still open || yfinance: last bar is today and the session is still open || tradier: last bar is today and the session is still open

**TQQQ** (US leveraged); sources {'alpaca': 504, 'twelvedata': 'ERROR: [twelvedata] Circuit breaker OPEN', 'yfinance': 502, 'tradier': 502}
- ⚠️ C2: alpaca: last bar is today and the session is still open || yfinance: last bar is today and the session is still open

**TQQQ.TO** (CA leveraged); sources {'yfinance': 370}
- ⚠️ C2: yfinance: last bar is today and the session is still open


## Source errors (a source that could not serve a ticker)

- `QQQ`: twelvedata: ERROR: [twelvedata] Circuit breaker OPEN
- `TQQQ`: twelvedata: ERROR: [twelvedata] Circuit breaker OPEN

## Known limits of this audit (read before trusting the matrix)

- **Agreement is not accuracy.** If two sources share the same defect they agree (SOXL.NE on Yahoo and EODHD are both close-only), so C9 passes. Only the IBKR truth step (step 2) can settle those; C5 marks them "needs IBKR".
- **"STA uses" comes from the tab.** The tab's source was read right after this script spent Twelve Data credits on the same key, so some "fell through to Yahoo" results may be partly self-inflicted. Either way, every source in the chain is graded, because any of them can serve a request.
- **Canada has one source for most tickers.** Only the tickers listed with EODHD had a second opinion (free quota: 20 calls a day). The rest show `—` in C9, which means unchecked, not clean.
- **Freshness ignores market holidays** (it uses weekdays).
- **Tradier is not dividend-adjusted**, so its old closes differ slightly from Yahoo's on ex-dividend days; the close check only looks at the last 20 sessions.
- Not run: identity/currency (C1), close accuracy vs the broker (C3), volume vs the broker (C7), fundamentals and classification (C10), Alpha Vantage. C11 (leveraged funds track their underlying) is facts only and not graded.

