# Data source audit: truth-free checks (2026-11-29)

Plan: `docs/claude/design/DATA_SOURCE_TESTING_PLAN_DAY126.md` step 1. Script: `backend/backtest/audit_data_sources.py`.
Checks C2 fresh, C4 integrity, C5 jumps, C6 history, C8 tab honest, C9 cross-source. **Not yet checked (needs IBKR, step 2): identity, close accuracy vs broker, volume vs broker.**
"STA uses" = the first source in the real chain that returned data. ✅ pass ⚠️ warn ❌ fail — not applicable.

## Matrix

| Class | Ticker | STA uses | Bars | C2 | C4 | C5 | C6 | C8 | C9 |
|---|---|---|---|---|---|---|---|---|---|
| US leveraged | `TECL` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `ROM` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `FAS` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `UYG` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `CURE` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `UGE` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `ERX` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `DIG` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `UTSL` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US leveraged | `DRN` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US ETF | `XLK` | alpaca | 504 | ✅ | ✅ | ✅ | ⚠️ | ✅ | ✅ |
| US ETF | `XLF` | alpaca | 504 | ✅ | ⚠️ | ✅ | ⚠️ | ✅ | ✅ |
| US ETF | `XLV` | alpaca | 504 | ✅ | ⚠️ | ✅ | ⚠️ | ✅ | ✅ |
| US ETF | `XLP` | alpaca | 504 | ✅ | ❌ | ✅ | ⚠️ | ⚠️ | ✅ |
| US ETF | `XLE` | alpaca | 504 | ✅ | ❌ | ✅ | ⚠️ | ⚠️ | ✅ |
| US ETF | `XLU` | alpaca | 504 | ✅ | ❌ | ✅ | ⚠️ | ⚠️ | ✅ |
| US ETF | `XLRE` | alpaca | 504 | ✅ | ❌ | ✅ | ⚠️ | ⚠️ | ✅ |

## Leveraged funds: tracks its underlying (C11, facts only, not graded)

The fund's daily move compared with `declared multiple x the underlying's move`. Dates are joined first. The underlying map is `backend/reference/leveraged_underlyings.json` (some entries identified by measurement, not by prospectus).

- `TECL`: vs XLK x3 (measured): 503 days, corr 1.0, fitted beta 2.96 (declared x3) | biggest gaps to the declared move: 2025-04-09 fund +38.9% vs +40.3%, 2026-11-23 fund +25.8% vs +26.9%, 2025-02-28 fund +3.3% vs +4.0% | facts only, not graded
- `ROM`: vs XLK x2 (measured): 503 days, corr 0.999, fitted beta 1.99 (declared x2) | biggest gaps to the declared move: 2026-11-23 fund +17.1% vs +17.9%, 2026-06-29 fund +5.3% vs +4.7%, 2026-11-20 fund -14.1% vs -14.5% | facts only, not graded
- `FAS`: vs XLF x3 (measured): 503 days, corr 0.999, fitted beta 2.97 (declared x3) | biggest gaps to the declared move: 2024-12-13 fund -1.0% vs -0.2%, 2024-12-16 fund +0.0% vs -0.5%, 2025-03-21 fund -1.6% vs -1.1% | facts only, not graded
- `UYG`: vs XLF x2 (measured): 503 days, corr 0.998, fitted beta 2.0 (declared x2) | biggest gaps to the declared move: 2026-02-19 fund -2.1% vs -1.7%, 2025-04-02 fund +2.1% vs +1.6%, 2026-06-11 fund +1.1% vs +1.5% | facts only, not graded
- `CURE`: vs XLV x3 (measured): 503 days, corr 0.999, fitted beta 2.97 (declared x3) | biggest gaps to the declared move: 2026-01-30 fund +1.1% vs +1.8%, 2026-11-20 fund -1.0% vs -0.4%, 2026-08-21 fund +3.4% vs +3.9% | facts only, not graded
- `UGE`: vs XLP x2 (measured): 503 days, corr 0.992, fitted beta 1.99 (declared x2) | biggest gaps to the declared move: 2026-10-28 fund -1.8% vs -0.7%, 2026-10-29 fund +3.9% vs +3.1%, 2026-11-27 fund +0.0% vs +0.8% | facts only, not graded
- `ERX`: vs XLE x2 (measured): 503 days, corr 0.999, fitted beta 1.99 (declared x2) | biggest gaps to the declared move: 2025-04-04 fund -17.6% vs -18.4%, 2025-04-07 fund -2.0% vs -1.3%, 2026-05-15 fund +4.3% vs +4.7% | facts only, not graded
- `DIG`: vs XLE x2 (measured): 503 days, corr 0.999, fitted beta 1.99 (declared x2) | biggest gaps to the declared move: 2025-04-04 fund -17.5% vs -18.4%, 2025-04-07 fund -2.1% vs -1.3%, 2026-05-22 fund +0.6% vs +1.2% | facts only, not graded
- `UTSL`: vs XLU x3 (measured): 503 days, corr 0.998, fitted beta 2.97 (declared x3) | biggest gaps to the declared move: 2025-05-06 fund +3.0% vs +3.6%, 2026-03-31 fund -0.8% vs -0.1%, 2025-04-08 fund -1.8% vs -1.2% | facts only, not graded
- `DRN`: vs XLRE x3 (measured): 503 days, corr 0.998, fitted beta 2.97 (declared x3) | biggest gaps to the declared move: 2025-06-24 fund +2.0% vs +1.4%, 2025-04-09 fund +16.7% vs +17.2%, 2025-04-07 fund -6.7% vs -7.2% | facts only, not graded

## Verdict per class

- **US leveraged** (10): no failures; warnings: TECL C6, ROM C6, FAS C6, UYG C6, CURE C6, UGE C6, ERX C6, DIG C6, UTSL C6, DRN C6
- **US ETF** (7): FAILS: XLP C4, XLE C4, XLU C4, XLRE C4; warnings: XLK C6, XLF C4, XLF C6, XLV C4, XLV C6, XLP C6, XLP C8, XLE C6, XLE C8, XLU C6, XLU C8, XLRE C6, XLRE C8

## Every finding (warn and fail), with evidence

**TECL** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**ROM** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**FAS** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**UYG** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**CURE** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**UGE** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**ERX** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**DIG** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**UTSL** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**DRN** (US leveraged); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**XLK** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**XLF** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C4: tradier: flat zero-volume 0%; bad OHLC rows 1; zero-volume in last 5: 0
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**XLV** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ⚠️ C4: tradier: flat zero-volume 0%; bad OHLC rows 2; zero-volume in last 5: 0
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)

**XLP** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ❌ C4: tradier: flat zero-volume 0%; bad OHLC rows 6; zero-volume in last 5: 0
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)
- ⚠️ C8: tab says alpaca / 504 rows / cached; but another source STA can fall back to fails: tradier C4; the tab would not warn

**XLE** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ❌ C4: tradier: flat zero-volume 0%; bad OHLC rows 5; zero-volume in last 5: 0
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)
- ⚠️ C8: tab says alpaca / 504 rows / cached; but another source STA can fall back to fails: tradier C4; the tab would not warn

**XLU** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ❌ C4: tradier: flat zero-volume 0%; bad OHLC rows 5; zero-volume in last 5: 0
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)
- ⚠️ C8: tab says alpaca / 504 rows / cached; but another source STA can fall back to fails: tradier C4; the tab would not warn

**XLRE** (US ETF); sources {'alpaca': 504, 'twelvedata': 504, 'yfinance': 500, 'tradier': 500}
- ❌ C4: tradier: flat zero-volume 0%; bad OHLC rows 6; zero-volume in last 5: 0
- ⚠️ C6: yfinance: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars) || tradier: 500 bars from 2024-11-29; starts 7 days after alpaca (2024-11-22, 504 bars); starts 7 days after twelvedata (2024-11-22, 504 bars)
- ⚠️ C8: tab says alpaca / 504 rows / cached; but another source STA can fall back to fails: tradier C4; the tab would not warn


## Source errors (a source that could not serve a ticker)


## Known limits of this audit (read before trusting the matrix)

- **Agreement is not accuracy.** If two sources share the same defect they agree (SOXL.NE on Yahoo and EODHD are both close-only), so C9 passes. Only the IBKR truth step (step 2) can settle those; C5 marks them "needs IBKR".
- **"STA uses" comes from the tab.** The tab's source was read right after this script spent Twelve Data credits on the same key, so some "fell through to Yahoo" results may be partly self-inflicted. Either way, every source in the chain is graded, because any of them can serve a request.
- **Canada has one source for most tickers.** Only the tickers listed with EODHD had a second opinion (free quota: 20 calls a day). The rest show `—` in C9, which means unchecked, not clean.
- **Freshness ignores market holidays** (it uses weekdays).
- **Tradier is not dividend-adjusted**, so its old closes differ slightly from Yahoo's on ex-dividend days; the close check only looks at the last 20 sessions.
- Not run: identity/currency (C1), close accuracy vs the broker (C3), volume vs the broker (C7), fundamentals and classification (C10), Alpha Vantage. C11 (leveraged funds track their underlying) is facts only and not graded.

