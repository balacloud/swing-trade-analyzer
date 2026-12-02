// Headless-browser smoke test for the Leveraged Board page (Opus review, Day 139: "the tests never run the page script").
// Usage: node page_smoke.js board.html   -> prints ONE json line of facts; test_build_board.py compares them with the Python rule.
// Needs puppeteer from the STA frontend (frontend/node_modules); headless 'shell' (the new headless mode can hang here).
const path = require('path');
const puppeteer = require(path.resolve(__dirname, '../../../../../frontend/node_modules/puppeteer'));

(async () => {
  const file = process.argv[2];
  const browser = await puppeteer.launch({ headless: 'shell' });
  const out = { errors: [] };
  try {
    for (const width of [1280, 375]) {
      const page = await browser.newPage();
      await page.setViewport({ width, height: 900 });
      page.on('pageerror', e => out.errors.push(width + ' pageerror: ' + e.message));
      page.on('console', m => { if (m.type() === 'error') out.errors.push(width + ' console: ' + m.text()); });
      await page.goto('file://' + path.resolve(file));
      await new Promise(r => setTimeout(r, 500));
      const r = await page.evaluate(() => {
        const marks = [...document.querySelectorAll('.row .more')].map(e => ({ id: e.closest('.row').id, text: e.textContent }));
        const priceCells = [...document.querySelectorAll('.row')].map(row => { const c = row.querySelector('.cell[data-l="Price today"]'); return { id: row.id, hasPrice: !!(c && /\d/.test(c.textContent)), hasChip: !!(c && c.querySelector('.chip')), hasMark: !!(c && c.querySelector('.more')) }; });
        return {
          rows: document.querySelectorAll('.row').length,
          line: document.getElementById('sentenceM').textContent,
          btnTexts: [...document.querySelectorAll('#movef .btn')].map(b => b.textContent),
          marks, priceCells,
          banners: [...document.querySelectorAll('#banners .banner')].map(b => b.textContent),
          overflowX: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
        };
      });
      if (width === 375) { out.narrow = { rows: r.rows, overflowX: r.overflowX }; await page.close(); continue; }
      out.initial = r;
      // the filter keeps only the marked funds, and Any brings every row back
      await page.click('#moreb'); await new Promise(r2 => setTimeout(r2, 150));
      out.filtered = await page.evaluate(() => [...document.querySelectorAll('.row')].map(x => x.id));
      await page.evaluate(() => document.querySelector('#movef .btn').click()); await new Promise(r2 => setTimeout(r2, 150));
      out.afterAny = await page.evaluate(() => document.querySelectorAll('.row').length);
      // a Refresh that changes quotes: line, filter count and marks repaint; a quote shared by two rows reaches both
      out.refresh = await page.evaluate(() => {
        const A1 = F.filter(f => f.symbol === 'A1')[0], A2 = F.filter(f => f.symbol === 'A2')[0], B1 = F.filter(f => f.symbol === 'B1')[0];
        const entry = { last: { price: 20.0, ts: A2.ibkr.ts }, change: { change: -3.0, change_pct: -15.0 }, 'bid-ask': { bid: 19.9, ask: 20.1 }, 'implied-vol-underlying': { daily_iv: 0.05, annual_iv: 0.05 * Math.sqrt(252), is_valid: true } };
        // A2 and B1 share contract id 999: the page's own grouping (refreshItems, used by the Refresh button) must make ONE item with BOTH funds
        const items = refreshItems(), shared = items.filter(it => it.k === '999@SMART');
        const groupedOk = shared.length === 1 && shared[0].funds.length === 2 && items.length === F.length - 1;
        const res = applyQuotes([{ items: shared, payload: { '999@SMART': entry } }]);
        afterRefresh();
        const sharedBoth = A2.ibkr.last === 20.0 && B1.ibkr.last === 20.0;
        return { updated: res.updated, sharedBoth, groupedOk, closed: closedNow(), line: document.getElementById('sentenceM').textContent, btn: document.getElementById('moreb').textContent, marks: [...document.querySelectorAll('.row .more')].map(e => e.closest('.row').id) };
      });
      // after the close the line says so
      out.closed = await page.evaluate(() => { DATA.market_closed = true; paintTop(); return document.getElementById('sentenceM').textContent; });
      // a fund open in the detail row shows both multiples
      out.detail = await page.evaluate(() => { openSym['A3'] = true; render(); const d = document.getElementById('det-A3'); return d ? [...d.querySelectorAll('p')].map(p => p.textContent).filter(t => /move is/.test(t)) : null; });
      await page.close();
    }
  } catch (e) { out.errors.push('script: ' + e.message); }
  await browser.close();
  console.log(JSON.stringify(out));
})();
