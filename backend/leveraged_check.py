"""Leveraged Fund Check (Day 137). Plan: docs/claude/design/LEVERAGED_FUND_CHECK_PLAN_DAY137.md (Opus review applied).

Facts for a 2x/3x fund: the UNDERLYING's trend and realized volatility, the fund's own volatility and typical daily range, a rough
daily-reset drag estimate for a hold, and the recovery maths (what the underlying must do for the fund to get back to a level).
Facts only: no verdict words and no "too choppy" cutoff (the trader sets his own line). Never invents a number: a missing input gives null.

Definitions (pinned, the tests rely on them):
  * returns: SIMPLE daily returns from completed closes; volatility = POPULATION std (ddof=0) of the last VOL_WINDOW returns (flat series -> None).
  * drag (log-return gap) D = 1/2 * L * (L-1) * sigma_underlying^2 * HOLD_SESSIONS; as a percent: (1 - exp(-D)) * 100. Second-order estimate: ignores fees and financing.
  * recovery, smooth path ("best case, no swings"): underlying move = (1+G)^(1/L) - 1; with drag: ((1+G) * exp(D))^(1/L) - 1 (log form, never add percentages).
  * levels are CLOSES from the split-adjusted frame (the orchestrator delivers it), not intraday highs.
Pure functions below take plain pandas/floats; `build` does the fetching (normal provider chain, cache, breaker, attempt log).
"""
import logging
import math

import numpy as np
import pandas as pd

import data_quality
from breakout_detection import detect_breakout, prepare_breakout_frame
from constants import RESISTANCE_PROXIMITY_PCT, SUPPORT_PROXIMITY_PCT
from indicators import calculate_adx
from market_time import drop_empty_close, drop_forming_bar
from mean_reversion import calculate_rsi_short
from simple_sr import SimpleSRError, compute_simple_sr

logger = logging.getLogger(__name__)

VOL_WINDOW = 20          # completed sessions used for realized volatility ("the last 20")
HOLD_SESSIONS = 15       # the user's 2-3 week hold, as sessions; shown on the card
MAX_HOPS = 2             # SOXL.NE -> SOXL -> SOXX
LEVEL_WINDOWS = (20, 60, 252)
MIN_TREND_BARS = 200
ADX_MIN = 25             # trend rule (c): ADX above this. The user's Reddit-notes convention, NOT tested by STA (one place, Golden Rule 59)
RSI2_MIN_CLOSES = 10     # RSI(2) uses a 0.5-decay average: after 10 closes the first bar's weight is under 0.1%, so the warm-up value is gone (3 closes can print 100)
RANK_MIN_WINDOWS = 60    # fewest rolling 20-session windows for a swing ranking to mean anything (a new fund gets "not enough history")


# ---------- map walk ----------
def walk_map(symbol, loader=None):
    """Follow fund -> reference while the reference is itself a fund in the map.
    Returns {'chain': [{'symbol','multiple','twin','basis'}...], 'underlying': str|None, 'multiple': float|None, 'error': str|None}.
    multiple = product of the chain's multiples; None when any is unknown (drag and implied move are then skipped)."""
    loader = loader or data_quality.leveraged_reference
    sym = (symbol or '').upper()
    chain, seen, mult, unknown = [], set(), 1.0, False
    underlying, error = None, None
    cur = sym
    for _ in range(MAX_HOPS + 2):
        if not cur or cur.startswith('_'):
            break
        if cur in seen:
            error = 'cycle in leveraged_underlyings.json at %s' % cur
            break
        seen.add(cur)
        entry = loader(cur)
        if entry is None:
            underlying = cur if chain else None          # first non-fund symbol reached
            break
        m = entry.get('multiple')
        if isinstance(m, (int, float)) and not isinstance(m, bool) and m > 0:
            mult *= float(m)
        else:
            unknown = True
        chain.append({'symbol': cur, 'multiple': m if isinstance(m, (int, float)) else None,
                      'twin': bool(entry.get('twin')), 'basis': entry.get('basis')})
        if len(chain) > MAX_HOPS:
            error = 'more than %d hops from %s (map too deep)' % (MAX_HOPS, sym)
            underlying = None
            break
        cur = entry.get('reference')
        if not cur:
            underlying = None                              # QPUX / SPCL: no underlying matched
            break
    return {'chain': chain, 'underlying': underlying, 'multiple': None if unknown or not chain or error else mult, 'error': error}


# ---------- pure maths ----------
def realized_vol(close, window=VOL_WINDOW):
    """Population std of the last `window` simple daily returns, as a FRACTION (0.062 = 6.2%). None when there are fewer than
    `window` returns or the series did not move at all (nothing to measure)."""
    try:
        c = pd.Series(close, dtype='float64').dropna()
        r = c.pct_change().dropna()
        r = r[np.isfinite(r)]
        if len(r) < window:
            return None
        s = float(np.std(r.iloc[-window:].to_numpy(), ddof=0))
        return s if s > 0 and math.isfinite(s) else None
    except Exception:
        return None


def drag_log(multiple, sigma, sessions=HOLD_SESSIONS):
    """Log-return gap 1/2*L*(L-1)*sigma^2*n. None when an input is missing; 0.0 for L=1 (a twin has no drag of its own)."""
    if multiple is None or sigma is None or not (math.isfinite(multiple) and math.isfinite(sigma)) or sessions <= 0:
        return None
    return 0.5 * multiple * (multiple - 1.0) * sigma * sigma * sessions


def drag_percent(d):
    return None if d is None else (1.0 - math.exp(-d)) * 100.0


def implied_underlying_move(gain, multiple, drag=0.0):
    """Underlying move (fraction) needed for the fund to gain `gain` (fraction). drag=0 is the smooth best case."""
    try:
        if gain is None or multiple is None or multiple <= 0 or gain <= -1:
            return None
        return ((1.0 + gain) * math.exp(drag or 0.0)) ** (1.0 / multiple) - 1.0
    except (OverflowError, ValueError):
        return None


def recovery_rows(close, multiple, drag):
    """For the highest CLOSE of the last 20/60/252 sessions that is above the last close: the fund gain needed, the smooth-path
    underlying move, and the underlying move with the drag added. Levels at or below the last close are skipped (nothing to recover)."""
    c = pd.Series(close, dtype='float64').dropna()
    if len(c) < 2:
        return []
    last = float(c.iloc[-1])
    rows, seen = [], set()
    for w in LEVEL_WINDOWS:
        if len(c) < w:
            continue
        lvl = float(c.iloc[-w:].max())
        key = round(lvl, 6)
        if lvl <= last or key in seen:
            continue
        seen.add(key)
        g = lvl / last - 1.0
        rows.append({'window': w, 'level': lvl, 'gain_pct': g * 100.0,
                     'smooth_underlying_pct': _pct(implied_underlying_move(g, multiple)),
                     'with_drag_underlying_pct': _pct(implied_underlying_move(g, multiple, drag)) if drag is not None else None})
    return rows


def _pct(x):
    return None if x is None else x * 100.0


def trend_facts(df):
    """Underlying (or fund) trend facts on COMPLETED bars: close, 20/50/200-day simple averages, whether the 50-day is higher than
    five sessions ago, ADX with +DI/-DI (the app's own backend ADX). Anything it cannot compute is None."""
    out = {'close': None, 'sma20': None, 'sma50': None, 'sma200': None, 'sma50_rising': None,
           'adx': None, 'di_plus': None, 'di_minus': None, 'bars': 0}
    if df is None or len(df) == 0:
        return out
    c = df['close'].astype('float64')
    out['bars'] = int(len(c))
    out['close'] = float(c.iloc[-1])
    for n in (20, 50, 200):
        if len(c) >= n:
            out['sma%d' % n] = float(c.iloc[-n:].mean())
    if len(c) >= 55:
        out['sma50_rising'] = bool(c.iloc[-50:].mean() > c.iloc[-55:-5].mean())
    try:
        a = calculate_adx(pd.Series(df['high'].values), pd.Series(df['low'].values), pd.Series(c.values))
        if a:
            out['adx'], out['di_plus'], out['di_minus'] = a['adx'], a['di_plus'], a['di_minus']
    except Exception as e:      # calculate_adx already catches; belt and braces, never a 500
        logger.warning('leveraged_check ADX failed: %s', type(e).__name__)
    return out


def median_range_pct(df, window=VOL_WINDOW):
    """MEDIAN of (high-low)/close over the last `window` completed sessions, in percent. None when short or no real range."""
    try:
        d = df.iloc[-window:]
        if len(d) < window:
            return None
        r = ((d['high'] - d['low']) / d['close']).astype('float64')
        r = r[np.isfinite(r)]
        if len(r) < window:
            return None
        m = float(np.median(r.to_numpy())) * 100.0
        return m if m > 0 else None
    except Exception:
        return None


def _zone(z):
    return None if z is None else {'low': z['low'], 'high': z['high'], 'swings': z['swings']}


def underlying_read(df):
    """What STA's own engines say about the UNDERLYING (Day 139, plan LEVERAGED_UNDERLYING_READ_PLAN_DAY139.md). The same three engines the
    Analyze page runs on a stock, run on the underlying's completed bars the card already fetched (no extra fetch). Reuse, not a copy:
    simple_sr.compute_simple_sr (nearest support / resistance zone), breakout_detection.detect_breakout (60-day high), RSI(2) from
    mean_reversion.calculate_rsi_short. Facts only; each part fails alone. Expected not-enough-data errors give the engine's own message
    (no URL in it); anything else is logged with the class name and returns the class only. Never a made-up number: a part that cannot be
    computed is None and `errors` says why. RSI(14) is deliberately NOT here (not an STA engine number; Day 139 decision)."""
    out = {'levels': None, 'breakout': None, 'rsi2': None, 'errors': {}}
    try:
        sr = compute_simple_sr(df)
        zones = sr.get('zones') or []
        pick = lambda side: next((z for z in zones if z.get('nearest') is True and z.get('side') == side), None)
        out['levels'] = {'support': _zone(pick('support')), 'resistance': _zone(pick('resistance')),
                         'support_window_pct': SUPPORT_PROXIMITY_PCT * 100.0, 'resistance_window_pct': RESISTANCE_PROXIMITY_PCT * 100.0}
    except SimpleSRError as e:
        out['errors']['levels'] = str(e)
    except Exception as e:
        logger.warning('leveraged_check: underlying levels failed: %s', type(e).__name__)
        out['errors']['levels'] = type(e).__name__
    try:
        frame, _ = prepare_breakout_frame(df)
        b = detect_breakout(frame)
        out['breakout'] = {'level': b['breakoutLevel'], 'pct_from_level': b['pctFromLevel'], 'date': b['breakoutDate']}
    except ValueError as e:
        out['errors']['breakout'] = str(e)
    except Exception as e:
        logger.warning('leveraged_check: underlying breakout failed: %s', type(e).__name__)
        out['errors']['breakout'] = type(e).__name__
    try:
        closes = df['close'].astype('float64').dropna()
        r = calculate_rsi_short(closes, 2) if len(closes) >= RSI2_MIN_CLOSES else pd.Series(dtype='float64')
        v = float(r.iloc[-1]) if len(r) else float('nan')
        if math.isfinite(v):
            out['rsi2'] = v
        else:
            out['errors']['rsi2'] = 'not enough history (needs %d closes) or no movement' % RSI2_MIN_CLOSES
    except Exception as e:
        logger.warning('leveraged_check: underlying RSI(2) failed: %s', type(e).__name__)
        out['errors']['rsi2'] = type(e).__name__
    return out


def _all(parts):
    """Three-valued AND: any known-False part -> False; otherwise any unknown part -> None; otherwise True."""
    if any(p is False for p in parts):
        return False
    if any(p is None for p in parts):
        return None
    return True


def _gt(a, b):
    """a > b as True/False, or None when either is missing. Strict: a tie is False."""
    return None if a is None or b is None else bool(a > b)


def checklist(t):
    """The user's four trend rules (Reddit notes, NOT tested by STA) on the underlying's trend facts (`trend_facts`).
    Returns [{'id','label','met'}] with met True / False / None (unknown: an input is missing and no part is already False).
    ADX and the DIs are the rounded values the page shows, so a strict '>' agrees with the screen (ADX 25.0 is not above 25)."""
    t = t or {}
    above50 = _gt(t.get('close'), t.get('sma50'))
    return [
        {'id': 'above_rising_50', 'label': 'Price above a rising 50-day', 'met': _all([above50, t.get('sma50_rising')])},
        {'id': 'sma20_over_sma50', 'label': '20-day above 50-day', 'met': _gt(t.get('sma20'), t.get('sma50'))},
        {'id': 'adx_di', 'label': 'ADX above %d, +DI above \u2212DI' % ADX_MIN,
         'met': _all([_gt(t.get('adx'), ADX_MIN), _gt(t.get('di_plus'), t.get('di_minus'))])},
        {'id': 'above_200', 'label': 'Price above 200-day', 'met': _gt(t.get('close'), t.get('sma200'))},
    ]


def vol_rank(close, window=VOL_WINDOW, min_windows=RANK_MIN_WINDOWS):
    """Where the CURRENT 20-session swing sits among every rolling 20-session window of the same series.
    current_pct / median_pct are percents (same population-std maths as realized_vol, so current_pct == realized_vol * 100 exactly).
    rank_pct = share of the OTHER windows strictly below the current one (0-100); is_max = the current window is strictly above every other.
    first_date / span_days say how much history the ranking really covers (a young fund must not claim "2 years").
    None when there are fewer than `min_windows` windows or the current window did not move at all."""
    try:
        c = pd.Series(close, dtype='float64').dropna()
        r = c.pct_change().dropna()
        r = r[np.isfinite(r)]
        n = len(r) - window + 1
        if n < min_windows:
            return None
        v = r.to_numpy()
        cur = float(np.std(v[-window:], ddof=0))                     # the very call realized_vol makes
        if not (cur > 0 and math.isfinite(cur)):
            return None
        sig = np.array([float(np.std(v[i:i + window], ddof=0)) for i in range(n)])
        others = sig[:-1]
        idx = c.index
        span = (idx[-1] - idx[0]).days if isinstance(idx, pd.DatetimeIndex) else None
        return {'current_pct': cur * 100.0, 'median_pct': float(np.median(sig)) * 100.0,
                'rank_pct': float(np.mean(others < cur)) * 100.0, 'windows': int(n), 'is_max': bool(cur > others.max()),
                'first_date': str(idx[0])[:10] if isinstance(idx, pd.DatetimeIndex) else None, 'span_days': span}
    except Exception:
        return None


def clean(x):
    """JSON-safe copy: numpy -> python, NaN/inf -> None (NaN is not valid JSON)."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        f = float(x)
        return f if math.isfinite(f) else None
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


# ---------- fetch + assemble ----------
def _frame(dp, symbol):
    """(completed-bars frame, newest_date, error_text). Error text = exception CLASS only (never a message or URL)."""
    try:
        raw = dp.get_ohlcv(symbol, '2y')
        raw = drop_empty_close(raw, symbol)
        df, _ = drop_forming_bar(raw)
        if df is None or len(df) == 0:
            return None, None, 'no bars'
        return df, str(df.index[-1])[:10], None
    except Exception as e:
        logger.warning('leveraged_check: %s fetch failed: %s', symbol, type(e).__name__)
        return None, None, type(e).__name__


def build(ticker, dp, hold=HOLD_SESSIONS):
    """The /api/leveraged/<ticker> payload. {'applicable': False} for a ticker that is not in the map."""
    sym = (ticker or '').upper()
    if not data_quality.leveraged_reference(sym):
        return {'applicable': False, 'ticker': sym}
    walk = walk_map(sym)
    L = walk['multiple']
    out = {'applicable': True, 'ticker': sym, 'chain': walk['chain'], 'multiple': L, 'hold_sessions': hold,
           'vol_window': VOL_WINDOW, 'map_error': walk['error'], 'notes': []}

    fdf, fdate, ferr = _frame(dp, sym)
    fund = {'symbol': sym, 'newest_date': fdate, 'error': ferr, 'bars': int(len(fdf)) if fdf is not None else 0,
            'close': None, 'vol': None, 'median_range_pct': None}
    if fdf is not None:
        fclose = fdf['close'].astype('float64')
        fund.update(close=float(fclose.iloc[-1]), vol=_pct(realized_vol(fclose)), median_range_pct=median_range_pct(fdf))
        fund['vol_rank'] = vol_rank(fclose)
    out['fund'] = fund

    und = {'symbol': walk['underlying'], 'newest_date': None, 'error': None, 'vol': None}
    sigma = None
    if walk['underlying']:
        udf, udate, uerr = _frame(dp, walk['underlying'])
        und.update(newest_date=udate, error=uerr)
        if udf is not None:
            und.update(trend_facts(udf))
            sigma = realized_vol(udf['close'])
            und['vol'] = _pct(sigma)
            und['checklist'] = checklist(und)
            und['vol_rank'] = vol_rank(udf['close'])
            und['read'] = underlying_read(udf)
    else:
        out['notes'].append('no underlying matched for this fund')
    out['underlying'] = und

    d = drag_log(L, sigma, hold) if walk['underlying'] else None
    out['drag'] = {'log': d, 'percent': drag_percent(d), 'sigma_pct': _pct(sigma), 'window': VOL_WINDOW, 'hold_sessions': hold}
    if L is None:
        out['notes'].append('leverage multiple not known: drag and implied underlying moves are skipped')
    out['recovery'] = recovery_rows(fdf['close'], L, d) if fdf is not None else []
    return clean(out)
