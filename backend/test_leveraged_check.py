"""Leveraged Fund Check tests (Day 137, plan LEVERAGED_FUND_CHECK_PLAN_DAY137.md). Run: cd backend && venv/bin/python test_leveraged_check.py
No network, no live databases: fake provider, fake map. The orchestrator is never used, but the attempt-log redirect is applied anyway (guard in test_attempt_log.py)."""
import json, math, os, sys, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from providers import attempt_log as _al
_al.DB_PATH = os.path.join(tempfile.mkdtemp(prefix='attempt_test_'), 'state.db'); _al._initialized = False
import leveraged_check as lc
import data_quality

passed = failed = 0
def ok(c, m):
    global passed, failed
    if c: passed += 1
    else:
        failed += 1; print('FAIL', m)
def near(a, b, tol=1e-9): return a is not None and abs(a - b) <= tol

MAP = {
    'AAA': {'reference': 'BBB', 'multiple': 1, 'twin': True, 'basis': 'measured'},
    'BBB': {'reference': 'IDX', 'multiple': 3, 'basis': 'measured'},
    'DDD': {'reference': 'IDX', 'multiple': None, 'basis': 'measured'},          # GDXU.TO shape: underlying, no multiple
    'QQQ1': {'reference': None, 'multiple': 2, 'basis': 'none'},                  # QPUX shape
    'CY1': {'reference': 'CY2', 'multiple': 2}, 'CY2': {'reference': 'CY1', 'multiple': 2},
    'H1': {'reference': 'H2', 'multiple': 2}, 'H2': {'reference': 'H3', 'multiple': 2}, 'H3': {'reference': 'IDX', 'multiple': 2},
}
ld = lambda s: MAP.get(s)

# ---- map walk ----
w = lc.walk_map('AAA', ld)
ok([c['symbol'] for c in w['chain']] == ['AAA', 'BBB'] and w['underlying'] == 'IDX' and w['multiple'] == 3.0 and not w['error'], 'two-hop twin walk: underlying IDX, multiple 1x3')
w = lc.walk_map('DDD', ld); ok(w['underlying'] == 'IDX' and w['multiple'] is None, 'no multiple: underlying kept, multiple None')
w = lc.walk_map('QQQ1', ld); ok(w['underlying'] is None and w['multiple'] == 2.0, 'no reference: no underlying, multiple kept')
w = lc.walk_map('CY1', ld); ok(w['error'] and 'cycle' in w['error'] and w['multiple'] is None, 'cycle is an error, not a silent stop')
w = lc.walk_map('H1', ld); ok(w['error'] and w['underlying'] is None, 'three funds deep is an error')
w = lc.walk_map('_about', ld); ok(w['chain'] == [] and w['underlying'] is None, '_about key skipped')
w = lc.walk_map('NOPE', ld); ok(w['chain'] == [] and w['underlying'] is None, 'unmapped symbol: empty')
w = lc.walk_map('', ld); ok(w['chain'] == [], 'empty symbol')

# ---- volatility (population std of simple returns, last 20) ----
rets = np.array([0.05, -0.05] * 10)                       # 20 returns, mean 0, pop std exactly 0.05
close = 100 * np.cumprod(np.concatenate([[1.0], 1 + rets]))
ok(near(lc.realized_vol(close), np.std(pd.Series(close).pct_change().dropna().iloc[-20:], ddof=0)), 'vol = population std of the last 20 simple returns')
ok(lc.realized_vol(close[:15]) is None, 'fewer than 20 returns -> None')
ok(lc.realized_vol([100.0] * 40) is None, 'flat series -> None (nothing to measure), not 0')
ok(lc.realized_vol([]) is None and lc.realized_vol([5.0]) is None, 'empty and one bar -> None')
ok(lc.realized_vol(pd.Series([100.0] * 10 + [float('nan')] + [100.0 + i for i in range(30)])) is not None, 'NaN bar dropped, vol still computed')
a = lc.realized_vol(close); b = float(np.std(pd.Series(close).pct_change().dropna().iloc[-20:], ddof=1))
ok(a != b and a < b, 'ddof=0 is pinned (ddof=1 would be larger)')
ok(lc.realized_vol(close, window=10) is not None, 'window is a parameter')

# ---- drag ----
D = lc.drag_log(3, 0.0625, 15)
ok(near(D, 0.5 * 3 * 2 * 0.0625 ** 2 * 15), 'drag formula 1/2 L(L-1) sigma^2 n (known value 0.17578125)')
ok(near(D, 0.17578125), 'drag exact value')
ok(near(lc.drag_percent(D), (1 - math.exp(-0.17578125)) * 100), 'drag percent is 1-exp(-D), not D itself')
ok(lc.drag_log(1, 0.06) == 0.0, 'twin L=1 has no drag')
ok(lc.drag_log(None, 0.06) is None and lc.drag_log(3, None) is None and lc.drag_log(3, float('nan')) is None, 'missing input -> None')
ok(near(lc.drag_log(2, 0.04, 15), 0.5 * 2 * 1 * 0.0016 * 15), 'L=2 drag')
ok(lc.drag_log(3, 0.06, 0) is None, 'zero sessions -> None')

# ---- recovery, the chat table (L=3) ----
sm = lambda g: lc.implied_underlying_move(g, 3)
ok(near(sm(0.61) * 100, 17.2, 0.05) and near(sm(1.01) * 100, 26.2, 0.05) and near(sm(3.48) * 100, 64.9, 0.05), 'smooth recovery matches the hand table (+61%->17.2, +101%->26.2, +348%->64.9)')
withd = lc.implied_underlying_move(1.01, 3, 0.18)
ok(near(withd, ((2.01) * math.exp(0.18)) ** (1 / 3) - 1) and withd > sm(1.01), 'with drag uses the log form and needs more than the smooth case')
ok(lc.implied_underlying_move(0.0, 3) == 0.0, 'zero gain -> zero move')
ok(lc.implied_underlying_move(None, 3) is None and lc.implied_underlying_move(1.0, None) is None and lc.implied_underlying_move(-1.0, 3) is None and lc.implied_underlying_move(1.0, 0) is None, 'bad input -> None')
ok(lc.implied_underlying_move(1e300, 3, 1e6) is None or isinstance(lc.implied_underlying_move(1e300, 3, 1e6), float), 'huge drag does not raise')
ok(near(lc.implied_underlying_move(1.0, 1), 1.0), 'L=1: the move equals the gain')

# ---- recovery rows ----
cl = list(np.linspace(40, 100, 300))[::-1]            # falling: every window high is above the last close
rows = lc.recovery_rows(cl, 3, 0.1)
ok(len(rows) == 3 and [r['window'] for r in rows] == [20, 60, 252], 'three level windows when each high is above the last close')
ok(all(r['gain_pct'] > 0 and r['with_drag_underlying_pct'] > r['smooth_underlying_pct'] for r in rows), 'gain positive; drag needs more than smooth')
ok(lc.recovery_rows(list(np.linspace(10, 50, 300)), 3, 0.1) == [], 'last close is the high: nothing to recover')
ok(len(lc.recovery_rows(cl[:30], 3, 0.1)) == 1, 'only windows with enough bars (30 bars: just the 20-day)')
rn = lc.recovery_rows(cl, None, None)
ok(len(rn) == 3 and all(r['smooth_underlying_pct'] is None and r['with_drag_underlying_pct'] is None for r in rn), 'unknown multiple: gains kept, implied moves None')
rq = lc.recovery_rows(cl, 2, None)
ok(all(r['smooth_underlying_pct'] is not None and r['with_drag_underlying_pct'] is None for r in rq), 'no drag (no underlying): smooth kept, with-drag None')
ok(lc.recovery_rows([5.0], 3, 0.1) == [], 'one bar -> no rows')

# ---- trend facts, range, clean ----
def frame(n, start=100.0, step=0.5, rng=1.0, end='2026-11-27'):
    idx = pd.bdate_range(end=end, periods=n); c = start + np.arange(n) * step
    return pd.DataFrame({'open': c, 'high': c + rng / 2, 'low': c - rng / 2, 'close': c, 'volume': 1000}, index=idx)
t = lc.trend_facts(frame(260))
ok(near(t['sma20'], np.mean(frame(260)['close'].iloc[-20:])) and t['sma50_rising'] is True and t['adx'] is not None and t['di_plus'] > t['di_minus'], 'uptrend: averages, rising 50-day, +DI above -DI')
t = lc.trend_facts(frame(60))
ok(t['sma200'] is None and t['sma50'] is not None and t['bars'] == 60, 'short history: 200-day None, no fake value')
t = lc.trend_facts(frame(20))
ok(t['sma50'] is None and t['sma50_rising'] is None and t['adx'] is None, '20 bars: 50-day, rising flag and ADX None')
ok(lc.trend_facts(frame(30))['adx'] is not None, '30 bars: ADX (needs 28) is computed')
ok(lc.trend_facts(None)['close'] is None and lc.trend_facts(frame(0))['bars'] == 0, 'None and empty frame')
ok(near(lc.median_range_pct(frame(40, rng=2.0)), float(np.median((2.0 / frame(40)['close'].iloc[-20:]).to_numpy())) * 100), 'median daily range percent')
ok(lc.median_range_pct(frame(10)) is None and lc.median_range_pct(frame(40, rng=0.0)) is None, 'short or no range -> None')
ok(lc.clean({'a': float('nan'), 'b': [float('inf'), np.float64(1.5), np.int64(2)], 'c': np.bool_(True)}) == {'a': None, 'b': [None, 1.5, 2], 'c': True}, 'clean: NaN/inf -> None, numpy -> python')

# ---- build with a fake provider ----
def real_map_symbols():
    return data_quality.leveraged_reference('SOXL.NE') and data_quality.leveraged_reference('SOXL')
class DP:
    def __init__(self, frames, boom=()): self.frames, self.boom, self.calls = frames, set(boom), []
    def get_ohlcv(self, t, period):
        self.calls.append(t)
        if t in self.boom: raise RuntimeError('HTTP 429 https://x/?apikey=SECRETKEY123')
        return self.frames[t]
rng_ = np.random.RandomState(1)
def wild(n=300, sd=0.05):
    c = 100 * np.cumprod(1 + rng_.normal(0, sd, n)); idx = pd.bdate_range(end='2026-11-27', periods=n)
    return pd.DataFrame({'open': c, 'high': c * 1.01, 'low': c * 0.99, 'close': c, 'volume': 1000}, index=idx)
dpq = DP({'TQQQ.TO': wild(300, 0.05), 'QQQ': wild(300, 0.015)})
rq = lc.build('TQQQ.TO', dpq)
ok(rq['applicable'] and rq['underlying']['symbol'] == 'QQQ' and rq['multiple'] == 3.0 and dpq.calls == ['TQQQ.TO', 'QQQ'], 'build TQQQ.TO: through TQQQ to QQQ, 3x, fetches only the fund and QQQ')
if real_map_symbols():
    dp = DP({'SOXL.NE': wild(300, 0.15), 'SOXL': wild(300, 0.15), 'SOXX': wild(300, 0.05)})
    r = lc.build('SOXL.NE', dp)
    ok(r['applicable'] and r['underlying']['symbol'] == 'SOXX' and r['multiple'] == 3.0 and dp.calls == ['SOXL.NE', 'SOXX'], 'build SOXL.NE: fetches the fund and the FINAL underlying only (SOXX), L = 1x3')
    ok(near(r['drag']['sigma_pct'], r['underlying']['vol']) and r['drag']['log'] is not None and r['drag']['percent'] > 0, 'drag uses the UNDERLYING sigma')
    ok(r['fund']['vol'] > r['underlying']['vol'] and len(r['recovery']) >= 1, 'fund swings more than underlying; recovery rows present')
    json.dumps(r, allow_nan=False); ok(True, 'payload is valid JSON (allow_nan=False)')
    dp = DP({'SOXL.NE': wild(300, 0.15)}, boom={'SOXX'})
    r = lc.build('SOXL.NE', dp)
    ok(r['underlying']['error'] == 'RuntimeError' and 'SECRETKEY' not in json.dumps(r) and 'apikey' not in json.dumps(r), 'underlying failure: class name only, no message, no key text')
    ok(r['fund']['close'] is not None and r['drag']['log'] is None and r['drag']['percent'] is None and r['underlying']['vol'] is None, 'underlying failure: fund facts kept, drag None (not 0)')
    ok(all(x['with_drag_underlying_pct'] is None for x in r['recovery']) and all(x['smooth_underlying_pct'] is not None for x in r['recovery']), 'underlying failure: smooth recovery kept, with-drag None')
    dp = DP({}, boom={'SOXL.NE', 'SOXX'})
    r = lc.build('SOXL.NE', dp); json.dumps(r, allow_nan=False)
    ok(r['fund']['error'] == 'RuntimeError' and r['fund']['close'] is None and r['recovery'] == [], 'fund failure: error state, no numbers, valid JSON')
    flat = pd.DataFrame({'open': 5.0, 'high': 5.0, 'low': 5.0, 'close': 5.0, 'volume': 0}, index=pd.bdate_range(end='2026-11-27', periods=300))
    r = lc.build('SOXL.NE', DP({'SOXL.NE': flat, 'SOXX': flat})); json.dumps(r, allow_nan=False)
    ok(r['fund']['vol'] is None and r['drag']['percent'] is None and r['recovery'] == [], 'flat bars: nothing measured, no zeros, valid JSON')
    r = lc.build('SOXL.NE', DP({'SOXL.NE': wild(3), 'SOXX': wild(3)})); json.dumps(r, allow_nan=False)
    ok(r['fund']['vol'] is None and r['underlying']['vol'] is None, 'three bars: vol None')
    r = lc.build('qpux', DP({'QPUX': wild(300, 0.1)}))
    ok(r['applicable'] and r['underlying']['symbol'] is None and 'no underlying matched for this fund' in r['notes'] and r['drag']['log'] is None, 'QPUX (no underlying): fund-only facts and a note')
    ok(any(x['smooth_underlying_pct'] is not None for x in r['recovery']) or r['recovery'] == [], 'QPUX: smooth recovery uses its own multiple')
    dp = DP({'GDXU.TO': wild(300, 0.08), 'GDX': wild(300, 0.03)}); r = lc.build('GDXU.TO', dp)
    ok(r['underlying']['symbol'] == 'GDX' and r['underlying']['vol'] is not None and r['drag']['log'] is None and any('multiple not known' in n for n in r['notes']), 'GDXU.TO: GDX trend/vol kept, drag skipped, note says why')

# ---- checklist (three-valued, strict) ----
def T(**k):
    base = dict(close=100.0, sma20=110.0, sma50=90.0, sma200=80.0, sma50_rising=True, adx=30.0, di_plus=30.0, di_minus=10.0)
    base.update(k); return base
met = lambda t: [x['met'] for x in lc.checklist(t)]
ok(met(T()) == [True, True, True, True], 'all four rules met')
ok(met(T(close=85.0)) == [False, True, True, True], 'below the 50-day: rule a False (even though the 50-day is rising)')
ok(met(T(sma50_rising=False))[0] is False, 'not rising: rule a False')
ok(met(T(sma20=90.0))[1] is False and met(T(sma20=89.0))[1] is False, '20-day equal to the 50-day is NOT above (strict)')
ok(met(T(adx=25.0))[2] is False and met(T(adx=25.1))[2] is True, 'ADX exactly 25.0 is not above 25; 25.1 is')
ok(met(T(di_plus=20.0, di_minus=20.0))[2] is False, '+DI equal to -DI is not above')
ok(met(T(close=80.0))[3] is False, 'price equal to the 200-day is not above')
ok(met(T(sma50_rising=None))[0] is None, 'above the 50-day but rising unknown -> unknown')
ok(met(T(close=85.0, sma50_rising=None))[0] is False, 'known False part beats an unknown part -> not met')
ok(met(T(sma50=None))[0] is None and met(T(sma50=None))[1] is None, 'missing 50-day: rules a and b unknown')
ok(met(T(adx=None, di_plus=10.0, di_minus=20.0))[2] is False, 'ADX missing but +DI below -DI: known False -> not met')
ok(met(T(adx=None))[2] is None, 'ADX missing, DIs fine -> unknown')
ok(met(T(sma200=None))[3] is None, 'no 200-day -> unknown')
ok(met({}) == [None, None, None, None] and met(None) == [None, None, None, None], 'empty / None input: all four unknown')
ok([x['id'] for x in lc.checklist(T())] == ['above_rising_50', 'sma20_over_sma50', 'adx_di', 'above_200'] and all(x['label'] for x in lc.checklist(T())), 'ids and labels present')

# ---- vol_rank ----
def series(sd_old, sd_new, n_old=300, n_new=20, seed=3):
    rs2 = np.random.RandomState(seed)
    r = np.concatenate([rs2.normal(0, sd_old, n_old), rs2.normal(0, sd_new, n_new)])
    idx = pd.bdate_range(end='2026-11-27', periods=len(r) + 1)
    return pd.Series(100 * np.concatenate([[1.0], np.cumprod(1 + r)]), index=idx)
spike = series(0.01, 0.06)
vr = lc.vol_rank(spike)
ok(vr and vr['is_max'] and vr['rank_pct'] == 100.0 and vr['windows'] == 301, 'spike at the end: largest window, rank 100, 301 windows')
ok(vr and vr['current_pct'] == lc.realized_vol(spike) * 100, 'current_pct equals realized_vol * 100 EXACTLY')
ok(vr and vr['median_pct'] < vr['current_pct'] / 3, 'median (the usual swing) is far below the spike')
calm = series(0.03, 0.002)
vc = lc.vol_rank(calm)
ok(vc and not vc['is_max'] and vc['rank_pct'] < 5, 'calm at the end: not the max, near the bottom')
mid = series(0.02, 0.02, seed=5)
vm = lc.vol_rank(mid); ok(vm and 0 < vm['rank_pct'] < 100 and not (vm['is_max'] and vm['rank_pct'] < 100), 'ordinary series: rank strictly between 0 and 100')
ok(lc.vol_rank(series(0.01, 0.06, n_old=40, n_new=20)) is None, 'fewer than 60 windows -> None (no ruler)')
ok(lc.vol_rank(series(0.01, 0.06, n_old=80, n_new=20, seed=3)) is not None, '81 windows -> ranked')
ok(lc.vol_rank([100.0] * 120) is None, 'flat series -> None')
flat_end = pd.Series(list(series(0.02, 0.02)) + [float(series(0.02, 0.02).iloc[-1])] * 20, index=pd.bdate_range(end='2026-11-27', periods=len(series(0.02, 0.02)) + 20))
ok(lc.vol_rank(flat_end) is None, 'current window did not move at all -> None (matches realized_vol)')
ok(lc.vol_rank([]) is None and lc.vol_rank([1.0, 2.0]) is None, 'empty / two bars -> None')
tie = pd.Series(100 * np.cumprod(1 + np.tile([0.02, -0.02], 150)), index=pd.bdate_range(end='2026-11-27', periods=300))
vt = lc.vol_rank(tie)
ok(vt is not None and not vt['is_max'], 'identical windows: ties are NOT the max (strictly above every other)')
ok(vr['span_days'] == (spike.index[-1] - spike.index[0]).days and vr['first_date'] == str(spike.index[0])[:10], 'span and first date come from the series')
ok(lc.vol_rank(pd.Series(np.linspace(100, 90, 200)))['span_days'] is None, 'non-date index: span None, still ranked')
nanmix = spike.copy(); nanmix.iloc[50] = np.nan
ok(lc.vol_rank(nanmix) is not None, 'a NaN bar is dropped, ranking still computed')


# ---- vol_rank pinned against an independent calculation (kills denominator / median / tie mistakes) ----
def indep(close):
    c = pd.Series(close, dtype='float64').dropna(); r = c.pct_change().dropna().to_numpy()
    sig = [float(np.sqrt(np.mean((r[i:i + 20] - r[i:i + 20].mean()) ** 2))) for i in range(len(r) - 19)]
    cur, others = sig[-1], sig[:-1]
    return cur, others, float(np.median(sig))
for nm, sr in (('spike', spike), ('calm', calm), ('mid', mid)):
    cur, others, med = indep(sr); got = lc.vol_rank(sr)
    ok(abs(got['rank_pct'] - 100.0 * sum(1 for o in others if o < cur) / len(others)) < 1e-9, f'{nm}: rank = share of the OTHER windows strictly below (independent maths)')
    ok(abs(got['median_pct'] - med * 100) < 1e-9, f'{nm}: median is over ALL windows including the current one')
    ok(got['is_max'] == (cur > max(others)), f'{nm}: is_max agrees with the independent calculation')
# a tie with the largest window: exact powers of two make two windows identical to the last bit
fac = [2.0, 0.5] * 10
px = [100.0]
for f in fac + [1.0] * 60 + fac: px.append(px[-1] * f)
tie_s = pd.Series(px, index=pd.bdate_range(end='2026-11-27', periods=len(px)))
vt2 = lc.vol_rank(tie_s)
cur_t, oth_t, _ = indep(tie_s)
ok(vt2 is not None and cur_t == max(oth_t), 'fixture: the last window equals the largest earlier window exactly')
ok(vt2['is_max'] is False, 'a tie with the largest earlier window is NOT "the largest" (strictly above every other)')
ok(abs(vt2['rank_pct'] - 100.0 * sum(1 for o in oth_t if o < cur_t) / len(oth_t)) < 1e-9 and vt2['rank_pct'] < 100.0, 'tie: the equal window is not counted as below')

# ---- build carries the new fields ----
if real_map_symbols():
    dpx = DP({'SOXL.NE': wild(300, 0.15), 'SOXX': wild(400, 0.05)}); r = lc.build('SOXL.NE', dpx)
    json.dumps(r, allow_nan=False)
    ok(len(r['underlying']['checklist']) == 4 and r['underlying']['vol_rank']['windows'] == 380 and r['fund']['vol_rank']['windows'] == 280, 'build: underlying checklist + vol_rank, fund vol_rank')
    ok(r['underlying']['vol_rank']['current_pct'] == r['underlying']['vol'], 'build: vol_rank current equals the vol shown')
    r = lc.build('SOXL.NE', DP({'SOXL.NE': wild(300, 0.15)}, boom={'SOXX'}))
    ok('checklist' not in r['underlying'] and r['fund']['vol_rank'] is not None, 'underlying failed: no checklist, the fund ranking is kept')
    r = lc.build('QPUX', DP({'QPUX': wild(300, 0.1)}))
    ok(r['fund']['vol_rank'] is not None and r['underlying']['symbol'] is None and 'checklist' not in r['underlying'], 'QPUX: fund ranking only')
    r = lc.build('SOXL.NE', DP({'SOXL.NE': wild(40, 0.15), 'SOXX': wild(40, 0.05)}))
    ok(r['underlying']['vol_rank'] is None and r['fund']['vol_rank'] is None, 'short history: vol_rank None (no ruler)')

# ---- underlying read (Day 139): reuse of the three engines on the underlying frame ----
from simple_sr import compute_simple_sr
from breakout_detection import detect_breakout, prepare_breakout_frame
from mean_reversion import calculate_rsi_short
uf = wild(300, 0.03)
rd = lc.underlying_read(uf)
sr_ = compute_simple_sr(uf); zs_ = sr_['zones']
nz = lambda side: next((z for z in zs_ if z['nearest'] and z['side'] == side), None)
ok(rd['errors'] == {} and rd['levels'] is not None and rd['breakout'] is not None and rd['rsi2'] is not None, 'read: every part computed on a normal frame')
ok((rd['levels']['support'] or {}).get('low') == (nz('support') or {}).get('low') and (rd['levels']['resistance'] or {}).get('high') == (nz('resistance') or {}).get('high'), 'read: nearest support / resistance zones equal compute_simple_sr on the same frame')
ok(rd['levels']['support_window_pct'] == 20.0 and rd['levels']['resistance_window_pct'] == 30.0 and set(rd['breakout']) == {'level', 'pct_from_level', 'date'}, 'read: window percents come from constants; breakout carries only what the card shows')
bo_ = detect_breakout(prepare_breakout_frame(uf)[0])
ok(rd['breakout']['level'] == bo_['breakoutLevel'] and rd['breakout']['pct_from_level'] == bo_['pctFromLevel'] and rd['breakout']['date'] == bo_['breakoutDate'], 'read: breakout level / pct / date equal detect_breakout')
ok(near(rd['rsi2'], float(calculate_rsi_short(uf['close'].astype(float), 2).iloc[-1])) and 0 <= rd['rsi2'] <= 100, 'read: RSI(2) equals the mean-reversion engine value, inside 0-100')
ok('rsi14' not in rd and 'rsi' not in rd, 'read: no RSI(14) (dropped on purpose, Day 139)')
down = pd.DataFrame({'open': 100.0, 'high': 101.0, 'low': 99.0, 'close': np.linspace(200, 100, 120), 'volume': 1000}, index=pd.bdate_range(end='2026-11-27', periods=120))
up = down.copy(); up['close'] = np.linspace(100, 200, 120)
ok(lc.underlying_read(down)['rsi2'] < 5 and lc.underlying_read(up)['rsi2'] > 95, 'read: RSI(2) is near 0 after a straight fall and near 100 after a straight rise')
bk = pd.DataFrame({'open': 100.0, 'high': 100.0, 'low': 100.0, 'close': 100.0, 'volume': 1000.0}, index=pd.bdate_range(end='2026-11-27', periods=100))
bk.iloc[-4:, bk.columns.get_loc('close')] = 110.0; bk.iloc[-4:, bk.columns.get_loc('high')] = 111.0; bk.iloc[-4:, bk.columns.get_loc('low')] = 109.0
rbk = lc.underlying_read(bk); bko = detect_breakout(prepare_breakout_frame(bk)[0])
ok(bko['breakoutAge'] is not None and rbk['breakout']['date'] == bko['breakoutDate'] and rbk['breakout']['date'] is not None, 'read: a real breakout carries its date through')
# short histories: the engines' own limits, each part fails alone
r59 = lc.underlying_read(wild(59, 0.03)); r60 = lc.underlying_read(wild(60, 0.03))
ok(r59['levels'] is None and 'at least 60' in r59['errors']['levels'] and r59['rsi2'] is not None, 'read: 59 bars -> levels say why, RSI(2) still there')
ok(r60['levels'] is not None and 'levels' not in r60['errors'] and r60['breakout'] is None and 'at least 80' in r60['errors']['breakout'], 'read: 60 bars -> levels ok, breakout says it needs 80')
ok(lc.underlying_read(wild(79, 0.03))['breakout'] is None and lc.underlying_read(wild(80, 0.03))['breakout'] is not None, 'read: breakout at 79 / 80 bars')
r3 = lc.underlying_read(wild(300, 0.03).iloc[:3]); r9 = lc.underlying_read(wild(300, 0.03).iloc[:9]); r10 = lc.underlying_read(wild(300, 0.03).iloc[:10])
ok(r3['rsi2'] is None and r9['rsi2'] is None and 'needs 10 closes' in r9['errors']['rsi2'] and r10['rsi2'] is not None, 'read: RSI(2) needs 10 closes (3 closes can print a warm-up 100); 9 -> reason, 10 -> value')
ok(lc.underlying_read(wild(300, 0.03).iloc[0:0])['rsi2'] is None and lc.underlying_read(wild(300, 0.03).iloc[:1])['levels'] is None, 'read: empty and one-row frames never raise')
tzf = wild(300, 0.03); tzf.index = tzf.index.tz_localize('America/New_York'); rtz = lc.underlying_read(tzf)
ok(rtz['errors'] == {} and rtz['levels'] is not None, 'read: tz-aware dates work')
nnf = wild(300, 0.03); nnf.iloc[150, nnf.columns.get_loc('close')] = float('nan'); rnn = lc.underlying_read(nnf); json.dumps(lc.clean(rnn), allow_nan=False)
ok(rnn['errors'] == {} and rnn['rsi2'] is not None, 'read: a NaN close row is dropped, every part still computed, JSON valid')
nov = wild(300, 0.03).drop(columns=['volume']); rnv = lc.underlying_read(nov)
ok(rnv['breakout'] is None and 'Missing OHLCV' in rnv['errors']['breakout'] and rnv['levels'] is not None, 'read: no volume column -> breakout says why (not a KeyError), levels kept')
flat = pd.DataFrame({'open': 50.0, 'high': 50.0, 'low': 50.0, 'close': 50.0, 'volume': 1000}, index=pd.bdate_range(end='2026-11-27', periods=120))
rf = lc.underlying_read(flat); json.dumps(lc.clean(rf), allow_nan=False)
ok(rf['rsi2'] is None and 'rsi2' in rf['errors'] and rf['levels'] is None, 'read: flat series -> RSI(2) None with a reason, levels say ATR unavailable, payload is valid JSON')
# an unexpected engine failure: class name only, no message / key text, the other parts survive
_orig = lc.compute_simple_sr
def _boom(*a, **k): raise RuntimeError('HTTP 429 https://x/?apikey=SECRETKEY123')
lc.compute_simple_sr = _boom
rb = lc.underlying_read(uf)
lc.compute_simple_sr = _orig
ok(rb['errors']['levels'] == 'RuntimeError' and 'SECRETKEY' not in json.dumps(rb) and rb['breakout'] is not None and rb['rsi2'] is not None, 'read: unexpected failure -> class name only, no key text, other parts kept')
if real_map_symbols():
    dpr = DP({'SOXL.NE': wild(300, 0.15), 'SOXX': wild(400, 0.05)}); r = lc.build('SOXL.NE', dpr)
    json.dumps(r, allow_nan=False)
    ok(r['underlying']['read']['rsi2'] is not None and r['underlying']['read']['levels'] is not None and dpr.calls == ['SOXL.NE', 'SOXX'], 'build: underlying.read present, still one fetch per symbol')
    ok('read' not in r['fund'] and 'read' not in lc.build('QPUX', DP({'QPUX': wild(300, 0.1)}))['underlying'], 'build: the fund and a no-underlying fund get no read')
    r = lc.build('SOXL.NE', DP({'SOXL.NE': wild(300, 0.15)}, boom={'SOXX'}))
    ok('read' not in r['underlying'], 'build: underlying failed -> no read block (the tiles already say why)')

r = lc.build('AAPL', DP({})); ok(r == {'applicable': False, 'ticker': 'AAPL'}, 'unmapped ticker: applicable False and no fetch')
r = lc.build('', DP({})); ok(r['applicable'] is False, 'empty ticker')

print(f'{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)
