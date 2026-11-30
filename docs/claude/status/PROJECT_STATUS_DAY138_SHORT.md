# Project Status — Day 138 (Nov 30)

**Version:** no change. App v4.75, Backend v2.64, Frontend v4.71. No STA code, API or test changed today. All work was on the Leveraged Board artifact generator and the `/leveraged-board` skill (both outside the stop hook's scope).

---

## What Happened Today

### 1. Session start and a first Board refresh
`/sta-start`, then `/leveraged-board` (STA backend was down; the user said start it; `./start.sh`). First republish was refused (live version not viewed); read it, republished unchanged, then it worked.

### 2. Canadian look-alikes on the Board (Board and skill only, NOT in STA)
The user pasted a table of US leveraged ETF to Canadian matches and asked for a vet. I checked it against IBKR and Questrade listings and Global X's page and corrected it: TECL is a technology fund (the table said semis), GDXU tracks Canadian gold miners, SOXL and GDXU are already Canadian on the board (SOXL.NE, GDXU.TO), and SPCL does have SPCP.TO (candidate, not confirmed). The user then said to do it ONLY on the Board and its skill. New hand-kept file `design/artifacts_src/leveraged_board/ca_matches.json` (14 US symbols, checked 2026-11-30); each matched row shows "Canada: <ticker> · <multiple>x · C$<price>", and the expanded row shows bid, ask, gap, last, volume (a close with zero volume is labelled as a close). The 10 Canadian funds are NOT extra rows (still 30 rows; trend sentence unchanged). New IBKR watchlist `Canada_Leveraged` (id 129) holds the 10 contract ids (AAPP, AMZP, GOOP, NVDP, TSLP, SPCP on the TSE, plus CFOU, NRGU, QQU, TQQQ). The skill reads that list and puts the quotes in a separate top-level `canada` key. Canadian contract ids need `@SMART`, not `@TSE` (`@TSE` returned nothing).

### 3. Closing quotes, then three display fixes
The user's IBKR screenshot (taken at the close) differed from the Board (11:39 ET snapshot): same 11 funds, different time. Refreshed all four lists after the close (version 5). The user asked how the board could improve; I proposed seven items and they chose three: (1) the quote time is labelled (closed banner uses the real New York clock as well as the 30-minute rule; open state says "Quotes as of <time>"), (2) each price shows the fund's usual daily swing and today's move as a multiple of it, and the footer says the trend rules are not a day-move guide (the user asked how GGLL moved +14% at 0 of 4), (3) a last trade more than one full bid-ask gap outside the bid-ask is marked (first version flagged NVDL for one cent; changed).

### 4. Colour redesign (version 7)
The user said the board was dull, boring and not intuitive. Four tiles (up today, down today, rules met, biggest move), chart dots labelled with the ticker and coloured by today's move (green up, red down, arrows and signs as well as colour), day move as a pill with a coloured row stripe, "2x" multiple badge, watchlist colours on row tags and filter buttons, a cool-to-hot gradient swing ruler, a gap bar. Facts only, no verdict words. Checked in a headless browser at desktop and phone width.

### Proof
`test_build_board.py` 32 at session start, 55 after the Canadian work, 73 after the display fixes, 82 after the redesign (all pass). Mutation checks: Canadian work 4 of 5 caught at first (the `already_ca` guard needed its own test), display fixes 11 of 11 after four tests were tightened, redesign 7 of 7 real breakages caught (two survivors were equivalent edits; the badge got a test). Browser checks: 30 rows, no script errors. Bugs the checks caught: a leftover variable named `dir` inside the plot code shadowed a new helper and blanked the chart (only the headless browser showed it); a macOS `sed -i` without an empty suffix silently applied no mutation; a mutation helper crashed and left the generator mutated (restored from backup, md5 matched, helper now uses try/finally).

### Files changed
| Area | Files |
|---|---|
| Board | `design/artifacts_src/leveraged_board/build_board.py`, `test_build_board.py`, `ca_matches.json` (new), `latest/ibkr_input.json`, `latest/board.html` |
| Skill | `.claude/commands/leveraged-board.md` |
| IBKR account | new watchlist `Canada_Leveraged` (id 129); no other list touched |
| Docs | this status, `KNOWN_ISSUES_DAY138.md`, ROADMAP (#32 updated, #33 added), README, CLAUDE_CONTEXT, history logs |

Published: Leveraged Board (https://claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd) is at version 7. Versions 5 and 6 were the closing-quote refresh and the display fixes.

### Answer given to the user: will the 10 Canadian funds work in STA?
Not yet. Asked STA's `/api/leveraged/<ticker>` for AAPP.TO, CFOU.TO, NRGU.TO, QQU.TO, TQQQ.TO: each returned `applicable: false` (the other five were not tested). Each fund would need an entry in `backend/reference/leveraged_underlyings.json`, an entry in `providers/fallback_policy.NO_TRADIER`, and a first fetch. The six PowerStock funds launched 14 Oct 2026 (about 7 weeks of history), so a 200-day average and a swing rank would stay empty. CFOU and NRGU follow TSX indexes, so the underlying must be measured first. Open as ROADMAP #33.

### Review exemptions (`.claude/.review_log.tsv`)
No `trivial` exemption today and no stamp (no STA code changed). Older trivial rows still in the log: 2026-11-23 "version: footer v4.64 to v4.70 and BACKEND_VERSION 2.57 to 2.58" (8 files), 2026-11-25 "version: footer v4.70 to v4.71" (10 files). The Board generator and skill have no Opus review (outside the hook's scope).

## All Gates Status
No live forward-test gates (program discontinued Day 113). From `daily_job.py --report` (unchanged; last job run 2026-11-27):

| Track | Closed | Win % | PF (ledger) | PF at next open (Day 123 re-test) |
|---|---|---|---|---|
| MR (broad) | 241 | 70.54% | 2.00 | **1.50** (63.5% WR) |
| MR HUB-65 | 70 | 64.29% | 1.67 | **1.07** |
| Path A | 120 | 39.17% | 0.70 | n/a |
| Path B | 232 | 42.24% | 0.87 | n/a (retired Day 112) |

## Next Session Priorities
1. Decide the Scan tab removal (ROADMAP #31): run the Opus review, build, three passes.
2. Decide whether to bring the Canadian funds into STA (ROADMAP #33): the four older funds first (CFOU, NRGU, QQU, TQQQ), the six PowerStock funds when they have months of history. Plan and Opus review first.
3. Confirm SPCL and GDXU.TO multiples (#32a). Optional Opus review of the Board generator (#32d).
4. Audit of Sectors and Context tabs and the direct provider calls; second Canada source (#30).
5. Alpaca in-session bar check (#27); Twelve Data re-measure (#22); Tradier retry (#23).

**Waiting on the user:** rotate the old FRED key in git history; Alpaca terms of use; Twelve Data key rotation; confirm SPCL and GDXU multiples.
