"""
Swing Trade Analyzer Backend
Flask API server with Multi-Source Data Intelligence (v4.14)

See BACKEND_VERSION below for the current version — update it on every
version bump (Day 78: fixed drift where /api/health reported '2.23' while
docs said v2.35, per Fable Review Remediation Plan Task 1.3).

Day 6: Fixed numpy type serialization issues
Day 8: Fixed Defeat Beta .data attribute usage
Day 42: Enhanced Defeat Beta error handling with specific error tracking
Day 11: Added TradingView screener integration for batch scanning
Day 13: Added Support & Resistance engine endpoint
Day 20: Added TradingView scan endpoint, fixed API syntax for tradingview-screener library
Day 25: Added auto-refresh cache for Defeat Beta data (TTL-based)
Day 36: Upgraded to SQLite persistent cache (survives restarts, intelligent TTL)
Day 39: Added local RSI, ADX, and 4H RSI calculations (Dual Entry Strategy)
Day 44: Added Pattern Detection endpoint (VCP, Cup & Handle, Flat Base)
Day 44: Added Fear & Greed Index endpoint + Categorical Assessment System (v4.5)
Day 49: Added OBV (On-Balance Volume) indicator + RVOL display (v4.9)
Day 49: Added Earnings Calendar endpoint (v4.10)
Day 51: v4.14 Multi-Source Data Intelligence (TwelveData + Finnhub + FMP + yfinance + Stooq)
"""

import os
import json
import time
import requests
from flask import Flask, jsonify, request
from flask_cors import CORS
import yfinance as yf
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import traceback
def _indicator_block():
    """Day 126: the indicator table comes from indicator_catalog. A catalog failure must not 500 /api/provenance: send
    indicators=None plus the reason (the tab shows it)."""
    try:
        import indicator_catalog
        return {'indicators': indicator_catalog.build_indicator_rows(), 'indicators_error': None}
    except Exception as exc:
        print(f"   ⚠️ indicator catalog failed: {exc}")
        return {'indicators': None, 'indicators_error': f'{type(exc).__name__}: {exc}'}


import split_adjust  # Day 126: known-splits table + adjuster (orchestrator delivers adjusted frames; fallbacks call fix_frame)
from providers.fallback_policy import tradier_blocked  # Day 129: leveraged funds never served by Tradier
import data_quality  # Day 126: shared price-history checks and fund-type rule (Data Sources tab, audit scripts)
import pandas as pd
import numpy as np
import sys

sys.path.insert(0, os.path.dirname(__file__))

# Day 78: single source of truth for /api/health — bump this on every backend version change
# Day 82: was still '2.35' while CLAUDE_CONTEXT.md claimed v2.38 — the exact
# drift Day 78's fix was meant to prevent, recurring (Fable hygiene audit).
# Day 83: 5 data-source bugs fixed + SQLite-backed shared rate-limiter/circuit-breaker state.
# Day 83 (session 2): scan_tradingview() 'best' order_by bug fixed (Task A1) +
# shared candidate parsing (Task B1), per UI_CODE_QUALITY_AUDIT_AND_FIX_PLAN_DAY82.md.
# Day 83 (session 2, cont.): TradierProvider added as 3rd-tier OHLCV/quote
# fallback (Task D1) + live_signals.py dormant Canadian-ticker bug fixed (Task B6).
# Day 87: Breakout Plan Phase 1 (near-breakout scan preset), N4 Market Phase
# synthesis (/api/market/phase), Price Structure Phase 2 (HH/HL/LH/LL market
# structure in /api/sr/<ticker>'s meta). Backlog cleanup before a full freeze.
# Day 88: Paper trading status/trigger endpoints (/api/paper-trading/*) —
# a scoped freeze exception since it directly aids the paper-trading gate
# itself, not general product work. Everything else stays frozen.
# Day 89: MR arm's live signal universe widened from a static 54-ticker
# list to a dynamic TradingView liquid-universe scan (scan_queries.py),
# to accumulate paper-trading samples faster — breadth only, no threshold
# changed. Calibrated to limit=150 after a live test at 300 tripped
# TwelveData's rate limiter. New Golden Rule 25.
# Day 92: Sectors/Context tab audit — econ composite PMI-key regression fixed,
# Seasonal card text/badge contradiction fixed, new macro_alignment field on
# /api/sectors/rotation connecting it to the Context tab's macro regime read,
# compute_overall_regime() extracted as a shared helper.
# Day 103: corrected a real 4-version drift — this constant had been stuck
# at '2.44' since Day 92 while CLAUDE_CONTEXT.md and ROADMAP.md had moved on
# to claiming v2.48 (same drift pattern already caught and fixed on Days 84/
# 93/96/101 — a session's own version bump routinely updates the docs but
# not this source constant). Bumped to 2.45 for today's real change: new
# /api/sectors/pullback-screen endpoint (SRPS discretionary screener).
# Day 105: bumped to 2.46 for the new /api/sectors/sub-industry-pullback-screen
# endpoint + the shared _srps_true_rs()/_srps_evaluate_candidate() refactor.
BACKEND_VERSION = '2.67'

# Day 116: market-hours test for "is /api/sr's last bar still forming?" Mirrors
# paper_trading/live_signals.py's _prepare_ohlcv() guard (Day 99, Golden Rule 33 —
# explicit market timezone, never machine-local) rather than reinventing it. Unlike
# live_signals, /api/sr does NOT drop the forming bar (it must keep returning
# today's live price) — it only labels it and exposes the prior complete bar
# alongside, so display code can choose. See
# docs/claude/design/VOLUME_EFFORT_VS_RESULT_PLAN_DAY116.md Section 5.
# Day 123: moved to market_time.py (one definition, shared with the MR routes).
from market_time import MARKET_TZ, MARKET_CLOSE_HOUR, MARKET_CLOSE_MIN, is_forming_bar, drop_forming_bar  # noqa: F401
from breakout_detection import MIN_VOLUME_BARS, VOLUME_BARS  # Day 126: one definition of "enough volume history" (Golden Rule 59)
from index_trend import index_trend_facts  # Day 124: Market backdrop card
from vix_bands import vix_band  # Day 124: one on-screen VIX band definition

from constants import SUPPORT_PROXIMITY_PCT, RESISTANCE_PROXIMITY_PCT  # shared with support_resistance.py
from constants import SR_ENGINE  # Day 126: 'legacy' | 'simple' for /api/sr
from sr_plan import trade_plan, legacy_actionable, plan_entry, levels_price  # Day 126: one buy/stop/target calc for both engines
# Day 126: simple S&R engine, imported on its own (no sklearn), so a missing
# scikit-learn only blocks the legacy engine (SIMPLE_SR_PLAN_DAY125.md §8 #8).
try:
    from simple_sr import compute_simple_sr, SimpleSRError
    SIMPLE_SR_AVAILABLE = True
except ImportError as _e:
    SIMPLE_SR_AVAILABLE = False
    print(f"⚠️  Simple S&R engine not available: {_e}")
from sub_industry_clusters import SUB_INDUSTRY_CLUSTERS, NO_PROXY_CLUSTERS  # Day 100+ Sub-Industry Watch
RRG_CACHE_VERSION = 4  # bump when the RRG response shape/scale changes; older cached rows are ignored
import rotation_status  # Sectors tab: data dates and missing-fund reasons (SECTORS_TAB_FIX_PLAN_DAY140)
from rrg import compute_rrg, session_change, TooShortError  # Day 126: RRG-style sector rotation (weekly, JdK approximation)
from srps_constants import (  # SRPS pullback screener (Day 102) — see srps_constants.py docstring
    RS_LOOKBACK_DAYS as SRPS_RS_LOOKBACK_DAYS, RS_FLOOR as SRPS_RS_FLOOR,
    EMA_PULLBACK_LOW as SRPS_EMA_PULLBACK_LOW, EMA_PULLBACK_HIGH as SRPS_EMA_PULLBACK_HIGH,
    STOP_MAX_PCT as SRPS_STOP_MAX_PCT, STOP_MIN_PCT as SRPS_STOP_MIN_PCT,
    SWING_LOW_LOOKBACK as SRPS_SWING_LOW_LOOKBACK, TARGET_R_MULTIPLE as SRPS_TARGET_R_MULTIPLE,
    EARNINGS_EXCLUSION_DAYS as SRPS_EARNINGS_EXCLUSION_DAYS,
)

# Day 51: Load environment variables for API keys
from env_loader import load_env, overridden_keys  # Day 135: .env wins over a stale launch environment (one rule, one place)
load_env()

# Day 51: Multi-Source Data Intelligence (v4.14)
try:
    from providers import get_data_provider
    DATA_PROVIDER_AVAILABLE = True
    print("✅ Multi-Source Data Provider loaded successfully")
except ImportError as e:
    DATA_PROVIDER_AVAILABLE = False
    print(f"⚠️ Data Provider not available, using yfinance directly: {e}")

try:
    from validation import ValidationEngine
    VALIDATION_AVAILABLE = True
    print("✅ Validation Engine loaded successfully")
except ImportError as e:
    VALIDATION_AVAILABLE = False
    print(f"⚠️ Validation Engine not available: {e}")

# Try to import defeatbeta - graceful fallback if not installed
try:
    import defeatbeta_api
    from defeatbeta_api.data.ticker import Ticker as DBTicker
    DEFEATBETA_AVAILABLE = True
    print("✅ Defeat Beta loaded successfully")
except ImportError:
    DEFEATBETA_AVAILABLE = False
    print("⚠️  Defeat Beta not installed - using yfinance fallback for fundamentals")
    print("   Install with: pip install defeatbeta-api")

# Try to import tradingview-screener - graceful fallback if not installed
try:
    from tradingview_screener import Query, col
    TRADINGVIEW_AVAILABLE = True
    print("✅ TradingView Screener loaded successfully")
except ImportError:
    TRADINGVIEW_AVAILABLE = False
    print("⚠️  TradingView Screener not installed - batch scanning unavailable")
    print("   Install with: pip install tradingview-screener")

import scan_queries  # Day 81: shared Config C query builder (backend.py + paper_trading engine)

# Try to import support_resistance engine - graceful fallback
try:
    from support_resistance import compute_sr_levels, SRConfig, SRFailure
    SR_ENGINE_AVAILABLE = True
    print("✅ Support & Resistance Engine loaded successfully")
except ImportError:
    SR_ENGINE_AVAILABLE = False
    print("⚠️  S&R Engine not available - place support_resistance.py in backend folder")

# Price Structure Card Phase 2 (Day 87) - HH/HL/LH/LL structure classification
try:
    from market_structure_engine import detect_market_structure
    MARKET_STRUCTURE_AVAILABLE = True
    print("✅ Market Structure engine loaded (Price Structure Phase 2)")
except ImportError:
    MARKET_STRUCTURE_AVAILABLE = False
    print("⚠️ Market Structure engine not available")

# Try to import pattern_detection engine - graceful fallback
try:
    from pattern_detection import detect_patterns
    PATTERN_DETECTION_AVAILABLE = True
    print("✅ Pattern Detection Engine loaded successfully")
except ImportError:
    PATTERN_DETECTION_AVAILABLE = False
    print("⚠️  Pattern Detection not available - place pattern_detection.py in backend folder")

# Day 78: Breakout Detection Engine (standalone classifier, no verdict/scoring impact)
try:
    from breakout_routes import register_breakout_routes
    BREAKOUT_ROUTES_AVAILABLE = True
    print("✅ Breakout Routes loaded successfully")
except ImportError as e:
    BREAKOUT_ROUTES_AVAILABLE = False
    print(f"⚠️ Breakout Routes not available: {e}")

app = Flask(__name__)
CORS(app)

# Day 78: Register breakout detection routes (Fable Review Remediation /
# Breakout Enhancement Plan, Phase 1.5)
if BREAKOUT_ROUTES_AVAILABLE:
    register_breakout_routes(app, get_data_provider, yf, DATA_PROVIDER_AVAILABLE)

# ============================================
# CACHE CONFIGURATION (Day 36 - SQLite Persistent)
# ============================================
# SQLite-based cache that survives restarts
# OHLCV: Expires at next market close
# Fundamentals: 7-day TTL (quarterly data)

try:
    import cache_manager
    SQLITE_CACHE_AVAILABLE = True
    print("✅ SQLite Cache Manager loaded successfully")
except ImportError as e:
    SQLITE_CACHE_AVAILABLE = False
    print(f"⚠️ SQLite Cache not available: {e}")

# Wrapper functions for backward compatibility
def get_cached_fundamentals(ticker_symbol):
    """Get fundamentals from SQLite cache if not expired"""
    if SQLITE_CACHE_AVAILABLE:
        return cache_manager.get_cached_fundamentals(ticker_symbol)
    return None

def set_cached_fundamentals(ticker_symbol, data):
    """Store fundamentals in SQLite cache"""
    if SQLITE_CACHE_AVAILABLE:
        cache_manager.set_cached_fundamentals(ticker_symbol, data)

def clear_fundamentals_cache(ticker_symbol=None):
    """Clear SQLite cache"""
    if SQLITE_CACHE_AVAILABLE:
        cache_manager.clear_cache(ticker=ticker_symbol, cache_type='fundamentals')

def get_cached_ohlcv(ticker_symbol):
    """Get OHLCV from SQLite cache if not expired"""
    if SQLITE_CACHE_AVAILABLE:
        return cache_manager.get_cached_ohlcv(ticker_symbol)
    return None

def set_cached_ohlcv(ticker_symbol, df):
    """Store OHLCV in SQLite cache"""
    if SQLITE_CACHE_AVAILABLE:
        cache_manager.set_cached_ohlcv(ticker_symbol, df)

# ============================================
# HELPER FUNCTIONS
# ============================================

def safe_float(value, default=None):
    """Safely convert numpy/pandas types to Python float"""
    try:
        if value is None:
            return default
        # Handle pandas/numpy types
        if hasattr(value, 'item'):
            return float(value.item())
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value, default=None):
    """Safely convert numpy/pandas types to Python int"""
    try:
        if value is None:
            return default
        if hasattr(value, 'item'):
            return int(value.item())
        return int(value)
    except (TypeError, ValueError):
        return default


def safe_bool(value, default=False):
    """Safely convert numpy bool to Python bool"""
    try:
        if value is None:
            return default
        if hasattr(value, 'item'):
            return bool(value.item())
        return bool(value)
    except (TypeError, ValueError):
        return default


def _instrument_class(info):
    """Stock / ETF / Leveraged ETF / CDR, inferred from Yahoo quote type and name (data_quality.classify_instrument)."""
    return data_quality.classify_instrument(safe_get(info, 'quoteType'), safe_get(info, 'name') or safe_get(info, 'shortName'))


def safe_get(data, key, default=None):
    """Safely get a value from a dictionary"""
    try:
        value = data.get(key, default)
        if value is None:
            return default
        return value
    except:
        return default


def calculate_growth_rate(current, previous):
    """Calculate percentage growth rate"""
    try:
        if previous is None or previous == 0:
            return None
        current = safe_float(current)
        previous = safe_float(previous)
        if current is None or previous is None or previous == 0:
            return None
        return ((current - previous) / abs(previous)) * 100
    except:
        return None


# =============================================================================
# LOCAL INDICATOR CALCULATIONS (Day 39 - Dual Entry Strategy)
# =============================================================================

def calculate_rsi(closes: pd.Series, period: int = 14) -> float:
    """
    Calculate RSI (Relative Strength Index) using Wilder's smoothing.

    This provides independence from TradingView for RSI calculations.
    Formula: RSI = 100 - (100 / (1 + RS))
    where RS = Average Gain / Average Loss over the period

    Parameters
    ----------
    closes : pd.Series
        Series of closing prices
    period : int
        RSI period (default 14)

    Returns
    -------
    float
        Current RSI value (0-100), or None if insufficient data
    """
    try:
        if len(closes) < period + 1:
            return None

        # Calculate price changes
        delta = closes.diff()

        # Separate gains and losses
        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)

        # Use Wilder's smoothing (exponential with alpha = 1/period)
        avg_gain = gain.ewm(alpha=1/period, min_periods=period).mean()
        avg_loss = loss.ewm(alpha=1/period, min_periods=period).mean()

        # Avoid division by zero
        if avg_loss.iloc[-1] == 0:
            return 100.0 if avg_gain.iloc[-1] > 0 else 50.0

        rs = avg_gain.iloc[-1] / avg_loss.iloc[-1]
        rsi = 100 - (100 / (1 + rs))

        return round(float(rsi), 2)

    except Exception as e:
        print(f"RSI calculation error: {e}")
        return None


from indicators import calculate_adx  # noqa: E402,F401  Day 137: body moved to indicators.py, re-exported so backend.calculate_adx still works


def calculate_obv(close: pd.Series, volume: pd.Series, lookback: int = 20) -> dict:
    """
    Calculate On-Balance Volume (OBV) and trend.

    OBV is a cumulative indicator that adds volume on up days
    and subtracts volume on down days. It shows accumulation/distribution
    before price moves.

    Day 49 (v4.9): Added for enhanced volume analysis.

    Parameters
    ----------
    close : pd.Series
        Closing prices
    volume : pd.Series
        Volume data
    lookback : int
        Period to determine OBV trend (default 20 days)

    Returns
    -------
    dict
        {
            'obv': float,           # Current OBV value
            'obv_prev': float,      # Previous OBV value (for trend)
            'obv_change_pct': float, # % change in OBV over lookback
            'trend': str,           # 'rising'/'falling'/'flat'
            'divergence': str,      # 'bullish'/'bearish'/'none' vs price
            'signal': str           # Interpretation for traders
        }
    """
    try:
        if len(close) < lookback + 1 or len(volume) < lookback + 1:
            return None

        # Calculate OBV: +volume on up days, -volume on down days
        # sign of price change * volume, then cumsum
        price_change = close.diff()
        direction = np.sign(price_change)
        obv = (direction * volume).cumsum()

        # Get current and lookback-ago OBV values
        current_obv = float(obv.iloc[-1])
        prev_obv = float(obv.iloc[-lookback])

        # Calculate OBV change %
        obv_change_pct = 0.0
        if prev_obv != 0:
            obv_change_pct = ((current_obv - prev_obv) / abs(prev_obv)) * 100

        # Determine OBV trend: is the latest OBV meaningfully above or below
        # its own recent average? A +/-2% dead band suppresses noise.
        recent_obv = obv.tail(lookback)
        obv_sma = float(recent_obv.mean())

        # Day 116 sign fix. The old form was `obv_sma * 1.02` / `obv_sma * 0.98`.
        # OBV is a cumulative sum reset to 0 at the start of the window, so it is
        # frequently negative (measured: 34.7% of 150 large/mid-caps, 2026-09-15).
        # When obv_sma < 0, `obv_sma * 1.02` is MORE negative than obv_sma and
        # `obv_sma * 0.98` is LESS negative, so the two bands overlap instead of
        # leaving a dead zone -- and since `if` is evaluated first, the whole
        # overlap was claimed by 'rising'. Net effect: 'flat' was unreachable
        # whenever obv_sma < 0, and values that belonged in it reported 'rising'.
        # Worked example: obv_sma = -1_000_000, current_obv = -1_000_000 (exactly
        # at the average) -> -1_000_000 > -1_020_000 is True -> 'rising'.
        # Taking the band off abs(obv_sma) makes the threshold sign-independent:
        # identical results for obv_sma > 0, correct results for obv_sma < 0.
        # Measured blast radius: 5/150 labels change, all 'rising' -> 'flat',
        # zero rising<->falling flips, and the 'falling' set is bit-identical
        # before and after -- so the DIST badge (App.jsx, the only consumer
        # keyed on 'falling') cannot change behavior. Deliberately NOT re-based
        # on obv_change_pct: that alternative changes 23/150 labels including 14
        # hard rising<->falling flips, and obv_change_pct is itself scale-unstable
        # (its own denominator is an arbitrary cumsum offset; measured p99 = 1228%).
        # That would be a methodology change, not a sign fix. See
        # docs/claude/design/VOLUME_EFFORT_VS_RESULT_PLAN_DAY116.md Section 3.
        obv_band = abs(obv_sma) * 0.02

        if obv_band == 0:
            # Degenerate case: obv_sma itself is exactly 0 (e.g. a synthetic
            # constant-volume series). No dead band to speak of -- fall back to
            # a direct sign comparison rather than a knife-edge > / <.
            trend = 'rising' if current_obv > 0 else ('falling' if current_obv < 0 else 'flat')
        elif current_obv > obv_sma + obv_band:
            trend = 'rising'
        elif current_obv < obv_sma - obv_band:
            trend = 'falling'
        else:
            trend = 'flat'

        # Check for divergence with price
        # Compare price trend vs OBV trend over lookback period
        price_change_pct = ((close.iloc[-1] - close.iloc[-lookback]) / close.iloc[-lookback]) * 100

        divergence = 'none'
        signal = 'Neutral - OBV confirms price trend'

        # Bullish divergence: Price flat/down but OBV rising (accumulation)
        if price_change_pct <= 2 and obv_change_pct > 5:
            divergence = 'bullish'
            signal = 'Bullish divergence - accumulation detected'
        # Bearish divergence: Price up but OBV falling (distribution)
        elif price_change_pct >= 2 and obv_change_pct < -5:
            divergence = 'bearish'
            signal = 'Bearish divergence - distribution warning'
        # Strong confirmation: Both rising
        elif price_change_pct > 5 and obv_change_pct > 5:
            signal = 'Strong confirmation - volume supports uptrend'
        # Weak trend: Price up but OBV flat
        elif price_change_pct > 5 and abs(obv_change_pct) < 5:
            signal = 'Weak trend - price rising without volume support'

        return {
            'obv': round(current_obv, 0),
            'obv_prev': round(prev_obv, 0),
            'obv_change_pct': round(obv_change_pct, 1),
            'trend': trend,
            'divergence': divergence,
            'signal': signal
        }

    except Exception as e:
        print(f"OBV calculation error: {e}")
        return None


def calculate_rsi_4h(ticker_symbol: str, period: int = 14) -> dict:
    """
    Calculate RSI on 4H timeframe using yfinance hourly data.

    Fetches 60 days of 1H data, resamples to 4H, then calculates RSI.
    This provides momentum confirmation for the Dual Entry Strategy.

    Parameters
    ----------
    ticker_symbol : str
        Stock ticker symbol
    period : int
        RSI period (default 14)

    Returns
    -------
    dict
        {
            'rsi_4h': float,          # RSI value (0-100)
            'bars_available': int,     # Number of 4H bars used
            'momentum': str,           # 'oversold'/'weak'/'neutral'/'strong'/'overbought'
            'entry_signal': bool       # True if RSI > 40 (momentum confirmation)
        }
    """
    try:
        # Day 51: Use DataProvider for intraday (TwelveData → yfinance fallback)
        df_1h = None
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                df_1h = dp.get_intraday_ohlcv(ticker_symbol, '1h', '60d')
                if df_1h is not None:
                    # Capitalize columns for existing calculation code
                    df_1h.columns = [c.capitalize() for c in df_1h.columns]
            except Exception as e:
                print(f"⚠️ DataProvider intraday failed for {ticker_symbol}, falling back to yfinance: {e}")

        # Fallback to direct yfinance if DataProvider unavailable or failed
        if df_1h is None:
            stock = yf.Ticker(ticker_symbol)
            df_1h = stock.history(period='60d', interval='1h')

        if df_1h is None or df_1h.empty or len(df_1h) < 20:
            return None

        # Resample 1H to 4H
        df_4h = df_1h.resample('4h').agg({
            'Open': 'first',
            'High': 'max',
            'Low': 'min',
            'Close': 'last',
            'Volume': 'sum'
        }).dropna()

        if len(df_4h) < period + 1:
            return None

        # Calculate RSI on 4H closes
        closes = df_4h['Close']
        delta = closes.diff()

        gain = delta.where(delta > 0, 0)
        loss = -delta.where(delta < 0, 0)

        avg_gain = gain.ewm(alpha=1/period, min_periods=period).mean()
        avg_loss = loss.ewm(alpha=1/period, min_periods=period).mean()

        if avg_loss.iloc[-1] == 0:
            rsi_value = 100.0 if avg_gain.iloc[-1] > 0 else 50.0
        else:
            rs = avg_gain.iloc[-1] / avg_loss.iloc[-1]
            rsi_value = 100 - (100 / (1 + rs))

        rsi_value = round(float(rsi_value), 1)

        # Determine momentum state
        if rsi_value < 30:
            momentum = 'oversold'
        elif rsi_value < 40:
            momentum = 'weak'
        elif rsi_value < 60:
            momentum = 'neutral'
        elif rsi_value < 70:
            momentum = 'strong'
        else:
            momentum = 'overbought'

        # Entry signal: RSI > 40 indicates momentum is turning positive
        entry_signal = rsi_value > 40

        return {
            'rsi_4h': rsi_value,
            'bars_available': len(df_4h),
            'momentum': momentum,
            'entry_signal': entry_signal
        }

    except Exception as e:
        print(f"4H RSI calculation error for {ticker_symbol}: {e}")
        return None



# REMOVED: get_fundamentals_defeatbeta() and get_fundamentals_yfinance()
# These legacy functions (~230 lines) were superseded by DataProvider
# (providers/orchestrator.py) which handles Finnhub → AlphaVantage → yfinance
# field-level merge with circuit breakers, rate limiting, and stale cache.
# Removed in Phase 2C architectural cleanup.


# ============================================
# API ROUTES
# ============================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""

    # Get cache stats if available
    cache_stats = {}
    if SQLITE_CACHE_AVAILABLE:
        try:
            stats = cache_manager.get_cache_stats()
            cache_stats = {
                'ohlcv_count': stats['ohlcv']['count'],
                'fundamentals_count': stats['fundamentals']['count'],
                'market_count': stats['market']['count'],
                'cache_size_kb': stats['total_size_kb']
            }
        except Exception:
            cache_stats = {'error': 'Could not get cache stats'}

    # Day 107 audit fix: 'status' used to be a hardcoded 'healthy' literal,
    # never conditional on anything — a pure liveness check ("is Flask up")
    # mislabeled as a health check, and the source of the header's "Backend
    # Connected" dot across every tab. Base it on whether the app's own core
    # subsystems actually loaded, not on individual data-provider availability
    # (a single provider being circuit-broken is normal, self-healing, by-
    # design behavior — already correctly surfaced on its own in the Data
    # Sources tab's per-provider map — and shouldn't flip this global
    # indicator red for what's expected operation, not degradation).
    core_ok = SR_ENGINE_AVAILABLE and DATA_PROVIDER_AVAILABLE and SQLITE_CACHE_AVAILABLE
    response = {
        'status': 'healthy' if core_ok else 'degraded',
        'timestamp': datetime.now().isoformat(),
        'version': BACKEND_VERSION,
        'defeatbeta_available': DEFEATBETA_AVAILABLE,
        'tradingview_available': TRADINGVIEW_AVAILABLE,
        'sr_engine_available': SR_ENGINE_AVAILABLE,
        'validation_available': VALIDATION_AVAILABLE,
        'sqlite_cache_available': SQLITE_CACHE_AVAILABLE,
        'data_provider_available': DATA_PROVIDER_AVAILABLE,
        'env_overridden': overridden_keys(),   # Day 135: key NAMES where .env replaced a stale launch value (never values)
        'cache': cache_stats
    }

    # Day 51: Add provider status if DataProvider is available
    if DATA_PROVIDER_AVAILABLE:
        try:
            dp = get_data_provider()
            response['providers'] = dp.get_provider_status()
        except Exception:
            response['providers'] = {'error': 'Could not get provider status'}

    return jsonify(response)


@app.route('/api/cache/clear', methods=['POST'])
def clear_cache():
    """
    Clear cache - Day 36 (SQLite)
    POST /api/cache/clear - clears all cache
    POST /api/cache/clear?ticker=AAPL - clears specific ticker
    POST /api/cache/clear?type=ohlcv - clears specific cache type
    """
    ticker = request.args.get('ticker')
    cache_type = request.args.get('type')  # 'ohlcv', 'fundamentals', or None for all

    if SQLITE_CACHE_AVAILABLE:
        cache_manager.clear_cache(ticker=ticker.upper() if ticker else None, cache_type=cache_type)
        stats = cache_manager.get_cache_stats()
        return jsonify({
            'status': 'success',
            'message': f'Cache cleared (ticker={ticker}, type={cache_type})',
            'cache': {
                'ohlcv_count': stats['ohlcv']['count'],
                'fundamentals_count': stats['fundamentals']['count'],
                'size_kb': stats['total_size_kb']
            }
        })
    else:
        return jsonify({'status': 'error', 'message': 'SQLite cache not available'}), 500


@app.route('/api/cache/status', methods=['GET'])
def cache_status():
    """Get detailed cache status - Day 36 (SQLite)"""
    if SQLITE_CACHE_AVAILABLE:
        stats = cache_manager.get_cache_stats()
        hit_rates = cache_manager.get_cache_hit_rate(hours=24)
        return jsonify({
            'status': 'healthy',
            'storage': 'sqlite',
            'database_size_kb': stats['total_size_kb'],
            'ohlcv': {
                'count': stats['ohlcv']['count'],
                'hit_rate_24h': hit_rates.get('ohlcv', 0),
                'entries': stats['ohlcv']['entries'][:20]  # Limit to 20 for response size
            },
            'fundamentals': {
                'count': stats['fundamentals']['count'],
                'hit_rate_24h': hit_rates.get('fundamentals', 0),
                'entries': stats['fundamentals']['entries'][:20]
            },
            'market': {
                'count': stats['market']['count'],
                'entries': stats['market']['entries']
            }
        })
    else:
        return jsonify({'status': 'error', 'message': 'SQLite cache not available'}), 500


@app.route('/api/data/freshness', methods=['GET'])
def get_data_freshness():
    """
    Day 59: Data freshness endpoint for UI Freshness Meter.
    Returns age/status of all cached data sources for a given ticker.
    Lightweight — no data fetching, only cache metadata lookups.

    Query params:
      ?ticker=AAPL — optional, for ticker-specific OHLCV/fundamentals freshness

    Returns:
      { sources: [ { name, status, ageMinutes, cachedAt, expiresAt } ] }
      status: 'fresh' (green) | 'aging' (yellow) | 'stale' (red) | 'live' (blue) | 'unknown' (gray)
    """
    ticker = request.args.get('ticker', '').upper()
    sources = []
    now = datetime.now(cache_manager.ET) if SQLITE_CACHE_AVAILABLE else datetime.now()

    if SQLITE_CACHE_AVAILABLE:
        # Ticker OHLCV
        if ticker:
            ohlcv_info = cache_manager.get_ticker_cache_info(ticker, 'ohlcv')
            if ohlcv_info:
                age_min = ohlcv_info.get('age_hours', 0) * 60
                sources.append({
                    'name': 'Price Data',
                    'key': 'ohlcv',
                    'status': _freshness_status(age_min, thresholds=(60, 240)),
                    'ageMinutes': round(age_min, 1),
                    'cachedAt': ohlcv_info.get('cached_at'),
                    'expiresAt': ohlcv_info.get('expires_at'),
                    'source': ohlcv_info.get('source', 'unknown'),
                })
            else:
                sources.append({'name': 'Price Data', 'key': 'ohlcv', 'status': 'live', 'ageMinutes': 0, 'source': 'fetching fresh'})

            # Ticker Fundamentals
            fund_info = cache_manager.get_ticker_cache_info(ticker, 'fundamentals')
            if fund_info:
                age_min = fund_info.get('age_days', 0) * 1440
                sources.append({
                    'name': 'Fundamentals',
                    'key': 'fundamentals',
                    'status': _freshness_status(age_min, thresholds=(3 * 1440, 6 * 1440)),
                    'ageMinutes': round(age_min, 1),
                    'cachedAt': fund_info.get('cached_at'),
                    'expiresAt': fund_info.get('expires_at'),
                    'source': fund_info.get('source', 'unknown'),
                })
            else:
                sources.append({'name': 'Fundamentals', 'key': 'fundamentals', 'status': 'live', 'ageMinutes': 0, 'source': 'fetching fresh'})

        # SPY (market regime)
        spy_info = cache_manager.get_ticker_cache_info('SPY', 'ohlcv')
        if spy_info:
            age_min = spy_info.get('age_hours', 0) * 60
            sources.append({
                'name': 'SPY (Market)',
                'key': 'spy',
                'status': _freshness_status(age_min, thresholds=(60, 240)),
                'ageMinutes': round(age_min, 1),
                'cachedAt': spy_info.get('cached_at'),
                'source': spy_info.get('source', 'unknown'),
            })
        else:
            sources.append({'name': 'SPY (Market)', 'key': 'spy', 'status': 'live', 'ageMinutes': 0})

        # VIX — always live (not cached)
        sources.append({'name': 'VIX', 'key': 'vix', 'status': 'live', 'ageMinutes': 0, 'source': 'live API'})

        # Sector Rotation
        try:
            conn = cache_manager.get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT cached_at, expires_at FROM market_cache WHERE symbol = 'SECTOR_ROTATION'")
            row = cursor.fetchone()
            conn.close()
            if row:
                cached_at = datetime.fromisoformat(row['cached_at']).replace(tzinfo=cache_manager.ET)
                age_min = (now - cached_at).total_seconds() / 60
                sources.append({
                    'name': 'Sector Rotation',
                    'key': 'sector',
                    'status': _freshness_status(age_min, thresholds=(120, 480)),
                    'ageMinutes': round(age_min, 1),
                    'cachedAt': row['cached_at'],
                    'expiresAt': row['expires_at'],
                    'source': 'yfinance batch',
                })
            else:
                sources.append({'name': 'Sector Rotation', 'key': 'sector', 'status': 'unknown', 'ageMinutes': None})
        except Exception:
            sources.append({'name': 'Sector Rotation', 'key': 'sector', 'status': 'unknown', 'ageMinutes': None})

        # Fear & Greed — always live
        sources.append({'name': 'Fear & Greed', 'key': 'feargreed', 'status': 'live', 'ageMinutes': 0, 'source': 'CNN API'})

    return jsonify({
        'ticker': ticker or None,
        'timestamp': now.isoformat(),
        'sources': sources,
    })


def _freshness_status(age_minutes, thresholds=(60, 240)):
    """
    Determine freshness status based on age in minutes.
    thresholds = (green_limit, yellow_limit) — beyond yellow = red.
    """
    if age_minutes <= thresholds[0]:
        return 'fresh'
    elif age_minutes <= thresholds[1]:
        return 'aging'
    else:
        return 'stale'


@app.route('/api/data-sources/coverage', methods=['GET'])
def get_provider_coverage():
    """Day 126: which provider serves which market, as TESTED (backend/reference/provider_coverage.json, curated from the
    audit reports, dated). Read-only; the Data Sources tab shows the date so a stale table is visible."""
    try:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reference', 'provider_coverage.json')
        with open(path) as f:
            return jsonify(json.load(f))
    except Exception as e:
        print(f"⚠️ provider coverage unreadable: {e}")
        return jsonify({'error': f'coverage file unreadable: {type(e).__name__}'}), 500


@app.route('/api/leveraged/<ticker>', methods=['GET'])
def get_leveraged_check(ticker):
    """Day 137 (plan LEVERAGED_FUND_CHECK_PLAN_DAY137.md): facts for a 2x/3x fund: the underlying's trend and realized volatility,
    a rough daily-reset drag estimate and the recovery maths. {'applicable': False} for a ticker not in leveraged_underlyings.json.
    Failures are named by exception CLASS only (never a message or URL); a missing input is null, never 0."""
    try:
        import leveraged_check
        if not DATA_PROVIDER_AVAILABLE:
            return jsonify({'error': 'data provider unavailable', 'ticker': ticker.upper()}), 503
        return jsonify(leveraged_check.build(ticker, get_data_provider()))
    except Exception as e:
        import logging  # class name only: a traceback or message can carry a URL with a key (ENGINEER: keys checklist)
        logging.getLogger('sta.leveraged').warning('leveraged check failed for %s: %s', ticker.upper(), type(e).__name__)
        return jsonify({'error': type(e).__name__, 'ticker': ticker.upper()}), 500


@app.route('/api/provenance/<ticker>', methods=['GET'])
def get_data_provenance(ticker):
    """
    Get detailed data source provenance for a ticker.
    Shows where each data point comes from, cache status, and calculation formulas.
    Day 38: Data Sources tab support
    """
    ticker = ticker.upper()

    # Get cache info for this specific ticker
    ohlcv_cache = None
    fund_cache = None

    if SQLITE_CACHE_AVAILABLE:
        ohlcv_cache = cache_manager.get_ticker_cache_info(ticker, 'ohlcv')
        fund_cache = cache_manager.get_ticker_cache_info(ticker, 'fundamentals')

    def _cache_status(age_hours=None, age_days=None, cache_entry=None):
        """
        'just_fetched' = in cache but < 5 min old (live call was just made this session)
        'cached'       = in cache, >= 5 min old (served from cache, no API call made)
        'live'         = not in cache (would trigger a fresh fetch)
        """
        if not cache_entry or cache_entry.get('expired'):
            return 'live'
        age_h = age_hours if age_hours is not None else (age_days * 24 if age_days is not None else None)
        if age_h is not None and age_h < (5 / 60):  # < 5 minutes
            return 'just_fetched'
        return 'cached'

    ohlcv_age_h  = ohlcv_cache.get('age_hours') if ohlcv_cache else None
    fund_age_d   = fund_cache.get('age_days')   if fund_cache  else None

    # ---- Day 126 (Data Sources tab v2): quality, fundamentals has_data, this-session source, audit line.
    # All read from the cache WITHOUT side effects and without provider calls (free quotas).
    quality = {'state': 'not_cached'}
    if SQLITE_CACHE_AVAILABLE:
        # Day 135: ONE builder for this block, shared with the Analyze header note (/api/stock dataNotes), so the page and the tab cannot differ.
        quality = data_quality.cached_quality(ticker)

    fund_has_data = None
    if SQLITE_CACHE_AVAILABLE:
        try:
            _fd, _fm = cache_manager.read_fundamentals_entry(ticker)
            if _fd is not None:
                fund_has_data = not _is_fundamentals_empty(_fd)   # an all-null stub is NOT fundamentals
        except Exception as e:
            print(f"⚠️ provenance fundamentals read failed for {ticker}: {e}")

    this_session = None
    try:
        # 'cache' on a cache hit, 'stale_cache' on a fallback, the provider name on a live fetch, None after a restart.
        this_session = get_data_provider()._last_source.get(f'{ticker}_ohlcv') if DATA_PROVIDER_AVAILABLE else None
    except Exception:
        pass

    def _attempt(data_type):
        # attempt_log.read never raises; an unreadable log comes back as state 'never' WITH `error` set (not the same as never fetched).
        from providers import attempt_log
        return attempt_log.read(ticker, data_type)

    # Build provenance response. FROZEN keys (the audit script and the tab read them): ohlcv.source / rows / status.
    provenance = {
        'ticker': ticker,
        'timestamp': datetime.now().isoformat(),
        'ohlcv': {
            'source': ohlcv_cache.get('source', 'unknown') if ohlcv_cache else 'unknown',
            'cached': ohlcv_cache is not None,
            'cached_at': ohlcv_cache.get('cached_at') if ohlcv_cache else None,
            'expires_at': ohlcv_cache.get('expires_at') if ohlcv_cache else None,
            'expires_in': ohlcv_cache.get('expires_in') if ohlcv_cache else None,
            'rows': ohlcv_cache.get('rows') if ohlcv_cache else None,
            'age_hours': ohlcv_age_h,
            'status': _cache_status(age_hours=ohlcv_age_h, cache_entry=ohlcv_cache),
            'this_session': this_session,
            # Day 136: last REAL provider check (cross-process, survives restarts): never / ok / failed. Cache hits are not checks.
            'attempt': _attempt('ohlcv'),
        },
        'fundamentals': {
            'source': fund_cache.get('source', 'unknown') if fund_cache else 'unknown',
            'cached': fund_cache is not None,
            'cached_at': fund_cache.get('cached_at') if fund_cache else None,
            'expires_at': fund_cache.get('expires_at') if fund_cache else None,
            'expires_in': fund_cache.get('expires_in') if fund_cache else None,
            'age_days': fund_age_d,
            'status': _cache_status(age_days=fund_age_d, cache_entry=fund_cache),
            'has_data': fund_has_data,
            'attempt': _attempt('fundamentals'),
        },
        'quality': quality,
        'audit': data_quality.read_audit_summary(ticker),
        **_indicator_block(),
        # Day 126: the old hard-coded `data_sources` block (said prices come from Yahoo, fundamentals from "Defeat Beta API")
        # was removed: nothing read it, it was wrong, and the real chains are in /api/health providers.chains.
    }

    return jsonify(provenance)


@app.route('/api/quote/<ticker>', methods=['GET'])
def get_live_quote_route(ticker):
    """Day 126: display-only live price (Tradier -> Yahoo 1-min -> Finnhub; Canadian: Yahoo).
    Always HTTP 200; failure is {'available': False, 'reason': ...}, never a guessed price."""
    import re
    import live_quote
    ticker = (ticker or '').upper()
    if not re.fullmatch(r'[A-Z0-9.\-^]{1,12}', ticker):
        return jsonify({'available': False, 'reason': 'invalid ticker'})
    if not DATA_PROVIDER_AVAILABLE:
        return jsonify({'available': False, 'reason': 'data providers not loaded', 'ticker': ticker})
    try:
        return jsonify(live_quote.get_live_quote(
            ticker, get_data_provider(), cache=cache_manager if SQLITE_CACHE_AVAILABLE else None))
    except Exception as e:  # noqa: BLE001 - logged; the page shows "unavailable"
        print(f"⚠️ live quote {ticker}: route failed - {e}")
        return jsonify({'available': False, 'reason': 'live price source unavailable', 'ticker': ticker})


@app.route('/api/stock/<ticker>', methods=['GET'])
def get_stock_data(ticker):
    """
    Get stock data for analysis
    Uses SQLite cache (Day 36) + yfinance fallback
    """
    try:
        ticker = ticker.upper()

        # Day 51: Use DataProvider (cache-first + multi-source fallback)
        hist = None
        _provider_error = None
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                hist = dp.get_ohlcv(ticker, '2y')
            except Exception as e:
                _provider_error = e
                print(f"⚠️ DataProvider OHLCV failed for {ticker}: {e}")

        # Day 135: the orchestrator marks a frame it served from an expired saved copy (every source failed). Read it HERE, before any slice.
        # The legacy path below means the stale fallback also failed, so the marker does not apply to it.
        _served_stale = bool(hist is not None and hist.attrs.get('served_from') == 'stale_cache')
        _stale_cached_at = hist.attrs.get('cached_at') if _served_stale else None
        if _served_stale:
            print(f"⚠️ /api/stock {ticker}: showing saved prices (every price source failed), saved copy written {_stale_cached_at}")

        # Fallback to legacy path if DataProvider unavailable
        _legacy_path = hist is None
        if hist is None:
            cached_hist = get_cached_ohlcv(ticker)
            if cached_hist is not None and not cached_hist.empty:
                hist = cached_hist
                print(f"📦 Using cached OHLCV for {ticker}")
            else:
                stock = yf.Ticker(ticker)
                hist = stock.history(period='2y')
                if hist.empty:
                    # Day 126 (universe run): "No data found" reads like a bad ticker. When the price sources FAILED (rate limit, outage, all
                    # providers down under load) say so, with a 503, instead of calling a real ticker (ABBV, HD, LLY...) unknown.
                    try:
                        from providers.exceptions import DataNotFoundError as _DNF
                    except Exception:  # noqa: BLE001
                        _DNF = ()
                    if _provider_error is not None and not (_DNF and isinstance(_provider_error, _DNF)):
                        print(f"⚠️ /api/stock {ticker}: every price source failed ({_provider_error}); answering 503, not 404")
                        return jsonify({'error': f'Price data sources are not answering for {ticker} right now (rate limit or outage). Try again in a minute.'}), 503
                    return jsonify({'error': f'No data found for {ticker}'}), 404
                hist.columns = [c.lower() for c in hist.columns]
                set_cached_ohlcv(ticker, hist)      # the cache stays RAW (Day 126)
                # Day 136 (pass 1): this direct Yahoo call is a real provider answer outside the chain; without this line the tab would say
                # "last check failed" (the chain) next to fresh Yahoo prices in the cache.
                try:
                    from providers import attempt_log as _attempt_log
                    _attempt_log.record_ok(ticker, 'ohlcv', 'yfinance', '2y', detail='direct call after the chain failed')
                except Exception as _e:  # noqa: BLE001  (never break an analysis for a log line)
                    print(f"⚠️ attempt_log legacy record failed for {ticker}: {type(_e).__name__}")
        if _legacy_path:
            hist = split_adjust.fix_frame(hist, ticker)  # Day 126: the emergency path gets the same split fix, after caching the raw frame

        # Day 126: completed daily bars only (same rule as the MR, pattern, SPY and index-trend paths). Mid-session the history, averages and
        # "last close" would otherwise carry today's unfinished bar. The cache stays raw; the drop is a slice and never mutates it.
        hist, forming_dropped = drop_forming_bar(hist)
        if hist is None or len(hist) == 0:
            print(f"⚠️ /api/stock {ticker}: no completed trading day yet (only today's forming bar)")
            return jsonify({'error': f'No completed trading day yet for {ticker}'}), 404

        # Day 135: are these prices current? Facts only; the page decides whether to say anything (frontend/src/utils/priceFreshness.js).
        _price_freshness = data_quality.price_freshness(hist, served_stale=_served_stale and not _legacy_path, cached_at=_stale_cached_at)

        # Get last 260 days (covers full 52 weeks of trading)
        hist_data = hist.tail(260)

        # Normalize column names for consistent access (handles both cached and fresh data)
        hist_data.columns = [c.lower() for c in hist_data.columns]

        # Day 51: Get stock info via DataProvider (yfinance for metadata)
        info = {}
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                info_result = dp.get_stock_info(ticker)
                if info_result:
                    info = info_result.data
            except Exception as e:
                print(f"⚠️ DataProvider stock info failed for {ticker}: {e}")
        if not info:
            stock = yf.Ticker(ticker)
            info = stock.info or {}

        # Day 126: Yahoo's 52-week high/low come from its own (unadjusted) history. When the table has a split inside this window,
        # compute them from the adjusted frame instead, so SOXL.NE's "% from 52-week high" is not measured against pre-split prices.
        # Day 126 (Statement Audit): ALWAYS from the same bars as the Technical Read's "1-year high" and the averages (Golden Rule 63: one source).
        # Yahoo's own figure is unadjusted for dividends (F: $17.78 vs $17.38 on the adjusted bars) and counts today's live session, so the two cards
        # disagreed. Yahoo's value stays only as the fallback when the frame is too short to compute.
        _w52_high = safe_float(safe_get(info, 'fiftyTwoWeekHigh'))
        _w52_low = safe_float(safe_get(info, 'fiftyTwoWeekLow'))
        try:
            _h, _l = split_adjust.adjusted_52w(hist_data)
            if _h is not None and _l is not None:
                _w52_high, _w52_low = _h, _l
        except Exception as _e:
            print(f"⚠️ 52-week high/low from the price bars failed for {ticker}: {_e}")

        # Prepare price history (using lowercase column names)
        # Day 61: Filter out rows with NaN values to prevent propagation
        # into SMA/EMA/RS calculations downstream
        price_history = []
        nan_rows_skipped = 0
        for date, row in hist_data.iterrows():
            close_val = row['close']
            vol_val = row['volume']
            # Skip rows where close is NaN (critical for all calculations)
            if pd.isna(close_val):
                nan_rows_skipped += 1
                continue
            price_history.append({
                'date': date.strftime('%Y-%m-%d'),
                'open': round(float(row['open']), 2) if not pd.isna(row['open']) else round(float(close_val), 2),
                'high': round(float(row['high']), 2) if not pd.isna(row['high']) else round(float(close_val), 2),
                'low': round(float(row['low']), 2) if not pd.isna(row['low']) else round(float(close_val), 2),
                'close': round(float(close_val), 2),
                'volume': int(vol_val) if not pd.isna(vol_val) else 0
            })
        if nan_rows_skipped > 0:
            print(f"⚠️ Skipped {nan_rows_skipped} NaN rows in price history for {ticker}")

        # Get 52-week ago price (approximately 252 trading days)
        # Day 61: NaN-safe — check before converting
        # Day 126 (universe run): count only rows that HAVE a close. A 1-year Yahoo frame starts with an empty first row, so
        # iloc[-252] / iloc[0] landed on a NaN, price52wAgo came back None and the Relative Strength card read "N/A" for NFLX, CEG...
        _closes = hist_data['close'].dropna()
        price_52w_ago = None
        if len(_closes) >= 252:
            price_52w_ago = round(float(_closes.iloc[-252]), 2)
        elif len(_closes) > 200:
            price_52w_ago = round(float(_closes.iloc[0]), 2)

        # Get 13-week ago price (approximately 63 trading days)
        price_13w_ago = None
        if len(_closes) >= 63:
            price_13w_ago = round(float(_closes.iloc[-63]), 2)

        # Current price — use last non-NaN close if latest is NaN
        _last_close = hist_data.iloc[-1]['close']
        if pd.isna(_last_close):
            _non_nan = hist_data['close'].dropna()
            _last_close = _non_nan.iloc[-1] if len(_non_nan) > 0 else None
        if _last_close is None:
            # Day 127 (Code Architecture Rule 5/6): no usable price is "no price", never a made-up 0.
            print(f"⚠️ /api/stock {ticker}: no bar has a close price")
            return jsonify({'error': f'No usable price data for {ticker}'}), 404
        current_price = round(float(_last_close), 2)
        
        # SRP: Fundamentals are NOT included here.
        # Single source of truth: /api/fundamentals/ via DataProvider
        # (Finnhub → AlphaVantage → yfinance field-level merge + stale cache).
        # Previously this endpoint returned a fundamentals dict with hardcoded zeros
        # that corrupted categorical assessment scoring.

        response = {
            'ticker': ticker,
            'name': safe_get(info, 'shortName') or safe_get(info, 'name') or ticker,
            'sector': safe_get(info, 'sector', 'Unknown'),
            'industry': safe_get(info, 'industry', 'Unknown'),
            'currentPrice': current_price,
            'price52wAgo': price_52w_ago,
            'price13wAgo': price_13w_ago,
            'fiftyTwoWeekHigh': _w52_high,
            'fiftyTwoWeekLow': _w52_low,
            'avgVolume': safe_int(safe_get(info, 'averageVolume') or safe_get(info, 'avgVolume')),
            'avgVolume10d': safe_int(safe_get(info, 'averageVolume10days') or safe_get(info, 'avgVolume10d')),
            'quoteType': safe_get(info, 'quoteType'),  # Day 123: ETF detection for the Fundamentals card
            # Day 126 (Data Sources tab): identity. Provider path has canonical 'exchange'; the raw .info path has 'fullExchangeName'.
            'exchange': safe_get(info, 'fullExchangeName') or safe_get(info, 'exchange'),
            'currency': safe_get(info, 'currency'),
            'instrumentClass': _instrument_class(info)['class'],
            'classBasis': _instrument_class(info)['basis'],
            'priceHistory': price_history,
            'dataPoints': len(price_history),
            'oldestDate': price_history[0]['date'] if price_history else None,
            'newestDate': price_history[-1]['date'] if price_history else None,
            'formingBarDropped': bool(forming_dropped),  # Day 126: today's unfinished bar was left out
            'priceFreshness': _price_freshness,           # Day 135: newestDate, expectedDate, sessionsBehind, behindLevel, servedFromStaleCache, maybePartial
            'dataNotes': data_quality.data_notes(ticker)  # Day 135: {integrity, tracking}; same quality block as the Data Sources tab, facts only
        }
        
        return jsonify(response)
        
    except Exception as e:
        print(f"Error fetching {ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


def _is_fundamentals_empty(data):
    """Check if fundamentals data has all null key fields (Defeat Beta failed)"""
    if data is None:
        return True
    key_fields = ['roe', 'epsGrowth', 'revenueGrowth', 'debtToEquity']
    return all(data.get(field) is None for field in key_fields)


@app.route('/api/fundamentals/<ticker>', methods=['GET'])
def get_fundamentals(ticker):
    """
    Get rich fundamental data for scoring.
    Uses DataProvider (Finnhub → AlphaVantage → yfinance field-level merge + stale cache).
    Single source of truth for fundamentals — no legacy fallback paths.
    """
    try:
        ticker = ticker.upper()

        if not DATA_PROVIDER_AVAILABLE:
            return jsonify({
                'error': 'DataProvider not available',
                'dataQuality': 'unavailable',
                'fallbackUsed': False
            }), 503

        dp = get_data_provider()
        fundamentals = dp.get_fundamentals(ticker)
        if not fundamentals or _is_fundamentals_empty(fundamentals):
            # Day 127 (universe run): under heavy load ~10 large US stocks (ETN, HD, LLY, PG...) got an empty answer from every source at once and
            # a "Can't check" card, then loaded fine seconds later. One short retry before giving up.
            time.sleep(1.5)
            print(f"⚠️ /api/fundamentals {ticker}: empty answer, retrying once")
            fundamentals = dp.get_fundamentals(ticker)

        if fundamentals and not _is_fundamentals_empty(fundamentals):
            fundamentals['ticker'] = ticker
            fundamentals['timestamp'] = datetime.now().isoformat()
            fundamentals['dataQuality'] = 'multi_source'
            fundamentals['fallbackUsed'] = False
            return jsonify(fundamentals)

        return jsonify({
            'error': f'Could not get fundamentals for {ticker}',
            'dataQuality': 'unavailable',
            'fallbackUsed': False
        }), 404

    except Exception as e:
        print(f"Error fetching fundamentals for {ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


def _index_history(ticker):
    """2y daily OHLCV for an index ETF with capitalized columns, or None.
    Day 51 provider chain (TwelveData → yfinance → Stooq), then direct yfinance.
    Shared by /api/market/spy and /api/market/index/<ticker> (Day 124)."""
    hist = None
    if DATA_PROVIDER_AVAILABLE:
        try:
            dp = get_data_provider()
            hist = dp.get_ohlcv(ticker, '2y')
        except Exception as e:
            print(f"⚠️ DataProvider {ticker} failed: {e}")

    if hist is None:
        hist = yf.Ticker(ticker).history(period='2y')
        hist = split_adjust.fix_frame(hist, ticker)  # Day 126: direct-Yahoo fallback gets the same split fix

    if hist is None or hist.empty:
        return None

    hist = hist.copy()  # don't rename columns on a frame the provider may still hold
    hist.columns = [c.capitalize() for c in hist.columns]
    return hist


def _safe_trend_facts(ticker, hist):
    """index_trend_facts for an endpoint whose other fields must survive a failure here:
    /api/market/spy feeds the whole Analyze page, so a display-only extra can't take it
    down. Logged, and the card shows "couldn't load" for a null trend."""
    try:
        return index_trend_facts(hist)
    except Exception as e:
        print(f"⚠️ Index trend facts failed for {ticker}: {e}")
        traceback.print_exc()
        return None


# Day 124 (redesign Step 7): indexes the Market backdrop card may request.
MARKET_INDEX_TICKERS = {'SPY', 'QQQ'}


@app.route('/api/market/index/<ticker>', methods=['GET'])
def get_market_index_trend(ticker):
    """Trend facts (completed bars only) for the Analyze page's Market backdrop card.
    Display only; nothing here feeds the verdict engine."""
    ticker = ticker.upper()
    if ticker not in MARKET_INDEX_TICKERS:
        return jsonify({'error': f'Unsupported index {ticker}; allowed: {sorted(MARKET_INDEX_TICKERS)}'}), 400
    try:
        hist = _index_history(ticker)
        trend = index_trend_facts(hist)
        if trend is None:
            return jsonify({'error': f'No {ticker} data found'}), 404
        return jsonify({'ticker': ticker, 'trend': trend})
    except Exception as e:
        print(f"Error fetching index trend for {ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/market/spy', methods=['GET'])
def get_spy_data():
    """
    Get SPY (S&P 500 ETF) data for relative strength calculations
    """
    try:
        hist = _index_history('SPY')
        if hist is None:
            return jsonify({'error': 'No SPY data found'}), 404

        # Day 126: completed bars only, so relative strength compares the stock and the market over the same days
        hist, _spy_dropped = drop_forming_bar(hist)
        if hist is None or len(hist) == 0:
            return jsonify({'error': 'No completed SPY day yet'}), 404

        # Get last 260 days
        hist_data = hist.tail(260)
        
        # Current price - ensure Python float
        current_price = round(float(hist_data.iloc[-1]['Close']), 2)
        
        # 52-week ago price
        price_52w_ago = None
        if len(hist_data) >= 252:
            price_52w_ago = round(float(hist_data.iloc[-252]['Close']), 2)
        elif len(hist_data) > 200:
            price_52w_ago = round(float(hist_data.iloc[0]['Close']), 2)
        
        # 13-week ago price
        price_13w_ago = None
        if len(hist_data) >= 63:
            price_13w_ago = round(float(hist_data.iloc[-63]['Close']), 2)
        
        # Prepare price history
        price_history = []
        for date, row in hist_data.iterrows():
            price_history.append({
                'date': date.strftime('%Y-%m-%d'),
                'close': round(float(row['Close']), 2),
                'volume': int(row['Volume'])
            })
        
        # Calculate 200 SMA for market regime
        sma_200 = round(float(hist_data['Close'].tail(200).mean()), 2)

        # Day 57: Calculate 50 SMA declining (early bear indicator)
        # Mirrors backtest trade_simulator.is_spy_50sma_declining()
        sma50_declining = False
        if len(hist_data) >= 70:
            closes = hist_data['Close']
            sma50_now = float(closes.iloc[-50:].mean())
            sma50_20d_ago = float(closes.iloc[-70:-20].mean())
            if sma50_20d_ago > 0:
                sma50_change = (sma50_now - sma50_20d_ago) / sma50_20d_ago * 100
                sma50_declining = sma50_change < -1.0

        response = {
            'ticker': 'SPY',
            'currentPrice': current_price,
            'price52wAgo': price_52w_ago,
            'price13wAgo': price_13w_ago,
            'sma200': sma_200,
            'aboveSma200': bool(current_price > sma_200),  # FIX: Convert to Python bool
            'sma50Declining': bool(sma50_declining),
            # Day 124: Market backdrop card facts (completed bars, full 2y frame). The
            # legacy keys above are unchanged and still feed the engine.
            'trend': _safe_trend_facts('SPY', hist),
            'priceHistory': price_history,
            'dataPoints': len(price_history)
        }
        
        return jsonify(response)
        
    except Exception as e:
        print(f"Error fetching SPY: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/market/vix', methods=['GET'])
def get_vix_data():
    """
    Get VIX (Volatility Index) data for risk assessment
    Day 41 Fix: Use regularMarketPrice for current value (not last close)
    """
    try:
        # Day 51: Use DataProvider for VIX (yfinance → Finnhub fallback)
        current_vix = None
        previous_close = None

        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                quote = dp.get_quote('^VIX')
                if quote:
                    current_vix = quote.price
                    previous_close = quote.previous_close
            except Exception as e:
                print(f"⚠️ DataProvider VIX failed: {e}")

        # Legacy fallback
        if current_vix is None:
            vix = yf.Ticker('^VIX')
            vix_info = vix.info
            current_vix = vix_info.get('regularMarketPrice')
            previous_close = vix_info.get('previousClose')

            if current_vix is None:
                hist = vix.history(period='5d')
                if hist.empty:
                    return jsonify({'error': 'No VIX data found'}), 404
                current_vix = float(hist.iloc[-1]['Close'])

        current_vix = round(float(current_vix), 2)
        
        # VIX levels interpretation — Day 124: one shared definition (vix_bands.py)
        regime = vix_band(current_vix)
        
        # Day 41: Include previous close and change
        change_pct = None
        if previous_close:
            change_pct = round(((current_vix - previous_close) / previous_close) * 100, 2)

        return jsonify({
            'ticker': 'VIX',
            'current': current_vix,
            'previousClose': round(float(previous_close), 2) if previous_close else None,
            'changePct': change_pct,
            'regime': regime,
            # FIX: Convert numpy.bool_ to Python bool
            'isRisky': bool(current_vix > 30)
        })
        
    except Exception as e:
        print(f"Error fetching VIX: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# FEAR & GREED INDEX ENDPOINT (Day 44 - v4.5)
# CNN Fear & Greed Index for real sentiment data
# ============================================

@app.route('/api/fear-greed', methods=['GET'])
def get_fear_greed():
    """
    Fetch CNN Fear & Greed Index for sentiment assessment

    Returns:
        value: 0-100 (0=Extreme Fear, 100=Extreme Greed)
        rating: Text description (Extreme Fear, Fear, Neutral, Greed, Extreme Greed)
        timestamp: When the data was last updated
    """
    try:
        url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/json',
            'Referer': 'https://www.cnn.com/markets/fear-and-greed'
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()

        # Extract current Fear & Greed value
        current = data.get('fear_and_greed', {})
        value = current.get('score', 50)
        rating = current.get('rating', 'Neutral')
        timestamp = current.get('timestamp')

        # Get previous close for comparison
        historical = data.get('fear_and_greed_historical', {})
        previous_close = historical.get('previous_close')

        # Determine assessment category for v4.6 categorical system
        # Synced with frontend categoricalAssessment.js (Day 56 backtest-optimized)
        # Strong: 60-80 (Greed but not extreme - good for momentum)
        # Neutral: 35-60 (Balanced to cautiously optimistic)
        # Weak: <35 (Fear - pullback setups risky) OR >80 (Extreme greed)
        if value >= 60 and value <= 80:
            assessment = 'Strong'  # Greed but not extreme
        elif value >= 35 and value < 60:
            assessment = 'Neutral'  # Balanced to cautiously optimistic
        else:
            assessment = 'Weak'  # Fear (<35) or Extreme greed (>80)

        return jsonify({
            'value': round(float(value), 1),
            'rating': rating,
            'assessment': assessment,
            'timestamp': timestamp,
            'previousClose': round(float(previous_close), 1) if previous_close else None,
            'source': 'CNN Fear & Greed Index'
        })

    except requests.exceptions.RequestException as e:
        print(f"Error fetching Fear & Greed Index: {e}")
        # Return neutral fallback — marked as fallback so frontend knows it's not real
        return jsonify({
            'value': 50,
            'rating': 'Neutral',
            'assessment': 'Neutral',
            'timestamp': None,
            'previousClose': None,
            'source': 'default (API error fallback)',
            'fallback': True,
            'error': str(e)
        })
    except Exception as e:
        print(f"Error processing Fear & Greed data: {e}")
        traceback.print_exc()
        return jsonify({
            'value': 50,
            'rating': 'Neutral',
            'assessment': 'Neutral',
            'source': 'default (parse error fallback)',
            'fallback': True,
            'error': str(e)
        })


# ============================================
# EARNINGS CALENDAR ENDPOINT (Day 49 - v4.10)
# Warns about upcoming earnings to avoid gap risk
# ============================================

def calendar_days_until(when, today=None):
    """Whole calendar days from today (New York) to `when`'s date. 0 = today."""
    today = today or datetime.now(MARKET_TZ).date()
    when_date = when.date() if hasattr(when, 'date') else when
    return (when_date - today).days


@app.route('/api/earnings/<ticker>', methods=['GET'])
def get_earnings_calendar(ticker):
    """
    Get earnings calendar for a ticker.

    Day 49 (v4.10): Helps avoid event risk by flagging stocks with
    upcoming earnings that could cause gaps that invalidate technicals.

    Returns:
        has_upcoming: bool - True if earnings within warning_days
        days_until: int - Days until next earnings (or None)
        earnings_date: str - ISO date of next earnings
        warning: str - Warning message if applicable
        recommendation: str - Suggested action
    """
    try:
        ticker = ticker.upper()
        warning_days = int(request.args.get('days', 7))  # Default 7 days

        # Day 51: Try DataProvider for earnings first
        earnings_date = None
        earnings_source = None
        attempts, failures = 0, 0  # Day 123: all methods raising != "no date found"

        if DATA_PROVIDER_AVAILABLE:
            attempts += 1
            try:
                dp = get_data_provider()
                earnings_result = dp.get_earnings(ticker)
                if earnings_result and earnings_result.earnings_date:
                    earnings_date = earnings_result.earnings_date
                    earnings_source = earnings_result.source
            except Exception as e:
                failures += 1
                print(f"⚠️ DataProvider earnings failed for {ticker}: {e}")

        # Legacy fallback: direct yfinance 3-method approach
        if earnings_date is None:
            stock = yf.Ticker(ticker)

        # Method 1: Try .calendar (only if legacy path)
        if earnings_date is None:
            attempts += 1
            try:
                calendar = stock.calendar
                if calendar is not None and not calendar.empty:
                    if 'Earnings Date' in calendar.index:
                        earnings_date = calendar.loc['Earnings Date']
                        if hasattr(earnings_date, 'iloc'):
                            earnings_date = earnings_date.iloc[0]
                        earnings_source = 'calendar'
            except Exception as e:
                failures += 1
                print(f"Calendar method failed for {ticker}: {e}")

        # Method 2: Try .earnings_dates
        if earnings_date is None:
            attempts += 1
            try:
                earnings_dates = stock.earnings_dates
                if earnings_dates is not None and len(earnings_dates) > 0:
                    # Get the next upcoming date
                    now = datetime.now()
                    future_dates = [d for d in earnings_dates.index if d.to_pydatetime() > now]
                    if future_dates:
                        earnings_date = min(future_dates)
                        earnings_source = 'earnings_dates'
            except Exception as e:
                failures += 1
                print(f"Earnings dates method failed for {ticker}: {e}")

        # Method 3: Try info dict
        if earnings_date is None:
            attempts += 1
            try:
                info = stock.info
                if info and 'earningsTimestamp' in info:
                    ts = info['earningsTimestamp']
                    if ts:
                        earnings_date = datetime.fromtimestamp(ts, MARKET_TZ)  # Day 123: NY date
                        earnings_source = 'info'
            except Exception as e:
                failures += 1
                print(f"Info method failed for {ticker}: {e}")

        # Process the earnings date
        if earnings_date is None and attempts > 0 and failures == attempts:
            # Day 123: every source raised -> unknown (null), not "no date found"
            print(f"⚠️ Earnings {ticker}: every source failed ({failures}/{attempts})")
            return jsonify({
                'ticker': ticker,
                'has_upcoming': None,
                'earnings_date': None,
                'days_until': None,
                'warning': None,
                'recommendation': 'Could not fetch earnings data',
                'source': None
            })
        if earnings_date is None:
            return jsonify({
                'ticker': ticker,
                'has_upcoming': False,
                'earnings_date': None,
                'days_until': None,
                'warning': None,
                'recommendation': 'No earnings date found',
                'source': None
            })

        # Convert to datetime if needed
        if hasattr(earnings_date, 'to_pydatetime'):
            earnings_date = earnings_date.to_pydatetime()
        elif isinstance(earnings_date, str):
            earnings_date = datetime.fromisoformat(earnings_date.replace('Z', '+00:00'))

        # Make timezone-naive in New York time (Day 123: convert, don't just strip)
        if hasattr(earnings_date, 'tzinfo') and earnings_date.tzinfo is not None:
            earnings_date = earnings_date.astimezone(MARKET_TZ).replace(tzinfo=None)

        # Day 123: calendar-day difference. `(earnings_date - datetime.now()).days`
        # was one short whenever the clock was past midnight and -1 on the day itself.
        days_until = calendar_days_until(earnings_date)

        # Determine warning status
        has_upcoming = 0 <= days_until <= warning_days

        warning = None
        recommendation = 'No event risk detected'

        if days_until < 0:
            recommendation = 'Earnings have passed - check recent news'
        elif days_until == 0:
            warning = '⚠️ EARNINGS TODAY'
            # Day 126 (Statement Audit): facts, not advice (the card shows numbers; the user decides)
            recommendation = 'Earnings are today. The price can gap in either direction at the report.'
        elif days_until <= 3:
            warning = f'⚠️ Earnings in {days_until} day{"s" if days_until > 1 else ""}'
            recommendation = f'Earnings are in {days_until} day{"s" if days_until > 1 else ""}. The price can gap in either direction at the report.'
        elif days_until <= warning_days:
            warning = f'📅 Earnings in {days_until} days'
            recommendation = f'Earnings are in {days_until} days. A position held through the report is exposed to its gap.'

        return jsonify({
            'ticker': ticker,
            'has_upcoming': has_upcoming,
            'earnings_date': earnings_date.strftime('%Y-%m-%d'),
            'days_until': days_until,
            'warning': warning,
            'recommendation': recommendation,
            'source': earnings_source
        })

    except Exception as e:
        print(f"Error fetching earnings for {ticker}: {e}")
        traceback.print_exc()
        # Day 61: Return 500 on error (not 200 with has_upcoming:false)
        # Frontend api.js catch block distinguishes error from "no earnings"
        return jsonify({
            'ticker': ticker,
            'error': f'Failed to fetch earnings: {str(e)}',
            'has_upcoming': None,
            'earnings_date': None,
            'days_until': None,
            'warning': None,
            'recommendation': None,
            'source': None
        }), 500


# ============================================
# SUPPORT & RESISTANCE ENDPOINT (Day 13)
# Day 15 Fix: Added proximity filter for actionable levels
# ============================================

@app.route('/api/sr/<ticker>', methods=['GET'])
def get_support_resistance(ticker):
    """
    Get Support & Resistance levels for a ticker
    
    Uses multi-method approach with failover:
    1. Pivot-based (primary) - Local highs/lows
    2. KMeans clustering (secondary) - Price bands
    3. Volume Profile (tertiary) - High-volume zones
    
    Day 15 Enhancement: Proximity filter ensures only actionable levels
    are used for trade setup (within 20% for support, 30% for resistance)
    
    Returns:
    - support: List of ACTIONABLE support levels (within range)
    - resistance: List of ACTIONABLE resistance levels (within range)
    - allSupport: All historical support levels (for reference)
    - allResistance: All historical resistance levels (for reference)
    - method: Which method was used (pivot/kmeans/volume_profile)
    - currentPrice: Current stock price (live: today's bar may still be forming)
    - meta.levelsPrice (simple engine, Day 140): the last completed close; sides, nearest zone and the 20%/30% window are placed around it
    - suggestedEntry: Nearest actionable support (the zone high), or the last COMPLETED close when it is already inside the nearest support zone (meta.entryBasis, Day 127)
    - suggestedStop: Below nearest support (stop loss)
    - suggestedTarget: Nearest actionable resistance (profit target)

    Day 126: two engines, picked by constants.SR_ENGINE, or per request with
    ?engine=simple|legacy (to preview the new one before switching).
      legacy — the description above (support_resistance.py).
      simple — simple_sr.py: swing highs/lows grouped into zones, nearest only,
               no projected levels. support/resistance hold the zone EDGE
               nearest price (support = zone high, resistance = zone low),
               nearest first; meta.zones has the full zones; meta.engine says
               which ran. levelScores / mtf / *Projected / pivotSelection /
               tradeViability are not sent on the simple engine.
    Both use sr_plan.trade_plan() for entry/stop/target/R:R.
    """
    engine = (request.args.get('engine') or SR_ENGINE).lower()
    if engine not in ('legacy', 'simple'):
        return jsonify({'error': f"Unknown engine '{engine}'", 'message': "Use 'legacy' or 'simple'"}), 400
    if engine == 'legacy' and not SR_ENGINE_AVAILABLE:
        return jsonify({
            'error': 'S&R Engine not available',
            'message': 'Place support_resistance.py in backend folder and install scikit-learn'
        }), 503
    if engine == 'simple' and not SIMPLE_SR_AVAILABLE:
        return jsonify({'error': 'Simple S&R engine not available'}), 503

    try:
        ticker = ticker.upper()
        print(f"🎯 Computing S&R levels for {ticker}...")
        
        # Day 51: Use DataProvider for OHLCV (cache-first + multi-source)
        hist = None
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                hist = dp.get_ohlcv(ticker, '2y')
            except Exception as e:
                print(f"⚠️ DataProvider S&R OHLCV failed for {ticker}: {e}")

        if hist is None:
            stock = yf.Ticker(ticker)
            hist = stock.history(period='2y')
            hist = split_adjust.fix_frame(hist, ticker)  # Day 126: direct-Yahoo fallback gets the same split fix

        if hist is None or hist.empty:
            return jsonify({'error': f'No data found for {ticker}'}), 404

        # Normalize columns to lowercase
        hist.columns = [c.lower() for c in hist.columns]

        # Get last 260 days (enough for S&R calculation)
        hist_data = hist.tail(260)

        # Day 126: the simple engine has its own minimum (60 completed bars,
        # checked inside simple_sr), so the legacy 150-bar rule applies to legacy only.
        if engine == 'legacy' and len(hist_data) < 150:
            return jsonify({
                'error': f'Insufficient data for {ticker}',
                'message': f'Need at least 150 bars, got {len(hist_data)}'
            }), 400

        # Prepare DataFrame for S&R engine (lowercase columns required)
        # Preserve the real DatetimeIndex (Day 107 audit fix) — without it,
        # _resample_to_weekly() can't tell this isn't a DatetimeIndex and
        # fabricates one via pd.date_range(freq='D'), producing MTF Confluence
        # weekly levels from fake calendar days instead of real trading weeks.
        df = pd.DataFrame({
            'open': hist_data['open'].values,
            'high': hist_data['high'].values,
            'low': hist_data['low'].values,
            'close': hist_data['close'].values,
            'volume': hist_data['volume'].values
        }, index=hist_data.index)

        # Get current price (live: the last bar may still be forming)
        current_price = float(df['close'].iloc[-1])
        # Completed bars only (levels, ADX, OBV, volume window). Day 140: the simple engine's levels are placed around the last completed close.
        df_done, _ = drop_forming_bar(df)
        _last_done_close = float(df_done['close'].iloc[-1]) if len(df_done) else float('nan')
        price_for_levels = current_price      # legacy engine: unchanged (live)

        # Compute S&R levels
        if engine == 'simple':
            # Full 2-year frame, not the 260-bar tail: 104 weekly bars need it
            # (Fable #3). Forming bar dropped inside; the last completed close picks the side (Day 140).
            price_for_levels = levels_price(_last_done_close, current_price)
            try:
                simple = compute_simple_sr(hist[['high', 'low', 'close']], current_price=price_for_levels)
            except SimpleSRError as e:
                print(f"   ⚠️ Simple S&R {ticker}: {e}")
                return jsonify({'error': f'Insufficient data for {ticker}', 'message': str(e)}), 400
            price_for_levels = simple['currentPrice']   # the price the engine really used (it falls back to its own close, so always a number)
            sr_levels = None
            sr_method = 'simple'
            atr_value = simple['atr']
            actionable_support = simple['support']
            actionable_resistance = simple['resistance']
            all_support_levels = simple['allSupport']
            all_resistance_levels = simple['allResistance']
        else:
            sr_levels = compute_sr_levels(df)
            simple = None
            sr_method = sr_levels.method
            atr_value = sr_levels.meta.get('atr')
            actionable_support, actionable_resistance = legacy_actionable(
                sr_levels.support, sr_levels.resistance, current_price,
                SUPPORT_PROXIMITY_PCT, RESISTANCE_PROXIMITY_PCT)
            all_support_levels = [round(s, 2) for s in sr_levels.support]
            all_resistance_levels = [round(r, 2) for r in sr_levels.resistance]

        # Day 87: Price Structure Phase 2 - HH/HL/LH/LL market structure
        market_structure = None
        if MARKET_STRUCTURE_AVAILABLE:
            try:
                market_structure = detect_market_structure(df)
            except Exception as e:
                print(f"⚠️ market structure detection failed for {ticker}: {e}")

        # Day 85: expose today's raw volume + day change % — already available
        # from the OHLCV frame fetched above, no extra provider call needed.
        # Lets the Nirmal/Master Framework curated watchlists (which bypass
        # TradingView's market-wide query, the usual source for these fields)
        # populate their Volume/Change columns for free.
        latest_volume = int(df['volume'].iloc[-1]) if len(df) >= 1 else None
        day_change_pct = None
        if len(df) >= 2:
            prev_close = float(df['close'].iloc[-2])
            if prev_close > 0:
                day_change_pct = round((current_price - prev_close) / prev_close * 100, 2)

        # ============================================
        # Day 39: Calculate ADX (trend strength) and 4H RSI (momentum)
        # Day 49: Added OBV (On-Balance Volume) for v4.9
        # ============================================
        # Day 126 (Statement Audit): ADX, OBV and the volume window use COMPLETED bars only, like the levels/ATR, /api/stock, SPY and /api/patterns.
        # Mid-session the forming bar moved ADX by 0.5-1.1 points and let a partial volume into OBV. currentPrice, change, the candle and today's
        # RVOL stay live on purpose (Day 85 watchlists, Day 116 candle read).
        adx_data = calculate_adx(
            pd.Series(df_done['high'].values),
            pd.Series(df_done['low'].values),
            pd.Series(df_done['close'].values)
        )

        rsi_4h_data = calculate_rsi_4h(ticker)

        # Daily RSI for comparison
        daily_rsi = calculate_rsi(pd.Series(df['close'].values))

        # Day 49 (v4.9): Calculate OBV for volume analysis
        # Day 126: is there real volume history? Counted on COMPLETED bars: at least MIN_VOLUME_BARS of the last VOLUME_BARS must have volume > 0
        # (NaN counts as missing). A fund whose provider reports 0 shares every day (SOXL.NE) otherwise printed "50.00x normal volume" from today's
        # partial bar over an average of zeros. Thin funds with a few real days fall under the same rule.
        _vol_window = df_done['volume'].tail(VOLUME_BARS)
        _days_with_volume = int((pd.to_numeric(_vol_window, errors='coerce') > 0).sum())
        volume_available = _days_with_volume >= MIN_VOLUME_BARS
        volume_meta = {'available': volume_available, 'daysWithVolume': _days_with_volume, 'windowBars': int(len(_vol_window))}
        if not volume_available:
            print(f"   ⚠️ S&R {ticker}: volume not usable ({_days_with_volume} of the last {len(_vol_window)} completed days have volume, need {MIN_VOLUME_BARS}); RVOL and OBV left empty")
            obv_data = None
        else:
            obv_data = calculate_obv(
                pd.Series(df_done['close'].values),
                pd.Series(df_done['volume'].values)
            )

        # Day 49 (v4.9): Calculate RVOL (Relative Volume) for display
        avg_volume_50 = df['volume'].tail(50).mean()
        current_volume = df['volume'].iloc[-1]
        # Day 123: no volume history -> None (was a made-up 1.0, "normal volume")
        rvol = round(float(current_volume / avg_volume_50), 2) if (volume_available and avg_volume_50 > 0) else None
        if rvol is None and volume_available:
            print(f"   ⚠️ S&R {ticker}: 50-day average volume is 0, RVOL left empty")
        rvol_display = None if rvol is None else (f"{rvol}x avg" if rvol >= 1.5 else f"{rvol}x")

        # Day 112: last-bar candle geometry — same OHLCV frame as rvol above, no
        # extra provider call (same precedent as the Day 85 volume/change fields,
        # "already available from the OHLCV frame fetched above"). closeLocation
        # is (close - low) / (high - low): 1.0 = closed at the high, 0.0 = closed
        # at the low. Plain arithmetic, not shared logic (breakout_detection.py
        # had a candle-quality gate until Day 125; its simple rules no longer
        # look at candle shape).
        last_high = float(df['high'].iloc[-1])
        last_low = float(df['low'].iloc[-1])
        last_open = float(df['open'].iloc[-1])
        _candle_range = last_high - last_low
        candle_meta = {
            'closeLocation': round((current_price - last_low) / _candle_range, 6) if _candle_range > 0 else None,   # Day 126: not rounded to 2 dp (the 0.25 / 0.75 thresholds compare it)
            'open': round(last_open, 2),
            'high': round(last_high, 2),
            'low': round(last_low, 2),
        }

        # Day 116: is the final bar today's still-forming one? See Section 5 of
        # docs/claude/design/VOLUME_EFFORT_VS_RESULT_PLAN_DAY116.md -- rvol above
        # is computed from df['volume'].iloc[-1] with no partial-bar guard, so
        # mid-session it reads roughly half its true value (measured: median
        # 0.45 vs 0.92 on the prior complete bar, 2026-09-15, 150-ticker sweep).
        # Additive: nothing existing changes here. currentPrice/volume/change
        # stay live (Nirmal/Master Framework watchlists rely on those being
        # today's actual numbers, Day 85). The frontend volume-narrative call
        # sites choose whether to read today's (possibly partial) meta.rvol/
        # candle or this prevBar block instead, based on barComplete.
        _last_bar_date = str(df.index[-1])[:10]
        bar_complete = not is_forming_bar(_last_bar_date)  # Day 123: shared helper, same rule
        candle_meta['barComplete'] = bar_complete
        candle_meta['date'] = _last_bar_date  # Day 123: so the UI never calls a past session "Today"

        prev_bar_meta = None
        if len(df) >= 3:
            _pv = float(df['volume'].iloc[-2])
            _pavg = df['volume'].iloc[-51:-1].mean() if len(df) >= 51 else df['volume'].iloc[:-1].mean()
            _pc = float(df['close'].iloc[-2])
            _ppc = float(df['close'].iloc[-3])
            _ph = float(df['high'].iloc[-2])
            _pl = float(df['low'].iloc[-2])
            _prange = _ph - _pl
            prev_bar_meta = {
                # When today's bar is still forming, df.iloc[-2] IS "the prior
                # complete session" -- same date candle_meta describes if
                # bar_complete were true. When today's bar is already complete,
                # df.iloc[-2] is the session BEFORE today, so date it explicitly
                # as df.index[-2] rather than reusing _last_bar_date.
                # Day 123: was `_last_bar_date if not bar_complete`, which labelled
                # yesterday's bar with today's date while today's bar was forming.
                # iloc[-2] is always the bar dated df.index[-2].
                'date': str(df.index[-2])[:10],
                'rvol': round(_pv / _pavg, 2) if (volume_available and _pavg > 0) else None,
                'changePct': round((_pc - _ppc) / _ppc * 100, 2) if _ppc > 0 else None,
                'closeLocation': round((_pc - _pl) / _prange, 6) if _prange > 0 else None,
                'open': round(float(df['open'].iloc[-2]), 2),
                'high': round(_ph, 2),
                'low': round(_pl, 2),
                'close': round(_pc, 2),
            }

        # ============================================
        # PROXIMITY FILTER (Day 15 Fix)
        # Filter S&R levels to actionable range for swing trading
        # Support: within 20% below current price
        # Resistance: within 30% above current price
        # This fixes the bug where ancient support levels (e.g., $85 on $256 stock)
        # were being suggested as entry points
        # ============================================
        # SUPPORT_PROXIMITY_PCT / RESISTANCE_PROXIMITY_PCT imported from constants.py
        # Day 126: the filter itself moved to sr_plan.legacy_actionable() (legacy
        # engine, above); the simple engine applies the same window to zone edges.
        support_floor = price_for_levels * (1 - SUPPORT_PROXIMITY_PCT)
        resistance_ceiling = price_for_levels * (1 + RESISTANCE_PROXIMITY_PCT)

        # Entry = nearest support (or the last completed close when it is inside that zone, plan_entry), stop = entry − 2×ATR (matches riskRewardCalc.js;
        # Day 123: no ATR -> no stop, never a made-up 3%), target = nearest
        # resistance, R:R. One function for both engines and the comparison script.
        # Day 127: when the last COMPLETED close is already inside the nearest support zone, the Buy is that close, not the zone's top (sr_plan.plan_entry)
        entry_override, entry_basis = plan_entry(simple['zones'] if simple is not None else None, _last_done_close)
        if entry_basis == 'zone_high' and not (_last_done_close == _last_done_close):
            print(f"   ⚠️ S&R {ticker}: last completed close is NaN, Buy left at the zone high")
        plan = trade_plan(actionable_support, actionable_resistance, atr_value, entry_override=entry_override)
        suggested_entry = plan['entry']
        suggested_stop = plan['stop']
        suggested_target = plan['target']
        risk_reward = plan['riskReward']
        if suggested_entry is not None and suggested_stop is None:
            print(f"   ⚠️ S&R {ticker}: ATR unavailable, suggestedStop left empty")

        actionable_support_levels = [round(s, 2) for s in actionable_support]
        actionable_resistance_levels = [round(r, 2) for r in actionable_resistance]
        
        response = {
            'ticker': ticker,
            'currentPrice': round(current_price, 2),
            'volume': latest_volume,
            'change': day_change_pct,
            'method': sr_method,
            'support': actionable_support_levels,        # Only actionable levels
            'resistance': actionable_resistance_levels,  # Only actionable levels
            'allSupport': all_support_levels,            # All historical levels (for reference)
            'allResistance': all_resistance_levels,      # All historical levels (for reference)
            'suggestedEntry': suggested_entry,
            'suggestedStop': suggested_stop,
            'suggestedTarget': suggested_target,
            'riskReward': risk_reward,
            'dataPoints': len(df),
            'timestamp': datetime.now().isoformat(),
            'meta': {
                'engine': engine,  # Day 126: 'legacy' | 'simple'
                'methodUsed': sr_method,
                'supportCount': len(actionable_support_levels),
                'resistanceCount': len(actionable_resistance_levels),
                'allSupportCount': len(all_support_levels),
                'allResistanceCount': len(all_resistance_levels),
                'atr': atr_value,
                'proximityFilter': {
                    'supportFloor': round(support_floor, 2),
                    'resistanceCeiling': round(resistance_ceiling, 2),
                    'supportPct': SUPPORT_PROXIMITY_PCT,
                    'resistancePct': RESISTANCE_PROXIMITY_PCT
                },
                # Day 87: Price Structure Phase 2 - HH/HL/LH/LL structure
                'marketStructure': market_structure,
                # Day 39: Add trend strength and momentum indicators
                'adx': adx_data,
                'volume': volume_meta,  # Day 126: {available, daysWithVolume, windowBars}
                'rsi_4h': rsi_4h_data,
                'rsi_daily': daily_rsi,
                # Day 49 (v4.9): Add OBV and RVOL for enhanced volume analysis
                'obv': obv_data,
                'rvol': rvol,
                'rvol_display': rvol_display,
                'candle': candle_meta,  # Day 112; +barComplete Day 116
                'prevBar': prev_bar_meta  # Day 116 — last COMPLETE bar, for display when barComplete is false
            }
        }
        
        if engine == 'legacy':
            response['meta'].update({
                # Day 112: which pivot selection produced these levels ("nearest"
                # post-GR53-fix, "extreme" on the rollback flag). null for the
                # agglomerative/kmeans/volume-profile paths.
                'pivotSelection': sr_levels.meta.get('selection'),
                'resistanceProjected': sr_levels.meta.get('resistance_projected', False),
                'supportProjected': sr_levels.meta.get('support_projected', False),
                'tradeViability': sr_levels.meta.get('trade_viability'),
                # Day 33: Add MTF confluence data
                'mtf': sr_levels.meta.get('mtf'),
                # Day 72: Expose touch counts per level (for Price Structure card)
                'levelScores': sr_levels.meta.get('level_scores', {}),
                'entryBasis': entry_basis,   # Day 127: the legacy engine has no zones: 'nearest_support'
            })
        else:
            # Day 126: simple engine. Zones in the window, nearest first; the two
            # used for the plan carry nearest: true. No projected levels exist.
            response['meta'].update({
                'zones': simple['zones'],
                'levelsPrice': simple['currentPrice'],   # Day 140: the price the zones were placed around (the last completed close)
                'entryBasis': entry_basis,   # Day 127: 'last_close_inside_zone' | 'zone_high' | 'nearest_support' (legacy)
                'high52w': simple['high52w'],
                'nearHigh52w': simple['nearHigh52w'],
                'confirmedThrough': simple['confirmedThrough'],
                'droppedFormingBar': simple['droppedFormingBar'],
            })

        print(f"✅ S&R for {ticker}: {sr_method} method")
        print(f"   All Support: {all_support_levels} | Actionable: {actionable_support_levels}")
        print(f"   All Resistance: {all_resistance_levels} | Actionable: {actionable_resistance_levels}")
        print(f"   Entry: {suggested_entry}, Stop: {suggested_stop}, Target: {suggested_target}")
        if not actionable_support_levels:
            print(f"   ⚠️ No actionable support within {SUPPORT_PROXIMITY_PCT*100}% of current price")
        if not actionable_resistance_levels:
            print(f"   ⚠️ No actionable resistance within {RESISTANCE_PROXIMITY_PCT*100}% of current price")
        if sr_levels is not None and sr_levels.meta.get('resistance_projected'):
            print(f"   ⚠️ Resistance levels are PROJECTED (ATR-based)")
        
        return jsonify(response)
        
    except SRFailure as e:
        print(f"S&R calculation failed for {ticker}: {e}")
        return jsonify({'error': str(e)}), 400
        
    except Exception as e:
        print(f"Error computing S&R for {ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# PATTERN DETECTION ENDPOINT (Day 44 - v4.2)
# Detects VCP, Cup & Handle, Flat Base patterns
# ============================================

@app.route('/api/patterns/<ticker>', methods=['GET'])
def get_patterns(ticker):
    """
    Detect chart patterns for a ticker.

    Patterns detected:
    1. VCP (Volatility Contraction Pattern) - Mark Minervini
    2. Cup and Handle - William O'Neil
    3. Flat Base - Consolidation after uptrend

    Also includes Minervini's Trend Template check (8 criteria).

    Returns:
    - patterns: {vcp, cup_handle, flat_base} with detection results
    - summary: Patterns detected, best pattern, confidence
    - trend_template: Minervini's 8 criteria check
    """
    if not PATTERN_DETECTION_AVAILABLE:
        return jsonify({
            'error': 'Pattern Detection not available',
            'message': 'Place pattern_detection.py in backend folder'
        }), 503

    try:
        ticker = ticker.upper()
        print(f"📊 Detecting patterns for {ticker}...")

        # Day 51: Use DataProvider for OHLCV (cache-first + multi-source)
        hist = None
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                hist = dp.get_ohlcv(ticker, '2y')
            except Exception as e:
                print(f"⚠️ DataProvider patterns OHLCV failed for {ticker}: {e}")

        if hist is None:
            stock = yf.Ticker(ticker)
            hist = stock.history(period='2y')
            hist = split_adjust.fix_frame(hist, ticker)  # Day 126: direct-Yahoo fallback gets the same split fix

        if hist is None or hist.empty:
            return jsonify({'error': f'No data found for {ticker}'}), 404

        # Day 126: completed bars only, so the trend checks match the "last close" shown on the page
        hist, _pat_dropped = drop_forming_bar(hist)
        if hist is None or hist.empty:
            return jsonify({'error': f'No completed trading day yet for {ticker}'}), 404

        # Normalize to lowercase
        hist = hist.copy()
        hist.columns = [c.lower() for c in hist.columns]

        if len(hist) < 100:
            return jsonify({
                'error': f'Insufficient data for {ticker}',
                'message': f'Need at least 100 bars, got {len(hist)}'
            }), 400

        # Prepare DataFrame for pattern detection (needs capitalized columns)
        df = pd.DataFrame({
            'Open': hist['open'].values,
            'High': hist['high'].values,
            'Low': hist['low'].values,
            'Close': hist['close'].values,
            'Volume': hist['volume'].values
        }, index=hist.index)

        # Run pattern detection
        results = detect_patterns(df)

        # Add ticker info to response
        results['ticker'] = ticker
        results['data_points'] = len(df)

        # Log summary
        patterns_found = results['summary']['patterns_detected']
        print(f"   ✅ Patterns detected: {patterns_found if patterns_found else 'None'}")
        if results['trend_template']:
            tt_score = results['trend_template']['criteria_met']
            print(f"   📈 Trend Template: {tt_score}/8 criteria met")
        else:
            # Day 123: check_trend_template() needs 252 bars and returns None
            # below that; the frontend shows "under 1 year of history".
            print(f"   ⚠️ Trend Template {ticker}: not computed ({len(df)} bars, needs 252)")

        return jsonify(results)

    except Exception as e:
        print(f"Error detecting patterns for {ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# TRADINGVIEW SCREENER ENDPOINT (Day 11 / Fixed Day 20)
# Batch scanning for trading opportunities
# ============================================

@app.route('/api/scan/tradingview', methods=['GET'])
def scan_tradingview():
    """
    Scan for trading opportunities using TradingView screener.
    
    Day 20 Fix v3: Filter by exchange to exclude OTC stocks
    """
    if not TRADINGVIEW_AVAILABLE:
        return jsonify({
            'error': 'TradingView Screener not available',
            'message': 'Install with: pip install tradingview-screener'
        }), 503
    
    try:
        strategy = request.args.get('strategy', 'reddit').lower()
        limit = int(request.args.get('limit', 50))
        market_index = request.args.get('market_index', 'all').lower()

        # Supported index filters (verified working index names)
        INDEX_MAP = {
            'sp500': 'SYML:SP;SPX',
            'nasdaq100': 'SYML:NASDAQ;NDX',
            'dow30': 'SYML:DJ;DJI',
            'tsx60': 'SYML:TSX;TX60',         # Day 59: Canadian TSX 60
        }

        # Canadian market identifiers
        CANADIAN_MARKETS = {'tsx60', 'canada'}

        is_canadian = market_index in CANADIAN_MARKETS

        print(f"🔍 TradingView Scan: strategy={strategy}, limit={limit}, market_index={market_index}")

        # Build query — use set_index for index filtering, set_markets for market
        # Day 59 fix: Canada scanner doesn't support index_components_market_pages preset,
        # so for tsx60 use set_index ONLY (america scanner handles TSX indices fine).
        # For 'canada' (all Canadian), use set_markets('canada') without set_index.
        query = Query()
        if market_index in INDEX_MAP:
            query = query.set_index(INDEX_MAP[market_index])
        elif market_index == 'canada':
            query = query.set_markets('canada')
        else:
            query = query.set_markets('america')

        # Determine valid exchanges for filtering
        CANADIAN_EXCHANGES = ['TSX', 'TSXV', 'NEO']
        US_EXCHANGES = ['NYSE', 'NASDAQ', 'AMEX']
        valid_exchanges = CANADIAN_EXCHANGES if is_canadian else US_EXCHANGES

        query = query.select('name', 'close', 'volume', 'market_cap_basic',
                    'price_52_week_high', 'price_52_week_low',
                    'SMA50', 'SMA200', 'RSI', 'relative_volume_10d_calc',
                    'sector', 'change', 'exchange',
                    'ADX', 'EMA10', 'EMA21', 'Perf.Y',
                    'average_volume_10d_calc'
        )
        
        # Day 21 Fix: Consolidate ALL filters into single .where() call
        # Multiple .where() calls may replace filters instead of appending in v3.0.0
        # This was causing the exchange filter to be lost, returning OTC stocks
        
        # Strategy-specific filters - ALL filters in ONE .where() call
        # Day 59: Uses valid_exchanges (US or Canadian) based on market_index
        if strategy == 'reddit':
            query = query.where(
                col('exchange').isin(valid_exchanges),
                col('market_cap_basic') >= 2_000_000_000,
                col('relative_volume_10d_calc') >= 1.5,
                col('close') > col('SMA50'),
                col('SMA50') > col('SMA200')
            )
        elif strategy == 'minervini':
            query = query.where(
                col('exchange').isin(valid_exchanges),
                col('market_cap_basic') >= 10_000_000_000,
                col('close') > col('SMA50'),
                col('SMA50') > col('SMA200'),
                col('change|1W') >= 0,
                col('change|1M') >= 0
            )
        elif strategy == 'momentum':
            query = query.where(
                col('exchange').isin(valid_exchanges),
                col('market_cap_basic') >= 1_000_000_000,
                col('close') > col('SMA50'),
                col('SMA50') > col('SMA200'),
                col('RSI') >= 50,
                col('RSI') <= 75
            )
        elif strategy == 'value':
            query = query.where(
                col('exchange').isin(valid_exchanges),
                col('market_cap_basic') >= 5_000_000_000,
                col('close') > col('SMA200'),
                col('RSI') <= 60
            )
        elif strategy == 'best':
            # Day 55: Redesigned to match backtested Config C criteria (v4.16)
            # Config C: 238 trades, 53.78% WR, PF 1.61, Sharpe 0.85, p=0.002
            # Note: "within 25% of 52W high" applied as post-filter (col() doesn't support arithmetic)
            # Day 81: query construction moved to scan_queries.build_best_query()
            # so the automated paper-trading engine (paper_trading/live_signals.py)
            # uses this EXACT same query — one implementation, not two (Golden Rule 19).
            query, _ = scan_queries.build_best_query(limit=limit, market_index=market_index)
        elif strategy == 'breakout':
            # Day 87: Breakout Enhancement Plan Phase 1 ("Near Breakout" preset).
            # Stage-2 stocks approaching/crossing new 52W-high territory —
            # gives the pattern-detection engine better raw material than
            # scanning the whole market. The 8%-from-52W-high and $5M ADV
            # filters can't be expressed as col() arithmetic (TradingView
            # gotcha — col() objects don't support arithmetic), so they're
            # applied as post-filters in scan_queries.parse_candidates().
            query = query.where(
                col('exchange').isin(valid_exchanges),
                col('market_cap_basic') >= 2_000_000_000,
                col('close') > 10,
                col('close') > col('SMA50'),
                col('SMA50') > col('SMA200'),
                col('RSI') >= 50,
                col('RSI') <= 70,
                col('ADX') >= 20
            )
        else:
            return jsonify({'error': f'Unknown strategy: {strategy}'}), 400

        # Day 83 fix (Task A1): 'best' already set its own ADX-desc order_by +
        # limit inside build_best_query() — order_by() REPLACES rather than
        # adds to a prior sort, so applying this unconditionally here silently
        # overrode it with a different sort, meaning the Scan tab and the
        # paper-trading engine (which calls build_best_query() directly) could
        # end up looking at two different top-N candidate sets whenever more
        # than `limit` candidates qualified. Only the other strategies need
        # this default sort applied.
        if strategy == 'breakout':
            # Fetch a wider net before the 8%-from-52W-high post-filter prunes
            # most of it — that filter can't be pushed into the query itself
            # (col() arithmetic gotcha), so limiting to `limit` here first
            # would starve the post-filter of candidates.
            query = query.order_by('relative_volume_10d_calc', ascending=False)
            query = query.limit(max(limit * 6, 300))
        elif strategy != 'best':
            query = query.order_by('relative_volume_10d_calc', ascending=False)
            query = query.limit(limit)

        # Execute
        count, results = query.get_scanner_data()

        # Day 83 fix (Task B1): use the shared parser (scan_queries.py) instead
        # of a second hand-maintained copy of the same junk-ticker filters —
        # this is what backend/paper_trading/live_signals.py already uses, so
        # there's exactly one implementation of "what counts as a candidate."
        candidates = scan_queries.parse_candidates(results, is_canadian, strategy=strategy)
        if strategy == 'breakout':
            candidates = candidates[:limit]

        print(f"✅ TradingView Scan complete: {len(candidates)} candidates from {count} matches")
        
        return jsonify({
            'strategy': strategy,
            'marketIndex': market_index,
            'totalMatches': count,
            'returned': len(candidates),
            'candidates': candidates,
            'timestamp': datetime.now().isoformat()
        })
        
    except Exception as e:
        print(f"❌ TradingView scan error: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500



@app.route('/api/scan/strategies', methods=['GET'])
def get_scan_strategies():
    """Return available scan strategies."""
    return jsonify({
        'strategies': [
            {
                'id': 'reddit',
                'name': 'Reddit Style',
                'description': 'Mid-cap+, high relative volume, momentum stocks'
            },
            {
                'id': 'minervini',
                # Session 28 audit fix (Jul 2026): this preset only checks 2 of
                # Minervini's real 8-criteria Trend Template (cap>=$10B,
                # close>SMA50>SMA200, 1W/1M change>=0) — it previously claimed
                # "Minervini SEPA"/"Stage 2 uptrend" pedigree the calculation
                # never earned. The full, correct 8-criteria implementation
                # already exists in pattern_detection.py's check_trend_template()
                # (used by 'best' below) — this preset is its own thing, not a
                # cheaper substitute, so it gets its own accurate name instead.
                'name': 'Large-Cap Momentum Filter',
                'description': 'Large-cap ($10B+) stocks above rising SMA50/SMA200 with positive 1W/1M momentum'
            },
            {
                'id': 'momentum',
                'name': 'Momentum',
                'description': 'Sustainable gains, RSI 50-75 (not overbought)'
            },
            {
                'id': 'value',
                'name': 'Value',
                'description': 'Quality stocks above 200 SMA at fair RSI levels'
            },
            {
                'id': 'best',
                'name': 'Best Candidates',
                'description': 'Stage 2 + ADX≥20 + RSI 50-70 + EMA momentum — backtested Config C criteria'
            },
            {
                'id': 'breakout',
                'name': 'Near Breakout',
                'description': 'Stage 2 stocks within 8% of 52-week high — candidates approaching a pivot'
            }
        ]
    })




# ============================================
# VALIDATION ENGINE ENDPOINTS (Day 15)
# ============================================

@app.route('/api/validation/run', methods=['POST'])
def run_validation():
    """
    Run validation suite for specified tickers.
    
    Request body (optional):
    {
        "tickers": ["AAPL", "NVDA", "JPM", "MU", "COST"]
    }
    """
    if not VALIDATION_AVAILABLE:
        return jsonify({
            'error': 'Validation Engine not available',
            'message': 'Ensure validation/ folder exists with all required files'
        }), 503
    
    try:
        data = request.get_json() or {}
        tickers = data.get('tickers', ['AAPL', 'NVDA', 'JPM', 'MU', 'COST'])
        
        print(f"🔍 Running validation for: {tickers}")
        
        engine = ValidationEngine(tickers=tickers)
        report = engine.run_validation()
        
        result = {
            'run_id': report.run_id,
            'timestamp': report.timestamp,
            'tickers': report.tickers,
            'overall_pass_rate': report.overall_pass_rate,
            'summary': report.summary,
            'ticker_results': []
        }
        
        for tv in report.ticker_results:
            tv_dict = {
                'ticker': tv.ticker,
                'overall_status': tv.overall_status.value,
                'pass_count': tv.pass_count,
                'fail_count': tv.fail_count,
                'warning_count': tv.warning_count,
                'results': []
            }
            for r in tv.results:
                tv_dict['results'].append({
                    'metric': r.metric,
                    'our_value': r.our_value,
                    'external_value': r.external_value,
                    'external_source': r.external_source,
                    'variance_pct': r.variance_pct,
                    'tolerance_pct': r.tolerance_pct,
                    'status': r.status.value,
                    'notes': r.notes
                })
            result['ticker_results'].append(tv_dict)
        
        return jsonify(result)
        
    except Exception as e:
        print(f"❌ Validation error: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/validation/results', methods=['GET'])
def get_validation_results():
    """Get the latest validation results."""
    if not VALIDATION_AVAILABLE:
        return jsonify({'error': 'Validation Engine not available'}), 503
    
    try:
        results_dir = os.path.join(os.path.dirname(__file__), 'validation_results')
        run_id = request.args.get('run_id')
        
        if run_id:
            filepath = os.path.join(results_dir, f'validation_{run_id}.json')
        else:
            if not os.path.exists(results_dir):
                return jsonify({'error': 'No validation results found'}), 404
            
            files = [f for f in os.listdir(results_dir) if f.startswith('validation_') and f.endswith('.json')]
            if not files:
                return jsonify({'error': 'No validation results found'}), 404
            
            files.sort(reverse=True)
            filepath = os.path.join(results_dir, files[0])
        
        if not os.path.exists(filepath):
            return jsonify({'error': 'Validation results not found'}), 404
        
        with open(filepath, 'r') as f:
            results = json.load(f)
        
        return jsonify(results)
        
    except Exception as e:
        print(f"❌ Error fetching validation results: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/validation/history', methods=['GET'])
def get_validation_history():
    """Get list of all validation runs."""
    if not VALIDATION_AVAILABLE:
        return jsonify({'error': 'Validation Engine not available'}), 503
    
    try:
        results_dir = os.path.join(os.path.dirname(__file__), 'validation_results')
        
        if not os.path.exists(results_dir):
            return jsonify({'runs': []})
        
        limit = int(request.args.get('limit', 10))
        
        files = [f for f in os.listdir(results_dir) if f.startswith('validation_') and f.endswith('.json')]
        files.sort(reverse=True)
        files = files[:limit]
        
        runs = []
        for filename in files:
            filepath = os.path.join(results_dir, filename)
            with open(filepath, 'r') as f:
                data = json.load(f)
                runs.append({
                    'run_id': data['run_id'],
                    'timestamp': data['timestamp'],
                    'overall_pass_rate': data['overall_pass_rate'],
                    'summary': data['summary']
                })
        
        return jsonify({'runs': runs})
        
    except Exception as e:
        print(f"❌ Error fetching validation history: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================
# SECTOR ROTATION (Day 58 - v4.19)
# ============================================

# GICS Sector → SPDR ETF mapping
SECTOR_ETF_MAP = {
    # gics list covers: GICS names (yfinance), TradingView screener field values
    # TradingView uses SIC-based names, NOT GICS — both sets listed to ensure mapping works
    'XLK': {'name': 'Technology', 'gics': [
        'Technology', 'Information Technology',                   # GICS / yfinance
        'Electronic Technology', 'Technology Services',           # TradingView
    ]},
    'XLF': {'name': 'Financials', 'gics': [
        'Financial Services', 'Financials', 'Financial',          # GICS / yfinance
        'Finance', 'Financial Conglomerates', 'Investment Trusts/Mutual Funds',  # TradingView
    ]},
    'XLV': {'name': 'Health Care', 'gics': [
        'Healthcare', 'Health Care',                              # GICS / yfinance
        'Health Technology', 'Health Services',                   # TradingView
    ]},
    'XLI': {'name': 'Industrials', 'gics': [
        'Industrials', 'Industrial Goods',                        # GICS / yfinance
        'Producer Manufacturing', 'Industrial Services',          # TradingView
        'Transportation', 'Aerospace & Defense',                  # TradingView
    ]},
    'XLY': {'name': 'Consumer Discretionary', 'gics': [
        'Consumer Cyclical', 'Consumer Discretionary',            # GICS / yfinance
        'Consumer Durables', 'Consumer Services', 'Retail Trade', # TradingView
        'Apparel/Footwear', 'Auto Parts: O.E.M.',                 # TradingView
    ]},
    'XLP': {'name': 'Consumer Staples', 'gics': [
        'Consumer Defensive', 'Consumer Staples',                 # GICS / yfinance
        'Consumer Non-Durables', 'Food Distribution',             # TradingView
        'Food: Specialty/Candy',                                  # TradingView
    ]},
    'XLE': {'name': 'Energy', 'gics': [
        'Energy',                                                 # GICS / yfinance
        'Energy Minerals', 'Oil Refining/Marketing',              # TradingView
        'Oil/Gas Services',                                       # TradingView
    ]},
    'XLB': {'name': 'Materials', 'gics': [
        'Basic Materials', 'Materials',                           # GICS / yfinance
        'Non-Energy Minerals', 'Process Industries',              # TradingView
        'Basic Industries',                                       # TradingView
    ]},
    'XLU': {'name': 'Utilities', 'gics': [
        'Utilities',                                              # GICS / yfinance + TradingView
        'Electric Utilities', 'Gas Distribution',                 # TradingView
    ]},
    'XLRE': {'name': 'Real Estate', 'gics': [
        'Real Estate',                                            # GICS / yfinance + TradingView
    ]},
    'XLC': {'name': 'Communication Services', 'gics': [
        'Communication Services',                                 # GICS / yfinance
        'Communications', 'Publishing/Radio/TV',                  # TradingView
        'Movies/Entertainment',                                   # TradingView
    ]},
}

# Reverse mapping: yfinance sector string → ETF ticker
GICS_TO_ETF = {}
for etf, info in SECTOR_ETF_MAP.items():
    for gics_name in info['gics']:
        GICS_TO_ETF[gics_name] = etf


def compute_rs_ratio_and_quadrant(target_aligned, spy_aligned, momentum_lookback=None):
    """RS-Ratio / RS-Momentum / Quadrant for one ETF vs SPY, RRG style.

    Thin wrapper over rrg.compute_rrg() (the ONE formula: weekly closes, JdK-style
    approximation, see rrg.py). Shared by get_sector_rotation(), the size strip and
    get_sub_industry_rotation() (Golden Rules 21 / 59).

    Returns (rs_ratio, rs_momentum, quadrant): ratio centred on 100, momentum
    centred on 0 (STA's convention; a cut at 0 equals the standard cut at 100).
    `momentum_lookback` is kept only so old callers don't break; it is ignored.
    Raises ValueError when there is too little history.
    """
    r = compute_rrg(target_aligned, spy_aligned)
    return r['rs_ratio'], r['rs_momentum'], r['quadrant']


@app.route('/api/sectors/rotation', methods=['GET'])
def get_sector_rotation():
    """
    Get sector rotation data for all 11 SPDR sector ETFs.
    Calculates Relative Strength vs SPY and determines RRG quadrant.
    Cached per trading day (SQLite market_cache, expires at next market close).

    Returns:
    - sectors: Array of {etf, name, rsRatio, rsMomentum, quadrant, weekChange, monthChange}
    - mapping: GICS sector name → ETF ticker (for matching stocks to their sector)
    """
    # read before anything else: if the cache is cleared while this request runs, its answer must not be saved
    generation = cache_manager.market_generation() if SQLITE_CACHE_AVAILABLE else None
    try:
        # Check cache first (expires at next market close)
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_market('SECTOR_ROTATION')
            if cached and cached.get('rrgVersion') == RRG_CACHE_VERSION:
                print("📦 Sector rotation cache HIT")
                cached['cached'] = True
                return jsonify(cached)

        period = request.args.get('period', '2y')  # weekly RRG needs ~36+ weeks of warm-up

        print("🔄 Fetching fresh sector rotation data (11 ETFs)...")

        # Download SPY + all 11 sector ETFs + 3 size ETFs in one batch
        etf_tickers = list(SECTOR_ETF_MAP.keys())
        size_etfs = ['QQQ', 'MDY', 'IWM']
        all_tickers = ['SPY'] + etf_tickers + size_etfs

        # Use yfinance batch download for efficiency
        data = yf.download(all_tickers, period=period, progress=False, group_by='ticker')

        if data is None or data.empty:
            return jsonify({'error': 'Failed to download sector ETF data'}), 500

        # Handle both single and multi-ticker column formats
        # yf.download with multiple tickers returns MultiIndex columns: (ticker, field)
        spy_close = data['SPY']['Close'].dropna()

        if len(spy_close) < 20:
            return jsonify({'error': 'Insufficient SPY data'}), 500

        sectors = []
        missing = []        # funds that could not be shown, with a plain reason (never dropped silently)
        fund_closes = {}    # raw series, for the data-date facts
        for etf in etf_tickers:
            def _skip(reason, etf=etf):
                missing.append({'etf': etf, 'name': SECTOR_ETF_MAP[etf]['name'], 'group': 'sector', 'reason': reason})
                print(f"⚠️ Sector rotation: {etf} not shown ({reason})")
            try:
                if etf not in data.columns.get_level_values(0):
                    _skip(rotation_status.NO_PRICES)
                    continue
                etf_close = data[etf]['Close'].dropna()
                if len(etf_close) == 0:
                    _skip(rotation_status.NO_PRICES)
                    continue
                fund_closes[etf] = etf_close
                if len(etf_close) < 20:
                    _skip(rotation_status.TOO_SHORT)
                    continue

                # Align dates
                common_idx = spy_close.index.intersection(etf_close.index)
                if len(common_idx) < 20:
                    _skip(rotation_status.TOO_SHORT)
                    continue

                spy_aligned = spy_close.loc[common_idx]
                etf_aligned = etf_close.loc[common_idx]

                rrg = compute_rrg(etf_aligned, spy_aligned)
                rs_ratio, rs_momentum, quadrant = rrg['rs_ratio'], rrg['rs_momentum'], rrg['quadrant']

                # Price changes for context
                current_price = round(float(etf_aligned.iloc[-1]), 2)
                week_change = session_change(etf_aligned, 5)     # 5 trading days
                month_change = session_change(etf_aligned, 21)   # 21 trading days

                sectors.append({
                    'etf': etf,
                    'name': SECTOR_ETF_MAP[etf]['name'],
                    'price': current_price,
                    'rsRatio': rs_ratio,
                    'rsMomentum': rs_momentum,
                    'quadrant': quadrant,
                    'tail': rrg['tail'],
                    'thinHistory': rrg['thin'],
                    'weekChange': week_change,
                    'monthChange': month_change,
                    **rotation_status.row_dates(etf_close, spy_close),
                })

            except Exception as e:
                print(f"⚠️ Error processing {etf}: {e}")
                _skip(rotation_status.reason_for(e))
                continue

        if not sectors:
            reasons = ', '.join(sorted({m['reason'] for m in missing}))
            return jsonify({'error': f'No sector fund could be loaded ({reasons})'}), 500

        # Sort by RS Ratio descending (strongest first)
        sectors.sort(key=lambda x: x['rsRatio'], reverse=True)

        # Add rank
        for i, s in enumerate(sectors):
            s['rank'] = i + 1

        # Size rotation: QQQ (large-growth), MDY (mid), IWM (small) vs SPY
        SIZE_ETF_NAMES = {'QQQ': 'Large Cap Growth', 'MDY': 'Mid Cap', 'IWM': 'Small Cap (R2000)'}
        size_rotation = []
        for etf in size_etfs:
            def _skip(reason, etf=etf):
                missing.append({'etf': etf, 'name': SIZE_ETF_NAMES[etf], 'group': 'size', 'reason': reason})
                print(f"⚠️ Sector rotation: size fund {etf} not shown ({reason})")
            try:
                if etf not in data.columns.get_level_values(0):
                    _skip(rotation_status.NO_PRICES)
                    continue
                etf_close = data[etf]['Close'].dropna()
                if len(etf_close) == 0:
                    _skip(rotation_status.NO_PRICES)
                    continue
                fund_closes[etf] = etf_close
                if len(etf_close) < 20:
                    _skip(rotation_status.TOO_SHORT)
                    continue
                common_idx = spy_close.index.intersection(etf_close.index)
                if len(common_idx) < 20:
                    _skip(rotation_status.TOO_SHORT)
                    continue
                spy_al = spy_close.loc[common_idx]
                etf_al = etf_close.loc[common_idx]
                # Same shared RRG formula as the sectors above (one formula, one place)
                rs_ratio, rs_momentum, size_quad = compute_rs_ratio_and_quadrant(etf_al, spy_al)
                size_rotation.append({
                    'etf': etf,
                    'name': SIZE_ETF_NAMES[etf],
                    'rsRatio': rs_ratio,
                    'rsMomentum': rs_momentum,
                    'quadrant': size_quad,
                    **rotation_status.row_dates(etf_close, spy_close),
                })
            except Exception as e:
                print(f"⚠️ Error processing size ETF {etf}: {e}")
                _skip(rotation_status.reason_for(e))

        # Size rotation signal: compare IWM vs QQQ RS Ratio (large vs small only —
        # MDY/mid-cap is not part of this specific comparison, see momentumNote()
        # in SectorRotationTab.jsx for the 3-way momentum read)
        SIZE_SIGNAL_GAP = 1.0  # RS-Ratio points (RRG scale: ratios mostly sit 97-103)
        size_signal = 'Neutral'
        size_signal_detail = 'Large vs. small caps — no clear tilt'
        iwm = next((s for s in size_rotation if s['etf'] == 'IWM'), None)
        qqq = next((s for s in size_rotation if s['etf'] == 'QQQ'), None)
        if iwm and qqq:
            diff = iwm['rsRatio'] - qqq['rsRatio']
            if diff >= SIZE_SIGNAL_GAP:
                size_signal = 'Risk-On'
                size_signal_detail = 'Small caps outperforming — risk appetite elevated'
            elif diff <= -SIZE_SIGNAL_GAP:
                size_signal = 'Risk-Off'
                size_signal_detail = 'Large caps favored — defensive posture'

        # Macro alignment — connects this tab's sector rotation to the Context
        # tab's macro regime read, so a user doesn't have to manually
        # cross-reference two tabs to ask "does the macro backdrop support
        # today's rotation?" (Day 92, user-requested). Best-effort and
        # non-fatal: reuses the same FRED-cached cycles/econ engines the
        # Context tab already calls (6h TTL — no new Alpha Vantage or
        # yfinance calls beyond what this endpoint already makes).
        # Deliberately NOT calling /api/context/<ticker>, which would burn
        # Alpha Vantage's news quota on a placeholder ticker every time this
        # cache goes cold.
        macro_alignment = None
        macro_alignment_status = None
        try:
            cycles_json = get_cycles_endpoint().get_json()
            econ_json = get_econ_endpoint().get_json()
            all_regimes = (
                [c['regime'] for c in cycles_json.get('cards', [])] +
                [c['regime'] for c in econ_json.get('cards', [])]
            )
            overall_regime, _, _, _ = compute_overall_regime(all_regimes)
            leading_count = sum(1 for s in sectors if s['quadrant'] == 'Leading')
            plural = 's' if leading_count != 1 else ''

            if overall_regime == 'FAVORABLE' and leading_count > 0:
                macro_alignment_status = 'aligned'
                macro_alignment = (
                    f'Macro backdrop is FAVORABLE and {leading_count} sector{plural} leading '
                    f'— the regime supports this rotation.'
                )
            elif overall_regime == 'ADVERSE' and leading_count > 0:
                macro_alignment_status = 'cross_current'
                macro_alignment = (
                    f'{leading_count} sector{plural} leading on price strength, but the macro '
                    f'backdrop is ADVERSE — sector momentum is running ahead of the fundamentals.'
                )
            else:
                macro_alignment_status = 'neutral'
                macro_alignment = (
                    f'Macro backdrop is {overall_regime} — neither confirming nor contradicting '
                    f'the current sector picture.'
                )
        except Exception as e:
            print(f"⚠️ macro_alignment computation failed (non-fatal, sector rotation continues): {e}")

        response = {
            'sectors': sectors,
            'rrgVersion': RRG_CACHE_VERSION,
            'sectorCount': len(sectors),
            'mapping': GICS_TO_ETF,
            'size_rotation': size_rotation,
            'size_signal': size_signal,
            'size_signal_detail': size_signal_detail,
            'macro_alignment': macro_alignment,
            'macro_alignment_status': macro_alignment_status,
            'missing': missing,
            'dataStatus': rotation_status.list_status(sectors + size_rotation, spy_close, fund_closes,
                                                      datetime.now(MARKET_TZ)),
            'timestamp': datetime.now().isoformat(),
            'period': period,
        }

        # Cache until next market close; shorter when a fund failed or the list holds today's unfinished day
        if SQLITE_CACHE_AVAILABLE:
            retry = rotation_status.retry_needed([m['reason'] for m in missing])
            cache_manager.set_cached_market('SECTOR_ROTATION', response,
                                            max_minutes=rotation_status.RETRY_MINUTES if retry else None,
                                            not_past_today_close=response['dataStatus']['unfinished'],
                                            generation=generation)
            print(f"💾 Sector rotation cached ({len(sectors)} sectors{', short: a fund failed' if retry else ''})")

        return jsonify(response)

    except Exception as e:
        print(f"Error fetching sector rotation: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/sectors/sub-industry', methods=['GET'])
def get_sub_industry_rotation():
    """
    Sub-industry theme cluster RS-ratio/momentum/quadrant — one level below the
    11 broad GICS sectors above (Day 100+, "Sub-Industry Watch"). Same RS-ratio
    formula as get_sector_rotation() (compute_rs_ratio_and_quadrant() — DRY,
    not a second implementation), applied to the curated proxy ETFs (SUB_INDUSTRY_CLUSTERS
    in sub_industry_clusters.py) that fill a real gap: STA's broad-sector read is
    too coarse to show a genuinely sector-specific move (e.g. a semis-only
    selloff shows up there only as a soft "XLK: Weakening").

    Uses the multi-provider orchestrator (TwelveData -> yfinance -> Tradier)
    per ticker rather than a single yfinance batch download, since several of
    these proxies (e.g. DRAM, a young memory-sector ETF) aren't reliably on
    the earlier tiers and need Tradier's fallback coverage.

    Cached per trading day, same convention as /api/sectors/rotation.
    """
    # read before anything else: if the cache is cleared while this request runs, its answer must not be saved
    generation = cache_manager.market_generation() if SQLITE_CACHE_AVAILABLE else None
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_market('SUB_INDUSTRY_ROTATION')
            if cached and cached.get('rrgVersion') == RRG_CACHE_VERSION:
                print("📦 Sub-industry rotation cache HIT")
                cached['cached'] = True
                return jsonify(cached)

        if not DATA_PROVIDER_AVAILABLE:
            return jsonify({'error': 'Data provider unavailable'}), 503

        period = request.args.get('period', '2y')  # weekly RRG needs ~36+ weeks of warm-up
        print(f"🔄 Fetching fresh sub-industry rotation data ({len(SUB_INDUSTRY_CLUSTERS)} clusters)...")

        dp = get_data_provider()

        saved = {}          # symbols served from an expired saved copy because every source failed
        fund_closes = {}    # raw series, for the data-date facts

        def _note_saved(symbol, df):
            attrs = getattr(df, 'attrs', None) or {}     # read before df['close']: a column does not keep them
            if attrs.get('served_from') == 'stale_cache':
                saved[symbol] = attrs.get('cached_at')

        try:
            spy_df = dp.get_ohlcv('SPY', period=period)
            _note_saved('SPY', spy_df)
            spy_close = spy_df['close'].dropna()
            # Day 52 gotcha, hit again here: this endpoint calls the orchestrator
            # per-ticker across 22 tickers in one request, which can trip
            # TwelveData's rate limiter partway through (Golden Rule 25) and fall
            # through to yfinance for the remaining proxies. TwelveData returns a
            # tz-naive index, yfinance a tz-aware one (America/New_York) — mixing
            # them makes .index.intersection() silently return zero rows instead
            # of erroring. Normalize to tz-naive once, at the boundary, for every
            # series before it's ever aligned against another.
            if spy_close.index.tz is not None:
                spy_close.index = spy_close.index.tz_localize(None)
        except Exception as e:
            print(f"⚠️ Sub-industry rotation: SPY fetch failed: {e}")
            return jsonify({'error': f'Failed to fetch SPY data: {rotation_status.FETCH_FAILED}'}), 500

        if len(spy_close) < 20:
            return jsonify({'error': 'Insufficient SPY data'}), 500

        clusters = []
        # Clusters whose proxy is one of the 11 broad sector ETFs (e.g. two clusters both
        # use XLK) are still computed, because the sub-industry pullback screener reads
        # them, but flagged `coveredBySector` so the Sectors tab does not repeat a sector
        # row (Day 126).
        covered_by_sectors = []
        for cluster_name, info in SUB_INDUSTRY_CLUSTERS.items():
            proxy = info['proxy']
            covered = proxy in SECTOR_ETF_MAP
            if covered:
                covered_by_sectors.append({'cluster': cluster_name, 'etf': proxy})
            fetched = False
            try:
                proxy_df = dp.get_ohlcv(proxy, period=period)
                _note_saved(proxy, proxy_df)
                proxy_close = proxy_df['close'].dropna()
                fetched = True
                if proxy_close.index.tz is not None:
                    proxy_close.index = proxy_close.index.tz_localize(None)
                fund_closes[proxy] = proxy_close

                if len(proxy_close) < 20:
                    raise TooShortError(f"only {len(proxy_close)} bars")

                common_idx = spy_close.index.intersection(proxy_close.index)
                if len(common_idx) < 20:
                    raise TooShortError(f"only {len(common_idx)} bars aligned with SPY")

                spy_aligned = spy_close.loc[common_idx]
                proxy_aligned = proxy_close.loc[common_idx]

                rrg = compute_rrg(proxy_aligned, spy_aligned)
                rs_ratio, rs_momentum, quadrant = rrg['rs_ratio'], rrg['rs_momentum'], rrg['quadrant']
                usable_days = len(common_idx)

                clusters.append({
                    'cluster': cluster_name,
                    'proxy': proxy,
                    'tickers': info['tickers'],
                    'rsRatio': rs_ratio,
                    'rsMomentum': rs_momentum,
                    'quadrant': quadrant,
                    'coveredBySector': covered,
                    'tail': rrg['tail'],
                    'shortHistory': rrg['thin'],
                    'usableDays': usable_days,
                    'weeks': rrg['weeks'],
                    'error': None,
                    'retryable': False,
                    **rotation_status.row_dates(proxy_close, spy_close),
                })
            except Exception as e:
                # a plain reason on screen; the provider's own text only in the log
                reason = rotation_status.reason_for(e) if fetched else rotation_status.FETCH_FAILED
                clusters.append({
                    'cluster': cluster_name,
                    'proxy': proxy,
                    'tickers': info['tickers'],
                    'rsRatio': None,
                    'rsMomentum': None,
                    'quadrant': None,
                    'coveredBySector': covered,
                    'tail': None,
                    'shortHistory': None,
                    'usableDays': None,
                    'error': reason,
                    'retryable': reason in rotation_status.RETRYABLE,
                    'asOf': None, 'finishedAsOf': None, 'unfinished': False,
                })
                print(f"⚠️ Error processing sub-industry cluster {cluster_name} ({proxy}): {e}")

        no_proxy_clusters = [
            {'cluster': name, 'tickers': info['tickers']}
            for name, info in NO_PROXY_CLUSTERS.items()
        ]

        response = {
            'clusters': clusters,
            'rrgVersion': RRG_CACHE_VERSION,
            'clusterCount': len(clusters),
            'coveredBySectors': covered_by_sectors,
            'noProxyClusters': no_proxy_clusters,
            # dates describe the rows the page shows; saved copies are counted for every proxy
            'dataStatus': rotation_status.list_status([c for c in clusters if not c['coveredBySector']], spy_close,
                                                      fund_closes, datetime.now(MARKET_TZ), saved=saved),
            'timestamp': datetime.now().isoformat(),
            'period': period,
        }

        if SQLITE_CACHE_AVAILABLE:
            retry = rotation_status.retry_needed([c['error'] for c in clusters if c['error']], saved)
            cache_manager.set_cached_market('SUB_INDUSTRY_ROTATION', response,
                                            max_minutes=rotation_status.RETRY_MINUTES if retry else None,
                                            not_past_today_close=any(c['unfinished'] for c in clusters),
                                            generation=generation)
            print(f"💾 Sub-industry rotation cached ({len(clusters)} clusters{', short: a fetch failed' if retry else ''})")

        return jsonify(response)

    except Exception as e:
        print(f"Error fetching sub-industry rotation: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


def _srps_true_rs(close_series, spy_close):
    """
    True RS: (1+stock_return)/(1+SPY_return) over SRPS_RS_LOOKBACK_DAYS,
    aligned on common trading days. Shared by the sector-level
    (get_srps_pullback_screen) and sub-industry-level
    (get_sub_industry_pullback_screen) SRPS screeners — Golden Rule 21,
    do not fork this a second time.
    """
    common_idx = spy_close.index.intersection(close_series.index)
    if len(common_idx) < SRPS_RS_LOOKBACK_DAYS + 1:
        return None
    window_idx = common_idx[-(SRPS_RS_LOOKBACK_DAYS + 1):]
    stock_ret = close_series.loc[window_idx].iloc[-1] / close_series.loc[window_idx].iloc[0] - 1
    spy_ret = spy_close.loc[window_idx].iloc[-1] / spy_close.loc[window_idx].iloc[0] - 1
    return (1 + stock_ret) / (1 + spy_ret)


def _srps_evaluate_candidate(ticker, df, rs_val, dp):
    """
    Apply SRPS Rules 3/4/6 (pullback-zone/trend/RS/volume, stop-distance
    sanity, earnings warning) to one already-RS-ranked candidate. Returns a
    qualifying candidate dict, or None if it fails any check. Shared by the
    sector-level and sub-industry-level SRPS screeners — Golden Rule 21,
    do not fork this a second time.
    """
    close = df['close'].dropna()
    high = df['high'].dropna()
    low = df['low'].dropna()
    volume = df['volume'].dropna()
    if len(close) < 200:
        return None

    ema21 = close.ewm(span=21, adjust=False).mean().iloc[-1]
    sma200 = close.rolling(200).mean().iloc[-1]
    avgvol20 = volume.rolling(20).mean().iloc[-1]
    last_close = close.iloc[-1]
    last_volume = volume.iloc[-1]

    in_pullback_zone = SRPS_EMA_PULLBACK_LOW * ema21 <= last_close <= SRPS_EMA_PULLBACK_HIGH * ema21
    above_sma200 = last_close > sma200
    rs_ok = rs_val >= SRPS_RS_FLOOR
    volume_below_avg = last_volume < avgvol20
    if not (in_pullback_zone and above_sma200 and rs_ok and volume_below_avg):
        return None

    # ATR(20), Wilder's smoothing — same formula as
    # backend/backtest/trade_simulator.py's calculate_atr_series()
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr20 = tr.ewm(alpha=1 / 20, min_periods=20).mean().iloc[-1]
    swing_low_10 = low.rolling(SRPS_SWING_LOW_LOOKBACK).min().shift(1).iloc[-1]
    if pd.isna(atr20) or pd.isna(swing_low_10):
        return None

    stop_price = max(last_close - atr20, swing_low_10)
    stop_pct = (last_close - stop_price) / last_close
    if stop_pct > SRPS_STOP_MAX_PCT or stop_pct < SRPS_STOP_MIN_PCT:
        return None

    risk_per_share = last_close - stop_price
    target_price = last_close + SRPS_TARGET_R_MULTIPLE * risk_per_share

    earnings_warning = None
    days_until_earnings = None
    try:
        earnings = dp.get_earnings(ticker)
        if earnings and earnings.earnings_date:
            days_until_earnings = calendar_days_until(earnings.earnings_date)  # Day 123: NY calendar days
            if 0 <= days_until_earnings <= SRPS_EARNINGS_EXCLUSION_DAYS:
                earnings_warning = f"Earnings in {days_until_earnings}d — Rule 6 would exclude this"
    except Exception:
        pass

    return {
        'ticker': ticker,
        'rsRatio': round(float(rs_val), 3),
        'price': round(float(last_close), 2),
        'stopPrice': round(float(stop_price), 2),
        'targetPrice': round(float(target_price), 2),
        'riskPct': round(float(stop_pct) * 100, 2),
        'volumeVsAvg20d': round(float(last_volume / avgvol20), 2) if avgvol20 else None,
        'daysUntilEarnings': days_until_earnings,
        'earningsWarning': earnings_warning,
    }


@app.route('/api/sectors/pullback-screen', methods=['GET'])
def get_srps_pullback_screen():
    """
    SRPS (Sector Rotation Pullback System) discretionary screener (Day 102).

    NOT a forward-test track and NOT the automated paper-trading engine.
    SRPS's mechanical rule set was fully backtested (survivorship-free,
    400 tickers, 2020-2025 — backend/backtest/srps_gate1_backtest.py) and
    FAILED its own pre-registered bar: 34.1% win rate vs. a required >45%,
    Profit Factor 1.177 vs. a required >1.2. Per the design doc's own
    rule, it does not get built as a live automated track.

    This endpoint repurposes the same rule logic (Rules 1-4: regime gate,
    sector-quadrant gate, pullback-zone/trend/RS/volume, stop-distance
    sanity) as a pure INFORMATIONAL SCREEN — surfacing candidates that
    match the mechanical criteria for a human to apply their own judgment
    to (regime read, news, catalysts) before deciding anything. No ledger,
    no automated entry/exit, no forward-test count. Same category as the
    MR Signal Card / Price Structure Card: informational, not prescriptive.

    Rule 5 (exit) isn't relevant here — this screens for entries only, not
    a position to manage. Rule 6 (earnings) IS applied here, unlike the
    historical backtest — live earnings-calendar data actually exists
    (dp.get_earnings()), so there's no reason to skip it live.

    Cached per trading day, same convention as /api/sectors/rotation.
    """
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_market('SRPS_PULLBACK_SCREEN')
            if cached:
                print("📦 SRPS pullback screen cache HIT")
                cached['cached'] = True
                return jsonify(cached)

        if not DATA_PROVIDER_AVAILABLE:
            return jsonify({'error': 'Data provider unavailable'}), 503

        dp = get_data_provider()
        print("🔄 Fetching fresh SRPS pullback screen...")

        # Rule 1: market regime (SPY vs 200-SMA)
        try:
            spy_df = dp.get_ohlcv('SPY', period='1y')
            spy_close = spy_df['close'].dropna()
            if spy_close.index.tz is not None:
                spy_close.index = spy_close.index.tz_localize(None)
        except Exception as e:
            return jsonify({'error': f'Failed to fetch SPY data: {e}'}), 500
        if len(spy_close) < 200:
            return jsonify({'error': 'Insufficient SPY data'}), 500

        spy_sma200 = spy_close.rolling(200).mean().iloc[-1]
        spy_last = spy_close.iloc[-1]
        regime_ok = bool(spy_last > spy_sma200)

        # Current sector quadrants — reuse get_sector_rotation()'s own
        # cached computation directly (same process, same Flask app) so
        # this doesn't re-fetch all 11 ETFs a second time.
        sector_response = get_sector_rotation()
        sector_data = sector_response.get_json() if hasattr(sector_response, 'get_json') else sector_response[0].get_json()
        improving_sectors_sorted = sorted(
            [s for s in sector_data.get('sectors', []) if s.get('quadrant') == 'Improving'],
            key=lambda s: s.get('rsRatio', 0), reverse=True)

        # Day 102 three-pass review finding: an unbounded loop over every
        # Improving sector fans out to LIVE_CANDIDATE_LIMIT per-ticker
        # orchestrator calls EACH — live-checked against the trailing
        # 12-month quadrant history (sector_quadrant_history.py's output):
        # 8-9 sectors were simultaneously Improving on 9 separate days this
        # past year, not a hypothetical. Uncapped, that's up to ~9x8=72
        # OHLCV calls plus ~27 earnings calls in ONE synchronous request —
        # same "loop the orchestrator per-ticker across many tickers in one
        # request" shape Golden Rule 25/40 already flagged elsewhere,
        # bounded there by a measured limit, not a guess. Capping here too,
        # rather than leaving it open-ended on the assumption a bad day
        # won't happen — it demonstrably does, ~4x/year.
        MAX_SECTORS_PER_REQUEST = 6
        sectors_capped_from = None
        if len(improving_sectors_sorted) > MAX_SECTORS_PER_REQUEST:
            sectors_capped_from = len(improving_sectors_sorted)
            improving_sectors_sorted = improving_sectors_sorted[:MAX_SECTORS_PER_REQUEST]
        improving_etfs = [s['etf'] for s in improving_sectors_sorted]

        LIVE_CANDIDATE_LIMIT = 8  # capped pre-filter before per-ticker OHLCV fetch — Golden Rule 25/40 territory (looping the orchestrator per-ticker across many tickers in one request)

        results_by_sector = []
        for etf in improving_etfs:
            info = SECTOR_ETF_MAP[etf]
            if etf == 'XLRE':
                query, is_canadian = scan_queries.build_sector_query(
                    scan_queries.REAL_ESTATE_TV_INDUSTRY_VALUES, limit=LIVE_CANDIDATE_LIMIT, field='industry')
            elif etf == 'XLC':
                query, is_canadian = scan_queries.build_sector_query(
                    tickers=scan_queries.XLC_OVERRIDE_TICKERS, limit=LIVE_CANDIDATE_LIMIT)
            else:
                query, is_canadian = scan_queries.build_sector_query(info['gics'], limit=LIVE_CANDIDATE_LIMIT)

            try:
                count, raw = query.get_scanner_data()
                candidates = scan_queries.parse_candidates(raw, is_canadian, strategy='sector')
            except Exception as e:
                results_by_sector.append({'etf': etf, 'sector': info['name'], 'error': str(e), 'candidates': []})
                continue

            ranked = []
            for c in candidates:
                ticker = c['ticker']
                try:
                    df = dp.get_ohlcv(ticker, period='1y')
                    # Three-pass review finding: normalizing tz on a LOCAL
                    # `close` copy (the old code) never touched `df` itself
                    # — the qualifying-candidates loop below re-extracts
                    # close/high/low/volume from this SAME `df` a second
                    # time, so that normalization was silently discarded
                    # and only ever applied to the throwaway RS-ranking
                    # copy. Not a live bug today (Rule 3/4's checks below
                    # are self-contained, no cross-alignment against
                    # spy_close needed there), but exactly the kind of
                    # "timezone assumption that silently drifts" this
                    # review is meant to catch before it becomes one.
                    # Normalize `df` itself, once, so every later
                    # extraction from it is consistent.
                    if df.index.tz is not None:
                        df.index = df.index.tz_localize(None)
                    close = df['close'].dropna()
                    if len(close) < 200:
                        continue
                    rs = _srps_true_rs(close, spy_close)
                    if rs is None:
                        continue
                    ranked.append((ticker, rs, df))
                except Exception:
                    continue
            ranked.sort(key=lambda x: x[1], reverse=True)
            top3 = ranked[:3]

            qualifying = []
            for ticker, rs_val, df in top3:
                candidate = _srps_evaluate_candidate(ticker, df, rs_val, dp)
                if candidate:
                    qualifying.append(candidate)

            results_by_sector.append({
                'etf': etf, 'sector': info['name'],
                'quadrant': 'Improving', 'error': None,
                'candidates': qualifying,
            })

        response = {
            'regimeOk': regime_ok,
            'regimeMessage': (
                'SPY above 200-SMA — Rule 1 regime gate open' if regime_ok
                else 'SPY below 200-SMA — mechanical Rule 1 says stand aside; candidates below are shown anyway for context'
            ),
            'spyClose': round(float(spy_last), 2),
            'spySma200': round(float(spy_sma200), 2),
            'improvingSectorCount': len(improving_etfs),
            'sectorsCappedFrom': sectors_capped_from,  # non-null only when more than MAX_SECTORS_PER_REQUEST sectors were Improving — surfaced, not silently dropped
            'sectors': results_by_sector,
            'disclaimer': (
                "Informational screen only — SRPS's mechanical backtest (2020-2025, "
                "survivorship-free) failed its own pre-registered bar (34.1% win rate, "
                "PF 1.177, both below the required minimum). This is not a buy signal "
                "and not an automated forward-test track. Apply your own judgment "
                "(regime, news, catalysts) before acting on anything shown here."
            ),
            'timestamp': datetime.now().isoformat(),
        }

        if SQLITE_CACHE_AVAILABLE:
            cache_manager.set_cached_market('SRPS_PULLBACK_SCREEN', response)
            print(f"💾 SRPS pullback screen cached ({len(improving_etfs)} improving sectors)")

        return jsonify(response)

    except Exception as e:
        print(f"Error fetching SRPS pullback screen: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/sectors/sub-industry-pullback-screen', methods=['GET'])
def get_sub_industry_pullback_screen():
    """
    SRPS pullback screener, applied to the 21 Sub-Industry Watch theme
    clusters (Day 100+) instead of the 11 broad GICS sectors — user-requested
    extension, built after positive discretionary experience with the
    sector-level version. Same Rules 1/3/4/6 as /api/sectors/pullback-screen,
    shared via _srps_true_rs()/_srps_evaluate_candidate() (Golden Rule 21 —
    not a second implementation of the same rule logic).

    Two things the sub-industry universe forces that the sector-level version
    didn't have to deal with, both explicit user calls:
    - Candidate sourcing: no TradingView scanner field exists to query a
      thematic cluster like "Nuclear/Uranium" the way build_sector_query()
      queries a real GICS sector — reuses each cluster's own hand-curated
      `tickers` list from sub_industry_clusters.py instead (previously
      documented there as "informational context only, not currently used
      to drive any calculation" — this is the first thing that actually
      queries them).
    - Proxy-only clusters (Gold Miners/GDX, Biotech/XBI — the proxy ETF IS
      the theme, empty `tickers` list): screened directly on the proxy ETF
      itself rather than silently skipped, so 2 of 21 clusters don't vanish
      with no indication (the "silent fallbacks are invisible lies" pattern
      this project avoids elsewhere).
    Two overlapping clusters (Communication Services/XLC, Energy/XLE) mostly
    duplicate the broad screener's own XLC/XLE output — included anyway
    (user's call) since their curated lists surface a couple of names
    (TMUS/NFLX, OXY/TRP) the broad TradingView query doesn't.

    IMPORTANT — one honest gap vs. the sector-level version: that one at
    least ran through a real, pre-registered mechanical backtest before
    shipping as a screener (and failed it — Gate 1, 34.1% WR / PF 1.177).
    This sub-industry version has NOT been separately backtested at all —
    it's the already-failed rule set applied to an even-finer, entirely
    untested universe. The disclaimer below says this explicitly; don't
    let this endpoint's existence imply any validation happened.

    Cached per trading day, same convention as /api/sectors/rotation.
    """
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_market('SRPS_SUB_INDUSTRY_PULLBACK_SCREEN')
            if cached:
                print("📦 SRPS sub-industry pullback screen cache HIT")
                cached['cached'] = True
                return jsonify(cached)

        if not DATA_PROVIDER_AVAILABLE:
            return jsonify({'error': 'Data provider unavailable'}), 503

        dp = get_data_provider()
        print("🔄 Fetching fresh SRPS sub-industry pullback screen...")

        # Rule 1: market regime (SPY vs 200-SMA) — identical to the sector-level screener
        try:
            spy_df = dp.get_ohlcv('SPY', period='1y')
            spy_close = spy_df['close'].dropna()
            if spy_close.index.tz is not None:
                spy_close.index = spy_close.index.tz_localize(None)
        except Exception as e:
            return jsonify({'error': f'Failed to fetch SPY data: {e}'}), 500
        if len(spy_close) < 200:
            return jsonify({'error': 'Insufficient SPY data'}), 500

        spy_sma200 = spy_close.rolling(200).mean().iloc[-1]
        spy_last = spy_close.iloc[-1]
        regime_ok = bool(spy_last > spy_sma200)

        # Current sub-industry cluster quadrants — reuse
        # get_sub_industry_rotation()'s own cached computation directly, same
        # pattern as the sector-level screener reusing get_sector_rotation().
        subind_response = get_sub_industry_rotation()
        subind_data = subind_response.get_json() if hasattr(subind_response, 'get_json') else subind_response[0].get_json()
        improving_clusters_sorted = sorted(
            [c for c in subind_data.get('clusters', []) if c.get('quadrant') == 'Improving'],
            key=lambda c: c.get('rsRatio', 0), reverse=True)

        # Same Golden Rule 25/40 fan-out safety as the sector-level screener's
        # MAX_SECTORS_PER_REQUEST — not separately measured against a
        # historical sub-industry quadrant replay (no such tool exists yet;
        # building one would be its own Gate-0-style project). A conservative
        # cap chosen from the same reasoning instead: most of these 21
        # clusters' curated ticker lists are small (1-8 tickers, vs. the
        # sector version's TradingView-query LIVE_CANDIDATE_LIMIT of 8 per
        # sector), so a slightly higher cluster cap than the sector version's
        # 6 stays in the same total-fetch ballpark. Revisit if live use shows
        # it's too restrictive, or still too slow.
        MAX_CLUSTERS_PER_REQUEST = 8
        clusters_capped_from = None
        if len(improving_clusters_sorted) > MAX_CLUSTERS_PER_REQUEST:
            clusters_capped_from = len(improving_clusters_sorted)
            improving_clusters_sorted = improving_clusters_sorted[:MAX_CLUSTERS_PER_REQUEST]

        # Per-cluster candidate cap — Semis alone has 16 curated tickers,
        # above the sector-level screener's own per-sector TradingView-query
        # cap of 8 (LIVE_CANDIDATE_LIMIT there). Same Golden Rule 25/40
        # fan-out reasoning as MAX_CLUSTERS_PER_REQUEST above, just applied
        # one level deeper — without this, a worst case of 8 large Improving
        # clusters could fan out to well over 100 OHLCV calls in one request.
        LIVE_CANDIDATE_LIMIT = 8

        results_by_cluster = []
        for cluster in improving_clusters_sorted:
            cluster_name = cluster['cluster']
            proxy = cluster['proxy']
            info = SUB_INDUSTRY_CLUSTERS[cluster_name]
            # Candidate tickers: the cluster's own curated list, or the proxy
            # ETF itself when the list is empty ("the proxy IS the theme" —
            # Gold Miners/GDX, Biotech/XBI). User's explicit call.
            candidate_tickers = (info['tickers'] or [proxy])[:LIVE_CANDIDATE_LIMIT]

            ranked = []
            for ticker in candidate_tickers:
                try:
                    df = dp.get_ohlcv(ticker, period='1y')
                    if df.index.tz is not None:
                        df.index = df.index.tz_localize(None)
                    close = df['close'].dropna()
                    if len(close) < 200:
                        continue
                    rs = _srps_true_rs(close, spy_close)
                    if rs is None:
                        continue
                    ranked.append((ticker, rs, df))
                except Exception:
                    continue
            ranked.sort(key=lambda x: x[1], reverse=True)
            top3 = ranked[:3]

            qualifying = []
            for ticker, rs_val, df in top3:
                candidate = _srps_evaluate_candidate(ticker, df, rs_val, dp)
                if candidate:
                    qualifying.append(candidate)

            results_by_cluster.append({
                'cluster': cluster_name, 'proxy': proxy,
                'quadrant': 'Improving', 'error': None,
                'candidates': qualifying,
            })

        response = {
            'regimeOk': regime_ok,
            'regimeMessage': (
                'SPY above 200-SMA — Rule 1 regime gate open' if regime_ok
                else 'SPY below 200-SMA — mechanical Rule 1 says stand aside; candidates below are shown anyway for context'
            ),
            'spyClose': round(float(spy_last), 2),
            'spySma200': round(float(spy_sma200), 2),
            'improvingClusterCount': len(improving_clusters_sorted),
            'clustersCappedFrom': clusters_capped_from,  # non-null only when more than MAX_CLUSTERS_PER_REQUEST clusters were Improving — surfaced, not silently dropped
            'clusters': results_by_cluster,
            'disclaimer': (
                "Informational screen only — this applies the same SRPS mechanical "
                "rule set that already FAILED its own pre-registered backtest at the "
                "broad-sector level (34.1% win rate, PF 1.177, both below the required "
                "minimum) to a finer sub-industry universe that has NOT been separately "
                "backtested at all. This is not a buy signal and not an automated "
                "forward-test track. Apply your own judgment (regime, news, catalysts) "
                "before acting on anything shown here."
            ),
            'timestamp': datetime.now().isoformat(),
        }

        if SQLITE_CACHE_AVAILABLE:
            cache_manager.set_cached_market('SRPS_SUB_INDUSTRY_PULLBACK_SCREEN', response)
            print(f"💾 SRPS sub-industry pullback screen cached ({len(improving_clusters_sorted)} improving clusters)")

        return jsonify(response)

    except Exception as e:
        print(f"Error fetching SRPS sub-industry pullback screen: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# CONTEXT TAB ENGINES (Day 62, v4.24)
# Additive modules — Core STA engine is FROZEN.
# ============================================

try:
    import cycles_engine
    import econ_engine
    import news_engine
    CONTEXT_AVAILABLE = True
    print("✅ Context Tab engines loaded (cycles, econ, news)")
except ImportError as e:
    CONTEXT_AVAILABLE = False
    print(f"⚠️ Context Tab engines not available: {e}")

try:
    import market_phase_engine
    MARKET_PHASE_AVAILABLE = True
    print("✅ Market Phase engine loaded (N4, Day 87)")
except ImportError as e:
    MARKET_PHASE_AVAILABLE = False
    print(f"⚠️ Market Phase engine not available: {e}")


@app.route('/api/market/phase')
def get_market_phase_endpoint():
    """
    N4: Market Phase synthesis (Day 76 research, Day 87 build).
    Classifies current market conditions into one of 5 phases (Bull Rally /
    Late Bull / Distribution / Correction / Recovery) from SPY trend + VIX
    level, with breadth/sector leadership as supporting context.
    Purely informational — zero impact on verdict/scoring. Cached per
    trading day, same pattern as /api/sectors/rotation.
    """
    if not MARKET_PHASE_AVAILABLE:
        return jsonify({'error': 'Market Phase engine not available'}), 503
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_market('MARKET_PHASE')
            if cached:
                cached['cached'] = True
                return jsonify(cached)

        data = market_phase_engine.get_market_phase()
        if 'error' in data:
            return jsonify(data), 500

        data['cached'] = False
        if SQLITE_CACHE_AVAILABLE:
            cache_manager.set_cached_market('MARKET_PHASE', data)
        return jsonify(data)
    except Exception as e:
        print(f"Error in /api/market/phase: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/cycles')
def get_cycles_endpoint():
    """Returns 6 calendar/yield cycle cards. Cached 6h."""
    if not CONTEXT_AVAILABLE:
        return jsonify({'error': 'Context engines not available'}), 503
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_cycles()
            if cached:
                return jsonify({**cached, 'from_cache': True})
        data = cycles_engine.get_cycles()
        if SQLITE_CACHE_AVAILABLE:
            cache_manager.set_cached_cycles(data, ttl_hours=6)
        return jsonify({**data, 'from_cache': False})
    except Exception as e:
        print(f"Error in /api/cycles: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/econ')
def get_econ_endpoint():
    """Returns 4 economic indicator cards. Cached 6h."""
    if not CONTEXT_AVAILABLE:
        return jsonify({'error': 'Context engines not available'}), 503
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_econ()
            if cached:
                return jsonify({**cached, 'from_cache': True})
        data = econ_engine.get_econ()
        if SQLITE_CACHE_AVAILABLE:
            cache_manager.set_cached_econ(data, ttl_hours=6)
        return jsonify({**data, 'from_cache': False})
    except Exception as e:
        print(f"Error in /api/econ: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/news/<ticker>')
def get_news_endpoint(ticker):
    """Returns news sentiment + short interest for ticker. Cached 4h."""
    if not CONTEXT_AVAILABLE:
        return jsonify({'error': 'Context engines not available'}), 503
    ticker = ticker.upper()
    try:
        if SQLITE_CACHE_AVAILABLE:
            cached = cache_manager.get_cached_news(ticker)
            if cached:
                return jsonify({**cached, 'from_cache': True})
        data = news_engine.get_news(ticker)
        if SQLITE_CACHE_AVAILABLE:
            cache_manager.set_cached_news(ticker, data, ttl_hours=4)
        return jsonify({**data, 'from_cache': False})
    except Exception as e:
        print(f"Error in /api/news/{ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


def compute_overall_regime(all_regimes):
    """Shared regime-aggregation logic — used by /api/context/<ticker> and
    the Sectors tab's macro-alignment note (get_sector_rotation()), so the
    two tabs can't silently compute "the macro regime" two different ways.
    all_regimes: list of 'FAVORABLE'/'NEUTRAL'/'ADVERSE' strings.
    Returns (overall_regime, favorable, neutral, adverse)."""
    favorable = sum(1 for r in all_regimes if r == 'FAVORABLE')
    adverse = sum(1 for r in all_regimes if r == 'ADVERSE')
    neutral = len(all_regimes) - favorable - adverse

    if adverse >= 4:
        overall_regime = 'ADVERSE'
    elif adverse >= 2 or favorable < 5:
        overall_regime = 'NEUTRAL'
    else:
        overall_regime = 'FAVORABLE'

    return overall_regime, favorable, neutral, adverse


@app.route('/api/context/<ticker>')
def get_context_endpoint(ticker):
    """Aggregates cycles + econ + news. Computes overall_regime + options_block."""
    if not CONTEXT_AVAILABLE:
        return jsonify({'error': 'Context engines not available'}), 503
    ticker = ticker.upper()
    # Day 107 audit fix: ContextTab.jsx's mount-time load (no ticker selected
    # yet) was calling this route with a placeholder 'SPY' ticker just to get
    # cycles/econ/regime data, unconditionally burning an Alpha Vantage news
    # credit for news that was then discarded — the exact quota-burn pattern
    # already diagnosed and avoided elsewhere in this file (see the Day 92
    # comment near get_sector_rotation()'s macro_alignment computation).
    # Separately, ContextTab.jsx's dedicated `loadNews(ticker)` already fetches
    # news independently whenever a real ticker IS selected, so this route's
    # own news fetch was also a redundant second call in that case. news=null
    # is default; ContextTab.jsx never reads this route's news field anymore.
    skip_news = request.args.get('skip_news', 'false').lower() == 'true'
    try:
        # Fetch cycles/econ (each uses its own cache internally); news only
        # when explicitly requested (skip_news=false, the pre-existing default
        # for any caller that still wants the bundled response).
        cycles_resp = get_cycles_endpoint()
        econ_resp = get_econ_endpoint()

        cycles = cycles_resp.get_json()
        econ = econ_resp.get_json()
        news = None
        if not skip_news:
            news_resp = get_news_endpoint(ticker)
            news = news_resp.get_json()

        # Compute overall regime across all 10 indicators (6 cycles + 4 econ)
        all_regimes = (
            [c['regime'] for c in cycles.get('cards', [])] +
            [c['regime'] for c in econ.get('cards', [])]
        )
        overall_regime, favorable, neutral, adverse = compute_overall_regime(all_regimes)

        return jsonify({
            'ticker': ticker,
            'overall_regime': overall_regime,
            'regime_counts': {'favorable': favorable, 'neutral': neutral, 'adverse': adverse},
            'total_indicators': len(all_regimes),
            'options_block': cycles.get('options_block', {'has_options_block': False, 'reason': None}),
            'cycles': cycles,
            'econ': econ,
            'news': news,
        })
    except Exception as e:
        print(f"Error in /api/context/{ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# PAPER TRADING STATUS + MANUAL TRIGGER (Day 87)
# Surfaces the automated paper-trading ledger (backend/paper_trading/,
# built Day 81) in the UI. Read-only status + a manual "force run" for
# when the scheduled launchd job misses a day (laptop asleep at 16:30 CT).
# No changes to the engine itself or any trading logic.
# ============================================

try:
    from paper_trading import ledger as pt_ledger
    from paper_trading.daily_job import run_daily_job
    PAPER_TRADING_AVAILABLE = True
    print("✅ Paper Trading module loaded (status + manual trigger)")
except ImportError as e:
    PAPER_TRADING_AVAILABLE = False
    print(f"⚠️ Paper Trading module not available: {e}")


def _position_row(row):
    """Day 92: trim a full paper_positions row down to what the UI needs to
    show — ticker + price/date at each lifecycle stage — without dumping
    every column (e.g. regime_snapshot's raw JSON blob)."""
    return {
        'ticker': row['ticker'],
        'status': row['status'],
        'holdingPeriod': row.get('holding_period'),
        'signalDate': row.get('signal_date'),
        'signalPrice': row.get('signal_price'),
        'entryDate': row.get('entry_date'),
        'entryPrice': row.get('entry_price'),
        'currentStopPrice': row.get('current_stop_price'),
        'daysHeld': row.get('days_held'),
        'exitDate': row.get('exit_date'),
        'exitPrice': row.get('exit_price'),
        'exitReason': row.get('exit_reason'),
        'result': row.get('result'),
        'pnlPct': row.get('pnl_pct'),
        'pnlR': row.get('pnl_r'),
    }


@app.route('/api/paper-trading/status')
def get_paper_trading_status():
    """Read-only ledger status: open/closed counts + stats per system, last
    run date, plus (Day 92) per-position rows so the ticker/entry/exit
    detail behind those counts is visible without querying the DB directly.

    Day 95: momentum/mr explicitly pinned to variant='A_frozen' — the ledger
    now also tracks a parallel Path B experiment (real S&R-based R:R gate,
    see paper_trading/live_signals.py's check_sr_gate()) under its own
    variant tag. Without this filter, once Path B starts closing trades this
    endpoint would silently blend two different systems' results into one
    number — exactly the contamination tagging by variant was meant to
    prevent. Path B is now surfaced explicitly as its own 'momentumPathB'
    key (additive — doesn't touch the shape of 'momentum'/'mr' at all)."""
    if not PAPER_TRADING_AVAILABLE:
        return jsonify({'error': 'Paper trading module not available'}), 503
    try:
        pt_ledger.init_db()
        systems = {}
        for system in ('momentum', 'mr'):
            open_positions = pt_ledger.get_open_positions(system=system, variant='A_frozen')
            pending_signals = pt_ledger.get_pending_signals(system=system, variant='A_frozen')
            closed_trades = pt_ledger.get_closed_trades(system=system, variant='A_frozen')
            stats = pt_ledger.compute_stats(system=system, variant='A_frozen')
            systems[system] = {
                'openPositions': len(open_positions),
                'closedTrades': stats['total_trades'],
                'stats': stats if stats['total_trades'] > 0 else None,
                'positions': {
                    'open': [_position_row(r) for r in open_positions],
                    'pending': [_position_row(r) for r in pending_signals],
                    # most recent closed trades first, capped — this is a
                    # status view, not the full journal
                    'closed': [_position_row(r) for r in reversed(closed_trades)][:20],
                },
            }

        # Day 95: Path B — real S&R-based entry gate, same momentum candidate
        # pool as Path A, tracked separately (variant='B_revised_rr'). Own
        # 100-trade bar, zero effect on Path A's numbers above.
        pb_open = pt_ledger.get_open_positions(system='momentum', variant='B_revised_rr')
        pb_pending = pt_ledger.get_pending_signals(system='momentum', variant='B_revised_rr')
        pb_closed = pt_ledger.get_closed_trades(system='momentum', variant='B_revised_rr')
        pb_stats = pt_ledger.compute_stats(system='momentum', variant='B_revised_rr')
        systems['momentumPathB'] = {
            'openPositions': len(pb_open),
            'closedTrades': pb_stats['total_trades'],
            'stats': pb_stats if pb_stats['total_trades'] > 0 else None,
            'positions': {
                'open': [_position_row(r) for r in pb_open],
                'pending': [_position_row(r) for r in pb_pending],
                'closed': [_position_row(r) for r in reversed(pb_closed)][:20],
            },
        }

        # Day 97: HUB-65 curated-universe MR track — SAME unchanged MR gate
        # as the broad 'mr' system above, run against a smaller, curated,
        # thematically-concentrated 65-ticker watchlist instead (variant
        # encodes UNIVERSE here, not entry logic — see ledger.py's schema
        # comment). Own 100-trade bar, zero effect on broad MR's numbers.
        mrh_open = pt_ledger.get_open_positions(system='mr', variant='mr_hub65')
        mrh_pending = pt_ledger.get_pending_signals(system='mr', variant='mr_hub65')
        mrh_closed = pt_ledger.get_closed_trades(system='mr', variant='mr_hub65')
        mrh_stats = pt_ledger.compute_stats(system='mr', variant='mr_hub65')
        systems['mrHub'] = {
            'openPositions': len(mrh_open),
            'closedTrades': mrh_stats['total_trades'],
            'stats': mrh_stats if mrh_stats['total_trades'] > 0 else None,
            'positions': {
                'open': [_position_row(r) for r in mrh_open],
                'pending': [_position_row(r) for r in mrh_pending],
                'closed': [_position_row(r) for r in reversed(mrh_closed)][:20],
            },
        }

        # Day 124: the ledger scores MR trades at the entry-day CLOSE (Golden Rule 60).
        # Attach the next-open re-test per MR track from the same source as the
        # Analyze page's MR card, so this tab can't quote a different number.
        # None = re-test unavailable (the card says so); never a hardcoded figure.
        track = mean_reversion.get_mr_track_record()
        by_variant = {v['variant']: v for v in (track or {}).get('variants', [])}
        for key, variant in (('mr', 'A_frozen'), ('mrHub', 'mr_hub65')):
            if key in systems:
                v = by_variant.get(variant)
                systems[key]['openBasis'] = None if v is None else {
                    'trades': v['trades'], 'winPct': v['winPct'],
                    'profitFactor': v['profitFactor'], 'avgPnlPct': v['avgPnlPct'],
                    'source': track.get('source'),
                }

        return jsonify({
            'lastRunDate': pt_ledger.get_last_run_date(),
            'systems': systems,
        })
    except Exception as e:
        print(f"Error in /api/paper-trading/status: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


@app.route('/api/paper-trading/trigger', methods=['POST'])
def trigger_paper_trading_run():
    """
    Manually force-run the daily paper trading job — for catching up after
    a missed scheduled run. Always passes force=True since a same-day
    re-run is otherwise a no-op (run_daily_job's own idempotent check).
    Synchronous — can take 10-30+ seconds (live OHLCV fetches + TradingView
    scan), not backgrounded.
    """
    if not PAPER_TRADING_AVAILABLE:
        return jsonify({'error': 'Paper trading module not available'}), 503
    try:
        summary = run_daily_job(force=True)
        return jsonify({'summary': summary})
    except Exception as e:
        print(f"Error in /api/paper-trading/trigger: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# MEAN-REVERSION ENGINE (Tier 3A, Day 69)
# ============================================

try:
    import mean_reversion
    MR_AVAILABLE = True
    print("✅ Mean-reversion engine loaded")
except ImportError as e:
    MR_AVAILABLE = False
    print(f"⚠️ Mean-reversion engine not available: {e}")


@app.route('/api/mr/signal/<ticker>')
def get_mr_signal(ticker):
    """Check if ticker has active MR signal (RSI(2) < 10 + above 200 SMA)."""
    if not MR_AVAILABLE:
        return jsonify({'error': 'Mean-reversion engine not available'}), 503

    try:
        ticker = ticker.upper()

        # Day 82 data-source audit fix: this route used to call yf.Ticker()
        # directly, bypassing the cache/rate-limiter/fallback-chain layer
        # every other OHLCV consumer goes through. Route it through
        # DataProvider first, with the original yfinance call kept as a
        # legacy fallback only if DataProvider itself is unavailable.
        hist = None
        source = None
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                hist = dp.get_ohlcv(ticker, '1y')
                if hist is not None and not hist.empty:
                    hist.columns = [c.capitalize() for c in hist.columns]
                    source = 'DataProvider'
            except Exception as e:
                print(f"⚠️ DataProvider OHLCV failed for {ticker} (MR signal): {e}")
                hist = None

        if hist is None or hist.empty:
            hist = yf.Ticker(ticker).history(period='1y', auto_adjust=True)
            # Flatten MultiIndex if present (yfinance quirk)
            if isinstance(hist.columns, pd.MultiIndex):
                hist.columns = hist.columns.get_level_values(0)
            hist = split_adjust.fix_frame(hist, ticker)  # Day 126: direct-Yahoo fallback gets the same split fix (after flattening)
            source = 'yfinance fallback'
            print(f"⚠️ MR signal {ticker}: using yfinance fallback")

        # Day 123: the tested system decided on completed days only. Drop
        # today's forming bar on every data path BEFORE the length check.
        hist, bar_dropped = drop_forming_bar(hist)

        if hist is None or hist.empty or len(hist) < 200:
            bars = 0 if hist is None else len(hist)
            print(f"⚠️ MR signal {ticker}: insufficient data ({bars} completed bars, need 200)")
            return jsonify({'error': f'Insufficient data for {ticker}',
                            'reason': f'only {bars} days of history; the rules need 200',
                            'bars': bars, 'signal': False}), 200

        result = mean_reversion.detect_mr_signal(hist)
        result['ticker'] = ticker
        result['asOf'] = str(hist.index[-1])[:10]
        result['barDropped'] = bar_dropped
        result['dataSource'] = source
        result['trackRecord'] = mean_reversion.get_mr_track_record()
        if result.get('missing'):
            print(f"⚠️ MR signal {ticker}: inputs missing {result['missing']} (as of {result['asOf']})")
        return jsonify(result)

    except Exception as e:
        print(f"Error in /api/mr/signal/{ticker}: {e}")
        return jsonify({'error': str(e), 'signal': False}), 500


@app.route('/api/mr/scan')
def scan_mr_signals():
    """Scan universe for MR signals. Returns tickers with RSI(2)<10 + above 200 SMA."""
    if not MR_AVAILABLE:
        return jsonify({'error': 'Mean-reversion engine not available'}), 503

    try:
        # Use a default watchlist or accept tickers param
        tickers_param = request.args.get('tickers', '')
        if tickers_param:
            tickers = [t.strip().upper() for t in tickers_param.split(',') if t.strip()]
        else:
            # Default: scan a broad set of liquid stocks
            # Day 81: moved to mean_reversion.DEFAULT_MR_UNIVERSE.
            # Day 88: the automated paper-trading engine (live_signals.py)
            # switched to a dynamic TradingView-scanned universe for more
            # daily sample throughput — this manual on-demand endpoint still
            # uses the static list (fast, predictable for interactive use).
            tickers = mean_reversion.DEFAULT_MR_UNIVERSE

        def fetch_data(ticker, period):
            # Day 111 fix: this used to call yf.Ticker() directly, bypassing
            # the orchestrator's fallback chain/rate-limiter/circuit-breaker —
            # inconsistent with the sibling /api/mr/signal route just above,
            # which was already fixed the same way at Day 82. Now that this
            # scanner is wired to a real UI button (Day 111), the gap actually
            # matters. Same DataProvider-first, yfinance-fallback pattern.
            if DATA_PROVIDER_AVAILABLE:
                try:
                    dp = get_data_provider()
                    hist = dp.get_ohlcv(ticker, period)
                    if hist is not None and not hist.empty:
                        hist.columns = [c.capitalize() for c in hist.columns]
                        return drop_forming_bar(hist)[0]  # Day 123: completed days only
                except Exception as e:
                    print(f"⚠️ DataProvider OHLCV failed for {ticker} (MR scan): {e}")
            try:
                hist = yf.Ticker(ticker).history(period=period, auto_adjust=True)
                if hist is not None and not hist.empty:
                    if isinstance(hist.columns, pd.MultiIndex):
                        hist.columns = hist.columns.get_level_values(0)
                    hist = split_adjust.fix_frame(hist, ticker)  # Day 126: direct-Yahoo fallback gets the same split fix (after flattening)
                    return drop_forming_bar(hist)[0]  # Day 123: completed days only
            except Exception as e:
                print(f"⚠️ yfinance fallback failed for {ticker} (MR scan): {e}")
            return None

        signals = mean_reversion.scan_universe_for_mr(tickers, fetch_data)
        return jsonify({
            'signals': signals,
            'scanned': len(tickers),
            'found': len(signals),
        })

    except Exception as e:
        print(f"Error in /api/mr/scan: {e}")
        return jsonify({'error': str(e)}), 500


# ============================================
# VALUE INVESTING TAB (Day 75 — Phase 1)
# ============================================

@app.route('/api/value/<ticker>')
def get_value_analysis(ticker):
    """
    Value investing analysis: quality + valuation metrics.
    Frameworks: Buffett / Graham / Lynch / Damodaran / Greenblatt.
    Phase 1: Live-tier only (Finnhub ROIC/ROE + yfinance Graham/FCF/PE/PEG).
    Phase 2 (future): adds AV earnings history, interest coverage, EV/EBIT.
    Zero impact on swing verdict or categorical assessment.
    """
    try:
        ticker = ticker.upper()

        # --- 1. Fundamentals via DataProvider (Finnhub chain) ---
        fundamentals = {}
        if DATA_PROVIDER_AVAILABLE:
            try:
                dp = get_data_provider()
                fundamentals = dp.get_fundamentals(ticker) or {}
            except Exception as e:
                print(f"DataProvider error for /api/value/{ticker}: {e}")

        # --- 2. yfinance info for Graham Number + FCF ---
        info = {}
        try:
            yf_ticker = yf.Ticker(ticker)
            info = yf_ticker.info or {}
        except Exception as e:
            print(f"yfinance info error for /api/value/{ticker}: {e}")

        # --- Extract values ---
        roic = fundamentals.get('roic')                     # % already (Finnhub roicTTM)
        roe  = fundamentals.get('roe')                      # % already (Finnhub roeTTM)
        roa  = fundamentals.get('roa')                      # % already (Finnhub roaTTM)
        pe   = fundamentals.get('pe')
        peg_raw = fundamentals.get('pegRatio')
        debt_to_equity = fundamentals.get('debtToEquity')
        profit_margin = fundamentals.get('profitMargin')    # decimal

        market_cap    = info.get('marketCap') or fundamentals.get('marketCap')
        eps_ttm       = info.get('trailingEps')
        book_value    = info.get('bookValue')               # BVPS
        fcf           = info.get('freeCashflow')
        current_price = info.get('currentPrice') or info.get('regularMarketPrice')
        sector        = info.get('sector', 'Unknown')
        earnings_growth = info.get('earningsGrowth')        # decimal (1yr yfinance)
        # trailingAnnualDividendYield is reliable (e.g. 0.0035 = 0.35%).
        # info['dividendYield'] can be wrong — e.g. yfinance returns 0.36 for AAPL (~36% — bad data).
        div_yield_raw = info.get('trailingAnnualDividendYield')  # decimal, trailing 12m

        # --- Cap size ---
        if market_cap and market_cap > 10_000_000_000:
            cap_size = 'large'
        elif market_cap and market_cap > 2_000_000_000:
            cap_size = 'mid'
        elif market_cap and market_cap > 0:
            cap_size = 'small'
        else:
            cap_size = 'unknown'

        # WACC approximation (sector-specific in Phase 2; reasonable proxy for Phase 1)
        wacc_approx = {'large': 9.0, 'mid': 10.0, 'small': 11.0, 'unknown': 10.0}[cap_size]
        # ROE quality threshold by cap size (ChatGPT research validated)
        roe_threshold = {'large': 15.0, 'mid': 12.0, 'small': 10.0, 'unknown': 12.0}[cap_size]

        # Sectors where standard metrics are less reliable (suppress rather than red)
        asset_light_sectors = {'Technology', 'Communication Services', 'Consumer Cyclical'}
        financial_sectors   = {'Financial Services', 'Financial', 'Banks', 'Insurance'}
        biotech_sectors     = {'Healthcare', 'Biotechnology'}
        high_leverage_sectors = {'Utilities', 'Real Estate', 'Energy', 'Industrials'}

        # --- Graham Number ---
        if eps_ttm is not None and book_value is not None and eps_ttm > 0 and book_value > 0:
            g_val = (22.5 * eps_ttm * book_value) ** 0.5
            if current_price:
                pct_diff = (current_price - g_val) / g_val * 100
                g_verdict = 'below_ceiling' if current_price <= g_val else 'above_ceiling'
            else:
                pct_diff = None
                g_verdict = 'no_price'
            graham = {
                'applicable': True,
                'value': round(g_val, 2),
                'current_price': round(current_price, 2) if current_price else None,
                'pct_diff': round(pct_diff, 1) if pct_diff is not None else None,
                'verdict': g_verdict,
                'sector_warning': sector in asset_light_sectors,
                'sector': sector
            }
        elif eps_ttm is not None and eps_ttm <= 0:
            graham = {'applicable': False, 'reason': 'negative_eps', 'value': None}
        elif book_value is not None and book_value <= 0:
            graham = {'applicable': False, 'reason': 'negative_book_value', 'value': None}
        else:
            graham = {'applicable': None, 'reason': 'data_missing', 'value': None}

        # --- ROIC ---
        if roic is not None:
            spread = roic - wacc_approx
            roic_data = {
                'value': round(roic, 1),
                'wacc_approx': wacc_approx,
                'spread': round(spread, 1),
                'verdict': 'strong' if spread > 5 else ('decent' if spread > 0 else 'weak'),
                'source': 'finnhub'
            }
        else:
            roic_data = {'value': None, 'verdict': 'na', 'wacc_approx': wacc_approx}

        # --- ROE ---
        if roe is not None:
            roic_driven = (roa is not None and roe > 0 and roa > 0 and roe / roa > 3.5)
            roe_data = {
                'value': round(roe, 1),
                'threshold': roe_threshold,
                'leverage_flag': roic_driven,
                'verdict': 'strong' if roe >= roe_threshold * 1.2 else ('decent' if roe >= roe_threshold else 'weak'),
                'source': 'finnhub'
            }
        else:
            roe_data = {'value': None, 'verdict': 'na', 'threshold': roe_threshold}

        # --- FCF Yield ---
        # Fallback: compute from cashflow dataframe if info field is missing
        if fcf is None:
            try:
                cf = yf.Ticker(ticker).cashflow
                if cf is not None and not cf.empty:
                    ocf_row = next((r for r in cf.index if 'Operating' in str(r) and 'Cash' in str(r)), None)
                    cap_row = next((r for r in cf.index if 'Capital' in str(r)), None)
                    if ocf_row and cap_row:
                        ocf = cf.loc[ocf_row].iloc[0]
                        cap = cf.loc[cap_row].iloc[0]
                        if ocf is not None and cap is not None:
                            fcf = float(ocf) - abs(float(cap))
            except Exception:
                pass

        if fcf is not None and market_cap and market_cap > 0:
            fcf_yield_pct = fcf / market_cap * 100
            fcf_data = {
                'value': round(fcf_yield_pct, 1),
                'verdict': 'strong' if fcf_yield_pct > 5 else ('decent' if fcf_yield_pct > 2 else ('negative' if fcf_yield_pct < 0 else 'weak')),
                'note': 'Single-year estimate — use directionally only'
            }
        else:
            fcf_data = {'value': None, 'verdict': 'na', 'reason': 'data_missing'}

        # --- P/E ---
        if pe is not None and pe > 0:
            pe_data = {
                'value': round(pe, 1),
                'verdict': 'attractive' if pe < 15 else ('fair' if pe < 25 else 'stretched'),
                'note': 'Absolute P/E — sector-relative comparison in Phase 2'
            }
        elif pe is not None and pe <= 0:
            pe_data = {'value': None, 'verdict': 'na', 'reason': 'negative_earnings'}
        else:
            pe_data = {'value': None, 'verdict': 'na'}

        # --- PEG / PEGY ---
        div_yield_pct = round((div_yield_raw or 0) * 100, 2)
        use_pegy = div_yield_pct > 1.5

        if peg_raw is not None and peg_raw > 0:
            if use_pegy and pe is not None and pe > 0 and earnings_growth:
                g_pct = earnings_growth * 100 if abs(earnings_growth) < 5 else earnings_growth
                denom = g_pct + div_yield_pct
                effective_peg = pe / denom if denom > 0 else None
                peg_type = 'pegy'
            else:
                effective_peg = peg_raw
                peg_type = 'peg'

            if effective_peg and effective_peg > 0:
                peg_data = {
                    'value': round(effective_peg, 2),
                    'type': peg_type,
                    'verdict': 'attractive' if effective_peg < 1.0 else ('fair' if effective_peg < 1.5 else 'stretched'),
                    'source': 'finnhub' if peg_type == 'peg' else 'computed'
                }
            else:
                peg_data = {'value': None, 'verdict': 'na'}
        else:
            peg_data = {'value': None, 'verdict': 'na'}

        # --- Overall quality verdict (ROIC + ROE) ---
        q_scores = []
        for v in [roic_data.get('verdict'), roe_data.get('verdict')]:
            if v == 'strong':   q_scores.append(2)
            elif v == 'decent': q_scores.append(1)
            elif v == 'weak':   q_scores.append(0)
        quality_verdict = (
            'strong' if q_scores and sum(q_scores)/len(q_scores) >= 1.7 else
            'decent' if q_scores and sum(q_scores)/len(q_scores) >= 0.8 else
            'weak'   if q_scores else 'insufficient_data'
        )

        # --- Overall valuation verdict (Graham + PE) ---
        v_scores = []
        if graham.get('verdict') == 'below_ceiling':      v_scores.append(2)
        elif graham.get('verdict') == 'above_ceiling':
            v_scores.append(0 if abs(graham.get('pct_diff') or 0) > 30 else 1)
        if pe_data.get('verdict') == 'attractive':    v_scores.append(2)
        elif pe_data.get('verdict') == 'fair':        v_scores.append(1)
        elif pe_data.get('verdict') == 'stretched':   v_scores.append(0)
        valuation_verdict = (
            'attractive' if v_scores and sum(v_scores)/len(v_scores) >= 1.7 else
            'fair'       if v_scores and sum(v_scores)/len(v_scores) >= 0.8 else
            'stretched'  if v_scores else 'insufficient_data'
        )

        # --- Summary text ---
        summary_map = {
            ('strong',  'attractive'): 'High quality business at a compelling valuation.',
            ('strong',  'fair'):       'High quality business at a fair price.',
            ('strong',  'stretched'):  'High quality business — currently priced above conservative estimates.',
            ('decent',  'attractive'): 'Decent quality at an attractive price.',
            ('decent',  'fair'):       'Decent quality at a fair price.',
            ('decent',  'stretched'):  'Decent quality — valuation appears stretched.',
            ('weak',    'attractive'): 'Cheap on valuation, but quality is weak. Potential value trap.',
            ('weak',    'fair'):       'Weak quality metrics at a fair price. Exercise caution.',
            ('weak',    'stretched'):  'Weak quality and stretched valuation.',
        }
        summary = summary_map.get(
            (quality_verdict, valuation_verdict),
            'Insufficient data for a complete assessment.'
        )

        return jsonify({
            'ticker': ticker,
            'cap_size': cap_size,
            'sector': sector,
            'quality': {
                'roic':          roic_data,
                'roe':           roe_data,
                'roa':           round(roa, 1) if roa is not None else None,
                'fcf_yield':     fcf_data,
                'debt_to_equity': round(debt_to_equity, 2) if debt_to_equity is not None else None,
                'profit_margin_pct': round(profit_margin * 100, 1) if profit_margin is not None else None,
                'verdict':       quality_verdict
            },
            'valuation': {
                'graham_number': graham,
                'pe':            pe_data,
                'peg':           peg_data,
                'dividend_yield_pct': div_yield_pct if div_yield_pct else None,
                'verdict':       valuation_verdict
            },
            'overall': {
                'quality_verdict':   quality_verdict,
                'valuation_verdict': valuation_verdict,
                'summary':           summary
            },
            'meta': {
                'wacc_approx':    wacc_approx,
                'roe_threshold':  roe_threshold,
                'phase':          1,
                'phase_note':     'Phase 1: Finnhub + yfinance only. Phase 2 adds AV earnings history, interest coverage, EV/EBIT, DCF.'
            }
        })

    except Exception as e:
        print(f"Error in /api/value/{ticker}: {e}")
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500


# ============================================
# MAIN
# ============================================

if __name__ == '__main__':
    print("\n" + "="*50)
    print("🚀 Swing Trade Analyzer Backend v2.5")
    print("="*50)
    print(f"Defeat Beta: {'✅ Available' if DEFEATBETA_AVAILABLE else '❌ Not installed'}")
    print(f"TradingView: {'✅ Available' if TRADINGVIEW_AVAILABLE else '❌ Not installed'}")
    print(f"S&R Engine:  {'✅ Available' if SR_ENGINE_AVAILABLE else '❌ Not installed'}")
    print("Starting server on port 5001...")
    print("="*50 + "\n")
    
    app.run(debug=True, port=5001)