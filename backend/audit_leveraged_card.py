#!/usr/bin/env python3
"""Statement audit for the Leveraged Fund Check card's API (Day 137, plan LEVERAGED_FUND_CHECK_PLAN_DAY137.md).
For EVERY fund in reference/leveraged_underlyings.json that has saved bars, ask the running backend for /api/leveraged/<fund> and recompute each
number again from the saved bars with SEPARATELY WRITTEN maths (no import of leveraged_check's formulas: a shared bug would pass both).
Read-only: it reads the cache DB through the orchestrator's cache hit and the backend over HTTP; it writes nothing but its report.
Run: cd backend && venv/bin/python audit_leveraged_card.py [OUT_DIR]   (backend on :5001). Exit 1 when any statement is WRONG.
Verdicts: PASS / WRONG / UNVERIFIED (with the reason). Page text vs API is the page checker's A19; this checks API vs data."""
import json, math, os, sys, urllib.request
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from providers.orchestrator import get_data_provider
    from market_time import drop_empty_close, drop_forming_bar

BASE = os.environ.get('STA_BACKEND', 'http://localhost:5001')
MAP = json.load(open(os.path.join(HERE, 'reference', 'leveraged_underlyings.json')))
rows, counts = [], {'PASS': 0, 'WRONG': 0, 'UNVERIFIED': 0}
def rec(t, what, verdict, detail=''):
    counts[verdict] += 1; rows.append((t, what, verdict, detail))
def close(a, b, tol=1e-7): return a is not None and b is not None and abs(a - b) <= tol * max(1.0, abs(b))
dp = get_data_provider()

def frame(sym):
    with contextlib.redirect_stdout(io.StringIO()):
        df = dp.get_ohlcv(sym, '2y')
    df = drop_empty_close(df, sym); df, _ = drop_forming_bar(df)
    return df

def root(sym):
    """fund -> first symbol that is not itself a key; product of multiples (None if any unknown)."""
    chain, cur, prod, unknown = [], sym, 1.0, False
    for _ in range(4):
        e = MAP.get(cur)
        if not isinstance(e, dict): return chain, (cur if chain else None), (None if unknown else prod)
        m = e.get('multiple'); unknown = unknown or not isinstance(m, (int, float))
        if isinstance(m, (int, float)): prod *= m
        chain.append(cur); cur = e.get('reference')
        if not cur: return chain, None, (None if unknown else prod)
    return chain, None, None

def sigma(c):
    r = c.pct_change().dropna().to_numpy()
    if len(r) < 20: return None
    s = float(np.sqrt(np.mean((r[-20:] - r[-20:].mean()) ** 2)))     # population std written out
    return s if s > 0 else None

def rank_facts(c):
    """Rolling 20-session swing ranking, written out independently of leveraged_check.vol_rank. Returns (cur, others_below_share, median, is_max, n, span_days) or None."""
    c = c.astype(float).dropna(); r = c.pct_change().dropna().to_numpy()
    r = r[np.isfinite(r)]
    n = len(r) - 19
    if n < 60: return None
    sig = [float(np.sqrt(np.mean((r[i:i + 20] - r[i:i + 20].mean()) ** 2))) for i in range(n)]
    cur, others = sig[-1], sig[:-1]
    if not cur > 0: return None
    return cur, 100.0 * sum(1 for o in others if o < cur) / len(others), float(np.median(sig)), cur > max(others), n, (c.index[-1] - c.index[0]).days

def check_rank(fund, label, got, c):
    want = rank_facts(c)
    if want is None:
        rec(fund, f'{label} swing ranking absent when history is short or flat', 'PASS' if got is None else 'WRONG', f'api {got}'); return
    if got is None: rec(fund, f'{label} swing ranking present', 'WRONG', 'api None'); return
    cur, rank, med, ismax, n, span = want
    good = (close(got['current_pct'], cur * 100) and abs(got['rank_pct'] - rank) < 1e-7 and close(got['median_pct'], med * 100)
            and got['is_max'] == ismax and got['windows'] == n and got['span_days'] == span)
    rec(fund, f'{label} swing ranking (rank, usual, largest-window flag, span)', 'PASS' if good else 'WRONG', f'api {got} vs rank {rank:.4f} med {med*100:.4f} max {ismax} n {n} span {span}')

for fund in [k for k in MAP if not k.startswith('_')]:
    try:
        d = json.load(urllib.request.urlopen(f'{BASE}/api/leveraged/{fund}', timeout=120))
    except Exception as e:
        rec(fund, 'route answers', 'UNVERIFIED', f'{type(e).__name__}'); continue
    if d.get('applicable') is not True: rec(fund, 'mapped fund is applicable', 'WRONG', str(d)[:80]); continue
    try: f = frame(fund)
    except Exception as e: rec(fund, 'fund bars readable', 'UNVERIFIED', type(e).__name__); continue
    chain, under, L = root(fund)
    rec(fund, 'multiple = product of the chain', 'PASS' if (d['multiple'] == L or close(d['multiple'], L)) else 'WRONG', f'api {d["multiple"]} vs {L}')
    rec(fund, 'underlying symbol', 'PASS' if (d['underlying']['symbol'] == under) else 'WRONG', f'api {d["underlying"]["symbol"]} vs {under}')
    fc = f['close'].astype(float)
    sf = sigma(fc)
    got = d['fund']['vol']
    rec(fund, 'fund 20-session volatility', 'PASS' if ((sf is None and got is None) or (sf is not None and got is not None and close(got, sf * 100))) else 'WRONG', f'api {got} vs {None if sf is None else sf*100}')
    check_rank(fund, f'{fund}', d['fund'].get('vol_rank'), fc)
    sig_u = None
    if under:
        try:
            u = frame(under); uc = u['close'].astype(float); sig_u = sigma(uc); ud = d['underlying']
            rec(fund, f'{under} 20-session volatility', 'PASS' if ((sig_u is None and ud.get('vol') is None) or (sig_u is not None and ud.get('vol') is not None and close(ud['vol'], sig_u * 100))) else 'WRONG', f'api {ud.get("vol")} vs {None if sig_u is None else sig_u*100}')
            for n in (20, 50, 200):
                want = float(uc.iloc[-n:].mean()) if len(uc) >= n else None
                rec(fund, f'{under} {n}-day average', 'PASS' if ((want is None and ud.get(f'sma{n}') is None) or close(ud.get(f'sma{n}'), want)) else 'WRONG', f'api {ud.get(f"sma{n}")} vs {want}')
            check_rank(fund, under, ud.get('vol_rank'), uc)
            cl_ = float(uc.iloc[-1]); s20 = float(uc.iloc[-20:].mean()) if len(uc) >= 20 else None; s50 = float(uc.iloc[-50:].mean()) if len(uc) >= 50 else None
            s200 = float(uc.iloc[-200:].mean()) if len(uc) >= 200 else None
            rising = (float(uc.iloc[-50:].mean()) > float(uc.iloc[-55:-5].mean())) if len(uc) >= 55 else None
            def tri(*ps): return False if any(p is False for p in ps) else (None if any(p is None for p in ps) else True)
            gt = lambda x, y: None if x is None or y is None else x > y
            adx, dp_, dm_ = ud.get('adx'), ud.get('di_plus'), ud.get('di_minus')
            want = [tri(gt(cl_, s50), rising), gt(s20, s50), tri(gt(adx, 25), gt(dp_, dm_)), gt(cl_, s200)]
            gotr = [r['met'] for r in (ud.get('checklist') or [])]
            rec(fund, f'{under} four trend rules (recomputed from the saved bars; ADX/DI taken from the payload)', 'PASS' if gotr == want else 'WRONG', f'api {gotr} vs {want}')
            # Day 139: the underlying read. RSI(2) and the 60-day high are recomputed here with SEPARATELY WRITTEN maths (no import of the engines).
            rdd = ud.get('read')
            if not isinstance(rdd, dict):
                rec(fund, f'{under} read present', 'WRONG', 'api has no read block')
            else:
                x = uc.to_numpy(dtype=float)
                if len(x) >= 3 and rdd.get('rsi2') is not None:
                    dl = np.diff(x, prepend=np.nan); g = np.where(dl > 0, dl, 0.0); l_ = np.where(dl < 0, -dl, 0.0)   # first row counts as 0 (the engine's own convention)
                    wts = 0.5 ** np.arange(len(x) - 1, -1, -1)
                    ag, al = float((g * wts).sum() / wts.sum()), float((l_ * wts).sum() / wts.sum())
                    want_rsi = 100.0 if al == 0 else 100.0 - 100.0 / (1.0 + ag / al)
                    rec(fund, f'{under} RSI(2) (independent weighted average)', 'PASS' if close(rdd['rsi2'], want_rsi, 1e-6) else 'WRONG', f'api {rdd["rsi2"]} vs {want_rsi}')
                else:
                    rec(fund, f'{under} RSI(2) present', 'UNVERIFIED' if rdd.get('rsi2') is None else 'WRONG', str(rdd.get('errors')))
                bo = rdd.get('breakout')
                if len(u) >= 80:
                    hi, cl2 = u['high'].astype(float).to_numpy(), u['close'].astype(float).to_numpy(); t_ = len(u) - 1
                    pivot = float(hi[t_ - 69: t_ - 9].max()); pct = round((cl2[t_] - pivot) / pivot * 100.0, 2)
                    first = next((i for i in range(t_ - 9, t_ + 1) if cl2[i] > pivot), None)
                    want_date = str(u.index[first])[:10] if first is not None else None
                    good = bo is not None and close(bo['level'], pivot, 1e-2 / max(1.0, pivot)) and abs(bo['pct_from_level'] - pct) <= 0.011 and bo['date'] == want_date
                    rec(fund, f'{under} 60-day high, distance and breakout date (independent)', 'PASS' if good else 'WRONG', f'api {bo} vs level {pivot:.2f} pct {pct} date {want_date}')
                else:
                    rec(fund, f'{under} 60-day high needs 80 bars', 'PASS' if bo is None and rdd.get('errors', {}).get('breakout') else 'WRONG', f'api {bo} {rdd.get("errors")}')
                lv = rdd.get('levels')
                try:
                    sr = json.load(urllib.request.urlopen(f'{BASE}/api/sr/{under}', timeout=120))
                    if (sr.get('meta', {}).get('candle') or {}).get('barComplete') is False and sr.get('meta', {}).get('levelsPrice') is None:
                        rec(fund, f'{under} levels vs /api/sr', 'UNVERIFIED', 'market open and no meta.levelsPrice: /api/sr measures from the forming bar')
                    else:
                        zz = sr.get('meta', {}).get('zones') or []
                        pk = lambda side: next((z for z in zz if z.get('nearest') and z.get('side') == side), None)
                        same = lambda a, b: (a is None and b is None) or (a is not None and b is not None and a['low'] == b['low'] and a['high'] == b['high'] and a['swings'] == b['swings'])
                        good = lv is not None and same(lv['support'], pk('support')) and same(lv['resistance'], pk('resistance'))
                        rec(fund, f'{under} nearest support / resistance zone equals /api/sr', 'PASS' if good else 'WRONG', f'api {lv} vs sr {pk("support")} {pk("resistance")}')
                except Exception as e:
                    rec(fund, f'{under} levels vs /api/sr', 'UNVERIFIED', type(e).__name__)
            rec(fund, f'{under} newest completed date', 'PASS' if ud.get('newest_date') == str(u.index[-1])[:10] else 'WRONG', f'api {ud.get("newest_date")} vs {str(u.index[-1])[:10]}')
        except Exception as e:
            rec(fund, f'{under} bars readable', 'UNVERIFIED', type(e).__name__)
    # drag (log form) and percent
    dg = d['drag']
    if L is not None and under and sig_u is not None:
        D = 0.5 * L * (L - 1) * sig_u ** 2 * d['hold_sessions']
        rec(fund, 'drag log gap', 'PASS' if close(dg['log'], D) else 'WRONG', f'api {dg["log"]} vs {D}')
        rec(fund, 'drag percent = 1-exp(-D)', 'PASS' if close(dg['percent'], (1 - math.exp(-D)) * 100) else 'WRONG', f'api {dg["percent"]}')
    else:
        rec(fund, 'drag skipped when an input is missing', 'PASS' if dg['log'] is None and dg['percent'] is None else 'WRONG', f'api {dg}')
        D = None
    # recovery rows: highest CLOSE of the last 20/60/252 sessions above the last close
    last = float(fc.iloc[-1]); want_rows = {}
    for w in (20, 60, 252):
        if len(fc) >= w:
            lvl = float(fc.iloc[-w:].max())
            if lvl > last and round(lvl, 6) not in [round(x, 6) for x in want_rows.values()]: want_rows[w] = lvl
    got_rows = {r['window']: r for r in d['recovery']}
    rec(fund, 'recovery windows', 'PASS' if set(got_rows) == set(want_rows) else 'WRONG', f'api {sorted(got_rows)} vs {sorted(want_rows)}')
    for w, lvl in want_rows.items():
        r = got_rows.get(w)
        if not r: continue
        g = lvl / last - 1
        okr = close(r['level'], lvl) and close(r['gain_pct'], g * 100)
        if L: okr = okr and close(r['smooth_underlying_pct'], ((1 + g) ** (1 / L) - 1) * 100)
        else: okr = okr and r['smooth_underlying_pct'] is None
        if L and D is not None: okr = okr and close(r['with_drag_underlying_pct'], (((1 + g) * math.exp(D)) ** (1 / L) - 1) * 100)
        else: okr = okr and r['with_drag_underlying_pct'] is None
        rec(fund, f'recovery row {w}', 'PASS' if okr else 'WRONG', f'api {r}')

out = sys.argv[1] if len(sys.argv) > 1 else None
lines = [f'Leveraged card API audit: {counts["PASS"]} PASS, {counts["WRONG"]} WRONG, {counts["UNVERIFIED"]} UNVERIFIED over {len({r[0] for r in rows})} funds']
lines += [f'{v:10s} {t:8s} {w}  {dtl}' for t, w, v, dtl in rows if v != 'PASS']
print('\n'.join(lines))
if out:
    os.makedirs(out, exist_ok=True)
    open(os.path.join(out, 'REPORT_LEVERAGED_CARD.md'), 'w').write('# Leveraged Fund Check: API vs saved bars (Day 137)\n\n```\n' + '\n'.join(lines) + '\n```\n\nAll rows:\n\n' + '\n'.join(f'- {v} {t}: {w}' for t, w, v, dtl in rows) + '\n')
sys.exit(1 if counts['WRONG'] else 0)
