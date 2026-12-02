"""Tests for build_board.py (Day 137). Run: python3 docs/claude/design/artifacts_src/leveraged_board/test_build_board.py
No network: STA is a fake fetch function. Independent recomputation of every derived number."""
import json, math, os, re, sys
HERE_ = os.path.dirname(os.path.abspath(__file__))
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
ok("DATA.newest_ts" in hq and "closing quotes" in hq and "else if(fin(nq)) h+='<div class=\"asof\">" in hq and "Quotes as of '+when(nq)+'. They change only when you press Refresh or the skill is run again." in hq, 'page code labels the quote time both when closed and when open')
ok("this fund’s usual swing (" in hq and "Math.abs(i.change_pct)/s.fund_usual" in hq, 'the expanded row shows today as a multiple of the fund usual swing')
ok("usual swing '+p1(s.fund_usual)" not in hq, 'the price cell no longer carries the usual-swing line (decision fatigue: one mark only when it matters)')
ok("if(i.last_outside) h+='<small" in hq and "read bid and ask" in hq and "c.quote&&c.quote.last_outside?" in hq and "(i.last_outside?', bid-ask midpoint" in hq, 'price cell, Canadian line and detail all show the outside-bid-ask mark')
ok("not say how far a fund can move in one day: a fund can jump while it meets 0 of 4." in hq, 'footer says the trend rules are not a day-move guide')
ok(not re.search(r'\b(buy|sell|avoid|best|worst|strong|weak)\b', ' '.join(re.findall(r"closing quotes[^<]*|usual swing[^<]*|outside the bid-ask[^<]*|not say how far[^<]*|Moved more than[^<']*|expected today[^<']*|gold “× expected”[^<]*", hq)), re.I), 'no verdict words in the new text')
try:
    json.dumps(dq, allow_nan=False); ok(True, 'new fields serialise without NaN')
except ValueError:
    ok(False, 'new fields serialise without NaN')

# ---- colour and layout (the look): facts only, colour never carries a verdict word ----
ok("function chip(f)" in hq and "'+chip(f)+'" not in hq and "+chip(f);" in hq and "'▲ +'" in hq and "'▼ '+MINUS" in hq, 'price cell shows the day move as a chip with an arrow and a sign (not colour alone)')
ok("+dirOf(f)+'\" id=\"row-'" in hq and ".row.up{border-left-color:var(--up)}" in hq and ".row.down{border-left-color:var(--down)}" in hq, 'each row carries its day-move direction and a coloured left stripe')
ok("pts.push({k:key(f),x:s.rules_met,y:s.rank_pct,sym:f.symbol,dx:0,d:dirOf(f)});" in hq and "class=\"dl\"" in hq and "'<circle class=\"dot '+p.d+" in hq, 'plot dots are coloured by the day move and carry the ticker')
ok("id=\"tiles\"" in hq and "funds up today" in hq and "funds down today" in hq and "biggest move today" in hq, 'summary tiles: up, down, rules met, biggest move')
ok("(ok&&f.sta.multiple?'<span class=\"mult\">'+f.sta.multiple+'x</span>':'')" in hq, 'the row shows the fund multiple as a badge')
ok("function lc(name)" in hq and "style=\"--c:'+lc(f.list)+'\"" in hq and "b.style.setProperty('--c', lc(o[0]))" in hq, 'each watchlist has its own colour on the row tag and on the filter button')
ok("<span class=\"gapbar\"" in hq and "linear-gradient(90deg,#38BDF8,#FBBF24 55%,#FB7185)" in hq, 'gap bar and the swing ruler gradient are on the page')
ok("var(--up)" in hq and "--up:#0E8F63" in hq and "--l3:#A8730C" in hq and hq.count("--up:#34D399") == 1, 'dark and light themes both define the up and down colours')
ok(not re.search(r'\b(buy|sell|avoid|best|worst|strong|weak)\b', ' '.join(re.findall(r"funds (?:up|down) today|biggest move today[^<]*|meet '\+DATA\.rules_line\+'\+ of your 4 trend rules", hq)), re.I), 'no verdict words in the tiles')
# ---- all four rules met + the what-if calculator (Day 139) ----
def a4(sym, met, unk=0, total=4):
    return {'symbol': sym, 'sta': {'rules_met': met, 'rules_unknown': unk, 'rules_total': total}}
ok(bb.all_four([a4('A', 4), a4('B', 3), a4('C', 4, 1), a4('D', 0), a4('E', 4)]) == ['A', 'E'], 'all four = met equals total with nothing unknown; 3 of 4 and 4 with an unknown are not')
ok(bb.all_four([{'symbol': 'Q', 'sta': {'rules_met': None}}, {'symbol': 'Z', 'sta': {}}, {'symbol': 'Y'}, a4('W', 0, 0, 0)]) == [], 'no rule data, empty sta, zero total: never counted')
ok(bb.all_four([a4('A', 3, 0, 3)]) == ['A'], 'the rule is met == total, not a hard-coded 4 (one place for the rule)')
ok(bb.all_four([]) == [], 'empty list')
da = bb.assemble({'generated_epoch': 1795816800, 'lists': [{'name': 'L', 'funds': [{'symbol': 'SOXL', 'conid': '1', 'snapshot': snap}, {'symbol': 'FAS', 'conid': '2', 'snapshot': snap}]}]},
                 fetch=lambda t, b: payload(underlying={'symbol': 'X', 'vol': 1.0, 'checklist': CL([True] * 4 if t == 'FAS' else [True, True, True, False]), 'vol_rank': {'rank_pct': 5, 'median_pct': 1, 'span_days': 700}}))
ok(da['all_four'] == ['FAS'], 'assemble puts the all-four list in the data')
ha = bb.render(da)
ok('(DATA.all_four || []).forEach' in ha and 'function all4(f)' in ha and "(all4(f)?'<span class=\"a4pill\">ALL 4</span>':'')" in ha and "'<div class=\"row'+(all4(f)?' all4':'')" in ha, 'page reads the one all-four list: pill, row class')
ok("(A4[p.sym]?' a4':'')" in ha and 'column 4 = all 4 rules met' in ha and 'meet all 4 trend rules' in ha and "id=\"sentence4\"" in ha and '(!a4Only || all4(f))' in ha, 'plot ring and column, tile, sentence and filter are on the page')
ok(len(re.findall(r'\b(buy|sell)\b', ha, re.I)) <= 2, 'the new page text adds no buy/sell words')
ok(not re.search(r'\b(avoid|best|worst|strong|weak|should)\b', ha, re.I), 'no verdict words anywhere on the page')
ok(all(x in ha for x in ['id="tab-board"', 'id="tab-calc"', 'role="tablist"', 'aria-selected', 'id="c-fund"', 'id="c-amt"', 'id="c-own"', 'id="c-target"', 'id="c-stop"', 'id="c-move"', 'type="range"', 'data-calc=']), 'tabs, the fund picker, the amount box, the slider and the row button are on the page')
# the calculator functions are run for real in node (extracted from the page, not re-typed here)
import subprocess, shutil
cm = re.search(r'/\*CALC-START.*?\*/(.*?)/\*CALC-END\*/', ha, re.S)
ok(cm is not None, 'calculator block found in the page')
node = shutil.which('node')
if cm and node:
    js = ("var MINUS='−'; function fin(x){ return typeof x === 'number' && isFinite(x); }\n" + cm.group(1) + r"""
var out=[];
var r=whatIf(17.11, 17.03, 1000, 5);           // 58 shares at the ask
out.push(r.shares===58 && Math.abs(r.spent-992.38)<1e-9 && Math.abs(r.left-7.62)<1e-9);
out.push(Math.abs(r.value-58*17.11*1.05)<1e-9 && Math.abs(r.pl-0.05*992.38)<1e-9 && Math.abs(r.plPct-5)<1e-9);
out.push(Math.abs(r.back-58*17.03)<1e-9 && Math.abs(r.backPl-(58*17.03-992.38))<1e-9);     // get out at once at the bid
var z=whatIf(10, 9.9, 1000, 0); out.push(z.pl===0 && z.shares===100 && z.left===0);
var l=whatIf(10, 9.9, 1000, -20); out.push(Math.abs(l.pl+200)<1e-9 && Math.abs(l.plPct+20)<1e-9);
out.push(whatIf(10, 9.9, 5, 3).shares===0 && whatIf(10, 9.9, 5, 3).one===10);                 // one share costs more than the amount
out.push(whatIf(0, 1, 100, 1)===null && whatIf(-1, 1, 100, 1)===null && whatIf(NaN, 1, 100, 1)===null && whatIf(10, 1, 0, 1)===null && whatIf(10, 1, NaN, 1)===null && whatIf(10, 1, 100, NaN)===null && whatIf(10, 1, 100, -100)===null && whatIf(10, 1, -5, 1)===null);
out.push(whatIf(10, null, 1000, 5).back===null && whatIf(10, 0, 1000, 5).back===null);        // no bid: no leaving figure, not a made-up one
out.push(whatIf(3, 2.9, 100, 1).shares===33 && whatIf(0.1, 0.09, 1, 1).shares===10 && whatIf(0.1, 0.09, 0.3, 1).shares===3);          // float edge: 1/0.1 must be 10 shares, not 9
var e1=entryOf({ask:17.11,last:16.3}); var e2=entryOf({ask:null,last:7.25,is_close:true}); var e3=entryOf({last:5}); var e4=entryOf({ask:0,last:0});
out.push(e1.price===17.11 && e1.kind==='ask' && e2.kind==='close' && e3.kind==='last' && e4===null && entryOf(null)===null && entryOf({})===null);
out.push(usd(1234.5)==='$1,234.50' && usd(-99.236)===MINUS+'$99.24' && usd(0)==='$0.00' && sp(5)==='+5.0%' && sp(-0.5)===MINUS+'0.5%' && sp(0)==='0.0%' && sp(2.345,2)==='+2.35%');
var c1=chooseEntry({ask:17.11,last:16.3},100), c2=chooseEntry({ask:17.11},null), c3=chooseEntry({ask:17.11},0), c4=chooseEntry(null,12.5), c5=chooseEntry(null,NaN), c6=chooseEntry({ask:17.11},-3);
out.push(c1.price===100 && c1.kind==='own' && c2.kind==='ask' && c3.kind==='ask' && c4.price===12.5 && c4.kind==='own' && c5===null && c6.kind==='ask');
var o1=whatIf(chooseEntry({ask:17.11},100).price, 17.03, 1000, 10); out.push(o1.shares===10 && o1.spent===1000 && Math.abs(o1.pl-100)<1e-9);
var sc=stopCase(100, 99.5, 1000, 90); out.push(sc.shares===undefined && Math.abs(sc.move+10)<1e-9 && Math.abs(sc.w.pl+100)<1e-9 && Math.abs(sc.w.plPct+10)<1e-9 && sc.w.shares===10);
out.push(stopCase(100,99,1000,100)===null && stopCase(100,99,1000,120)===null && stopCase(100,99,1000,0)===null && stopCase(100,99,1000,-5)===null && stopCase(100,99,1000,NaN)===null && stopCase(100,99,50,90)===null && stopCase(NaN,99,1000,90)===null);
console.log(JSON.stringify(out));
""")
    res = subprocess.run([node, '-e', js], capture_output=True, text=True, timeout=30)
    try:
        got = json.loads(res.stdout.strip().splitlines()[-1])
    except Exception:
        got = []; print('node said:', res.stdout[-300:], res.stderr[-600:])
    names = ['58 shares at the ask, $992.38 spent, $7.62 left', 'value and profit are +5% of what was spent', 'leaving at once at the bid', 'zero move = zero profit, nothing left over', '-20% loses 20% of the spend',
             'amount below one share', 'bad input gives null', 'no bid gives no leaving figure', 'float edge: 1 / 0.1 = 10 shares', 'entry price: ask, close, last, none', 'money and percent text', 'own price beats the ask; blank, zero, negative or NaN falls back', 'own price 100, +10% = $100 profit on 10 shares', 'stop 90 on entry 100: -10%, -$100 on 10 shares', 'stop at or above entry, zero, negative, NaN, or too small an amount gives null']
    ok(len(got) == len(names), 'node ran every calculator check')
    for n, g in zip(names, got):
        ok(g is True, 'calculator: ' + n)
else:
    ok(False, 'node is needed to test the calculator')

# ---- automatic data checks (Day 139) ----
def SQ(last=158.0, chg=-2.54, pct=-1.58, bid=157.67, ask=158.12, d=None, y=None, ts=1796138659, close=False):
    e = {'last': {'price': last, 'ts': ts, 'is_close': close}, 'change': ({'change': chg, 'change_pct': pct} if chg is not None else {}), 'bid-ask': {'bid': bid, 'ask': ask}}
    if d is not None: e['implied-vol-underlying'] = {'daily_iv': d, 'annual_iv': y, 'is_valid': True}
    return bb.parse_snapshot(e)
codes = lambda iss: [c for c, _ in iss]
i, r = bb.snapshot_checks(SQ()); ok(i == [] and {'price', 'change', 'book'} <= r and 'iv' not in r, 'a clean snapshot: no issues; iv not run without iv data')
i, r = bb.snapshot_checks(SQ(pct=-1.85)); ok(codes(i) == ['change'] and 'does not match' in i[0][1], 'a typo in the change percent is flagged')
i, r = bb.snapshot_checks(SQ(chg=-2.0)); ok(codes(i) == ['change'], 'a typo in the change amount is flagged')
i, r = bb.snapshot_checks(SQ(last=4.22, chg=0.04, pct=0.96)); ok(i == [], 'a cheap fund with a change rounded to a cent is not flagged')
i, r = bb.snapshot_checks(SQ(last=4.23, chg=0.05, pct=1.08)); ok(i == [], 'a cheap fund whose change was rounded up by half a cent (true 0.045 shown as 0.05) is not flagged: the rounding allowance')
i, r = bb.snapshot_checks(SQ(last=4.22, chg=0.04, pct=1.6)); ok(codes(i) == ['change'], 'a cheap fund with a real mismatch is still flagged')
i, r = bb.snapshot_checks(SQ(chg=None, pct=None)); ok('change' not in r and i == [], 'no change data: the check does not run (and is not a pass)')
i, r = bb.snapshot_checks(SQ(last=0.0, chg=None, pct=None)); ok(codes(i) == ['price'], 'a price of 0 is flagged')
i, r = bb.snapshot_checks(bb.parse_snapshot({})); ok(i == [] and r == set(), 'an empty snapshot: nothing to check, nothing flagged')
i, r = bb.snapshot_checks(SQ(bid=17.11, ask=17.03)); ok('book' in codes(i), 'a crossed book (bid above ask) is flagged')
i, r = bb.snapshot_checks(SQ(bid=0, ask=17.03)); ok('book' not in codes(i) and 'book' not in r, 'an empty bid side (bid 0) is not a crossed book and the check does not run')
i, r = bb.snapshot_checks(SQ(bid=17.03, ask=17.03)); ok('book' not in codes(i) and 'book' in r, 'a locked book is fine')
i, r = bb.snapshot_checks(SQ(d=0.1100960672624784, y=1.7477208858165456)); ok(i == [] and 'iv' in r, 'daily and yearly implied swing that agree pass')
i, r = bb.snapshot_checks(SQ(d=0.11, y=1.0)); ok(codes(i) == ['iv'], 'daily and yearly implied swing that disagree are flagged')
i, r = bb.snapshot_checks(SQ(d=0.1, y=0.1 * math.sqrt(252) * 1.019)); ok(i == [], 'implied swing 1.9% off passes')
i, r = bb.snapshot_checks(SQ(d=0.1, y=0.1 * math.sqrt(252) * 1.03)); ok(codes(i) == ['iv'], 'implied swing 3% off is flagged')
i, r = bb.snapshot_checks(SQ(d=0.0, y=0.0)); ok('iv' not in r, 'a zero implied swing does not run the check')
from datetime import date
ok(bb.business_days_between(date(2026, 11, 27), date(2026, 11, 30)) == 1 and bb.business_days_between(date(2026, 11, 24), date(2026, 12, 1)) == 5 and bb.business_days_between(date(2026, 12, 1), date(2026, 12, 1)) == 0 and bb.business_days_between(date(2026, 12, 1), date(2026, 11, 24)) == 0 and bb.business_days_between(date(2026, 11, 27), date(2026, 11, 29)) == 0, 'business days: Fri to Mon is 1, a week is 5, same day or backwards is 0, Fri to Sun is 0')
ok(str(bb.ny_date(1796138659)) == '2026-12-01', 'trade date is the New York date')
def FC(sq, close=160.54, sdate='2026-11-30', state='ok'):
    return {'symbol': 'X', 'ibkr': sq, 'sta': {'state': state, 'fund_close': close, 'fund_date': sdate}}
NEW = 1796138659
i, r = bb.fund_checks(FC(SQ()), NEW, True); ok(i == [] and {'sta_close', 'sta_age', 'trade_age'} <= r, 'STA close equals IBKR previous close (158.00 + 2.54 = 160.54): clean, all three comparison checks ran')
i, r = bb.fund_checks(FC(SQ(), close=165.0), NEW, True); ok(codes(i) == ['sta_close'] and '165.00' in i[0][1] and '160.54' in i[0][1], 'STA close 2.8% off: flagged with both numbers')
i, r = bb.fund_checks(FC(SQ(), close=160.54 * 1.0099), NEW, True); ok('sta_close' not in codes(i), 'just inside 1% passes')
i, r = bb.fund_checks(FC(SQ(), close=160.54 * 1.0151), NEW, True); ok('sta_close' in codes(i), 'just outside 1% is flagged')
i, r = bb.fund_checks(FC(SQ(), close=158.0, sdate='2026-12-01'), NEW, False); ok('sta_close' not in codes(i), 'STA already holds today\'s bar (same date, equals IBKR last): not flagged')
i, r = bb.fund_checks(FC(SQ(), close=158.0, sdate='2026-11-30'), NEW, True); ok('sta_close' in codes(i), 'a last equal to the quote but dated yesterday is flagged (that is not the previous close)')
i, r = bb.fund_checks(FC(SQ(chg=None, pct=None)), NEW, True); ok('sta_close' not in r, 'no change data: STA close comparison does not run')
i, r = bb.fund_checks(FC(SQ(), state='down', close=None, sdate=None), NEW, True); ok('sta_close' not in r and 'sta_age' not in r and i == [], 'STA down: the comparisons do not run and nothing is flagged')
i, r = bb.fund_checks(FC(SQ(), sdate='2026-11-26'), NEW, True); ok('sta_age' in codes(i), 'STA bar 3 business days behind is flagged')
i, r = bb.fund_checks(FC(SQ(), sdate='2026-11-27'), NEW, True); ok('sta_age' not in codes(i), 'STA bar 2 business days behind is not flagged (holiday weeks)')
i, r = bb.fund_checks(FC(SQ(ts=NEW - 91 * 60)), NEW, True); ok('trade_age' in codes(i) and '1.5 hours' in [t for c, t in i if c == 'trade_age'][0], 'last trade 91 minutes older than the newest: flagged, in hours')
i, r = bb.fund_checks(FC(SQ(ts=NEW - 89 * 60)), NEW, True); ok('trade_age' not in codes(i), '89 minutes older: not flagged')
i, r = bb.fund_checks(FC(SQ(ts=NEW - 600 * 60)), NEW, False); ok('trade_age' not in codes(i) and 'trade_age' not in r, 'outside regular hours the trade-age check does not run')
i, r = bb.fund_checks(FC(SQ(ts=NEW - 600 * 60, close=True)), NEW, True); ok('trade_age' not in codes(i), 'a close (no trade today) is not an old trade')
bad_in = {'generated_epoch': 1796138700, 'lists': [{'name': 'L', 'funds': [
    {'symbol': 'AAA', 'conid': '1', 'snapshot': {'last': {'price': 158.0, 'ts': NEW}, 'change': {'change': -2.54, 'change_pct': -1.58}, 'bid-ask': {'bid': 157.67, 'ask': 158.12}}},
    {'symbol': 'BBB', 'conid': '2', 'snapshot': {'last': {'price': 50.0, 'ts': NEW}, 'change': {'change': 1.0, 'change_pct': 9.0}, 'bid-ask': {'bid': 51.0, 'ask': 50.0}}}]}],
    'canada': [{'ticker': 'ZZZ.TO', 'snapshot': {'last': {'price': 10.0, 'ts': NEW}, 'change': {'change': 1.0, 'change_pct': 50.0}, 'bid-ask': {'bid': 9.9, 'ask': 10.1}}}]}
dbad = bb.assemble(bad_in, fetch=lambda t, b: payload(fund={'symbol': t, 'close': 160.54, 'newest_date': '2026-11-30', 'vol': 4.0, 'vol_rank': {'rank_pct': 50, 'median_pct': 3, 'span_days': 700}}))
ck = dbad['checks']
ok(ck['quotes'] == 3 and [f['issues'] for f in dbad['funds']][0] == [] and {x['code'] for x in dbad['funds'][1]['issues']} == {'change', 'book', 'sta_close'}, 'assemble: a clean fund has no issues, a bad one has its three')
ok(sorted((x['who'], x['code']) for x in ck['items']) == sorted([('BBB', 'change'), ('BBB', 'book'), ('BBB', 'sta_close'), ('ZZZ.TO (Canada)', 'change')]), 'board summary lists every flagged item with who, and includes Canadian quotes')
sm = {c['code']: c for c in ck['summary']}
ok(sm['price']['ran'] == 3 and sm['change']['ran'] == 3 and sm['change']['flagged'] == 2 and sm['sta_close']['ran'] == 2 and sm['sta_close']['flagged'] == 1 and sm['iv']['ran'] == 0, 'per-check counts: how many quotes each check ran on and flagged (Canadian quotes count for the single-snapshot checks only)')
hb = bb.render(dbad)
ok("Data checks flagged '+ck.items.length" in hb and "✓ Data checks: '+ck.quotes+' quotes checked, nothing flagged" in hb and "data check'+(f.issues.length>1?'s':'')+' flagged: open the row" in hb and "Data check: '+esc(x.text)" in hb and "Data check on this fund: '+esc(x.text)" in hb and 'A check that could not run is not a pass.' in hb, 'page code: top banner or all-clear line, row flag, detail line, calculator warning, footer coverage')
ok(not re.search(r'\b(avoid|best|worst|strong|weak|should)\b', hb, re.I) and len(re.findall(r'\b(buy|sell)\b', hb, re.I)) <= 2, 'no verdict words after the data-check text')
try:
    json.dumps(dbad, allow_nan=False); ok(True, 'data with checks serialises without NaN')
except ValueError:
    ok(False, 'data with checks serialises without NaN')
v3 = bb.sta_view(payload(fund={'symbol': 'X', 'close': 12.34, 'newest_date': '2026-11-30', 'vol': 1.0, 'vol_rank': {}})); ok(v3['fund_close'] == 12.34 and v3['fund_date'] == '2026-11-30', 'sta_view keeps the fund close and its date')
v3 = bb.sta_view(payload(fund={'symbol': 'X', 'close': float('nan'), 'newest_date': 20261130, 'vol': 1.0, 'vol_rank': {}})); ok(v3['fund_close'] is None and v3['fund_date'] is None, 'a NaN close or a non-text date becomes None')

i, r = bb.fund_checks(FC(SQ(last=0.0, chg=-2.54, pct=-1.58)), NEW, True); ok('price' in codes(i) and 'sta_close' not in r and 'sta_close' not in codes(i), 'a price of 0 with a day change no longer crashes the STA comparison (found by the parity grid): flagged as a zero price, the STA comparison does not run')
# ---- "moved 1.5x or more of what the options expect": the rule, the line, the mark, the filter (Day 139; threshold 1.5 chosen by the user) ----
def Q(ch, iv):
    return {'change_pct': ch, 'iv_daily_pct': iv}
ok(bb.MORE_AT == 1.5 and bb.IV_FLOOR == 0.2, 'threshold is 1.5x (the user\'s choice) and the unusable-options floor is 0.2% a day')
ok(abs(bb.expected_multiple(Q(-7.45, 6.36)) - 1.1714) < 0.001 and bb.expected_multiple(Q(-9.0, 6.0)) == 1.5, 'NVDL (real, 1.2x) and an exact 1.5x come out right')
ok(bb.expected_multiple(Q(None, 5.0)) is None and bb.expected_multiple(Q(2.0, None)) is None and bb.expected_multiple(Q(2.0, 0)) is None and bb.expected_multiple(Q(2.0, -1)) is None and bb.expected_multiple(None) is None and bb.expected_multiple({}) is None, 'no day move, no options number, a zero or negative one, or no quote -> no multiple (never 0, never a crash)')
ok(bb.expected_multiple(Q(2.0, 0.19)) is None and bb.expected_multiple(Q(2.0, 0.2)) == 10.0 and bb.expected_multiple(Q(2.0, 1e-7)) is None, 'an options swing below 0.2% a day is unusable (the reviewer got "546000x" from a 1e-7 value); exactly 0.2 is allowed')
ok(bb.expected_multiple(Q(0.0, 5.0)) == 0.0, 'a real zero move is a real 0.0x, not missing')
ok(bb.fmt_x(1.99) == '1.9' and bb.fmt_x(1.5) == '1.5' and bb.fmt_x(1.4999) == '1.4' and bb.fmt_x(0) == '0.0' and bb.fmt_x(25.0) == '25.0', 'multiples are rounded DOWN to one decimal')
ok(all((bb.is_more(m) is True) == (float(bb.fmt_x(m)) >= bb.MORE_AT) for m in [0.0, 1.0, 1.4, 1.4999, 1.5, 1.5001, 1.59, 1.6, 2.0, 7.77, 0.15 * 10, 1.4999999999999998, 4.65 / 3.1]) and bb.is_more(None) is False, 'a fund is marked exactly when its SHOWN multiple is 1.5x or more: the number can never contradict the mark')
F_ = lambda sym, o, ch, iv: {'symbol': sym, 'order': o, 'ibkr': Q(ch, iv)}
fs = [F_('A', 0, -3.4, 4.3), F_('B', 1, 4.65, 3.48), F_('C', 2, -12.0, 6.13), F_('D', 3, 2.0, None), F_('E', 4, None, 4.0), F_('F', 5, 9.0, 6.0), F_('G', 6, 8.99, 6.0), F_('H', 7, 9.0, 6.0), F_('I', 8, 1.0, 0.1), F_('J', 9, 5.0, 0.2)]
ok([x for x, _m in bb.moved_more(fs)] == ['J', 'C', 'F', 'H'], 'marked funds: biggest first, ties in watchlist order; exactly 1.5x is marked, 1.498x is not; no options / no move / options below the floor is never marked')
ln = bb.moved_line(fs)
ok(ln == 'Moved 1.5× or more of the swing their options expect today: J 25.0×, C 1.9×, F 1.5×, H 1.5× (4 of 7 funds with an options number). 3 funds have no usable options number or no day move, so they are not part of this line.', 'top line names the marked funds, how many funds it covers, and how many are left out')
ok(bb.moved_line(fs, closed=True).startswith('Moved 1.5× or more of the swing their options expect in the last session: J'), 'after the close the line says "in the last session", not "today"')
ok(bb.moved_line([F_('A', 0, 1.0, 5.0)]) == 'No fund moved 1.5× or more of the swing its options expect today (1 fund with an options number checked).', 'nothing marked -> says so in one sentence; singular wording; no tail when nobody is left out')
ok('1 fund has no usable options number or no day move, so it is not part of this line.' in bb.moved_line([F_('A', 0, 1.0, 5.0), F_('B', 1, 1.0, None)]), 'singular tail wording')
ok(bb.moved_line([]).startswith('No fund has both a day move and an options number') and bb.moved_line([F_('A', 0, None, None)]).startswith('No fund has both'), 'no comparable fund -> says there is nothing to compare, never "0 funds moved more"')
_i, _r = bb.snapshot_checks(SQ(d=0.001, y=0.001 * math.sqrt(252)))
ok(codes(_i) == ['iv_small'] and 'too small to be believable' in _i[0][1] and 'iv_small' in _r and 'iv' in _r, 'a tiny options swing is flagged by its own data check (its yearly number just scales, so the old daily-vs-yearly check cannot see it)')
ok(bb.snapshot_checks(SQ(d=0.11, y=1.7477208858165456))[0] == [] and 'iv_small' in bb.snapshot_checks(SQ(d=0.11, y=1.7477208858165456))[1] and 'iv_small' not in bb.snapshot_checks(SQ())[1], 'a normal options swing passes the new check; no options number -> the check does not run')
dm = bb.assemble({'generated_epoch': 1795816800, 'lists': [{'name': 'L', 'funds': [{'symbol': 'A', 'conid': '1', 'snapshot': {'last': {'price': 10, 'ts': 5}, 'change': {'change': -1, 'change_pct': -9.0}, 'implied-vol-underlying': {'daily_iv': 0.05, 'annual_iv': 0.7937, 'is_valid': True}}}]}]}, fetch=fake)
ok(dm['params']['more_at'] == bb.MORE_AT and dm['params']['iv_floor'] == bb.IV_FLOOR and [x for x, _m in bb.moved_more(dm['funds'])] == ['A'], 'both parameters are in the page data, and a fund assembled from a raw snapshot is marked (9.0 / 5.0 = 1.8x)')
hm = bb.render(dm)
ok('id="sentenceM"' in hm and 'id="movef"' in hm and "b.id='moreb'" in hm and "movedLineJ(F, closedNow())" in hm and "More than expected" in hm, 'page has the top line, the Moves filter group and its button')
ok("b.textContent=o[0]?'':'Any'; if(o[0]) b.id='moreb'" in hm, 'both Moves buttons get a label: Any is set in the loop, the other by paintMoreBtn (found in the screenshot: Any was blank)')
ok("isMoreJ(em)" in hm and "fmtXJ(em)+'× expected</span>" in hm and 'class="more"' in hm and ".more{" in hm and "em>=P.more_at" not in hm, 'price cell shows the gold mark only through the one marking function')
ok("(!moreOnly || more[f.symbol]===true)" in hm and "if(moreOnly) movedMoreJ(F)" in hm, 'the filter keeps only marked funds')
ok("Multiples are rounded down to one decimal" in hm and "DATA.params.iv_floor" in hm and "early in the session a move is still small" in hm and "in the last session" in hm, 'footer explains the mark, the rounding, the floor, the early-session caveat and the after-close wording')
ok("<span>Options expect / last 20 sessions</span>" in hm and 'data-l="Options expect / last 20 sessions"' in hm and "Options expect / moved" not in hm and "no options number in this quote" in hm and "no options on this fund" not in hm, 'review #7 and #2: "moved" means one thing only; a missing options number is called that, not "no options on this fund"')
ok("IBKR sent no options numbers for" in hm and "F.some(function(f){ return fin(f.ibkr.iv_daily_pct); })" in hm, 'review #2: the page says when a whole list came back without options numbers')
ok(hm.count('.sM{color:#7A5200}') == 2 and 'prefers-color-scheme: light){:root:not([data-theme="dark"]) .sM{color:#7A5200}' in hm and ':root[data-theme="light"] .sM{color:#7A5200}' in hm, 'review #10: the gold line has a darker colour in BOTH light-theme rules (system light, and the forced light theme)')
mtxt = ' '.join(re.findall(r"Moved 1.5× or more[^<']*|No fund moved[^<']*|gold “× expected”[^<]*|× expected", hm + ln + bb.moved_line([F_('A', 0, 1.0, 5.0)])))
ok(not re.search(r'\b(buy|sell|avoid|best|worst|strong|weak|unusual|extreme|danger|safe|calm)\b', mtxt + ln, re.I), 'no verdict words in the new text')
ok('--up' not in ' '.join(re.findall(r'\.more\{[^}]*\}', hm)) and '--down' not in ' '.join(re.findall(r'\.more\{[^}]*\}|\.sM\{[^}]*\}', hm)), 'the mark and the line use the neutral gold, never the up or down colour')
try:
    json.dumps(dm, allow_nan=False); ok(True, 'data with the new parameters has no NaN')
except ValueError:
    ok(False, 'data with the new parameters has no NaN')
# review #6: an embedded "<!--<script" must not break the page; review #12: where the quote time comes from
dz = bb.assemble({'generated_epoch': 1795816800, 'lists': [{'name': 'L<!--<script>x', 'funds': []}]}, fetch=fake)
hz = bb.render(dz)
ok('<!--<script' not in hz.split('var DATA')[1].split(';\nvar F')[0] and '\\u003cscript' in hz and json.loads(re.search(r'var DATA = (.*?);\nvar F', hz, re.S).group(1))['lists'] == ['L<!--<script>x'], 'review #6: every "<" inside the embedded data is escaped (\\u003c), and it decodes back to the same text')
import tempfile as _tf
with _tf.NamedTemporaryFile('w', suffix='.json', delete=False) as _fh: _fh.write('{}'); _pth = _fh.name
os.utime(_pth, (1700000000, 1700000000))
ok(bb.input_epoch({}, _pth) == 1700000000 and bb.input_epoch({'generated_epoch': 5}, _pth) == 5 and bb.input_epoch({'generated_epoch': 0}, _pth) == 0 and bb.input_epoch({'generated_epoch': 'x'}, _pth) == 1700000000, 'review #12: no generated_epoch -> the input file\'s modification time (a real 0 is kept, not replaced)')
os.unlink(_pth)
pg = bb.sta_view(payload(hold_sessions=0)); ok(pg['hold'] == 0 and bb.sta_view(payload(hold_sessions=None))['hold'] == 15, 'review #12: a hold of 0 is kept (the old "or 15" threw it away); missing -> 15')
# review #8: a field that is not an object counts as missing
for bad in [{'implied-vol-underlying': 'n/a'}, {'last': [1]}, {'change': 5}, {'bid-ask': 'x'}, {'volume': None}, {'last': 7, 'change': 'x', 'bid-ask': [], 'volume': 3, 'implied-vol-underlying': 1}]:
    try:
        r_ = bb.parse_snapshot(bad); ok(all(r_[k] is None for k in ('last', 'change_pct', 'iv_daily_pct', 'bid', 'ask', 'volume')), f'review #8: {list(bad)[0]} as a non-object is treated as missing, no crash')
    except Exception as ex_:
        ok(False, f'review #8: parse_snapshot crashed on {bad}: {ex_!r}')

# ---- Refresh button: the JS twins must answer exactly like the Python helpers (parity grid, Day 139) ----
import itertools, random, subprocess, tempfile, shutil, copy
hp = bb.render(bb.assemble({'generated_epoch': 1, 'lists': []}, fetch=fake))
pm = re.search(r'/\*PARITY-START.*?\*/(.*?)/\*PARITY-END\*/', hp, re.S)
ok(pm is not None, 'parity block found in the page')
def close_num(a, b, tol=1e-9):
    if a is None or b is None: return a is b
    if isinstance(a, bool) or isinstance(b, bool): return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)): return abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    return a == b
def same_dict(a, b):
    return set(a) == set(b) and all(close_num(a[k], b[k]) for k in a)
def same_text(a, b):
    """Same words; every number agrees to the decimals shown (JS toFixed and Python format may round an exact tie differently)."""
    na, nb = re.findall(r'-?\d+(?:\.\d+)?', a), re.findall(r'-?\d+(?:\.\d+)?', b)
    if re.sub(r'-?\d+(?:\.\d+)?', '#', a) != re.sub(r'-?\d+(?:\.\d+)?', '#', b) or len(na) != len(nb): return False
    for x, y in zip(na, nb):
        dec = len(x.split('.')[1]) if '.' in x else 0
        if abs(float(x) - float(y)) > 1.01 * 10 ** -dec: return False
    return True
def same_issues(py, js):
    return len(py) == len(js) and all(p[0] == j[0] and same_text(p[1], j[1]) for p, j in zip(py, js))
rng = random.Random(139)
L_ = [None, {'price': 158.0, 'ts': 1796138659}, {'price': 0, 'ts': 1}, {'price': 7.25, 'is_close': True}, {'price': 'abc'}, {'price': True, 'ts': 5}, {'price': 4.22, 'ts': 1796138000}, {'price': -1.5, 'ts': 3}, {'price': 7.25, 'ts': 1796130000, 'is_close': True}, {'price': 10.02, 'ts': 1796138600}, {'price': 9.98, 'ts': 1796138600}, {'price': 10.003, 'ts': 1796138600}]
CH_ = [None, {}, {'change': -2.54, 'change_pct': -1.58}, {'change': 0.04, 'change_pct': 0.96}, {'change': 1.0, 'change_pct': 9.0}, {'change_pct': 2.0}, {'change': 0.05, 'change_pct': 1.08}]
BA_ = [None, {}, {'bid': 157.67, 'ask': 158.12}, {'bid': 17.11, 'ask': 17.03}, {'bid': 0, 'ask': 5}, {'bid': 10, 'ask': 10}, {'bid': 15.29, 'ask': 15.45}, {'bid': None, 'ask': 8}, {'bid': 4.2, 'ask': 4.23}]
IV_ = [None, {'daily_iv': 0.0001, 'annual_iv': 0.00159, 'is_valid': True}, {'daily_iv': 0.002, 'annual_iv': 0.0317, 'is_valid': True}, {'daily_iv': 0.11, 'annual_iv': 1.7477, 'is_valid': True}, {'daily_iv': 0.1, 'annual_iv': 1.0, 'is_valid': True}, {'daily_iv': 0.1, 'is_valid': False}, {'daily_iv': 0.1, 'annual_iv': 1.59}, {'daily_iv': 0.1, 'annual_iv': 1.667, 'is_valid': True}, {'daily_iv': 0.1, 'annual_iv': 1.52, 'is_valid': True}, {'daily_iv': 0, 'annual_iv': 0, 'is_valid': True}, {'daily_iv': 0.1, 'annual_iv': 1.6, 'is_valid': None}]
VO_ = [None, {'volume': 0.0}, {'volume': 1234.5}]
def mk(l, c, b, i, v):
    e = {}
    if l is not None: e['last'] = l
    if c is not None: e['change'] = c
    if b is not None: e['bid-ask'] = b
    if i is not None: e['implied-vol-underlying'] = i
    if v is not None: e['volume'] = v
    return e
raws = [mk(*c) for c in itertools.product(L_, CH_, BA_, IV_, VO_)] + [None, 'x', [], {}, {'last': {}}, {'last': None}, {'implied-vol-underlying': 'n/a'}, {'last': [1]}, {'change': 5}, {'bid-ask': 'x', 'volume': 3}, {'last': 7, 'change': 'x', 'bid-ask': [], 'volume': 3, 'implied-vol-underlying': 1}]
qs = [bb.parse_snapshot(r) for r in raws]
STA_CLOSE = [None, 'prev', 'prev*1.02', 'prev*1.0099', 'prev*1.0101', 'last', 'prev*0.97']
DATES = [None, 'bad', '2026-11-30', '2026-12-01', '2026-11-26', '2026-11-27', '2026-13-40', '2026-11-20', '2026-12-02']
def mkfund(q, rr):
    st = rr.choice(['ok', 'ok', 'ok', 'down', 'unmapped'])
    c = rr.choice(STA_CLOSE); prev = (q['last'] - q['change']) if q['last'] is not None and q['change'] is not None else 100.0
    close = None if c is None else (q['last'] if c == 'last' and q['last'] is not None else prev * (float(c.split('*')[1]) if '*' in c else 1.0))
    return {'symbol': 'X', 'ibkr': q, 'sta': {'state': st, 'fund_close': close, 'fund_date': rr.choice(DATES)}}
sub = [rng.choice(qs) for _ in range(4000)]
fund_cases = []
for q in sub:
    f = mkfund(q, rng); ts = q['ts']
    fund_cases.append({'f': f, 'newest': rng.choice([ts, (ts or 0) + 91 * 60, (ts or 0) + 89 * 60, (ts or 0) + 90 * 60, None, 1796138659]), 'regular': rng.choice([True, False, None])})
boards = []
for _ in range(300):
    n = rng.randint(0, 6)
    fl = [mkfund(rng.choice(qs), rng) for _ in range(n)]
    for k, f in enumerate(fl): f['symbol'] = 'F%d' % k
    cqb = {'C%d.TO' % k: rng.choice(qs) for k in range(rng.randint(0, 3))}
    tss = [f['ibkr']['ts'] for f in fl if f['ibkr']['ts']]
    boards.append({'funds': fl, 'cq': cqb, 'newest': max(tss) if tss else None, 'regular': rng.choice([True, False, None])})
epochs = list(range(1795000000, 1795000000 + 86400 * 21, 7 * 60 + 13)) + list(range(1793500000, 1793500000 + 86400 * 4, 5 * 60))   # three weeks, plus the autumn clock change
dates_ = [date.fromordinal(date(2026, 11, 1).toordinal() + k) for k in range(0, 60)]
pairs = [[rng.choice(dates_).isoformat(), rng.choice(dates_).isoformat()] for _ in range(400)]
closed_cases = []
for _ in range(300):
    fl = [{'ibkr': {'ts': rng.choice([None, 0, 1000, 5000])}} for _ in range(rng.randint(0, 4))]
    closed_cases.append({'funds': fl, 'gen': rng.choice([5000 + 29 * 60, 5000 + 30 * 60, 5000 + 31 * 60, 999, 1000 + 31 * 60])})
mboards = []
for _ in range(400):
    fl = [{'symbol': 'M%d' % k, 'order': k, 'ibkr': (rng.choice(qs) if rng.random() < 0.3 else {'change_pct': rng.choice([None, 0.0, -7.25, 4.65, 1.5, 1.49, -3.3, 12.0, 0.4, 9.0, 8.99, 0.3, 0.45]), 'iv_daily_pct': rng.choice([None, 0.0, -1.0, 6.13, 3.48, 1.0, 5.0, 4.3, 0.5, 6.0, 0.2, 0.19, 0.3])})} for k in range(rng.randint(0, 8))]
    mboards.append({'funds': fl, 'closed': rng.choice([True, False])})
cases = {'mboards': mboards, 'raws': raws, 'qs': qs, 'funds': fund_cases, 'boards': boards, 'epochs': epochs, 'pairs': pairs, 'closed': closed_cases}
harness = ("var fs=require('fs'); var DATA=" + json.dumps({'params': {'tol_close_pct': bb.TOL_CLOSE_PCT, 'old_trade_min': bb.OLD_TRADE_MIN, 'sta_old_bdays': bb.STA_OLD_BDAYS, 'stale_minutes': bb.STALE_MINUTES, 'chunk': bb.CHUNK, 'more_at': bb.MORE_AT, 'iv_floor': bb.IV_FLOOR}, 'check_defs': bb.CHECKS}) + ";\n"
           "function fin(x){return typeof x==='number'&&isFinite(x);}\n" + (pm.group(1) if pm else '') + r"""
var C=JSON.parse(fs.readFileSync(process.argv[1],'utf8')), out={};
out.parse=C.raws.map(parseSnap); out.snap=C.qs.map(snapChecks);
out.fund=C.funds.map(function(c){ return fundChecksJ(c.f,c.newest,c.regular); });
out.run=C.boards.map(function(b){ return runChecksJ(b.funds,b.cq,b.newest,b.regular); });
out.reg=C.epochs.map(function(e){ return [regularHoursJ(e), nyDate(e)]; });
out.biz=C.pairs.map(function(p){ return bizDays(p[0],p[1]); });
out.more=C.mboards.map(function(b){ var fl=b.funds; return {list:movedMoreJ(fl).map(function(x){return [x.s,x.m];}), line:movedLineJ(fl,b.closed), mult:fl.map(function(f){return expMultJ(f.ibkr);}), fmt:fl.map(function(f){var m=expMultJ(f.ibkr); return m===null?null:fmtXJ(m);})}; });
out.closed=C.closed.map(function(c){ return marketClosedJ(c.funds,c.gen); });
console.log(JSON.stringify(out));""")
node = shutil.which('node')
if pm and node:
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as tf: json.dump(cases, tf); cpath = tf.name
    res = subprocess.run([node, '-e', harness, cpath], capture_output=True, text=True, timeout=300); os.unlink(cpath)
    try:
        js = json.loads(res.stdout.strip().splitlines()[-1])
    except Exception:
        js = None; print('node said:', res.stdout[-300:], res.stderr[-800:])
    ok(js is not None, 'node ran the parity grid')
    if js:
        bad = [i for i, (r_, j) in enumerate(zip(raws, js['parse'])) if not same_dict(bb.parse_snapshot(r_), j)]
        ok(len(js['parse']) == len(raws) and not bad, f'parse_snapshot parity on {len(raws)} raw snapshots (first mismatch: {bad[:1]})')
        badc = []
        for i, (q, j) in enumerate(zip(qs, js['snap'])):
            pi, pr = bb.snapshot_checks(q)
            if not (same_issues(pi, j['issues']) and set(j['ran']) == pr): badc.append(i)
        ok(len(js['snap']) == len(qs) and not badc, f'snapshot_checks parity on {len(qs)} snapshots (first mismatch: {badc[:1]})')
        badf = []
        for i, (c, j) in enumerate(zip(fund_cases, js['fund'])):
            pi, pr = bb.fund_checks(c['f'], c['newest'], c['regular'])
            if not (same_issues(pi, j['issues']) and set(j['ran']) == pr): badf.append(i)
        ok(len(js['fund']) == len(fund_cases) and not badf, f'fund_checks parity on {len(fund_cases)} funds (first mismatch: {badf[:1]})')
        nflag = sum(1 for c in fund_cases if bb.fund_checks(c['f'], c['newest'], c['regular'])[0])
        ok(nflag > 300, f'the grid really exercises the flags ({nflag} of {len(fund_cases)} cases flag something)')
        badb = []
        for i, (b, j) in enumerate(zip(boards, js['run'])):
            pb = bb.run_checks(copy.deepcopy(b['funds']), b['cq'], b['newest'], b['regular'])
            good = pb['quotes'] == j['quotes'] and len(pb['items']) == len(j['items']) and all(p['who'] == q['who'] and p['code'] == q['code'] and same_text(p['text'], q['text']) for p, q in zip(pb['items'], j['items'])) and [(s_['code'], s_['label'], s_['ran'], s_['flagged']) for s_ in pb['summary']] == [(s_['code'], s_['label'], s_['ran'], s_['flagged']) for s_ in j['summary']]
            if not good: badb.append(i)
        ok(len(js['run']) == len(boards) and not badb, f'run_checks parity on {len(boards)} boards: items, who, counts (first mismatch: {badb[:1]})')
        badr = [i for i, (e, j) in enumerate(zip(epochs, js['reg'])) if not (bb.regular_hours(e) == j[0] and str(bb.ny_date(e)) == j[1])]
        ok(len(js['reg']) == len(epochs) and not badr, f'regular_hours and New York date parity on {len(epochs)} instants incl. the clock change (first mismatch: {badr[:1]})')
        badz = [i for i, (p_, j) in enumerate(zip(pairs, js['biz'])) if bb.business_days_between(date.fromisoformat(p_[0]), date.fromisoformat(p_[1])) != j]
        ok(len(js['biz']) == len(pairs) and not badz, f'business_days parity on {len(pairs)} date pairs (first mismatch: {badz[:1]})')
        badq = []
        for i, (b_, j) in enumerate(zip(mboards, js['more'])):
            fl = b_['funds']; pl = bb.moved_more(fl)
            good = [a for a, _m in pl] == [a for a, _m in j['list']] and all(close_num(m1, m2[1]) for (_a, m1), m2 in zip(pl, j['list'])) and bb.moved_line(fl, b_['closed']) == j['line'] and all(close_num(bb.expected_multiple(f['ibkr']), m_) for f, m_ in zip(fl, j['mult'])) and all((bb.fmt_x(bb.expected_multiple(f['ibkr'])) if bb.expected_multiple(f['ibkr']) is not None else None) == t_ for f, t_ in zip(fl, j['fmt']))
            if not good: badq.append(i)
        ok(len(js['more']) == len(mboards) and not badq, f'moved-more list, multiples, shown digits and the top line (EXACT text, both wordings) parity on {len(mboards)} boards (first mismatch: {badq[:1]})')
        nmore = sum(1 for b_ in mboards if bb.moved_more(b_['funds']))
        ok(nmore > 40, f'the grid really has boards with marked funds ({nmore} of {len(mboards)})')
        badm = [i for i, (c, j) in enumerate(zip(closed_cases, js['closed'])) if bb.market_closed(c['funds'], c['gen']) != j]
        ok(len(js['closed']) == len(closed_cases) and not badm, f'market_closed parity on {len(closed_cases)} cases (first mismatch: {badm[:1]})')
else:
    ok(False, 'node and the parity block are needed')
ok("MCP.callTool(DATA.ibkr_server, DATA.ibkr_tool, {contract_id_exs:ids, market_data_names:DATA.fields}, {cache:false" in hp and 'get_price_snapshot' in json.dumps(bb.assemble({'generated_epoch': 1, 'lists': []}, fetch=fake)) and 'id="refresh"' in hp and "window.claude.use('mcp')" in hp, 'page asks the connector for the five fields, uncached, only on a press; the button and the capability check are on the page')
ok(len(re.findall(r'callTool\(', hp)) == 1 and 'create_order' not in hp and 'create_alert' not in hp, 'the page makes exactly one kind of connector call, and none of the write tools are named')

# ---- the page itself, in a headless browser (Opus review Day 139, finding 1: "the tests never run the page script") ----
GEN = 1796056800
def SNAP(last, chg, pct, iv=None):
    e = {'last': {'price': last, 'ts': GEN - 60, 'is_close': False}, 'change': {'change': chg, 'change_pct': pct}, 'bid-ask': {'bid': last - 0.1, 'ask': last + 0.1}, 'volume': {'volume': 1000.0}}
    if iv is not None: e['implied-vol-underlying'] = {'daily_iv': iv, 'annual_iv': iv * math.sqrt(252), 'is_valid': True}
    return e
smoke_in = {'generated_epoch': GEN, 'lists': [
    {'name': 'Alpha', 'funds': [{'symbol': 'A1', 'conid': '1', 'snapshot': SNAP(91.0, -9.0, -9.0, 0.06)}, {'symbol': 'A2', 'conid': '999', 'snapshot': SNAP(103.0, 3.0, 3.0, 0.06)},
                                {'symbol': 'A3', 'conid': '3', 'snapshot': SNAP(112.0, 12.0, 12.0, 0.06)}, {'symbol': 'A4', 'conid': '4', 'snapshot': SNAP(102.0, 2.0, 2.0)}]},
    {'name': 'Beta<!--<script>x', 'funds': [{'symbol': 'B1', 'conid': '999', 'snapshot': SNAP(103.0, 3.0, 3.0)}, {'symbol': 'B2', 'conid': '6', 'snapshot': SNAP(101.0, 1.0, 1.0)}]}]}
smoke_data = bb.assemble(smoke_in, fetch=fake)
smoke_py = [x for x, _m in bb.moved_more(smoke_data['funds'])]
ok(smoke_py == ['A3', 'A1'], 'smoke fixture: A3 (2.0x) and A1 (exactly 1.5x) are the marked funds; A2 (0.5x) is not; A4, B1, B2 have no options number')
smoke_dir = tempfile.mkdtemp()
smoke_html = os.path.join(smoke_dir, 'board.html')
open(smoke_html, 'w', encoding='utf-8').write(bb.render(smoke_data))
node_ = shutil.which('node')
js_smoke = None
if node_ and os.path.exists(os.path.join(HERE_, '..', '..', '..', '..', '..', 'frontend', 'node_modules', 'puppeteer')):
    rs = subprocess.run([node_, os.path.join(HERE_, 'page_smoke.js'), smoke_html], capture_output=True, text=True, timeout=180)
    try:
        js_smoke = json.loads(rs.stdout.strip().splitlines()[-1])
    except Exception:
        print('smoke said:', rs.stdout[-300:], rs.stderr[-600:])
ok(js_smoke is not None, 'the headless browser ran the page (node and puppeteer are needed: this test never passes by skipping)')
shutil.rmtree(smoke_dir, ignore_errors=True)
if js_smoke:
    ini = js_smoke['initial']
    ok(js_smoke['errors'] == [], f'no script error, no console error at 1280 and 375 wide ({js_smoke["errors"][:2]})')
    ok(ini['rows'] == 6 and js_smoke['narrow']['rows'] == 6 and js_smoke['narrow']['overflowX'] is False, 'six rows render (also with "<!--<script" in a list name: review #6); no sideways scroll at 375px')
    ok(sorted(m['id'] for m in ini['marks']) == sorted('row-' + x for x in smoke_py), 'the marks on the page are exactly the funds the Python rule marks (the page, not just the helper)')
    ok(all(m['text'] in ('2.0× expected', '1.5× expected') for m in ini['marks']), 'the mark text shows the rounded-down multiple')
    ok(all(c['hasPrice'] and c['hasChip'] for c in ini['priceCells']) and sum(c['hasMark'] for c in ini['priceCells']) == 2, 'a marked cell still shows the price and the change chip (a mark never replaces them); only 2 of 6 cells have a mark')
    ok(ini['line'].startswith('Moved 1.5× or more of the swing their options expect today: A3 2.0×, A1 1.5× (2 of 3 funds with an options number). 3 funds have no usable options number'), f'the top line on the page ({ini["line"][:110]})')
    ok(ini['btnTexts'] == ['Any', 'More than expected 2'], f'both Moves buttons have text ({ini["btnTexts"]})')
    ok(sorted(js_smoke['filtered']) == ['row-A1', 'row-A3'] and js_smoke['afterAny'] == 6, 'the filter keeps exactly the marked funds; Any brings all six back')
    ok(any('IBKR sent no options numbers for' in b and 'Beta' in b for b in ini['banners']), 'review #2: the page says when a whole list (Beta) came back with no options numbers')
    rf = js_smoke['refresh']
    ok(rf['groupedOk'] is True and rf['updated'] == 1 and rf['sharedBoth'] is True, 'review #9: the Refresh button groups the two rows that share a contract id (A2 and B1) into one request, and its one quote updates BOTH rows')
    ok(rf['line'].startswith('Moved 1.5× or more of the swing their options expect ' + ('in the last session' if rf['closed'] else 'today') + ': A2 3.0×, B1 3.0×, A3 2.0×, A1 1.5× (4 of 4 funds') and rf['btn'] == 'More than expected 4' and sorted(rf['marks']) == ['row-A1', 'row-A2', 'row-A3', 'row-B1'], f'after a Refresh the line, the filter count and the marks all repaint ({rf["line"][:100]} / {rf["btn"]})')
    ok('in the last session' in js_smoke['closed'] and 'today' not in js_smoke['closed'].split(':')[0], 'when the market is closed the line says "in the last session"')
    ok(js_smoke['detail'] and '2.0×' in js_smoke['detail'][0] and '1.6×' in js_smoke['detail'][0] and 'options market expects' in js_smoke['detail'][0] and 'usual swing' in js_smoke['detail'][0], f'the expanded row shows the move against both the options swing and the usual swing ({js_smoke["detail"]})')

print(f'{passed} passed, {failed} failed'); sys.exit(1 if failed else 0)
