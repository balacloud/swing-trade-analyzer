# Project Status — Day 139 (Dec 2-3)

**Version:** v4.76, Backend v2.65, Frontend v4.72 (was v4.75 / v2.64 / v4.71). Two commits on `main`: `c66e5b51` (Leveraged Board), `ee0770fa` (Leveraged Fund Check underlying read). The close commit is pushed with them.

---

## What Happened Today

### 1. Leveraged Board: "moved 1.5x or more of what the options expect"
`/leveraged-board` refresh, then a mark for funds whose day move is at least 1.5 times the daily swing their own options imply (`MORE_AT=1.5`, `IV_FLOOR=0.2`). One line under the top sentences, a gold mark in the price cell, a `Moves` filter. The shown number and the mark use one function. A fund with no usable options number is never marked and the line says how many were left out. Opus review applied; new headless-browser test `page_smoke.js`; 217 board tests. Skill updated. No STA code.

### 2. Leveraged Fund Check: what the underlying shows (STA code, plan + Opus review + three passes)
Question: how do STA's S&R, breakout and mean-reversion engines behave on the leveraged funds, and what do traders commonly agree on? Findings on 31 funds (saved bars to 1 Dec): the 2-ATR stop sits 30-48% below the buy on six funds; 20 of 31 plans have reward:risk under 1; 25 of 31 breakouts are not ready; MR (RSI(2) under 10 above the 200-day) was tested on stocks only. The user ran four Reddit prompts (AI summaries, secondhand). Built, facts only, labelled "common trader rules, not tested":
- `backend/leveraged_check.py` `underlying_read(df)`: nearest support and resistance zone, 60-day breakout line and distance, RSI(2) (`RSI2_MIN_CLOSES = 10`; a 3-bar warm-up gave a false 100). Each part is separate: one failure gives a note, never a 500.
- Card block "What <SYMBOL> shows (the fund follows it)" under the recovery row; stop block gains the support zone's low edge and a gap sentence.
- One shared `nearestZone.js` replaces four copies of the nearest-zone rule (Golden Rule 59).
- RSI(14) dropped on purpose: STA's RSI is not seeded Wilder. Stop number, breakout bands, MR rule and the sizer are unchanged.

### Proof
`test_leveraged_check.py` 125, `test_leveraged_check.mjs` 73, `test_analyze_checks.mjs` 289 (+12 for A19), card audit `audit_leveraged_card.py` 568 PASS / 0 WRONG / 0 UNVERIFIED over 31 funds, mutation checks (three survivors found and killed), real page SOXL.NE and NVDL at 390px and 1280px match the engines (130.75, 154.59-162.96, 198.81, RSI(2) 91). Bugs found: invented "9.4% normal day" in a mock (caught before publish); double space in zone text; 3-bar RSI(2)=100; macOS `sed -i` and missing `timeout`. Unexplained: page check A12 on QPUX failed 3 times, then passed 6 of 6 (probably live-price timing, not proven).

### Files changed
| Area | Files |
|---|---|
| Backend | `leveraged_check.py`, `test_leveraged_check.py`, `audit_leveraged_card.py`, `backend.py` (version) |
| Frontend | `utils/nearestZone.js` (new), `planStatus.js`, `keyLevels.js`, `leveragedCheck.js`, `components/PullbackPlan.jsx`, `components/LeveragedCheck.jsx`, `App.jsx`, `scripts/lib/analyzeChecks.js`, `scripts/test_analyze_checks.mjs`, `scripts/test_leveraged_check.mjs` |
| Board and skill | `leveraged_board/build_board.py`, `test_build_board.py`, `page_smoke.js`, `latest/*`, `.claude/commands/leveraged-board.md` |
| Docs | `design/LEVERAGED_UNDERLYING_READ_PLAN_DAY139.md`, this status, KNOWN_ISSUES, API_CONTRACTS, rules, ROADMAP, README, CLAUDE_CONTEXT, logs |

### Review exemptions (`.claude/.review_log.tsv`)
- 2026-12-02 plan `LEVERAGED_UNDERLYING_READ_PLAN_DAY139.md`, 13 files, three passes done.
- 2026-12-03 trivial, version: footer v4.75 to v4.76 and BACKEND_VERSION 2.64 to 2.65 (2 files).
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
1. After the close: compare the card's read with `/api/sr` and `/api/mr/signal` on a few funds (not yet done on a closed bar).
2. Decide the Scan tab removal (ROADMAP #31).
3. Decide whether to bring the Canadian leveraged funds into STA (#33); confirm SPCL/GDXU multiples (#32).
4. Sectors/Context audit and second Canada source (#30).
5. Alpaca in-session bar check (#27); Twelve Data re-measure (#22); Tradier retry (#23).

**Waiting on the user:** rotate the old FRED key in git history; Alpaca terms; Twelve Data key; the question the user said they would ask ("then i have a question").
