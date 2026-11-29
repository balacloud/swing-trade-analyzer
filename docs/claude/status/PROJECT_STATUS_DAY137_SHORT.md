# Project Status — Day 137 (Nov 28-29)

**Version:** App v4.75, Backend v2.64, Frontend v4.71. New backend route `GET /api/leveraged/<ticker>` (documented in `API_CONTRACTS_DAY137.md`); new Analyze card; new Leveraged Board artifact and skill.

---

## What Happened Today

### 1. Leveraged Fund Check on the Analyze page (new route + card)
Stock-take of the user's leveraged funds: 30 on three IBKR lists (AI_Leveraged 9, Rotation_4_Single_Stock_2X 11, Rotation_2_Sector_Leverage 10; I first said 29, wrong). New `backend/leveraged_check.py` (+ `indicators.py`: `calculate_adx` moved byte for byte from `backend.py`, re-exported) and `GET /api/leveraged/<ticker>`: the underlying's trend (20/50/200-day averages, ADX, +DI/-DI), realized swing, the daily-reset drag for a 15-session hold (1/2 L(L-1) sigma^2 n), recovery maths (smooth path and with drag, log form), and for v2 the user's four trend rules (three-valued) and the swing's rank among every rolling 20-session window of the same series. Map walk follows fund -> reference while the reference is itself a key (SOXL.NE -> SOXL -> SOXX). Plans + Opus reviews (GO WITH CHANGES, all applied): `LEVERAGED_FUND_CHECK_PLAN_DAY137.md`, `LEVERAGED_CARD_V2_PLAN_DAY137.md`.

### 2. Card redesigned after the user found it cluttered (mock approved, then built)
Three tiles that answer three questions (trend rules met x of 4, how wild with a ruler against the fund's own history, what holding costs), one recovery row, one stop line, folded details. No verdict words. The published mock: https://claude.ai/artifact/T1wYk7CTuR8qneuBmkCnB4 (source `design/mockups/leveraged_fund_check_mockup.html`). Review changes worth remembering: the rank excludes the current window (99.8 vs 100), "every" only when strictly the largest, the ruler states the real span (DRAM 8 months, not "2 years"), the "N normal days of room" line was dropped (ranges do not add; it read as a verdict), folds use the `hidden` attribute so the page checker still reads them. The ADX line in the Technical Read now also shows +DI/-DI after the existing sentence.

### 3. Ten sector funds brought in
TECL ROM FAS UYG CURE UGE ERX DIG UTSL DRN measured against candidate sector ETFs on saved bars (corr 0.992-1.000, beta within 0.04 of the multiple): XLK, XLF, XLV, XLP, XLE, XLU, XLRE. Added to `leveraged_underlyings.json`, `providers/fallback_policy.NO_TRADIER` (Tradier leaves their chain; its behaviour on them was NOT measured), `audit_universe.txt` (117 -> 134 tickers); the audit ran on the 17 new tickers and merged without changing any of the original 117 (XLP/XLE/XLU/XLRE show C4 FAIL from Tradier's own bad rows; Alpaca serves them).

### 4. Leveraged Board artifact and `/leveraged-board` skill (new)
One page for all 30 funds, STA + IBKR: https://claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd (private). One sentence on top ("10 of 28 funds meet 3 or more of your 4 trend rules: ..."), a scatter of rules met against swing rank, one compact row per fund (IBKR price/day move, rules met, swing ruler, drag, options-implied daily swing vs the swing the fund has actually had, bid-ask gap and volume), sort and list filters, market-closed and STA-down banners. IBKR supplies what STA does not (`implied-vol-underlying`, spread, volume, live price; this also answers the earlier implied-volatility question: IBKR has it for funds with options). Generator `design/artifacts_src/leveraged_board/build_board.py` (stdlib, 32 tests), skill `.claude/commands/leveraged-board.md`. Plan `LEVERAGED_BOARD_SKILL_PLAN_DAY137.md` (NO Opus review: outside the stop hook's scope; offered).

### 5. Parked: remove the Scan Market tab (ROADMAP #31)
User: "the scan tab is not helpful at all, I want to totally remove it", then asked to park it. Plan `REMOVE_SCAN_TAB_PLAN_DAY137.md`; its Opus review was stopped before a verdict, so the hook will refuse the plan until it is run. Not built.

### Proof
Backend: `test_leveraged_check` 104 (17 of 17 deliberate breakages caught; first runs missed three until tests were added), `test_leveraged_route` 6, `test_leveraged_tracking` 62. Frontend: `test_leveraged_check.mjs` 48 (11 of 11 mutants), `test_analyze_checks` 277 (A19 added), `test_api_stock_passthrough` 10. `audit_leveraged_card.py`: 480 PASS, 0 WRONG over 31 funds (breaking the rank maths gave 53 WRONG). Page checker 102/102 incl. A19; full `run_all_checks.sh` ALL OK; smoke audit 0 WRONG. Bugs the checks caught: route used a missing `logger` and would have logged key text; "0 of 4rules met" (no space); `grid` class overrode the `hidden` attribute; a zero range printed "Infinity times". macOS Python keeps bytecode in `~/Library/Caches/com.apple.python`, which hid two mutation results.

### Files changed
| Area | Files |
|---|---|
| Backend | `leveraged_check.py` (new), `indicators.py` (new), `backend.py` (route, v2.64, ADX re-export), `providers/fallback_policy.py`, `reference/leveraged_underlyings.json`, `reference/data_audit_latest.json`, `audit_universe.txt`, `indicator_catalog.py`, `backtest/test_indicators.py`, `audit_leveraged_card.py` (new), `test_leveraged_check.py`, `test_leveraged_route.py` (new) |
| Frontend | `utils/leveragedCheck.js`, `components/LeveragedCheck.jsx`, `components/TechnicalRead.jsx` (+DI/-DI), `services/api.js`, `App.jsx` (v4.75), `scripts/lib/analyzeChecks.js` (A19), `scripts/ui-verify-checklist.js`, `scripts/test_leveraged_check.mjs` (new), `scripts/test_analyze_checks.mjs`, `scripts/test_api_stock_passthrough.mjs` |
| Board and skill | `design/artifacts_src/leveraged_board/` (generator, tests, `latest/`), `.claude/commands/leveraged-board.md` |
| Process | `run_all_checks.sh` (3 backend tests added) |
| Docs | five plan files, the mock, this status, `KNOWN_ISSUES_DAY137.md`, `API_CONTRACTS_DAY137.md`, ROADMAP, README, CLAUDE_CONTEXT, history logs, `docs/test/LeveragedCard_20261129/`, `docs/test/DataSources_20261129/` |

### Review exemptions (`.claude/.review_log.tsv`)
No `trivial` exemption on Day 137: two stamps with plans (`LEVERAGED_FUND_CHECK_PLAN_DAY137`, `LEVERAGED_CARD_V2_PLAN_DAY137`, 20 files each). Older trivial rows still in the log: 2026-11-23 "version: footer v4.64 to v4.70 and BACKEND_VERSION 2.57 to 2.58" (8 files), 2026-11-25 "version: footer v4.70 to v4.71" (10 files). The board generator and skill had no review stamp (outside the hook's scope).

## All Gates Status
No live forward-test gates (program discontinued Day 113). From `daily_job.py --report` (unchanged):

| Track | Closed | Win % | PF (ledger) | PF at next open (Day 123 re-test) |
|---|---|---|---|---|
| MR (broad) | 241 | 70.54% | 2.00 | **1.50** (63.5% WR) |
| MR HUB-65 | 70 | 64.29% | 1.67 | **1.07** |
| Path A | 120 | 39.17% | 0.70 | n/a |
| Path B | 232 | 42.24% | 0.87 | n/a (retired Day 112) |

## Next Session Priorities
1. Decide the Scan tab removal (ROADMAP #31): run the Opus review, build, three passes.
2. Run `/leveraged-board` on a market day (today's quotes are from Friday's close, so gaps are wide); confirm SPCL (name says 2X) and GDXU.TO multiples so their drag shows.
3. Audit of Sectors and Context tabs and the direct provider calls; second Canada source (#30).
4. Alpaca in-session bar check (#27); Twelve Data re-measure (#22); Tradier retry (#23) and Tradier on the 10 sector funds.
5. Editable trend rules (the four rules are code constants now); optional Opus review of the board generator.

**Waiting on the user:** rotate the old FRED key in git history; Alpaca terms of use; Twelve Data key rotation; confirm SPCL and GDXU multiples.
