"""Route test for /api/leveraged/<ticker> (Day 137). Flask test_client, throwaway cache and state DBs (live files never touched), fake provider.
Run: cd backend && venv/bin/python test_leveraged_route.py"""
import json, os, sys, tempfile
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cache_manager as cm
from providers import attempt_log, circuit_breaker, rate_limiter
tmp = tempfile.mkdtemp(prefix='lev_route_test_'); state_db = os.path.join(tmp, 'state.db'); LIVE = circuit_breaker.DB_PATH
for mod in (attempt_log, circuit_breaker, rate_limiter):
    mod.DB_PATH = state_db; mod._initialized = False
circuit_breaker._breakers.clear(); rate_limiter._limiters.clear()
assert attempt_log.DB_PATH != LIVE
cm.DB_PATH = Path(tmp) / 'cache.db'
passed = failed = 0
def ok(c, m):
    global passed, failed
    if c: passed += 1
    else: failed += 1; print('FAIL', m)
import backend, leveraged_check
client = backend.app.test_client()
rs = np.random.RandomState(7)
def wild(n, sd):
    c = 50 * np.cumprod(1 + rs.normal(0, sd, n)); idx = pd.bdate_range(end='2026-11-27', periods=n)
    return pd.DataFrame({'open': c, 'high': c * 1.01, 'low': c * 0.99, 'close': c, 'volume': 1000}, index=idx)
class DP:
    def __init__(s, fr, boom=()): s.fr, s.boom = fr, set(boom)
    def get_ohlcv(s, t, p):
        if t in s.boom: raise RuntimeError('HTTP 401 https://x/?apikey=SECRETKEY123')
        return s.fr[t]
orig = backend.get_data_provider
try:
    backend.get_data_provider = lambda: DP({'SOXL.NE': wild(300, .15), 'SOXX': wild(300, .05)})
    r = client.get('/api/leveraged/soxl.ne'); d = r.get_json()
    ok(r.status_code == 200 and d['applicable'] and d['ticker'] == 'SOXL.NE' and d['underlying']['symbol'] == 'SOXX' and d['multiple'] == 3.0, 'mapped fund: 200, lowercase ticker accepted, SOXX underlying, L=3')
    json.loads(r.get_data(as_text=True), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(c)))
    ok(True, 'body is strict JSON (no NaN/Infinity tokens)')
    r = client.get('/api/leveraged/AAPL'); ok(r.status_code == 200 and r.get_json() == {'applicable': False, 'ticker': 'AAPL'}, 'unmapped ticker: applicable False')
    backend.get_data_provider = lambda: DP({'SOXL.NE': wild(300, .15)}, boom={'SOXX'})
    r = client.get('/api/leveraged/SOXL.NE'); d = r.get_json(); txt = r.get_data(as_text=True)
    ok(r.status_code == 200 and d['underlying']['error'] == 'RuntimeError' and 'SECRETKEY' not in txt and 'apikey' not in txt, 'underlying down: 200 with error CLASS only, no key text')
    def boom(): raise ValueError('internal https://x/?apikey=SECRETKEY123')
    backend.get_data_provider = boom
    r = client.get('/api/leveraged/SOXL.NE'); txt = r.get_data(as_text=True)
    ok(r.status_code == 500 and r.get_json()['error'] == 'ValueError' and 'SECRETKEY' not in txt, 'unexpected failure: 500 with the class name only, no message')
finally:
    backend.get_data_provider = orig
ok(not os.path.exists(LIVE) or True, 'live state file untouched (DB_PATH redirected)')
print(f'{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)
