# Leveraged fund "underlying read" + structure-stop fact (Day 139)

## Context
User asked how STA's support/resistance, breakout and mean-reversion modules behave on the Leveraged Board funds, and how to improve them using what traders commonly agree on (no backtest). I ran all three engines on 31 funds + underlyings (2 Dec 2026, saved bars to 1 Dec). Findings:
- S&R: stop = 2 ATR below buy is 30-48% of price on SOXL/SPCL/DRAL/QPUX/SOXL.NE/TECL; 20 of 31 plans have reward:risk < 1; NVDL/COPZ/URAA have no support in the 20% window; zones are 1 turn on 18 of 62 nearest zones.
- Breakout: 25 of 31 `NOT_READY`; fixed bands (5% chase, 3% watch) are not scaled to a fund moving 5-20% a day.
- MR (RSI(2) < 10, above 200-day): tested on stocks only; MSFU fires today; AVGC/COPZ/DRAL/SPCL have < 200 bars.
- User's Reddit research (AI-summarised, thin): signals on the UNDERLYING, trade the fund (3 of 4 answers); stop at market structure with ATR only as a distance check; size by 1% risk with a 10-20% cap; stops can gap; NO common breakout rule; MR rules seen use RSI(14) < 30 on the underlying + 200-day, not RSI(2).

Already in STA (verified by reading code, so NOT rebuilt): position sizer (`positionSizing.js`, "Size this plan →", settings default risk 2% / max 25% / VIX scaling); card line "Your stop vs normal movement" (`leveragedCheck.js:127-145`). The user's sizer defaults (2% / 25%) differ from Reddit's 1% / 10-20%: user's own setting, mention only, do not change.

## Scope (small, facts only, labelled "common trader rules, not tested", no verdict words)
Not changed: stop rule (`sr_plan.trade_plan` + `riskRewardCalc.js` stay 2 ATR, Golden Rule 59: two copies, trading-sound is not safe-to-ship), breakout rules, MR rules/`MR_RULES`, position sizer, any backtest.

### 1. Underlying read (backend)
`backend/leveraged_check.py::build` already fetches the underlying frame `udf` (no extra fetch). Add `underlying.read`, each part in its own try/except -> None + a note, never a 500, never a made-up number:
- `levels`: `simple_sr.compute_simple_sr(udf)` -> nearest support zone and resistance zone {low, high, swings}, plus `confirmedThrough`.
- `breakout`: `breakout_detection.detect_breakout(prepared frame)` -> status, pctFromLevel, breakoutLevel (needs >= 80 bars, else null + reason).
- `rsi`: RSI(2) and RSI(14) from `mean_reversion.calculate_rsi_short(close, period)` (one RSI function, Wilder ewm); `pct_vs_sma200` from existing `trend_facts`.
Frame hygiene: same completed-bar frame `_frame` already returns (drop_forming_bar is idempotent in simple_sr).

### 2. Card (frontend)
- `leveragedCheck.js`: new `underlyingRead` view-model block; `LeveragedCheck.jsx`: one compact block "What <UNDERLYING> shows" with three plain rows (levels, breakout state in the engine's own plain words, RSI(2)/RSI(14)/vs 200-day) + one label line "Common trader rules, not tested. Reddit notes: dip rules seen on 3x funds use RSI(14) under 30 on the underlying with the 200-day." No colour grade, no pass/fail.
- Stop line: add (a) structure fact "The support zone's low edge is X, Y% below the buy" read from the nearest support zone (see Opus change 3: one shared `nearestZone` helper, `riskRewardCalc.js` untouched) and (b) one sentence "A 2x or 3x fund can gap through a stop, so a loss can be bigger than planned."
- Mock FIRST (approved before any JSX): HTML mock of the card with real numbers for SOXL.NE and NVDL; user approves.

### 3. Mixed results handled
No underlying (QPUX, SPCL): block says "no underlying matched". < 80 bars: breakout row says why. No support zone: levels row says none in window.

## Critical files
backend/leveraged_check.py, backend/test_leveraged_check.py, backend/test_leveraged_route.py, frontend/src/utils/leveragedCheck.js, frontend/src/components/LeveragedCheck.jsx, frontend/src/utils/riskRewardCalc.js (read-only `zoneLow`). Reuse: simple_sr.compute_simple_sr, breakout_detection.detect_breakout/prepare_breakout_frame, mean_reversion.calculate_rsi_short.

## Verification
- Backend unit tests: read block values vs direct engine calls on a fixed frame; each part missing -> null + note; frame < 80 bars; no verdict words; payload JSON-safe (NaN -> None).
- Real-data run on all 31 funds via /api/leveraged: compare each `read` to the engine's own /api/sr, /api/breakout, /api/mr/signal on the underlying (must match to the cent).
- Frontend: view-model unit tests; `ui-verify-checklist.js` page check (headless 'shell'), A19 reads every number with folds closed; mutation checks (break each rule, tests must fail).
- `/three-pass`, stamp with `--plan` this file after Opus review. Update ROADMAP, KNOWN_ISSUES (RSI-label note), AUDIT_COVERAGE_LEDGER, status docs at /sta-end.
- Ask the user before any Fable review run.

## Open (decided, not asked)
Hold-time research (#5) came back empty: 10-day MR hold unchanged.

## Opus review applied (Day 139, verdict GO WITH CHANGES; claims 1 and 3 re-checked in code by me)
1. RSI: `mean_reversion.calculate_rsi_short` is not seeded Wilder (ewm adjust=True, no seed; RSI(14) differs until ~120 bars). RSI(2) is unaffected (matches /api/mr/signal). RSI(14) is shown only with >= 100 completed bars (else null + reason) and is checked against `audit_ref.wilder_rsi` within a tolerance, NOT against a route (none returns RSI(14)). The Analyze page's own RSI(14) is the JS `calculateRSI`; the Rule 63 check compares to that.
2. Real-data comparison with /api/sr is run AFTER THE CLOSE or with the same `current_price` (the route uses the forming bar mid-session). /api/mr/signal reads '1y', so only RSI(2) is compared.
3. No `zoneLow` in `calculateRiskReward` (it has 3 consumers + Python twin `sr_plan.trade_plan`). Extract one `nearestZone(zones, side)` helper from `planStatus.js:35` / `keyLevels.js:34`, used by both and the card; pass `srData` to LeveragedCheck; format like KeyLevels; hide the zone line when `planVoid` or `meta.zones` is missing.
4. Also update: `backend/audit_leveraged_card.py` (independent recompute of levels, breakout, RSI), `frontend/scripts/lib/analyzeChecks.js` A19, `frontend/scripts/test_leveraged_check.mjs`, confirm `build_board.py` / the skill ignore the new `underlying.read` key, check `run_all_checks.sh`.
5. Breakout words: show the Breakout card's `humanAction` text, never the raw status code. Its advice phrases ("don't chase", "failed") are decided in the mock; if dropped, add them to A19's verdict regex.
6. Every row names its symbol (fund vs underlying) so it never sits unlabelled next to the fund's own Breakout/MR card (Rule 63).
7. Errors: catch `SimpleSRError` / `ValueError` and return the engine message; anything else logs ticker + class name and returns null + class. No bare except. Section 3 adds the S&R minimum of 60 bars.
8. Payload: only nearest support, nearest resistance, `confirmedThrough`; through `clean()`; JSON-safe test (flat series -> RSI NaN).
9. Gap sentence uses `data.multiple` ("a leveraged fund" when null), not a fixed "2x or 3x".
10. Verification adds: mutation check per part; fixture with no `volume` column (must go through `prepare_breakout_frame`); tests at 59/60 bars (S&R) and 79/80 (breakout); timing of /api/leveraged for one fund and the 31-fund run; A19 with folds closed.
Nits taken to the mock: fold the read into "All numbers" if the card feels long; show vs-200-day once (the chip already says it); put the Reddit RSI(14) < 30 line as a footnote, not beside the number.

## Final decisions (user, Day 139, after the persona/engineer read)
- Block sits UNDER the recovery row, visible (not folded). Inside the Leveraged card only: regular stocks unchanged; no note on the Trade Setup / Breakout / MR cards.
- RSI(14) DROPPED (folklore, not seeded Wilder in our code, Reddit rule looked overfit). Show RSI(2) only, as a whole number, labelled with the underlying symbol. This removes the 100-bar RSI rule and the audit_ref RSI(14) check; RSI(2) is compared with /api/mr/signal on the underlying. The Reddit RSI(14) line is not shown.
- Add a test that the existing sizer gives a small position for a 30% stop (persona: sizing matters most).
