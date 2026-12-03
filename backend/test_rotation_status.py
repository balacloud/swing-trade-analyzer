#!/usr/bin/env python3
"""
Offline tests for the Sectors tab fixes (plan SECTORS_TAB_FIX_PLAN_DAY140.md): 1-week/1-month counting, data
dates, missing funds and how long a list is kept. No network, no live cache: yfinance, the data provider and the
Context-tab (FRED) calls are faked, and every database path points into a temp folder BEFORE backend is imported.
Run: cd backend && venv/bin/python test_rotation_status.py
"""
import contextlib
import io
import json
import sys
import tempfile
from datetime import datetime as real_datetime
from pathlib import Path

TMP = Path(tempfile.mkdtemp())
import cache_manager  # noqa: E402
cache_manager.DB_PATH = TMP / 'cache.db'
import providers.attempt_log, providers.circuit_breaker, providers.rate_limiter  # noqa: E402,E401
for _m in (providers.attempt_log, providers.circuit_breaker, providers.rate_limiter):
    _m.DB_PATH = str(TMP / 'state.db')
with contextlib.redirect_stdout(io.StringIO()):
    import backend  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import market_time  # noqa: E402
import rotation_status as rs  # noqa: E402
from market_time import MARKET_TZ  # noqa: E402
from rrg import TooShortError, session_change  # noqa: E402

assert str(cache_manager.DB_PATH).startswith(str(TMP))
fails = 0


def check(name, cond, detail=''):
    global fails
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else f'  {detail}'))
    fails += 0 if cond else 1


def at(text):
    return real_datetime.strptime(text, '%Y-%m-%d %H:%M').replace(tzinfo=MARKET_TZ)


class Clock:
    """Sets "now" for backend, cache_manager and market_time together."""

    def __init__(self, text):
        self.text = text

    def __enter__(self):
        text = self.text

        class Fake(real_datetime):
            @classmethod
            def now(cls, tz=None):
                naive = real_datetime.strptime(text, '%Y-%m-%d %H:%M')
                if tz is None:
                    return naive
                return tz.localize(naive) if hasattr(tz, 'localize') else naive.replace(tzinfo=tz)

        self.old = (backend.datetime, cache_manager.datetime, market_time.datetime, rs.data_quality.expected_last_session)
        backend.datetime = cache_manager.datetime = market_time.datetime = Fake
        original = self.old[3]
        rs.data_quality.expected_last_session = lambda now=None: original(now or pd.Timestamp(text, tz=MARKET_TZ))
        return self

    def __exit__(self, *a):
        backend.datetime, cache_manager.datetime, market_time.datetime, rs.data_quality.expected_last_session = self.old


# ------------------------------------------------------------------ 1. week / month
hand = pd.Series([float(v) for v in range(100, 130)])          # last = 129
check('week = 5 sessions back', session_change(hand, 5) == round((129 / 124 - 1) * 100, 2), session_change(hand, 5))
check('month = 21 sessions back', session_change(hand, 21) == round((129 / 108 - 1) * 100, 2), session_change(hand, 21))
check('exactly 5 rows: no week', session_change(hand.iloc[:5], 5) is None)
check('6 rows: week exists', session_change(hand.iloc[:6], 5) is not None)
zero = hand.copy()
zero.iloc[-6] = 0.0
check('zero base -> None', session_change(zero, 5) is None)
nan = hand.copy()
nan.iloc[-1] = np.nan
check('empty last price -> None', session_change(nan, 5) is None)

# ------------------------------------------------------------------ fakes for the routes
SIZE = ['QQQ', 'MDY', 'IWM']
TICKERS = ['SPY'] + list(backend.SECTOR_ETF_MAP) + SIZE


def make_series(end, n=502):
    idx = pd.bdate_range(end=end, periods=n)
    out = {}
    for k, t in enumerate(sorted(set(TICKERS) | {v['proxy'] for v in backend.SUB_INDUSTRY_CLUSTERS.values()})):
        gen = np.random.default_rng(k)
        out[t] = pd.Series(100 * np.exp(np.cumsum(gen.normal(0, 0.01, n))), index=idx)
    return out


class Resp:
    def __init__(self, d):
        self.d = d

    def get_json(self):
        return self.d


backend.get_cycles_endpoint = lambda: Resp({'cards': []})
backend.get_econ_endpoint = lambda: Resp({'cards': []})


def fake_download(series):
    def download(tickers, **kw):
        return pd.concat({t: pd.DataFrame({'Close': series[t]}) for t in tickers if t in series}, axis=1)
    return download


class Provider:
    def __init__(self, series, fail=(), saved=None):
        self.series, self.fail, self.saved = series, fail, saved or {}

    def get_ohlcv(self, ticker, period='2y'):
        if ticker in self.fail:
            raise RuntimeError('HTTP 403 for https://x.example?apikey=SECRET123')
        df = pd.DataFrame({'close': self.series[ticker].dropna()})
        if ticker in self.saved:
            df.attrs.update(served_from='stale_cache', cached_at=self.saved[ticker])
        return df


def clear():
    with contextlib.redirect_stdout(io.StringIO()):
        cache_manager.clear_cache(cache_type='market')


def call(fn, path, keep=False):
    if not keep:
        clear()
    with backend.app.test_request_context(path), contextlib.redirect_stdout(io.StringIO()):
        out = fn()
    resp, code = out if isinstance(out, tuple) else (out, 200)
    return code, resp.get_data(as_text=True)


def sectors(series, keep=False):
    backend.yf.download = fake_download(series)
    code, raw = call(backend.get_sector_rotation, '/api/sectors/rotation', keep)
    return code, strict(raw)


def sub(provider, keep=False):
    backend.DATA_PROVIDER_AVAILABLE = True
    backend.get_data_provider = lambda: provider
    code, raw = call(backend.get_sub_industry_rotation, '/api/sectors/sub-industry', keep)
    check('sub answer never carries provider text', 'SECRET123' not in raw)
    return code, strict(raw)


def strict(raw):
    def bad(x):
        raise ValueError(f'not valid JSON: {x}')
    return json.loads(raw, parse_constant=bad)


def kept_until(key):
    conn = cache_manager.get_db_connection()
    row = conn.execute('SELECT expires_at FROM market_cache WHERE symbol = ?', (key,)).fetchone()
    conn.close()
    return None if row is None else real_datetime.fromisoformat(row[0]).strftime('%a %m-%d %H:%M')


# ------------------------------------------------------------------ 2 + 3. sector route
with Clock('2026-12-03 11:14'):
    S = make_series('2026-12-03')
    code, j = sectors(S)
    x = next(r for r in j['sectors'] if r['etf'] == 'XLK')
    check('route week = 5 sessions', x['weekChange'] == session_change(S['XLK'], 5), (x['weekChange'], session_change(S['XLK'], 5)))
    check('route month = 21 sessions', x['monthChange'] == session_change(S['XLK'], 21))
    st = j['dataStatus']
    check('complete list: nothing missing', j['missing'] == [] and j['sectorCount'] == 11 and len(j['size_rotation']) == 3)
    check('during the day: unfinished', st['unfinished'] and st['asOf'] == '2026-12-03' and st['finishedAsOf'] == '2026-12-02', st)
    check('during the day: no warnings facts', st['behindLevel'] == 'PASS' and st['spyEnds'] == st['newestFundDate'] and not st['savedCopy'], st)
    check('fetch time is New York with offset', st['fetchedAt'] == '2026-12-03T11:14:00-05:00', st['fetchedAt'])
    check('unfinished list is not kept past 16:30 today', kept_until('SECTOR_ROTATION') == 'Thu 12-03 16:30', kept_until('SECTOR_ROTATION'))

    bad = dict(S)
    bad['XLK'] = S['XLK'] * np.nan
    code, j = sectors(bad)
    check('failed sector is named', [(m['etf'], m['reason'], m['group']) for m in j['missing']] == [('XLK', rs.NO_PRICES, 'sector')], j['missing'])
    check('count is 10', j['sectorCount'] == 10)
    check('failed sector: kept 10 minutes only', kept_until('SECTOR_ROTATION') == 'Thu 12-03 11:24', kept_until('SECTOR_ROTATION'))

    gone = {k: v for k, v in S.items() if k != 'IWM'}
    code, j = sectors(gone)
    check('size fund absent from the download is named', [(m['etf'], m['group']) for m in j['missing']] == [('IWM', 'size')], j['missing'])

    code, j = sectors({k: v for k, v in S.items() if k != 'XLC'})
    check('sector absent from the download is named', [(m['etf'], m['group'], m['reason']) for m in j['missing']] == [('XLC', 'sector', rs.NO_PRICES)], j['missing'])

    young = dict(S)
    young['XLRE'] = S['XLRE'].where(S['XLRE'].index >= S['XLRE'].index[-20])
    code, j = sectors(young)
    check('20-bar fund: not enough history', [m['reason'] for m in j['missing']] == [rs.TOO_SHORT], j['missing'])
    check('not enough history does not shorten the cache', kept_until('SECTOR_ROTATION') == 'Thu 12-03 16:30', kept_until('SECTOR_ROTATION'))

    z = dict(S)
    z['XLB'] = S['XLB'].copy()
    z['XLB'].iloc[-6] = 0.0
    code, j = sectors(z)                       # strict() raises on Infinity
    x = next((r for r in j['sectors'] if r['etf'] == 'XLB'), None)
    check('zero price 5 days back: valid answer, week is empty', code == 200 and (x is None or x['weekChange'] is None), x)

    allbad = {t: (v if t in ('SPY', 'QQQ', 'MDY', 'IWM') else v * np.nan) for t, v in S.items()}
    code, j = sectors(allbad)
    check('all sectors fail: error, nothing saved', code == 500 and 'error' in j and kept_until('SECTOR_ROTATION') is None, (code, j))
    code, j = sectors({**S, 'SPY': S['SPY'] * np.nan})
    check('SPY fails: error, nothing saved', code == 500 and kept_until('SECTOR_ROTATION') is None)

    old = dict(S)
    old['XLE'] = S['XLE'].iloc[:-6]
    code, j = sectors(old)
    x = next(r for r in j['sectors'] if r['etf'] == 'XLE')
    check('old fund is shown with its own date', x['finishedAsOf'] == str(S['XLE'].index[-7].date()) < j['dataStatus']['finishedAsOf'], x)

    lag = dict(S)
    lag['SPY'] = S['SPY'].iloc[:-5]
    code, j = sectors(lag)
    st = j['dataStatus']
    check('SPY lagging is visible in the facts', st['spyEnds'] < st['newestFundDate'], st)
    check('SPY 5 days old: days-behind warning', st['behindLevel'] in ('WARN', 'FAIL') and st['sessionsBehind'] >= 3, st)

with Clock('2026-12-03 16:05'):
    sectors(S)
    check('16:05 fetch is not kept (still "not finished") past 16:30 today', kept_until('SECTOR_ROTATION') == 'Thu 12-03 16:30', kept_until('SECTOR_ROTATION'))
with Clock('2026-12-03 16:45'):
    code, j = sectors(S)
    check('after 16:30: finished day', not j['dataStatus']['unfinished'] and j['dataStatus']['finishedAsOf'] == '2026-12-03', j['dataStatus'])
    check('after 16:30: normal expiry', kept_until('SECTOR_ROTATION') == 'Fri 12-04 16:30', kept_until('SECTOR_ROTATION'))
    sectors({**S, 'XLK': S['XLK'] * np.nan})
    check('10-minute limit after hours', kept_until('SECTOR_ROTATION') == 'Thu 12-03 16:55', kept_until('SECTOR_ROTATION'))

friday = make_series('2026-12-04')
for label, now, end, behind in [('Saturday', '2026-12-05 11:00', '2026-12-04', 0), ('Monday before open', '2026-12-07 08:00', '2026-12-04', 1),
                                ('Friday 17:00 read Monday', '2026-12-04 17:00', '2026-12-04', 0), ('Christmas Eve', '2026-12-24 17:00', '2026-12-24', 0),
                                ('day after Christmas holiday', '2026-12-28 08:00', '2026-12-24', 2)]:
    with Clock(now):
        code, j = sectors(make_series(end))
        st = j['dataStatus']
        check(f'{label}: no false warning', st['behindLevel'] == 'PASS' and st['sessionsBehind'] == behind and not st['unfinished'], st)
with Clock('2026-11-27 14:00'):                 # early close: still "not finished" until 16:30 (known limit, market_time.py)
    code, j = sectors(make_series('2026-11-27'))
    check('early-close day reads unfinished until 16:30', j['dataStatus']['unfinished'])

# ------------------------------------------------------------------ sub-industry route
with Clock('2026-12-03 11:20'):
    code, j = sub(Provider(S))
    st = j['dataStatus']
    check('sub complete: 21 clusters, no retry', len(j['clusters']) == 21 and not any(c['error'] for c in j['clusters']))
    check('sub status counts the shown rows only', st['rows'] == sum(not c['coveredBySector'] for c in j['clusters']), st['rows'])

    # the normal morning: SPY saved last evening ends Dec 2, funds fetched now include Dec 3
    morning = {**S, 'SPY': S['SPY'].iloc[:-1]}
    code, j = sub(Provider(morning))
    st = j['dataStatus']
    check('normal morning: no SPY or old-row warning', st['spyEnds'] == st['newestFundDate'] == '2026-12-02' and not st['unfinished']
          and all(c['finishedAsOf'] == st['finishedAsOf'] for c in j['clusters']), st)
    check('normal morning: normal expiry', kept_until('SUB_INDUSTRY_ROTATION') == 'Thu 12-03 16:30')

    mixed = {**S, 'SMH': S['SMH'].iloc[:-1]}
    code, j = sub(Provider(mixed))
    st = j['dataStatus']
    check('mixed rows: some include the unfinished day', st['unfinished'] and 0 < st['unfinishedRows'] < st['rows'], st)
    check('mixed rows: none is "old"', all(c['finishedAsOf'] == st['finishedAsOf'] for c in j['clusters']))

with Clock('2026-12-03 17:00'):
    code, j = sub(Provider(S, fail=('SMH',)))
    x = next(c for c in j['clusters'] if c['proxy'] == 'SMH')
    check('failed download: plain reason, retryable', x['error'] == rs.FETCH_FAILED and x['retryable'], x)
    check('failed download: kept 10 minutes', kept_until('SUB_INDUSTRY_ROTATION') == 'Thu 12-03 17:10', kept_until('SUB_INDUSTRY_ROTATION'))
    code, j = sub(Provider({**S, 'SMH': S['SMH'].iloc[-20:]}))
    x = next(c for c in j['clusters'] if c['proxy'] == 'SMH')
    check('young fund: not enough history, not retryable', x['error'] == rs.TOO_SHORT and not x['retryable'], x)
    check('young fund: normal expiry', kept_until('SUB_INDUSTRY_ROTATION') == 'Fri 12-04 16:30', kept_until('SUB_INDUSTRY_ROTATION'))
    code, j = sub(Provider(S, fail=tuple(v['proxy'] for v in backend.SUB_INDUSTRY_CLUSTERS.values())))
    check('all proxies fail: list returned, kept 10 minutes', code == 200 and kept_until('SUB_INDUSTRY_ROTATION') == 'Thu 12-03 17:10')
    code, j = sub(Provider(S, saved={'SMH': '2026-12-03T16:45:00-05:00'}))
    check('saved copy is named and kept 10 minutes', j['dataStatus']['savedCopy'] == ['SMH'] and not j['dataStatus']['maybePartial']
          and kept_until('SUB_INDUSTRY_ROTATION') == 'Thu 12-03 17:10', (j['dataStatus'], kept_until('SUB_INDUSTRY_ROTATION')))
    code, j = sub(Provider(S, saved={'SPY': '2026-12-03T11:00:00-05:00'}))
    check('saved copy written before its close: may be partial', j['dataStatus']['maybePartial'], j['dataStatus'])
    code, j = sub(Provider(S, fail=('SPY',)))
    check('SPY fails on sub: plain error, nothing saved', code == 500 and kept_until('SUB_INDUSTRY_ROTATION') is None, j)

with Clock('2026-12-03 11:00'):
    base = pd.Series(np.arange(30.) + 1, index=pd.bdate_range(end='2026-12-03', periods=30))
    twice = pd.concat([base, base.iloc[-1:]])
    d = rs.row_dates(twice, base, at('2026-12-03 11:00'))
    check("today's bar repeated: still not a finished day", d == {'asOf': '2026-12-03', 'finishedAsOf': '2026-12-02', 'unfinished': True}, d)
    d = rs.row_dates(base.tz_localize('America/New_York'), base, at('2026-12-03 11:00'))
    check('time-zone-aware fund against plain SPY dates', d['asOf'] == '2026-12-03', d)
    d = rs.row_dates(base.iloc[:0], base, at('2026-12-03 11:00'))
    check('empty fund series: no dates, no crash', d['asOf'] is None and not d['unfinished'], d)

# ------------------------------------------------------------------ a clear cancels older saves
with Clock('2026-12-03 17:00'):
    class ClearsMidway(Provider):
        def get_ohlcv(self, ticker, period='2y'):
            if ticker == 'SMH':
                with contextlib.redirect_stdout(io.StringIO()):
                    cache_manager.clear_cache(cache_type='market')
            return super().get_ohlcv(ticker, period)
    code, j = sub(ClearsMidway(S))
    check('cleared while fetching: answered, but not saved', code == 200 and kept_until('SUB_INDUSTRY_ROTATION') is None, kept_until('SUB_INDUSTRY_ROTATION'))
    code, j = sub(Provider(S), keep=True)
    check('next request fetches again and saves', not j.get('cached') and kept_until('SUB_INDUSTRY_ROTATION') == 'Fri 12-04 16:30')
    base_download = fake_download(S)

    def clearing_download(tickers, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            cache_manager.clear_cache(cache_type='market')
        return base_download(tickers, **kw)
    backend.yf.download = clearing_download
    code, raw = call(backend.get_sector_rotation, '/api/sectors/rotation')
    check('sector list cleared while fetching: not saved', code == 200 and kept_until('SECTOR_ROTATION') is None)
    with contextlib.redirect_stdout(io.StringIO()):
        g = cache_manager.market_generation()
        cache_manager.clear_cache(cache_type='ohlcv')
        check('a price-only clear does not cancel list saves', cache_manager.market_generation() == g)
        cache_manager.clear_cache()
        check('a full clear does', cache_manager.market_generation() == g + 1)
        cache_manager.set_cached_market('X', {'a': 1})
    check('callers without a generation save as before', kept_until('X') == 'Fri 12-04 16:30', kept_until('X'))

check('too-short history raises TooShortError', rs.reason_for(TooShortError('x')) == rs.TOO_SHORT and rs.reason_for(ValueError('x')) == rs.CALC_FAILED)
print(f'\n{fails} failed')
sys.exit(1 if fails else 0)
