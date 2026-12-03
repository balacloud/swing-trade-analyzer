# CLAUDE CONTEXT - Single Reference Point

> **Purpose:** ONE file to reference in every session - handles all scenarios
> **Location:** Git `/docs/claude/` (root of claude docs)
> **Usage:** Add this file to Claude context. That's it.
> **Last Updated:** Day 139 — 2026-12-03

---

---

## CURRENT STATE (Update this section each day)

| Field | Value |
|-------|-------|
| Current Day | 139 |
| Version | v4.76 (Backend v2.65, Frontend v4.72) |
| Latest Status | PROJECT_STATUS_DAY139_SHORT.md |
| Latest Issues | KNOWN_ISSUES_DAY139.md |
| Latest API | API_CONTRACTS_DAY139.md |
| Focus | **Next: after-close check of the card read (#34), decide the Scan tab removal (#31), decide whether the Canadian leveraged funds join STA (#33), confirm SPCL/GDXU multiples (#32), then the Sectors/Context audit and the second Canada source (#30).** Day 139: Leveraged Fund Check shows the underlying's levels, breakout line and RSI(2) plus the stop zone edge and a gap line; Board marks 1.5x moves. Open for the user: rotate the old FRED key in git history, Alpaca terms, Twelve Data key. |

---

## RECENT DAY SUMMARIES (Last 3 days only — older in history/CLAUDE_CONTEXT_LOG.md)

### Day 139 Summary (v4.76, Backend v2.65, Frontend v4.72)
- **Leveraged Fund Check shows what the underlying's engines say:** `/api/leveraged/<ticker>` gained `underlying.read` (nearest support and resistance zone, 60-day breakout line and distance, RSI(2); each part fails alone). The card has a "What <SYMBOL> shows" block under the recovery row, the support zone's low edge next to the stop, and a gap sentence. Facts only, "common trader rules, not tested". One shared `nearestZone.js` replaces four copies (new Golden Rule 70). Stop number, breakout bands, MR rule and sizer unchanged (stop 30-48% below the buy on six funds is reported, ROADMAP #35).
- **Leveraged Board:** marks funds that moved 1.5x or more of what their options expect (line, gold mark, `Moves` filter); headless page test added. Skill updated.
- Proof: 125 + 73 + 289 tests, card audit 568 PASS 0 WRONG, mutation checks, real page at 390 and 1280px. Plan `LEVERAGED_UNDERLYING_READ_PLAN_DAY139.md` (Opus: GO WITH CHANGES). Open: after-close check of the read and the QPUX A12 flake (#34).

### Day 138 Summary (no version change: v4.75, Backend v2.64)
- **No STA code changed.** Work was on the Leveraged Board artifact (claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd, now version 7) and the `/leveraged-board` skill: Canadian look-alike quotes inside the matched US rows from `ca_matches.json` and the new IBKR list `Canada_Leveraged` (id 129, 10 funds; Canadian contract ids need `@SMART`), the quote time labelled (closed banner also uses the New York clock), each price next to the fund's usual swing and today's move as a multiple of it, a mark for a last trade well outside the bid-ask, and a colour redesign (tiles, coloured labelled dots, day-move pills, watchlist colours, swing gradient).
- **The 10 Canadian funds are NOT in STA** (`/api/leveraged/<ticker>` returns `applicable: false`); ROADMAP #33. The six Global X PowerStock funds have about 7 weeks of history and trade very thinly.
- Proof: 82 board tests (32 at session start), mutation checks, headless-browser page checks. Bug found by the browser: a variable named `dir` shadowed a helper and blanked the chart.

### Day 137 Summary (v4.75, Backend v2.64)
- **Leveraged Fund Check** (new route `/api/leveraged/<ticker>`, new Analyze card): the underlying's trend rules met (x of 4, the user's Reddit-notes rules), swing and its rank against its own history, daily-reset drag for a 15-session hold, recovery maths. First version was cluttered; redesigned to three tiles after a mock the user approved (claude.ai/artifact/T1wYk7CTuR8qneuBmkCnB4). Two Opus reviews applied. 10 sector funds joined the map/audit (134 tickers).
- **Leveraged Board** artifact (claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd) + skill `/leveraged-board`: STA facts next to live IBKR data (price, bid-ask gap, volume, options-implied swing) for the user's 30 funds on 3 IBKR lists. Generator in `design/artifacts_src/leveraged_board/` (no Opus review: outside the hook).
- **Parked:** remove the Scan Market tab (ROADMAP #31; plan written, Opus review not done). Proof: 104+48+277 tests, card audit 480 PASS 0 WRONG, page checker 102/102, full run ALL OK.

## HOW THE DOCS ARE LAYERED (Day 133)

- **L1, read at every `/sta-start`:** this file, `stable/GOLDEN_RULES.md` (index + always-read rules), `stable/PERSONA.md`, `stable/ENGINEER.md`, `stable/ROADMAP.md` (open priorities only), the latest `status/PROJECT_STATUS_DAY[N]_SHORT.md`, `versioned/KNOWN_ISSUES_DAY[N].md` (open Medium+ only).
- **L2, read when the task touches the area:** `stable/rules/<cluster>.md` (full Golden Rule text). Open the cluster when an index line in `GOLDEN_RULES.md` matches your task.
- **L3, read on request:** `docs/claude/history/` (ROADMAP history, PERSONA log, ENGINEER log, CLAUDE_CONTEXT log, Low and resolved known issues).

| If the task is about... | Read first |
|---|---|
| A Golden Rule number or its full text | `stable/rules/<cluster>.md` (cluster named in the index) |
| A closed ROADMAP priority, an old day's version note, a COMPLETE section | `history/ROADMAP_HISTORY.md` |
| Why the persona said something on a past day | `history/PERSONA_LOG.md` |
| An old miss or the engineer log | `history/ENGINEER_LOG.md` |
| A Low or resolved known issue | `history/KNOWN_ISSUES_LOW_AND_RESOLVED.md` |
| Old session summaries, old priority lists, the update log | `history/CLAUDE_CONTEXT_LOG.md` |
| Data providers, caches, audits | `rules/data-providers.md`, `rules/cache-time-audit.md`, `design/` audit plans |
| Verdict engine or backtests | `rules/engine-parity.md`, `rules/backtest-honesty.md` |

---

## SESSION START PROTOCOL

Single source: `.claude/commands/sta-start.md`. Read the L1 files above, report Day, version, open Medium+ bugs, the paper-trading dead-man check and the priorities, then ask what to focus on. The old text is in `history/CLAUDE_CONTEXT_LOG.md`.

### Rules During Session:
- STOP before coding — understand problem first
- READ files before modifying them
- RUN diagnostics before writing fixes
- TEST incrementally — one change at a time
- Every code change: plan (plan mode) -> `docs/claude/design/*_PLAN_*.md` with an Opus review verdict -> build -> `/three-pass` -> stamp with `--plan <file>`; only trivial changes may use `--trivial "kind: reason"` (hook-enforced, Golden Rules 55 and 64)
- If fix fails, STOP and diagnose — don't chain guesses
- NEVER ask user to manually update files — Claude does it
- NEVER provide git commands — Claude commits AND pushes

---

## SESSION CLOSE PROTOCOL

Single source: `.claude/commands/sta-end.md`. Claude runs every step and never asks the user to do one. The old step list is in `history/CLAUDE_CONTEXT_LOG.md`.

---

## SESSION RESUME PROTOCOL (After Context Limit)

```
1. READ the summary provided
2. READ PROJECT_STATUS for context
3. READ KNOWN_ISSUES for active bugs
4. Resume the task in progress
5. Do NOT ask user to re-explain
```

---

## NEXT SESSION PRIORITIES (one-line references; detail lives in the file named)

No freeze, no live gates. STA is an on-demand analysis tool (paper trading discontinued Day 113). Pick by what the user wants. Source of truth: the latest `PROJECT_STATUS_DAY[N]_SHORT.md` "Next Session Priorities" and `ROADMAP.md` "OPEN PRIORITIES".

1. Scan tab removal (ROADMAP #31): run the Opus review, build, three passes. Decide on the Canadian leveraged funds in STA (#33). Confirm SPCL and GDXU.TO multiples (#32).
2. Sectors and Context data audit; ~17 direct provider calls; 117-ticker page audit (#20).
3. Second Canada source plan + Sectors batch Yahoo spacing (ROADMAP #30).
4. Alpaca in-session bar check (#27); Twelve Data re-measure, `rsi_4h` (#22), Tradier stall retry (#23).
5. Waiting on the user: rotate the old FRED key in git history, Alpaca terms, Twelve Data key.

## FILE STRUCTURE REFERENCE

```
/docs/claude/
├── CLAUDE_CONTEXT.md              <- THIS FILE (single reference)
├── stable/                        <- Rarely change
│   ├── GOLDEN_RULES.md           <- Index + always-read rules (Day 133)
│   ├── rules/                    <- L2: full text of Golden Rules by cluster
│   ├── PERSONA.md                <- Trading-judgment lens (30yr veteran persona) + Feedback Log
│   ├── ENGINEER.md               <- Engineer's lens (surgical developer persona) + the table of what has been missed + Feedback Log
│   ├── ROADMAP.md                <- Canonical roadmap
│   └── MASTER_AUDIT_FRAMEWORK.md <- Canonical audit protocol (5 types)
├── history/                       <- L3: append-only history (read on request)
├── design/                        <- Feature design specs + audit reports
│   ├── PRICE_STRUCTURE_CARD_SPEC.md  <- v2, audited (Day 72)
│   └── PRICE_STRUCTURE_CARD_AUDIT.md <- 10 findings self-audit (Day 72)
├── versioned/                     <- Day-versioned (active last 15 days)
│   ├── API_CONTRACTS_DAY[N].md   <- API reference
│   ├── KNOWN_ISSUES_DAY[N].md    <- Bug tracker
│   ├── COHERENCE_AUDIT_DAY[N].md <- Audit reports
│   └── archive/                   <- Older than 15 days
└── status/                        <- Daily status
    ├── PROJECT_STATUS_DAY[N]_SHORT.md
    └── archive/                   <- Older than 15 days
```
*(Day 82: removed `backup_pre_cleanup_day68/` — a tracked backup zip redundant with git history itself; deleted in the Fable hygiene pass.)*

---

## QUICK COMMANDS

```bash
# Start/Stop services — run from project root
./start.sh               # Start both backend and frontend
./stop.sh                # Stop both services

# Find latest day number
ls docs/claude/status/ | grep PROJECT_STATUS | tail -1

# Cache status
curl http://localhost:5001/api/cache/status

# Paper trading ledger status (Day 81 — automated engine)
cd backend && venv/bin/python paper_trading/daily_job.py --report

# Manually trigger the daily paper-trading job (normally runs via launchd)
cd backend && venv/bin/python paper_trading/daily_job.py --force

# Check/disable the launchd scheduler
launchctl list | grep sta.papertrading
launchctl unload ~/Library/LaunchAgents/com.sta.papertrading.daily.plist

# Dead-man check (Day 82) — last date the paper-trading job actually ran
sqlite3 backend/validation_results/paper_trading_ledger.db "SELECT MAX(run_date) FROM job_runs;"
```

---
