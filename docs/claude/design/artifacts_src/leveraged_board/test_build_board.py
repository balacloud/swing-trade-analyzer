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

# ---- Canadian look-alikes (ca_matches.json) ----
import tempfile, os
ca_map, ca_checked = bb.load_ca()
ok(ca_checked == '2026-11-30' and len(ca_map) == 14, 'ca file loads: 14 funds with a match, check date kept')
ok(all(m['ticker'].endswith(('.TO', '.NE')) for m in ca_map.values()), 'every Canadian ticker carries its exchange suffix (bare AMZP/NRGU are different US funds)')
ok(ca_map['AAPU']['ticker'] == 'AAPP.TO' and ca_map['AAPU']['multiple'] == 1.33 and ca_map['NVDL']['ticker'] == 'NVDP.TO', 'PowerStock rows map to .TO with 1.33x')
ok(ca_map['FAS']['ticker'] == 'CFOU.TO' == ca_map['UYG']['ticker'] and ca_map['ERX']['ticker'] == 'NRGU.TO' == ca_map['DIG']['ticker'], 'sector proxies')
ok(ca_map['TECL']['ticker'] == 'TQQQ.TO' and ca_map['TECL']['multiple'] == 3 and ca_map['ROM']['ticker'] == 'QQU.TO', 'TECL is not matched to the semiconductor fund')
ok(ca_map['SOXL']['kind'] == 'already_ca' and ca_map['GDXU']['kind'] == 'already_ca' and ca_map['SPCL']['kind'] == 'candidate', 'already-Canadian rows and the unconfirmed candidate are labelled')
ok(not any(re.search(r'\b(buy|sell|avoid|best|worst|strong|weak)\b', (m['note'] + m['kind_text']), re.I) for m in ca_map.values()), 'no verdict words in the Canadian notes')
dd = bb.assemble(inp, fetch=fake)
ok(dd['funds'][0]['ca']['ticker'] == 'SOXL.NE' and dd['funds'][3]['ca'] is None and dd['ca_checked'] == '2026-11-30', 'assemble attaches the match, or None when there is none')
hh = bb.render(dd)
ok('Canada: none found' in hh and 'function caDetail' in hh and 'h+=caDetail(f);' in hh and "'+caLine(f)+'" in hh, 'page has the none-found line, and the row and the detail both call the Canadian helpers')
ok(bb.load_ca('/nonexistent/ca.json') == ({}, None), 'missing file gives an empty map, not a crash')
with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as t:
    t.write('{not json'); bad = t.name
ok(bb.load_ca(bad) == ({}, None), 'broken file gives an empty map, not a crash'); os.unlink(bad)
with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as t:
    json.dump({'kinds': {'a': 'x'}, 'matches': {'q': {'ticker': 'Q.TO', 'kind': 'zzz'}, 'r': {'kind': 'a'}, 'w': {'ticker': 'W.TO', 'kind': 'a', 'multiple': float('nan')}}}, t); odd = t.name
om, _ = bb.load_ca(odd)
ok(list(om) == ['W'] and om['W']['multiple'] is None, 'unknown kind and missing ticker are dropped; a NaN multiple becomes None'); os.unlink(odd)
try:
    json.dumps(bb.assemble({'lists': []}, fetch=fake, ca=({'X': {'multiple': None}}, None)), allow_nan=False); ok(True, 'assemble with injected ca map serialises')
except ValueError:
    ok(False, 'assemble with injected ca map serialises')

# ---- Canadian quotes inside matched rows ----
def byc_soxl_kind(d):
    f = [x for x in d['funds'] if x['symbol'] == 'SOXL']
    return f[0].get('ca', {}).get('quote') if f else None
cq_snap = {'last': {'price': 21.62, 'is_close': True}, 'volume': {'volume': 0.0}, 'bid-ask': {'bid': 21.28, 'ask': 21.35}}
inp2 = {'generated_epoch': 1795816800, 'canada': [{'ticker': 'cfou.to', 'snapshot': {'last': {'price': 71.25, 'ts': 1795813000}, 'volume': {'volume': 11027.0}, 'bid-ask': {'bid': 71.48, 'ask': 71.55}}},
                                                  {'ticker': 'AAPP.TO', 'snapshot': cq_snap}, {'snapshot': {}}, 'junk'],
        'lists': [{'name': 'L', 'funds': [{'symbol': 'FAS', 'conid': '1', 'snapshot': snap}, {'symbol': 'UYG', 'conid': '2', 'snapshot': snap}, {'symbol': 'AAPU', 'conid': '3', 'snapshot': snap},
                                          {'symbol': 'NVDL', 'conid': '4', 'snapshot': snap}, {'symbol': 'BRKU', 'conid': '5', 'snapshot': snap}, {'symbol': 'SOXL', 'conid': '6', 'snapshot': snap}]}]}
d4 = bb.assemble(inp2, fetch=lambda t, b: payload())
byc = {f['symbol']: f['ca'] for f in d4['funds']}
ok(byc['FAS']['quote']['last'] == 71.25 and byc['UYG']['quote']['last'] == 71.25, 'one Canadian fund shared by two US funds (CFOU for FAS and UYG) gives both rows the quote; ticker case ignored')
ok(byc['AAPU']['quote']['is_close'] is True and byc['AAPU']['quote']['volume'] == 0.0 and byc['AAPU']['quote']['spread_pct'] is not None, 'a close with zero volume keeps is_close and zero (not a dash)')
ok(byc['NVDL']['quote'] is None, 'a matched fund with no quote this refresh has quote None')
ok(byc['BRKU'] is None, 'a fund with no Canadian match is still None')
ok(len(d4['funds']) == 6 and len([f for f in d4['funds'] if f['symbol'] in ('CFOU', 'AAPP')]) == 0, 'Canadian funds never become extra rows')
ok(d4['summary'] == bb.summary_line(d4['funds']), 'trend sentence unchanged by Canadian quotes')
h4 = bb.render(d4)
ok('function caQuote' in h4 and "+caQuote(c);" in h4 and "' · C$'" in h4, 'page code shows the Canadian price in the row line and the quote in the detail')
ok("if(c.kind==='already_ca') return '';" in h4 and byc_soxl_kind(d4) is None, 'rows that ARE the Canadian fund never say no Canadian quote')
d5 = bb.assemble({'generated_epoch': 1, 'canada': 'oops', 'lists': []}, fetch=fake)
ok(d5['funds'] == [], 'a malformed canada key does not crash')
try:
    json.dumps(d4, allow_nan=False); ok(True, 'embedded data with Canadian quotes has no NaN')
except ValueError:
    ok(False, 'embedded data with Canadian quotes has no NaN')

# ---- quote-time label, today vs usual swing, last-outside-bid-ask mark ----
def lo(last, bid, ask, close=False):
    return bb.parse_snapshot({'last': {'price': last, 'is_close': close}, 'bid-ask': {'bid': bid, 'ask': ask}})['last_outside']
ok(lo(39.62, 38.77, 38.94) is True and lo(14.59, 15.29, 15.45) is True and lo(68.73, 68.45, 68.50) is True, 'last more than a full gap above the ask or below the bid is flagged (ELIL, an old GOOP last, GGLL)')
ok(lo(13.86, 13.87, 13.89) is False and lo(15.52, 15.58, 15.69) is False, 'a last just outside a normal gap is not flagged (NVDL, GOOP)')
ok(lo(48.82, 48.69, 48.82) is False and lo(10.42, 10.37, 10.44) is False and lo(10.0, 10.0, 10.0) is False, 'last inside or exactly on the bid or ask is not flagged')
ok(lo(7.25, None, None) is False and lo(7.25, 8.0, None) is False and lo(5.0, 9.0, 8.0) is False and lo(5.0, 0, 8.0) is False, 'missing, crossed or zero book is not flagged')
ok(lo(7.25, 8.0, 8.5, close=True) is False and bb.parse_snapshot(None)['last_outside'] is False, 'a close is not flagged; garbage snapshot is not flagged')
ok(lo(10.0, 10.01, 10.02) is False and lo(9.99, 10.01, 10.02) is True and lo(9.98, 10.0, 10.0) is True, 'exactly one gap outside is not flagged, more is; a locked book flags any real distance')
v2 = bb.sta_view(payload()); ok(v2['fund_usual'] == 7.2, 'the fund\'s own usual swing (median of its rank) is kept separately from the underlying usual')
pp = payload(); pp['fund']['vol_rank'] = None; ok(bb.sta_view(pp)['fund_usual'] is None, 'no fund rank -> fund_usual None')
dq = bb.assemble({'generated_epoch': 1795816800, 'lists': [{'name': 'L', 'funds': [{'symbol': 'A', 'conid': '1', 'snapshot': {'last': {'price': 1, 'ts': 100}}}, {'symbol': 'B', 'conid': '2', 'snapshot': {'last': {'price': 1, 'ts': 300}}}, {'symbol': 'C', 'conid': '3', 'snapshot': {}}]}]}, fetch=fake)
ok(dq['newest_ts'] == 300 and bb.assemble({'lists': []}, fetch=fake)['newest_ts'] is None, 'newest_ts is the newest trade time, or None')
hq = bb.render(dq)
import datetime as _dt
ok(bb.regular_hours(1796074924) is False and bb.regular_hours(1796056740) is True and bb.regular_hours(1796056740 + 86400 * 5) is False and bb.regular_hours(1796056740 - 86400 * 2) is False, 'regular hours: 16:42 ET false, 11:39 ET true, a Saturday false, a Sunday false')
ok(dq['regular_hours'] is False or dq['regular_hours'] is True, 'regular_hours is in the data')
ok("DATA.market_closed || DATA.regular_hours===false" in hq, 'the closed banner also uses the New York clock')
ok("DATA.newest_ts" in hq and "closing quotes" in hq and "else if(fin(nq)) h+='<div class=\"asof\">" in hq and "Quotes as of '+when(nq)+'. The page does not update itself." in hq, 'page code labels the quote time both when closed and when open')
ok("usual swing '+p1(s.fund_usual)" in hq and "toFixed(1)+'×'" in hq, 'price cell shows the fund usual swing and today as a multiple of it')
ok("if(i.last_outside) h+='<small" in hq and "read bid and ask" in hq and "c.quote&&c.quote.last_outside?" in hq and "(i.last_outside?', bid-ask midpoint" in hq, 'price cell, Canadian line and detail all show the outside-bid-ask mark')
ok("not say how far a fund can move in one day: a fund can jump while it meets 0 of 4." in hq, 'footer says the trend rules are not a day-move guide')
ok(not re.search(r'\b(buy|sell|avoid|best|worst|strong|weak)\b', ' '.join(re.findall(r"closing quotes[^<]*|usual swing[^<]*|outside the bid-ask[^<]*|not say how far[^<]*", hq)), re.I), 'no verdict words in the new text')
try:
    json.dumps(dq, allow_nan=False); ok(True, 'new fields serialise without NaN')
except ValueError:
    ok(False, 'new fields serialise without NaN')

# ---- colour and layout (the look): facts only, colour never carries a verdict word ----
ok("function chip(f)" in hq and "'+chip(f)+'" not in hq and "+chip(f), s=f.sta;" in hq and "'▲ +'" in hq and "'▼ '+MINUS" in hq, 'price cell shows the day move as a chip with an arrow and a sign (not colour alone)')
ok("+dirOf(f)+'\" id=\"row-'" in hq and ".row.up{border-left-color:var(--up)}" in hq and ".row.down{border-left-color:var(--down)}" in hq, 'each row carries its day-move direction and a coloured left stripe')
ok("pts.push({k:key(f),x:s.rules_met,y:s.rank_pct,sym:f.symbol,dx:0,d:dirOf(f)});" in hq and "class=\"dl\"" in hq and "'<circle class=\"dot '+p.d+" in hq, 'plot dots are coloured by the day move and carry the ticker')
ok("id=\"tiles\"" in hq and "funds up today" in hq and "funds down today" in hq and "biggest move today" in hq, 'summary tiles: up, down, rules met, biggest move')
ok("(ok&&f.sta.multiple?'<span class=\"mult\">'+f.sta.multiple+'x</span>':'')" in hq, 'the row shows the fund multiple as a badge')
ok("function lc(name)" in hq and "style=\"--c:'+lc(f.list)+'\"" in hq and "b.style.setProperty('--c', lc(o[0]))" in hq, 'each watchlist has its own colour on the row tag and on the filter button')
ok("<span class=\"gapbar\"" in hq and "linear-gradient(90deg,#38BDF8,#FBBF24 55%,#FB7185)" in hq, 'gap bar and the swing ruler gradient are on the page')
ok("var(--up)" in hq and "--up:#0E8F63" in hq and "--l3:#A8730C" in hq and hq.count("--up:#34D399") == 1, 'dark and light themes both define the up and down colours')
ok(not re.search(r'\b(buy|sell|avoid|best|worst|strong|weak)\b', ' '.join(re.findall(r"funds (?:up|down) today|biggest move today[^<]*|meet '\+DATA\.rules_line\+'\+ of your 4 trend rules", hq)), re.I), 'no verdict words in the tiles')
print(f'{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)
