#!/usr/bin/env python3
"""Leveraged Board generator (Day 137). Plan: docs/claude/design/LEVERAGED_BOARD_SKILL_PLAN_DAY137.md. Skill: .claude/commands/leveraged-board.md.

Usage: python3 build_board.py IN.json OUT.html [--sta http://localhost:5001]
IN.json is written by the skill from the IBKR connector:
  {"generated_epoch": 1795816800,
   "lists": [{"name": "AI_Leveraged", "funds": [{"symbol": "QPUX", "conid": "866508540", "snapshot": {<raw get_price_snapshot entry>}}]}]}
For every fund it asks the running STA backend for /api/leveraged/<sta ticker> (the Leveraged Fund Check facts), merges the two and writes ONE
self-contained HTML page (inline data, no external requests except Google Fonts). Facts only: counts, positions on each fund's own history,
plain arithmetic. No verdict words. A missing number is a dash with a reason, never 0. Stdlib only; pure helpers are unit-tested (test_build_board.py)."""
import json, math, os, sys, time, urllib.request

# IBKR symbol -> STA ticker (everything else is the same symbol). See memory: reference_user_tickers_in_sta.
STA_SYMBOL = {'GDXU': 'GDXU.TO', 'SOXL': 'SOXL.NE'}
RULES_LINE = 3            # display line for the top sentence only ("3 or more of your 4 rules"); stated on the page, not a signal
CA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ca_matches.json')   # Canadian look-alikes, hand-kept facts (not STA)
STALE_MINUTES = 30        # newest IBKR trade older than this at generation time -> "market closed" banner
IBKR_SERVER = 'Interactive Brokers (IBKR)'     # the connector's display name, used by the page's live Refresh button (set from the publish result)
IBKR_TOOL = 'get_price_snapshot'
MARKET_FIELDS = ['last', 'bid_ask', 'volume', 'change', 'implied_vol_underlying']
CHUNK = 20                # contracts per snapshot call (the connector allows 100 data points: 20 x 5)


def sta_ticker(symbol):
    return STA_SYMBOL.get((symbol or '').upper(), (symbol or '').upper())


def num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def spread_pct(bid, ask):
    """(ask - bid) / mid * 100, or None when a side is missing/non-positive or the book is crossed."""
    b, a = num(bid), num(ask)
    if b is None or a is None or b <= 0 or a <= 0 or a < b:
        return None
    return (a - b) / ((a + b) / 2.0) * 100.0


def parse_snapshot(entry):
    """Raw IBKR get_price_snapshot entry (hyphenated keys, any field may be missing or {}) -> flat facts. Null never becomes 0."""
    e = entry if isinstance(entry, dict) else {}
    dct = lambda x: x if isinstance(x, dict) else {}          # a field that is not an object (a string, a list, a number) counts as missing, in the page twin too
    last, chg, ba, iv, vol = dct(e.get('last')), dct(e.get('change')), dct(e.get('bid-ask')), dct(e.get('implied-vol-underlying')), dct(e.get('volume'))
    lp, bb_, aa_ = num(last.get('price')), num(ba.get('bid')), num(ba.get('ask'))
    outside = bool(lp is not None and bb_ is not None and aa_ is not None and 0 < bb_ <= aa_ and not last.get('is_close') and max(bb_ - lp, lp - aa_) > (aa_ - bb_) + 0.005)
    d_iv = num(iv.get('daily_iv')) if iv.get('is_valid', True) else None
    a_iv = num(iv.get('annual_iv')) if iv.get('is_valid', True) else None
    return {
        'last': num(last.get('price')), 'ts': num(last.get('ts')), 'is_close': bool(last.get('is_close')), 'last_outside': outside,
        'change_pct': num(chg.get('change_pct')), 'change': num(chg.get('change')),
        'bid': num(ba.get('bid')), 'ask': num(ba.get('ask')), 'spread_pct': spread_pct(ba.get('bid'), ba.get('ask')),
        'volume': num(vol.get('volume')),
        'iv_daily_pct': None if d_iv is None else d_iv * 100.0, 'iv_annual_pct': None if a_iv is None else a_iv * 100.0,
    }


def rules_met(checklist):
    """(met, unknown, total) from STA's checklist [{'met': True|False|None}], or None when there is no checklist."""
    if not isinstance(checklist, list) or not checklist:
        return None
    return (sum(1 for r in checklist if r.get('met') is True), sum(1 for r in checklist if r.get('met') is None), len(checklist))


def sta_view(payload):
    """The few STA facts the board shows, from a /api/leveraged payload (or an {error}/None)."""
    if not isinstance(payload, dict):
        return {'state': 'down'}
    if payload.get('error'):
        return {'state': 'error', 'error': str(payload['error'])[:80]}
    if payload.get('applicable') is not True:
        return {'state': 'unmapped'}
    und, fund = payload.get('underlying') or {}, payload.get('fund') or {}
    rm = rules_met(und.get('checklist'))
    own = not und.get('symbol')                       # no underlying matched (QPUX, SPCL): the fund's own swing is the only swing
    rank = (fund if own else und).get('vol_rank') or {}
    swing = num(fund.get('vol')) if own else num(und.get('vol'))
    rec = next((r for r in (payload.get('recovery') or []) if num(r.get('level')) is not None and num(r.get('gain_pct')) is not None), None)
    dg = payload.get('drag') or {}
    return {
        'state': 'ok', 'multiple': num(payload.get('multiple')), 'underlying': und.get('symbol'), 'own': own,
        'und_error': und.get('error'), 'fund_error': fund.get('error'),
        'rules_met': None if rm is None else rm[0], 'rules_unknown': None if rm is None else rm[1], 'rules_total': None if rm is None else rm[2],
        'checklist': [{'label': r.get('label'), 'met': r.get('met')} for r in (und.get('checklist') or [])],
        'swing': swing, 'fund_swing': num(fund.get('vol')), 'fund_usual': num((fund.get('vol_rank') or {}).get('median_pct')),
        'rank_pct': num(rank.get('rank_pct')), 'rank_max': rank.get('is_max') is True, 'usual': num(rank.get('median_pct')),
        'span_days': num(rank.get('span_days')),
        'fund_close': num(fund.get('close')), 'fund_date': fund.get('newest_date') if isinstance(fund.get('newest_date'), str) else None,
        'drag_pct': num(dg.get('percent')), 'hold': 15 if num(payload.get('hold_sessions')) is None else num(payload.get('hold_sessions')),
        'range_pct': num(fund.get('median_range_pct')),
        'recovery': None if rec is None else {'level': num(rec['level']), 'window': rec.get('window'), 'gain_pct': num(rec['gain_pct']),
                                              'smooth': num(rec.get('smooth_underlying_pct')), 'drag': num(rec.get('with_drag_underlying_pct'))},
        'notes': payload.get('notes') or [],
    }


def summary_line(funds, line=RULES_LINE):
    """The one sentence at the top: how many funds meet `line` or more of the user's four trend rules (counts only funds that have rule data)."""
    have = [f for f in funds if f.get('sta', {}).get('rules_met') is not None]
    hit = [f['symbol'] for f in have if f['sta']['rules_met'] >= line]
    if not have:
        return 'No trend data is available right now (is the STA backend running?).'
    if not hit:
        return f'0 of {len(have)} funds meet {line} or more of your 4 trend rules.'
    verb = 'meets' if len(hit) == 1 else 'meet'
    return f'{len(hit)} of {len(have)} funds {verb} {line} or more of your 4 trend rules: {", ".join(hit)}.'


MORE_AT = 1.5             # a fund is marked when today's move is at least this many times the daily swing its own options imply (1.0x = one normal day; with bell-shaped moves 1.5x or more is about 13% of days). User chose 1.5, Day 139
IV_FLOOR = 0.2            # an options-implied daily swing below this many percent is not believable for a leveraged fund: it is flagged by a data check and never turned into a multiple


def x10(m):
    """The multiple in tenths, rounded DOWN. One definition for the mark AND the number shown, so a fund is marked exactly when its shown multiple is MORE_AT or more (the page has the same function, parity-tested)."""
    return math.floor(m * 10)


def fmt_x(m):
    return f'{x10(m) / 10:.1f}'


def is_more(m):
    return m is not None and x10(m) >= round(MORE_AT * 10)


def expected_multiple(q):
    """Today's move as a multiple of the daily swing the fund's own options imply. None unless there is a day change AND an options number of at least IV_FLOOR percent."""
    c, d = (q or {}).get('change_pct'), (q or {}).get('iv_daily_pct')
    if c is None or d is None or d < IV_FLOOR:
        return None
    return abs(c) / d


def moved_more(funds):
    """[(symbol, multiple)] for funds that are marked, biggest first (ties: watchlist order). Reference copy of the page's movedMoreJ (the page runs the JS one, including after Refresh); test_build_board.py compares them on a grid."""
    out = []
    for f in funds:
        m = expected_multiple(f.get('ibkr'))
        if is_more(m):
            out.append((m, f.get('order', 0), f['symbol']))
    out.sort(key=lambda t: (-t[0], t[1]))
    return [(s, m) for m, _o, s in out]


def moved_line(funds, closed=False):
    """The sentence under the top lines (reference copy of movedLineJ): which funds moved MORE_AT times or more of the swing their options expect. Counts only funds with a day change and a usable options number."""
    have = [f for f in funds if expected_multiple(f.get('ibkr')) is not None]
    none = len(funds) - len(have)
    fw = lambda k: 'fund' if k == 1 else 'funds'
    period = 'in the last session' if closed else 'today'
    at = f'{MORE_AT:g}'
    if not have:
        return 'No fund has both a day move and an options number right now, so there is nothing to compare with what options expect.'
    more = moved_more(funds)
    tail = f' {none} {fw(none)} {"has" if none == 1 else "have"} no usable options number or no day move, so {"it is" if none == 1 else "they are"} not part of this line.' if none else ''
    if not more:
        return f'No fund moved {at}× or more of the swing its options expect {period} ({len(have)} {fw(len(have))} with an options number checked).' + tail
    return f'Moved {at}× or more of the swing their options expect {period}: {", ".join(f"{s} {fmt_x(m)}×" for s, m in more)} ({len(more)} of {len(have)} {fw(len(have))} with an options number).' + tail


def all_four(funds):
    """Symbols whose underlying meets EVERY one of the trend rules (met == total, nothing unknown). The one place this rule lives: the page reads it from DATA.all_four."""
    out = []
    for f in funds:
        s = f.get('sta') or {}
        if s.get('rules_met') is not None and (s.get('rules_total') or 0) > 0 and not s.get('rules_unknown') and s['rules_met'] == s['rules_total']:
            out.append(f['symbol'])
    return out


TOL_CLOSE_PCT = 1.0          # STA close vs IBKR previous close: more than this many percent apart is flagged
OLD_TRADE_MIN = 90           # during regular hours: a last trade this many minutes older than the newest trade on the board is flagged
STA_OLD_BDAYS = 3            # STA's newest daily bar this many business days behind the quote's trade date is flagged
CHECKS = [('price', 'price is above zero'), ('change', 'day change agrees with the price change'), ('book', 'bid is not above ask'),
          ('iv', 'daily and yearly implied swing agree'), ('iv_small', 'implied daily swing is not implausibly small'), ('sta_close', "STA's last close agrees with IBKR's previous close"),
          ('sta_age', "STA's newest daily bar is not far behind the quote"), ('trade_age', 'last trade is not far older than the rest of the board')]


def ny_date(epoch):
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        return datetime.fromtimestamp(epoch, ZoneInfo('America/New_York')).date()
    except Exception:
        return None


def business_days_between(d1, d2):
    """Weekdays from d1 (exclusive) up to d2 (inclusive); 0 when d2 is not after d1. Holidays are not known here."""
    from datetime import timedelta
    n, d = 0, d1
    while d < d2:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def snapshot_checks(q):
    """Checks that need only one parsed IBKR snapshot. Returns (issues [(code, text)], ran {codes that had the data to run})."""
    issues, ran = [], set()
    last, chg, pct = q.get('last'), q.get('change'), q.get('change_pct')
    if last is not None:
        ran.add('price')
        if last <= 0:
            issues.append(('price', f'the price is {last:g}, not above zero'))
    if last is not None and chg is not None and pct is not None and last - chg > 0:
        ran.add('change')
        prev = last - chg
        calc = chg / prev * 100.0
        if abs(calc - pct) > 0.03 + 1.0 / prev:      # IBKR rounds the change to a cent, so a cheap fund gets a wider allowance
            issues.append(('change', f'day change {pct:+.2f}% does not match the price change ({chg:+.2f} on {prev:.2f} is {calc:+.2f}%)'))
    b, a = q.get('bid'), q.get('ask')
    if b is not None and a is not None and b > 0 and a > 0:
        ran.add('book')
        if a < b:
            issues.append(('book', f'bid {b:.2f} is above ask {a:.2f}'))
    d, y = q.get('iv_daily_pct'), q.get('iv_annual_pct')
    if d is not None and y is not None and d > 0:
        ran.add('iv')
        exp = d * math.sqrt(252)
        if abs(y / exp - 1) > 0.02:
            issues.append(('iv', f'implied swing {d:.1f}% a day and {y:.0f}% a year do not agree (a day of {d:.1f}% is about {exp:.0f}% a year)'))
    if d is not None and d > 0:
        ran.add('iv_small')
        if d < IV_FLOOR:
            issues.append(('iv_small', f'implied swing of {d:.3g}% a day is too small to be believable, so it is not used'))
    return issues, ran


def fund_checks(f, newest_ts, regular):
    """Snapshot checks plus the ones that compare IBKR with STA or with the rest of the board."""
    q, s = f['ibkr'], f['sta']
    issues, ran = snapshot_checks(q)
    last, chg, ts = q.get('last'), q.get('change'), q.get('ts')
    tdate = ny_date(ts) if ts else None
    if s.get('state') == 'ok' and s.get('fund_close') is not None and last is not None and last > 0 and chg is not None and last - chg > 0:
        ran.add('sta_close')
        prev, c = last - chg, s['fund_close']
        off_prev = abs(c / prev - 1) * 100
        same_day = tdate is not None and s.get('fund_date') == tdate.isoformat()
        off_last = abs(c / last - 1) * 100
        if off_prev > TOL_CLOSE_PCT and not (same_day and off_last <= TOL_CLOSE_PCT):
            issues.append(('sta_close', f"STA's last close {c:.2f} ({s.get('fund_date') or 'date unknown'}) is {off_prev:.1f}% away from IBKR's previous close {prev:.2f}"))
    if s.get('state') == 'ok' and s.get('fund_date') and tdate is not None:
        try:
            from datetime import date
            sd = date.fromisoformat(s['fund_date'])
        except ValueError:
            sd = None
        if sd is not None:
            ran.add('sta_age')
            gap = business_days_between(sd, tdate)
            if gap >= STA_OLD_BDAYS:
                issues.append(('sta_age', f"STA's newest daily bar is {s['fund_date']}, {gap} business days before this quote's trade date {tdate.isoformat()}"))
    if regular is True and ts and newest_ts and not q.get('is_close'):
        ran.add('trade_age')
        lag = (newest_ts - ts) / 60.0
        if lag > OLD_TRADE_MIN:
            issues.append(('trade_age', f'the last trade was {lag / 60:.1f} hours before the newest trade on this board, so the price may be old'))
    return issues, ran


def run_checks(funds, cq, newest_ts, regular):
    """Attach f['issues'] to every fund and return the board-level summary (what ran, how often, and every flagged item)."""
    ran_n = {c: 0 for c, _ in CHECKS}
    flag_n = {c: 0 for c, _ in CHECKS}
    items = []
    for f in funds:
        iss, ran = fund_checks(f, newest_ts, regular)
        f['issues'] = [{'code': c, 'text': t} for c, t in iss]
        for c in ran:
            ran_n[c] += 1
        for c, t in iss:
            flag_n[c] += 1
            items.append({'who': f['symbol'], 'code': c, 'text': t})
    for tk, q in cq.items():
        iss, ran = snapshot_checks(q)
        for c in ran:
            ran_n[c] += 1
        for c, t in iss:
            flag_n[c] += 1
            items.append({'who': tk + ' (Canada)', 'code': c, 'text': t})
    return {'quotes': len(funds) + len(cq), 'items': items, 'summary': [{'code': c, 'label': l, 'ran': ran_n[c], 'flagged': flag_n[c]} for c, l in CHECKS]}


def regular_hours(epoch):
    """True during US regular hours (Mon-Fri 9:30-16:00 New York), False outside them, None if the clock cannot be read. Holidays are not known here."""
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        d = datetime.fromtimestamp(epoch, ZoneInfo('America/New_York'))
    except Exception:
        return None
    return d.weekday() < 5 and (9, 30) <= (d.hour, d.minute) < (16, 0)


def market_closed(funds, generated_epoch, minutes=STALE_MINUTES):
    """True when the newest IBKR trade time is more than `minutes` before generation (quotes are from the last session)."""
    ts = [f['ibkr']['ts'] for f in funds if f.get('ibkr', {}).get('ts')]
    return bool(ts) and (generated_epoch - max(ts)) > minutes * 60


def load_ca(path=CA_FILE):
    """{US symbol: {ticker, name, multiple, kind, kind_text, note}} from ca_matches.json, plus the check date. A missing or broken file gives
    ({}, None) and the page says 'none found': never a crash, never an invented match."""
    try:
        with open(path, encoding='utf-8') as fh:
            raw = json.load(fh)
        kinds = raw.get('kinds') or {}
        out = {}
        for sym, m in (raw.get('matches') or {}).items():
            if isinstance(m, dict) and m.get('ticker') and m.get('kind') in kinds:
                out[sym.upper()] = {'ticker': str(m['ticker']), 'name': str(m.get('name') or ''), 'multiple': num(m.get('multiple')),
                                    'kind': m['kind'], 'kind_text': kinds[m['kind']], 'note': str(m.get('note') or '')}
        return out, raw.get('checked')
    except (OSError, ValueError, AttributeError) as e:
        print('ca_matches.json not used: ' + type(e).__name__, file=sys.stderr)
        return {}, None


def fetch_sta(ticker, base):
    try:
        with urllib.request.urlopen(f'{base}/api/leveraged/{ticker}', timeout=120) as r:
            return json.loads(r.read().decode('utf-8'))
    except Exception as e:           # class name only: never a message or URL
        return {'error': type(e).__name__}


def assemble(inp, base='http://localhost:5001', fetch=fetch_sta, ca=None):
    ca_map, ca_checked = load_ca() if ca is None else ca
    cq, ca_conids = {}, {}                    # Canadian look-alike quotes by ticker, from the skill's 'canada' list (not fund rows); conids for the page's Refresh button
    for c in inp.get('canada') or []:
        if isinstance(c, dict) and c.get('ticker'):
            cq[str(c['ticker']).upper()] = parse_snapshot(c.get('snapshot'))
            if c.get('conid'):
                ca_conids[str(c['ticker']).upper()] = str(c['conid'])
    gen = num(inp.get('generated_epoch'))
    if gen is None:
        gen = time.time()
    funds, order = [], 0
    for lst in inp.get('lists') or []:
        for f in lst.get('funds') or []:
            sym = (f.get('symbol') or '').upper()
            if not sym:
                continue
            ticker = sta_ticker(sym)
            payload = fetch(ticker, base)
            funds.append({'order': order, 'list': lst.get('name') or '', 'symbol': sym, 'sta_ticker': ticker, 'conid': str(f.get('conid') or ''),
                          'ibkr': parse_snapshot(f.get('snapshot')), 'sta': sta_view(payload), 'ca': None if ca_map.get(sym) is None else dict(ca_map[sym], quote=cq.get(ca_map[sym]['ticker'].upper()))})
            order += 1
    sta_down = bool(funds) and all(f['sta']['state'] in ('down', 'error') for f in funds)
    tss = [f['ibkr']['ts'] for f in funds if f['ibkr']['ts']]
    checks = run_checks(funds, cq, max(tss) if tss else None, regular_hours(gen))
    return {'generated_epoch': gen, 'newest_ts': max(tss) if tss else None, 'regular_hours': regular_hours(gen), 'funds': funds, 'summary': summary_line(funds), 'all_four': all_four(funds), 'checks': checks, 'cq': cq, 'ca_conids': ca_conids,
            'params': {'tol_close_pct': TOL_CLOSE_PCT, 'old_trade_min': OLD_TRADE_MIN, 'sta_old_bdays': STA_OLD_BDAYS, 'stale_minutes': STALE_MINUTES, 'chunk': CHUNK, 'more_at': MORE_AT, 'iv_floor': IV_FLOOR},
            'check_defs': CHECKS, 'ibkr_server': IBKR_SERVER, 'ibkr_tool': IBKR_TOOL, 'fields': MARKET_FIELDS, 'market_closed': market_closed(funds, gen),
            'sta_down': sta_down, 'rules_line': RULES_LINE, 'ca_checked': ca_checked, 'lists': [l.get('name') for l in inp.get('lists') or []]}


def render(data):
    blob = json.dumps(data, allow_nan=False).replace('<', '\\u003c')
    return TEMPLATE.replace('__DATA__', blob)


TEMPLATE = r'''<title>Leveraged Board</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap">
<style>
/* Layout concept: one sentence, one picture (rules met against swing rank), then one compact row per fund. Dark-first, light under prefers-color-scheme. */
:root{
  --bg:#0E141B; --surface:#17202A; --surface2:#1E2A36; --line:#2A3846; --ink:#E7EDF3; --muted:#8FA0B0; --faint:#5F7183;
  --accent:#5BA8FF; --accent-soft:#17324F; --mark:#F2C14E; --warn:#E3B358; --warn-soft:#352914;
  --up:#34D399; --up-soft:#0F3A2C; --down:#FB7185; --down-soft:#43202A;
  --l0:#A78BFA; --l1:#38BDF8; --l2:#F472B6; --l3:#FBBF24;
  --sans:"Inter",ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif; --mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,monospace;
  color-scheme:dark;
}
@media (prefers-color-scheme: light){:root:not([data-theme="dark"]){
  --bg:#EEF2F6; --surface:#FFFFFF; --surface2:#F3F6F9; --line:#D5DDE5; --ink:#15202B; --muted:#52657A; --faint:#7C8D9E;
  --accent:#1C6FD1; --accent-soft:#DCEAFB; --mark:#B9810A; --warn:#946209; --warn-soft:#F6EBD2; color-scheme:light;
  --up:#0E8F63; --up-soft:#D8F3E7; --down:#D12F4B; --down-soft:#FBDDE3; --l0:#7C4DDB; --l1:#0A82C2; --l2:#C8307F; --l3:#A8730C}}
:root[data-theme="light"]{
  --bg:#EEF2F6; --surface:#FFFFFF; --surface2:#F3F6F9; --line:#D5DDE5; --ink:#15202B; --muted:#52657A; --faint:#7C8D9E;
  --accent:#1C6FD1; --accent-soft:#DCEAFB; --mark:#B9810A; --warn:#946209; --warn-soft:#F6EBD2; color-scheme:light;
  --up:#0E8F63; --up-soft:#D8F3E7; --down:#D12F4B; --down-soft:#FBDDE3; --l0:#7C4DDB; --l1:#0A82C2; --l2:#C8307F; --l3:#A8730C}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:15px;line-height:1.5;
  padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px));padding-block:26px 64px}
.wrap{max-width:1080px;margin:0 auto;display:flex;flex-direction:column;gap:22px}
h1,h2{margin:0;text-wrap:balance} h1{font-size:1.5rem;font-weight:700;letter-spacing:-.01em} h2{font-size:1rem;font-weight:600}
p{margin:0}
.eyebrow{font-family:var(--mono);font-size:.72rem;letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.muted{color:var(--muted)}
.top{display:flex;flex-direction:column;gap:8px}
.sentence{font-size:1.25rem;font-weight:600;max-width:56ch}
.asof{color:var(--muted);font-size:.86rem}
.hero{background:linear-gradient(135deg,var(--accent-soft),transparent 75%);border:1px solid var(--line);border-radius:16px;padding:20px 22px;gap:12px}
.tiles{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:10px}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:10px 14px;display:flex;flex-direction:column;border-top:3px solid var(--faint)}
.tile b{font-family:var(--mono);font-size:1.6rem;line-height:1.15}
.tile span{font-size:.76rem;color:var(--muted)}
.tile.up{border-top-color:var(--up)} .tile.up b{color:var(--up)} .tile.down{border-top-color:var(--down)} .tile.down b{color:var(--down)} .tile.rules{border-top-color:var(--accent)} .tile.rules b{color:var(--accent)} .tile.move{border-top-color:var(--mark)}
.chip{display:inline-block;font-family:var(--mono);font-weight:700;font-size:.9rem;border-radius:999px;padding:2px 10px;margin-left:8px;vertical-align:1px;background:var(--surface2);color:var(--muted)}
.chip.up{background:var(--up-soft);color:var(--up)} .chip.down{background:var(--down-soft);color:var(--down)}
.row{border-left:5px solid var(--line)} .row.up{border-left-color:var(--up)} .row.down{border-left-color:var(--down)}
.mult{font-family:var(--mono);font-weight:700;font-size:.74rem;background:var(--accent-soft);color:var(--accent);border-radius:6px;padding:1px 6px;margin-left:6px;vertical-align:2px}
.tag{display:inline-block;font-size:.68rem;font-weight:600;border-radius:999px;padding:1px 8px;margin:3px 0 2px;color:var(--c);border:1px solid var(--c)}
.btn.ldot::before{content:'';display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--c);margin-right:7px}
.gapbar{display:block;height:5px;border-radius:3px;background:var(--surface2);margin:4px 0 2px;overflow:hidden}
.gapbar i{display:block;height:100%;background:var(--mark);border-radius:3px}
svg .dot.up{fill:var(--up)} svg .dot.down{fill:var(--down)}
svg text.dl{fill:var(--bg);font-family:var(--mono);font-size:7.5px;font-weight:700;pointer-events:none}
.banner{background:var(--warn-soft);color:var(--warn);border-radius:8px;padding:8px 12px;font-size:.86rem}
.panel{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:16px}
.panel h2{margin-bottom:2px}
.hint{font-size:.8rem;color:var(--muted);margin-bottom:8px}
svg text{font-family:var(--sans);fill:var(--muted);font-size:11px}
svg .dot{fill:var(--faint);fill-opacity:.95;stroke:var(--surface);stroke-width:1.2;cursor:pointer}
svg .dot.sel{fill:var(--mark);fill-opacity:1;stroke:var(--ink);stroke-width:1.6}
svg .lab{fill:var(--ink);font-size:11px;font-weight:600}
.ctl{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center}
.ctl .grp{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.ctl .lbl{font-size:.74rem;color:var(--muted);font-family:var(--mono);text-transform:uppercase;letter-spacing:.06em}
.btn{font:inherit;font-size:.82rem;font-weight:600;cursor:pointer;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--ink);padding:4px 12px}
.btn[aria-pressed="true"]{border-color:var(--accent);background:var(--accent-soft);color:var(--accent)}
.btn:focus-visible,.row .hd:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.rows{display:flex;flex-direction:column;gap:8px}
.colhead,.row .hd{display:grid;grid-template-columns:1.25fr .9fr .95fr 1.35fr .7fr 1.1fr 1.15fr;gap:12px;align-items:center}
.colhead{padding:0 14px;font-size:.7rem;font-family:var(--mono);text-transform:uppercase;letter-spacing:.05em;color:var(--faint)}
.row{background:var(--surface);border:1px solid var(--line);border-radius:10px}
.row.sel{border-color:var(--mark)}
.row .hd{width:100%;text-align:left;background:none;border:none;color:inherit;font:inherit;padding:12px 14px;cursor:pointer}
.sym{font-weight:700;font-size:1rem} .sub{font-size:.74rem;color:var(--muted)}
.mono{font-family:var(--mono);font-variant-numeric:tabular-nums}
.big{font-family:var(--mono);font-weight:600;font-size:1.05rem}
.cell small{display:block;font-size:.72rem;color:var(--muted);font-weight:400;font-family:var(--sans)}
.sq{display:inline-flex;gap:3px;margin-left:6px;vertical-align:middle}
.sq i{width:12px;height:12px;border-radius:3px;border:1.5px solid var(--faint);display:inline-block}
.sq i.y{background:var(--accent);border-color:var(--accent)} .sq i.u{border-style:dotted}
.ruler{position:relative;height:18px;margin-top:3px}
.ruler .t{position:absolute;left:0;right:0;top:5px;height:8px;border-radius:4px;background:linear-gradient(90deg,#38BDF8,#FBBF24 55%,#FB7185)}
.ruler .f{display:none}
.ruler .u{position:absolute;top:2px;width:2px;height:14px;background:var(--ink);opacity:.55;left:50%}
.ruler .p{position:absolute;top:2px;width:14px;height:14px;border-radius:50%;background:var(--ink);border:3px solid var(--bg);box-shadow:0 0 0 1.5px var(--ink);transform:translateX(-7px)}
.det{padding:0 14px 14px;display:flex;flex-direction:column;gap:8px;font-size:.88rem}
.det[hidden]{display:none}
.det ul{margin:0;padding:0;list-style:none;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px 20px}
.det li{display:flex;gap:7px;align-items:center;color:var(--muted)} .det li.y{color:var(--ink)}
.det .g{width:15px;height:15px;border-radius:50%;display:inline-grid;place-items:center;font-size:.66rem;font-weight:700;flex:none}
.det li.y .g{background:var(--accent);color:var(--bg)} .det li.n .g{border:1.5px solid var(--faint);color:var(--faint)} .det li.u .g{border:1.5px dotted var(--faint);color:var(--faint)}
.foot{font-size:.78rem;color:var(--faint);display:flex;flex-direction:column;gap:4px}
.dash{color:var(--faint)}
/* all four rules met: gold marks (pill, row tint, tile, plot column) */
.a4pill{display:inline-block;margin-left:6px;font-family:var(--mono);font-weight:700;font-size:.66rem;letter-spacing:.05em;border-radius:6px;padding:1px 6px;background:var(--mark);color:#0E141B;vertical-align:2px}
.row.all4{background:linear-gradient(90deg,var(--accent-soft),var(--surface) 55%);border-color:var(--mark)}
.tile.all4{border-top-color:var(--mark)} .tile.all4 b{color:var(--mark)}
.s4{font-size:1rem;font-weight:600;color:var(--warn)}
.sM{font-size:1rem;font-weight:600;color:var(--mark);max-width:80ch}
.sM{overflow-wrap:anywhere}
@media (prefers-color-scheme: light){:root:not([data-theme="dark"]) .sM{color:#7A5200}}
:root[data-theme="light"] .sM{color:#7A5200}
.more{display:inline-block;margin-left:6px;font-family:var(--mono);font-weight:700;font-size:.72rem;border-radius:6px;padding:1px 7px;background:var(--mark);color:#0E141B;vertical-align:2px}
svg .dot.a4{stroke:var(--mark);stroke-width:3.2}
/* tabs */
.tabs{display:flex;gap:8px;flex-wrap:wrap}
.tab{font:inherit;font-weight:600;font-size:.95rem;cursor:pointer;border-radius:999px;border:1px solid var(--line);background:var(--surface);color:var(--muted);padding:8px 18px}
.tab[aria-selected="true"]{border-color:var(--accent);background:var(--accent-soft);color:var(--accent)}
.tab:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.tabpane{display:flex;flex-direction:column;gap:22px} .tabpane[hidden]{display:none}
/* what-if calculator */
.cgrid{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:12px 16px;align-items:end;margin-top:6px}
.cg3{grid-template-columns:repeat(3,minmax(0,1fr))}
.fld{display:flex;flex-direction:column;gap:4px;font-size:.72rem;color:var(--muted);font-family:var(--mono);text-transform:uppercase;letter-spacing:.06em}
.fld select,.fld input,.mv{font:inherit;font-family:var(--sans);font-size:1rem;text-transform:none;letter-spacing:0;color:var(--ink);background:var(--surface2);border:1px solid var(--line);border-radius:8px;padding:8px 10px;min-height:42px;width:100%}
.mv{width:96px;min-height:36px;padding:4px 8px;font-size:.9rem}
.cout{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:12px 0}
.cbox{background:var(--surface2);border-radius:12px;padding:12px 14px;border-top:3px solid var(--faint)}
.cbox b{display:block;font-family:var(--mono);font-size:1.5rem;line-height:1.2}
.cbox span{font-size:.78rem;color:var(--muted)}
.cbox.up{border-top-color:var(--up)} .cbox.up b{color:var(--up)} .cbox.down{border-top-color:var(--down)} .cbox.down b{color:var(--down)}
.sl{position:relative;height:84px;margin:14px 0 4px}
.sl .track{position:absolute;left:11px;right:11px;top:14px;height:12px;border-radius:6px;background:linear-gradient(90deg,var(--down-soft),var(--surface2) 50%,var(--up-soft));border:1px solid var(--line)}
.sl .zero{position:absolute;left:50%;top:8px;height:24px;border-left:2px solid var(--faint)}
.sl .fill{position:absolute;top:14px;height:12px;border-radius:6px}
.sl .fill.up{background:var(--up)} .sl .fill.down{background:var(--down)}
.sl .mk{position:absolute;top:8px;height:24px;border-left:2px dashed var(--mark)} .sl .mk.o{border-left-color:var(--accent)} .sl .mk.s{border-left:2px solid var(--down)}
.sl .lgs{position:absolute;left:0;right:0;top:46px;display:flex;flex-wrap:wrap;gap:2px 16px;font-size:.74rem;font-family:var(--mono)} .sl .lg{color:var(--warn)} .sl .lg.o{color:var(--accent)} .sl .lg.s{color:var(--down)}
.sl input[type=range]{position:absolute;left:0;top:0;width:100%;height:40px;margin:0;background:transparent;-webkit-appearance:none;appearance:none;cursor:pointer}
.sl input[type=range]::-webkit-slider-runnable-track{height:40px;background:transparent}
.sl input[type=range]::-moz-range-track{height:40px;background:transparent}
.sl input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;width:14px;height:14px;border-radius:50%;background:var(--ink);border:4px solid var(--bg);box-shadow:0 0 0 2px var(--ink);margin-top:9px}
.sl input[type=range]::-moz-range-thumb{width:14px;height:14px;border-radius:50%;background:var(--ink);border:4px solid var(--bg);box-shadow:0 0 0 2px var(--ink)}
.sl input[type=range]:focus-visible{outline:2px solid var(--accent);outline-offset:4px;border-radius:8px}
.nudge{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 12px}
.lrow{display:grid;grid-template-columns:64px minmax(0,1fr) 108px 96px;gap:10px;align-items:center;width:100%;font:inherit;color:inherit;text-align:left;background:none;border:none;border-bottom:1px solid var(--line);padding:7px 4px;cursor:pointer}
.lrow:focus-visible{outline:2px solid var(--accent);outline-offset:-2px}
.lrow.cur{background:var(--surface2)}
.lrow .lm{font-family:var(--mono);font-weight:700} .lrow .lpl{font-family:var(--mono);font-weight:600;text-align:right} .lrow .lpx{font-family:var(--mono);font-size:.8rem;color:var(--muted);text-align:right}
.lrow .lbar{position:relative;height:12px;border-radius:6px;background:var(--surface2)}
.lrow .lbar i{position:absolute;top:0;height:100%;border-radius:6px} .lrow .lbar i.p{left:50%;background:var(--up)} .lrow .lbar i.n{right:50%;background:var(--down)}
.lrow .lbar::after{content:'';position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1px solid var(--faint)}
.pos{color:var(--up)} .neg{color:var(--down)}
.dqok{color:var(--up);font-size:.86rem;font-weight:600}
.rbar{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center}
.rstate{font-size:.84rem;color:var(--muted)} .rstate.ok{color:var(--up)} .rstate.warn{color:var(--warn)}
.btn[disabled]{opacity:.55;cursor:not-allowed}
.banner ul{margin:6px 0 0;padding-left:18px}
@media (max-width:820px){
  .colhead{display:none}
  .tiles{grid-template-columns:repeat(2,minmax(0,1fr))}
  .cgrid,.cg3,.cout{grid-template-columns:minmax(0,1fr)}
  .lrow{grid-template-columns:54px minmax(0,1fr) 92px} .lrow .lpx{display:none}
  .row .hd{grid-template-columns:1fr 1fr;gap:10px 14px}
  .row .hd .cell::before{content:attr(data-l);display:block;font-size:.66rem;font-family:var(--mono);text-transform:uppercase;letter-spacing:.05em;color:var(--faint);margin-bottom:1px}
  .det ul{grid-template-columns:minmax(0,1fr)}
}
@media (prefers-reduced-motion: reduce){*{transition:none!important}}
</style>

<div class="wrap">
  <div class="top hero">
    <span class="eyebrow" id="eyebrow"></span>
    <h1>Leveraged Board</h1>
    <p class="sentence" id="sentence"></p>
    <p class="sentence s4" id="sentence4"></p>
    <p class="sentence sM" id="sentenceM"></p>
    <div class="tiles" id="tiles"></div>
    <div class="rbar" id="rbar"><button type="button" class="btn" id="refresh" disabled>↻ Refresh quotes from IBKR</button><span class="rstate" id="rstate">Checking whether live refresh is available…</span></div>
    <div id="banners" class="top"></div>
  </div>

  <div class="tabs" role="tablist" aria-label="Pages of this board">
    <button type="button" class="tab" role="tab" id="tabb-board" aria-selected="true" aria-controls="tab-board" data-tab="board">Board</button>
    <button type="button" class="tab" role="tab" id="tabb-calc" aria-selected="false" aria-controls="tab-calc" data-tab="calc">What if I invest</button>
  </div>

  <div id="tab-board" class="tabpane" role="tabpanel" aria-labelledby="tabb-board">
  <div class="panel">
    <h2>Where your funds sit</h2>
    <p class="hint">Across: how many of your 4 trend rules the underlying meets. Up: how wild its swing is against its own last 2 years. Dot colour is today’s move: green up, red down. A gold dashed column and gold dot ring mean all 4 rules are met. Calm and rules met is the bottom right. Tap a dot to open its row.</p>
    <svg id="plot" viewBox="0 0 760 430" role="img" aria-label="Each fund by trend rules met and swing rank" style="width:100%;height:auto;display:block"></svg>
    <p class="hint" id="unplotted" style="margin-top:6px"></p>
  </div>

  <div class="panel">
    <div class="ctl">
      <div class="grp" id="sorts"><span class="lbl">Sort</span></div>
      <div class="grp" id="lists"><span class="lbl">Show</span></div>
      <div class="grp" id="rulesf"><span class="lbl">Rules</span></div>
      <div class="grp" id="movef"><span class="lbl">Moves</span></div>
    </div>
  </div>

  <div class="colhead" aria-hidden="true">
    <span>Fund</span><span>Price today</span><span>Trend rules</span><span>Swing of the underlying</span><span>Drag</span><span>Options expect / last 20 sessions</span><span>Getting in and out</span>
  </div>
  <div class="rows" id="rows"></div>
  </div>

  <div id="tab-calc" class="tabpane" role="tabpanel" aria-labelledby="tabb-calc" hidden>
    <div class="panel">
      <h2>What if I put money in?</h2>
      <p class="hint">Pick a fund and an amount, then slide the bar to a price move. It shows the profit or loss in dollars, using the prices on this page (time shown at the top). Arrow keys move the slider too.</p>
      <div class="cgrid">
        <label class="fld">Fund<select id="c-fund"></select></label>
        <label class="fld">Amount to invest ($)<input id="c-amt" type="number" min="1" step="100" value="1000" inputmode="decimal"></label>
      </div>
      <div class="cgrid cg3" style="margin-top:12px">
        <label class="fld">Your entry price (blank = the ask)<input id="c-own" type="number" min="0" step="0.01" inputmode="decimal" placeholder="ask"></label>
        <label class="fld">Your target price (sets the bar)<input id="c-target" type="number" min="0" step="0.01" inputmode="decimal" placeholder="price"></label>
        <label class="fld">Your stop price (loss line)<input id="c-stop" type="number" min="0" step="0.01" inputmode="decimal" placeholder="stop"></label>
      </div>
      <p class="hint" id="c-entry" style="margin-top:10px"></p>
      <div class="cout" id="c-out" aria-live="polite"></div>
      <div class="ctl">
        <div class="grp" id="c-range"><span class="lbl">Bar range</span></div>
        <div class="grp"><span class="lbl">Move %</span><input class="mv" id="c-movein" type="number" step="0.1" value="0" aria-label="Price move in percent"></div>
      </div>
      <div class="sl" id="c-sl">
        <div class="track"></div><div class="zero"></div><div class="fill" id="c-fill"></div><div id="c-marks"></div>
        <input type="range" id="c-move" min="-20" max="20" step="0.5" value="0" aria-label="Price move in percent">
      </div>
      <div class="nudge" id="c-nudge"></div>
      <div class="det" id="c-facts" style="padding:0"></div>
    </div>
    <div class="panel">
      <h2>The same amount at other moves</h2>
      <p class="hint">Tap a row to move the bar there.</p>
      <div id="c-ladder"></div>
    </div>
  </div>

  <div class="foot" id="foot"></div>
</div>

<script>
var DATA = __DATA__;
var F = DATA.funds, sortKey = 'rules', listSel = 'ALL', selSym = null, openSym = {}, a4Only = false, A4 = {}, moreOnly = false;
(DATA.all_four || []).forEach(function(s){ A4[s] = true; });
function all4(f){ return A4[f.symbol] === true; }
var MINUS = '−';
function fin(x){ return typeof x === 'number' && isFinite(x); }
function p1(x){ return x.toFixed(1) + '%'; }
function esc(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
function volTxt(v){ if(!fin(v)) return null; if(v>=1e6) return (v/1e6).toFixed(1)+'M'; if(v>=1e3) return Math.round(v/1e3)+'K'; return String(Math.round(v)); }
function spanTxt(d){ if(!fin(d)) return 'its history'; if(d>=700) return '2 years'; var m=Math.max(1,Math.round(d/30.4)); return m+' month'+(m===1?'':'s'); }
function when(ts){ if(!fin(ts)) return null; var d=new Date(ts*1000); return d.toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZone:'America/New_York'})+' ET'; }
function key(f){ return f.symbol; }
function dirOf(f){ var c=f.ibkr.change_pct; return !fin(c)?'':(c>0?'up':(c<0?'down':'')); }
function chip(f){ var c=f.ibkr.change_pct; if(!fin(c)) return ''; return '<span class="chip '+(c>0?'up':(c<0?'down':''))+'">'+(c>0?'▲ +':(c<0?'▼ '+MINUS:'■ '))+Math.abs(c).toFixed(2)+'%</span>'; }
function lc(name){ var i=(DATA.lists||[]).indexOf(name); return 'var(--l'+(i<0?3:i%4)+')'; }

function squares(s){
  if(!s || s.rules_met==null) return '';
  var h='<span class="sq" aria-hidden="true">';
  s.checklist.forEach(function(c){ h+='<i class="'+(c.met===true?'y':(c.met===null?'u':''))+'"></i>'; });
  return h+'</span>';
}
function rulesCell(f){
  var s=f.sta;
  if(s.state!=='ok') return '<span class="dash">no STA data</span><small>'+(s.state==='unmapped'?'not in the leveraged map':'STA did not answer')+'</small>';
  if(s.rules_met==null) return '<span class="dash">—</span><small>'+(s.own?'no underlying matched':'no trend data')+'</small>';
  if(s.rules_unknown===s.rules_total) return '<span class="dash">—</span><small>not enough history</small>';
  return '<span class="big">'+s.rules_met+' of '+s.rules_total+'</span>'+squares(s)+(all4(f)?'<span class="a4pill">ALL 4</span>':'')+(s.rules_unknown?'<small>'+s.rules_unknown+' unknown</small>':'<small>'+esc(s.underlying)+' rules met</small>');
}
function swingCell(f){
  var s=f.sta;
  if(s.state!=='ok' || !fin(s.swing)) return '<span class="dash">—</span><small>no swing data</small>';
  var who = s.own ? f.symbol : s.underlying;
  var h='<span class="big">'+p1(s.swing)+'</span> <span class="sub">a day · '+esc(who)+'</span>';
  if(fin(s.rank_pct)){
    var pos=Math.max(2,Math.min(98,s.rank_pct));
    h+='<div class="ruler" role="img" aria-label="'+esc(who)+' swing rank"><div class="t"></div><div class="f" style="width:'+pos+'%"></div><div class="u"></div><div class="p" style="left:'+pos+'%"></div></div>';
    h+='<small>'+(s.rank_max?'wildest in ':'wilder than '+Math.floor(s.rank_pct)+'% of ')+spanTxt(s.span_days)+(fin(s.usual)?' · usual '+p1(s.usual):'')+'</small>';
  } else h+='<small>not enough history to rank</small>';
  return h;
}
function dragCell(f){
  var s=f.sta;
  if(s.state==='ok' && fin(s.drag_pct)) return '<span class="big">'+MINUS+p1(s.drag_pct)+'</span><small>in '+s.hold+' sessions</small>';
  if(s.state==='ok' && s.multiple==null) return '<span class="dash">—</span><small>multiple not set</small>';
  return '<span class="dash">—</span><small>n/a</small>';
}
function ivCell(f){
  var i=f.ibkr, s=f.sta;
  if(!fin(i.iv_daily_pct) && !(s.state==='ok' && fin(s.fund_swing))) return '<span class="dash">—</span><small>no options data</small>';
  var a=fin(i.iv_daily_pct)?'<span class="big">'+p1(i.iv_daily_pct)+'</span>':'<span class="dash">—</span>';
  var b=(s.state==='ok'&&fin(s.fund_swing))?'<span class="big">'+p1(s.fund_swing)+'</span>':'<span class="dash">—</span>';
  return a+' <span class="dash">/</span> '+b+'<small>'+(fin(i.iv_daily_pct)?'a day: options market / last 20 sessions':'no options number in this quote')+'</small>';
}
function liqCell(f){
  var i=f.ibkr, parts=[];
  parts.push(fin(i.spread_pct)?'<span class="big">'+i.spread_pct.toFixed(2)+'%</span>':'<span class="dash">—</span>');
  var v=volTxt(i.volume);
  var gw=fin(i.spread_pct)?Math.min(100,i.spread_pct*40):0;
  return parts.join('')+'<span class="gapbar" aria-hidden="true"><i style="width:'+gw+'%"></i></span><small>bid-ask gap'+(v?' · volume '+v:'')+'</small>';
}
function priceCell(f){
  var i=f.ibkr;
  if(!fin(i.last)) return '<span class="dash">—</span><small>no IBKR quote</small>';
  var h='<span class="big">'+i.last.toFixed(2)+'</span>'+chip(f);
  var em=expMultJ(i);
  if(isMoreJ(em)) h+='<span class="more" title="The day move is '+fmtXJ(em)+' times the daily swing the options market expects ('+p1(i.iv_daily_pct)+')">'+fmtXJ(em)+'× expected</span>';
  if(i.last_outside) h+='<small style="color:var(--warn)">last trade is well outside the bid-ask: read bid and ask</small>';
  if(f.issues && f.issues.length) h+='<small style="color:var(--warn)">⚠ '+f.issues.length+' data check'+(f.issues.length>1?'s':'')+' flagged: open the row</small>';
  return h;
}
function caLine(f){
  var c=f.ca;
  if(!c) return '<span class="sub" style="display:block">Canada: none found</span>';
  return '<span class="sub" style="display:block">Canada: <b class="mono">'+esc(c.ticker)+'</b>'+(fin(c.multiple)?' · '+c.multiple+'x':'')+(c.kind==='already_ca'?' (this is it)':'')+(c.quote&&fin(c.quote.last)?' · C$'+c.quote.last.toFixed(2):'')+(c.quote&&c.quote.last_outside?' · last well outside bid-ask':'')+'</span>';
}
function caQuote(c){
  var q=c.quote;
  if(c.kind==='already_ca') return '';
  if(!q) return '<p class="muted">No Canadian quote this refresh.</p>';
  var t=when(q.ts), v=volTxt(q.volume);
  return '<p class="muted">IBKR (C$): bid '+(fin(q.bid)?q.bid.toFixed(2):'—')+', ask '+(fin(q.ask)?q.ask.toFixed(2):'—')+(fin(q.spread_pct)?' (gap '+q.spread_pct.toFixed(2)+'%)':'')+', last '+(fin(q.last)?q.last.toFixed(2):'—')+(q.is_close?' (a close, no trade yet today)':(t?' at '+t:''))+', volume '+(v?v:(fin(q.volume)?'0':'—'))+'.</p>';
}
function caDetail(f){
  var c=f.ca;
  if(!c) return '<p class="muted">Canadian look-alike: none found in IBKR and Questrade listings'+(DATA.ca_checked?' (checked '+esc(DATA.ca_checked)+')':'')+'. The search shows 20 results at most, so this is not proof there is none.</p>';
  return '<p>Canada: <b class="mono">'+esc(c.ticker)+'</b>, '+esc(c.name)+(fin(c.multiple)?', '+c.multiple+'x':'')+'. '+esc(c.kind_text.charAt(0).toUpperCase()+c.kind_text.slice(1))+'. <span class="muted">'+esc(c.note)+(DATA.ca_checked?' Checked '+esc(DATA.ca_checked)+'.':'')+'</span></p>'+caQuote(c);
}
function detail(f){
  var s=f.sta, h='';
  (f.issues||[]).forEach(function(x){ h+='<p style="color:var(--warn)">⚠ Data check: '+esc(x.text)+'.</p>'; });
  if(s.state==='ok'){
    if(s.checklist.length){ h+='<ul>'; s.checklist.forEach(function(c){ h+='<li class="'+(c.met===true?'y':(c.met===null?'u':'n'))+'"><span class="g" aria-hidden="true">'+(c.met===true?'✓':(c.met===null?'?':'✕'))+'</span><span>'+esc(c.label)+'<span style="position:absolute;left:-9999px">: '+(c.met===true?'met':c.met===null?'unknown':'not met')+'</span></span></li>'; }); h+='</ul>'; }
    if(s.recovery){ var r=s.recovery, nm={20:'20-day high',60:'60-day high',252:'1-year high'}[r.window]||'recent high';
      h+='<p>Back to <b class="mono">'+r.level.toFixed(2)+'</b> ('+nm+'): fund <b class="mono">+'+r.gain_pct.toFixed(0)+'%</b>'+(fin(r.smooth)?' → '+esc(s.underlying||'underlying')+' <b class="mono">+'+r.smooth.toFixed(0)+'%</b> on a smooth path'+(fin(r.drag)?', <b class="mono">+'+r.drag.toFixed(0)+'%</b> with drag':''):'')+'.</p>'; }
    else h+='<p class="muted">No higher recent close to recover to, or no recovery data.</p>';
    if(fin(s.range_pct)) h+='<p class="muted">Typical daily high-to-low range: '+p1(s.range_pct)+'.</p>';
    (s.notes||[]).forEach(function(n){ h+='<p class="muted">'+esc(n)+'.</p>'; });
    if(s.und_error) h+='<p class="muted">'+esc(s.underlying)+' prices could not be loaded ('+esc(s.und_error)+').</p>';
  } else h+='<p class="muted">STA has no leveraged-fund facts for '+esc(f.sta_ticker)+' right now.</p>';
  var i=f.ibkr, t=when(i.ts), emd=expMultJ(i), um=(s.state==='ok'&&fin(s.fund_usual)&&fin(i.change_pct))?Math.abs(i.change_pct)/s.fund_usual:null, mv=[];
  if(emd!==null) mv.push('<b class="mono">'+fmtXJ(emd)+'×</b> the swing the options market expects (<b class="mono">'+p1(i.iv_daily_pct)+'</b> a day)');
  if(um!==null) mv.push('<b class="mono">'+fmtXJ(um)+'×</b> this fund’s usual swing (<b class="mono">'+p1(s.fund_usual)+'</b> a day)');
  if(mv.length) h+='<p>'+(closedNow()?'The last session’s move':'Today’s move')+' is '+mv.join(' and ')+'.'+(emd===null&&um!==null?' <span class="muted">No usable options number in this quote.</span>':'')+'</p>';
  h+='<p class="muted">IBKR: bid '+(fin(i.bid)?i.bid.toFixed(2):'—')+', ask '+(fin(i.ask)?i.ask.toFixed(2):'—')+(t?', last trade '+t:'')+(i.last_outside?', bid-ask midpoint '+((i.bid+i.ask)/2).toFixed(2)+' (the last trade is well outside the bid-ask)':'')+'. STA ticker: '+esc(f.sta_ticker)+'.</p>';
  h+=caDetail(f);
  h+='<p><button type="button" class="btn" data-calc="'+esc(f.symbol)+'">What if I invest in '+esc(f.symbol)+'?</button></p>';
  return h;
}
function sorted(){
  var more={}; if(moreOnly) movedMoreJ(F).forEach(function(x){ more[x.s]=true; });
  var a=F.filter(function(f){ return (listSel==='ALL' || f.list===listSel) && (!a4Only || all4(f)) && (!moreOnly || more[f.symbol]===true); });
  var rk=function(f){ return f.sta.state==='ok' && f.sta.rules_met!=null && f.sta.rules_unknown!==f.sta.rules_total ? f.sta.rules_met : -1; };
  var rank=function(f){ return f.sta.state==='ok' && fin(f.sta.rank_pct) ? f.sta.rank_pct : 999; };
  var sp=function(f){ return fin(f.ibkr.spread_pct)?f.ibkr.spread_pct:999; };
  var ch=function(f){ return fin(f.ibkr.change_pct)?Math.abs(f.ibkr.change_pct):-1; };
  a.sort(function(x,y){
    if(sortKey==='rules') return (rk(y)-rk(x)) || (rank(x)-rank(y)) || (x.order-y.order);
    if(sortKey==='calm') return (rank(x)-rank(y)) || (x.order-y.order);
    if(sortKey==='spread') return (sp(x)-sp(y)) || (x.order-y.order);
    if(sortKey==='move') return (ch(y)-ch(x)) || (x.order-y.order);
    return x.order-y.order;
  });
  return a;
}
function rowsHtml(){
  var list=sorted();
  if(!list.length) return '<p class="muted">No fund matches this filter.</p>';
  return list.map(function(f){
    var k=key(f), open=!!openSym[k], ok=f.sta.state==='ok', sub=ok?(f.sta.underlying?'of '+f.sta.underlying:'no underlying matched'):'';
    return '<div class="row'+(all4(f)?' all4':'')+(selSym===k?' sel':'')+' '+dirOf(f)+'" id="row-'+esc(k)+'"><button type="button" class="hd" aria-expanded="'+open+'" aria-controls="det-'+esc(k)+'" data-k="'+esc(k)+'">'
      +'<span class="cell" data-l="Fund"><span class="sym">'+esc(f.symbol)+'</span>'+(ok&&f.sta.multiple?'<span class="mult">'+f.sta.multiple+'x</span>':'')+'<span class="sub" style="display:block">'+esc(sub)+'</span><span class="tag" style="--c:'+lc(f.list)+'">'+esc(f.list.replace(/_/g,' '))+'</span>'+caLine(f)+'</span>'
      +'<span class="cell" data-l="Price today">'+priceCell(f)+'</span>'
      +'<span class="cell" data-l="Trend rules">'+rulesCell(f)+'</span>'
      +'<span class="cell" data-l="Swing of the underlying">'+swingCell(f)+'</span>'
      +'<span class="cell" data-l="Drag">'+dragCell(f)+'</span>'
      +'<span class="cell" data-l="Options expect / last 20 sessions">'+ivCell(f)+'</span>'
      +'<span class="cell" data-l="Getting in and out">'+liqCell(f)+'</span></button>'
      +'<div class="det" id="det-'+esc(k)+'" '+(open?'':'hidden')+'>'+detail(f)+'</div></div>';
  }).join('');
}
function plot(){
  var W=760,H=430,L=62,R=16,T=14,B=44, pw=W-L-R, ph=H-T-B, pts=[], miss=[];
  F.forEach(function(f){
    var s=f.sta;
    if(s.state==='ok' && s.rules_met!=null && s.rules_unknown!==s.rules_total && fin(s.rank_pct)) pts.push({k:key(f),x:s.rules_met,y:s.rank_pct,sym:f.symbol,dx:0,d:dirOf(f)});
    else miss.push(f.symbol);
  });
  var sx=function(v){ return L+ (v+0.5)/5*pw; }, sy=function(v){ return T+ph-(v/100)*ph; };
  // spread dots sideways inside their column only (y stays exact)
  var R_=12, colHalf=pw/5*0.47;
  pts.sort(function(a,b){ return a.x-b.x || a.y-b.y; });
  for(var it=0; it<200; it++){
    for(var i=0;i<pts.length;i++) for(var j=i+1;j<pts.length;j++){
      var a=pts[i], b=pts[j]; if(a.x!==b.x) continue;
      var ddx=(a.dx-b.dx), ddy=(sy(a.y)-sy(b.y)), d=Math.sqrt(ddx*ddx+ddy*ddy);
      if(d<R_*2.1){ var push=(R_*2.1-d)/2+0.01, dir=ddx===0?(i%2?1:-1):(ddx>0?1:-1); a.dx+=dir*push; b.dx-=dir*push; }
    }
    pts.forEach(function(p){ if(p.dx>colHalf) p.dx=colHalf; if(p.dx<-colHalf) p.dx=-colHalf; });
  }
  var g='';
  g+='<rect x="'+(sx(3)-pw/10)+'" y="'+sy(50)+'" width="'+(pw*2/5)+'" height="'+(sy(0)-sy(50))+'" fill="var(--accent-soft)" opacity=".55"/>';   // soft corner: 3 or more rules met and calmer than the usual
  g+='<rect x="'+(sx(4)-pw/10+3)+'" y="'+T+'" width="'+(pw/5-6)+'" height="'+ph+'" rx="8" fill="var(--mark)" fill-opacity=".07" stroke="var(--mark)" stroke-width="1.5" stroke-dasharray="5 4"/>';   // column 4 = all 4 rules met
  [0,25,50,75,100].forEach(function(v){ g+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+sy(v)+'" y2="'+sy(v)+'" stroke="var(--line)" stroke-dasharray="2 4"/><text x="'+(L-6)+'" y="'+(sy(v)+4)+'" text-anchor="end">'+(v===0?'calmest':v===100?'wildest':v+'%')+'</text>'; });
  [0,1,2,3,4].forEach(function(v){ g+='<text x="'+sx(v)+'" y="'+(H-22)+'" text-anchor="middle">'+v+' of 4</text>'; });
  g+='<text x="'+(L+pw/2)+'" y="'+(H-6)+'" text-anchor="middle">trend rules met by the underlying →</text>';
  pts.forEach(function(p){ var cx=sx(p.x)+p.dx, cy=sy(p.y); g+='<circle class="dot '+p.d+(A4[p.sym]?' a4':'')+(selSym===p.k?' sel':'')+'" data-k="'+esc(p.k)+'" cx="'+cx.toFixed(1)+'" cy="'+cy.toFixed(1)+'" r="'+R_+'" tabindex="0" role="button" aria-label="'+esc(p.sym)+': '+p.x+' of 4 rules, swing rank '+Math.floor(p.y)+'%"><title>'+esc(p.sym)+' · '+p.x+' of 4 rules · wilder than '+Math.floor(p.y)+'%</title></circle><text class="dl" x="'+cx.toFixed(1)+'" y="'+(cy+2.6).toFixed(1)+'" text-anchor="middle">'+esc(p.sym.slice(0,5))+'</text>'; });
  document.getElementById('plot').innerHTML=g;
  document.getElementById('unplotted').textContent = miss.length ? 'Not plotted (no trend rules or no swing ranking): '+miss.join(', ')+'.' : '';
}
function select(k, scroll){
  selSym=k; openSym[k]=true; render();
  var el=document.getElementById('row-'+k); if(scroll && el && el.scrollIntoView) el.scrollIntoView({block:'center'});
}
function render(){
  document.getElementById('rows').innerHTML=rowsHtml();
  plot();
  document.querySelectorAll('.row .hd').forEach(function(b){ b.onclick=function(){ var k=b.getAttribute('data-k'); openSym[k]=!openSym[k]; selSym=k; render(); }; });
  document.querySelectorAll('svg .dot').forEach(function(c){ var go=function(){ select(c.getAttribute('data-k'), true); }; c.onclick=go; c.onkeydown=function(e){ if(e.key==='Enter'||e.key===' '){ e.preventDefault(); go(); } }; });
}
/*PARITY-START (JS twins of the Python helpers of the same names; test_build_board.py runs both on a grid and compares the answers)*/
var P=DATA.params||{};
function numJ(x){ return (typeof x==='number' && isFinite(x)) ? x : null; }
function spreadPctJ(bid,ask){ var b=numJ(bid), a=numJ(ask); if(b===null||a===null||b<=0||a<=0||a<b) return null; return (a-b)/((a+b)/2)*100; }
function expMultJ(q){ var c=q?numJ(q.change_pct):null, d=q?numJ(q.iv_daily_pct):null; if(c===null||d===null||d<P.iv_floor) return null; return Math.abs(c)/d; }
function x10J(m){ return Math.floor(m*10); }
function fmtXJ(m){ return (x10J(m)/10).toFixed(1); }
function isMoreJ(m){ return m!==null && x10J(m)>=Math.round(P.more_at*10); }
function movedMoreJ(funds){
  var out=[]; funds.forEach(function(f){ var m=expMultJ(f.ibkr); if(isMoreJ(m)) out.push({s:f.symbol, m:m, o:(f.order==null?0:f.order)}); });
  out.sort(function(a,b){ return (b.m-a.m) || (a.o-b.o); }); return out;
}
function movedLineJ(funds, closed){
  var have=funds.filter(function(f){ return expMultJ(f.ibkr)!==null; }), none=funds.length-have.length;
  var fw=function(k){ return k===1?'fund':'funds'; }, period=closed?'in the last session':'today', at=String(P.more_at);
  if(!have.length) return 'No fund has both a day move and an options number right now, so there is nothing to compare with what options expect.';
  var more=movedMoreJ(funds);
  var tail=none?' '+none+' '+fw(none)+' '+(none===1?'has':'have')+' no usable options number or no day move, so '+(none===1?'it is':'they are')+' not part of this line.':'';
  if(!more.length) return 'No fund moved '+at+'× or more of the swing its options expect '+period+' ('+have.length+' '+fw(have.length)+' with an options number checked).'+tail;
  return 'Moved '+at+'× or more of the swing their options expect '+period+': '+more.map(function(x){ return x.s+' '+fmtXJ(x.m)+'×'; }).join(', ')+' ('+more.length+' of '+have.length+' '+fw(have.length)+' with an options number).'+tail;
}
function parseSnap(entry){
  var e=(entry && typeof entry==='object' && !Array.isArray(entry)) ? entry : {};
  var dct=function(x){ return (x && typeof x==='object' && !Array.isArray(x)) ? x : {}; };
  var last=dct(e['last']), chg=dct(e['change']), ba=dct(e['bid-ask']), iv=dct(e['implied-vol-underlying']), vol=dct(e['volume']);
  var lp=numJ(last.price), bb=numJ(ba.bid), aa=numJ(ba.ask);
  var outside=!!(lp!==null && bb!==null && aa!==null && 0<bb && bb<=aa && !last.is_close && Math.max(bb-lp,lp-aa)>(aa-bb)+0.005);
  var valid=('is_valid' in iv)?iv.is_valid:true;
  var dIv=valid?numJ(iv.daily_iv):null, aIv=valid?numJ(iv.annual_iv):null;
  return {last:numJ(last.price), ts:numJ(last.ts), is_close:!!last.is_close, last_outside:outside, change_pct:numJ(chg.change_pct), change:numJ(chg.change),
          bid:numJ(ba.bid), ask:numJ(ba.ask), spread_pct:spreadPctJ(ba.bid,ba.ask), volume:numJ(vol.volume),
          iv_daily_pct:dIv===null?null:dIv*100, iv_annual_pct:aIv===null?null:aIv*100};
}
function nyParts(epoch){
  var f=new Intl.DateTimeFormat('en-US',{timeZone:'America/New_York',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23',weekday:'short'}), o={};
  f.formatToParts(new Date(epoch*1000)).forEach(function(p){ o[p.type]=p.value; });
  return o;
}
function nyDate(epoch){ var o=nyParts(epoch); return o.year+'-'+o.month+'-'+o.day; }
function regularHoursJ(epoch){ var o=nyParts(epoch), wd={Mon:1,Tue:2,Wed:3,Thu:4,Fri:5,Sat:6,Sun:7}[o.weekday], h=parseInt(o.hour,10), m=parseInt(o.minute,10); return wd<=5 && (h>9||(h===9&&m>=30)) && h<16; }
function marketClosedJ(funds,gen){ var ts=[]; funds.forEach(function(f){ var t=f.ibkr&&f.ibkr.ts; if(t) ts.push(t); }); return ts.length>0 && (gen-Math.max.apply(null,ts))>P.stale_minutes*60; }
function bizDays(a,b){ var d=new Date(a+'T00:00:00Z'), e=new Date(b+'T00:00:00Z'), n=0; while(d<e){ d=new Date(d.getTime()+86400000); var w=d.getUTCDay(); if(w>=1&&w<=5) n++; } return n; }
function sg2(x){ return (x<0?'-':'+')+Math.abs(x).toFixed(2); }
function snapChecks(q){
  var issues=[], ran={}, last=q.last, chg=q.change, pct=q.change_pct;
  if(last!=null){ ran.price=1; if(last<=0) issues.push(['price','the price is '+String(last)+', not above zero']); }
  if(last!=null && chg!=null && pct!=null && last-chg>0){
    ran.change=1; var prev=last-chg, calc=chg/prev*100;
    if(Math.abs(calc-pct)>0.03+1.0/prev) issues.push(['change','day change '+sg2(pct)+'% does not match the price change ('+sg2(chg)+' on '+prev.toFixed(2)+' is '+sg2(calc)+'%)']);
  }
  var b=q.bid, a=q.ask;
  if(b!=null && a!=null && b>0 && a>0){ ran.book=1; if(a<b) issues.push(['book','bid '+b.toFixed(2)+' is above ask '+a.toFixed(2)]); }
  var d=q.iv_daily_pct, y=q.iv_annual_pct;
  if(d!=null && y!=null && d>0){ ran.iv=1; var exp=d*Math.sqrt(252); if(Math.abs(y/exp-1)>0.02) issues.push(['iv','implied swing '+d.toFixed(1)+'% a day and '+y.toFixed(0)+'% a year do not agree (a day of '+d.toFixed(1)+'% is about '+exp.toFixed(0)+'% a year)']); }
  if(d!=null && d>0){ ran.iv_small=1; if(d<P.iv_floor) issues.push(['iv_small','implied swing of '+Number(d.toPrecision(3)).toString()+'% a day is too small to be believable, so it is not used']); }
  return {issues:issues, ran:Object.keys(ran)};
}
function fundChecksJ(f,newest,regular){
  var q=f.ibkr, s=f.sta, r=snapChecks(q), issues=r.issues, ran={};
  r.ran.forEach(function(c){ ran[c]=1; });
  var last=q.last, chg=q.change, ts=q.ts, tdate=ts?nyDate(ts):null;
  if(s.state==='ok' && s.fund_close!=null && last!=null && last>0 && chg!=null && last-chg>0){
    ran.sta_close=1; var prev=last-chg, c=s.fund_close, offPrev=Math.abs(c/prev-1)*100, same=(tdate!==null && s.fund_date===tdate), offLast=Math.abs(c/last-1)*100;
    if(offPrev>P.tol_close_pct && !(same && offLast<=P.tol_close_pct)) issues.push(['sta_close',"STA's last close "+c.toFixed(2)+' ('+(s.fund_date||'date unknown')+') is '+offPrev.toFixed(1)+"% away from IBKR's previous close "+prev.toFixed(2)]);
  }
  if(s.state==='ok' && s.fund_date && tdate!==null){
    if(/^\d{4}-\d{2}-\d{2}$/.test(s.fund_date) && isFinite(new Date(s.fund_date+'T00:00:00Z').getTime())){
      ran.sta_age=1; var gap=bizDays(s.fund_date,tdate);
      if(gap>=P.sta_old_bdays) issues.push(['sta_age',"STA's newest daily bar is "+s.fund_date+', '+gap+" business days before this quote's trade date "+tdate]);
    }
  }
  if(regular===true && ts && newest && !q.is_close){
    ran.trade_age=1; var lag=(newest-ts)/60.0;
    if(lag>P.old_trade_min) issues.push(['trade_age','the last trade was '+(lag/60).toFixed(1)+' hours before the newest trade on this board, so the price may be old']);
  }
  return {issues:issues, ran:Object.keys(ran)};
}
function runChecksJ(funds,cq,newest,regular){
  var ranN={}, flagN={}, items=[], defs=DATA.check_defs||[];
  defs.forEach(function(d){ ranN[d[0]]=0; flagN[d[0]]=0; });
  funds.forEach(function(f){
    var r=fundChecksJ(f,newest,regular);
    f.issues=r.issues.map(function(x){ return {code:x[0], text:x[1]}; });
    r.ran.forEach(function(c){ ranN[c]++; });
    r.issues.forEach(function(x){ flagN[x[0]]++; items.push({who:f.symbol, code:x[0], text:x[1]}); });
  });
  Object.keys(cq||{}).forEach(function(tk){
    var r=snapChecks(cq[tk]);
    r.ran.forEach(function(c){ ranN[c]++; });
    r.issues.forEach(function(x){ flagN[x[0]]++; items.push({who:tk+' (Canada)', code:x[0], text:x[1]}); });
  });
  return {quotes:funds.length+Object.keys(cq||{}).length, items:items, summary:defs.map(function(d){ return {code:d[0], label:d[1], ran:ranN[d[0]], flagged:flagN[d[0]]}; })};
}
/*PARITY-END*/
/*CALC-START (pure functions, tested by running them in node)*/
function usd(x){ var a=Math.abs(x); return (x<0?MINUS:'')+'$'+a.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}); }
function sp(x,d){ return (x>0?'+':(x<0?MINUS:''))+Math.abs(x).toFixed(d==null?1:d)+'%'; }
function entryOf(i){
  if(!i) return null;
  if(fin(i.ask) && i.ask>0) return {price:i.ask, kind:'ask'};
  if(fin(i.last) && i.last>0) return {price:i.last, kind:(i.is_close?'close':'last')};
  return null;
}
function chooseEntry(i, own){
  if(fin(own) && own>0) return {price:own, kind:'own'};
  return entryOf(i);
}
function stopCase(entry, bid, amount, stop){
  if(!fin(entry) || entry<=0 || !fin(stop) || stop<=0 || stop>=entry) return null;
  var mv=(stop/entry-1)*100, w=whatIf(entry, bid, amount, mv);
  return (w && w.shares>0) ? {move:mv, w:w} : null;
}
function whatIf(entry, bid, amount, movePct){
  if(!fin(entry) || entry<=0 || !fin(amount) || amount<=0 || !fin(movePct) || movePct<=-100) return null;
  var shares=Math.floor(amount/entry+1e-9);
  if(shares<1) return {shares:0, one:entry};
  var spent=shares*entry, price=entry*(1+movePct/100), value=shares*price, pl=value-spent;
  var back=(fin(bid)&&bid>0)?shares*bid:null;
  return {shares:shares, spent:spent, left:amount-spent, price:price, value:value, pl:pl, plPct:pl/spent*100,
          back:back, backPl:back==null?null:back-spent, backPct:back==null?null:(back-spent)/spent*100};
}
/*CALC-END*/
var C={sym:null, amt:1000, move:0, range:20, own:null, stop:null}, LADDER=[-50,-30,-20,-10,-5,-2,2,5,10,20,30,50], RANGES=[10,20,50,100];
function curFund(){ return F.filter(function(f){ return f.symbol===C.sym; })[0] || null; }
function setMove(m){
  if(!fin(m)) return;
  m=Math.max(-99.9, Math.min(100, Math.round(m*100)/100));
  C.move=m;
  for(var i=0;i<RANGES.length;i++){ if(Math.abs(m)<=RANGES[i]){ if(RANGES[i]>C.range) C.range=RANGES[i]; break; } }
  calcRender();
}
function calcFacts(f, r, e){
  var me=entryOf(f.ibkr), s=f.sta, i=f.ibkr, h='', sc=stopCase(e.price, i.bid, C.amt, C.stop), und=(s.state==='ok'&&s.underlying)?s.underlying:null;
  (f.issues||[]).forEach(function(x){ h+='<p style="color:var(--warn)">⚠ Data check on this fund: '+esc(x.text)+'.</p>'; });
  if(sc){ h+='<p>If it falls to your stop <b class="mono">'+C.stop.toFixed(2)+'</b> ('+sp(sc.move,1)+'): <b class="mono neg">'+usd(sc.w.pl)+'</b> ('+sp(sc.w.plPct,2)+' of what you put in).'
    +(C.move>0&&r.pl>0&&sc.w.pl<0?' At your move of '+sp(C.move)+' the gain is <b class="mono pos">'+usd(r.pl)+'</b>: gain to loss of <b class="mono">'+(r.pl/-sc.w.pl).toFixed(2)+'</b> to 1.':'')+'</p><p class="muted">A fund can open below the stop price, and then the real loss is bigger than shown. Leveraged funds do this on big down days.</p>'; }
  else if(C.stop!=null) h+='<p class="muted">The stop must be above 0 and below your entry price ('+e.price.toFixed(2)+') to work out a loss.</p>';
  if(s.state==='ok' && fin(s.fund_usual)) h+='<p>'+esc(f.symbol)+'’s usual swing is about <b class="mono">'+p1(s.fund_usual)+'</b> a day: about <b class="mono">'+usd(r.spent*s.fund_usual/100)+'</b> on this position.'+(fin(s.fund_swing)?' Over the last 20 sessions it was <b class="mono">'+p1(s.fund_swing)+'</b> a day.':'')+'</p>';
  if(fin(i.iv_daily_pct)) h+='<p>The options market expects about <b class="mono">'+p1(i.iv_daily_pct)+'</b> a day for this fund: about <b class="mono">'+usd(r.spent*i.iv_daily_pct/100)+'</b> on this position.</p>';
  if(s.state==='ok' && fin(s.multiple) && s.multiple>0 && und) h+='<p class="muted">For one day only, a '+s.multiple+'x fund moves about '+s.multiple+' times its underlying: '+sp(C.move)+' here is about '+sp(C.move/s.multiple)+' in '+esc(und)+'. Over several days the daily reset changes this.</p>';
  if(e.kind==='ask' && r.back!=null) h+='<p>You pay the ask and get the bid when you leave. If the price did not move at all, leaving right away would give back <b class="mono">'+usd(r.back)+'</b>, a change of <b class="mono '+(r.backPl<0?'neg':'')+'">'+usd(r.backPl)+'</b> ('+sp(r.backPct,2)+').</p>';
  if(e.kind==='own' && me) h+='<p class="muted">Your price is '+sp((e.price/me.price-1)*100,2)+' from the '+(me.kind==='ask'?'ask':(me.kind==='close'?'close':'last price'))+' on this page. Whether an order at your price gets filled depends on the market.</p>';
  var t=when(DATA.newest_ts);
  if(DATA.market_closed || DATA.regular_hours===false) h+='<p class="muted">These are closing quotes'+(t?' (newest trade '+t+')':'')+'. The ask will differ when the market is open: check it before using these numbers.</p>';
  else if(t) h+='<p class="muted">Quotes as of '+t+'. They change only when you press Refresh or the skill is run again.</p>';
  if(i.last_outside) h+='<p class="muted">The last trade is well outside the bid-ask, so the ask above is the better price to read.</p>';
  h+='<p class="muted">Commissions, taxes and currency changes are not included. A fund that resets daily does not follow its underlying times the multiple over longer holds.</p>';
  return h;
}
function calcRender(){
  var f=curFund(), el=function(id){ return document.getElementById(id); };
  var sl=el('c-move'), mv=el('c-movein'), R=C.range, step=R<=10?0.1:0.5;
  sl.min=-R; sl.max=R; sl.step=step; sl.value=String(Math.max(-R,Math.min(R,C.move))); if(document.activeElement!==mv) mv.value=String(C.move);
  el('c-range').innerHTML='<span class="lbl">Bar range</span>'+RANGES.map(function(x){ return '<button type="button" class="btn" data-range="'+x+'" aria-pressed="'+(x===R)+'">±'+x+'%</button>'; }).join('');
  var me=f?entryOf(f.ibkr):null, e=f?chooseEntry(f.ibkr,C.own):null, out=el('c-out'), facts=el('c-facts'), ent=el('c-entry'), fill=el('c-fill'), marks=el('c-marks'), nudge=el('c-nudge'), lad=el('c-ladder');
  out.innerHTML=''; facts.innerHTML=''; fill.style.width='0'; marks.innerHTML=''; nudge.innerHTML=''; lad.innerHTML='';
  var ownEl=el('c-own'), tg=el('c-target');
  ownEl.placeholder=me?(me.price.toFixed(2)+(me.kind==='ask'?' (ask)':(me.kind==='close'?' (close)':' (last)'))):'your price';
  if(!f || !e){ ent.textContent=f?'There is no IBKR price for '+f.symbol+' in this refresh. Type your own entry price above to work it out.':'No fund selected.'; sl.disabled=true; if(document.activeElement!==tg) tg.value=''; return; }
  sl.disabled=false;
  if(document.activeElement!==tg) tg.value=(e.price*(1+C.move/100)).toFixed(2);
  if(!fin(C.amt) || C.amt<=0){ ent.textContent='Type an amount above 0.'; return; }
  var r=whatIf(e.price, f.ibkr.bid, C.amt, C.move);
  if(!r){ ent.textContent='This move cannot be worked out.'; return; }
  if(r.shares===0){ ent.textContent='One share costs '+usd(r.one)+', which is more than '+usd(C.amt)+'. Raise the amount.'; return; }
  var ek={own:'You use your own price, '+e.price.toFixed(2)+(me?' (the '+(me.kind==='ask'?'ask':(me.kind==='close'?'close':'last price'))+' is '+me.price.toFixed(2)+')':'')+'.', ask:'You pay the ask, '+e.price.toFixed(2)+'.', last:'There is no ask in this refresh, so the last price '+e.price.toFixed(2)+' is used.', close:'This is a close with no trade yet today, so the real ask may differ. The price used is '+e.price.toFixed(2)+'.'}[e.kind];
  ent.innerHTML='<b class="mono">'+esc(f.symbol)+'</b> · '+ek+' <b class="mono">'+r.shares+'</b> share'+(r.shares===1?'':'s')+' = <b class="mono">'+usd(r.spent)+'</b>'+(r.left>=0.005?' ('+usd(r.left)+' left over)':'')+'.';
  var pn=r.pl>0.005?'up':(r.pl<-0.005?'down':'');
  out.innerHTML='<div class="cbox"><span>If the price moves</span><b>'+sp(C.move)+'</b><span>to '+r.price.toFixed(2)+' a share</span></div>'
    +'<div class="cbox"><span>Your position becomes</span><b>'+usd(r.value)+'</b><span>from '+usd(r.spent)+'</span></div>'
    +'<div class="cbox '+pn+'"><span>'+(pn==='up'?'Profit':(pn==='down'?'Loss':'Profit or loss'))+'</span><b>'+(pn==='up'?'▲ ':(pn==='down'?'▼ ':''))+usd(r.pl)+'</b><span>'+sp(r.plPct,2)+' of what you put in</span></div>';
  var pos=function(v){ return 'calc(11px + (100% - 22px) * '+((v+R)/(2*R)).toFixed(5)+')'; };
  var m=Math.max(-R,Math.min(R,C.move)), lo=Math.min(0,m), hi=Math.max(0,m);
  fill.className='fill '+(m>0?'up':(m<0?'down':'')); fill.style.left=pos(lo); fill.style.width='calc((100% - 22px) * '+((hi-lo)/(2*R)).toFixed(5)+')';
  var mk='', lg='', add=function(v,txt,cls){ var shown=false; [v,-v].forEach(function(x){ if(Math.abs(x)<=R*0.9){ shown=true; mk+='<div class="mk '+cls+'" style="left:'+pos(x)+'"></div>'; } }); if(shown) lg+='<span class="lg '+cls+'">┆ '+txt+' ±'+v.toFixed(1)+'%</span>'; };
  if(f.sta.state==='ok' && fin(f.sta.fund_usual)) add(f.sta.fund_usual,'usual day','');
  if(fin(f.ibkr.iv_daily_pct)) add(f.ibkr.iv_daily_pct,'options expect','o');
  var scm=stopCase(e.price, f.ibkr.bid, C.amt, C.stop); if(scm && Math.abs(scm.move)<=R){ mk+='<div class="mk s" style="left:'+pos(scm.move)+'"></div>'; lg+='<span class="lg s">┃ your stop '+sp(scm.move,1)+'</span>'; }
  marks.innerHTML=mk+(lg?'<div class="lgs">'+lg+'</div>':'');
  var nb=function(txt,mm,abs){ return '<button type="button" class="btn" data-m="'+mm+'"'+(abs?' data-abs="1"':'')+'>'+txt+'</button>'; };
  nudge.innerHTML=[-5,-1,-0.5].map(function(x){ return nb(sp(x,x%1?1:0),x); }).join('')+nb('0%',0,1)+[0.5,1,5].map(function(x){ return nb(sp(x,x%1?1:0),x); }).join('')
    +((f.sta.state==='ok'&&fin(f.sta.fund_usual))?nb('usual day '+sp(-f.sta.fund_usual),-Math.round(f.sta.fund_usual*10)/10,1)+nb('usual day '+sp(f.sta.fund_usual),Math.round(f.sta.fund_usual*10)/10,1):'');
  nudge.querySelectorAll('[data-m]').forEach(function(b){ b.onclick=function(){ var v=parseFloat(b.getAttribute('data-m')); setMove(b.getAttribute('data-abs')?v:C.move+v); }; });
  el('c-range').querySelectorAll('[data-range]').forEach(function(b){ b.onclick=function(){ C.range=parseInt(b.getAttribute('data-range'),10); if(Math.abs(C.move)>C.range) C.move=Math.round((C.move<0?-1:1)*C.range*10)/10; calcRender(); }; });
  facts.innerHTML=calcFacts(f,r,e);
  var rows=LADDER.filter(function(x){ return Math.abs(x)<=R; }).map(function(x){ return {m:x, w:whatIf(e.price,f.ibkr.bid,C.amt,x)}; }).filter(function(o){ return o.w; });
  var mx=Math.max.apply(null,rows.map(function(o){ return Math.abs(o.w.pl); }).concat([1e-9]));
  lad.innerHTML=rows.map(function(o){ var wd=(Math.abs(o.w.pl)/mx*50).toFixed(1);
    return '<button type="button" class="lrow'+(Math.abs(o.m-C.move)<1e-9?' cur':'')+'" data-m="'+o.m+'"><span class="lm '+(o.m>0?'pos':'neg')+'">'+sp(o.m,0)+'</span><span class="lbar" aria-hidden="true"><i class="'+(o.w.pl>=0?'p':'n')+'" style="width:'+wd+'%"></i></span><span class="lpl '+(o.w.pl>=0?'pos':'neg')+'">'+(o.w.pl>=0?'▲ ':'▼ ')+usd(o.w.pl)+'</span><span class="lpx">to '+o.w.price.toFixed(2)+'</span></button>'; }).join('');
  lad.querySelectorAll('[data-m]').forEach(function(b){ b.onclick=function(){ setMove(parseFloat(b.getAttribute('data-m'))); }; });
}
function calcOptions(){
  var sel=document.getElementById('c-fund'), h='';
  F.forEach(function(f){ var e=entryOf(f.ibkr), c=f.ibkr.change_pct;
    h+='<option value="'+esc(f.symbol)+'">'+esc(f.symbol)+' · '+(e?e.price.toFixed(2):'no price')+(fin(c)?' ('+sp(c,2)+' today)':'')+'</option>'; });
  sel.innerHTML=h; if(C.sym) sel.value=C.sym;
}
function calcInit(){
  var sel=document.getElementById('c-fund');
  var first=F.filter(function(f){ return entryOf(f.ibkr); })[0]; C.sym=first?first.symbol:null;
  calcOptions();
  sel.onchange=function(){ C.sym=sel.value; resetOwn(); calcRender(); };
  document.getElementById('c-own').oninput=function(){ var v=parseFloat(this.value); C.own=(isFinite(v)&&v>0&&v<=1e7)?v:null; calcRender(); };
  document.getElementById('c-stop').oninput=function(){ var v=parseFloat(this.value); C.stop=(isFinite(v)&&v>0&&v<=1e7)?v:null; calcRender(); };
  document.getElementById('c-target').oninput=function(){ var v=parseFloat(this.value), f=curFund(), e=f?chooseEntry(f.ibkr,C.own):null; if(isFinite(v)&&v>0&&e) setMove((v/e.price-1)*100); };
  document.getElementById('c-amt').oninput=function(){ var v=parseFloat(this.value); C.amt=(isFinite(v)&&v>0&&v<=1e9)?v:NaN; calcRender(); };
  document.getElementById('c-move').oninput=function(){ setMove(parseFloat(this.value)); };
  document.getElementById('c-movein').oninput=function(){ var v=parseFloat(this.value); if(isFinite(v)) setMove(v); };
}
function resetOwn(){ C.own=null; C.stop=null; ['c-own','c-stop'].forEach(function(id){ var o=document.getElementById(id); if(o) o.value=''; }); }
function showTab(t){
  ['board','calc'].forEach(function(n){
    var on=(n===t); document.getElementById('tab-'+n).hidden=!on; document.getElementById('tabb-'+n).setAttribute('aria-selected', String(on)); });
  if(t==='calc') calcRender();
}
function goCalc(sym){ C.sym=sym; resetOwn(); var sel=document.getElementById('c-fund'); if(sel) sel.value=sym; showTab('calc'); window.scrollTo(0,0); }
function controls(){
  var s=document.getElementById('sorts'), l=document.getElementById('lists'), rf=document.getElementById('rulesf');
  [[false,'Any'],[true,'All 4 met '+(DATA.all_four||[]).length]].forEach(function(o){
    var b=document.createElement('button'); b.type='button'; b.className='btn'; b.textContent=o[1]; b.setAttribute('aria-pressed', String(a4Only===o[0]));
    b.onclick=function(){ a4Only=o[0]; rf.querySelectorAll('.btn').forEach(function(x){ x.setAttribute('aria-pressed','false'); }); b.setAttribute('aria-pressed','true'); render(); }; rf.appendChild(b); });
  var mf=document.getElementById('movef');
  [[false,'Any'],[true,'More than expected']].forEach(function(o){
    var b=document.createElement('button'); b.type='button'; b.className='btn'; b.textContent=o[0]?'':'Any'; if(o[0]) b.id='moreb'; b.setAttribute('aria-pressed', String(moreOnly===o[0]));
    b.onclick=function(){ moreOnly=o[0]; mf.querySelectorAll('.btn').forEach(function(x){ x.setAttribute('aria-pressed','false'); }); b.setAttribute('aria-pressed','true'); render(); }; mf.appendChild(b); });
  paintMoreBtn();
  [['rules','Rules met'],['calm','Calmest'],['spread','Tightest gap'],['move','Biggest day move'],['order','Watchlist order']].forEach(function(o){
    var b=document.createElement('button'); b.type='button'; b.className='btn'; b.textContent=o[1]; b.setAttribute('aria-pressed', String(sortKey===o[0]));
    b.onclick=function(){ sortKey=o[0]; s.querySelectorAll('.btn').forEach(function(x){ x.setAttribute('aria-pressed','false'); }); b.setAttribute('aria-pressed','true'); render(); }; s.appendChild(b); });
  [['ALL','All '+F.length]].concat((DATA.lists||[]).map(function(n){ return [n, n.replace(/_/g,' ')+' '+F.filter(function(f){return f.list===n;}).length]; })).forEach(function(o){
    var b=document.createElement('button'); b.type='button'; b.className='btn'+(o[0]==='ALL'?'':' ldot'); if(o[0]!=='ALL') b.style.setProperty('--c', lc(o[0])); b.textContent=o[1]; b.setAttribute('aria-pressed', String(listSel===o[0]));
    b.onclick=function(){ listSel=o[0]; l.querySelectorAll('.btn').forEach(function(x){ x.setAttribute('aria-pressed','false'); }); b.setAttribute('aria-pressed','true'); render(); }; l.appendChild(b); });
}
function closedNow(){ return !!(DATA.market_closed || DATA.regular_hours===false); }
function paintMoreBtn(){ var b=document.getElementById('moreb'); if(b) b.textContent='More than expected '+movedMoreJ(F).length; }
var MCP=null, rBusy=false;
function builtAt(){ return new Date(DATA.generated_epoch*1000).toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZone:'America/New_York'})+' ET'; }
function paintTop(){
  document.getElementById('eyebrow').textContent='STA + IBKR · '+F.length+' leveraged funds · built '+builtAt()+(DATA.refreshed_epoch?' · quotes refreshed '+when(DATA.refreshed_epoch):'');
  document.getElementById('sentence').textContent=DATA.summary;
  var up=F.filter(function(f){return fin(f.ibkr.change_pct)&&f.ibkr.change_pct>0;}).length, dn=F.filter(function(f){return fin(f.ibkr.change_pct)&&f.ibkr.change_pct<0;}).length;
  var have=F.filter(function(f){return f.sta.state==='ok'&&f.sta.rules_met!=null&&f.sta.rules_unknown!==f.sta.rules_total;}), hit=have.filter(function(f){return f.sta.rules_met>=DATA.rules_line;}).length;
  var mv=F.filter(function(f){return fin(f.ibkr.change_pct);}).sort(function(a,b){return Math.abs(b.ibkr.change_pct)-Math.abs(a.ibkr.change_pct);})[0];
  var a4n=(DATA.all_four||[]).length;
  document.getElementById('sentenceM').textContent=movedLineJ(F, closedNow()); paintMoreBtn();
  document.getElementById('sentence4').textContent = have.length ? (a4n ? a4n+' of '+have.length+' funds meet all 4 of your trend rules: '+DATA.all_four.join(', ')+'.' : '0 of '+have.length+' funds meet all 4 of your trend rules.') : '';
  document.getElementById('tiles').innerHTML='<div class="tile up"><b>'+up+'</b><span>funds up today</span></div><div class="tile down"><b>'+dn+'</b><span>funds down today</span></div>'
    +'<div class="tile rules"><b>'+hit+' of '+have.length+'</b><span>meet '+DATA.rules_line+'+ of your 4 trend rules</span></div>'
    +'<div class="tile all4"><b>'+a4n+' of '+have.length+'</b><span>meet all 4 trend rules'+(a4n?': '+esc(DATA.all_four.join(', ')):'')+'</span></div>'
    +'<div class="tile move"><b>'+(mv?esc(mv.symbol):'—')+'</b><span>'+(mv?'biggest move today: '+(mv.ibkr.change_pct>0?'+':MINUS)+Math.abs(mv.ibkr.change_pct).toFixed(2)+'%':'no day moves')+'</span></div>';
  var h='', nq=DATA.newest_ts;
  if(DATA.market_closed || DATA.regular_hours===false) h+='<div class="banner">The market is closed: these are closing quotes from the last session'+(fin(nq)?' (newest trade '+when(nq)+')':'')+'. Bid-ask gaps are wider than during the day.</div>';
  else if(fin(nq)) h+='<div class="asof">Quotes as of '+when(nq)+'. They change only when you press Refresh or the skill is run again.</div>';
  var ck=DATA.checks||{items:[],summary:[],quotes:0};
  if(ck.items.length) h+='<div class="banner"><b>Data checks flagged '+ck.items.length+(ck.items.length===1?' item':' items')+':</b><ul>'+ck.items.map(function(x){ return '<li><b>'+esc(x.who)+'</b>: '+esc(x.text)+'</li>'; }).join('')+'</ul></div>';
  else if(ck.quotes) h+='<div class="dqok">✓ Data checks: '+ck.quotes+' quotes checked, nothing flagged. The list of checks is at the bottom.</div>';
  var anyIv=F.some(function(f){ return fin(f.ibkr.iv_daily_pct); });
  if(anyIv) (DATA.lists||[]).forEach(function(n){ var fs=F.filter(function(f){ return f.list===n; }); if(fs.length && !fs.some(function(f){ return fin(f.ibkr.iv_daily_pct); })) h+='<div class="banner">IBKR sent no options numbers for <b>'+esc(n.replace(/_/g,' '))+'</b> ('+fs.length+' funds), while other lists have them. This may be a gap in the quote and not funds without options. These funds are left out of the “moved” line.</div>'; });
  if(DATA.sta_down) h+='<div class="banner">STA did not answer, so trend, swing and drag are missing. Start the backend and rebuild this page.</div>';
  document.getElementById('banners').innerHTML=h;
}
function paintFoot(){
  var ck=DATA.checks||{items:[],summary:[],quotes:0};
  var ts=F.map(function(f){return f.ibkr.ts;}).filter(fin), newest=ts.length?Math.max.apply(null,ts):null;
  document.getElementById('foot').innerHTML=
    '<p>Trend rules describe the underlying’s direction over weeks. They do not say how far a fund can move in one day: a fund can jump while it meets 0 of 4.</p>'
    +'<p>Trend rules (your Reddit notes, not tested by STA): price above a rising 50-day, 20-day above 50-day, ADX above 25 with +DI above −DI, price above 200-day. They are measured on the underlying (the thing the fund copies), from STA’s saved daily bars. The line in the sentence at the top ('+DATA.rules_line+' of 4) is a display line, not a signal.</p>'
    +'<p>Swing = the typical size of a daily move over the last 20 sessions. The ruler compares it with every 20-session stretch in the underlying’s saved history (grey tick = the usual). Drag = what a daily-resetting fund loses against a smooth path if swings stay like that, over the hold shown; a rough estimate that ignores fees.</p>'
    +'<p>The gold “× expected” mark and the line at the top: the day move divided by the daily swing the fund’s own options imply (about one normal day, so 1.0× is an ordinary day). A fund is marked when that is '+DATA.params.more_at+'× or more. Multiples are rounded down to one decimal, so a fund is marked exactly when its shown multiple reaches '+DATA.params.more_at+'×. It needs a day move and an options number of at least '+DATA.params.iv_floor+'% a day, so funds without a usable options number are never marked, and a missing mark says nothing about how the fund moved. The options number is the market’s expectation, not a forecast, and early in the session a move is still small. After the close the line says “in the last session”. Open a row to see the move against both the options number and the fund’s usual swing.</p>'
    +'<p>Data checks run on every refresh: '+(ck.summary||[]).map(function(c){ return esc(c.label)+' ('+c.ran+' of '+ck.quotes+' quotes had the data, '+c.flagged+' flagged)'; }).join('; ')+'. A check that could not run is not a pass.</p>'
    +'<p>Options expect = the options market’s own expected daily move for the fund (IBKR), shown only for funds that have options. Last 20 sessions = the fund’s own daily swing over the last 20 sessions (STA). Prices, bid-ask gap and volume are IBKR'+(newest?' (newest trade '+when(newest)+')':'')+'. The Refresh button updates only IBKR numbers and the data checks; trend rules, swing, drag and recovery stay as built ('+builtAt()+'). Facts only: nothing here says buy or sell.</p>';
}
function setR(html, cls){ var el=document.getElementById('rstate'); el.className='rstate'+(cls?' '+cls:''); el.innerHTML=html; }
function errText(e){
  var c=e && e.code;
  if(c==='needs_reauth') return 'IBKR needs to be reconnected: claude.ai Settings → Connectors.';
  if(c==='server_not_connected') return 'The IBKR connector is not added to your account: add it in claude.ai Settings → Connectors.';
  if(c==='selection_required') return 'You have more than one IBKR connector: choose one when claude.ai asks.';
  if(c==='approval_required' || c==='consent_required' || c==='not_in_manifest' || c==='not_granted') return 'This page is not allowed to read IBKR yet. Press Refresh again and choose Allow.';
  if(c==='blocked_by_policy') return 'Your organisation blocks this IBKR call.';
  if(c==='server_unavailable' || c==='rate_limited' || c==='upstream_error') return 'IBKR did not answer (usually temporary). Try again in a minute.';
  if(c==='cancelled') return 'The request took too long and was stopped. Try again.';
  if(c==='tool_error') return 'IBKR reported an error: '+esc(String((e&&e.message)||'').slice(0,140));
  if(c==='capability_disabled' || c==='capability_removed') return 'Live refresh is not available in this view.';
  return 'Refresh failed ('+esc(c||'unknown')+').';
}
function conidEx(c){ c=String(c||''); return c ? (c.indexOf('@')>=0 ? c : c+'@SMART') : null; }
function snapPayload(res){ var p=res && res.payload; if(typeof p==='string'){ try{ p=JSON.parse(p); }catch(_){ p=null; } } return (p && typeof p==='object' && !Array.isArray(p)) ? p : null; }
function sleep(ms){ return new Promise(function(r){ setTimeout(r, ms); }); }
function snapCall(ids){
  var go=function(){ return MCP.callTool(DATA.ibkr_server, DATA.ibkr_tool, {contract_id_exs:ids, market_data_names:DATA.fields}, {cache:false, signal:(typeof AbortSignal!=='undefined'&&AbortSignal.timeout)?AbortSignal.timeout(90000):undefined}); };
  return go().catch(function(e){
    if(e && e.retryable===true){ return sleep(Math.min(10000, Math.max(e.retryAfterMs||0, 1200+Math.random()*1200))).then(go); }   // at most one retry, reads only
    throw e;
  });
}
function applyQuotes(batches){
  var updated=0, failed=[], unmatched=0;
  batches.forEach(function(b){
    if(b.error){ failed.push(b.error); return; }
    b.items.forEach(function(it){
      var entry=b.payload[it.k];
      if(!entry || typeof entry!=='object'){ unmatched++; return; }
      var q=parseSnap(entry);
      if(q.last===null){ unmatched++; return; }          // an empty answer never wipes the old price
      updated++;
      if(it.funds) it.funds.forEach(function(f){ f.ibkr=q; }); else DATA.cq[it.ca]=q;     // every row that shares this contract id gets the quote
    });
  });
  F.forEach(function(f){ if(f.ca && DATA.cq[f.ca.ticker]) f.ca.quote=DATA.cq[f.ca.ticker]; });
  return {updated:updated, failed:failed, unmatched:unmatched};
}
function afterRefresh(){
  var ts=F.map(function(f){return f.ibkr.ts;}).filter(fin), now=Math.floor(Date.now()/1000);
  DATA.newest_ts=ts.length?Math.max.apply(null,ts):null; DATA.refreshed_epoch=now;
  DATA.regular_hours=regularHoursJ(now); DATA.market_closed=marketClosedJ(F,now);
  DATA.checks=runChecksJ(F, DATA.cq, DATA.newest_ts, DATA.regular_hours);
  paintTop(); paintFoot(); render(); calcOptions(); calcRender();
}
function refreshItems(){
  var items=[], seen={};
  F.forEach(function(f){ var k=conidEx(f.conid); if(!k) return; if(seen[k]) seen[k].funds.push(f); else { seen[k]={k:k, funds:[f]}; items.push(seen[k]); } });
  Object.keys(DATA.ca_conids||{}).forEach(function(t){ var k=conidEx(DATA.ca_conids[t]); if(k && !seen[k]){ seen[k]={k:k, ca:t}; items.push(seen[k]); } });
  return items;
}
function doRefresh(){
  if(!MCP || rBusy) return;
  var items=refreshItems();
  if(!items.length){ setR('There are no contract ids in this page to refresh.', 'warn'); return; }
  rBusy=true; document.getElementById('refresh').disabled=true; setR('Fetching '+items.length+' quotes from IBKR…','');
  var chunks=[]; for(var i=0;i<items.length;i+=(P.chunk||20)) chunks.push(items.slice(i,i+(P.chunk||20)));
  Promise.all(chunks.map(function(ch){
    return snapCall(ch.map(function(it){ return it.k; })).then(function(res){
      var p=snapPayload(res); return p ? {items:ch, payload:p} : {items:ch, error:{code:'upstream_error', message:'unreadable answer'}};
    }, function(e){ return {items:ch, error:e||{code:'upstream_error'}}; });
  })).then(function(batches){
    var r=applyQuotes(batches), total=items.length;
    if(r.updated>0) afterRefresh();
    var msgs=[], seenM={};
    r.failed.forEach(function(e){ var m=errText(e); if(!seenM[m]){ seenM[m]=1; msgs.push(m); } });
    var base=r.updated>0 ? 'Refreshed '+when(Math.floor(Date.now()/1000))+': '+r.updated+' of '+total+' quotes updated.' : 'No quotes were updated.';
    if(r.unmatched) base+=' '+r.unmatched+' had no price in the answer and kept their old price.';
    setR(base+(msgs.length?' '+msgs.join(' '):'')+(r.updated>0?' Trend rules, swing and drag are still from the build at '+builtAt()+'.':''), (msgs.length||r.unmatched||r.updated===0)?'warn':'ok');
  }).catch(function(e){ setR(errText(e),'warn'); }).then(function(){ rBusy=false; document.getElementById('refresh').disabled=false; });
}
function refreshInit(){
  var btn=document.getElementById('refresh');
  btn.onclick=doRefresh;
  var noLive=function(why){ btn.disabled=true; setR(why+' To update the numbers, ask Claude to run /leveraged-board. Quotes on this page are from '+(fin(DATA.newest_ts)?when(DATA.newest_ts):'the last build')+'.','warn'); };
  if(typeof window.claude==='undefined' || !window.claude || typeof window.claude.use!=='function'){ noLive('Live refresh works only when this page is open in claude.ai.'); return; }
  window.claude.use('mcp').then(function(m){
    if(!m){ noLive('Live refresh is not available in this view (it needs your IBKR connector).'); return; }
    MCP=m; btn.disabled=false;
    setR('Quotes are from '+(fin(DATA.newest_ts)?when(DATA.newest_ts):'the last build')+'. Press Refresh to fetch new prices from your IBKR account (read-only). The first press asks you to allow it.','');
  }, function(){ noLive('Live refresh is not available in this view.'); });
}
(function init(){
  paintTop(); paintFoot();
  controls(); render(); calcInit();
  document.querySelectorAll('.tab').forEach(function(b){ b.onclick=function(){ showTab(b.getAttribute('data-tab')); }; });
  document.getElementById('rows').addEventListener('click', function(e){ var b=e.target.closest ? e.target.closest('[data-calc]') : null; if(b) goCalc(b.getAttribute('data-calc')); });
  refreshInit();
})();
</script>
'''


def input_epoch(inp, path):
    """When the quotes were taken: the input's own generated_epoch if it has one, else the input file's modification time (the skill writes the file just before building). A rebuild from an old file then says its quotes are old, instead of stamping the rebuild time on them."""
    g = num(inp.get('generated_epoch')) if isinstance(inp, dict) else None
    return g if g is not None else os.path.getmtime(path)


def main(argv):
    if len(argv) < 3:
        print('usage: build_board.py IN.json OUT.html [--sta URL]', file=sys.stderr)
        return 2
    base = argv[argv.index('--sta') + 1] if '--sta' in argv else 'http://localhost:5001'
    with open(argv[1], encoding='utf-8') as fh:
        inp = json.load(fh)
    inp['generated_epoch'] = input_epoch(inp, argv[1])
    data = assemble(inp, base)
    with open(argv[2], 'w', encoding='utf-8') as fh:
        fh.write(render(data))
    ok = sum(1 for f in data['funds'] if f['sta']['state'] == 'ok')
    print(f'{len(data["funds"])} funds, {ok} with STA data; {data["summary"]}')
    ck = data['checks']
    print(f'data checks: {len(ck["items"])} flagged across {ck["quotes"]} quotes' + ''.join(f'\n  FLAG {i["who"]}: {i["text"]}' for i in ck['items']))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
