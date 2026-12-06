---
type: history
name: claude-context-log
description: Old CLAUDE_CONTEXT.md text moved out on Day 133 (long Focus row, old protocols, the 1-19 priority list, the update log). Read on request.
last_updated: Day 133 (2026-11-24)
---

# CLAUDE_CONTEXT LOG (L3, append-only)

> Moved word for word on Day 133. New old-summary entries are appended as `## Day N` sections at the end.

## Day 133: Focus row as it stood at Day 132

| Focus | **Day 132: no STA code change. Next: Alpaca in-session bar check once the market is open (09:30 ET).** Day 131: the two Medium engine bugs are fixed (v4.70):** a missing RSI is no longer a fake 50, and a missing SPY is described honestly (still no BUY). The "MR route reads Yahoo directly" note was wrong (corrected; Golden Rule 69). **Data Source Audit Round 2, about 60% done:** next, check Alpaca's in-session bar on a market day; DRAL RS1 smoke-audit row; refresh `data_audit_latest.json`; thin ETFs / SOXL.NE / FINN.NE / BRKU; Data Sources tab statement audit; then playbook research (#21). Open for the user: Alpaca terms, Twelve Data key rotation, clear US cache at rollout. |

## Day 133: old SESSION START PROTOCOL and SESSION CLOSE PROTOCOL (replaced by pointers)

## SESSION START PROTOCOL

```
1. READ FILES (in this exact order):
   □ GOLDEN_RULES.md
   □ PERSONA.md (trading-judgment lens — Golden Rule 34)
   □ ENGINEER.md (the surgeon's lens: evidence before claim, checklists for data, keys, exceptions, testing, performance, edge cases; Day 129)
   □ ROADMAP.md
   □ PROJECT_STATUS_DAY[N]_SHORT.md
   □ KNOWN_ISSUES_DAY[N].md

2. CONFIRM TO USER:
   "Day [N] | v[X] | Backend v[Y]"
   "Last session: [1-line summary]"
   "Open bugs: [Medium+ count]"

3. ASK: "What would you like to focus on?"
```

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

**CRITICAL: Follow EVERY step. Do NOT skip any. Do NOT ask user to do any step.**

```
STEP 1: CREATE status/PROJECT_STATUS_DAY[N+1]_SHORT.md
STEP 2: CREATE versioned/KNOWN_ISSUES_DAY[N+1].md
STEP 3: IF APIs changed → CREATE versioned/API_CONTRACTS_DAY[N+1].md
STEP 4: IF lessons learned → UPDATE stable/GOLDEN_RULES.md (+ "Last Updated" date)
STEP 4b: IF the persona lens caught/confirmed something → UPDATE stable/PERSONA.md's Feedback Log (+ "Last Updated" date)
STEP 5: IF roadmap changed → UPDATE stable/ROADMAP.md (+ "Last Updated" date)
STEP 6: UPDATE THIS FILE (CLAUDE_CONTEXT.md):
        □ CURRENT STATE table (Day, Version, Status, Issues, Focus)
        □ Day [N+1] Summary (rotate: keep last 3, move oldest to archive)
        □ Next Session Priorities
        □ "Last Updated" header
STEP 7: ARCHIVE if needed — move files older than 15 days to archive/ folders
STEP 8: GIT COMMIT + PUSH (Claude does this — NEVER ask user)
```

---

## Day 133: old NEXT SESSION PRIORITIES list (Day 132 text)

## NEXT SESSION PRIORITIES

**No freeze, no live gates.** The paper-trading program (and the Day-92 freeze that protected
it) is discontinued as of Day 113 — STA is a pure analysis/recommendation tool now, the user
places and manages every trade themselves. Every item below is available to work whenever —
pick deliberately based on what the user actually wants next, not backlog order.

**Next up (each: plan → Fable review → build → sign-off):**
(Day 131 fixed the two engine bugs (old 0b) and corrected the MR-route note. Item 0(a) needs a market day: Nov 23 was one but not checked; Day 132 did no STA work, so do it after 09:30 ET on a trading day.)
00. **DRAL RS1 smoke-audit row (Low-Medium, Day 131):** the page shows a 52-week RS from 105 bars; the audit wants N/A. Predates Day 131; small, needs a plan.
0. **Data Source Audit Round 2 (ROADMAP #20), about 60% done (Day 129).** Done: audit scripts, inventory (draft), truth-free audit (mid-session + after close), Tradier 400 fix, empty-price-row fix, IBKR truth (63 of 117), Tradier leveraged-fund rule, Alpaca first US source, Twelve Data 404/key fixes, 16:30 cache cap. Next, in order: (a) Alpaca in-session bar on a market day; (b) refresh `backend/reference/data_audit_latest.json`; (c) thin ETFs (XDRV.TO, CARS.TO), SOXL.NE, FINN.NE, BRKU volume; (d) Data Sources tab statement audit + rare states; (e) other tabs, 117-ticker page audit, framework Part 8. Open for the user: Alpaca terms, Twelve Data key rotation, clear US cache at rollout.
0-. **Playbook research (ROADMAP #21):** the user reviews `PLAYBOOK_RESEARCH_PROMPT_DAY127.md`; runs after #20. The user's open "fork question" from Day 127 was not asked yet.
0a. **Day 126 follow-ups, all optional (ROADMAP #19):** weekly watchlist-wide split scan, Tradier 40% jump
   guard, delete the dead `/api/validation/*` routes, retire the engine verdict labels no card shows any more.
   The simple S&R engine (Priority #18) is DONE and live.
0b. ~~Two engine bugs~~ **fixed Day 131.**
0c. **`/api/stock` doesn't drop today's unfinished bar (Medium, Day 124).** Check first that a
   mid-day cache miss really returns a partial bar; then apply `market_time.drop_forming_bar`.

**High severity, no plan written yet:**
1. **Per-ticker provenance can't distinguish "never checked" from "just failed."** Day 108
   finding, the oldest unaddressed item from that audit. Needs its own new failure-tracking
   mechanism and its own session — plan with Opus first per Golden Rule 55(c) (more than one
   downstream consumer likely).

**Medium severity, no plan written for any of these:**
2. VIX position-sizing never wired into the paper-trading engine (Day 108) — check first
   whether this is now moot, since that engine is discontinued; don't spend planning effort
   before confirming something still reads this path.
3. `ContextTab.jsx` bypasses the shared `api.js` fetch layer (Day 108) — needs `api.js`'s dead
   Context functions fixed to throw-not-swallow first.
4. Value tab's "Buffett" ROE attribution wording — decision already made (drop investor-name
   labels, group under 3 functional headings), just not implemented (Day 111).
5. Settings' risk slider allows up to 5%/trade against the app's own documented 2% Van Tharp
   ceiling (Day 108) — needs a product decision.
6. Backtest-Live Fundamentals data-source mismatch, ~40% disagreement measured (Day 78/79) —
   mitigation choice still a pending user decision (align live-to-SimFin or backtest-to-TTM).
7. Two batch endpoints (Sectors Rotation, Market Phase breadth) bypass circuit-breaker
   protection, no Tradier fallback (Day 111) — `/api/mr/scan`'s sibling bypass was fixed Day 111.

**Zero-risk cleanup batch, any order, no planning needed:**
8. ~~5 dead `App.jsx` functions~~ **removed Day 123 (Step 4).**
9. Data Sources tab's field-source doc still says "Defeat Beta API" (stale, Day 111).
10. Value Tab investor-name relabeling — same fix as item 4, could ship together.

**Bigger open questions, no urgency:**
11. ~~Does the Analyze Page Redesign become a real implementation project?~~ **Done Day 124.**
12. Decide how the Analyze-page R:R should be *framed* now that `_pivot_sr` returns real
    nearest levels (it will honestly show sub-1.2:1 where real resistance is close, not a
    fabricated 3:1) — copy/framing, not logic, since R:R is already informational.

**Still genuinely parked, needs a design session before any build:**
13. `/ibkr-scan` skill (research done Day 77, verify 52W High Proximity in IBKR first).
14. Price Structure Phase 3 (visual chart) / N3 gap-fill detection — no spec exists yet for
    either.
15. Value Tab Phase 2 — needs its own batch-prefetch infra design (AlphaVantage budget
    constraint), per `VALUE_TAB_SPEC.md`.
16. SRPS screener's R:R stays structurally disconnected from real resistance (fixed
    `entry + 2.5x risk`) — not urgent, it's explicitly informational with its own disclaimer.
17. ~~Simple Checklist's "PASS" badge~~ — **fixed Day 124** ("⏸️ No Trade").
18. `mean_reversion.py`'s ADX docstring doesn't match its code (Day 92) — likely just a doc fix.
19. `/api/sectors/rotation` still uses a direct `yf.download()` instead of the multi-provider
    orchestrator its two newer siblings use (Day 108) — the `fetchSectorRotation()` half of
    this was fixed Day 108 (Golden Rule 47); the backend half remains.

**Full detail on every open item:** `docs/claude/versioned/KNOWN_ISSUES_DAY131.md`.

---

## Day 133: UPDATE LOG

## UPDATE LOG (Last 5 entries — full log in git history)

| Day | Changes to this file |
|-----|---------------------|
| 64 | Deep audit: 18 bugs fixed, v4.27. |
| 65 | README rewrite, no code changes. |
| 66 | Cap size rotation strip, sector card fixes, v4.28. |
| 67 | Data sources transparency, 7 bug fixes, v4.30. |
| 68 | System audit (Layer 1+2), doc framework cleanup, archiving protocol added. |
| 69 | 4-LLM Universal Principles synthesis + detailed implementation plan. |
| 70 | Universal Principles Tier 2+3 complete (VIX sizing, blended RS info-only, MR engine). |
| 70B | Simplicity premium UI + cap-aware simple checklist. Sentiment informational-only. v4.32. |
| 72 | Master Audit Framework + Price Structure card Phase 1. levelScores API. v4.33. |
| 73 | Research session. Positional vs swing trading concepts. No code changes. |
| 74 | Context session. TradingView scanner brief for external LLM. No code changes. |
| 75 | Value Tab Phase 1 + Gate 5 PASSED + Behavioral test 5/5 (2 bugs fixed) + N1/N2/flip. All gates cleared. v4.35. |
| 76 | Session protocol fix (CLAUDE_CONTEXT.md first — Rule 17). N4 research done (RSP/SPY breadth proxy, 5-phase framework). /sta-start + /sta-end skills built. v4.36. |
| 77 | IBKR screener pipeline research complete. 3-LLM audit (Perplexity+GPT+Gemini). 10 validated filters. /ibkr-scan skill design done. No code changes. |
| 78 | Fable 5 full-system audit. Remediation plan + Breakout enhancement plan created (design/). Golden Rule 18 (reused OOS). Priorities rebuilt — remediation #1, then paper trading. No code changes. |
| 79 | Fable Remediation Phases 0-3 executed: RS threshold resolved, config frozen, repo hygiene, MR transaction costs, gap-aware fills, metrics.py stats overhaul, JS/Python verdict parity fixed (86,400-combo grid, 1 bug found+fixed), fundamentals mismatch measured (40.0%), RS fallback fixed both sides. Breakout engine wired + validated. Golden Rule 19 (grid-test parity). Version v4.37 (BE v2.36, FE v4.36). |
| 80 | Fable Remediation Phases 4-5 complete (survivorship-free re-validation + paper-trading instrumentation) — plan finished. MR liquidity re-test (user-directed, one-time): PF 0.99→1.16, still unconfirmed. Golden Rule 20 (pre-committed restriction vs re-tune). Version v4.38 (BE v2.37, FE v4.37). |
| 81 | Automated paper trading engine built (`backend/paper_trading/`): daily unattended job, no human signal filtering, launchd-scheduled. Shared TradingView query (`scan_queries.py`) and `live_mode` exit replay (`trade_simulator.py`/`mr_simulator.py`) prevent drift between backtest and live logic. Live MR liquidity gate fixed to match the backtested one. Version v4.39 (BE v2.38, Backtest v4.19). |
| 82 | Breakout Plan Phase 0 (Config D=0 trades, root-caused) + Phases 2-3 (batch endpoint, badges, skill) — plan essentially complete. User-requested Fable process/hygiene audit: fixed 2 real git risk items (untracked provider, tracked node_modules), deleted ~20 dead files, reconciled stale docs (CLAUDE_CONTEXT, KNOWN_ISSUES_DAY81, MEMORY.md, PAPER_TRADING_PREREGISTRATION.md, BACKEND_VERSION drift), added dead-man switch + ledger backup + time-to-50-trades estimate. Version v4.41 (BE v2.36 — corrected down from a drifted v2.38 claim). |
| 83 | Data-source review: 5 bugs fixed + a real cross-process rate-limiter/circuit-breaker state gap fixed (shared SQLite store), Golden Rule 22 added. Removed redundant BottomLineCard (user-flagged), added breakout status to the Analyze Stock page. Deep 3-way Fable audit (Analyze page cards, Scan tab, Tradier API eval) synthesized into an executable fix plan (`UI_CODE_QUALITY_AUDIT_AND_FIX_PLAN_DAY82.md`) — documented only, not yet triaged/executed. Version v4.42 (BE v2.37, FE v4.38). |
| 84 | Executed the entire UI Code Quality Fix Plan (all Groups A-E) from the prior day's doc: 6 real bugs, 6 DRY-violation cleanups (incl. deleting the legacy 0.011-correlation verdict function), ~7 dead-code items + ~37 debug logs removed, a new Tradier provider built (3rd-tier OHLCV/quote fallback, verified with forced-failover tests), and 4 UI polish items. Every fix browser/API-verified, not just code-reviewed. ROADMAP.md and README.md version-drift caught and fixed. Version v4.43 (BE v2.39, FE v4.39). |
| 85 | Root-caused a "breakout card shows nothing" report to `start.sh` leaving both dev servers' stdout tied to the launching terminal — closing it broke every `print()`-logging request path (Golden Rule 23). Fixed a second bug underneath: NOT_READY breakout status was hidden instead of shown muted (per the engine's own spec). Wrote a portable TradingView screener reference doc. Scoped and built a new "Master Framework Watchlist" Scan tab preset (76 tickers from the user's Notion investment frameworks), exhaustively verified against the live backend (caught 3 ticker-format bugs + 1 unsupported ticker), user-tested live. No version bump. |
| 86 | User's first live test of the Master Framework Watchlist found Name/Sector/Change/Volume/Market Cap all showing N/A. Fixed Volume/Change for free (`/api/sr/<ticker>` already fetched the OHLCV needed, wasn't returning it) — fixes both curated watchlists at once; Name/Market Cap deferred by explicit user choice (would need a per-ticker fundamentals call). New API_CONTRACTS_DAY86.md. Version v4.43 → v4.44 (BE v2.39 → v2.40, FE v4.39 → v4.40). |
| 87 | Backlog cleanup session: Breakout Enhancement Plan Phase 1 shipped (completes the whole plan), N4 Market Phase Synthesis built, Price Structure Card Phase 2 built (HH/HL/LH/LL structure). N3 and Value Tab Phase 2 scoped and explicitly deferred — both needed their own design/infra work, not quick adds (Golden Rule 24). Exhaustive testing caught a real Transition-detection bug in the new market structure classifier before shipping. **Complete feature freeze declared.** Version v4.44 → v4.45 (BE v2.40 → v2.41, FE v4.40 → v4.41). |
| 88 | Paper trading ledger surfaced in UI (Forward Test tab panel + `/api/paper-trading/status`/`trigger`) — agreed as the one scoped exception to Day 87's freeze since it directly aids the paper-trading gate itself. Verified live end-to-end (triggered a real run, confirmed ledger state updated). Version v4.45 → v4.46 (BE v2.41 → v2.42, FE v4.41 → v4.42). |
| 89 | MR arm's live universe widened from a static 54-ticker list to a dynamic ~150-ticker TradingView scan (8 signals/run vs. 0-2/day historically) — same scoped-exception rationale as Day 88. Live testing at limit=300 found a real rate-limit cascade bug (TwelveData → yfinance → Tradier, same tail-end tickers silently excluded every run due to deterministic sort) — new Golden Rule 25, recalibrated to limit=150. Also directly verified Tradier/TwelveData are genuinely functional per user's skepticism. Version v4.46 → v4.47 (BE v2.42 → v2.43, FE unchanged). |
| 90 | Monitoring-only session, no code changes. Paper-trading check-in (Momentum 2 open/0 closed; MR 9 open/4 closed, 75% WR, PF 2.19). Investigated "Force Run Now" repeat-click behavior at user's request — confirmed no duplicate trades possible (dedup + one-way close), same-day re-clicks overwrite the run summary rather than accumulating (job_runs UNIQUE + INSERT OR REPLACE), and the panel is aggregate-only by design (no ticker-level display). No bug found, nothing built — user parked further work and closed. Version unchanged (v4.47). |
| 91 | Found an untracked, unactioned hub-side audit (`HANDOFF_sta_audit_session28.md`) at user's request. Fixed its 4 top-priority findings: Scan tab "Minervini" mislabel, Sectors tab false "100=parity"/data-source claims, Context tab CPI (root-caused to a real `_yoy()` date-alignment bug, not caching as the audit guessed — Golden Rule 26) + PMI proxy relabel, paper-trading exit-rule integrity (replay now anchors to stored entry values — Golden Rule 27, caught a live drift instance during verification). Verified live end-to-end (force-ran the real daily job). Remaining lower-priority findings tracked as ROADMAP.md priority #10. v4.47 → v4.48 (BE v2.43 → v2.44, FE v4.42 → v4.43). |
| 92 | First-principles review of the decision engine found two real, low-severity gaps (volume confirmation missing from the verdict/checklist; MR's ADX docstring vs. code mismatch) — logged as ROADMAP.md priority #11, deferred. Investigating a "Force Run did nothing" report found and fixed a real bug: `signal_date` stamped from the wall clock instead of the OHLCV bar it came from could permanently strand a signal (Golden Rule 28) — 8 zombied momentum signals repaired, momentum went 3→10 open. Added per-position ticker/entry/exit detail to the Forward Test tab (`/api/paper-trading/status` extended, additive). **User raised the paper-trading confirmation bar from 50 to 100 trades/system and named forward-testing accumulation the sole priority** — all other roadmap items explicitly parked. v4.48 → v4.49 (BE v2.44 → v2.45, FE v4.43 → v4.44). |
| 93 | Sectors/Context tab audit, explicitly independent of the freeze (pure display/UI logic). 3 real bugs + a full beginner-focused redesign on the Sectors tab; 2 real bugs on the Context tab (a Day 91 regression in the econ composite, a Seasonal Regime text/badge contradiction); new Sectors↔Context `macro_alignment` connection + Market-Phase↔Macro-Regime reconciliation. Self-audit against GOLDEN_RULES.md found a real DRY violation, fixed (Golden Rules 30-31 added). Corrected a real Backend version-drift (code said 2.43, docs claimed 2.45). v4.49 → v4.50 (BE v2.43 → v2.44, FE v4.44 → v4.45). |
| 94 | Fixed a real Sector Rotation silent-failure bug (visible error banner + Retry); a mandated 2nd/3rd review pass caught a cascading-failure regression and a stale-error-masking-fresh-data bug before shipping (new Golden Rule 32: 3 review passes per fix, always). Ran the project's first full README.md Coherence Audit (5 parallel passes) — fixed ~50 real issues (3 fictional API endpoints, ~10 undocumented real ones incl. the entire paper-trading/breakout engines, a self-contradicting version/date header, Stooq-vs-Tradier corrected throughout). New `DEVELOPER_ONBOARDING.md` for an external collaborator. v4.50 → v4.51 (BE v2.44 unchanged, FE v4.45 → v4.46). |
| 95 | Fixed a real paper-trading `launchd` schedule bug: the plist's own comment assumed the machine ran on Central Time, but `/etc/localtime` showed it's actually Eastern (America/Toronto) — the job had been firing at 4:30pm ET instead of the intended 4:30pm CT, cutting its 90-min post-close data-settling buffer to 30 min. Shifted schedule to 17:30 ET, corrected the comment, reloaded via launchctl. New Golden Rule 33. No version bump (config/ops-only, no app code touched). |
| 96 | Built `PERSONA.md` (Golden Rule 34). Fixed a systemic circuit-breaker bug across all 6 data providers — ticker-specific data gaps were miscounted as provider-health failures (Golden Rule 36) — plus centralized fragile `.env` loading. Discovered the live momentum R:R gate never matched the actual backtested Config C entry logic (Golden Rule 35); fixed by building **Path B**, a parallel forward-test experiment on the real S&R-based gate, own ledger variant, own 100-trade bar, zero effect on Path A — surfaced live in the Forward Test tab. v4.51 → v4.52 (BE v2.44 → v2.45, FE v4.46 → v4.47). Additive API change, see `API_CONTRACTS_DAY96.md`. |
| 97 | Research/planning-only session: investigated real IBKR paper-trading execution. A cited regulatory research file didn't exist, so researched CIRO Dealer Member Rule 3200 directly against CIRO's own guidance rather than a secondhand summary (Golden Rule 37) — governs real orders to a real marketplace, doesn't appear to restrict a pure paper account. Produced a full 4-phase implementation plan via Plan mode + a Plan-agent review; user explicitly parked implementation pending further research. Persisted as `docs/claude/design/IBKR_PAPER_EXECUTION_PLAN.md`, tagged ROADMAP Priority #13. No code changed, no version bump. |
| 98 | Recognized the user's "buy the 5% dip" idea (sourced from a sibling project's curated 65-ticker watchlist, "HUB-65") as the project's own existing, unchanged MR engine applied to a new universe. Re-planned via an Opus Plan agent per the user's explicit request, which surfaced real corrections. Built: `HUB_UNIVERSE` (64 tickers), a new backtest script (1,940 trades, PF 1.2574, Sharpe 1.5278 — explicitly caveated as selection-biased, not comparable to the survivorship-free PF 1.16 baseline), a real forward-test track (`variant='mr_hub65'`, new Golden Rule 38 on the ledger's now dual-meaning `variant` column), a new `mrHub` API block, a teal-badged Forward Test tab card, and a visible Scan tab HUB-65 watchlist. Verified end-to-end (isolation test, real daily-job run, live browser checks, zero console errors). v4.52 → v4.53 (BE v2.45 → v2.46, FE v4.47 → v4.48, Backtest v4.19 → v4.20). Additive API change, see `API_CONTRACTS_DAY98.md`. |
| 99 | A targeted Opus 5 review of the paper-trading ledger/exit-replay path (chosen because nothing looked broken, not in response to a symptom) found a real HIGH-severity bug: mid-session manual runs could write an intraday, not-yet-final price into the ledger as a closing price, permanently (`close_position()` is one-way). Exhaustive re-replay found 19 of 25 closed MR trades affected. Fixed in 4 Plan-Mode-approved phases: incomplete-bar guard (explicit `zoneinfo` market timezone), a dry-run-then-`--apply` repair script (20 corrections, one — MS — reopened, one caught live mid-implementation via a real Force Run click — NVO), Force Run UI warning, two minor cleanups (gross/net stats, dead fallbacks). All 27 remaining closed trades now re-replay exactly; MR corrected from a contaminated ~92%WR/~PF10.8 to 84.0%WR/PF8.06. New Golden Rule 39. A "Quick" 5-day-hold momentum track was scoped/planned as a legitimate speed-up (reusing an already-frozen, unused holding period) but the user stopped before approval — not built. v4.53 → v4.54 (BE v2.46 → v2.47, FE v4.48 → v4.49). No API contract shape change. |
| 100 | Monitoring/documentation session, no app code changed. Verified the Day 99 fix under real live use (a mid-session Force Run correctly deferred to the prior day's close). Found and code-verified a real structural gap prompted by a live semis-sector selloff: neither automated track has any sector-correlation awareness in its entry gate — traced to the project's own Day 78 block-bootstrap docstring, which already partially named this exact risk to the significance math but never reached the entry gate or trade count. Confirmed the Sectors/Context tabs are still the deliberate, actively-used home for that judgment (manual workflow), not a gap in the automated engine. Logged as a Known Issue, not fixed (would be a re-tune of a frozen gate mid-freeze). Built and published a new living reference doc, `docs/claude/design/HOW_STOCK_PICKING_WORKS.html` (Simple Checklist + Full Analysis verdict logic, a growing Test Scenarios Q&A log, a Scanners section), meant to keep accumulating across future sessions. New ROADMAP priority #15 (scheduled breakout-alert watcher) — idea only, not started. v4.54 unchanged, no version bump. |
| 101 | Built "Sub-Industry Watch" (21 sub-industry theme-cluster proxy ETFs, Sectors tab) natively after the user showed the Trading Intelligence Hub's own separate version — reused STA's own RS-ratio formula (newly-extracted shared helper) and existing Tradier credentials instead of depending on the Hub's copy. Found and fixed a real bug mid-build: a per-request provider rate-limit fallback could silently mix tz-naive/tz-aware series across tickers, zeroing out date alignment (new Golden Rule 40). Adopted a hub-side test-coverage handoff for the existing `/api/sectors/rotation` endpoint, independently re-verified before adoption. Freeze-independent (Sectors-tab display work, same category as Day 93). v4.54 → v4.55 (Backend v2.47 → v2.48, Frontend v4.49 → v4.50). |
| 103 | Investigated SRPS, a user-brought 5th-forward-test-track proposal, through its own two pre-registered gates: Gate 0 (signal frequency) passed; Gate 1 (a new day-by-day portfolio backtest, 400-ticker survivorship-free universe, 2020-2025, real max-6-concurrent-position cap) failed its own bar (34.1% WR vs required 45%, PF 1.177 vs required 1.2) — not built as a live track. Found+fixed 3 real bugs during the build (Rule 3/5 whipsaw, a universe-construction survivorship leak, a near-zero-stop-distance R-multiple artifact). Pivoted the same rules into a discretionary Sectors-tab screener instead (shipped). Adopted the Trading Intelligence Hub's escalating three-pass review as Golden Rule 41 (supersedes Rule 32). Fixed a real, user-reported Forward Test tab display bug (closed trades silently capped at 20 for MR/HUB-65). Investigated (not fixed) a real Sector Rotation data-sourcing gap. Corrected a real backend/frontend version-drift found in source code, not just docs. Freeze-independent throughout — the 4 live tracks untouched. v4.55 → v4.56 (Backend v2.44→v2.45, Frontend v4.30→v4.51, both corrected-and-bumped). Additive API change, see `API_CONTRACTS_DAY103.md`. |
| 104 | Built `.claude/commands/watchlist-report.md`, a new Claude Code skill (not STA app code) turning a pasted IBKR/TWS thematic ETF watchlist into a durable Artifact catalyst report. Made it actionable via precedent-researched readiness bucketing + 4 risk-framing indicators (user-confirmed before building); found+fixed 2 real design bugs (RSI-alone extension flag, partial-bar relative volume) and a charset rendering bug while live-testing. Re-sourced data from real IBKR account data at the user's instruction; found a new, project-general bug — parallel `get_price_history` results don't reliably preserve call order — caught via cross-verification, not trusted positionally; new Golden Rule 42. No `backend/`/`frontend/` files touched, no version bump, no API changes. Open item: the published Artifact was rendering blank on the platform at session close (file verified correct locally; not an STA issue). |
| 107 | Deep-validated Path B forward-test data (real, net-of-fees math confirmed; a large-gap-entry pattern flagged, not fixed). Re-ran `/watchlist-report`, found+fixed a real cross-provider stock-split data mismatch (yfinance stale on 2 leveraged ETFs vs. IBKR correct — new Golden Rule 46). Built the "STA vs. 100 Years of Trading Principles" Artifact via full Plan Mode: 3-pass-verified code audit (Pass 3 caught a real, previously-unknown UI bug — a 3rd stale Fear & Greed threshold copy in `App.jsx`) cross-checked against 3 independently-researched LLM sources (Perplexity, ChatGPT, Gemini — ChatGPT caught and corrected a real imprecision in Perplexity's framing of the Moreira & Muir paper). Result: 7/9 categories match, 1 partial (momentum), 1 gap (volume). Ran a backtest-only research spike (user's explicit choice among 3 options) testing both directly via 2 new, purely-additive research configs in `backtest_holistic.py` — neither shows a credible edge (volume confirmation's tested design was too strict; dual momentum tested clean but near-inert). Found SimFin's ticker universe has drifted since Day 79, breaking exact seed-based backtest reproducibility — new Golden Rule 45. No live app code touched, no version bump. |
| 108 | Full 10-group system audit (all 9 tabs + core verdict engine + FWD-testing engine + providers package), scoped via Plan Mode after the user caught 2 real gaps in an initial too-narrow scoping pass. 27 items checked: 15 real bugs fixed (most severe: MTF Confluence's fabricated-dates bug, CRITICAL; Golden Rule 30's `fetchSectorRotation()` fix finally applied at its root — new Golden Rule 47; `/api/health`'s hardcoded-always-healthy status; a wasted-Alpha-Vantage-credit Context-tab bug), 8 parked (most notable: VIX position sizing never wired into the live engine, verified zero impact on current stats — new Golden Rule 48), 4 clean. Resolved the long-uncertain Canadian Analyze page question (confirmed fully working). v4.58→v4.59 (BE v2.46→v2.47, FE v4.53→v4.54). One additive API change. Zero findings touched any of the 4 live tracks' frozen logic. |
| 109 | Analyze Page Redesign — design phase complete, zero application code touched. 17 decisions locked via an item-by-item Q&A process (new Golden Rule 49): Technical structure and Market Regime stay mechanical (Regime gains a new, more-visible gate), Fundamentals becomes a red-flag screen, Risk:Reward and position sizing become fully informational, default view changes Simple→Full. User explicitly demanded independent persona pushback rather than execution of their own framing, producing 2 surviving disagreements (new PERSONA.md Feedback Log entry). A dedicated Opus validation pass caught 4 real corrections (new Golden Rule 50) and resolved 4 more open items, including a real bug found live since Day 39 — a hardcoded fake "half" position-size label (new Golden Rule 51). Full record: `docs/claude/design/ANALYZE_PAGE_REDESIGN_DECISIONS.md`. New ROADMAP Priority #17. v4.59 unchanged. |
| 110 | Built + published an interactive mockup of the Day 109 redesign. Live clustering check across all 4 forward-test tracks found real single-day entry concentration in every one, most notably MR HUB-65 (48.5% of its sample, one semiconductor-heavy day that *underperformed* rather than inflated the number). MR broad reached 99/100 closed. User directly challenged and got Claude to reverse the Day 109 "Regime stays a hard gate" decision after genuine re-examination (new PERSONA.md Feedback Log entry). New Golden Rule 52 after a real near-miss (a reply claimed a doc edit was done before the tool call had happened — caught before close). Zero application code touched, v4.59 unchanged. |
| 111 | Longest session in the project's history. Full technical audit of 5 Analyze-page cards graded against real methodology (S&R 2/10, MTF Confluence 3/10, Pattern Detection's price target 1.5/10 — new Golden Rule 53) + a complete data-provenance map (5 findings, 2 fixed). Two real features shipped and verified live: MR Scanner wired to the Scan tab (existed since Day 81, never connected), Volume Confirmation + Direction on the Trade Setup card (two-phase Opus-planned build, new `meta.candle` API field). MR (broad) crossed 100 trades and genuinely confirmed (PF 3.0021, holds at 2.24 ex-cluster) — the first track to ever clear the bar for real; Momentum Path B also crossed 100 but fails the identical stress-test (PF 1.2293 headline, PF 0.72 ex-cluster, 66.7% of the sample in one 4-day window) — not treated as confirmed. New Golden Rule 54 after discovering, before writing any code, that the planned S&R fix would reset Path B's live count — that decision is the top open item for next session. v4.59→v4.60 (BE v2.47→v2.48, FE v4.54→v4.55). Additive API change (`meta.candle`). |
| 112 | **Momentum Path B RETIRED** (150 closed, no live edge, ex-cluster PF 0.72) — stops generating signals, open positions wind down, row kept as history. **S&R `_pivot_sr` nearest-level fix (Golden Rule 53)** — the pivot method kept the most *extreme* levels, not the *nearest*; fixed behind `SRConfig.pivot_nearest_selection`; + BUG-A (★ confluence-badge key-format mismatch, ~10% of levels) + BUG-B (Price Structure showed deepest supports not nearest) + touch scoring restored on the pivot path. Verified live on META (R1 $612.43 / 0.3% above vs pre-fix ~$745). **Config C backtest re-baselined PF 0.97 → 0.53** on corrected levels — the old number was partly a bug artifact (R:R inflated by a far reward target); pre-registered "trades rise" prediction was wrong, logged (Golden Rule 56). PF 1.40 formally retired. Fix ships anyway — Config C is not a live track. Closes the "corrected-S&R momentum forward-test variant" question: NO. **Pattern targets** — Cup & Handle / Flat Base now measured-move (cup depth / base height), null when geometry missing; VCP flagged flat +15% pending Phase 4. New Golden Rule 55 (scoped Opus-plan-then-Sonnet-implement). New `--momentum-only` backtest flag; additive `meta.pivotSelection` API field. 4 stale artifacts repaired + 1 new (Forward-Test Track Board). Version constants were drifted (BE v2.47/FE v4.54) — corrected to v2.49/v4.56. v4.60→v4.61. |
| 113-118 | Consolidated close (no formal `/sta-end` had run since Day 112). **Day 113:** paper-trading program DISCONTINUED entirely at the user's explicit direction — pure analysis/recommendation tool from here on, no IBKR execution, MR (broad) stands as the final confirmed result. **Day 116:** OBV `trend` sign bug fixed + a real, previously-unlogged partial-bar RVOL bug found and fixed same session (new `barComplete`/`prevBar` API fields) + a new same-day effort-vs-result volume read. **Day 117:** Antonacci's absolute-momentum leg surfaced as an informational read on both Analyze-page views, sourced from the real Day 107 backtest constant — new Golden Rule 57 after the Opus plan caught a near-miss that would have silently added a 10th criterion to the 9-criterion checklist. **Day 118:** completed the S&R fix chain — MTF Confluence's dead `strength` field is now a real graduated score with synthetic-level exclusion; VCP's flat +15% target replaced with real nearest-resistance/measured-contraction-depth. Every read this stretch verified as gating nothing. v4.61→v4.62 (BE v2.49→v2.51, FE v4.56→v4.59). |
| 119 | Planning-only, no version bump. User challenged the shape of the post-Day-118 backlog (diminishing-returns audit items, no live gates left); agreed and re-scoped the Analyze Page Redesign (Priority #17) as the one bounded piece of real work remaining. Opus-planned re-verification of the Day 109 decision doc's own §7/§8 execution plan against six sessions of intervening code (Golden Rule 55): 17 decisions and phase structure hold; freeze-safety audit's conclusions survive but for new reasons (parity/backtest-comparability, not forward-test — the freeze itself ended Day 113); 9 corrections found, most importantly two blocks of prescribed on-card copy that described bugs already fixed (Day 112/118) and would have shipped as fabrications. New plan: `ANALYZE_PAGE_REDESIGN_IMPLEMENTATION_PLAN_DAY119.md`, go/no-go GO, not yet built. Zero application code touched. |
| 125 | **Analyze cleanup:** nearest Resistance/Support only, breakout on trader rules (not tested, completed bars, 7 states), Price Structure / Pattern Detection / P/E guide / MR track record removed. Simple S&R engine planned + Fable-reviewed; no in-app chart. Golden Rule 63. v4.65. |
| 124 | **Analyze Page Redesign complete** (Steps 7–8): facts-only Market backdrop first, Full Analysis default, No Trade wording, one VIX band, MR next-open on Forward Test, page checker rewritten (40/40), header price dated. Golden Rule 62. v4.64. |
| 128 | **Data Source Audit Round 2 started:** truth-free audit on 117 tickers, Tradier 400 handling (Golden Rule 65), empty price row dropped when served + audit FAIL + page checker A14 (Golden Rule 66). Opus reviewed both plans. v4.68. |
| 129 | **Alpaca first US source, Tradier leveraged-fund rule, Twelve Data 404/key-leak fix, 16:30 cache cap, ENGINEER.md** (Golden Rules 67-68). v4.69. |
| 130 | Docs-only: ENGINEER.md missed-table covers all days (12 themes), Golden Rule 27 numbering note, 1,212 untracked files pushed (venv/logs left out). v4.69 unchanged. |
| 131 | **Engine bugs fixed:** missing RSI no longer 50, missing SPY described honestly (still no BUY); parity grid 172,800; MR-route note corrected (it was wrong); Golden Rule 69; version strings synced. v4.70. |

---

*This file replaces the need for SESSION_START.md + SESSION_PROMPT_TEMPLATE.md*
*User only needs to reference this ONE file in Claude context*
*For core rules and lessons learned → see GOLDEN_RULES.md*

## Day 130 (summary rotated out at the Day 133 close)

### Day 130 Summary (docs-only, v4.69 unchanged)
- **Engineer persona checked against all days:** `ENGINEER.md`'s "missed" table now covers Days 1-129 (12 new themes from Golden Rules 18-61), not just 127-129. Found `GOLDEN_RULES.md` has no Rule 27 (the replay rule is numbered 29, cited as 27 elsewhere); logged, not renumbered.
- **Pushed 1,212 untracked files** (research, audit, backtest). Left out: another project's `.venv` / `node_modules` (about 200 MB), `.db`, logs, `.playwright-mcp/`, `.vscode/`. Secrets scan clean.
- Nothing else changed; Day 129's priorities stand. Alpaca's in-session bar needs a market day (Mon Nov 23 or later).


## Day 131 (summary rotated out at the Day 134 close)

### Day 131 Summary (engine bugs fixed — v4.70, Golden Rule 69)
- **Missing RSI** no longer counts as 50 (cannot be Strong; may be Decent with 5+ trend checks; a real 0 is kept). **Missing SPY** still gives Unfavorable (no BUY, user's choice) but says "SPY trend unavailable" instead of "below its 200-day". JS and Python changed together; parity grid 172,800 rows, 0 mismatches; original rows unchanged; mutation-checked; two false Technical Read texts fixed. Plan + Opus review: `ENGINE_MISSING_INPUTS_PLAN_DAY131.md`.
- **My own wrong claim corrected:** "the MR route reads Yahoo directly" (stale Known Issues line, Days 128-130) was false; it uses the provider chain first. No code change. Golden Rule 69.
- Version strings in code (footer v4.64, backend 2.57) brought up to the docs. Found, not fixed: smoke audit DRAL RS1 row (predates today).

## Day 132

### Day 132 Summary (no STA code change — v4.70 unchanged)
- Most of the session went on a non-STA task (kept out of the repo on purpose).
- Corrected my own overclaim (a "match" that used an estimated input); added a row to `ENGINEER.md`.
- STA priorities unchanged: Alpaca in-session bar (needs market hours), DRAL RS1 row, refresh `data_audit_latest.json`. Waiting on the user: Alpaca terms, Twelve Data key rotation, US cache clear.


## Day 133

Summary as it stood in CLAUDE_CONTEXT.md: (docs only, v4.70 unchanged)
- **Layered the project docs** into L1 (read every session, about 77 KB, was 391 KB), L2 (`stable/rules/<cluster>.md`, full Golden Rule text) and L3 (`docs/claude/history/`). Plan with Opus review: `design/LAYERED_CONTEXT_PLAN_DAY133.md`. Nothing deleted; checked line by line. Commit `73358520`.
- Cold-start probe passed 5 of 5; two weak spots found and fixed. `/sta-start` and `/sta-end` updated; `/sta-end` Step 6c runs `.claude/check_context_layers.py`.
- STA priorities unchanged: Alpaca in-session bar (market day), DRAL RS1 row, refresh `data_audit_latest.json`.


## Day 134

Summary as it stood in CLAUDE_CONTEXT.md: (v4.71, Trade Setup void-plan banner)
- **Alpaca was not serving the app** (401, stale env in the parent process); a full restart fixed it. 97 of 138 cached frames are Alpaca now; only RIVN and RSP needed their US cache frames cleared.
- **Trade Setup void rule:** live price strictly below the support zone's low (or the plan stop when there is no zone) gives a plain-facts banner, muted numbers, a last-trade tick and "Sizing is off"; the plan numbers stay at the last close. Plan + Opus review `PLAN_VOID_BELOW_SUPPORT_PLAN_DAY133.md`; three passes, audit 124 PASS / 0 WRONG, page checker 52/52 (A15).
- Priorities: refresh `data_audit_latest.json`, Alpaca startup warning (#29), thin tickers, Data Sources tab statement audit.


## Day 135

Summary as it stood in CLAUDE_CONTEXT.md:

### Day 135 Summary (v4.73, Backend v2.61)
- **Data audit refreshed** (117 tickers, after the Nov 24 close, offline replay with `--now`); the stop hook now ignores the generated `data_audit_latest.json`. **`.env` now wins** over a stale launch environment (`backend/env_loader.py`, `/api/health` `env_overridden`).
- **Analyze header** says when prices are a saved copy (VFV.TO: Yahoo rate limit, Canada has one source; `priceFreshness`, A16) and carries two fact lines (`dataNotes`, A17): the Data Sources tab's own thin-data wording (7 of 117 tickers, one shared builder) and, for 19 leveraged funds, the audit's measured comparison with the underlying. No prices changed.
- **Leveraged funds:** audit check C11 (facts only), `reference/leveraged_underlyings.json`, Tradier-blocked grading fixed (NVDL/QPUX no longer FAIL), DRAL/AVGC RS1 audit row fixed (the audit was wrong), QPUX +48% verified with IBKR, NVDL tab line now shows "NVDA x2 that day: +63.0%".
- User decision: thin-ETF close differences (XDRV.TO, CARS.TO, FINN.NE) are not pursued. Data-source work about 85% done (estimate). Plans: `ENV_OVERRIDE`, `STALE_PRICE_AND_LEVERAGED`, `DATA_NOTES`, `NVDL_JUMP_NOTE` (all `_PLAN_DAY135.md`).


## Day 136

### Day 136 Summary (v4.74, Backend v2.62)
- **Data Sources tab finished** (ROADMAP #20 + #16 merged): new attempt log (`providers/attempt_log.py`, `fetch_attempts` in `provider_state.db`) so the tab says "no provider check recorded / answered by X at T / failed at T, saved data shown"; `/api/provenance` has `ohlcv.attempt` and `fundamentals.attempt`; "no key" label; cache-lifetime sentence names the exceptions.
- **Statement audit** `backend/audit_data_sources_tab.py`: 96 PASS, 0 WRONG, 0 MISLEADING, 27 UNVERIFIED (reasons listed). **Rare-state page test** `test_data_sources_rare_states.js`: 25 checks; page check A18; page checker 64/64.
- Found and fixed: three older tests would have polluted the live state file (redirected, guard test); a legacy direct-Yahoo path; unknown attempt state; Market Backdrop audit tolerance (8 false WRONGs); phone overflow of the report path. Plan `DATA_SOURCES_PROVENANCE_PLAN_DAY136.md` (Opus: GO WITH CHANGES).


## Day 137

### Day 137 Summary (v4.75, Backend v2.64)
- **Leveraged Fund Check** (new route `/api/leveraged/<ticker>`, new Analyze card): the underlying's trend rules met (x of 4, the user's Reddit-notes rules), swing and its rank against its own history, daily-reset drag for a 15-session hold, recovery maths. First version was cluttered; redesigned to three tiles after a mock the user approved (claude.ai/artifact/T1wYk7CTuR8qneuBmkCnB4). Two Opus reviews applied. 10 sector funds joined the map/audit (134 tickers).
- **Leveraged Board** artifact (claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd) + skill `/leveraged-board`: STA facts next to live IBKR data (price, bid-ask gap, volume, options-implied swing) for the user's 30 funds on 3 IBKR lists. Generator in `design/artifacts_src/leveraged_board/` (no Opus review: outside the hook).
- **Parked:** remove the Scan Market tab (ROADMAP #31; plan written, Opus review not done). Proof: 104+48+277 tests, card audit 480 PASS 0 WRONG, page checker 102/102, full run ALL OK.

## Day 138

### Day 138 Summary (no version change: v4.75, Backend v2.64)
- **No STA code changed.** Work was on the Leveraged Board artifact (claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd, now version 7) and the `/leveraged-board` skill: Canadian look-alike quotes inside the matched US rows from `ca_matches.json` and the new IBKR list `Canada_Leveraged` (id 129, 10 funds; Canadian contract ids need `@SMART`), the quote time labelled (closed banner also uses the New York clock), each price next to the fund's usual swing and today's move as a multiple of it, a mark for a last trade well outside the bid-ask, and a colour redesign (tiles, coloured labelled dots, day-move pills, watchlist colours, swing gradient).
- **The 10 Canadian funds are NOT in STA** (`/api/leveraged/<ticker>` returns `applicable: false`); ROADMAP #33. The six Global X PowerStock funds have about 7 weeks of history and trade very thinly.
- Proof: 82 board tests (32 at session start), mutation checks, headless-browser page checks. Bug found by the browser: a variable named `dir` shadowed a helper and blanked the chart.
