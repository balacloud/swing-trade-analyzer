#!/usr/bin/env node
/**
 * Sectors tab, normal and rare states in the REAL page (plan docs/claude/design/SECTORS_TAB_FIX_PLAN_DAY140.md).
 * Every backend request about sectors, and every cache clear, is answered here with a planted payload, so nothing
 * touches a provider or the live cache. Run: cd frontend && node scripts/test_sectors_tab_states.js  (:5001 and :3000 up)
 * Exit 1 when any expectation fails.
 */
const puppeteer = require('puppeteer');
const FRONTEND = process.env.STA_FRONTEND || 'http://localhost:3000';
let pass = 0, fail = 0;
const expect = (c, m, d) => { if (c) { pass++; console.log(`ok   ${m}`); } else { fail++; console.log(`FAIL ${m} ${d === undefined ? '' : JSON.stringify(d)}`); } };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const clone = (x) => JSON.parse(JSON.stringify(x));

const ETFS = [['XLV', 'Health Care'], ['XLE', 'Energy'], ['XLP', 'Consumer Staples'], ['XLY', 'Consumer Discretionary'], ['XLF', 'Financials'],
  ['XLB', 'Materials'], ['XLU', 'Utilities'], ['XLRE', 'Real Estate'], ['XLC', 'Communication Services'], ['XLK', 'Technology'], ['XLI', 'Industrials']];
const dates = { asOf: '2026-12-03', finishedAsOf: '2026-12-02', unfinished: true };
const row = (r, i) => ({ rsRatio: r, rsMomentum: 1.5, quadrant: r >= 100 ? 'Leading' : 'Improving',
  tail: [0, 1, 2, 3, 4].map((k) => ({ rs_ratio: r - (4 - k) * 0.2, rs_momentum: 1.5, quadrant: r >= 100 ? 'Leading' : 'Improving' })), ...dates });
const STATUS = { asOf: '2026-12-03', finishedAsOf: '2026-12-02', unfinished: true, unfinishedRows: 14, rows: 14, fetchedAt: '2026-12-03T11:14:27-05:00',
  spyEnds: '2026-12-02', newestFundDate: '2026-12-02', sessionsBehind: 1, behindLevel: 'PASS', savedCopy: [], maybePartial: false };
const sectors = ETFS.map(([etf, name], i) => ({ etf, name, rank: i + 1, price: 100, weekChange: 2.6, monthChange: -1.31, thinHistory: false, ...row(106 - i, i) }));
const ROT = { sectors, rrgVersion: 4, sectorCount: 11, mapping: {}, missing: [], dataStatus: STATUS, timestamp: '2026-12-03T10:14:27',
  size_rotation: [['QQQ', 'Large Cap Growth', 98.1], ['MDY', 'Mid Cap', 98.2], ['IWM', 'Small Cap (R2000)', 96.4]].map(([etf, name, r]) => ({ etf, name, ...row(r) })) };
const cl = (cluster, proxy, r) => ({ cluster, proxy, tickers: ['AAA'], coveredBySector: false, shortHistory: false, weeks: 100, error: null, retryable: false, ...row(r),
  asOf: '2026-12-02', unfinished: false });
const SUB = { clusters: [cl('Semis', 'SMH', 101), cl('Biotech', 'XBI', 99)], rrgVersion: 4, clusterCount: 2, coveredBySectors: [], noProxyClusters: [],
  dataStatus: { ...STATUS, asOf: '2026-12-02', unfinished: false, unfinishedRows: 0, rows: 2 } };

// `control(kind, url)` may take over one request: kind is 'rot', 'sub' or 'clear'. Return null to answer as planted.
async function open(browser, rot, sub, width = 1280, { control = null, visit = true } = {}) {
  const page = await browser.newPage();
  await page.setViewport({ width, height: 900 });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
  await page.setRequestInterception(true);
  page.on('request', (q) => {
    const u = q.url();
    const json = (body, status = 200) => q.respond({ status, contentType: 'application/json', headers: { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*' }, body: JSON.stringify(body) }).catch(() => {});
    const kind = u.endsWith('/api/sectors/rotation') ? 'rot' : u.endsWith('/api/sectors/sub-industry') ? 'sub' : u.includes('/api/cache/clear') ? 'clear' : null;
    if (control && kind && control(kind, u, json) === true) return undefined;
    if (u.endsWith('/api/sectors/rotation')) return json(rot);
    if (u.endsWith('/api/sectors/sub-industry')) return json(sub);
    if (u.includes('/api/sectors/') || u.includes('/api/cache/clear')) return json({ status: 'success' });
    return q.continue();
  });
  await page.goto(FRONTEND, { waitUntil: 'domcontentloaded' });
  await sleep(2000);
  const click = (t) => page.evaluate((text) => { const b = [...document.querySelectorAll('button')].find((x) => x.innerText.includes(text)); if (b) b.click(); return !!b; }, t);
  if (visit) {
    await click('Sectors');
    await page.waitForSelector('[data-testid=rotation-table]', { timeout: 15000 });
  }
  const text = (sel) => page.evaluate((s) => [...document.querySelectorAll(s)].map((e) => e.innerText.replace(/\s+/g, ' ').trim()), sel);
  const openRow = (etf) => page.evaluate((e) => { const b = [...document.querySelectorAll('[data-testid=rotation-table] button[aria-expanded]')].find((x) => x.innerText.includes(e)); b.click(); }, etf);
  const rowText = (etf) => page.evaluate((e) => { const b = [...document.querySelectorAll('[data-testid=rotation-table] button[aria-expanded]')].find((x) => x.innerText.split('\n').includes(e)); return b ? b.parentElement.innerText.replace(/\s+/g, ' ') : null; }, etf);
  return { page, click, text, openRow, rowText, errors, body: () => page.evaluate(() => document.body.innerText) };
}

(async () => {
  const browser = await puppeteer.launch({ headless: 'shell' });
  try {
    for (const width of [1280, 390]) {
      const p = await open(browser, ROT, SUB, width);
      expect((await p.text('[data-testid=sector-data-date]'))[0] === 'Prices to Dec 3, day not finished (fetched Dec 3, 11:14 ET)', `${width}: sector date line`, await p.text('[data-testid=sector-data-date]'));
      expect((await p.text('[data-testid=sector-data-warning]')).length === 0, `${width}: complete list has no warning`, await p.text('[data-testid=sector-data-warning]'));
      const body = await p.body();
      expect(body.includes('11 SPDR sector ETFs') && !body.includes('Last refreshed'), `${width}: header count, no frozen age`);
      await p.openRow('XLV'); await sleep(150);
      expect((await p.rowText('XLV')).includes('1 week +2.6% · 1 month -1.3%'), `${width}: week and month line`, await p.rowText('XLV'));
      await p.click('Sub-Industry Watch'); await sleep(700);
      expect((await p.text('[data-testid=sub-industry-data-date]'))[0] === 'Prices to Dec 2 close (fetched Dec 3, 11:14 ET)', `${width}: sub-industry date line`, await p.text('[data-testid=sub-industry-data-date]'));
      expect((await p.text('[data-testid=sub-industry-data-warning]')).length === 0, `${width}: sub-industry no warning`);
      const wide = await p.page.evaluate(() => { const W = document.documentElement.clientWidth; return [...document.querySelectorAll('[data-testid$=-data] *, [data-testid=rotation-table] *')].filter((e) => e.getBoundingClientRect().right > W + 1).length; });
      expect(wide === 0, `${width}: new lines and tables fit the width`, wide);
      expect(p.errors.length === 0, `${width}: no console errors`, p.errors.slice(0, 3));
      expect((await p.body()).includes('Sectors and cap size: prices from Yahoo · Sub-industry: STA\'s price sources · weekly closes vs SPY · cached per trading day') && !(await p.body()).includes('Data from yfinance'), `${width}: footer names the right sources`);
      await p.page.close();
    }
    // missing sector + missing size fund + an old row + a missing month
    const bad = clone(ROT);
    bad.sectors = bad.sectors.filter((s) => s.etf !== 'XLK');
    bad.sectorCount = 10;
    bad.size_rotation = bad.size_rotation.filter((s) => s.etf !== 'MDY');
    bad.missing = [{ etf: 'XLK', name: 'Technology', group: 'sector', reason: 'no prices returned' }, { etf: 'MDY', name: 'Mid Cap', group: 'size', reason: 'no prices returned' }];
    bad.sectors[1].finishedAsOf = '2026-11-24';
    bad.sectors[0].monthChange = null;
    bad.size_rotation[0].finishedAsOf = '2026-11-24';
    const sub = clone(SUB);
    sub.dataStatus = { ...sub.dataStatus, spyEnds: '2026-11-25', sessionsBehind: 5, behindLevel: 'WARN', savedCopy: ['SPY'], maybePartial: true };
    sub.clusters.push({ cluster: 'Space', proxy: 'UFO', tickers: ['AAA'], coveredBySector: false, error: 'price download failed', retryable: true, rsRatio: null, rsMomentum: null, quadrant: null, tail: null });
    const p = await open(browser, bad, sub);
    const warn = await p.text('[data-testid=sector-data-warning]');
    expect(warn.some((w) => w.includes('Not shown: Technology (XLK), no prices returned; Mid Cap (MDY), no prices returned.')), 'missing funds named', warn);
    expect((await p.body()).includes('10 of 11 SPDR sector ETFs'), 'header says 10 of 11');
    const mdy = await p.text('[data-testid=size-missing-MDY]');
    expect(mdy.length === 1 && mdy[0].includes('no data') && mdy[0].includes('no prices returned'), 'missing size fund keeps its card', mdy);
    expect((await p.body()).match(/Prices only to Nov 24/g)?.length === 2, 'old sector row and old size card are labelled');
    expect((await p.rowText('XLE')).includes('Prices only to Nov 24'), 'the note is on the old row', await p.rowText('XLE'));
    await p.openRow('XLV'); await sleep(150);
    const v = await p.rowText('XLV');
    expect(v.includes('1 week +2.6% · 1 month —') && !v.includes('—%'), 'missing month reads a dash', v);
    await p.click('Sub-Industry Watch'); await sleep(700);
    const sw = await p.text('[data-testid=sub-industry-data-warning]');
    expect(sw.some((w) => w.includes('SPY prices end Nov 25, fund prices go to Dec 2.')), 'SPY lag line', sw);
    expect(sw.some((w) => w.includes('These prices are 5 trading days behind.')), 'days behind line', sw);
    expect(sw.some((w) => w.includes('Saved prices used for SPY: every price source failed. Its last day may be unfinished.')), 'saved copy line', sw);
    expect((await p.body()).includes('price download failed'), 'errored theme shows the plain reason');
    expect(p.errors.length === 0, 'rare states: no console errors', p.errors.slice(0, 3));
    await p.page.close();

    // ---------------------------------------------------------------- Refresh: failures and late answers
    const withStrength = (v) => { const o = clone(ROT); o.sectors[0].rsRatio = v; return o; };
    const subWith = (v) => { const o = clone(SUB); o.clusters[0].rsRatio = v; return o; };
    const has = async (p, v) => (await p.body()).includes(v);
    const pressTabRefresh = (p) => p.page.evaluate(() => { const b = [...document.querySelectorAll('button')].find((x) => x.innerText.trim() === '🔄 Refresh'); if (b) b.click(); return !!b; });
    const tabRefreshEnabled = (p) => p.page.evaluate(() => [...document.querySelectorAll('button')].some((x) => x.innerText.trim() === '🔄 Refresh' && !x.disabled));
    const warning = (p) => p.text('[data-testid=sector-refresh-warning]');
    // A switchable server: `s.rot`/`s.sub` are served now; kinds listed in `s.hold` are kept back until released.
    const server = () => {
      const s = { rot: ROT, sub: SUB, clearFails: false, hold: new Set(), held: [], count: { rot: 0, sub: 0, clear: 0 } };
      s.control = (kind, url, json) => {
        s.count[kind] += 1;
        const market = kind === 'clear' && url.includes('type=market');
        const answer = () => (kind === 'rot' ? json(clone(snapshot.rot)) : kind === 'sub' ? json(clone(snapshot.sub))
          : market && snapshot.clearFails ? json({ error: 'database is locked' }, 500) : json({ status: 'success' }));
        const snapshot = { rot: s.rot, sub: s.sub, clearFails: s.clearFails };
        if (s.hold.has(kind) && (kind !== 'clear' || market)) { s.held.push({ kind, answer, json }); return true; }
        answer();
        return true;
      };
      s.release = async (kind, override) => { const list = s.held.filter((h) => h.kind === kind); s.held = s.held.filter((h) => h.kind !== kind); list.forEach((h) => (override ? h.json(override.body, override.status) : h.answer())); await sleep(500); return list.length; };
      return s;
    };

    { // failed clear is visible; the next good Refresh removes the note
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.clearFails = true; await pressTabRefresh(p); await sleep(700);
      expect((await warning(p))[0]?.includes('Refresh did not work: the saved lists could not be cleared.'), 'failed clear: warning shown', await warning(p));
      expect((await p.text('[data-testid=rotation-table]')).length > 0 && await tabRefreshEnabled(p), 'failed clear: data stays, button usable');
      expect(!(await has(p, 'database is locked')), 'failed clear: no server text on screen');
      s.clearFails = false; await pressTabRefresh(p); await sleep(700);
      expect((await warning(p)).length === 0, 'next good Refresh removes the warning', await warning(p));
      expect(p.errors.every((e) => /500|clear market cache|clearing market cache/i.test(e)), 'failed clear: only the planted failure in the console', p.errors);
      await p.page.close();
    }
    for (const [label, late] of [['late old answer', null], ['late old error', { body: { error: 'old failure' }, status: 500 }]]) {
      // sector list: a tab Refresh is overtaken by Refresh Session
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.rot = withStrength(111.11); s.hold.add('rot'); await pressTabRefresh(p); await sleep(500);
      s.hold.delete('rot'); s.rot = withStrength(122.22); await p.click('Refresh Session'); await sleep(900);
      const n = await s.release('rot', late);
      expect(n > 0 && await has(p, '122.22') && !(await has(p, '111.11')) && !(await has(p, 'Failed to load sector')), `sector list, ${label}: newest stays`, n);
      expect(await tabRefreshEnabled(p), `sector list, ${label}: Refresh button usable again`);
      await p.page.close();
    }
    for (const [label, late, collapse] of [['open, late old answer', null, false], ['open, late old error', { body: { error: 'old failure' }, status: 500 }, false], ['collapsed, late old answer', null, true]]) {
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.sub = subWith(111.11); s.hold.add('sub'); await p.click('Sub-Industry Watch'); await sleep(400);
      if (collapse) { await p.click('Sub-Industry Watch'); await sleep(200); }
      s.hold.delete('sub'); s.sub = subWith(122.22); await pressTabRefresh(p); await sleep(900);
      const n = await s.release('sub', late);
      if (collapse) { await p.click('Sub-Industry Watch'); await sleep(700); }
      expect(n === 1 && await has(p, '122.22') && !(await has(p, '111.11')) && !(await has(p, 'Failed to load sub-industry')) && !(await has(p, 'Loading sub-industry')), `sub-industry, ${label}: newest shown`, n);
      await p.page.close();
    }
    { // collapse and expand while loading, no Refresh: one request, not stuck
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.sub = subWith(133.33); s.hold.add('sub'); await p.click('Sub-Industry Watch'); await sleep(300);
      await p.click('Sub-Industry Watch'); await sleep(150); await p.click('Sub-Industry Watch'); await sleep(150);
      await s.release('sub');
      expect(s.count.sub === 1 && await has(p, '133.33'), 'collapse/expand while loading: one request, then shown', s.count);
      await p.page.close();
    }
    { // leave the tab while loading, come back, expand
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.hold.add('sub'); await p.click('Sub-Industry Watch'); await sleep(300);
      await p.click('Analyze Stock'); await sleep(300); await s.release('sub'); s.hold.delete('sub'); s.sub = subWith(144.44);
      await p.click('Sectors'); await sleep(500); await p.click('Sub-Industry Watch'); await sleep(700);
      expect(await has(p, '144.44') && p.errors.length === 0, 'leave and return while loading: loads again, no errors', p.errors.slice(0, 2));
      await p.page.close();
    }
    { // Refresh Session while the tab's clear is still pending, which then fails: no stale warning
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.clearFails = true; s.hold.add('clear'); await pressTabRefresh(p); await sleep(300);
      await p.click('Refresh Session'); await sleep(900);
      const n = await s.release('clear'); await sleep(500);
      expect(n === 1 && (await warning(p)).length === 0 && await tabRefreshEnabled(p), 'superseded failed clear: no warning, button usable', [n, await warning(p)]);
      await p.page.close();
    }
    for (const [label, analyzeEndsFirst] of [['Analyze ends before the Refresh', true], ['Analyze ends after the Refresh', false]]) {
      // an Analyze started while a tab Refresh is still clearing holds the old list: the Refresh must win
      const s = server(); const p = await open(browser, ROT, SUB, 1280, { control: s.control });
      s.hold.add('clear'); await pressTabRefresh(p); await sleep(300);
      s.rot = withStrength(166.66); if (!analyzeEndsFirst) s.hold.add('rot');
      await p.click('Analyze Stock'); await sleep(300);
      const before = s.count.rot;
      await p.page.type('input[placeholder*="ticker"]', 'AAPL'); await p.page.keyboard.press('Enter');
      for (let i = 0; i < 90 && s.count.rot <= before; i++) await sleep(500);
      if (analyzeEndsFirst) { await sleep(9000); s.rot = withStrength(177.77); await s.release('clear'); await sleep(700); }
      else {
        const old = s.held.filter((h) => h.kind === 'rot'); s.held = s.held.filter((h) => h.kind !== 'rot');
        s.hold.delete('rot'); s.rot = withStrength(177.77); await s.release('clear'); await sleep(700);
        old.forEach((h) => h.answer()); await sleep(9000);
      }
      await p.click('Sectors'); await sleep(700);
      expect(await has(p, '177.77') && !(await has(p, '166.66')), `${label}: the Refresh answer is on screen`, s.count);
      await p.page.close();
    }
    { // Analyze delivers the list, then the page's first load fails late: the data must stay
      const s = server(); s.hold.add('rot');
      const p = await open(browser, ROT, SUB, 1280, { control: s.control, visit: false });
      await sleep(500);
      const startup = s.held.length;
      s.hold.delete('rot'); s.rot = withStrength(155.55);
      await p.page.type('input[placeholder*="ticker"]', 'AAPL'); await p.page.keyboard.press('Enter');
      for (let i = 0; i < 90 && s.count.rot <= startup; i++) await sleep(500);
      await p.page.waitForFunction(() => document.body.innerText.includes('XLK') || document.body.innerText.includes('AAPL'), { timeout: 60000 });
      await sleep(8000);
      await s.release('rot', { body: { error: 'late startup failure' }, status: 500 });
      await p.click('Sectors'); await sleep(700);
      expect(startup > 0 && await has(p, '155.55') && !(await has(p, 'Failed to load sector')), 'late startup error after Analyze: data stays', startup);
      await p.page.close();
    }
  } finally {
    await browser.close();
  }
  console.log(`\n${pass} passed, ${fail} failed`);
  process.exit(fail ? 1 : 0);
})().catch((e) => { console.log(`FAIL ${e.message}`); process.exit(1); });
