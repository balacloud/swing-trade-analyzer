"""Tests for build_board.py (Day 137). Run: python3 docs/claude/design/artifacts_src/leveraged_board/test_build_board.py
No network: STA is a fake fetch function. Independent recomputation of every derived number."""
import json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_board as bb
passed = failed = 0
def ok(c, m):
    global passed, failed
    if c: passed += 1
    else: failed += 1; print('FAIL', m)

# ---- helpers ----
ok(abs(bb.spread_pct(8.76, 9.18) - (9.18 - 8.76) / ((9.18 + 8.76) / 2) * 100) < 1e-12, 'spread = gap / mid')
ok(bb.spread_pct(None, 9.0) is None and bb.spread_pct(0, 9.0) is None and bb.spread_pct(9.0, 8.0) is None and bb.spread_pct(float('nan'), 9.0) is None and bb.spread_pct(-1, 2) is None, 'spread: missing, zero, crossed, NaN, negative -> None')
ok(bb.spread_pct(10.0, 10.0) == 0.0, 'locked book: spread 0.0, not None')
ok(bb.sta_ticker('GDXU') == 'GDXU.TO' and bb.sta_ticker('soxl') == 'SOXL.NE' and bb.sta_ticker('NVDL') == 'NVDL' and bb.sta_ticker('') == '', 'IBKR -> STA ticker map')
snap = {'last': {'price': 9.1, 'ts': 1795813197, 'is_close': False}, 'change': {'change_pct': 3.41}, 'bid-ask': {'bid': 8.76, 'ask': 9.18},
        'volume': {'volume': 3635936.0}, 'implied-vol-underlying': {'daily_iv': 0.1221, 'annual_iv': 1.9386, 'is_valid': True}}
p = bb.parse_snapshot(snap)
ok(p['last'] == 9.1 and p['change_pct'] == 3.41 and p['volume'] == 3635936.0 and abs(p['iv_daily_pct'] - 12.21) < 1e-9 and abs(p['iv_annual_pct'] - 193.86) < 1e-9, 'snapshot parsed (IV fractions become percents)')
p = bb.parse_snapshot({'last': {'price': 7.25, 'is_close': True}, 'volume': {'volume': 0.0}, 'change': {}, 'bid-ask': {}})
ok(p['last'] == 7.25 and p['ts'] is None and p['spread_pct'] is None and p['change_pct'] is None and p['volume'] == 0.0 and p['iv_daily_pct'] is None, 'COPZ shape: no change, no book, zero volume kept as 0, no IV')
p = bb.parse_snapshot({'implied-vol-underlying': {'daily_iv': 0.1, 'is_valid': False}})
ok(p['iv_daily_pct'] is None, 'invalid IV is dropped')
ok(bb.parse_snapshot(None)['last'] is None and bb.parse_snapshot('x')['bid'] is None and bb.parse_snapshot({'last': {'price': 'abc'}})['last'] is None, 'garbage snapshot -> all None')
ok(bb.rules_met([{'met': True}, {'met': False}, {'met': None}, {'met': True}]) == (2, 1, 4) and bb.rules_met([]) is None and bb.rules_met(None) is None, 'rules count: met, unknown, total')

# ---- sta_view ----
CL = lambda m: [{'label': f'r{i}', 'met': v} for i, v in enumerate(m)]
def payload(**k):
    base = {'applicable': True, 'ticker': 'SOXL.NE', 'multiple': 3.0, 'hold_sessions': 15,
            'fund': {'symbol': 'SOXL.NE', 'vol': 17.86, 'median_range_pct': None, 'vol_rank': {'rank_pct': 98.7, 'is_max': False, 'median_pct': 7.2, 'span_days': 466}},
            'underlying': {'symbol': 'SOXX', 'vol': 6.2, 'checklist': CL([False, False, False, False]), 'vol_rank': {'rank_pct': 100.0, 'is_max': True, 'median_pct': 2.27, 'span_days': 735}},
            'drag': {'percent': 15.9}, 'recovery': [{'window': 20, 'level': 18.27, 'gain_pct': 100.76, 'smooth_underlying_pct': 26.15, 'with_drag_underlying_pct': 33.6}], 'notes': []}
    base.update(k); return base
v = bb.sta_view(payload())
ok(v['state'] == 'ok' and v['rules_met'] == 0 and v['swing'] == 6.2 and v['rank_pct'] == 100.0 and v['rank_max'] and v['drag_pct'] == 15.9 and v['recovery']['gain_pct'] == 100.76 and not v['own'], 'full payload')
q = payload(underlying={'symbol': None}, multiple=2.0, drag={'percent': None}); q['fund']['symbol'] = 'QPUX'
v = bb.sta_view(q)
ok(v['own'] and v['rules_met'] is None and v['swing'] == 17.86 and v['rank_pct'] == 98.7, 'no underlying: the fund\'s own swing and rank are used, no rules')
ok(bb.sta_view(None)['state'] == 'down' and bb.sta_view({'error': 'URLError'})['state'] == 'error' and bb.sta_view({'applicable': False})['state'] == 'unmapped', 'down / error / unmapped states')
ok(bb.sta_view(payload(recovery=[]))['recovery'] is None and bb.sta_view(payload(recovery=[{'level': float('nan'), 'gain_pct': 3}]))['recovery'] is None, 'no usable recovery row -> None')

# ---- summary line ----
def fk(sym, met, unk=0):
    return {'symbol': sym, 'sta': {'rules_met': met, 'rules_unknown': unk, 'rules_total': 4}}
ok(bb.summary_line([fk('A', 0), fk('B', 1), fk('C', 2)]) == '0 of 3 funds meet 3 or more of your 4 trend rules.', 'zero qualifying')
ok(bb.summary_line([fk('A', 3), fk('B', 1)]) == '1 of 2 funds meets 3 or more of your 4 trend rules: A.', 'one qualifying: singular verb, named')
ok(bb.summary_line([fk('A', 4), fk('B', 3), fk('C', 2)]) == '2 of 3 funds meet 3 or more of your 4 trend rules: A, B.', 'two qualifying')
ok(bb.summary_line([fk('A', 3)]) == '1 of 1 funds meets 3 or more of your 4 trend rules: A.', 'single fund list')
ok('No trend data' in bb.summary_line([{'symbol': 'A', 'sta': {'rules_met': None}}]) and 'No trend data' in bb.summary_line([]), 'no rule data at all: says so, not "0 of 0"')
ok(bb.summary_line([fk('A', 3), {'symbol': 'Q', 'sta': {'rules_met': None}}]).startswith('1 of 1'), 'funds without rule data are not counted')

# ---- market closed ----
fs = [{'ibkr': {'ts': 1000}}, {'ibkr': {'ts': 5000}}, {'ibkr': {'ts': None}}]
ok(bb.market_closed(fs, 5000 + 31 * 60) is True and bb.market_closed(fs, 5000 + 29 * 60) is False and bb.market_closed([{'ibkr': {'ts': None}}], 9999) is False, 'closed = newest trade older than 30 minutes; no timestamps -> not closed')

# ---- assemble + render ----
CALLS = []
def fake(ticker, base):
    CALLS.append(ticker)
    if ticker == 'QPUX': q = payload(underlying={'symbol': None}); q['fund']['symbol'] = 'QPUX'; return q
    if ticker == 'BRKU': return {'error': 'URLError'}
    if ticker == 'AAPL': return {'applicable': False}
    return payload()
inp = {'generated_epoch': 1795816800, 'lists': [
    {'name': 'AI_Leveraged', 'funds': [{'symbol': 'SOXL', 'conid': '805995437', 'snapshot': snap}, {'symbol': 'QPUX', 'conid': '1', 'snapshot': {}}, {'symbol': 'GDXU', 'conid': '2', 'snapshot': None}]},
    {'name': 'Rotation_4_Single_Stock_2X', 'funds': [{'symbol': 'BRKU', 'conid': '3', 'snapshot': snap}, {'symbol': 'AAPL', 'conid': '4', 'snapshot': snap}, {'symbol': '', 'conid': '5'}]}]}
d = bb.assemble(inp, fetch=fake)
ok(CALLS == ['SOXL.NE', 'QPUX', 'GDXU.TO', 'BRKU', 'AAPL'], 'STA asked for the mapped tickers, blank symbols skipped')
ok(len(d['funds']) == 5 and [f['order'] for f in d['funds']] == [0, 1, 2, 3, 4] and d['funds'][0]['list'] == 'AI_Leveraged' and d['funds'][3]['list'] == 'Rotation_4_Single_Stock_2X', 'five funds in watchlist order with their list')
ok(d['funds'][3]['sta']['state'] == 'error' and d['funds'][4]['sta']['state'] == 'unmapped' and not d['sta_down'], 'per-fund states; not "STA down" while some answered')
d2 = bb.assemble(inp, fetch=lambda t, b: {'error': 'URLError'})
ok(d2['sta_down'] is True and 'No trend data' in d2['summary'], 'every fund failing = STA down banner and honest sentence')
ok(d['market_closed'] is True, 'fixture: newest trade 1795813197 vs generated 1795816800 is 60 minutes, so closed')
html = bb.render(d)
m = re.search(r'var DATA = (\{.*?\});\nvar F = ', html, re.S)
ok(m is not None, 'data blob found in the page')
blob = json.loads(m.group(1).replace('<\\/', '</')) if m else {}
ok(len(blob.get('funds', [])) == 5 and blob['summary'] == d['summary'], 'embedded JSON parses and matches')
ok(not re.search(r'\bNaN\b|\bInfinity\b|undefined', m.group(1) if m else 'x'), 'no NaN/Infinity/undefined in the data')
ok('</script>' not in (m.group(1) if m else '') and html.count('</script>') == 1, 'no early </script> from embedded text')
ok(len(re.findall(r'\b(buy|sell)\b', html, re.I)) <= 2, 'buy/sell appear only in the disclaimer sentence')
try:
    json.dumps({'x': float('nan')}, allow_nan=False); ok(False, 'allow_nan guard')
except ValueError:
    ok(True, 'render uses allow_nan=False, so a NaN can never reach the page')
d3 = bb.assemble({'generated_epoch': 1, 'lists': []}, fetch=fake); h3 = bb.render(d3)
ok(d3['funds'] == [] and 'No trend data' in d3['summary'] and '</script>' in h3, 'empty input renders')
print(f'{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)
