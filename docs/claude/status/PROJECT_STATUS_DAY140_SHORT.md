# Project Status — Day 140 (Dec 3)

**Version:** v4.77, Backend v2.66, Frontend v4.73 (was v4.76 / v2.65 / v4.72). Two code commits on `main`: `14017d2d`, `762fa300`. The close commit (version strings, docs) is pushed after them.

---

## What Happened Today

### 1. Sectors tab: detailed test
User: "how accurate is this data?", then "create a test plan ... be very sceptical". Plan `SECTORS_TAB_TEST_PLAN_DAY140.md` (Opus: GO WITH CHANGES). Report `docs/test/SectorsTab_20261203/REPORT.md`. Strength, momentum, corner and trail matched independent code for 11 sectors, 3 size funds and 21 themes; a second price source agreed; screen against backend 362 checks, 0 failed. **Wrong:** "1 week" counted 4 sessions and "1 month" 20, on all 11 rows (three changed sign). Also found: silent missing funds, two data dates on one page and neither shown, wrong footer source, late answers winning, silent failed Refresh.

### 2. Fix one: counts, dates, missing funds (`14017d2d`)
5 and 21 trading days (`rrg.session_change`); each list shows the date of its prices and says when the day is unfinished; a missing or old fund is named; an empty sector list is an error, not a saved answer; a list with a download failure is kept 10 minutes only; the "Last refreshed" counter that never moved is gone.

### 3. Fix two: footer and Refresh (`762fa300`)
Footer names the real sources; only the newest request may set data or an error (`utils/latestOnly.js`); a cache clear cancels saves from requests already in flight (market generation counter); a failed clear shows a warning; an Analyze started during a tab Refresh leaves the sector list alone (found in the third review pass, beyond the approved plan, told to the user).

### 4. No code
`/leveraged-board` refresh published. "Why did quantum and SOXL jump?": news reports (NSA post-quantum advisory, Riverlane funding; no single chip cause), from early-day sources. The board's 0 of 4 is the user's trend rules on SOXX, which was still about 10% under its 50- and 200-day averages. QPUX shows a dash (no underlying), not 0 of 4.

### Proof
Last full `./run_all_checks.sh`: ALL OK (page checker 85/85, Sectors page states 47/47, smoke audit 0 WRONG), `test_rotation_status`, `test_latest_only`, `test_rotation_notes`, mutation checks, real page at 390 and 1280px with no console errors. One earlier full run failed 2 of 85 (A12 entry ladder, 0.1 rounding gap on RIVN and F, Analyze page, untouched); reruns passed. Failed and late Refresh cases were tested with planted answers in a headless browser, not forced on live data. The automatic background security review of `14017d2d` did not complete (its reply could not be read).

### Files changed
| Area | Files |
|---|---|
| Backend | `rrg.py`, `rotation_status.py` (new), `backend.py`, `cache_manager.py`, `test_rotation_status.py` (new), `test_sector_rotation.py` |
| Frontend | `App.jsx`, `components/SectorRotationTab.jsx`, `components/SectorLeaderboard.jsx`, `utils/rotationNotes.js` (new), `utils/latestOnly.js` (new), `scripts/test_rotation_notes.mjs`, `scripts/test_latest_only.mjs`, `scripts/test_sectors_tab_states.js` (new), `run_all_checks.sh` |
| Board | `leveraged_board/latest/board.html`, `ibkr_input.json` (today's refresh) |
| Docs | Sectors test plan, report, two fix plans, this status, KNOWN_ISSUES, API_CONTRACTS, rules, ROADMAP, README, CLAUDE_CONTEXT, logs, Status Board |

### Review exemptions (`.claude/.review_log.tsv`)
- 2026-12-03 plan `SECTORS_TAB_FIX_PLAN_DAY140.md` (12 files) and `SECTORS_TAB_REFRESH_PLAN_DAY140.md` (8 files), three passes done.
- 2026-12-03 trivial, version: footer v4.75 to v4.76 and BACKEND_VERSION 2.64 to 2.65 (2 files; Day 139 close).
- 2026-12-03 trivial, version: footer v4.76 to v4.77 and BACKEND_VERSION 2.65 to 2.66 (this close).
- Older trivial rows: 2026-11-23 and 2026-11-25 version bumps.

## All Gates Status
No live forward-test gates (program discontinued Day 113). From `daily_job.py --report`, last job run 2026-12-02:

| Track | Closed | Win % | PF (ledger) | PF at next open (Day 123 re-test) |
|---|---|---|---|---|
| MR (broad) | 241 | 70.54% | 2.00 | **1.50** (63.5% WR) |
| MR HUB-65 | 70 | 64.29% | 1.67 | **1.07** |
| Path A | 120 | 39.17% | 0.70 | n/a |
| Path B | 232 | 42.24% | 0.87 | n/a (retired Day 112) |

## Next Session Priorities
1. After the close: compare the Leveraged Fund Check read with `/api/sr` and `/api/mr/signal` (ROADMAP #34); look again at the A12 rounding flake.
2. Decide the Scan tab removal (#31).
3. Canadian leveraged funds in STA (#33); confirm SPCL/GDXU multiples (#32).
4. Context tab data audit and the direct provider calls (#20); second Canada source (#30).
5. Sectors leftovers (#36); Alpaca in-session bar (#27); Twelve Data re-measure (#22); Tradier retry (#23).

**Waiting on the user:** rotate the old FRED key in git history; Alpaca terms; Twelve Data key.
