"""
Persistent Cache Manager - Day 36
SQLite-based caching for yfinance data with intelligent TTL

Design Principles:
1. Cache OHLCV and fundamentals separately (different TTLs)
2. Market-aware TTL: OHLCV expires after next market close
3. Fundamentals expire after 7 days (quarterly data)
4. All indicators (SMA, RSI, ATR, S&R) calculated from cached OHLCV
5. Survives restarts - SQLite persistence

Author: Claude Code
"""

import sqlite3
import json
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
import threading
from typing import Optional, Dict, Any, Tuple
import pytz

# Database location
DB_PATH = Path(__file__).parent / "data" / "cache.db"

# TTL Constants
OHLCV_TTL_HOURS = 24  # Will be adjusted to market close
FUNDAMENTALS_TTL_DAYS = 7
SPY_VIX_TTL_HOURS = 24

# Schema version — increment when field_maps.py transforms change
# Day 61: Added to prevent stale cache serving wrong format after transform updates
# v1 = original transforms, v2 = Day 60 _growth_to_pct + Day 61 NaN sanitization
# v3 = Day 123: yfinance D/E percent -> ratio, yfinance/FMP ROE/ROA/ROIC always x100
FUNDAMENTALS_SCHEMA_VERSION = 3

# US Eastern timezone for market hours
ET = pytz.timezone('US/Eastern')

# Raised every time clear_cache deletes market rows. A request that started before a clear can finish after it; passing
# the number it read at the start to set_cached_market stops it from saving its older answer over the cleared cache.
# One Flask process, so a process counter is enough. Plan: docs/claude/design/SECTORS_TAB_REFRESH_PLAN_DAY140.md.
_market_generation = 0
_market_lock = threading.Lock()


def market_generation() -> int:
    return _market_generation


def get_db_connection():
    """Get SQLite connection, creating DB and tables if needed"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10)
    conn.row_factory = sqlite3.Row
    _init_tables(conn)
    return conn


def _init_tables(conn):
    """Initialize cache tables if they don't exist"""
    cursor = conn.cursor()

    # OHLCV cache - stores time series data as JSON blob for simplicity
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ohlcv_cache (
            ticker TEXT PRIMARY KEY,
            data TEXT NOT NULL,           -- JSON: {date: {open, high, low, close, volume}}
            period TEXT DEFAULT '2y',     -- Period fetched (e.g., '2y', '1y')
            rows INTEGER,                 -- Number of data points
            source TEXT DEFAULT 'yfinance', -- Day 51: Data provider source
            cached_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL
        )
    """)

    # Day 51: Add source column to existing ohlcv_cache tables (migration)
    try:
        cursor.execute("ALTER TABLE ohlcv_cache ADD COLUMN source TEXT DEFAULT 'yfinance'")
    except Exception:
        pass  # Column already exists

    # Fundamentals cache
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS fundamentals_cache (
            ticker TEXT PRIMARY KEY,
            data TEXT NOT NULL,           -- JSON blob of all fundamentals
            source TEXT DEFAULT 'yfinance',
            cached_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL
        )
    """)

    # Day 61: Add schema_version column (migration for existing DBs)
    try:
        cursor.execute("ALTER TABLE fundamentals_cache ADD COLUMN schema_version INTEGER DEFAULT 1")
    except Exception:
        pass  # Column already exists

    # Market data cache (SPY, VIX)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS market_cache (
            symbol TEXT PRIMARY KEY,
            data TEXT NOT NULL,           -- JSON blob
            cached_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            expires_at TIMESTAMP NOT NULL
        )
    """)

    # Cache statistics
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cache_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT,              -- 'hit', 'miss', 'expire', 'store'
            data_type TEXT,               -- 'ohlcv', 'fundamentals', 'market'
            ticker TEXT,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()


def get_next_market_close() -> datetime:
    """
    Get the next market close time (4:00 PM ET).
    If current time is after 4pm ET, return tomorrow's 4pm.
    If weekend, return Monday's 4pm.
    """
    now = datetime.now(ET)
    today_close = now.replace(hour=16, minute=0, second=0, microsecond=0)

    # If it's after market close, use tomorrow
    if now >= today_close:
        next_close = today_close + timedelta(days=1)
    else:
        next_close = today_close

    # Skip weekends
    while next_close.weekday() >= 5:  # Saturday=5, Sunday=6
        next_close += timedelta(days=1)

    return next_close


def calculate_ohlcv_expiry() -> datetime:
    """Calculate when OHLCV cache should expire (next market close + buffer)"""
    next_close = get_next_market_close()
    # Add 30 min buffer for data propagation
    return next_close + timedelta(minutes=30)


def calculate_fundamentals_expiry() -> datetime:
    """Calculate fundamentals expiry (7 days from now)"""
    return datetime.now(ET) + timedelta(days=FUNDAMENTALS_TTL_DAYS)


# =============================================================================
# OHLCV CACHE OPERATIONS
# =============================================================================

OHLCV_ROW_TOLERANCE = 0.95          # Day 126: Yahoo's 2y is 500-503 rows, not 504
EMPTY_NEWEST_BAR_TTL_MIN = 30        # Day 127: newest bar has no close price -> short cache (plan EMPTY_PRICE_ROW_PLAN_DAY127)
TRADIER_OHLCV_TTL_MIN = 45          # Day 126: Tradier history is not dividend-adjusted; keep it short so the next load retries an adjusted source


def _period_to_min_rows(period: str) -> int:
    """
    Approximate minimum trading-day row count for a yfinance-style period
    string ('1y', '2y', '6mo', '5d', ...).

    Day 82 data-source audit fix: get_cached_ohlcv() previously served ANY
    fresh cache entry regardless of what period was actually requested — a
    ticker cached with period='1y' (~251 rows, from the MR scan) would get
    served to a period='2y' request (momentum scan, analyze endpoints),
    silently failing the 252-bar RS-52w and 260-bar backtest-warmup
    requirements. This maps the requested period to a minimum row count so
    an under-length cache entry is correctly treated as a miss.
    """
    period = (period or '2y').lower().strip()
    try:
        if period.endswith('y'):
            return int(float(period[:-1]) * 252)
        if period.endswith('mo'):
            return int(float(period[:-2]) * 21)
        if period.endswith('d'):
            return int(float(period[:-1]))
    except ValueError:
        pass
    return 252  # conservative default for an unrecognized period string


def deserialize_ohlcv(data_json: str) -> pd.DataFrame:
    """The ONE place a cached OHLCV JSON blob becomes a DataFrame (Day 126, Golden Rule 59: it was
    copied in get_cached_ohlcv and in the orchestrator's stale-cache fallback)."""
    data_dict = json.loads(data_json)
    df = pd.DataFrame.from_dict(data_dict, orient='index')
    df.index = pd.to_datetime(df.index)
    df = df.sort_index()
    df.columns = [c.lower() for c in df.columns]   # lowercase OHLCV columns
    return df


def read_ohlcv_entry(ticker: str):
    """Read what is cached for `ticker`, with NO side effects (Day 126, Data Sources tab).

    Unlike get_cached_ohlcv() this applies no expiry gate and no minimum-rows gate (so a 100-bar new fund or a
    311-bar fund is still visible), writes no cache_stats events (so the tab does not skew hit_rate_24h) and
    never deletes. Returns (DataFrame, meta) or (None, None) when nothing is cached.
    meta: {period, rows, source, cached_at, expires_at, expired}. Raises on a database error; callers log it.
    """
    ticker = ticker.upper()
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT data, period, rows, source, cached_at, expires_at
            FROM ohlcv_cache WHERE ticker = ?
        """, (ticker,))
        row = cursor.fetchone()
        if not row:
            return None, None
        expired = datetime.now(ET) >= datetime.fromisoformat(row['expires_at'])
        meta = {'period': row['period'], 'rows': row['rows'], 'source': row['source'],
                'cached_at': row['cached_at'], 'expires_at': row['expires_at'], 'expired': expired}
        return deserialize_ohlcv(row['data']), meta
    finally:
        conn.close()


def read_fundamentals_entry(ticker: str):
    """Read cached fundamentals with NO side effects (no schema-mismatch delete, no events).
    Returns (dict, meta) or (None, None). meta: {source, cached_at, expires_at, expired, schema_version, schema_ok}."""
    ticker = ticker.upper()
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT data, source, cached_at, expires_at, schema_version
            FROM fundamentals_cache WHERE ticker = ?
        """, (ticker,))
        row = cursor.fetchone()
        if not row:
            return None, None
        version = row['schema_version'] if 'schema_version' in row.keys() else 1
        meta = {'source': row['source'], 'cached_at': row['cached_at'], 'expires_at': row['expires_at'],
                'expired': datetime.now(ET) >= datetime.fromisoformat(row['expires_at']),
                'schema_version': version, 'schema_ok': version == FUNDAMENTALS_SCHEMA_VERSION}
        return json.loads(row['data']), meta
    finally:
        conn.close()


def get_cached_ohlcv(ticker: str, period: str = '2y') -> Optional[pd.DataFrame]:
    """
    Get OHLCV data from cache if not expired AND it covers at least as much
    history as `period` requires (Day 82 fix — see _period_to_min_rows).
    Returns DataFrame or None if cache miss/expired/insufficient.
    """
    ticker = ticker.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT data, expires_at, cached_at, rows, period, source
            FROM ohlcv_cache
            WHERE ticker = ?
        """, (ticker,))

        row = cursor.fetchone()
        if not row:
            _log_cache_event(conn, 'miss', 'ohlcv', ticker)
            return None

        expires_at = datetime.fromisoformat(row['expires_at'])
        now = datetime.now(ET)

        if now >= expires_at:
            _log_cache_event(conn, 'expire', 'ohlcv', ticker)
            print(f"⏰ OHLCV cache expired for {ticker}")
            return None

        min_rows = _period_to_min_rows(period)
        # Day 126 (price-basis plan): a stored entry is good enough when it was fetched for a period at least as long as the one asked for
        # (a young fund fetched with period=2y has only 100-450 real rows and must still be a hit), or when it simply has about the number of
        # rows the period implies (Yahoo returns 500-503 for 2y, not 504). Day-82 protection is unchanged: a 1y entry is still a miss for 2y.
        stored_rank = _period_to_min_rows(row['period']) if row['period'] else 0
        covers = stored_rank >= min_rows
        enough_rows = row['rows'] is not None and row['rows'] >= int(min_rows * OHLCV_ROW_TOLERANCE)
        if not (covers or enough_rows):
            _log_cache_event(conn, 'miss', 'ohlcv', ticker)
            print(f"⏰ OHLCV cache for {ticker} has {row['rows']} rows (period {row['period']}), need {int(min_rows * OHLCV_ROW_TOLERANCE)}+ "
                  f"for period={period} — treating as miss, not serving a shorter history")
            return None

        # Cache hit - deserialize (shared deserializer, Day 126)
        df = deserialize_ohlcv(row['data'])

        age_hours = (now - datetime.fromisoformat(row['cached_at']).replace(tzinfo=ET)).total_seconds() / 3600
        print(f"📦 OHLCV cache HIT for {ticker} ({row['rows']} rows, {age_hours:.1f}h old)")
        _log_cache_event(conn, 'hit', 'ohlcv', ticker)

        return df

    finally:
        conn.close()


def set_cached_ohlcv(ticker: str, df: pd.DataFrame, period: str = '2y', source: str = 'yfinance', now=None):
    """Store OHLCV data in cache. Day 51: Added source parameter for provenance."""
    ticker = ticker.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Serialize DataFrame to JSON
        df_copy = df.copy()
        df_copy.index = df_copy.index.strftime('%Y-%m-%d')
        data_json = df_copy.to_dict(orient='index')

        expires_at = calculate_ohlcv_expiry()
        if source == 'tradier':
            expires_at = min(expires_at, datetime.now(ET) + timedelta(minutes=TRADIER_OHLCV_TTL_MIN))
        # Day 127: a frame whose NEWEST bar has no close price (Yahoo, not-yet-settled day) is kept RAW but only briefly,
        # so the next request asks again instead of serving it until the next close.
        from market_time import newest_close_missing
        if newest_close_missing(df):
            expires_at = min(expires_at, datetime.now(ET) + timedelta(minutes=EMPTY_NEWEST_BAR_TTL_MIN))
            print(f"⚠️ OHLCV for {ticker}: newest bar has no close price, cache kept only {EMPTY_NEWEST_BAR_TTL_MIN} min")

        # Day 129 (Alpaca plan, Opus review): a frame whose newest bar is TODAY and was fetched before 16:30 ET holds a bar that may still be
        # forming (Alpaca's free data ends 15 minutes back, so a 16:05 fetch can miss the closing auction). calculate_ohlcv_expiry() rolls
        # anything fetched after 16:00 to TOMORROW 16:30, which would serve that partial bar as a finished day. Every source: expire at 16:30 today.
        try:
            from market_time import is_forming_bar
            _now = now or datetime.now(ET)
            if len(df) and is_forming_bar(df.index[-1].strftime('%Y-%m-%d'), _now):
                expires_at = min(expires_at, _now.replace(hour=16, minute=30, second=0, microsecond=0))
        except Exception as _e:                                   # never let the safety rule break a cache write
            print(f"⚠️ forming-bar expiry cap failed for {ticker}: {_e}")

        # Day 126: a shorter fetch (e.g. the MR route's 1y) must not overwrite a FRESH longer entry (a 2y frame)
        cursor.execute("SELECT period, expires_at FROM ohlcv_cache WHERE ticker = ?", (ticker,))
        _old = cursor.fetchone()
        if _old and _old['period'] and _period_to_min_rows(_old['period']) > _period_to_min_rows(period):
            try:
                if datetime.now(ET) < datetime.fromisoformat(_old['expires_at']):
                    print(f"💾 OHLCV for {ticker}: keeping the fresh {_old['period']} entry, not replacing it with a {period} fetch")
                    return
            except ValueError:
                pass

        cursor.execute("""
            INSERT OR REPLACE INTO ohlcv_cache (ticker, data, period, rows, source, cached_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            ticker,
            json.dumps(data_json),
            period,
            len(df),
            source,
            datetime.now(ET).isoformat(),
            expires_at.isoformat()
        ))

        conn.commit()
        _log_cache_event(conn, 'store', 'ohlcv', ticker)
        print(f"💾 Cached OHLCV for {ticker} ({len(df)} rows, expires {expires_at.strftime('%Y-%m-%d %H:%M')} ET)")

    finally:
        conn.close()


# =============================================================================
# FUNDAMENTALS CACHE OPERATIONS
# =============================================================================

def get_cached_fundamentals(ticker: str) -> Optional[Dict[str, Any]]:
    """Get fundamentals from cache if not expired and schema version matches"""
    ticker = ticker.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT data, expires_at, cached_at, source, schema_version
            FROM fundamentals_cache
            WHERE ticker = ?
        """, (ticker,))

        row = cursor.fetchone()
        if not row:
            _log_cache_event(conn, 'miss', 'fundamentals', ticker)
            return None

        # Day 61: Check schema version — reject stale format entries
        cached_version = row['schema_version'] if 'schema_version' in row.keys() else 1
        if cached_version != FUNDAMENTALS_SCHEMA_VERSION:
            print(f"🔄 Fundamentals cache STALE for {ticker} (schema v{cached_version} != v{FUNDAMENTALS_SCHEMA_VERSION})")
            # Delete the stale entry
            cursor.execute("DELETE FROM fundamentals_cache WHERE ticker = ?", (ticker,))
            conn.commit()
            _log_cache_event(conn, 'expire', 'fundamentals', ticker)
            return None

        expires_at = datetime.fromisoformat(row['expires_at'])
        now = datetime.now(ET)

        if now >= expires_at:
            _log_cache_event(conn, 'expire', 'fundamentals', ticker)
            print(f"⏰ Fundamentals cache expired for {ticker}")
            return None

        data = json.loads(row['data'])
        age_days = (now - datetime.fromisoformat(row['cached_at']).replace(tzinfo=ET)).total_seconds() / 86400
        print(f"📦 Fundamentals cache HIT for {ticker} ({age_days:.1f} days old, schema v{cached_version})")
        _log_cache_event(conn, 'hit', 'fundamentals', ticker)

        return data

    finally:
        conn.close()


def set_cached_fundamentals(ticker: str, data: Dict[str, Any], source: str = 'yfinance'):
    """Store fundamentals in cache with current schema version"""
    ticker = ticker.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        expires_at = calculate_fundamentals_expiry()

        cursor.execute("""
            INSERT OR REPLACE INTO fundamentals_cache (ticker, data, source, cached_at, expires_at, schema_version)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            ticker,
            json.dumps(data),
            source,
            datetime.now(ET).isoformat(),
            expires_at.isoformat(),
            FUNDAMENTALS_SCHEMA_VERSION
        ))

        conn.commit()
        _log_cache_event(conn, 'store', 'fundamentals', ticker)
        print(f"💾 Cached fundamentals for {ticker} (schema v{FUNDAMENTALS_SCHEMA_VERSION}, expires {expires_at.strftime('%Y-%m-%d')})")

    finally:
        conn.close()


# =============================================================================
# MARKET DATA CACHE (SPY, VIX)
# =============================================================================

def get_cached_market(symbol: str) -> Optional[Dict[str, Any]]:
    """Get market data (SPY/VIX) from cache"""
    symbol = symbol.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT data, expires_at, cached_at
            FROM market_cache
            WHERE symbol = ?
        """, (symbol,))

        row = cursor.fetchone()
        if not row:
            _log_cache_event(conn, 'miss', 'market', symbol)
            return None

        expires_at = datetime.fromisoformat(row['expires_at'])
        now = datetime.now(ET)

        if now >= expires_at:
            _log_cache_event(conn, 'expire', 'market', symbol)
            return None

        _log_cache_event(conn, 'hit', 'market', symbol)
        return json.loads(row['data'])

    finally:
        conn.close()


def set_cached_market(symbol: str, data: Dict[str, Any], max_minutes: Optional[float] = None,
                      not_past_today_close: bool = False, generation: Optional[int] = None):
    """Store market data in cache. Both limits can only SHORTEN the normal expiry:
    max_minutes: keep at most this long (an answer with a download problem, so it is asked for again soon).
    not_past_today_close: not past 16:30 ET today (the answer holds today's unfinished bar; a 16:05 fetch would
    otherwise be kept, and read as unfinished, until tomorrow).
    generation: market_generation() as read when the request started; if the market cache was cleared since, the
    answer is not saved."""
    if generation is None:
        _write_market(symbol, data, max_minutes, not_past_today_close)
        return
    with _market_lock:                       # compare and write cannot be split by a clear
        if generation != _market_generation:
            print(f"⏭️ {symbol}: not saved, the market cache was cleared while it was being fetched")
            return
        _write_market(symbol, data, max_minutes, not_past_today_close)


def _write_market(symbol: str, data: Dict[str, Any], max_minutes: Optional[float], not_past_today_close: bool):
    symbol = symbol.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        expires_at = calculate_ohlcv_expiry()  # Same TTL as OHLCV
        now = datetime.now(ET)
        if max_minutes is not None:
            expires_at = min(expires_at, now + timedelta(minutes=max_minutes))
        if not_past_today_close:
            today_close = now.replace(hour=16, minute=30, second=0, microsecond=0)
            if now < today_close:
                expires_at = min(expires_at, today_close)

        cursor.execute("""
            INSERT OR REPLACE INTO market_cache (symbol, data, cached_at, expires_at)
            VALUES (?, ?, ?, ?)
        """, (
            symbol,
            json.dumps(data),
            datetime.now(ET).isoformat(),
            expires_at.isoformat()
        ))

        conn.commit()
        _log_cache_event(conn, 'store', 'market', symbol)

    finally:
        conn.close()


# =============================================================================
# CONTEXT TAB CACHE WRAPPERS (Day 62)
# Uses existing market_cache table with custom TTL instead of OHLCV expiry.
# Pattern matches SECTOR_ROTATION cache (same table, distinct symbol keys).
# =============================================================================

def _set_cached_market_ttl(symbol: str, data: Dict[str, Any], ttl_hours: float):
    """Store in market_cache with a custom TTL (hours from now)."""
    symbol = symbol.upper()
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        expires_at = datetime.now(ET) + timedelta(hours=ttl_hours)
        cursor.execute("""
            INSERT OR REPLACE INTO market_cache (symbol, data, cached_at, expires_at)
            VALUES (?, ?, ?, ?)
        """, (
            symbol,
            json.dumps(data),
            datetime.now(ET).isoformat(),
            expires_at.isoformat(),
        ))
        conn.commit()
        _log_cache_event(conn, 'store', 'market', symbol)
    finally:
        conn.close()


def get_cached_cycles():
    return get_cached_market('CYCLES')

def set_cached_cycles(data: Dict[str, Any], ttl_hours: float = 6):
    _set_cached_market_ttl('CYCLES', data, ttl_hours)


def get_cached_econ():
    return get_cached_market('ECON_INDICATORS')

def set_cached_econ(data: Dict[str, Any], ttl_hours: float = 6):
    _set_cached_market_ttl('ECON_INDICATORS', data, ttl_hours)


def get_cached_news(ticker: str):
    return get_cached_market(f'NEWS_{ticker.upper()}')

def set_cached_news(ticker: str, data: Dict[str, Any], ttl_hours: float = 4):
    _set_cached_market_ttl(f'NEWS_{ticker.upper()}', data, ttl_hours)


# =============================================================================
# CACHE MANAGEMENT
# =============================================================================

def clear_cache(ticker: str = None, cache_type: str = None):
    """
    Clear cache entries.
    - ticker=None, cache_type=None: Clear everything
    - ticker='AAPL': Clear all cache for AAPL
    - cache_type='ohlcv': Clear all OHLCV cache
    - ticker='AAPL', cache_type='fundamentals': Clear AAPL fundamentals only
    """
    global _market_generation
    if cache_type in ('ohlcv', 'fundamentals'):
        _clear_rows(ticker, cache_type)
        return
    with _market_lock:
        _market_generation += 1              # before the delete: even a failed clear must not let an older answer in
        _clear_rows(ticker, cache_type)


def _clear_rows(ticker: str = None, cache_type: str = None):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        tables = {
            'ohlcv': 'ohlcv_cache',
            'fundamentals': 'fundamentals_cache',
            'market': 'market_cache'
        }

        if cache_type and cache_type in tables:
            table = tables[cache_type]
            if ticker:
                col = 'symbol' if cache_type == 'market' else 'ticker'
                cursor.execute(f"DELETE FROM {table} WHERE {col} = ?", (ticker.upper(),))
            else:
                cursor.execute(f"DELETE FROM {table}")
        elif ticker:
            # Clear all cache types for this ticker
            cursor.execute("DELETE FROM ohlcv_cache WHERE ticker = ?", (ticker.upper(),))
            cursor.execute("DELETE FROM fundamentals_cache WHERE ticker = ?", (ticker.upper(),))
            cursor.execute("DELETE FROM market_cache WHERE symbol = ?", (ticker.upper(),))
        else:
            # Clear everything
            cursor.execute("DELETE FROM ohlcv_cache")
            cursor.execute("DELETE FROM fundamentals_cache")
            cursor.execute("DELETE FROM market_cache")

        conn.commit()
        print(f"🗑️ Cache cleared (ticker={ticker}, type={cache_type})")

    finally:
        conn.close()


def get_cache_stats() -> Dict[str, Any]:
    """Get cache statistics"""
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        stats = {
            'ohlcv': {'count': 0, 'entries': []},
            'fundamentals': {'count': 0, 'entries': []},
            'market': {'count': 0, 'entries': []},
            'total_size_kb': 0
        }

        # OHLCV stats
        cursor.execute("""
            SELECT ticker, rows, source, cached_at, expires_at
            FROM ohlcv_cache
            ORDER BY ticker
        """)
        for row in cursor.fetchall():
            now = datetime.now(ET)
            expires = datetime.fromisoformat(row['expires_at'])
            is_expired = now >= expires
            stats['ohlcv']['entries'].append({
                'ticker': row['ticker'],
                'rows': row['rows'],
                'source': row['source'] if 'source' in row.keys() else 'yfinance',
                'cached_at': row['cached_at'],
                'expires_in': str(expires - now) if not is_expired else 'EXPIRED',
                'expired': is_expired
            })
        stats['ohlcv']['count'] = len(stats['ohlcv']['entries'])

        # Fundamentals stats
        cursor.execute("""
            SELECT ticker, source, cached_at, expires_at
            FROM fundamentals_cache
            ORDER BY ticker
        """)
        for row in cursor.fetchall():
            now = datetime.now(ET)
            expires = datetime.fromisoformat(row['expires_at'])
            is_expired = now >= expires
            stats['fundamentals']['entries'].append({
                'ticker': row['ticker'],
                'source': row['source'],
                'cached_at': row['cached_at'],
                'expires_in': str(expires - now) if not is_expired else 'EXPIRED',
                'expired': is_expired
            })
        stats['fundamentals']['count'] = len(stats['fundamentals']['entries'])

        # Market stats
        cursor.execute("""
            SELECT symbol, cached_at, expires_at
            FROM market_cache
            ORDER BY symbol
        """)
        for row in cursor.fetchall():
            now = datetime.now(ET)
            expires = datetime.fromisoformat(row['expires_at'])
            is_expired = now >= expires
            stats['market']['entries'].append({
                'symbol': row['symbol'],
                'cached_at': row['cached_at'],
                'expires_in': str(expires - now) if not is_expired else 'EXPIRED',
                'expired': is_expired
            })
        stats['market']['count'] = len(stats['market']['entries'])

        # Database size
        if DB_PATH.exists():
            stats['total_size_kb'] = round(DB_PATH.stat().st_size / 1024, 2)

        return stats

    finally:
        conn.close()


def _log_cache_event(conn, event_type: str, data_type: str, ticker: str):
    """Log cache event for analytics (optional)"""
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO cache_stats (event_type, data_type, ticker)
            VALUES (?, ?, ?)
        """, (event_type, data_type, ticker))
        conn.commit()
    except:
        pass  # Don't fail on logging errors


def get_cache_hit_rate(hours: int = 24) -> Dict[str, float]:
    """Calculate cache hit rate for the last N hours"""
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        since = (datetime.now(ET) - timedelta(hours=hours)).isoformat()

        cursor.execute("""
            SELECT data_type, event_type, COUNT(*) as cnt
            FROM cache_stats
            WHERE timestamp >= ?
            GROUP BY data_type, event_type
        """, (since,))

        results = {}
        counts = {}

        for row in cursor.fetchall():
            dtype = row['data_type']
            if dtype not in counts:
                counts[dtype] = {'hit': 0, 'miss': 0}
            counts[dtype][row['event_type']] = row['cnt']

        for dtype, c in counts.items():
            total = c['hit'] + c['miss']
            results[dtype] = round(c['hit'] / total * 100, 1) if total > 0 else 0.0

        return results

    finally:
        conn.close()


# =============================================================================
# PROVENANCE FUNCTIONS
# =============================================================================

def get_ticker_cache_info(ticker: str, cache_type: str) -> Optional[Dict[str, Any]]:
    """
    Get cache metadata for a specific ticker without the full data.
    Used by the Data Sources tab for provenance display.

    Args:
        ticker: Stock ticker symbol
        cache_type: 'ohlcv' or 'fundamentals'

    Returns:
        Dict with cached_at, expires_at, source (if fundamentals), expired status
        or None if not cached
    """
    ticker = ticker.upper()
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        now = datetime.now(ET)

        if cache_type == 'ohlcv':
            cursor.execute("""
                SELECT cached_at, expires_at, rows, period, source
                FROM ohlcv_cache WHERE ticker = ?
            """, (ticker,))
            row = cursor.fetchone()
            if not row:
                return None

            def _naive(dt_str):
                """Parse ISO datetime and strip timezone for naive comparison."""
                dt = datetime.fromisoformat(dt_str)
                return dt.replace(tzinfo=None) if dt.tzinfo else dt

            expires_dt = _naive(row['expires_at'])
            cached_dt  = _naive(row['cached_at'])
            now_naive  = datetime.now()
            is_expired = now_naive >= expires_dt

            return {
                'cached_at': row['cached_at'],
                'expires_at': row['expires_at'],
                'rows': row['rows'],
                'period': row['period'],
                'source': row['source'] if 'source' in row.keys() else 'yfinance',
                'expired': is_expired,
                'age_hours': round((now_naive - cached_dt).total_seconds() / 3600, 1),
                'expires_in': str(expires_dt - now_naive) if not is_expired else 'EXPIRED'
            }

        elif cache_type == 'fundamentals':
            cursor.execute("""
                SELECT cached_at, expires_at, source
                FROM fundamentals_cache WHERE ticker = ?
            """, (ticker,))
            row = cursor.fetchone()
            if not row:
                return None

            def _naive(dt_str):
                dt = datetime.fromisoformat(dt_str)
                return dt.replace(tzinfo=None) if dt.tzinfo else dt

            expires_dt = _naive(row['expires_at'])
            cached_dt  = _naive(row['cached_at'])
            now_naive  = datetime.now()
            is_expired = now_naive >= expires_dt

            return {
                'cached_at': row['cached_at'],
                'expires_at': row['expires_at'],
                'source': row['source'],
                'expired': is_expired,
                'age_days': round((now_naive - cached_dt).total_seconds() / 86400, 1),
                'expires_in': str(expires_dt - now_naive) if not is_expired else 'EXPIRED'
            }

        return None

    finally:
        conn.close()


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def warm_cache(tickers: list, fetch_func):
    """
    Pre-warm cache for a list of tickers.
    Useful for batch operations.

    Args:
        tickers: List of ticker symbols
        fetch_func: Function that takes ticker and returns (ohlcv_df, fundamentals_dict)
    """
    print(f"🔥 Warming cache for {len(tickers)} tickers...")

    for i, ticker in enumerate(tickers, 1):
        try:
            # Check if already cached and valid
            cached_ohlcv = get_cached_ohlcv(ticker)
            cached_fund = get_cached_fundamentals(ticker)

            if cached_ohlcv is not None and cached_fund is not None:
                print(f"  [{i}/{len(tickers)}] {ticker}: Already cached")
                continue

            # Fetch and cache
            ohlcv_df, fundamentals = fetch_func(ticker)

            if ohlcv_df is not None and not ohlcv_df.empty:
                set_cached_ohlcv(ticker, ohlcv_df)

            if fundamentals:
                set_cached_fundamentals(ticker, fundamentals)

            print(f"  [{i}/{len(tickers)}] {ticker}: Cached")

        except Exception as e:
            print(f"  [{i}/{len(tickers)}] {ticker}: ERROR - {e}")

    print("✅ Cache warming complete")


if __name__ == "__main__":
    # Test the cache manager
    print("Testing Cache Manager...")

    # Test market-aware expiry
    print(f"\nNext market close: {get_next_market_close()}")
    print(f"OHLCV expiry: {calculate_ohlcv_expiry()}")
    print(f"Fundamentals expiry: {calculate_fundamentals_expiry()}")

    # Test cache stats
    stats = get_cache_stats()
    print(f"\nCache stats: {json.dumps(stats, indent=2, default=str)}")
