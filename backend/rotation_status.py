"""
Facts about a rotation list (Sectors tab): the date its numbers are measured to, and why a fund is missing.
One place for both /api/sectors/rotation and /api/sectors/sub-industry (Golden Rule 59).
Plan: docs/claude/design/SECTORS_TAB_FIX_PLAN_DAY140.md. Pure functions: no Flask, no network.

"Old" and "behind" are always judged on FINISHED days (today's bar before 16:30 ET dropped), because each
price frame is cached on its own clock: on a normal day one frame holds today's unfinished bar and another
does not, and that is not a fault. No new threshold: the "days behind" rule is data_quality.price_freshness.
"""
import pandas as pd

import data_quality
from market_time import drop_forming_bar, is_forming_bar
from rrg import TooShortError

# The only reasons a person ever sees. Provider text goes to the server log, never into an answer.
NO_PRICES = 'no prices returned'
TOO_SHORT = 'not enough history'
CALC_FAILED = 'could not calculate'
FETCH_FAILED = 'price download failed'
RETRYABLE = (NO_PRICES, CALC_FAILED, FETCH_FAILED)   # worth asking again soon; "not enough history" is not

RETRY_MINUTES = 10   # how long a list with a download problem is kept


def reason_for(exc):
    """The plain reason for a failure inside the strength calculation."""
    return TOO_SHORT if isinstance(exc, TooShortError) else CALC_FAILED


def _naive(series):
    """Copy of a price series with a tz-naive, date-only index and no empty values."""
    s = series.dropna()
    idx = pd.DatetimeIndex(s.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    s = s.copy()
    s.index = idx.normalize()
    # one row per day: drop_forming_bar removes only the LAST row, so a repeated "today" would otherwise count as finished
    return s[~s.index.duplicated(keep='last')].sort_index()


def _last_finished(series, now=None):
    """Last date of `series` that is not today's unfinished bar, as YYYY-MM-DD, or None."""
    if len(series) == 0:
        return None
    done, _ = drop_forming_bar(series.to_frame('close'), now=now)
    return str(done.index[-1])[:10] if len(done) else None


def row_dates(fund_close, spy_close, now=None):
    """{asOf, finishedAsOf, unfinished} for one row: its numbers are measured on the dates fund and SPY share."""
    f, s = _naive(fund_close), _naive(spy_close)
    common = f.index.intersection(s.index)
    if len(common) == 0:
        return {'asOf': None, 'finishedAsOf': None, 'unfinished': False}
    shared = f.loc[common].sort_index()
    as_of = str(shared.index[-1])[:10]
    return {'asOf': as_of, 'finishedAsOf': _last_finished(shared, now), 'unfinished': is_forming_bar(as_of, now)}


def list_status(rows, spy_close, fund_closes, fetched_at, saved=None, now=None):
    """The `dataStatus` block of one list.
    rows: the rows the page shows (each with row_dates keys). spy_close / fund_closes: the raw series.
    saved: {symbol: cached_at} for frames served from an expired saved copy because every source failed.
    fetched_at: tz-aware New York time the list was built."""
    saved = saved or {}
    dated = [r for r in rows if r.get('asOf')]
    finished = [r['finishedAsOf'] for r in dated if r.get('finishedAsOf')]
    out = {
        'asOf': max((r['asOf'] for r in dated), default=None),
        'finishedAsOf': max(finished, default=None),
        'unfinished': any(r['unfinished'] for r in dated),
        'unfinishedRows': sum(bool(r['unfinished']) for r in dated),
        'rows': len(dated),
        'fetchedAt': fetched_at.isoformat(timespec='seconds'),
        'spyEnds': _last_finished(_naive(spy_close).sort_index(), now),
        'newestFundDate': max((d for d in (_last_finished(_naive(c).sort_index(), now) for c in fund_closes.values()) if d), default=None),
        'sessionsBehind': None,
        'behindLevel': 'PASS',
        'savedCopy': sorted(saved),
        'maybePartial': False,
    }
    if out['finishedAsOf']:
        facts = data_quality.price_freshness(pd.DataFrame({'close': [1.0]}, index=[pd.Timestamp(out['finishedAsOf'])]), now=now)
        out['sessionsBehind'], out['behindLevel'] = facts['sessionsBehind'], facts['behindLevel']
    series_by_symbol = {**fund_closes, 'SPY': spy_close}
    for symbol, cached_at in saved.items():
        series = series_by_symbol.get(symbol)
        if series is not None and data_quality.price_freshness(_naive(series).to_frame('close'), True, cached_at, now=now)['maybePartial']:
            out['maybePartial'] = True
    return out


def retry_needed(reasons, saved=None):
    """True when the list should be asked for again soon: a download or calculation failed, or a saved copy was used."""
    return bool(saved) or any(r in RETRYABLE for r in reasons)
