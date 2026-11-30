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
    last = e.get('last') or {}
    chg = e.get('change') or {}
    ba = e.get('bid-ask') or {}
    iv = e.get('implied-vol-underlying') or {}
    vol = e.get('volume') or {}
    lp, bb_, aa_ = num(last.get('price')), num(ba.get('bid')), num(ba.get('ask'))
    outside = bool(lp is not None and bb_ is not None and aa_ is not None and 0 < bb_ <= aa_ and not last.get('is_close') and max(bb_ - lp, lp - aa_) > (aa_ - bb_) + 0.005)
    d_iv = num(iv.get('daily_iv')) if iv.get('is_valid', True) else None
    a_iv = num(iv.get('annual_iv')) if iv.get('is_valid', True) else None
    return {
        'last': num(last.get('price')), 'ts': num(last.get('ts')), 'is_close': bool(last.get('is_close')), 'last_outside': outside,
        'change_pct': num(chg.get('change_pct')),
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
        'drag_pct': num(dg.get('percent')), 'hold': num(payload.get('hold_sessions')) or 15,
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
    cq = {}                                   # Canadian look-alike quotes by ticker, from the skill's 'canada' list (not fund rows)
    for c in inp.get('canada') or []:
        if isinstance(c, dict) and c.get('ticker'):
            cq[str(c['ticker']).upper()] = parse_snapshot(c.get('snapshot'))
    gen = num(inp.get('generated_epoch')) or time.time()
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
    return {'generated_epoch': gen, 'newest_ts': max(tss) if tss else None, 'regular_hours': regular_hours(gen), 'funds': funds, 'summary': summary_line(funds), 'market_closed': market_closed(funds, gen),
            'sta_down': sta_down, 'rules_line': RULES_LINE, 'ca_checked': ca_checked, 'lists': [l.get('name') for l in inp.get('lists') or []]}


def render(data):
    blob = json.dumps(data, allow_nan=False).replace('</', '<\\/')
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
.tiles{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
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
@media (max-width:820px){
  .colhead{display:none}
  .tiles{grid-template-columns:repeat(2,minmax(0,1fr))}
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
    <div class="tiles" id="tiles"></div>
    <div id="banners" class="top"></div>
  </div>

  <div class="panel">
    <h2>Where your funds sit</h2>
    <p class="hint">Across: how many of your 4 trend rules the underlying meets. Up: how wild its swing is against its own last 2 years. Dot colour is today’s move: green up, red down. Calm and rules met is the bottom right. Tap a dot to open its row.</p>
    <svg id="plot" viewBox="0 0 760 430" role="img" aria-label="Each fund by trend rules met and swing rank" style="width:100%;height:auto;display:block"></svg>
    <p class="hint" id="unplotted" style="margin-top:6px"></p>
  </div>

  <div class="panel">
    <div class="ctl">
      <div class="grp" id="sorts"><span class="lbl">Sort</span></div>
      <div class="grp" id="lists"><span class="lbl">Show</span></div>
    </div>
  </div>

  <div class="colhead" aria-hidden="true">
    <span>Fund</span><span>Price today</span><span>Trend rules</span><span>Swing of the underlying</span><span>Drag</span><span>Options expect / moved</span><span>Getting in and out</span>
  </div>
  <div class="rows" id="rows"></div>

  <div class="foot" id="foot"></div>
</div>

<script>
var DATA = __DATA__;
var F = DATA.funds, sortKey = 'rules', listSel = 'ALL', selSym = null, openSym = {};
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
  return '<span class="big">'+s.rules_met+' of '+s.rules_total+'</span>'+squares(s)+(s.rules_unknown?'<small>'+s.rules_unknown+' unknown</small>':'<small>'+esc(s.underlying)+' rules met</small>');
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
  return a+' <span class="dash">/</span> '+b+'<small>'+(fin(i.iv_daily_pct)?'a day: options market / last 20 sessions':'no options on this fund')+'</small>';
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
  var h='<span class="big">'+i.last.toFixed(2)+'</span>'+chip(f), s=f.sta;
  if(s.state==='ok' && fin(s.fund_usual)){ var m=fin(i.change_pct)?Math.abs(i.change_pct)/s.fund_usual:null; h+='<small>usual swing '+p1(s.fund_usual)+' a day'+(m!=null?' · today '+m.toFixed(1)+'×':'')+'</small>'; }
  if(i.last_outside) h+='<small style="color:var(--warn)">last trade is well outside the bid-ask: read bid and ask</small>';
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
  if(s.state==='ok'){
    if(s.checklist.length){ h+='<ul>'; s.checklist.forEach(function(c){ h+='<li class="'+(c.met===true?'y':(c.met===null?'u':'n'))+'"><span class="g" aria-hidden="true">'+(c.met===true?'✓':(c.met===null?'?':'✕'))+'</span><span>'+esc(c.label)+'<span style="position:absolute;left:-9999px">: '+(c.met===true?'met':c.met===null?'unknown':'not met')+'</span></span></li>'; }); h+='</ul>'; }
    if(s.recovery){ var r=s.recovery, nm={20:'20-day high',60:'60-day high',252:'1-year high'}[r.window]||'recent high';
      h+='<p>Back to <b class="mono">'+r.level.toFixed(2)+'</b> ('+nm+'): fund <b class="mono">+'+r.gain_pct.toFixed(0)+'%</b>'+(fin(r.smooth)?' → '+esc(s.underlying||'underlying')+' <b class="mono">+'+r.smooth.toFixed(0)+'%</b> on a smooth path'+(fin(r.drag)?', <b class="mono">+'+r.drag.toFixed(0)+'%</b> with drag':''):'')+'.</p>'; }
    else h+='<p class="muted">No higher recent close to recover to, or no recovery data.</p>';
    if(fin(s.range_pct)) h+='<p class="muted">Typical daily high-to-low range: '+p1(s.range_pct)+'.</p>';
    (s.notes||[]).forEach(function(n){ h+='<p class="muted">'+esc(n)+'.</p>'; });
    if(s.und_error) h+='<p class="muted">'+esc(s.underlying)+' prices could not be loaded ('+esc(s.und_error)+').</p>';
  } else h+='<p class="muted">STA has no leveraged-fund facts for '+esc(f.sta_ticker)+' right now.</p>';
  var i=f.ibkr, t=when(i.ts);
  h+='<p class="muted">IBKR: bid '+(fin(i.bid)?i.bid.toFixed(2):'—')+', ask '+(fin(i.ask)?i.ask.toFixed(2):'—')+(t?', last trade '+t:'')+(i.last_outside?', bid-ask midpoint '+((i.bid+i.ask)/2).toFixed(2)+' (the last trade is well outside the bid-ask)':'')+'. STA ticker: '+esc(f.sta_ticker)+'.</p>';
  h+=caDetail(f);
  return h;
}
function sorted(){
  var a=F.filter(function(f){ return listSel==='ALL' || f.list===listSel; });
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
  return sorted().map(function(f){
    var k=key(f), open=!!openSym[k], ok=f.sta.state==='ok', sub=ok?(f.sta.underlying?'of '+f.sta.underlying:'no underlying matched'):'';
    return '<div class="row'+(selSym===k?' sel':'')+' '+dirOf(f)+'" id="row-'+esc(k)+'"><button type="button" class="hd" aria-expanded="'+open+'" aria-controls="det-'+esc(k)+'" data-k="'+esc(k)+'">'
      +'<span class="cell" data-l="Fund"><span class="sym">'+esc(f.symbol)+'</span>'+(ok&&f.sta.multiple?'<span class="mult">'+f.sta.multiple+'x</span>':'')+'<span class="sub" style="display:block">'+esc(sub)+'</span><span class="tag" style="--c:'+lc(f.list)+'">'+esc(f.list.replace(/_/g,' '))+'</span>'+caLine(f)+'</span>'
      +'<span class="cell" data-l="Price today">'+priceCell(f)+'</span>'
      +'<span class="cell" data-l="Trend rules">'+rulesCell(f)+'</span>'
      +'<span class="cell" data-l="Swing of the underlying">'+swingCell(f)+'</span>'
      +'<span class="cell" data-l="Drag">'+dragCell(f)+'</span>'
      +'<span class="cell" data-l="Options expect / moved">'+ivCell(f)+'</span>'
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
  [0,25,50,75,100].forEach(function(v){ g+='<line x1="'+L+'" x2="'+(W-R)+'" y1="'+sy(v)+'" y2="'+sy(v)+'" stroke="var(--line)" stroke-dasharray="2 4"/><text x="'+(L-6)+'" y="'+(sy(v)+4)+'" text-anchor="end">'+(v===0?'calmest':v===100?'wildest':v+'%')+'</text>'; });
  [0,1,2,3,4].forEach(function(v){ g+='<text x="'+sx(v)+'" y="'+(H-22)+'" text-anchor="middle">'+v+' of 4</text>'; });
  g+='<text x="'+(L+pw/2)+'" y="'+(H-6)+'" text-anchor="middle">trend rules met by the underlying →</text>';
  pts.forEach(function(p){ var cx=sx(p.x)+p.dx, cy=sy(p.y); g+='<circle class="dot '+p.d+(selSym===p.k?' sel':'')+'" data-k="'+esc(p.k)+'" cx="'+cx.toFixed(1)+'" cy="'+cy.toFixed(1)+'" r="'+R_+'" tabindex="0" role="button" aria-label="'+esc(p.sym)+': '+p.x+' of 4 rules, swing rank '+Math.floor(p.y)+'%"><title>'+esc(p.sym)+' · '+p.x+' of 4 rules · wilder than '+Math.floor(p.y)+'%</title></circle><text class="dl" x="'+cx.toFixed(1)+'" y="'+(cy+2.6).toFixed(1)+'" text-anchor="middle">'+esc(p.sym.slice(0,5))+'</text>'; });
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
function controls(){
  var s=document.getElementById('sorts'), l=document.getElementById('lists');
  [['rules','Rules met'],['calm','Calmest'],['spread','Tightest gap'],['move','Biggest day move'],['order','Watchlist order']].forEach(function(o){
    var b=document.createElement('button'); b.type='button'; b.className='btn'; b.textContent=o[1]; b.setAttribute('aria-pressed', String(sortKey===o[0]));
    b.onclick=function(){ sortKey=o[0]; s.querySelectorAll('.btn').forEach(function(x){ x.setAttribute('aria-pressed','false'); }); b.setAttribute('aria-pressed','true'); render(); }; s.appendChild(b); });
  [['ALL','All '+F.length]].concat((DATA.lists||[]).map(function(n){ return [n, n.replace(/_/g,' ')+' '+F.filter(function(f){return f.list===n;}).length]; })).forEach(function(o){
    var b=document.createElement('button'); b.type='button'; b.className='btn'+(o[0]==='ALL'?'':' ldot'); if(o[0]!=='ALL') b.style.setProperty('--c', lc(o[0])); b.textContent=o[1]; b.setAttribute('aria-pressed', String(listSel===o[0]));
    b.onclick=function(){ listSel=o[0]; l.querySelectorAll('.btn').forEach(function(x){ x.setAttribute('aria-pressed','false'); }); b.setAttribute('aria-pressed','true'); render(); }; l.appendChild(b); });
}
(function init(){
  var gen=new Date(DATA.generated_epoch*1000);
  document.getElementById('eyebrow').textContent='STA + IBKR · '+F.length+' leveraged funds · built '+gen.toLocaleString('en-US',{month:'short',day:'numeric',hour:'numeric',minute:'2-digit',timeZone:'America/New_York'})+' ET';
  document.getElementById('sentence').textContent=DATA.summary;
  var up=F.filter(function(f){return fin(f.ibkr.change_pct)&&f.ibkr.change_pct>0;}).length, dn=F.filter(function(f){return fin(f.ibkr.change_pct)&&f.ibkr.change_pct<0;}).length;
  var have=F.filter(function(f){return f.sta.state==='ok'&&f.sta.rules_met!=null&&f.sta.rules_unknown!==f.sta.rules_total;}), hit=have.filter(function(f){return f.sta.rules_met>=DATA.rules_line;}).length;
  var mv=F.filter(function(f){return fin(f.ibkr.change_pct);}).sort(function(a,b){return Math.abs(b.ibkr.change_pct)-Math.abs(a.ibkr.change_pct);})[0];
  document.getElementById('tiles').innerHTML='<div class="tile up"><b>'+up+'</b><span>funds up today</span></div><div class="tile down"><b>'+dn+'</b><span>funds down today</span></div>'
    +'<div class="tile rules"><b>'+hit+' of '+have.length+'</b><span>meet '+DATA.rules_line+'+ of your 4 trend rules</span></div>'
    +'<div class="tile move"><b>'+(mv?esc(mv.symbol):'—')+'</b><span>'+(mv?'biggest move today: '+(mv.ibkr.change_pct>0?'+':MINUS)+Math.abs(mv.ibkr.change_pct).toFixed(2)+'%':'no day moves')+'</span></div>';
  var b=document.getElementById('banners'), h='';
  var nq=DATA.newest_ts;
  if(DATA.market_closed || DATA.regular_hours===false) h+='<div class="banner">The market is closed: these are closing quotes from the last session'+(fin(nq)?' (newest trade '+when(nq)+')':'')+'. Bid-ask gaps are wider than during the day.</div>';
  else if(fin(nq)) h+='<div class="asof">Quotes as of '+when(nq)+'. The page does not update itself.</div>';
  if(DATA.sta_down) h+='<div class="banner">STA did not answer, so trend, swing and drag are missing. Start the backend and rebuild this page.</div>';
  b.innerHTML=h;
  var ts=F.map(function(f){return f.ibkr.ts;}).filter(fin), newest=ts.length?Math.max.apply(null,ts):null;
  document.getElementById('foot').innerHTML=
    '<p>Trend rules describe the underlying’s direction over weeks. They do not say how far a fund can move in one day: a fund can jump while it meets 0 of 4.</p>'
    +'<p>Trend rules (your Reddit notes, not tested by STA): price above a rising 50-day, 20-day above 50-day, ADX above 25 with +DI above −DI, price above 200-day. They are measured on the underlying (the thing the fund copies), from STA’s saved daily bars. The line in the sentence at the top ('+DATA.rules_line+' of 4) is a display line, not a signal.</p>'
    +'<p>Swing = the typical size of a daily move over the last 20 sessions. The ruler compares it with every 20-session stretch in the underlying’s saved history (grey tick = the usual). Drag = what a daily-resetting fund loses against a smooth path if swings stay like that, over the hold shown; a rough estimate that ignores fees.</p>'
    +'<p>Options expect = the options market’s own expected daily move for the fund (IBKR), shown only for funds that have options. Moved = the fund’s own daily swing over the last 20 sessions (STA). Prices, bid-ask gap and volume are IBKR'+(newest?' (newest trade '+when(newest)+')':'')+'. Facts only: nothing here says buy or sell.</p>';
  controls(); render();
})();
</script>
'''


def main(argv):
    if len(argv) < 3:
        print('usage: build_board.py IN.json OUT.html [--sta URL]', file=sys.stderr)
        return 2
    base = argv[argv.index('--sta') + 1] if '--sta' in argv else 'http://localhost:5001'
    data = assemble(json.load(open(argv[1])), base)
    open(argv[2], 'w').write(render(data))
    ok = sum(1 for f in data['funds'] if f['sta']['state'] == 'ok')
    print(f'{len(data["funds"])} funds, {ok} with STA data; {data["summary"]}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
