import { register } from 'node:module';
register('./lib/js-ext-loader.mjs', import.meta.url);
const { createLatestGuard } = await import('../src/utils/latestOnly.js');

let fails = 0;
const check = (n, c) => { console.log((c ? 'PASS ' : 'FAIL ') + n); if (!c) fails++; };
const g = createLatestGuard();
const start = g.token();
check('before any request the read token is current', g.isCurrent(start));
const a = g.next();
check('a new request makes the earlier read token old', !g.isCurrent(start) && g.isCurrent(a));
const b = g.next();
check('only the newest request is current', !g.isCurrent(a) && g.isCurrent(b));
check('reading the token starts nothing', g.token() === b && g.isCurrent(b));
check('guards are independent', createLatestGuard().token() === 0 && g.token() === b);
console.log(`\n${fails} failed`);
process.exit(fails ? 1 : 0);
