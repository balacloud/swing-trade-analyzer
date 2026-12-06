# Add TQQQ.TO (and TQQQ) to STA's fund list, and fix the mixed-up Trade Setup in market hours

## Context
You pasted TQQQ.TO (BetaPro 3x Nasdaq-100) and want STA to handle it, and NVDL.

- **NVDL is already handled.** `/api/leveraged/NVDL` answers: 2x, follows NVDA, with trend rules, levels, drag estimate and recovery maths. It only needs the Trade Setup fix below, which applies to every ticker.
- **TQQQ.TO and TQQQ are not in the fund list**, so no Leveraged Fund Check card appears.
- **Trade Setup mixes two prices while the market is open.** `/api/sr` places support and resistance around today's unfinished price; the card measures from the last completed close. Today on TQQQ.TO: target $25.65 below the card's close of $27.03, reward:risk 0.1.

## Part A: fund list
| File | Change |
|---|---|
| `backend/reference/leveraged_underlyings.json` | `TQQQ` -> `QQQ`, 3x, measured. `TQQQ.TO` -> `TQQQ`, 1x, twin (same pattern as `SOXL.NE` -> `SOXL` -> `SOXX`) |
| `backend/providers/fallback_policy.py` | add `TQQQ`, `TQQQ.TO` to `NO_TRADIER` (a test requires every mapped fund there) |
| `backend/audit_universe.txt` | add `QQQ`, `TQQQ`, `TQQQ.TO` (134 -> 137) so the data audit covers them |
| `backend/test_leveraged_tracking.py` | map checks for the two new entries and the chain `TQQQ.TO` -> `TQQQ` -> `QQQ` |

Measured on Yahoo daily returns to Dec 3 (60, 252 and 360 days): TQQQ.TO against TQQQ correlation 0.999+, beta 1.005-1.009; TQQQ against QQQ 0.999+, beta 2.89-2.94. Measured, not checked against the prospectus.

## Part B: Trade Setup uses one price
**Rule:** levels and plan are placed around the **last completed close**. The live price never moves them; it only adds a note.

This **reverses a Day 126 choice** (the live price decided which side a zone is on). It matches the Day 126 and Day 133 choice that the plan does not move with live ticks, and what the Leveraged Fund Check card already does.

1. `backend/sr_plan.py`: new pure helper `levels_price(done_close, live_price)`: the completed close; if missing or NaN, the live price, with a log line.
2. `backend/backend.py` (`/api/sr`, simple engine only): compute `df_done` before the levels; pass `levels_price` to `compute_simple_sr` and the support/resistance window; add `meta.levelsPrice`. `currentPrice`, day change and volume stay live. Legacy engine unchanged. `simple_sr.py` unchanged.
3. `frontend/src/utils/keyLevels.js` and `components/KeyLevels.jsx`: "% above/below" and the "Price is ..." line measure from the same close (reuse `lastCompletedClose` in `utils/planStatus.js`, moved if needed to avoid a circular import).
4. `frontend/src/utils/planStatus.js`, `PullbackPlan.jsx`, `App.jsx`:
   - the "Measured at ..." note reads `meta.levelsPrice`;
   - the existing "below the support zone" warning now works mid-session;
   - new muted fact line for the opposite case: "Last trade $X is above this plan's target ($Y)". Without it, a big up day would leave a target under the price with no note.
5. Audits: `backend/audit_cards.py` (`TS-live-side`, zone checks, `TS-V3`) judge against the bars' last completed close; `backend/audit_leveraged_card.py` can compare levels with `/api/sr` during market hours too.

Preview for TQQQ.TO at the Dec 3 close (computed read-only with the app's engine): Buy $27.03 (inside the $25.65-27.06 zone), stop $22.77, target $28.78, reward:risk 0.41. With the price near $25.3, the card should say the last trade is below the support zone, and sizing is off.

No verdict, backtest or paper-trading logic reads these levels; confirm by a caller search during the build.

## Verification
- Tests: new cases in `backtest/test_simple_sr.py` or a `sr_plan` test (completed close, NaN, missing, forming bar), `test_key_levels.mjs`, `test_plan_status.mjs`, `test_analyze_checks.mjs`, `test_audit_cards.py`, `test_leveraged_tracking.py`, `test_tradier_fallback_rule.py`.
- Mutation check: pass the live price again and confirm the new test fails.
- `./run_all_checks.sh`.
- Restart the backend, then the real page for **TQQQ.TO, TQQQ, NVDL, SOXL.NE, NVDA** at 1280 and 390px: fund card present for the four funds, one price story in Trade Setup and Key Levels, no console errors. Best checked while the market is open.
- `audit_leveraged_card.py` for the new funds; data audit on `QQQ`, `TQQQ`, `TQQQ.TO` (including TQQQ's 2-for-1 split of Nov 2025: no false jump).

## Not included
- The wrong "rate limit" message for symbols that do not exist (`QQQ.TO`).
- Changing or removing "turned here N x".
- The Leveraged Board artifact.

## Process
After approval: copy to `docs/claude/design/TQQQ_FUND_AND_LEVELS_PRICE_PLAN_DAY140.md`, Opus review, apply its changes and tell you what changed, build, `/three-pass`, stamp with `--plan`. Commit only when you ask.

## Opus review (2026-12-04): GO WITH CHANGES. All applied.
1. MUST page checker A15 (`analyzeChecks.js`): the "Measured at" note compares with `meta.levelsPrice`; mustFail case for a note quoting the live price.
2. MUST `audit_cards.py`: price, Key Levels % away, price-state line, zone invariants and TS-V3 use the levels price; `TS-live-side` becomes a real check (levelsPrice = last close, else WRONG); the forming-bar UNVERIFIED branch of TS1d becomes WRONG.
3. MUST the above-target line gets its own test id (`plan-above-target`), A15 expectation and a TS-V5 audit statement. Price at or above the target counts when strictly above; equal = no line. Sizing stays on.
4. MUST route test with a fake provider and a forming bar below the support zone; mutation check must fail it.
5. MUST pass the completed close explicitly (same row `plan_entry` uses), rounded to 2 dp.
6. SHOULD `meta.levelsPrice` is the one source in the frontend; fall back to the last completed close only when missing.
7. SHOULD proximity window (simple engine) built from the levels price.
8. SHOULD when the bar is forming and no usable live quote exists, still show the "Measured at the last close" note.
9. SHOULD comments, route docstring, `services/api.js`, API contract updated.
10. SHOULD `build('TQQQ.TO')` test; note audit universe 134 -> 137.
11. SHOULD data audit also looks for a jump on TQQQ.TO itself.
12. SHOULD tests: levelsPrice differing from currentPrice in key levels and plan status; above-target cases.

## Changes found in the three review passes (2026-12-04)
- `meta.levelsPrice` is taken from the engine's own `currentPrice`, so it is never an unusable number.
- With no pullback plan (NVDL: no support within 20%), Key Levels now shows the "Measured at the last close" note while today's bar forms or when the live price differs from that close. Page checker A15 follows the same rule. This is the approved rule (the live price only adds a note) applied to a case the plan did not list.
- The "price is missing" log line names both fields.
