# 🎯 Swing Trade Analyzer

An institutional-grade, multi-engine stock analysis system for swing traders. The flagship stock-picker is built on **Mark Minervini's SEPA** (Specific Entry Point Analysis) and **William O'Neil's CAN SLIM** trend-continuation methodology, running alongside independently forward-tested engines for mean-reversion (Connors RSI(2)), sector rotation (Relative Rotation Graphs), value investing (Graham/Buffett/Lynch/Damodaran), and Van Tharp-style position sizing/risk management — combined through the system's own equal-weight categorical verdict, not a single practitioner's scoring formula.

## 📋 Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Architecture](#architecture)
- [Assessment Methodology](#assessment-methodology)
- [Tech Stack](#tech-stack)
- [Installation](#installation)
- [Environment Variables (API Keys)](#environment-variables-api-keys)
- [Running the App](#running-the-app)
- [Usage](#usage)
- [API Reference](#api-reference)
- [Data Sources](#data-sources)
- [Validation System](#validation-system)
- [Known Limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [Disclaimer](#disclaimer)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Overview

### What is This?

A **data-driven swing trade recommendation engine** that analyzes stocks and provides:
- **Categorical Assessment System** (v4.5+) - Strong/Decent/Weak ratings across Technical, Fundamental, Sentiment (info-only), and Risk
- **Facts, not a verdict, on the Analyze page** (Day 123–124): each card answers one question with the data behind it; you make the call. The engine's internal BUY / HOLD / AVOID verdict (2 Strong = BUY, Risk/Macro = gate) still runs and is saved with logged trades, but is not shown
- **Pattern Detection** - VCP, Cup & Handle, Flat Base + Minervini Trend Template
- **Fear & Greed Index** - Real market sentiment data (replaces placeholder)
- **Trade setups** with Entry, Stop Loss, Target, and Risk/Reward ratios
- **Dual Entry Strategy** - Conservative (support) and Aggressive (current) entries
- **Relative Strength (RS)** calculations vs S&P 500
- **Batch scanning** for market opportunities (TradingView integration)
- **Data validation** against external sources (typical quality score ~90%+, methodology-aware tolerances)
- **Full data transparency** - see exactly where each data point comes from
- **Automated paper-trading engine** - unattended daily job takes every qualifying signal (momentum + mean-reversion) with zero human filtering, the real forward-test of the system

### Target Users

- Active swing traders seeking data-driven trade recommendations
- Traders following Minervini SEPA or O'Neil CAN SLIM methodologies
- Anyone looking for systematic stock analysis with quantified edge

### Trading Parameters

| Parameter | Value |
|-----------|-------|
| Hold Period | Quick (5-10d) / Standard (15-30d) / Position (1-3mo) |
| Target Returns | 10-20% per trade (2-3R) |
| Position Risk | 2-5% of account per trade |
| Risk/Reward | Minimum 2:1 required |

> **Day 27 Critical Insight:** Backtesting revealed score-to-return correlation = 0.011 (essentially ZERO). Entry signals account for only ~10% of trading results, while position sizing accounts for ~90%.
>
> **Day 44 Response (v4.5):** Replaced 75-point numerical scoring with categorical assessments (Strong/Decent/Weak). The system works as a FILTER, not a RANKER. Categorical assessments honestly represent this reality and eliminate false precision.

---

## Features

> **Status note:** the Day 87-92 feature freeze (paper-trading accumulation as the sole priority) is **lifted as of Day 113** — the automated paper-trading program was discontinued entirely at the user's explicit direction ("I want to use Claude and STA as analysis engine and recommendation, I will take care of stuff myself"). STA is now a pure analysis/recommendation tool; the user places and manages all real trades themselves. See [Roadmap](#roadmap) for current priorities.

### ✅ Implemented (v4.70)

1. **Single Stock Analysis**
   - Enter any ticker symbol
   - Full Analysis (default view): Market backdrop first (S&P 500 and Nasdaq-100 long/short-term trend, biggest recent drop, VIX), then Technical Read, Mean-Reversion Read, Trade Setup, Fundamentals
   - Trade Setup's "Size this plan →" fills the Position Sizing Calculator with its Buy and Stop
   - No BUY / HOLD / AVOID verdict and no Holding Period selector (both removed Day 123); no Simple Checklist (removed Day 126)

2. **Position Sizing Calculator** (Day 28-29)
   - Van Tharp R-multiple principles
   - Configurable account size and risk % (2-5%)
   - Auto-calculates shares, R targets (1.5R, 2R, 3R)
   - Auto-fill from stock analysis
   - Manual override for custom entry/stop prices
   - Max position limit to prevent over-allocation

3. **Advanced S&R Detection** (Day 31-34; **replaced on the Analyze page by the simple engine, Day 126**)
   - Today `/api/sr` uses `simple_sr.py`: swing highs/lows grouped into zones, nearest support and resistance only, "turned here N×", no invented levels. Common trader rules, not backtested. The old engine below stays behind `?engine=legacy` and for the backtest.
   - **Agglomerative Clustering** - Adaptive cluster count (replaced KMeans)
   - **ZigZag Pivot Detection** - 5% minimum price change threshold
   - **Touch-based Scoring** - Levels ranked by historical touches
   - **Multi-Timeframe Confluence** - Daily + Weekly S&R alignment
   - **Fibonacci Extensions** - For stocks at all-time highs
   - 100% detection rate (was 80% with KMeans)
   - Confluence badge shows % of levels confirmed by weekly data

4. **Dual Entry Strategy** (Day 39-40)
   - **Conservative Entry** - Wait for pullback to support
   - **Aggressive Entry** - Enter at current price
   - Side-by-side comparison cards for ALL stocks
   - Shows R:R ratio, ADX trend strength, 4H RSI confirmation
   - Structural stop loss (below support) for both strategies

5. **Trade Setup Generation**
   - Support & Resistance zones from swing highs/lows (simple engine, Day 126; the old Pivot → Agglomerative → Volume Profile engine is behind `?engine=legacy`)
   - Suggested Entry, Stop Loss, Target
   - Risk/Reward ratio calculation
   - Pullback re-entry zones for extended stocks
   - **MTF Confluence indicators** (★ marks confluent levels)

6. **Market Scanning** (TradingView Screener + IBKR Pipeline research)
   - 6 pre-built strategies: Reddit, Minervini (Large-Cap Momentum Filter), Momentum, Value, Best Candidates, **Near Breakout**
   - Plus 2 curated personal watchlists: Nirmal's Watchlist (20 tickers) and the Master Framework Watchlist (76 tickers, sourced from Notion research)
   - **Best Candidates** aligned with backtested Config C criteria (ADX>=20, RSI 50-70, EMA10>EMA21, positive 52-week performance, RVOL>=1)
   - Market index filters: S&P 500 / NASDAQ 100 / Dow 30 / All US / TSX 60 / All Canadian
   - Stage 2 uptrend requirement (50 SMA > 200 SMA)
   - **IBKR two-stage pipeline** (research complete, build pending): 10-factor real-time screener → `/ibkr-scan` Claude skill → top 5–10 STA candidates. 3-LLM validated filters (Minervini/SEPA-derived).

7. **Data Validation Engine** (Day 42)
   - Cross-references our data against StockAnalysis and Finviz
   - Quality Score = Coverage × Accuracy
   - Methodology-aware tolerances (see [Validation System](#validation-system))
   - Identifies data discrepancies

8. **Multi-Source Data Intelligence** (Day 52 - v4.14, extended through Day 83)
   - **7 data providers** with automatic fallback chains (2 dormant/inactive, kept for status reporting — see [Data Sources](#data-sources))
   - OHLCV: TwelveData → yfinance → **Tradier** → stale cache
   - Fundamentals: Finnhub → AlphaVantage → yfinance (field-level merge)
   - Circuit breaker per provider (3 failures → 5min cooldown), now shared across the Flask backend and the paper-trading job via SQLite so both processes see the same provider health (Day 83)
   - Token-bucket rate limiting per provider
   - Cache-first with stale cache fallback when all providers fail
   - Provenance tracking (which provider supplied each data field)
   - ETF detection with special handling

9. **Breakout Detection Engine** (Day 79-87, simple rules Day 125)
   - Common trader rules on completed daily bars, **not backtested**: a close above the 60-day high (measured before the last 10 days), volume on the breakout day 1.5× the 50-day average, no more than 5% above. 7 states, checked in this order: `FAILED_BREAKOUT`, `EXTENDED_CHASE_RISK`, `RETEST_ENTRY`, `BREAKOUT_CONFIRMED`, `BREAKOUT_LIGHT_VOLUME`, `BREAKOUT_WATCH`, `NOT_READY`. A state, never a buy signal
   - Per-ticker (`/api/breakout/<ticker>`) and batch (`/api/breakout/batch`, up to 20 tickers) endpoints
   - Breakout badge column on Scan tab results, breakout status on the Analyze page
   - `/breakout-watch` Claude skill for an EOD sweep across a watchlist

10. **Automated Paper Trading Engine** (Day 81+)
    - Unattended daily job (launchd, weekdays ~16:30 CT) — takes every qualifying signal for both momentum and mean-reversion with zero human filtering, removing selection bias from the forward test
    - Shared exit-replay logic with the backtest engine (`live_mode` parameter) so live and backtested results can't silently drift apart
    - Status panel + manual "Force Run Now" trigger in the Forward Test tab, with per-position ticker/entry/exit detail
    - Currently the project's sole active development focus: 100 confirmed trades/system required (raised from 50, Day 92) before any capital allocation

11. **Market Phase Synthesis** (Day 87)
    - Market-wide read (not per-stock) classifying current conditions into one of 5 phases: Bull Rally, Late Bull, Distribution, Correction, Recovery
    - 3×3 grid: SPY trend bucket × VIX level bucket, with breadth (RSP/SPY ratio) and sector leadership (Growth vs Defensive ETFs) as supporting context
    - Purely informational — zero impact on verdict/scoring

12. **Value Investing Tab** (Day 75)
    - Standalone value lens (Buffett/Graham/Lynch/Damodaran) — ROIC, ROE, Graham Number, P/E, PEG/PEGY, FCF yield
    - Zero impact on the swing verdict or categorical assessment

9. ~~**9-Criteria Simple Checklist**~~ (Day 27, enhanced Day 60; **removed Day 126**, user: less decision fatigue — STA describes, you decide. Its facts are on the Full Analysis cards)
    - Was a binary pass/fail system — ALL 9 had to pass for a TRADE verdict
    - **Criteria:** Trend (P>50>200 SMA), Momentum (RS>1.0), Setup (stop within 7%), Risk/Reward (R:R>=2:1), 52-Wk Range (top 25%), Volume ($10M+ daily), ADX (>=20), Market Regime (SPY>200 SMA), 200 SMA Trend (rising)
    - Based on Minervini SEPA criteria + holistic backtest validation

10. **Sector Rotation** (Day 58-62 - v4.19 → v4.24, redesigned Day 93 - v4.50, Sub-Industry Watch Day 101 - v4.55, Sector Pullback Screener Day 103 - v4.56, Sub-Sector Pullback Screener Day 105 - v4.57)
    - `/api/sectors/rotation` — 11 SPDR sector ETFs ranked by RS ratio vs SPY, plus a Cap Size Rotation strip (QQQ/MDY/IWM)
    - RRG quadrant classification (Leading, Weakening, Lagging, Improving)
    - Color-coded sector badge on Analyze page + sector column in Scan results
    - Dedicated Sectors tab, cards grouped by quadrant with a plain-English takeaway (redesigned Day 93 — no per-card rank badge, since any ordinal reads as "the winner" regardless of qualifying text)
    - `macro_alignment` — states in one sentence whether the macro backdrop (Context tab's FRED-derived regime) supports the rotation currently shown (Day 93)
    - **Sub-Industry Watch** — `/api/sectors/sub-industry`, 21 sub-industry theme-cluster proxy ETFs (Semis, Memory/Storage, Nuclear/Uranium, Gold Miners, Biotech, and 16 more) one level below the 11 broad sectors above, using the same RS-ratio formula. Collapsible section on the Sectors tab, collapsed by default (Day 101)
    - **Sector Pullback Screener** — `/api/sectors/pullback-screen`, a discretionary screen (NOT an automated signal) surfacing strong names in Improving-quadrant sectors pulling back to their 21-EMA. Backed by a mechanical rule set that was fully backtested (survivorship-free, 2020-2025) and failed its own pre-registered bar (34.1% win rate, PF 1.177) — so it's shown purely as candidates for the user's own judgment, with a permanent disclaimer, not a live forward-test track. Collapsible section on the Sectors tab (Day 103)
    - **Sub-Sector Pullback Screener** — `/api/sectors/sub-industry-pullback-screen`, the same discretionary screen applied to the 21 Sub-Industry Watch clusters instead of the 11 broad sectors. This sub-industry universe has NOT been separately backtested — it's the already-failed rule set applied to a finer, untested universe, disclaimed accordingly. Collapsible section on the Sectors tab (Day 105)

11. **Pattern Detection** (Day 44 - v4.2, refined Day 64; card removed from the Analyze page Day 125)
    - Backend `/api/patterns` still runs: Minervini's 8-point Trend Template feeds the verdict and the Technical Read
    - VCP / Cup & Handle / Flat Base detection is no longer displayed (decision fatigue; never shown to make money)

12. **Earnings Calendar Warning** (Day 49 - v4.10)
    - Flags stocks with earnings within 7 days
    - Red pulse badge for ≤ 3 days, yellow for 4-7 days
    - Recommendation text (CAUTION / AWARE)

13. **Enhanced Volume Analysis** (Day 49 - v4.9)
    - OBV (On-Balance Volume) with trend detection (Rising/Falling/Flat)
    - OBV vs Price divergence detection (Bullish/Bearish/None)
    - Enhanced RVOL display ("2.3x avg")

14. **~~Decision Matrix~~ (Removed Day 70 — Simplicity Premium)**
    - Replaced by 3-tier progressive disclosure in full analysis view (itself replaced Day 123 by the one-question-per-card layout)

15. **Holding Period Selector** (Day 53 - v4.13) — *removed Day 123 (Analyze Page Redesign); its only effect was the verdict weighting*
    - Quick (5-10d) / Standard (15-30d) / Position (1-3mo)
    - Signal weighting by horizon (Quick=70% Tech, Position=70% Fund)
    - Bottom Line Card with action plan summary

16. **Forward Testing / Paper Trading — manual journal** (Day 47 - v4.7)
    - Add/close trades manually with entry, stop, target prices
    - R-multiple tracking with Van Tharp statistics (Win Rate, Expectancy, SQN)
    - Trade journal table, export to CSV, localStorage persistence
    - Distinct from the **automated paper-trading engine** (item 10 above) — this is the original manual-entry journal, still present and separate from the unattended Day-81 engine

17. **Context Tab** (Day 62 - v4.24)
    - 6 calendar/yield cycle cards (Yield Curve, Business Cycle, Presidential Year, Seasonal, FOMC, Quad Witching)
    - 4 economic indicator cards (Fed Funds, CPI, PMI proxy, Unemployment) via FRED API
    - News sentiment + short interest per ticker via Alpha Vantage
    - Overall macro regime across 10 indicators + options block detection
    - Market Phase banner (item 11 above) and a Market-Phase↔Macro-Regime reconciliation, plus the same Sectors↔Context `macro_alignment` link (Day 93)
    - PRE-FLIGHT CONTEXT ONLY — does not modify verdicts

18. **Cache Freshness Meter** (Day 59 - v4.20)
    - `/api/data/freshness` endpoint — returns cache age per data source
    - UI freshness dots (green=fresh, yellow=aging, red=stale) on Analyze page

19. **Canadian Market Scanning** (Day 59 - v4.21)
    - TSX 60 and All Canadian market scan support
    - Ticker mapping: `TSX:RY` → `RY.TO` for data providers
    - Analyze page confirmed working end-to-end for `.TO` tickers (Day 108 audit — tested across all data endpoints on two different profiles, CMG.TO and RY.TO, plus full live verification)

20. **SQLite Persistent Cache** (Day 37)
    - 5.5x performance improvement
    - OHLCV cache with market-aware TTL (expires after market close)
    - Fundamentals cache with 7-day TTL
    - Survives backend restarts
    - Cache status endpoint for monitoring

21. **Data Sources Tab** (Day 38, **rebuilt Day 126**)
    - Answers "is this ticker's data right?", not only "where is it from?"
    - **Identity:** exchange, currency, fund type (Stock / ETF / Leveraged ETF / CDR, labelled as inferred from the quote type and name)
    - **Data quality:** a PASS/WARN/FAIL verdict from the cached price history (flat zero-volume bars, one-day moves over 40% that may be unadjusted splits, malformed bars, short or stale history). It lists only WARN/FAIL rows. Opening the tab makes no provider calls.
    - **Source chain:** the real ordered chains from the backend, with health, calls left, which markets each source covers (as tested, dated) and known issues. One line shows the last audit result when it did not pass.
    - Cache numbers and indicator formulas sit behind a disclosure.
    - Built because SOXL.NE's history was 311/311 flat zero-volume bars with an unadjusted split and the old tab said "JUST FETCHED". Plan: `docs/claude/design/DATA_SOURCES_TAB_V2_PLAN_DAY126.md`; audits: `docs/test/DataSources_20261114/`.

22. **Service Management Scripts** (Day 37)
    - `./start.sh` - Start backend and/or frontend
    - `./stop.sh` - Stop services cleanly

23. **Settings & Configuration**
    - Persistent account settings (localStorage)
    - Risk percentage slider (2-5%)
    - Position sizing preferences

---

## Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (React)                         │
│                        localhost:3000                           │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ Analyze Tab │  │  Scan Tab   │  │    Validation Tab       │  │
│  │             │  │             │  │                         │  │
│  │ - Ticker    │  │ - Strategy  │  │ - Multi-ticker input    │  │
│  │ - Assessment│  │ - Results   │  │ - Pass/Fail/Warning     │  │
│  │ - Trade     │  │ - Quick     │  │ - Quality metrics       │  │
│  │   Setup     │  │   Analyze   │  │                         │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│                                                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ Sectors Tab │  │ Context Tab │  │       Value Tab         │  │
│  │             │  │             │  │                         │  │
│  │ - 11 sector │  │ - Cycles +  │  │ - ROIC/ROE, Graham #    │  │
│  │   RS cards  │  │   econ +    │  │ - PE/PEG, FCF yield     │  │
│  │ - Cap size  │  │   news      │  │ - Buffett/Graham/Lynch  │  │
│  │   rotation  │  │ - Macro     │  │                         │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
│                                                                  │
│  ┌─────────────────┐  ┌───────────────┐  ┌──────────────────┐   │
│  │ Data Sources Tab │  │ Forward Test  │  │   Settings Tab   │   │
│  │                  │  │               │  │                  │   │
│  │ - Provenance     │  │ - Automated   │  │ - Account size   │   │
│  │ - Cache status   │  │   paper-trade │  │ - Risk %         │   │
│  │ - Transparency   │  │   ledger      │  │ - Position limits│   │
│  │                  │  │ - Manual R-   │  │                  │   │
│  │                  │  │   multiple    │  │                  │   │
│  │                  │  │   journal     │  │                  │   │
│  └─────────────────┘  └───────────────┘  └──────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│                      SERVICES & UTILS                           │
│  ┌──────────────┐  ┌───────────────┐  ┌───────────────────┐     │
│  │   api.js     │  │ categorical   │  │ riskReward        │     │
│  │              │  │ Assessment.js │  │ Calc.js           │     │
│  │ 10 parallel  │  │ Verdict logic │  │ pullback plan     │     │
│  │ API calls    │  │ (4 categories)│  │ buy/stop/target   │     │
│  └──────────────┘  └───────────────┘  └───────────────────┘     │
└─────────────────────────────────────────────────────────────────┘
                              │
                              │ HTTP/REST
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                       BACKEND (Flask)                           │
│                       localhost:5001                            │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                 API ENDPOINTS (30+ routes)               │    │
│  │                                                         │    │
│  │  Core Analysis:                                         │    │
│  │  /api/stock/<ticker>        - Price data, basic info    │    │
│  │  /api/fundamentals/<ticker> - Fundamental data          │    │
│  │  /api/sr/<ticker>           - Support & Resistance      │    │
│  │  /api/patterns/<ticker>     - VCP, Cup&Handle, FlatBase │    │
│  │  /api/earnings/<ticker>     - Earnings calendar warning │    │
│  │  /api/breakout/<ticker>     /api/breakout/batch         │    │
│  │  /api/value/<ticker>        - Value investing analysis  │    │
│  │                                                         │    │
│  │  Market Data:                                           │    │
│  │  /api/market/spy   /api/market/vix   /api/fear-greed    │    │
│  │  /api/market/phase - 5-phase market classification      │    │
│  │  /api/sectors/rotation  - 11 sector RS ranking          │    │
│  │  /api/mr/signal/<ticker>    /api/mr/scan                │    │
│  │                                                         │    │
│  │  Context (FRED + Alpha Vantage):                        │    │
│  │  /api/cycles  /api/econ  /api/news/<ticker>             │    │
│  │  /api/context/<ticker>  - aggregated macro regime        │    │
│  │                                                         │    │
│  │  Scanning & Paper Trading:                               │    │
│  │  /api/scan/tradingview     /api/scan/strategies          │    │
│  │  /api/paper-trading/status  /api/paper-trading/trigger   │    │
│  │                                                         │    │
│  │  Validation & Infrastructure:                           │    │
│  │  /api/validation/run  /results  /history                │    │
│  │  /api/provenance/<ticker>  /api/data/freshness          │    │
│  │  /api/cache/status  /api/cache/clear  /api/health       │    │
│  └─────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────┤
│                        MODULES                                  │
│  ┌────────────────┐  ┌─────────────────┐  ┌─────────────────┐   │
│  │ support_       │  │ pattern_        │  │  cache_manager  │   │
│  │ resistance.py  │  │ detection.py    │  │      .py        │   │
│  │                │  │                 │  │                 │   │
│  │ Agglomerative  │  │ VCP, Cup&Handle │  │ SQLite cache    │   │
│  │ + MTF S&R      │  │ Trend Template  │  │ (5.5x speedup)  │   │
│  └────────────────┘  └─────────────────┘  └─────────────────┘   │
│  ┌────────────────┐  ┌─────────────────┐  ┌─────────────────┐   │
│  │  providers/    │  │   validation/   │  │ cycles_engine/  │   │
│  │                │  │                 │  │ econ_engine/    │   │
│  │ 7 data sources │  │ engine, scrapers│  │ news_engine     │   │
│  │ + orchestrator │  │ forward_tracker │  │ (FRED + AV)     │   │
│  └────────────────┘  └─────────────────┘  └─────────────────┘   │
│  ┌────────────────┐  ┌─────────────────┐  ┌─────────────────┐   │
│  │ paper_trading/ │  │ mean_reversion  │  │ market_phase_   │   │
│  │                │  │ .py             │  │ engine.py       │   │
│  │ ledger,        │  │                 │  │ market_         │   │
│  │ live_signals,  │  │ RSI(2) MR       │  │ structure_      │   │
│  │ daily_job      │  │ engine          │  │ engine.py       │   │
│  └────────────────┘  └─────────────────┘  └─────────────────┘   │
│  ┌────────────────┐                                              │
│  │ breakout_      │                                              │
│  │ routes.py /    │                                              │
│  │ _detection.py  │                                              │
│  │ scan_queries.py│                                              │
│  └────────────────┘                                              │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      DATA SOURCES                               │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │  TwelveData  │  │   Finnhub    │  │ AlphaVantage │           │
│  │              │  │              │  │              │           │
│  │ - OHLCV      │  │ - ROE, ROA   │  │ - EPS Growth │           │
│  │ - Intraday   │  │ - PE, Margins│  │ - Rev Growth │           │
│  │ 8/min limit  │  │ - D/E, Beta  │  │ 250/day      │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐           │
│  │   yfinance   │  │   Tradier    │  │  TradingView │           │
│  │  (fallback)  │  │ (last resort)│  │   Screener   │           │
│  │ - All data   │  │ - OHLCV+Quote│  │ - Batch scans│           │
│  │ 15-30m delay │  │ 120/min      │  │ - Real-time  │           │
│  └──────────────┘  └──────────────┘  └──────────────┘           │
│  ┌──────────────┐  ┌──────────────┐                             │
│  │     FRED     │  │ Alpha Vantage│                             │
│  │              │  │              │                             │
│  │ - Yield curve│  │ - News       │                             │
│  │ - CPI, Funds │  │   sentiment  │                             │
│  │ 1000/day     │  │ 25/day free  │                             │
│  └──────────────┘  └──────────────┘                             │
│                              │                                   │
│                              ▼                                   │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                   SQLite Cache                          │    │
│  │         backend/data/cache.db (persistent)              │    │
│  │  - OHLCV: 24h TTL (market-aware) + source tracking      │    │
│  │  - Fundamentals: 7 day TTL                              │    │
│  │  - Context (FRED/news): 4-6h TTL                        │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### Data Flow

```
User enters ticker
        │
        ▼
┌───────────────────┐
│ fetchFullAnalysis │ (api.js)
│ Data()            │
└───────────────────┘
        │
        ├──► Check SQLite cache first
        │         │
        │         ├──► Cache HIT: Return cached data (5.5x faster)
        │         │
        │         └──► Cache MISS: Fetch from sources ──┐
        │                                                │
        ├──► /api/stock/AAPL ──────► TwelveData → yfinance → Tradier → stale cache
        ├──► /api/fundamentals/AAPL ► Finnhub → AlphaVantage → yfinance (merge)
        ├──► /api/market/spy ──────► Same OHLCV chain (for RS)
        ├──► /api/market/index/QQQ ► Nasdaq-100 trend facts for the Market backdrop (Day 124)
        ├──► /api/market/vix ──────► Cache(1h) → yfinance → Finnhub → Tradier → stale cache
        ├──► /api/sr/AAPL ─────────► S&R Engine (Entry/Stop/Target)
        ├──► /api/patterns/AAPL ───► VCP, Cup&Handle, Flat Base detection
        ├──► /api/fear-greed ──────► CNN Fear & Greed Index
        ├──► /api/earnings/AAPL ───► Earnings calendar (event risk)
        ├──► /api/sectors/rotation ► 11 sector RS ranking vs SPY
        └──► /api/data/freshness ──► Cache age per data source
        │
        ▼
┌───────────────────────────┐
│ Categorical Assessment    │ (categoricalAssessment.js)
│                           │
│ Technical:  Strong/Decent/Weak  (Trend Template + RSI + RS)
│ Fundamental: Strong/Decent/Weak (ROE, Revenue Growth, D/E)
│ Sentiment:  Strong/Neutral/Weak (Fear & Greed Index)
│ Risk/Macro: Favorable/Neutral/Unfavorable (VIX + SPY)
└───────────────────────────┘
        │
        ▼
┌───────────────────────────┐
│ Verdict:                  │
│ BUY / HOLD / AVOID        │
│ (2+ Strong + Favorable    │
│  Risk = BUY)              │
└───────────────────────────┘
        │
        ▼
┌───────────────────────────┐
│ Internal only since Day 123│
│ (saved with logged trades; │
│  not shown on the page)    │
└───────────────────────────┘
```

---

## Assessment Methodology

### Categorical Assessment System (v4.5+)

Replaced the original 75-point numerical scoring (which had 0.011 score-to-return correlation) with categorical assessments. The system works as a **FILTER**, not a RANKER.

#### Four Assessment Dimensions

| Dimension | Levels | Key Metrics |
|-----------|--------|-------------|
| **Technical** | Strong / Decent / Weak | Trend Template (8-point), RSI, RS vs SPY, ADX |
| **Fundamental** | Strong / Decent / Weak | ROE, Revenue Growth, Debt/Equity |
| **Sentiment** | Strong / Neutral / Weak | CNN Fear & Greed Index |
| **Risk/Macro** | Favorable / Neutral / Unfavorable | VIX level, SPY regime (above 200 SMA) |

#### Technical Assessment Thresholds

| Level | Criteria |
|-------|----------|
| **Strong** | Trend Template >= 7/8 AND RSI 50-70 AND RS >= 1.0 |
| **Decent** | Trend Template >= 5/8 AND RSI 40-80 |
| **Weak** | Below thresholds, extreme RSI, or RS < 0.8 |

#### Fundamental Assessment Thresholds

| Level | Criteria |
|-------|----------|
| **Strong** | 2+ strong metrics (ROE > 15%, RevGrowth > 10%, D/E < 1.0) AND 0 weak |
| **Decent** | Mixed — some strong, some moderate (ROE 8-15%, RevGrowth 0-10%, D/E 1-2) |
| **Weak** | 2+ weak metrics (ROE < 8%, negative growth, D/E > 2.0) |

### Verdict Logic

> **Not displayed since Day 123.** The engine below still runs (its verdict is saved with each logged trade, and `backend/backtest/test_verdict_parity.py` keeps the JS and Python copies identical across 86,400 combinations), but the Analyze page shows the facts card by card and leaves the decision to you.

Only Technical and Fundamental feed the strong/weak count that drives the verdict — Sentiment is display-only, Risk/Macro is a gate, not a vote.

| Verdict | Conditions |
|---------|------------|
| **BUY** | 2 Strong categories (Technical + Fundamental) + Favorable/Neutral risk, with an ADX<20 downgrade to HOLD (see Additional Filters) |
| **HOLD** | Mixed signals, or Unfavorable risk gate |
| **AVOID** | Weak Technical (non-negotiable). Weak Fundamental is holding-period-conditional — for a Position hold it's an AVOID; for a Quick hold with Strong Technical it can still pass through |

> **Note:** Sentiment (Fear & Greed) is displayed as informational only — it does not affect the verdict. Backtest validated T+F as verdict drivers and Risk/Macro as a gate. Sentiment was never validated (hardcoded Neutral in backtest).

### Additional Filters

- **ADX < 20** downgrades a would-be BUY (2 strong categories) to HOLD — it does not override every other path (e.g. it never overrides a Weak-Technical AVOID)
- **Pattern confidence >= 60%** = actionable (backtested threshold)
- ~~**Holding period weighting**: Quick = 70% Technical, Position = 70% Fundamental~~ — removed Day 123 with the selector; the engine runs at the Standard horizon
- **Bear market regime**: SPY 50 SMA declining caps risk at "Neutral"

### Backtest Validation

**Historical (v4.16, Day 55, hand-picked 60-ticker universe — kept for history, superseded below):**

| Config | Trades | Win Rate | Profit Factor | Sharpe | p-value |
|--------|--------|----------|---------------|--------|---------|
| A (Categorical only) | 1,108 | 51.53% | 1.41 | — | <0.000001 |
| B (A + Patterns) | 406 | 51.72% | 1.43 | — | 0.002 |
| C (Full 3-layer) | 238 | 53.78% | 1.61 | 0.85 | 0.002 |

**Canonical (Day 79, survivorship-free — 400 tickers randomly sampled from a 3,788-ticker universe, no hand-picking):**

| System | Trades | Win Rate | Profit Factor | Sharpe | Significant? |
|--------|--------|----------|----------------|--------|--------------|
| Momentum (Config C) | 114 | 49.12% | 1.40 | 0.52 | No — block bootstrap p=0.094 |
| Mean-Reversion (liquidity-restricted) | 3,210 | 57.35% | 1.16 | 1.30 | No — p=0.064 (close, not confirmed) |

Both edges survive directionally (PF > 1) but are not yet statistically distinguishable from chance. Since Day 81, an automated paper-trading engine has been running unattended daily to get the real confirmation: **100 live trades/system required before any capital allocation.** See [Roadmap](#roadmap) for current status.

---

## Tech Stack

### Frontend
- **React 18** - UI framework
- **Tailwind CSS** - Styling
- **Fetch API** - HTTP requests

### Backend
- **Python 3.9+** - Runtime
- **Flask** - Web framework
- **SQLite** - Persistent cache (Day 37)
- **Multi-Source Provider System** (v4.14, extended Day 83):
  - **TwelveData** - Primary OHLCV + Intraday
  - **Finnhub** - Primary Fundamentals + Quote
  - **AlphaVantage** - Growth metrics (epsGrowth, revenueGrowth) + News Sentiment
  - **yfinance** - Universal fallback
  - **Alpaca** - 1st-tier US OHLCV (free plan, 200 req/min, `feed=sip`, dividend-adjusted; US only; Day 129)
  - **Tradier** - last-resort OHLCV + Quote fallback, 120 req/min (Day 83); never serves leveraged funds (Day 129)
  - **Stooq** (pandas_datareader) — present in code but inactive since Day 82 (bot-blocked); kept only for status reporting
  - **FMP** — present in code but inactive since Aug 2025 (dormant, kept for a future paid-plan upgrade)
- **tradingview-screener** - Batch scanning
- **scikit-learn** - Agglomerative clustering for S&R
- **beautifulsoup4 + selenium** - Web scraping for validation
- **FRED API** - Macro economic data (yield curve, CPI, Fed funds)
- **Alpha Vantage** - News sentiment

### Data Sources

| Source | Data Type | Rate Limit | Role |
|--------|-----------|------------|------|
| TwelveData | OHLCV, Intraday | 8/min, 800/day | Primary OHLCV |
| Finnhub | Fundamentals, Quote | 60/min | Primary Fundamentals |
| AlphaVantage | Growth metrics, News | 25/day (free) | Fundamentals backup + News |
| yfinance | All types | ~30/min | Universal fallback |
| Tradier | OHLCV, Quote | 120/min | Last resort OHLCV/Quote |
| ~~Stooq~~ | OHLCV only | ~5/min | Inactive since Day 82 (bot-blocked); code retained |
| TradingView Screener | Batch scanning | Real-time | Market scanning |
| FRED | Macro data | 1000/day | Context Tab |
| Alpha Vantage | News sentiment | 25/day (free) | Context Tab |
| StockAnalysis | Validation | Real-time | Data quality check |
| Finviz | Validation | Real-time | Data quality check |

---

## Installation

### Prerequisites

- Python 3.9 or higher
- Node.js 16 or higher
- npm
- Chrome browser (required only for the Data Validation feature — uses Selenium)
- Git

### 1. Clone the repository

```bash
git clone https://github.com/balacloud/swing-trade-analyzer.git
cd swing-trade-analyzer
```

### 2. Backend setup

```bash
cd backend

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate        # macOS / Linux
# venv\Scripts\activate         # Windows

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure API keys

The backend requires API keys to fetch market data. **API keys are never committed to git.** You must create the `.env` file manually:

```bash
# From the backend/ directory
cp .env.example .env
```

Then open `backend/.env` and fill in your keys. See the [Environment Variables](#environment-variables-api-keys) section below for how to get each key.

### 4. Frontend setup

```bash
cd ../frontend
npm install
```

---

## Environment Variables (API Keys)

Create `backend/.env` based on `backend/.env.example`. Here is every variable, where to get it, and what degrades without it:

### Required

| Variable | Where to Get It | Free Tier |
|----------|----------------|-----------|
| `TWELVEDATA_API_KEY` | [twelvedata.com](https://twelvedata.com) → Sign up → API Keys | 800 credits/day, 8/min |
| `FINNHUB_API_KEY` | [finnhub.io](https://finnhub.io) → Sign up → Dashboard | 60 calls/min |
| `ALPHAVANTAGE_API_KEY` | [alphavantage.co](https://www.alphavantage.co/support/#api-key) | 25 calls/day (free) |

### Optional (graceful degradation if not set)

| Variable | Where to Get It | Without It |
|----------|----------------|------------|
| `FRED_API_KEY` | [fred.stlouisfed.org/docs/api/api_key.html](https://fred.stlouisfed.org/docs/api/api_key.html) — instant, no credit card | Context tab shows no macro data |
| `TRADIER_ACCESS_TOKEN` | [tradier.com](https://tradier.com) → developer account | Loses the 3rd-tier OHLCV/Quote fallback (confirmed production-tier, 120 req/min) — chain degrades to yfinance as the last active tier |
| `SIMFIN_API_KEY` | [simfin.com](https://simfin.com) | Only needed for backtest scripts (`backend/backtest/`), not the live app |
| `FMP_API_KEY` | [financialmodelingprep.com](https://financialmodelingprep.com) | Currently dormant regardless — kept in code pending a future paid-plan decision |

> **Without ALPHAVANTAGE_API_KEY:** EPS growth, revenue growth, and news sentiment fall back to yfinance data.

### Example `.env` file

```env
# Required
TWELVEDATA_API_KEY=your_twelvedata_key_here
FINNHUB_API_KEY=your_finnhub_key_here
ALPHAVANTAGE_API_KEY=your_alphavantage_key_here

# Optional
FRED_API_KEY=your_fred_key_here
TRADIER_ACCESS_TOKEN=your_tradier_token_here
SIMFIN_API_KEY=your_simfin_key_here
FMP_API_KEY=your_fmp_key_here
```

---

## Running the App

### Quick start (both services)

```bash
# From project root
./start.sh

# Or start individually
./start.sh backend   # Backend only (http://localhost:5001)
./start.sh frontend  # Frontend only (http://localhost:3000)
```

### Manual start

```bash
# Terminal 1 — Backend
cd backend
source venv/bin/activate
python backend.py

# Terminal 2 — Frontend
cd frontend
npm start
```

### Stop services

```bash
./stop.sh           # Stop both
./stop.sh backend   # Stop backend only
./stop.sh frontend  # Stop frontend only
```

---

## Usage

### Analyze a Stock

1. Open http://localhost:3000
2. Enter ticker symbol (e.g., "AAPL")
3. Click "Analyze" or press Enter
4. View results:
   - Market backdrop, Technical Read, Mean-Reversion Read, Trade Setup (pullback plan: Entry/Stop/Target from real support/resistance), Fundamentals
   - No verdict is shown; the facts are laid out and you decide (Day 123–124)
   - Pattern detection and volume analysis
5. Click **Size this plan →** on Trade Setup to size the trade in the Position Sizing Calculator

### Scan for Opportunities

1. Click "Scan Market" tab
2. Select strategy:
   - **Reddit**: Mid-cap+, high relative volume
   - **Minervini** (Large-Cap Momentum Filter): Large-cap ($10B+) stocks above rising SMA50/SMA200 with positive momentum
   - **Momentum**: Sustainable 5-50% monthly gains
   - **Value**: Quality at fair price (P/E 5-25)
   - **Best Candidates**: Backtested Config C picks (ADX>=20, RSI 50-70, EMA10>EMA21, positive 52W performance, RVOL>=1)
   - **Near Breakout**: Stage-2 stocks within 8% of their 52-week high
   - Or one of 2 curated personal watchlists (Nirmal's Watchlist, Master Framework Watchlist)
3. Select index (S&P 500, NASDAQ 100, Dow 30, All US, TSX 60, All Canadian)
4. Click "Scan for Opportunities"
5. Click any result to run full analysis

### Sector Rotation

1. Click **Sectors** tab to see all 11 SPDR sector ETFs, grouped by RRG quadrant (Leading / Improving / Weakening / Lagging), plus a Cap Size Rotation strip
2. Read the plain-English takeaway and the macro-alignment note (whether the current macro backdrop supports the rotation shown)
3. Click "Scan for [Sector]" on the recommended card to filter scan results to that sector

### Context Tab (Macro Pre-Flight)

1. Click **Context** tab
2. Cycle/yield-curve and economic-indicator cards load automatically (FRED data — no ticker needed), along with the Market Phase banner
3. Search a ticker on Analyze tab → the news/sentiment column populates for that ticker

### Validate Data Accuracy

The old "Validate Data" tab (web-scraping comparison, 10-15 s per ticker) was **removed Day 126**. Use the **Data Sources** tab below: it checks the cached bars, flags unadjusted stock splits, and shows which provider served the data. (The backend `/api/validation/*` routes are unused and logged in Known Issues.)

**Forward Test tab:** hidden from the tab bar Day 126 (paper trading was discontinued Day 113); its code is kept but unreachable.

### View Data Sources

1. Analyze a ticker, then click the "Data Sources" tab
2. You see:
   - The instrument's exchange, currency and fund type
   - A data-quality verdict and only the checks that warn or fail
   - Where the prices came from, and the real source chain with health and tested coverage
   - Cache numbers and indicator formulas (collapsed)

### Forward Test (Paper Trading)

Click **Forward Test** tab to see the automated paper-trading engine's status (open/closed positions and per-ticker entry/exit detail for both the momentum and mean-reversion systems, with a manual "Force Run Now" trigger), or record trades manually in the separate R-multiple journal (Van Tharp SQN framework).

### Settings

Click **Settings** tab to configure account size, risk percentage (2-5%), and position sizing preferences for the Position Sizing Calculator (Van Tharp R-multiple framework).

---

## API Reference

### GET /api/health

Returns backend health status including multi-source provider information.

```json
{
  "status": "healthy",
  "timestamp": "2026-07-22T16:24:13Z",
  "version": "2.44",
  "defeatbeta_available": true,
  "tradingview_available": true,
  "sr_engine_available": true,
  "validation_available": true,
  "sqlite_cache_available": true,
  "data_provider_available": true,
  "cache": {"ohlcv_count": 45, "fundamentals_count": 32, "market_count": 5, "cache_size_kb": 1024},
  "providers": {
    "providers": {
      "twelvedata": {"configured": true, "type": "OHLCV + Intraday"},
      "finnhub": {"configured": true, "type": "Fundamentals + Quote"},
      "alphavantage": {"configured": true, "type": "Fundamentals (growth) + News"},
      "yfinance": {"configured": true, "type": "All (fallback)"},
      "tradier": {"configured": true, "type": "OHLCV + Quote (last resort)"}
    }
  }
}
```

### GET /api/stock/\<ticker\>

Returns price data and basic info. **Does not include fundamentals** — call `/api/fundamentals/<ticker>` separately (a hardcoded-zeros fundamentals bug used to corrupt categorical scoring here, so this endpoint deliberately never returns that field).

```json
{
  "ticker": "AAPL",
  "name": "Apple Inc.",
  "currentPrice": 272.97,
  "fiftyTwoWeekHigh": 288.62,
  "fiftyTwoWeekLow": 169.21,
  "avgVolume": 48123456,
  "priceHistory": [...]
}
```

### GET /api/fundamentals/\<ticker\>

Returns fundamental data with multi-source fallback (Finnhub → AlphaVantage → yfinance).

```json
{
  "source": "finnhub",
  "dataSource": "finnhub",
  "dataQuality": "full",
  "fallbackUsed": false,
  "ticker": "AAPL",
  "roe": 151.91,
  "epsGrowth": 12.5,
  "revenueGrowth": 6.43,
  "debtToEquity": 1.34,
  "profitMargin": 24.3,
  "_field_sources": {
    "pe": "finnhub",
    "roe": "finnhub",
    "epsGrowth": "alphavantage",
    "revenueGrowth": "alphavantage"
  }
}
```

**Data Quality Values:** `"full"` (multi-source working), `"partial"` (yfinance fallback only), `"unavailable"`

### GET /api/sr/\<ticker\>

Returns Support & Resistance levels with a trade setup. **Day 126: the default is the simple engine** (zones in `meta.zones`, `method: "simple"`, no `mtf`/`levelScores`/projected fields); the example below is the legacy shape, still returned by `?engine=legacy`. See `docs/claude/versioned/API_CONTRACTS_DAY126.md`.

```json
{
  "ticker": "AAPL",
  "currentPrice": 272.97,
  "volume": 48123456,
  "change": 1.24,
  "method": "agglomerative",
  "support": [251.19, 245.67, 238.90],
  "resistance": [273.29, 280.45, 288.62],
  "suggestedEntry": 251.19,
  "suggestedStop": 243.65,
  "suggestedTarget": 273.29,
  "riskReward": 2.93,
  "meta": {
    "mtf": {
      "enabled": true,
      "confluence_pct": 27.3,
      "confluent_levels": 3,
      "total_levels": 11,
      "weekly_support": [250.50, 232.00],
      "weekly_resistance": [275.00, 290.00],
      "confluence_map": {
        "251.19": {"confluent": true, "weekly_match": 250.50}
      }
    },
    "marketStructure": {
      "structure": "Uptrend",
      "trendAgeBars": 34,
      "volumeBehavior": "rising",
      "recentPivots": [{"type": "HH", "price": 273.29}, {"type": "HL", "price": 251.19}]
    }
  }
}
```

### GET /api/provenance/\<ticker\>

Returns detailed data source provenance for transparency.

```json
{
  "ticker": "AAPL",
  "price_data": {
    "source": "yfinance",
    "cached": true,
    "cache_age_seconds": 3600,
    "fields": {
      "currentPrice": {"source": "yfinance", "cached": true},
      "fiftyTwoWeekHigh": {"source": "yfinance", "cached": true}
    }
  },
  "fundamentals": {
    "source": "finnhub",
    "cached": true,
    "cache_age_seconds": 86400,
    "fields": {
      "roe": {"source": "finnhub", "formula": "Net Income / Shareholders Equity"},
      "epsGrowth": {"source": "alphavantage", "formula": "(Current EPS - Previous EPS) / Previous EPS"}
    }
  }
}
```

### GET /api/cache/status

Returns detailed cache statistics.

```json
{
  "status": "healthy",
  "storage": "sqlite",
  "database_size_kb": 1024,
  "ohlcv": {
    "count": 45,
    "hit_rate_24h": 0.87,
    "entries": [{"ticker": "AAPL", "cached_at": "...", "expires_at": "..."}]
  },
  "fundamentals": {
    "count": 32,
    "hit_rate_24h": 0.92,
    "entries": [...]
  }
}
```

### POST /api/cache/clear

Clear cache with optional filters.

```
POST /api/cache/clear              # Clear all
POST /api/cache/clear?ticker=AAPL  # Clear specific ticker
POST /api/cache/clear?type=ohlcv   # Clear specific cache type
```

### GET /api/scan/tradingview

Batch scan for opportunities. `strategy` accepts `reddit`, `minervini`, `momentum`, `value`, `best`, or `breakout`. `market_index` accepts `sp500`, `nasdaq100`, `dow30`, `tsx60`, or `canada` (default: all US).

```
GET /api/scan/tradingview?strategy=reddit&limit=50&market_index=sp500
```

```json
{
  "strategy": "reddit",
  "marketIndex": "sp500",
  "totalMatches": 847,
  "returned": 50,
  "timestamp": "2026-07-22T16:24:13Z",
  "candidates": [
    {
      "ticker": "GEV",
      "name": "GE Vernova",
      "price": 723.0,
      "marketCap": 196164696259,
      "rsi": 73.49,
      "relativeVolume": 4.53
    }
  ]
}
```

### GET /api/patterns/\<ticker\>

Detect chart patterns (VCP, Cup & Handle, Flat Base) and Minervini Trend Template.

```json
{
  "ticker": "AAPL",
  "patterns": {
    "vcp": {"detected": false, "confidence": 0},
    "cup_handle": {"detected": true, "confidence": 72.5},
    "flat_base": {"detected": false, "confidence": 0}
  },
  "summary": {
    "patterns_detected": ["cup_handle"],
    "best_pattern": "cup_handle",
    "confidence": 72.5,
    "actionable": true
  },
  "trend_template": {
    "criteria_met": 7,
    "total_criteria": 8,
    "details": [...]
  }
}
```

### GET /api/fear-greed

Returns CNN Fear & Greed Index for sentiment assessment.

```json
{
  "value": 62.5,
  "rating": "Greed",
  "assessment": "Strong",
  "timestamp": "2026-02-25T16:00:00Z",
  "previousClose": 58.2,
  "source": "CNN Fear & Greed Index"
}
```

**Assessment mapping:** Strong (60-80), Neutral (35-60), Weak (<35 or >80)

### GET /api/earnings/\<ticker\>

Flags upcoming earnings to avoid gap risk.

```json
{
  "ticker": "AAPL",
  "has_upcoming": true,
  "earnings_date": "2026-04-30",
  "days_until": 5,
  "warning": "📅 Earnings in 5 days",
  "recommendation": "AWARE - Consider exiting before earnings if position is taken.",
  "source": "calendar"
}
```

### GET /api/sectors/rotation

Returns 11 SPDR sector ETFs ranked by RS ratio vs SPY with RRG quadrant classification, cap-size rotation (QQQ/MDY/IWM), and a macro-alignment read. Cached per trading day. **Note:** `frontend/src/services/api.js`'s `fetchSectorRotation()` reconstructs this object field-by-field rather than passing it through raw — if you add a new backend field here, it must also be added there or the frontend silently won't receive it (a real bug found Day 92).

```json
{
  "sectors": [
    {
      "etf": "XLK",
      "name": "Technology",
      "price": 268.41,
      "rsRatio": 1.05,
      "rsMomentum": 0.02,
      "quadrant": "Leading",
      "weekChange": 2.1,
      "monthChange": 5.3
    }
  ],
  "sectorCount": 11,
  "mapping": {
    "Technology": "XLK",
    "Information Technology": "XLK",
    "Financials": "XLF"
  },
  "size_rotation": [
    {"etf": "QQQ", "label": "Large Cap Growth", "rsRatio": 101.9, "quadrant": "Weakening"}
  ],
  "size_signal": "Mixed",
  "size_signal_detail": "mid/small caps gaining, large cap fading",
  "macro_alignment": "Macro backdrop is NEUTRAL — neither confirming nor contradicting the current sector picture.",
  "macro_alignment_status": "neutral",
  "timestamp": "2026-07-22T16:24:13Z",
  "period": "3mo"
}
```

**Quadrants:** Leading (RS>1 + rising), Weakening (RS>1 + falling), Lagging (RS<1 + falling), Improving (RS<1 + rising)
**`macro_alignment_status`:** `aligned` | `cross_current` | `neutral`

### GET /api/cycles

Returns 6 calendar/yield cycle cards. Requires `FRED_API_KEY`. Cached 6h.

```json
{
  "cards": [
    {
      "name": "Yield Curve",
      "value": "+0.62%",
      "phase": "Normal · Steepening",
      "regime": "FAVORABLE",
      "source": "FRED T10Y2Y"
    }
  ],
  "options_block": {"has_options_block": false, "reason": null},
  "summary": {"favorable": 4, "neutral": 1, "adverse": 1}
}
```

### GET /api/econ

Returns 4 economic indicator cards (Fed Funds, CPI, PMI proxy, Unemployment). Cached 6h.

### GET /api/news/\<ticker\>

Returns news sentiment + short interest. Requires `ALPHAVANTAGE_API_KEY`. Cached 4h.

### GET /api/context/\<ticker\>

Aggregates cycles + econ + news. Computes `overall_regime` across 10 indicators and `options_block`.

```json
{
  "ticker": "AMD",
  "overall_regime": "FAVORABLE",
  "regime_counts": {"favorable": 7, "neutral": 2, "adverse": 1},
  "total_indicators": 10,
  "options_block": {"has_options_block": false, "reason": null},
  "cycles": {...},
  "econ": {...},
  "news": {...}
}
```

### GET /api/data/freshness

Returns cache age and freshness status per data source for the UI freshness meter.

```
GET /api/data/freshness?ticker=AAPL
```

```json
{
  "sources": [
    {
      "name": "Price Data",
      "key": "ohlcv",
      "status": "fresh",
      "ageMinutes": 45.2,
      "source": "twelvedata"
    },
    {
      "name": "Fundamentals",
      "key": "fundamentals",
      "status": "aging",
      "ageMinutes": 4320.0,
      "source": "finnhub"
    }
  ]
}
```

**Status values:** `fresh` (green), `aging` (yellow), `stale` (red), `live` (blue), `unknown` (gray)

### GET /api/scan/strategies

Returns available scan strategy definitions.

```json
{
  "strategies": [
    {"id": "reddit", "name": "Reddit Style", "description": "Mid-cap+, high relative volume, momentum stocks"},
    {"id": "minervini", "name": "Large-Cap Momentum Filter", "description": "Large-cap ($10B+) stocks above rising SMA50/SMA200 with positive 1W/1M momentum"},
    {"id": "momentum", "name": "Momentum", "description": "Sustainable gains, RSI 50-75 (not overbought)"},
    {"id": "value", "name": "Value", "description": "Quality stocks above 200 SMA at fair RSI levels"},
    {"id": "best", "name": "Best Candidates", "description": "Stage 2 + ADX≥20 + RSI 50-70 + EMA10>EMA21 + positive 52W performance + RVOL≥1"},
    {"id": "breakout", "name": "Near Breakout", "description": "Stage-2 stocks within 8% of 52-week high, RSI 50-70, ADX≥20"}
  ]
}
```

### GET /api/paper-trading/status

Read-only status of the automated paper-trading ledger — open/pending/closed positions and stats for both systems (momentum, mr), plus per-position ticker/entry/exit detail.

```json
{
  "lastRunDate": "2026-07-22",
  "systems": {
    "momentum": {
      "openPositions": 14,
      "closedTrades": 1,
      "stats": {"total_trades": 1, "win_rate": 0.0, "profit_factor": 0.0, "expectancy": -4.731, "avg_r_multiple": -1.0},
      "positions": {"open": [...], "pending": [...], "closed": [...]}
    },
    "mr": {
      "openPositions": 3,
      "closedTrades": 23,
      "stats": {"total_trades": 23, "win_rate": 95.65, "profit_factor": 20.54, "expectancy": 4.271, "avg_r_multiple": 0.854},
      "positions": {"open": [...], "pending": [...], "closed": [...]}
    }
  }
}
```

### POST /api/paper-trading/trigger

Manually force-runs the daily paper-trading job (catch-up after a missed scheduled run). Synchronous — can take 10-30+ seconds (live OHLCV fetches + TradingView scan).

```json
// Response
{"summary": {"momentum_signals": 0, "mr_signals": 2, "positions_stepped": 17, "date": "2026-07-22"}}
```

### GET /api/breakout/\<ticker\>

Returns one of 7 states (Day 125 simple rules, completed daily bars only — today's unfinished bar is dropped until 16:30 ET): `FAILED_BREAKOUT`, `EXTENDED_CHASE_RISK`, `RETEST_ENTRY`, `BREAKOUT_CONFIRMED`, `BREAKOUT_LIGHT_VOLUME`, `BREAKOUT_WATCH`, `NOT_READY`.

```json
{
  "ticker": "AAPL",
  "status": "BREAKOUT_LIGHT_VOLUME",
  "humanAction": "Closed above the 60-day high on light volume. Not confirmed.",
  "asOfDate": "2026-11-11",
  "currentPrice": 355.63,
  "breakoutLevel": 351.73,
  "pctFromLevel": 1.11,
  "breakoutDate": "2026-11-11",
  "breakoutAge": 0,
  "rvol": 0.78,
  "dataPoints": 260,
  "source": "DataProvider",
  "barDropped": true,
  "apiTimestamp": "2026-11-12T13:31:36"
}
```

### POST /api/breakout/batch

Batch breakout status for up to 20 tickers in one call (Scan tab badge column). Returns partial results — a bad ticker doesn't fail the whole batch.

```json
// Request
{"tickers": ["AAPL", "NVDA", "MSFT"]}
```

### GET /api/mr/signal/\<ticker\>

Checks for an active mean-reversion signal (RSI(2) < 10, above 200 SMA, liquidity gate).

```json
{"ticker": "AAPL", "signal": true, "rsi2": 8.3, "range_bound": true}
```

### GET /api/mr/scan

Scans a universe (default: `mean_reversion.DEFAULT_MR_UNIVERSE`, or pass `?tickers=AAPL,MSFT,...`) for active MR signals.

```json
{"signals": [{"ticker": "AAPL", "rsi2": 8.3}], "scanned": 54, "found": 1}
```

### GET /api/value/\<ticker\>

Value-investing analysis (Buffett/Graham/Lynch/Damodaran framing) — quality (ROIC, ROE, FCF yield) + valuation (Graham Number, P/E, PEG/PEGY). Zero impact on the swing verdict.

```json
{
  "ticker": "AAPL",
  "cap_size": "large",
  "sector": "Technology",
  "quality": {
    "roic": {"value": 42.1, "wacc_approx": 9.0, "spread": 33.1, "verdict": "strong"},
    "roe": {"value": 151.9, "threshold": 15.0, "leverage_flag": true, "verdict": "strong"},
    "fcf_yield": {"value": 3.2, "verdict": "decent"},
    "verdict": "strong"
  },
  "valuation": {"...": "Graham Number, P/E, PEG/PEGY — same shape pattern as quality"}
}
```

### GET /api/market/phase

N4 Market Phase Synthesis — classifies current market-wide conditions into one of 5 phases from SPY trend + VIX level, with breadth and sector-leadership as supporting context. Ticker-independent, cached per trading day, purely informational.

```json
{
  "phase": "Late Bull",
  "description": "SPY still above its 200-day average but momentum slowing, or VIX creeping up — uptrend intact but maturing.",
  "signals": {
    "spy": {"close": 754.51, "sma200": 695.85, "aboveSma200": true, "pctChange20d": -0.04, "trendBucket": "FLAT"},
    "vix": {"current": 16.08, "pctChange10d": -3.07, "levelBucket": "CALM"},
    "breadth": {"rspSpyRatio": 0.2823, "pctChange20d": 0.08, "label": "Flat"},
    "sectors": {"growthReturn20d": -1.57, "defensiveReturn20d": 2.74, "label": "Mixed"}
  }
}
```

### GET /api/market/spy

SPY OHLCV via the standard multi-source chain (used for RS calculations).

### GET /api/market/vix

Current VIX level via the quote chain (cache 1h → yfinance → Finnhub → Tradier → stale cache).

### GET /api/validation/results

Get latest (or specific) validation results. Params: `?run_id=20260225_103000`

### GET /api/validation/history

Get list of all validation runs. Params: `?limit=10`

### POST /api/validation/run

Cross-validate data against external sources.

```json
// Request
{ "tickers": ["AAPL", "NVDA", "MSFT"] }

// Response
{
  "summary": {
    "quality_score": 92.3,
    "coverage_rate": 97.4,
    "accuracy_rate": 100.0,
    "passed": 94,
    "failed": 0,
    "warnings": 9
  },
  "ticker_results": [...]
}
```

---

## Data Sources

### Multi-Source Provider System (v4.14, extended Day 83)

STA uses a multi-source data architecture with automatic fallback chains, eliminating single-point-of-failure dependency on any one provider. The real OHLCV chain is TwelveData → yfinance → Tradier → stale cache; fundamentals is Finnhub → AlphaVantage → yfinance.

### TwelveData (Primary - OHLCV)

- **What:** Daily OHLCV price data, intraday data (for 4H RSI)
- **Rate Limit:** 8 requests/min, 800/day (free tier)
- **API Key:** Required (`TWELVEDATA_API_KEY` in `.env`)
- **Reliability:** High, official API

### Finnhub (Primary - Fundamentals)

- **What:** PE, ROE, ROA, Debt/Equity, Profit Margin, Beta, Current Ratio
- **Rate Limit:** 60 requests/min (free tier, unlimited daily)
- **API Key:** Required (`FINNHUB_API_KEY` in `.env`)
- **Note:** Lacks epsGrowth and revenueGrowth — filled by AlphaVantage

### AlphaVantage (Backup - Growth Metrics + News)

- **What:** EPS Growth, Revenue Growth (fills Finnhub gaps) + News Sentiment for Context Tab
- **Rate Limit:** 25/day (free tier)
- **API Key:** Required (`ALPHAVANTAGE_API_KEY` in `.env`)

### yfinance (Universal Fallback)

- **What:** All data types (prices, fundamentals, earnings, stock info)
- **Rate Limit:** Self-imposed 30/min
- **API Key:** None (unofficial Yahoo Finance scraper)
- **Reliability:** Variable — subject to Yahoo throttling/blocking

### Tradier (Last Resort - OHLCV + Quote)

- **What:** Daily OHLCV and quote data (VIX, etc.) — 3rd-tier fallback, added Day 83
- **Rate Limit:** 120 requests/min (confirmed production-tier)
- **API Key:** Required for this tier (`TRADIER_ACCESS_TOKEN` in `.env`) — chain simply stops one tier earlier without it
- **Reliability:** High, official brokerage API

### ~~Stooq~~ (Inactive since Day 82)

- **What:** Daily OHLCV only via pandas_datareader — kept in code for status reporting only, **not in the active fallback chain** (bot-blocked)
- **API Key:** None

### Field-Level Merge Strategy

```python
# Finnhub provides most fundamental fields
# AlphaVantage fills growth gaps (epsGrowth, revenueGrowth)
# yfinance fills any remaining gaps
# Result includes _field_sources for transparency
merged = {
    "pe": "finnhub",
    "roe": "finnhub",
    "epsGrowth": "alphavantage",    # Finnhub lacks this
    "revenueGrowth": "alphavantage", # Finnhub lacks this
    "pegRatio": "yfinance"     # Only yfinance has this
}
```

### TradingView Screener (Scanning)

- **What:** Batch market scanning with filters
- **Update Frequency:** Real-time
- **Filters Available:** Market cap, RSI, SMA relationships, volume, sector

---

## Validation System

### Purpose

Ensure our data matches external sources to maintain accuracy.

### Sources Compared

| Our Data | Compared Against |
|----------|------------------|
| Price, P/E, EPS, 52w High/Low | StockAnalysis.com |
| ROE, Debt/Equity, Revenue Growth | Finviz.com |
| S&R Logic | Internal consistency checks |

### Metrics

| Metric | Formula |
|--------|---------|
| **Coverage** | Checks with external data / Total checks |
| **Accuracy** | Passed checks / Validated checks |
| **Quality Score** | Coverage × Accuracy |

### Tolerances (Day 42, revised Day 54 - Methodology-Aware)

```python
TOLERANCES = {
    'price': 2%,
    'pe_ratio': 10%,
    'roe': 20%,            # Increased for methodology differences
    'revenue_growth': 25%, # Fiscal YoY vs TTM differences (was 85%, unit bug fixed Day 54)
    'eps_growth': 25%,
    'debt_equity': 50%,    # Total debt vs long-term only
    '52w_high': 1%,
    '52w_low': 1%
}
```

**Note:** Tolerances account for legitimate methodology differences between data providers (e.g., fiscal year YoY vs TTM for revenue growth).

---

## Known Limitations

### Data Limitations

1. **Price delay** - 15-30 minute delay (acceptable for swing trading)
2. **AlphaVantage free tier** - 25 calls/day (4h cache mitigates this)
3. **TwelveData free tier** - 800 credits/day, 8/min (sufficient for ~100 tickers/day)
4. **Field-level gaps** - Some fundamental fields may come from fallback providers
5. **Alpha Vantage free tier** - 25 calls/day; news sentiment cache (4h TTL) is mandatory

### S&R Engine (legacy, `?engine=legacy`; the Analyze page uses `simple_sr.py` since Day 126)

1. **100% detection rate** - Agglomerative clustering finds levels for all stocks
2. **Multi-timeframe confluence** - ~27% of levels confirmed by weekly data
3. **Touch-based scoring** - Levels ranked by historical significance
4. **Fibonacci extensions** - Available for ATH stocks

### Validation Methodology Differences

1. **Debt/Equity** - Different providers use total debt vs long-term only (30-50% variance)
2. **Revenue Growth** - Fiscal YoY vs TTM differences between sources (60-85% variance)
3. **These are not bugs** - Different valid calculation methods

### Known Open Issues (current, see `docs/claude/versioned/KNOWN_ISSUES_DAY107.md`)

1. **Backtest↔Live Fundamentals Mismatch** (Medium) - 40% disagreement rate between live (Finnhub/AlphaVantage/yfinance TTM) and backtested (SimFin quarterly) fundamentals labels. Mitigation choice still pending.
2. **Volume confirmation missing from the decision engine** (Low) - Neither the Full Analysis verdict nor the Simple Checklist check whether a price move is confirmed by rising volume vs. thin volume. A Day 107 backtest spike tested one design (1.5x volume on entry day) and found it too strict to evaluate (cut trades 93%) — needs a different filter shape before another backtest, still deferred behind the paper-trading freeze either way.
3. **Per-ticker data-fetch failures aren't distinguished from "not yet checked"** (Medium) - The Data Sources tab's per-provider health map correctly reflects real outages, but the per-ticker panel can't yet tell you whether a specific stock's last data fetch actually failed vs. was simply never attempted. Found in a Day 108 full-system audit; needs new failure-tracking state to fix properly.

### Deferred Features

| Feature | Reason for Deferral |
|---------|---------------------|
| ~~TradingView Lightweight Charts (Price Structure Phase 3)~~ | Closed Day 125: decided against an in-app chart (the user reads charts in TradingView; a second chart adds a place to look) |
| Candlestick Patterns | 4 viable patterns identified by research (Day 63) — deferred for implementation effort (needs pure-NumPy port, TA-Lib not installed), not accuracy concerns |

---

## Roadmap

> **Day 141 (v4.78):** TQQQ.TO and TQQQ joined the Leveraged Fund Check, and Trade Setup and Key Levels now place levels around the last completed close, so the plan and the price no longer disagree while the market is open. Open: after-close check (#34), wrong "rate limit" message for unknown symbols (#37).
>
> **Day 140 (v4.77):** the Sectors tab was tested and fixed: 1 week and 1 month now count the right trading days, each list shows the date of its prices, missing funds are named, and Refresh no longer fails or loses a race silently. Open: small Sectors leftovers (#36), then the Context tab data audit.
>
> **Day 139 (v4.76):** the Leveraged Fund Check card shows what the underlying's support/resistance, breakout and RSI(2) engines say, the support zone low edge next to the stop, and a gap sentence; the Leveraged Board marks funds that moved 1.5x or more of what their options expect. Open: after-close check of the read (#34); stop distance on leveraged funds parked (#35).
>
> **Day 138 (no version change):** the Leveraged Board page and its skill gained Canadian look-alike quotes next to the matching US funds, quote-time labels, a mark for stale last prices, and a colour redesign; none of the 10 Canadian funds is in STA yet (ROADMAP #33).
>
> **Day 137 (v4.75):** new Leveraged Fund Check card on the Analyze page for leveraged ETFs (the underlying's trend rules met, swing against its own history, daily-reset drag, recovery) and a separate Leveraged Board page with an IBKR-backed skill; removing the Scan Market tab stays parked (ROADMAP #31). Open: confirm two leverage multiples, editable trend rules (ROADMAP #32).
>
> **Day 137:** removing the Scan Market tab is parked as ROADMAP #31 (plan written, not built; the tab still works today).
>
> **Day 136 (v4.74):** the Data Sources tab now says whether a ticker's last provider check answered, failed or was never recorded, shows "no key" for a provider without a key, and every sentence on it was checked by a statement audit (0 wrong) and a rare-state page test. Open data items: Scan, Sectors and Context audit and the direct provider calls, a second Canada price source (ROADMAP #30).
>
> **Day 135 (v4.73):** the Alpaca startup warning (ROADMAP #29) is done (`.env` now wins over a stale launch environment); the Analyze header says when prices are a saved copy and carries thin-data and leveraged-comparison notes; a second Canada price source (ROADMAP #30) is the main open data item, and thin-ETF close differences are not being pursued. Open priorities are mirrored in `docs/claude/stable/ROADMAP.md`.
>
> **Day 134 (v4.71):** the open priorities are mirrored in `docs/claude/stable/ROADMAP.md` (data-source audit round 2, Alpaca startup warning, thin tickers, Data Sources tab statement audit). Trade Setup now flags a plan the live price has already broken.

### Completed ✅

- v1.0: Single stock analysis, 75-point scoring
- v1.1: TradingView screener integration
- v1.2: S&R Engine with trade setups
- v1.3: Validation Engine with UI
- v2.0: Score breakdown with explanations
- v2.5: Trade viability display
- v2.9: Simplified Binary Scoring (4→9 criteria, Day 60)
- v3.0: Settings tab + Position Sizing Calculator
- v3.1: Auto-fill integration (Analysis → Position Calculator)
- v3.2: Session refresh, position controls (max position, manual override)
- v3.3: Agglomerative S&R clustering (100% detection rate)
- v3.4: Multi-timeframe confluence, fundamentals transparency
- v3.5: SQLite persistent cache (5.5x speedup)
- v3.6: start.sh/stop.sh service management scripts
- v3.7: Data Sources tab (full transparency UI)
- v3.8: Dual Entry Strategy UI (Conservative vs Aggressive)
- v3.9: Validation tolerances fixed (92.3% quality), VIX real-time fix
- **v4.2: Pattern Detection** ✅ VCP, cup-and-handle, flat base detection + Minervini Trend Template
- **v4.4: Sentiment Integration** ✅ CNN Fear & Greed Index (real data, free API)
- **v4.5: Categorical Assessment** ✅ Replaced 75-point scoring with Strong/Decent/Weak categories
- **v4.7: Forward Testing UI** ✅ Paper trading with R-multiple tracking and Van Tharp statistics
- **v4.9: Enhanced Volume** ✅ OBV indicator + divergence detection + enhanced RVOL
- **v4.10: Earnings Warning** ✅ Flags stocks with earnings within 7 days
- **v4.13: Holding Period Selector** ✅ Quick/Standard/Position with signal weighting
- **v4.14: Multi-Source Data** ✅ 5 providers with automatic fallback chains
- **v4.15: Decision Matrix** ✅ 3-step synthesis: Should I Trade? → When Enter? → Does Math Work?
- **v4.16: Holistic 3-Layer Backtest** ✅ 60 tickers, statistically significant edge (p=0.002)
- **v4.17: Production Coherence** ✅ Bear regime filter, threshold sync, 5th filter redesign
- **v4.18: Index Filters** ✅ S&P 500 / NASDAQ 100 / Dow 30 scan filters (Day 56)
- **v4.19: Sector Rotation Phase 1** ✅ RS ranking, RRG quadrant, badge + scan column (Day 58)
- **v4.20: Cache Freshness Meter** ✅ Freshness endpoint + UI dots (Day 59)
- **v4.21: Canadian Market (Scan)** ✅ TSX 60 + All Canadian scan (Day 59)
- **v4.22: 9-Criteria Checklist + Growth Fix** ✅ Simple Checklist 4→9 criteria, EPS/Revenue YoY fix (Day 60)
- **v4.24: Sector Rotation Phase 2 + Context Tab** ✅ Dedicated Sectors tab, FRED macro, news sentiment (Day 62)
- **v4.27: Deep Audit + 18 Bug Fixes** ✅ VCP, ATR, W-FRI, stops, patterns, labels, constants (Day 64)
- **v4.30: Universal Principles Tier 0-1** ✅ 4-LLM audit, bug fixes, ATR-primary stops, parameter stability (Day 69)
- **v4.31: Universal Principles Tier 2-3** ✅ VIX position sizing, blended RS (info), MR engine (Day 70)
- **v4.32: Simplicity Premium** ✅ Sentiment info-only, progressive disclosure, cap-aware checklist (Day 70B)
- **v4.37: Fable Remediation + Breakout Wiring** ✅ MR transaction costs + gap-aware fills, backtest statistics overhaul, JS↔Python verdict parity fix (86,400-combo grid), fundamentals mismatch measured, breakout classification engine wired (`/api/breakout/<ticker>`) (Day 78-79)
- **v4.38: Survivorship-Free Re-Validation + Paper-Trading Instrumentation** ✅ Fable Remediation Plan complete (all 5 phases): unbiased-universe backtest (Config C PF 1.61→1.40), one-time MR liquidity re-test (PF 0.99→1.16), entry-slippage + regime-snapshot logging in Forward Test tab (Day 79-80)
- **v4.39: Automated Paper Trading Engine** ✅ Unattended daily job takes every qualifying signal with zero human filtering (removes selection bias); shared TradingView query + `live_mode` exit replay prevent backtest/live drift (Day 81)
- **v4.41: Breakout Enhancement Plan + Fable Hygiene Audit** ✅ Breakout badge column + `/api/breakout/batch` + `/breakout-watch` skill; process/hygiene audit fixed 2 git risk items and deleted ~20 dead files (Day 82)
- **v4.42: Data-Source Reliability + BottomLineCard Removal** ✅ 5 data-source bugs fixed, cross-process rate-limiter/circuit-breaker state shared via SQLite; redundant Bottom Line Card removed, breakout status added to Analyze page (Day 83)
- **v4.43: UI Code Quality Fix Plan** ✅ 3 Fable audits (Analyze page cards, Scan tab, Tradier eval) synthesized and fully executed — 6 real bugs, 6 DRY-violation cleanups, dead-code removal, a new Tradier data provider (3rd-tier OHLCV/quote fallback), and UI polish, all browser-verified (Day 82-83)
- **v4.44: Master Framework Watchlist** ✅ 76-ticker Scan tab preset sourced from the user's Notion investment research (AI Supply Chain, CanGem, STRATUM, QUBIT frameworks); `/api/sr/<ticker>` gained free `volume`/`change` fields after live testing found a summary-table gap (Day 85-86)
- **v4.45: Breakout Enhancement Plan Complete + N4 Market Phase + Price Structure Phase 2** ✅ "Near Breakout" scan preset (Stage-2 stocks within 8% of 52W high) completes the whole Breakout plan; market-wide phase classifier (Bull Rally/Late Bull/Distribution/Correction/Recovery) added to the Context tab; HH/HL/LH/LL structure classification added to the Price Structure Card (Day 87)
- **v4.46: Paper Trading Ledger Surfaced in UI** ✅ New status panel + manual "Force Run Now" trigger in the Forward Test tab for the automated paper-trading engine (previously CLI-only) — a scoped exception to the freeze since it directly aids the paper-trading gate itself (Day 88)
- **v4.47: MR Universe Widened** ✅ Mean-reversion's live signal universe widened from a static 54-ticker list to a dynamic ~150-ticker TradingView scan for faster sample accumulation (8 signals in one test run vs. 0-2/day historically) (Day 89)
- **v4.48: Session 28 Audit Triage** ✅ Fixed 4 top-priority findings from a hub-side audit — Scan tab mislabel, Sectors tab false claims, Context tab CPI date-alignment bug, paper-trading exit-rule integrity (replay now anchors to stored entry values) (Day 91)
- **v4.49: Paper-Trading Bug Fix + Per-Ticker UI** ✅ Fixed a real bug where a signal's date could be stamped from the wall clock instead of the trading day it came from, permanently stranding it (momentum jumped from 3 to 10 open positions on repair); `/api/paper-trading/status` now surfaces per-ticker entry/exit detail in the Forward Test tab. Confirmation bar raised from 50 to 100 trades/system (Day 92)
- **v4.50: Sectors/Context Tab Audit + Cross-Tab Connection** ✅ Independent of the paper-trading freeze (pure display/UI logic): fixed a mid-cap-blind rotation banner, a bar-color/label contradiction, and redesigned the Sectors tab's CTA/card layout for beginner interpretability; fixed a real Day-91 regression in the Context tab's economic composite box and a Seasonal Regime text/badge contradiction; built a new `macro_alignment` connection so the Sectors tab states whether the macro backdrop supports the rotation it's showing, plus a Market-Phase↔Macro-Regime reconciliation on the Context tab itself (Day 93)
- **v4.51: Sector Rotation Error-Handling + README Audit** ✅ Fixed a silent-failure bug on the Sectors tab (visible error banner + Retry instead of an endless spinner); ran the project's first full README Coherence Audit, fixing ~50 findings including fictional API endpoints and undocumented real ones (Day 94)
- **v4.52: Provider Reliability Overhaul + Path B Forward-Test Experiment** ✅ Fixed a systemic bug where every data provider's circuit breaker miscounted a ticker having no data as the provider itself being unhealthy (all 6 providers). Discovered the live momentum engine's R:R check had never matched the real backtested entry logic (a live/backtest divergence since Day 81) — fixed by launching **Path B**, a parallel forward-test experiment using the actual validated support/resistance-based R:R gate, visible in its own Forward Test tab card, tracked completely independently of the original ("Path A") system's count (Day 95-96)
- **v4.53: HUB-65 Curated-Universe Mean-Reversion Track** ✅ Recognized a user-proposed "buy the dip" idea as the project's own existing, unchanged mean-reversion engine applied to a new, curated 65-ticker watchlist rather than a new strategy. Backtested it first (PF 1.2574, Sharpe 1.5278 — explicitly caveated as selection-biased and NOT comparable to the survivorship-free baseline), then launched a real parallel forward-test track (own independent 100-trade bar, zero effect on the existing broad MR track's count), visible as a distinctly-badged card in the Forward Test tab plus a new curated watchlist option on the Scan tab (Day 98)
- **v4.54: Partial-Bar Ledger Contamination Fix** ✅ A targeted review of the paper-trading ledger/exit-replay path (chosen specifically because nothing looked broken) found a real bug: a mid-session manual run could write an intraday, not-yet-final price into the ledger as that day's closing price, permanently. Fixed by checking bar completeness against the actual market close, not just the current date; 20 already-affected historical trades repaired via a dry-run-then-apply script (Day 99)
- **v4.55: Sub-Industry Watch** ✅ Built natively into the Sectors tab after seeing a sibling project's own separate version of the same idea — 21 sub-industry theme-cluster proxy ETFs (Semis, Memory/Storage, Nuclear/Uranium, Gold Miners, Biotech, and 16 more), one level below the 11 broad GICS sectors, reusing STA's own RS-ratio formula via a newly-extracted shared helper rather than a second implementation. Found and fixed a real bug mid-build: a per-request provider-fallback rate limit could silently mix timezone conventions across tickers, zeroing out the date-alignment step (Day 101)
- **v4.56: SRPS Investigation + Sector Pullback Screener** ✅ A fully-specified 5th-forward-test-track proposal (buy strong stocks in recovering sectors pulling back to their 21-EMA) was run through its own two-gate validation process before any live build: Gate 0 (signal frequency) passed; Gate 1 (a new day-by-day portfolio backtest, 400-ticker survivorship-free universe, 2020-2025) failed its own bar (34.1% win rate vs. required 45%, PF 1.177 vs. required 1.2). Per the design's own rule, not built as an automated track — pivoted the same rule logic into a discretionary Sectors-tab screener instead, informational only with a permanent disclaimer. Also adopted the Trading Intelligence Hub's escalating three-pass code review as new Golden Rule 41, and fixed a real Forward Test tab display bug (closed trades silently capped at 20 with no indication for the two higher-volume tracks) (Day 103)
- **v4.57: Sub-Sector Pullback Screener + Sectors-Tab Staleness Fix** ✅ Extended the Sector Pullback Screener from the 11 broad GICS sectors to the 21 Sub-Industry Watch clusters at the user's explicit request, sharing its rule logic with the sector-level screener via two newly-extracted helpers rather than a second implementation. Separately, fixed a real user-reported bug: "Refresh Session" cleared the backend's cache correctly but never told already-loaded Sectors-tab components to refetch, so the tab kept showing identical numbers with no error — new Golden Rule 43. Cross-checked 3 live screener candidates against the app's own Full Analysis engine (all 3 came back "No Trade") and found a real structural gap: the screener's own R:R target is fixed at 2.5× risk and never checks real chart resistance, unlike the app's own validated Risk/Reward check (Day 105)
- **v4.58: Scan Tab Verdict Column + Self-Description Correction** ✅ Fixed a real UI ambiguity: the Scan tab's breakout badge showed the same "—" dash for three different situations (beyond the 20-row check cap, requested but no result came back, and a genuine checked-and-neutral state) — each now gets its own honest label instead of one collapsed glyph (new Golden Rule 44). Built a new on-demand "STA Verdict" column, showing the real BUY/HOLD/AVOID verdict (reusing the existing decision pipeline, not a new one) only for rows already flagged Retest Entry or Building Base. Also corrected an inaccurate self-description carried since Day 1 — the app was described as "a Minervini system," but a full code audit confirmed it's a multi-engine workbench (Minervini/O'Neil trend-continuation alongside Connors mean-reversion, RRG sector rotation, Graham/Buffett/Lynch/Damodaran value investing, and Van Tharp risk sizing); updated the app's header tagline and this README's opening description accordingly (Day 106). **Day 107 follow-up (no version bump, research/backtest-only)**: built a plain-language "STA vs. 100 Years of Trading Principles" comparison (published as a Claude Artifact), code-audited against 3 independently-researched, cross-checked sources — found STA matches 7 of 9 classic trading principles, partially matches 1 (momentum lacks an absolute-return filter), and misses 1 (volume confirmation). A same-day backtest-only research spike tested both gaps directly: neither showed a credible edge (the volume-confirmation design tested was too strict to evaluate; the momentum fix tested clean but barely changed anything) — both stay parked, now with real data behind the "not yet." Zero live app code touched.
- **v4.60: MR Scanner + Volume Confirmation/Direction Shipped, Two Forward-Test Milestones** ✅ Wired an already-built, never-connected `/api/mr/scan` endpoint to a new "🔄 MR Signals" button on the Scan tab (existed since Day 81). Shipped a new Volume Confirmation + Direction read on the Trade Setup card in two Opus-planned phases: a magnitude read (today's volume vs. its 50-day average) and a directional lean (price change + close-location-in-range + OBV trend combined into an honest "leans buying/selling" or "mixed signals" read) — new `meta.candle` API field. A full technical audit graded Support & Resistance, MTF Confluence, and Pattern Detection's price target below industry standard against named methodology (S&R's "nearest support" pivot method was confirmed to actually select the most *extreme* level in range, not the nearest one); remediation plans written, not yet implemented. Two of the four live forward-test tracks crossed their 100-trade confirmation bar this session with opposite results under a cluster stress-test: mean-reversion (broad) genuinely confirmed (PF 3.0021, holds at PF 2.24 excluding its largest cluster); Momentum Path B clears the numeric bar (PF 1.2293) but fails the same test badly (66.7% of its sample entered in one 4-day window; PF 0.72 excluding it) — not treated as confirmed (Day 111).
- **v4.61: Path B Retired, S&R "Nearest Level" Fix, Measured-Move Pattern Targets** ✅ **Momentum Path B retired** — the real support/resistance-gate experiment reached 150 trades with no live edge (the only lift came from one 4-day regime cluster); it stops generating signals, its open positions wind down naturally, and its row stays as a historical record. **Support & Resistance fix (Golden Rule 53):** the pivot method's "nearest support/resistance" actually selected the most *extreme* levels in the lookback window, not the nearest — now fixed to genuinely pick the nearest levels, which also fixed a silently-broken confluence badge (~10% of levels) and restored per-level touch counts on the pivot path. A paired backtest showed the momentum config's profit factor was partly propped up by this bug (it inflated reward targets): corrected, Config C comes back at PF 0.53, and the old "PF 1.40" is formally retired. The fix ships anyway — it's a correctness win for the human-facing Analyze page, and the momentum config isn't a live track. **Pattern price targets:** Cup & Handle and Flat Base now project the actual measured move (cup depth / base height from the breakout pivot, O'Neil's rule) instead of a flat 20%/12%. Net: mean-reversion (broad) is now the only confirmed edge, and the momentum chapter is effectively closing (Day 112).
- **v4.62: Paper-Trading Discontinued; Volume/Momentum/MTF/VCP Informational Reads (consolidated, Days 113-118)** ✅ **Day 113: the entire automated paper-trading program was discontinued** at the user's explicit direction — STA is now a pure analysis/recommendation tool, the user places and manages all real trades themselves; no IBKR execution path, no new signals on any track, existing positions wound down naturally. **Day 116:** fixed a real OBV trend-classification bug (biased toward "rising" for negative cumulative OBV) and a separate, previously-unlogged bug where relative volume was computed from the still-forming intraday bar (silently understating volume conviction most of every trading day) — both fixed, plus a new same-day "effort vs. result" volume read. **Day 117:** Antonacci's dual-momentum "absolute momentum" check — previously invisible anywhere in the app — is now a visible, informational read on both the Simple Checklist and Full Analysis view, sourced from the project's own real backtest constant rather than an invented number; new Golden Rule 57 after catching that the obvious implementation would have silently added a 10th criterion to the 9-criterion checklist. **Day 118: completed the S&R fix chain (Golden Rule 53)** — MTF Confluence's confidence score, previously a hardcoded 1.0/0.6 flag nobody actually read, is now a real graduated Strong/Moderate/Weak score that no longer counts synthetic ATH/ATL levels against itself; the VCP pattern's price target, previously a flat and disclosed-as-fake +15%, is now the real nearest resistance level (or a measured contraction depth when none exists). Every change this stretch is purely informational — nothing here gates, ranks, or scores a trade decision.
- **v4.63: Analyze Page Redesign Steps 3–6 (Day 123)** ✅ The Full Analysis page is being rebuilt card by card, each answering one question in plain English with the real data behind it: **Regime Read** (market backdrop, information only), **Technical Read** (4 key trend checks plus timing and volume answers), **Mean-Reversion Read** (the tested RSI(2) dip-buying rules only; tells you whether the tested next-open entry has already passed), a hardened **Trade Setup** (no invented stops when data is missing), and **Fundamentals** (three red-flag checks, a P/E guide that is never a flag, the next earnings date, and which provider supplied each number). Removed at the user's direction: the Holding Period selector, the Assessment Breakdown and the BUY/HOLD/AVOID verdict on every screen. **Mean reversion's headline number was corrected:** the forward test's PF 2.00 had been priced at the entry day's close; re-run at the next open (what a person can actually do) it is **PF 1.50, 63.5% wins, +0.70% per trade** across 241 trades (the curated HUB-65 list: PF 1.07, about break-even). Also fixed real data-unit bugs: yfinance debt/equity arrived in percent, returns on equity of 100%+ displayed as "1.5%", and the earnings countdown was off by one day.
- **v4.65: Analyze cleanup — less to read (Day 125)** ✅ Trade Setup now ends with the nearest **Resistance** and **Support** zones ("near it on N days", ★ when the weekly chart agrees), and never shows an invented level as real. The Breakout card uses widely agreed trader rules, **not backtested**: a close above the 60-day high, volume 1.5× normal on the breakout day, and no more than 5% above. It uses completed days only and has 7 states. Removed: the Price Structure and Pattern Detection cards, the P/E guide, the MTF badge and weekly dropdown, and the mean-reversion track-record box (still on the Forward Test tab). Next: a simple support/resistance engine (daily and weekly swing highs/lows) to replace the ~1,600-line one, switched only after you review old vs new on ~30 stocks.
- **v4.66: Data trust and facts-only cards (Day 126)** ✅ The Data Sources tab's indicator table now matches the code (tested). A stock-split mechanism fixes history the data providers leave unadjusted (SOXL.NE 3-for-1) from a hand-checked table, and the tab flags any uncovered split-sized jump. The Technical Read and volume cards list plain facts instead of Strong/Weak or Yes/Mixed/No labels, and the price ruler marks the 21, 50 and 200-day averages at their real prices. The Validate Data tab was removed and Forward Test hidden. The simple support/resistance engine is live.
- **v4.67: Audit follow-through (Day 127)** ✅ A scripted Statement Audit now recomputes every number and sentence on the Analyze page for the 117-stock watchlist (177 problems down to about 2), with one command (`run_all_checks.sh`) and a nightly run. The zone price is inside now counts as the nearest support, and **when price is already inside the support zone the Buy is the last completed close** (it used to be the zone top, above the market). Data Source Audit Round 2 is planned (the page audit cannot catch a wrong provider price) and a "why stocks move" research prompt is drafted.
- **v4.69: Alpaca is the first US price source (Day 129)** ✅ Price history for US stocks now comes from Alpaca first (free plan, 200 calls a minute), then Twelve Data, then Yahoo, then Tradier; Canadian stocks stay on Yahoo. On 79 US stocks, every close was within 0.5% of Yahoo. Leveraged funds are never served by the backup source (Tradier), and the Data Sources tab says when Tradier served a price. Also fixed: Twelve Data's "I don't have that symbol" answer no longer counts as the provider being broken, its key no longer reaches the log, and a price history holding today's unfinished bar expires at 16:30 ET. A new engineer checklist (`docs/claude/stable/ENGINEER.md`) is read at every session start.
- **v4.68: Data source audit started (Day 128)** ✅ The first audit of the price data itself (not just the maths on it) ran on all 117 watchlist stocks: clean for US stocks, Canadian stocks and CDRs, with a short list of real problems (FINN.NE, XDRV.TO, SOXL.NE) left to fix. Tradier's "HTTP 400" now means the right thing (over the limit, unknown ticker, or a bad request are told apart, so a few unknown tickers no longer switch Tradier off). A price row with no prices (15 stocks on Nov 18) is now dropped before it reaches any card, the Data Sources tab and the audit mark it as a failure, `/api/stock` never answers a fake price of 0, and the page checker fails when a price answer is unreadable.
- **v4.70: Two verdict-engine bugs fixed (Day 131)** ✅ A missing RSI used to count as 50 and could pass the Strong test (and a real RSI of 0 also became 50); now a missing RSI cannot make a stock Strong, and the page says "RSI unavailable". A missing S&P 500 reading still blocks BUY but is described honestly ("trend unavailable, treated cautiously") instead of as "below its 200-day". Both copies of the verdict rules (the app and the backtest) were changed together and a 172,800-case comparison shows they still agree and nothing else moved. The old note that the mean-reversion route bypasses the data chain was wrong; it already uses it.
- **v4.64: Analyze Page Redesign complete (Day 124)** ✅ The market band is now a facts-only **Market backdrop** card at the top of the page: S&P 500 and Nasdaq-100 long-term (200-day) and short-term (50-day) trend, the biggest one-day drop in the last 10 sessions, and VIX. No Favorable/Unfavorable label; you decide. Full Analysis is the default view; the Simple view says "No Trade" instead of "PASS"; ETFs say "Exchange-traded fund (ETF)". One VIX wording on every screen. The Forward Test tab shows mean reversion's next-open figures (PF 1.50). The header price says which day it is from ("Nov 11 close"). A rewritten page checker (8 checks, unit-tested) verifies the page against the data it received.

### Philosophy (Day 27 + Day 44 Update)

Original roadmap focused on improving **win rate** through better signals.
After backtesting, we learned:
- Entry signals = ~10% of results
- Position sizing = ~90% of results
- **Score-to-return correlation = 0.011** (essentially ZERO)

**Day 44 Response:** Replaced 75-point numerical scoring with categorical assessments (Strong/Decent/Weak). The system works as a FILTER, not a RANKER — categorical assessments honestly represent this reality.

Current focus:
- **Better R:R** through dual entry strategy
- **Categorical filtering** over numerical ranking
- **System measurement** through forward testing and SQN tracking

### Current Priorities (Day 92-112 — forward-testing accumulation is the sole priority)

A full-system audit (Day 78) found the backtested edge was likely overstated — survivorship bias in the test universe and a reused walk-forward window. The resulting remediation plan is **fully complete (all 5 phases)**, and an automated paper-trading engine (Day 81) now runs daily, unattended, taking every qualifying signal with zero human filtering — this is the real test for both systems now, and it's been running since Day 81.

**Where the two trading systems stand (Day 112):** **mean-reversion (broad) is the sole confirmed edge** — 194 live paper trades, PF 2.56, 77% win rate, held steady across a week and survives every cluster stress-test since Day 93. *(Day 123 correction: those figures were priced at the entry day's close. All 241 final trades re-run at the next open: PF 1.50, 63.5% wins.)* **Momentum has failed every honest test:** the parallel "Path B" experiment (real support/resistance-based entry gate) reached 150 trades with no edge and was **retired** on Day 112; Path A (the frozen original) sits at PF 1.11 and drifting after 74 trades; and a corrected-support/resistance backtest of the momentum config came back at PF 0.53 (the old "PF 1.40" was partly an artifact of a level-selection bug that inflated reward targets — fixed Day 112). Path A is being left to finish its 100-trade bar, then the momentum chapter formally closes. The next real work is routing the confirmed MR (broad) track to real IBKR paper-trading execution.

**Day 87: the Breakout Enhancement Plan, N4 Market Phase Synthesis, and Price Structure Card Phase 2 all shipped**, clearing the last of the backlog that could reasonably be closed out — see v4.45 above. Two remaining backlog items (Value Tab Phase 2, N3 gap-fill detection) were scoped and explicitly deferred rather than built: both need their own design/infrastructure work first, not just implementation (see Known Issues). **A complete feature freeze is now in effect** — bug fixes and paper-trading monitoring only, until live trades confirm the momentum/MR edges.

**Day 88-89: two scoped exceptions to the freeze** — the paper-trading ledger surfaced in the Forward Test tab with a manual "Force Run Now" trigger (Day 88), and the MR arm's live signal universe widened from a static 54-ticker list to a dynamic ~150-ticker TradingView scan for faster sample accumulation (Day 89). Both agreed narrowly because they directly aid observing/operating the paper-trading gate itself.

**Day 91: a hub-side audit's top-4 findings fixed** — a scan-tab mislabel, false claims on the Sectors tab, a real date-alignment bug in the Context tab's CPI card, and a paper-trading exit-rule integrity fix (daily replay now anchors to stored entry values instead of recomputing fresh).

**Day 92: found and fixed a real paper-trading bug, then the user raised the bar.** A signal's `signal_date` could be stamped from the wall clock instead of the trading day it actually came from — a weekend/off-hours run permanently stranded 8 of momentum's 11 pending signals with no visible error. Fixed and repaired; momentum jumped from 3 to 10 open positions in one run. Per-ticker entry/exit detail was also added to the Forward Test tab's panel. **The user then explicitly raised the confirmation bar from 50 to 100 trades per system and named forward-testing accumulation the sole priority** — everything below is parked until it clears.

**Day 95-96: a data-reliability overhaul, and a real discovery about the momentum engine itself.** Every one of the 6 data providers' circuit breakers was miscounting a ticker simply having no data as evidence the whole provider was unhealthy — a couple of unlucky misses could take a perfectly healthy provider out of rotation for everyone else mid-scan; fixed across all 6. Separately, investigating why so few momentum candidates were qualifying led to a genuine finding: the live engine's R:R check had never been the same logic actually validated in the historical backtest (that real gate uses support/resistance levels, not the flat-target/ATR-clamp proxy the live engine substituted since Day 81). Rather than changing the frozen system (which would reset its count), a **parallel "Path B" experiment** now runs the real, historically-validated gate side-by-side — same daily candidates, its own independent 100-trade bar, visible as its own card in the Forward Test tab. Path A's original count and logic are completely untouched.

**Day 97: research/planning only — a possible future IBKR real-paper-trading execution channel.** Investigated connecting to Interactive Brokers directly to execute Path B's signals as real bracket orders against IBKR's own paper-trading account (materially more realistic fills than the internal simulator). Verified a cited Canadian regulatory restriction (CIRO Dealer Member Rule 3200, which governs automated order execution for retail brokerage clients) directly against the regulator's own published guidance — it governs real orders to a real marketplace, and doesn't appear to restrict a pure paper/simulated account. Produced a full phased implementation plan (`docs/claude/design/IBKR_PAPER_EXECUTION_PLAN.md`), but the user explicitly parked it pending their own further research before any code is written — no implementation has started.

**Day 98: a fourth parallel forward-test track — HUB-65 curated-universe mean-reversion.** The user brought an external AI tool's "buy the 5% dip, sell on recovery" idea, sourced from a sibling project's own curated 65-ticker watchlist (semis, uranium/nuclear, fintech, China-EV, thematic ETFs). Recognized it as exactly the project's own already-validated mean-reversion engine, just pointed at a different, curated universe — not a new strategy. Backtested first (1,940 trades, PF 1.2574, Sharpe 1.5278 — explicitly flagged as selection-biased, since this is a 2026 watchlist picked because the names already look strong, not a fair comparison to the unbiased PF 1.16 baseline), then launched a real forward-test track under its own ledger tag, own independent 100-trade bar, zero effect on the existing broad MR track. Visible in both the Forward Test tab (a distinctly teal-badged "Curated-65 Universe" card, different color from Path B's amber "Experimental" badge on purpose — different universe, not a different gate) and a new "HUB-65 Watchlist" preset on the Scan tab.

**Day 125: Analyze cleanup.** Card by card, the user asked whether each one helps or just adds words. Kept and simplified: Trade Setup (now ends with the nearest Resistance/Support), Fundamentals (without the P/E guide; one P/E scale is wrong across sectors) and Breakout (rebuilt on common trader rules, labelled "not tested"). Removed: Price Structure, Pattern Detection, the MR track-record box and the MTF extras. An in-app chart was considered and decided against, since the user reads charts in TradingView. A simpler support/resistance engine is planned and reviewed, and a Reddit check agreed with it. v4.64→v4.65.

**Day 129: data source audit, continued.** The after-close audit re-run (fresh), a rule that keeps leveraged funds away from Tradier (not dividend-adjusted, split errors on NVDL and QPUX), and Alpaca added as the first US source after a real-data check against Yahoo and Twelve Data. The Opus review of the Alpaca plan found that Twelve Data answered "404" for symbols it lacks and the code counted that as a failure, and that its key was being written to the local log; both fixed. A new engineer persona was written, with a table of everything missed so far.

**Day 131: engine bugs.** Planned, Opus-reviewed and fixed the two Medium verdict-engine bugs (missing RSI treated as 50; missing S&P 500 described as bearish), in both the app and backtest copies, with a larger comparison grid and a check that the new tests fail when the fix is switched off. Corrected a stale claim that the mean-reversion route skips the provider chain. Found one existing smoke-audit row (DRAL, short history) that is not yet fixed.

**Day 128: data source audit, started.** The user's worry was that wrong data makes every calculation wrong even when the maths is right. The first audit of all 117 stocks found a few real data problems and, through the page checker, a bigger one: Yahoo had given 15 stocks a newest price row with no prices, the app saved it, and the page showed an invalid price. The fix drops such rows when data is served, keeps the saved copy raw so audits can still see the fault, and makes the audit and Data Sources tab fail it. Tradier's error codes were also read from its documentation and tested: one code (400) means three different things. Two new rules: read what an error code really means, and audit the copy of the data the app actually uses. About 40% of the audit is done; the after-close re-run, the broker (IBKR) price comparison and the Data Sources tab audit come next.

**Day 126: data trust and facts-only cards.** The user's rule: "I make the decision, you help with data." The Technical Read and volume cards stopped giving verdict words and show the numbers, with the common rules of thumb labelled as untested. SOXL.NE's split exposed that providers can leave history unadjusted, so a verified split table plus one adjuster now sits at the single exit of the data layer, and an audit of the indicator table found it described formulas the code did not use (fixed and tested). A hook now forces the three review passes on every code change. v4.65→v4.66.

**Day 124: Analyze Page Redesign complete.** Step 7 replaced the market verdict with a facts-only Market backdrop card (S&P 500 and Nasdaq-100 trend, biggest recent drop, VIX), made Full Analysis the default and changed "PASS" to "No Trade". Step 8 rewrote the page checker (8 checks, each proven to fail when its change is reverted; 40/40 on five stocks), merged the copied VIX sizing tables and removed unused code. A user question about AVGO (+24% in a week while STA said "Weak") was a bounce-vs-trend question, not a contradiction, and it showed the header price needed its date. v4.63→v4.64.

**Day 123: Analyze Page Redesign Steps 3–6 built; mean reversion's headline number corrected.** Four new cards (Regime, Technical, Mean-Reversion, Fundamentals) plus a hardened Trade Setup, each with distinct loading, couldn't-load and data states and no invented fallback numbers. While wiring the Mean-Reversion card's "buy at the next open" plan, a review found the forward test had scored every trade at the entry day's close. Re-run at the next open with the prediction written down first, broad mean reversion is PF 1.50 (not 2.00) and the curated HUB-65 list is PF 1.07. Still positive, but half the per-trade edge. The user removed the Holding Period selector, Assessment Breakdown and BUY/HOLD/AVOID from every screen; the engine and its 86,400-combination parity test are untouched. v4.62→v4.63.

**Day 110: forward-test check-in found a real clustering pattern, and the Regime redesign decision got reversed under direct pushback.** Built and published an interactive mockup of the Day 109 Analyze Page Redesign (`docs/claude/design/mockups/analyze_page_redesign_mockup.html`) so the design could actually be seen before any build decision. Pulled live forward-test numbers and ran a critical clustering check across all four tracks (the same discipline that already caught a bad pattern in the broad MR track back on Day 93) — found real single-day entry concentration in every track, most notably the curated HUB-65 track: 48.5% of its entire closed sample (16 of 33 trades) entered on one semiconductor-heavy day, and that cohort actually *underperformed* (43.8% win rate, roughly flat) while the rest of the sample ran far ahead (70.6% win rate) — the opposite direction from the usual "one lucky cluster inflates the number" pattern. Separately, the user directly challenged the Day 109 decision to keep Market Regime a hard gate on the Analyze page ("I will deal with regime and sector, why do you worry to put it in as a hard gate") — re-examined rather than defended, and reversed: Regime becomes informational like everything else on the page, kept expanded by default (not enforced) since it's portfolio-wide rather than single-stock. The live automated tracks' actual entry gate is untouched either way. New Golden Rule added after a real near-miss: a reply claimed a decision-doc edit had been made when the tool call hadn't actually happened yet — caught and fixed before this session closed, not after. No application code touched, no version bump.

**Day 111: two forward-test milestones with opposite outcomes, a deep technical audit, and two real features shipped — the longest session in the project's history.** A full technical audit graded five Analyze-page cards against named, real trading methodology: Price Structure and Breakout Status both scored well (9/10, matching published Dow Theory / institutional breakout-confirmation standards); Pattern Detection's pattern *recognition* also scored well (8/10, matches Minervini/O'Neil's published criteria) but its price *target* scored poorly (1.5/10 — a flat percentage, never checked against real resistance); MTF Confluence and Support & Resistance both scored below standard (3/10 and 2/10 — S&R's "nearest support" pivot method was confirmed via direct code read to actually select the most *extreme* level in range, not the nearest one). Remediation plans were written for all three, none implemented yet. A companion data-provenance map found the app actually runs on four separate data systems, not one pipeline, and fixed one real inconsistency (`/api/mr/scan` was bypassing the shared multi-provider orchestrator its sibling endpoint already used). Two real features shipped and were verified live: the MR Scanner button (wiring up an endpoint that had existed, unused, since Day 81) and a two-phase Volume Confirmation + Direction read on the Trade Setup card (see v4.60 above). Separately, two of the four live forward-test tracks crossed their 100-trade confirmation bar — mean-reversion (broad) genuinely confirmed under the same cluster stress-test that already caught real problems on Day 93/110 (138 closed, PF 3.0021, holds at PF 2.24 excluding its largest cluster — the first track in the project's history to clear this bar for real); Momentum Path B clears the same numeric bar (117 closed, PF 1.2293) but fails the identical stress-test — 66.7% of its entire sample entered in a single 4-day window (Aug 3-7), and excluding just those days flips the track to PF 0.72, net losing. Confirmed this is a new *regime/timing* correlation pattern, not the already-known sector-correlation gap. **Not treated as confirmed.** Before writing any code for the S&R fix, checked which live code actually calls the buggy function and found Momentum Path B's live entry gate imports it directly — fixing it in place would reset Path B's trade count under this project's own no-retuning-a-frozen-gate rule. That decision (fix in place and accept the reset / build a parallel corrected path / scope the fix to display only) is the single most important open item heading into the next session — Path B's own stress-test failure this session makes "accept the reset" look materially less costly than it did before, but no decision has been made yet.

**Day 109: Analyze Page Redesign — design phase complete, no code changed.** Investigated whether the Analyze page's decision architecture (which signals gate a trade vs. inform a human) should change, given 9 months of real usage. Worked through it as an item-by-item back-and-forth rather than one proposed plan — each of 17 components (Technical structure, Market Regime, Fundamentals, Risk:Reward, position sizing, holding period, and more) got its own research pass and discussion before being locked. Net direction: Technical structure and Market Regime stay mechanical (Regime actually gains a new, more-visible gate, not less); Fundamentals becomes an evidence-based binary red-flag screen instead of a scored verdict input; Risk:Reward and position sizing become fully informational. A dedicated deep-validation pass caught 4 real corrections in the initial reasoning (an already-closed Known Issue nearly got re-opened; a claimed UX fix turned out to be dead code; a mechanism change would have silently dropped ADX from the redesigned read) and found a real, previously-undiscovered bug along the way: the Momentum entry panel's position-size label has shown a hardcoded "half" with zero computation behind it since Day 39. Full decision record: `docs/claude/design/ANALYZE_PAGE_REDESIGN_DECISIONS.md`. **Not implemented** — the 4 live forward-test tracks and their backend logic are explicitly untouched and confirmed to stay that way; this is design-only, build deferred until requested.

1. **Decide the S&R fix scope** — `_pivot_sr()`'s confirmed extreme-vs-nearest bug sits directly underneath Momentum Path B's live entry gate; fixing it in place resets Path B's trade count. Three options on the table (fix in place / build a parallel corrected path / scope to display-only), not yet decided (Day 111).
2. **Let paper trading accumulate — SOLE FOCUS**, now across four tracks (Path A, Path B, broad MR, HUB-65 MR). As of Day 111: mean-reversion (broad) is genuinely **confirmed** (138 closed, PF 3.0021, holds under a cluster stress-test); Momentum Path B crosses the numeric bar but fails that same stress-test (117 closed, PF 1.2293 headline, PF 0.72 excluding one 4-day cluster) — not treated as confirmed. Check progress in the Forward Test tab's status panel, or via `daily_job.py --report`.
3. *(parked)* **Fundamentals mitigation decision** — a measured 40% disagreement between live and backtested fundamentals data sources is still pending a choice (align live-to-SimFin or backtest-to-TTM).
4. *(parked)* **Confirm SimFin key rotation** — small housekeeping item.
5. *(parked)* **N3 gap-fill detection** — needs its own design session first (no spec exists yet).
6. *(parked)* **Value Tab Phase 2** — needs its own batch-prefetch infrastructure design session first (AlphaVantage free-tier budget constraints).
7. *(parked)* **Volume confirmation missing from the decision engine** — ~~neither the Full Analysis verdict nor the Simple Checklist check whether a price move is backed by rising volume~~ **DONE (Day 111)** — shipped as an Info-only Volume Confirmation + Direction read on the Trade Setup card, not a gate (see v4.60 above).
8. *(parked, idea only)* **Scheduled/proactive breakout-alert watcher** — the breakout engine already works on demand against any ticker list (`/breakout-watch`, Scan tab badges); nothing today runs on a schedule or notifies unprompted. Flagged Day 100, needs its own design session before any build.
9. *(parked)* `/ibkr-scan` skill. ~~Price Structure Phase 3 (visual chart)~~ closed Day 125: the card was removed and an in-app chart was decided against.
10. **Dual/absolute momentum filter** — ~~parked, low priority~~ **surfaced as information, Day 117.** Antonacci's dual-momentum research (found Day 107) says a stock should also beat a risk-free/cash return in absolute terms, not just beat the market relatively. The *gate* decision stays closed exactly as Day 111 left it — Config G backtested clean but only excluded 1 of 75 trades, correct but pointless — but the read itself is now shown to the user: both the Simple Checklist's Momentum card and the Full Analysis RS card show the stock's own trailing 1-year return against a 5% cash proxy, informational only, never gating. Zero backend changes; reuses a number both views already computed. See `docs/claude/design/ABSOLUTE_MOMENTUM_READ_PLAN_DAY117.md`.
11. *(DONE — Days 121–124; Steps 7–8 finished Day 124)* **Analyze Page Redesign** — decision record at `docs/claude/design/ANALYZE_PAGE_REDESIGN_DECISIONS.md`. Built: Market backdrop, Technical, Mean-Reversion and Fundamentals cards, hardened Trade Setup; Full Analysis is the default; Holding Period, Assessment Breakdown and BUY/HOLD/AVOID removed. Day 125 cleanup trimmed it further (see v4.65).
14. ~~Simple support/resistance engine (Day 125 plan)~~ **DONE (Day 126, live)** — daily and weekly swing highs/lows, zones no wider than a normal day's move, nearest support/resistance only, no invented levels. Not backtested (a convention, like the breakout rules). Built Day 126 behind a switch (old engine still live); the old-vs-new review on 30 stocks is done and the user decides the switch. (The Simple Checklist that graded these levels was removed Day 126.)
12. *(parked)* **Day 108 full-audit findings needing a decision or bigger scope** — VIX-based position sizing was never wired into the live automated engine (verified this doesn't affect any current live-track statistic, so not urgent); a couple of UI wording questions on the Value tab. Full detail in the project's internal audit log.
13. ~~*(parked, Day 111)*~~ **MTF Confluence's arbitrary confidence multiplier, and Pattern Detection's flat-percentage price target** — **DONE (Day 118).** Both graded below industry standard in a Day 111 technical audit (3/10 and 1.5/10); Cup & Handle/Flat Base fixed Day 112. MTF Confluence's `strength` is now a real graduated score (Strong/Moderate/Weak) that excludes synthetic ATH/ATL-projected levels from the confluence set; VCP's target is now real nearest-resistance (falling back to measured contraction depth) instead of a flat +15%. See `docs/claude/design/MTF_VCP_FIX_PLAN_DAY115.md`.

**Day 105: Sub-Sector Pullback Screener, a real Sectors-tab staleness fix, and a live cross-check that found a structural gap in SRPS's own R:R math.** At the user's explicit request, the Day 103 discretionary Pullback Screener was extended from the 11 broad GICS sectors down to the 21 Sub-Industry Watch clusters — sharing its rule logic with the sector-level version via two newly-extracted helpers rather than a second implementation, and correctly screening the two "proxy-is-the-theme" clusters (Gold Miners, Biotech) directly on their ETFs rather than silently skipping them. A three-pass review caught a real, previously-unnoticed gap in the *sector-level* screener along the way (a computed `sectorsCappedFrom` field the frontend never displayed) and a real fan-out risk in the new endpoint (Semis alone has 16 curated candidate tickers, above the sector version's own established safety cap) — both fixed before shipping. Separately, a user bug report ("looks like this is stale... not failing loud") led to a real fix: "Refresh Session" cleared the backend's cache correctly but never told already-loaded Sectors-tab components to refetch, so the tab silently kept showing identical numbers — new Golden Rule 43, plus a new scoped in-tab refresh button. Finally, cross-checking 3 live screener candidates (CGNX, GEV, RIVN) against the app's own Full Analysis engine found all 3 came back "No Trade," and surfaced a real structural finding: the screener's own target price is fixed at entry+2.5×risk and never checks real chart resistance, unlike STA's own validated Risk/Reward check (which came back at 0.48:1 and 0.27:1 for the same two names) — logged as a known limitation, not fixed, since the screener is explicitly informational and this is exactly the "apply your own judgment" its disclaimer already asks for. Freeze-independent throughout — none of the 4 live forward-test tracks were touched.

**Day 103: SRPS investigated end-to-end as a potential 5th forward-test track — failed its own backtest, pivoted to a discretionary screener.** A fully-specified design (buy strong stocks in recovering sectors as they pull back to their 21-EMA) was run through its own two pre-registered gates before any live build: Gate 0 (signal frequency, a new historical sector-quadrant replay tool) passed comfortably; Gate 1 (a new day-by-day portfolio backtest — 400 tickers, survivorship-free, 2020-2025, with a real max-6-concurrent-position cap, the first backtest in this project built that way) failed cleanly (34.1% win rate vs. required 45%, PF 1.177 vs. required 1.2). Three real bugs were found and fixed along the way — a rule-interaction whipsaw (an entry condition that could trigger its own exit condition almost immediately), a universe-construction step that silently excluded real historical bankruptcies before a survivorship-free test could count them, and a near-zero stop-distance bug that produced a nonsense 331,408 R-multiple on one trade. Per the design's own rule, SRPS does not get built as a live automated track — the same mechanical logic was repurposed instead into a discretionary Sectors-tab screener (candidates only, permanent disclaimer, user applies own judgment). Also adopted the Trading Intelligence Hub's escalating three-pass code review as new Golden Rule 41, and fixed a real, user-reported Forward Test tab bug (the closed-trades table silently capped at 20 rows for the two higher-volume tracks with no indication anything was hidden). Freeze-independent throughout — none of the 4 live forward-test tracks were touched.

**Day 101: "Sub-Industry Watch," built natively after seeing a sibling project's own version.** The Trading Intelligence Hub (a sibling project) had built its own separate sector/theme advisory panel, one level below STA's 11 broad sectors — 21 sub-industry proxy ETFs (Semis, Memory/Storage, Nuclear/Uranium, Gold Miners, Biotech, and more) that can show a genuinely sector-specific move STA's broad-sector view is too coarse to catch. Rather than depending on the Hub's copy, built it natively: STA already had its own Tradier credentials, and reusing STA's own RS-ratio formula (via a newly-extracted shared helper) avoids a normalization mismatch the Hub's version has to caveat for overlapping tickers. Found and fixed a real bug mid-build — a per-request provider rate-limit fallback could silently mix timezone conventions across tickers, zeroing out the date-alignment step — new Golden Rule 40. Also adopted a hub-side test-coverage handoff for the existing `/api/sectors/rotation` endpoint, independently re-verified before adoption rather than trusted on the Hub's claim alone. Pure Sectors-tab display work, same freeze-independent category as Day 93 — no automated-engine or frozen-threshold changes.

**Day 100:** Monitoring and documentation session, no app code changed. Verified the Day 99 ledger fix under real live use (a mid-session Force Run correctly deferred to the prior day's close, not the still-forming bar). Traced and verified in code a real structural finding: neither automated track (momentum or mean-reversion) has any sector-correlation awareness in its entry gate — confirmed against a live example (a same-day semis-sector selloff already queuing several correlated MR signals from the same shock). Not a bug — the automated engine's "zero human filtering" is deliberate — but logged as a known limitation on the effective statistical power of the 100-trade confirmation bar. Also published a new living reference doc explaining how the Simple Checklist and Full Analysis paths actually work, `docs/claude/design/HOW_STOCK_PICKING_WORKS.html`.

**Day 85-86:** Built a "🏛️ Master Framework Watchlist" Scan tab preset — 76 tickers sourced from the user's own curated Notion investment research (AI Supply Chain, CanGem, STRATUM, QUBIT frameworks), scanned with STA's existing technical engine, same pattern as the pre-existing Nirmal watchlist. First live test found the summary table's Volume/Change columns showing N/A; fixed for free by exposing data `/api/sr/<ticker>` already computed (v4.44).

---

## Project Structure

```
swing-trade-analyzer/
├── start.sh                   # Service starter script
├── stop.sh                    # Service stopper script
├── DEVELOPER_ONBOARDING.md    # New-contributor setup guide
├── backend/
│   ├── backend.py             # Flask server (BACKEND_VERSION = source of truth for version)
│   ├── cache_manager.py       # SQLite persistent cache (with source tracking)
│   ├── support_resistance.py  # S&R calculation (Agglomerative + MTF)
│   ├── pattern_detection.py   # VCP, Cup & Handle, Flat Base
│   ├── market_structure_engine.py # HH/HL/LH/LL structure classification (Day 87)
│   ├── market_phase_engine.py # N4 market-wide phase classifier (Day 87)
│   ├── mean_reversion.py      # RSI(2) mean-reversion engine (Day 69-70)
│   ├── scan_queries.py        # Shared TradingView query builder (live Scan tab + paper-trading engine)
│   ├── breakout_routes.py     # Breakout API routes
│   ├── breakout_detection.py  # Simple-rules breakout state (7 states, Day 125)
│   ├── constants.py           # Shared thresholds and configuration
│   ├── cycles_engine.py       # FRED macro cycles (yield curve, FOMC, seasonal)
│   ├── econ_engine.py         # FRED economic indicators (CPI, Fed funds)
│   ├── news_engine.py         # Alpha Vantage news sentiment
│   ├── .env                   # API keys (gitignored)
│   ├── .env.example           # API key template
│   ├── paper_trading/         # Automated paper-trading engine (Day 81+)
│   │   ├── ledger.py          # SQLite ledger (positions, job_runs)
│   │   ├── live_signals.py    # Live momentum + MR signal generation
│   │   └── daily_job.py       # Daily orchestrator (launchd-scheduled)
│   ├── providers/             # v4.14 Multi-Source Data Intelligence, extended Day 83
│   │   ├── __init__.py        # Exports get_data_provider()
│   │   ├── orchestrator.py    # Fallback chains + field merge
│   │   ├── base.py            # Abstract interfaces
│   │   ├── exceptions.py      # Error hierarchy
│   │   ├── field_maps.py      # Field normalization
│   │   ├── rate_limiter.py    # Token-bucket per provider
│   │   ├── circuit_breaker.py # Circuit breaker pattern (shared cross-process via SQLite, Day 83)
│   │   ├── twelvedata_provider.py  # Primary OHLCV
│   │   ├── finnhub_provider.py     # Primary Fundamentals
│   │   ├── alphavantage_provider.py # Growth metrics + News
│   │   ├── yfinance_provider.py    # Universal fallback
│   │   ├── tradier_provider.py     # 3rd-tier OHLCV/Quote fallback (Day 83)
│   │   ├── stooq_provider.py       # Inactive since Day 82 (bot-blocked), kept for status reporting
│   │   └── backtest_adapter.py     # yf.download() replacement
│   ├── backtest/              # v4.16-v4.17 Holistic Backtest System
│   │   ├── backtest_holistic.py       # Main runner (60 tickers, 3 configs)
│   │   ├── backtest_survivorship_free.py # Canonical unbiased-universe backtest (Day 79)
│   │   ├── backtest_technical.py      # Technical exit strategies
│   │   ├── backtest_simplified.py     # Simplified backtest runner
│   │   ├── backtest_adx_rsi_thresholds.py # ADX/RSI threshold validation
│   │   ├── categorical_engine.py      # Python port of categorical assessment
│   │   ├── trade_simulator.py         # Exit models + market regime (shared with live paper-trading via live_mode)
│   │   ├── mr_simulator.py            # MR exit models (shared with live paper-trading)
│   │   ├── metrics.py                 # Statistical metrics (Sharpe, Sortino, T-test)
│   │   └── simfin_loader.py           # SimFin historical fundamentals
│   ├── data/
│   │   ├── cache.db           # SQLite cache database
│   │   ├── provider_state.db  # Cross-process rate-limiter/circuit-breaker state (Day 83)
│   │   └── simfin/            # Cached SimFin historical datasets
│   ├── validation_results/
│   │   └── paper_trading_ledger.db # Paper-trading positions + job run history
│   ├── validation/
│   │   ├── engine.py          # Validation orchestrator
│   │   ├── scrapers.py        # StockAnalysis + Finviz
│   │   ├── comparators.py     # Tolerance checking
│   │   ├── forward_tracker.py # Forward test signal recording
│   │   └── report_generator.py # Validation HTML reports
│   └── venv/
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx            # Main UI — Analyze/Scan/Validate tabs live inline here, not in separate directories
│   │   ├── services/
│   │   │   └── api.js         # API client + health checks
│   │   ├── components/
│   │   │   ├── SectorRotationTab.jsx      # Sectors tab (redesigned Day 93)
│   │   │   ├── ContextTab.jsx             # Context tab
│   │   │   ├── ValueTab.jsx               # Value Investing tab (Day 75)
│   │   │   ├── MarketPhaseBanner.jsx      # N4 Market Phase banner (Day 87)
│   │   │   ├── AutomatedPaperTradingPanel.jsx # Paper-trading status panel (Day 88)
│   │   │   ├── MRSignalCard.jsx           # Mean-reversion signal (Day 70)
│   │   │   ├── KeyLevels.jsx              # Trade Setup floor/ceiling rows (Day 125)
│   │   │   ├── AssessmentTile.jsx         # Shared categorical-assessment tile
│   │   │   ├── CycleCard.jsx              # Context tab card (cycles/econ)
│   │   │   ├── ArticleRow.jsx             # News article row
│   │   │   ├── RegimeBanner.jsx           # Overall macro regime banner
│   │   │   └── ConflictCheck.jsx          # Conflict/alignment banner
│   │   └── utils/
│   │       ├── categoricalAssessment.js  # v4.5 Categorical System
│   │       ├── keyLevels.js              # Nearest floor/ceiling + one-line price state (Day 125)
│   │       ├── alignmentStyles.js        # Shared status→color/icon map (Day 93)
│   │       ├── liquidityThresholds.js    # Unified liquidity threshold constants
│   │       ├── riskRewardCalc.js         # Shared R:R utility
│   │       ├── technicalIndicators.js    # RSI, MACD, ADX calculations
│   │       ├── scoringEngine.js          # Legacy scoring + data quality
│   │       ├── forwardTesting.js         # Manual R-multiple journal (Day 47)
│   │       ├── positionSizing.js         # Van Tharp calculator
│   │       └── rsCalculator.js           # RS calculations
│   └── package.json
│
├── docs/
│   ├── claude/                # Project development-process documentation
│   │   ├── CLAUDE_CONTEXT.md  # Single reference point
│   │   ├── stable/            # Rarely-changing docs (GOLDEN_RULES, ROADMAP, MASTER_AUDIT_FRAMEWORK)
│   │   ├── versioned/         # Day-versioned docs (API_CONTRACTS, KNOWN_ISSUES)
│   │   └── status/            # Daily status files
│   └── research/              # Research documents
│
└── README.md
```

---

## Troubleshooting

### Backend won't start
- Check that you created `backend/.env` (not just `.env.example`)
- Check that your virtual environment is activated: `source venv/bin/activate`
- Run `pip install -r requirements.txt` again if packages are missing

### "Backend Disconnected" in the UI
- Make sure `python backend.py` is running in a terminal
- Check it's on port 5001: `curl http://localhost:5001/api/health`

### Data shows "N/A" or all nulls
- Your API keys may be invalid or rate-limited
- Check `backend/backend.log` for error messages
- Try `curl http://localhost:5001/api/stock/AAPL` to see raw response
- TwelveData free tier: 800 credits/day — each OHLCV fetch uses 1 credit

### Stale prices after earnings / catalyst
- Click **Refresh Session** button (top right) — clears the SQLite cache and resets all frontend state
- Then re-analyze the ticker to fetch fresh live data

### Scan returns no results
- TradingView screener filters are strict by design; try "All US" market instead of "S&P 500"
- The scan requires no API key — it uses the `tradingview-screener` Python package

### Context tab shows no data
- Add `FRED_API_KEY` to `backend/.env` — get one free at fred.stlouisfed.org (instant, no credit card)

---

## Contributing

This is a personal project for learning and trading research. Feel free to fork and adapt for your own use.

---

## Disclaimer

**This software is for educational and research purposes only.**

- Not financial advice
- Past performance doesn't guarantee future results
- Always do your own due diligence
- Use at your own risk

---

## License

MIT License - See LICENSE file for details.

---

## Acknowledgments

- **Mark Minervini** - SEPA methodology, VCP patterns
- **William O'Neil** - CAN SLIM strategy
- **TwelveData** - Primary OHLCV data
- **Finnhub** - Primary fundamentals data
- **Alpha Vantage** - Growth metrics + News Sentiment
- **yfinance** - Universal fallback data
- **Tradier** - Last-resort OHLCV/Quote fallback
- **TradingView** - Screener library
- **FRED (St. Louis Fed)** - Macro economic data

---

*Last Updated: November 16, 2026 (Day 126)*
