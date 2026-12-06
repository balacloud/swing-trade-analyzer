# Project Status — Day 141 (Dec 4-6)

**Version:** v4.78, Backend v2.67, Frontend v4.74 (was v4.77 / v2.66 / v4.73). Nothing was committed during the session; one close commit holds all of it.

---

## What Happened Today

### 1. TQQQ.TO and TQQQ join the Leveraged Fund Check (plan `TQQQ_FUND_AND_LEVELS_PRICE_PLAN_DAY140.md`, Opus: GO WITH CHANGES)
User pasted TQQQ.TO (BetaPro 3x Nasdaq-100) and asked STA to handle it and NVDL. NVDL was already handled (2x, follows NVDA). The fund map gained `TQQQ` -> `QQQ` (3x, measured) and `TQQQ.TO` -> `TQQQ` (1x twin). Measured on Yahoo daily returns: TQQQ.TO vs TQQQ correlation 0.999+, beta 1.005-1.009; TQQQ vs QQQ beta 2.89-2.94 (not checked against the prospectus). Both are in `NO_TRADIER` and the 137-line audit universe.

### 2. One price in Trade Setup and Key Levels
While the market was open `/api/sr` placed levels around the unfinished live price and the card measured from the last completed close (TQQQ.TO: target $25.65 under a card close of $27.03, reward:risk 0.1). Now levels are placed around the **last completed close** (`meta.levelsPrice`, helper `sr_plan.levels_price`); the live price only adds a note. This reverses a Day 126 choice. New golden rule 72. Review passes found three changes beyond the plan: the helper's result is read back from the engine (`simple['currentPrice']`), a NaN last close falls back to live with a log line, and a fund with no pullback plan (NVDL) now shows the "Measured at the last close" note on Key Levels (`planStatus.js`, check A15).

### 3. No STA code: quick plans and board
Leveraged Board refreshed twice (published, 4 data flags from old last trades). Quick in-and-out plans (common trader rules, not tested, no orders placed) for SOXL.NE, TQQQ.TO and MSFU; MSFU fell about 7% on a 2x of Microsoft down 3.5% (news from secondary sources, not verified). Playbook regime notes and dashboard (earlier in session).

### Proof
`./run_all_checks.sh` ALL OK (second run); page checker 85/85 on TQQQ.TO TQQQ NVDL SOXL.NE NVDA; `audit_leveraged_card` 613 PASS 0 WRONG on 33 funds (run before the last two small fixes); tests: analyze checks 302, plan status 77, key levels 38, sr volume 35; data audit QQQ/TQQQ/TQQQ.TO no fails and no split jump (TQQQ Nov 2025 2-for-1). Mutation check done (live price back in = new test fails). Not changed: phone sideways scroll from the top tab bar; ETFs fundamentals 404 console error.

### Files changed
| Area | Files |
|---|---|
| Backend | `sr_plan.py`, `backend.py`, `simple_sr.py` (docstrings), `providers/fallback_policy.py`, `reference/leveraged_underlyings.json`, `audit_cards.py`, `audit_leveraged_card.py`, `audit_universe.txt`, tests `test_audit_cards`, `test_sr_volume_unavailable`, `test_leveraged_tracking`, `test_leveraged_check` |
| Frontend | `utils/levelsPrice.js` (new), `utils/keyLevels.js`, `utils/planStatus.js`, `components/KeyLevels.jsx`, `components/PullbackPlan.jsx`, `App.jsx`, `services/api.js`, `scripts/lib/analyzeChecks.js`, `test_analyze_checks.mjs`, `test_plan_status.mjs`, `test_key_levels.mjs`, `ui-verify-checklist.js` |
| Board | `leveraged_board/latest/board.html`, `ibkr_input.json` |
| Docs | TQQQ plan, playbook regime notes, data-audit report `docs/test/DataSources_20261204/REPORT_tqqq.md`, this status, KNOWN_ISSUES, API_CONTRACTS, Golden Rule 72, ROADMAP, README, CLAUDE_CONTEXT, logs, Status Board |

### Review exemptions (`.claude/.review_log.tsv`)
- 2026-12-04 plan `TQQQ_FUND_AND_LEVELS_PRICE_PLAN_DAY140.md` (23 files), three passes done.
- 2026-12-06 trivial, version: footer v4.77 to v4.78 and BACKEND_VERSION 2.66 to 2.67 (this close). The stamp counts all 23 uncommitted code files; the only edit made after the plan stamp was the two version strings.
- Older trivial rows: version bumps on 2026-11-23, 11-25, 12-03 (two).

## All Gates Status
No live forward-test gates (program discontinued Day 113). From `daily_job.py --report`, last job run 2026-12-04:

| Track | Closed | Win % | PF (ledger) | PF at next open (Day 123 re-test) |
|---|---|---|---|---|
| MR (broad) | 241 | 70.54% | 2.00 | **1.50** (63.5% WR) |
| MR HUB-65 | 70 | 64.29% | 1.67 | **1.07** |
| Path A | 120 | 39.17% | 0.70 | n/a |
| Path B | 232 | 42.24% | 0.87 | n/a (retired Day 112) |

## Next Session Priorities
1. After the close: compare the Leveraged Fund Check read and the new `levelsPrice` levels with `/api/sr` and `/api/mr/signal` on all funds (ROADMAP #34); look again at the A12 rounding flake.
2. Decide the Scan tab removal (#31).
3. Canadian leveraged funds in STA (#33; TQQQ.TO is in, the other 9 are not); confirm SPCL/GDXU multiples (#32).
4. Context tab data audit and direct provider calls (#20); second Canada source (#30).
5. Small: wrong "rate limit" message for symbols that do not exist (`QQQ.TO`) (#37); Sectors leftovers (#36); Alpaca in-session bar (#27); Twelve Data (#22); Tradier retry (#23).

**Waiting on the user:** rotate the old FRED key in git history; the FRED key shows in error URLs in `backend/backend.log` (CPI card empty); Alpaca terms; Twelve Data key.
