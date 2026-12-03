import { register } from 'node:module';
register('./lib/js-ext-loader.mjs', import.meta.url);
const { dayText, fetchedText, listNotes, rowDateNote, missingText, joinNotes } = await import('../src/utils/rotationNotes.js');

let fails = 0;
const check = (n, c, d) => { console.log((c ? 'PASS ' : 'FAIL ') + n + (c ? '' : '  ' + JSON.stringify(d))); if (!c) fails++; };
const base = { asOf: '2026-12-03', finishedAsOf: '2026-12-02', unfinished: true, unfinishedRows: 14, rows: 14, fetchedAt: '2026-12-03T11:14:27-05:00',
  spyEnds: '2026-12-02', newestFundDate: '2026-12-02', sessionsBehind: 1, behindLevel: 'PASS', savedCopy: [], maybePartial: false };

check('day is written from the string (no time zone shift)', dayText('2026-12-03') === 'Dec 3' && dayText('2027-01-01') === 'Jan 1', dayText('2026-12-03'));
check('bad day -> null', dayText(null) === null && dayText('soon') === null && dayText('2026-13-01') === null);
check('fetch time is on the New York clock', fetchedText('2026-12-03T11:14:27-05:00') === 'Dec 3, 11:14 ET', fetchedText('2026-12-03T11:14:27-05:00'));
check('a time with no offset is not guessed', fetchedText('2026-12-03T11:14:27') === null);
check('unfinished day', listNotes(base).dateLine === 'Prices to Dec 3, day not finished (fetched Dec 3, 11:14 ET)', listNotes(base));
check('normal list: no warnings', listNotes(base).warnings.length === 0, listNotes(base).warnings);
const done = listNotes({ ...base, asOf: '2026-12-02', unfinished: false, unfinishedRows: 0 });
check('finished day', done.dateLine === 'Prices to Dec 2 close (fetched Dec 3, 11:14 ET)', done);
check('mixed rows', listNotes({ ...base, unfinishedRows: 4 }).warnings[0] === '4 of 14 rows include the unfinished day, Dec 3.', listNotes({ ...base, unfinishedRows: 4 }));
check('SPY lag', listNotes({ ...base, spyEnds: '2026-11-25' }).warnings.some((w) => w === 'SPY prices end Nov 25, fund prices go to Dec 2.'));
check('days behind only when the backend says so', listNotes({ ...base, sessionsBehind: 2 }).warnings.length === 0
  && listNotes({ ...base, sessionsBehind: 4, behindLevel: 'WARN' }).warnings[0] === 'These prices are 4 trading days behind.');
check('saved copy', listNotes({ ...base, savedCopy: ['SMH', 'XBI'], maybePartial: true }).warnings[0] === 'Saved prices used for SMH, XBI: every price source failed. Its last day may be unfinished.');
check('no status -> nothing', listNotes(undefined).dateLine === null && listNotes(null).warnings.length === 0);
check('old row', rowDateNote({ finishedAsOf: '2026-11-27' }, base) === 'Prices only to Nov 27');
check('current row / unknown row: no note', rowDateNote({ finishedAsOf: '2026-12-02' }, base) === null && rowDateNote({}, base) === null && rowDateNote({ finishedAsOf: '2026-11-27' }, undefined) === null);
check('missing funds line', missingText([{ etf: 'XLK', name: 'Technology', reason: 'no prices returned' }]) === 'Not shown: Technology (XLK), no prices returned.');
check('nothing missing -> null', missingText([]) === null && missingText(undefined) === null);
check('notes join', joinNotes('a', null, 'b') === 'a. b' && joinNotes(null) === null);
console.log(`\n${fails} failed`);
process.exit(fails ? 1 : 0);
