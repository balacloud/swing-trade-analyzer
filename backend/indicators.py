"""Shared indicator functions (Day 137, plan LEVERAGED_FUND_CHECK_PLAN_DAY137.md).
calculate_adx moved here, byte for byte, from backend.py so leveraged_check.py can use it without importing the Flask app.
backend.py re-exports it (`from indicators import calculate_adx`), so `backend.calculate_adx` and every caller are unchanged."""
import pandas as pd


def calculate_adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> dict:
    """
    Calculate ADX (Average Directional Index) using Wilder's method.

    ADX measures trend strength (0-100):
    - < 20: No trend (choppy)
    - 20-25: Weak trend developing
    - 25-40: Strong trend
    - > 40: Very strong trend

    Parameters
    ----------
    high : pd.Series
        High prices
    low : pd.Series
        Low prices
    close : pd.Series
        Close prices
    period : int
        ADX period (default 14)

    Returns
    -------
    dict
        {
            'adx': float,           # ADX value (0-100)
            'di_plus': float,       # +DI value
            'di_minus': float,      # -DI value
            'trend_strength': str   # 'choppy'/'weak'/'strong'/'very_strong'
        }
    """
    try:
        if len(close) < period * 2:
            return None

        # True Range
        tr1 = high - low
        tr2 = abs(high - close.shift(1))
        tr3 = abs(low - close.shift(1))
        tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

        # Directional Movement
        up_move = high - high.shift(1)
        down_move = low.shift(1) - low

        # +DM and -DM
        plus_dm = up_move.where((up_move > down_move) & (up_move > 0), 0)
        minus_dm = down_move.where((down_move > up_move) & (down_move > 0), 0)

        # Wilder's smoothing
        atr = tr.ewm(alpha=1/period, min_periods=period).mean()
        plus_di = 100 * (plus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr)
        minus_di = 100 * (minus_dm.ewm(alpha=1/period, min_periods=period).mean() / atr)

        # DX and ADX
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di + 1e-10)
        adx = dx.ewm(alpha=1/period, min_periods=period).mean()

        adx_value = round(float(adx.iloc[-1]), 1)

        # Determine trend strength
        if adx_value < 20:
            trend = 'choppy'
        elif adx_value < 25:
            trend = 'weak'
        elif adx_value < 40:
            trend = 'strong'
        else:
            trend = 'very_strong'

        return {
            'adx': adx_value,
            'di_plus': round(float(plus_di.iloc[-1]), 1),
            'di_minus': round(float(minus_di.iloc[-1]), 1),
            'trend_strength': trend
        }

    except Exception as e:
        print(f"ADX calculation error: {e}")
        return None
