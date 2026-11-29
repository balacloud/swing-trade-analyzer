# Leveraged Fund Check, redesign v2 (Day 137): three questions, one look

## Context
The first Leveraged Fund Check card (built and stamped Day 137) is correct but cluttered: seven equal-weight blocks, sentences instead of numbers, many "n/a" cells. The user (high-attention, decision-fatigue sensitive, no verdict words) reviewed a published mock and said "i like it": https://claude.ai/artifact/T1wYk7CTuR8qneuBmkCnB4 (source `docs/claude/design/mockups/leveraged_fund_check_mockup.html`). This plan rebuilds the card to match it. Same facts, same route, same maths; a new top layer plus two new derived numbers.

Process (Golden Rules 55/64): copy to `docs/claude/design/LEVERAGED_CARD_V2_PLAN_DAY137.md` -> Opus review (ask the user first) -> build -> `/three-pass` -> stamp `--plan`.

## The design (from the approved mock)
Top: three tiles answering the three questions of a 2-3 week hold.
1. **Is the trend there? (underlying)** "N of 4 rules met" + four chips (met = filled check, not met = hollow cross; shape, not only colour). Rules (the user's own Reddit-notes rules, labelled "not tested", constants named in ONE place): (a) price above a rising 50-day, (b) 20-day above 50-day, (c) ADX above 25 and +DI above -DI, (d) price above 200-day. A rule whose input is missing is "unknown" (dash chip), never "not met"; the count says "N of 4, M unknown".
2. **How wild is it? (underlying)** "6.2% a day" + a ruler: where the current 20-session swing ranks among ALL rolling 20-session windows of the last 2 years of the same series; grey tick = usual (median, always at 50%); pin = today. Caption: "Wilder than every 20-day stretch in the last 2 years" when today's swing is the largest window, else "Wilder than X% of 20-day stretches"; plus "Usual: 2.3%. The fund moves 17.9% a day."
3. **What does holding cost?** "-15.9% in 15 sessions" + one plain caption ("rough estimate, only if swings stay like the last 20 sessions"). When the multiple is unknown or there is no underlying: a dash and one sentence saying what is missing and how to fix it (set the multiple in the map).
Below: one **recovery** row (the 20-day high is the default target: fund +X% -> underlying +Y% smooth path, +Z% with drag) with "Other targets (N)" folded; one **stop** line ("Stop is 20.6% below the buy price. A normal day moves 6.7%. That is 3.1 normal days of room" + two bars; when there is no stop: the typical daily range alone; when the fund has no daily range: say so); a folded **"All numbers"** block (averages, ADX/+DI/-DI, 20/60-day swings, newest bar dates, calendar note); one muted footer line.
Removed: intro sentence, the "facts, not tested" pill (footer instead), the three-averages sentence, the ADX lecture, every n/a cell, two of three recovery rows by default, the footnotes.

## Part 1: backend (`backend/leveraged_check.py`, one place for the maths, Golden Rule 59)
- `RULES` constants (named, with a comment that they are the user's Reddit-notes rules, untested): `ADX_MIN = 25`, rule list.
- `checklist(trend)` -> list of `{id, label, met: True|False|None}` from `trend_facts` (the underlying's); None when an input is missing. Put the four labels in the payload so the page does not own the wording.
- `vol_rank(close, window=20, min_windows=60)` -> `{current_pct, median_pct, rank_pct, windows, is_max}`: rolling population-std (ddof 0, same definition as `realized_vol`) of simple returns over every full window in the series; `rank_pct` = share of windows strictly below the current one (0-100); `is_max` = current is the largest window; None when fewer than `min_windows` windows (new fund): the tile then shows the swing without a ruler and says "not enough history for a ranking".
- Payload additions only (existing keys unchanged, A19 and the audit keep working): `underlying.checklist`, `underlying.vol_rank`, `fund.vol_rank`. Backend v2.64.
- No threshold or label word on swings; the ruler is position against the fund's own history (a fact).

## Part 2: frontend
- `utils/leveragedCheck.js` rewritten (same file, same export name): returns `{head, tiles:{trend, swing, cost}, recovery:{first, more[]}, stop, details[], footer}`. Stop in days = Trade Setup stop % (from `calculateRiskReward(srData)`, the one place the stop is computed) divided by the fund's median daily range % (both already in the payload/plan); only when both exist.
- `components/LeveragedCheck.jsx` rewritten to the mock (Tailwind, same card shell/`data-card-head` markers as the app's other cards, local open/close state for "Other targets" and "All numbers", buttons with `aria-expanded`, phone: tiles stack, recovery row stacks, nothing wider than 390 px).
- `App.jsx`: unchanged wiring (fetch, ticker guard). Footer v4.76.
- Keep test ids stable where possible: `card-leveraged-check`; new: `lev-tile-trend`, `lev-tile-swing`, `lev-tile-cost`, `lev-recovery`, `lev-stop`, `lev-details`.

## Part 3: tests and audits
- `test_leveraged_check.py`: checklist truth table (each rule met / not met / unknown; ADX exactly 25 is NOT above 25; +DI equal to -DI is not above), vol_rank (known series: rank of a spike, a flat-then-wild series, ties, fewer than 60 windows -> None, is_max), payload additions valid JSON; mutation checks (flip each rule operator, ADX_MIN, strict vs non-strict rank, ddof).
- `test_leveraged_check.mjs`: view builder for every state in the mock (SOXL.NE full, GDXU.TO no multiple, NVDL no stop, example 4 of 4, unknown rules, no history for rank, no range, no plan); "no verdict words" and "no NaN/undefined" guards; both sides of the `is_max` caption.
- A19 (`frontend/scripts/lib/analyzeChecks.js`) updated: expected strings derived from the raw API numbers ("N of 4", swing %, rank caption, cost %, recovery first row, stop days when both inputs exist), card absent when not applicable; fixtures in `test_analyze_checks.mjs`.
- `audit_leveraged_card.py` extended: recompute the four rules and the rolling-window rank with separately written maths for all 31 funds; mutation check against the running backend as on the first build.
- `run_all_checks.sh` already runs these.

## Not changed
The route, the drag/recovery maths, the map and its 10 sector funds, the ADX +DI/-DI line in the Technical Read, the mock (stays as the design record; add it to the status board's artifact map at close).

## Open points (decide, do not ask)
- The four rules live in code constants now; making them user-editable is a later item (ROADMAP note), since the user owns the rule list.
- SPCL (name says 2X) and GDXU.TO multiples stay unknown until the user confirms; the card already says how to fix it.

## Verification
1. Python and node unit tests, mutation checks, `audit_leveraged_card.py` 0 WRONG (also run with the formula broken to prove it fails).
2. Real data: SOXL.NE, GDXU.TO, NVDL, QPUX, DRAL (short history -> no ruler state), COPZ, AAPL (no card): numbers equal my Day 137 hand figures (SOXX swing 6.2%, rank = wildest of 484 windows, usual 2.3%; GDX 98th, usual 2.6%; NVDA usual 2.3%).
3. Real page (`ui-verify-checklist.js`, headless 'shell') incl. A19; screenshots at 1280 and 390 px for each state; no horizontal overflow from the card; ticker-switch race check (SOXL.NE then AAPL) repeated.
4. Full `run_all_checks.sh`, three passes, stamp with `--plan`.

---

## Opus review (Day 137)
Read-only review; the reviewer ran the planned rank maths on real saved bars for all 31 funds. Design sound; changes required before the build.

**Verdict: GO WITH CHANGES**

## Changes applied after the Opus review (these override the text above)
1. **Rank denominator.** `rank_pct` = share of the OTHER windows (current excluded) strictly below the current one; `is_max` = current is strictly above every other window. The caption says "every" ONLY when `is_max` is true (never from a threshold like >= 99). A current window of 0 -> None (matches `realized_vol`). Each window is computed with the same population-std maths as `realized_vol` (plain numpy per window, not pandas rolling) and a test asserts `current_pct == vol` exactly. (Counting the current window in gives 99.79 instead of 100 for SOXX/NVDA/NVDL/SOXL: that is why.)
2. **Real span in the caption.** `vol_rank` also returns `first_date` and `span_days`. Ruler ends, caption and aria-label say "in the last N months" when the span is under about 23 months and "2 years" only when it really is. DRAM (DRAL's underlying, 239 days, 146 windows), DRAL (155 days, 89 windows), COPZ (278), SOXL.NE (466), QPUX (477) all get a ruler with the short span said. Verification step 2 corrected: DRAL/DRAM DO get a ruler (89 windows is not below 60); `min_windows` stays 60 and the no-ruler state is tested with a synthetic short series.
3. **Three-valued rules.** A rule with any known-false part is "not met"; it is "unknown" only when no part is false and some input is missing. Tests cover those combinations plus rounded ADX exactly 25.0 (not above) and +DI equal to -DI (not above); strict ">" on the rounded values the page shows. DRAM's rule (d) is really unknown (no 200-day).
4. **Stop wording.** "N normal days of room" is REMOVED (daily ranges do not add up, and it reads as a verdict; the ratio mostly restates the 2xATR stop rule). New plain line: "The stop is 20.6% below the buy price. A normal day's high-to-low range is 6.7%." with the two bars, and the ratio as a bare fact: "3.1 times a normal day's range". When the Trade Setup plan is void (`planStatusFromSr(srData, live).void`), the line says "The Trade Setup plan is void (price is below its support zone); stop shown for reference" or leaves the stop out. App.jsx passes the void status into the card. This changes one line of the approved mock; the mock is updated to match.
5. **Folded content stays in the DOM** (`hidden` attribute, not conditional rendering) so A19 keeps checking every recovery row and the underlying's ADX/+DI/-DI with both folds closed. A19 expected strings rewritten to the new copy, including the U+2212 minus on the cost tile. The error card keeps the word "unavailable"; the head keeps `data-card-head` (A6 measures body content). The details row is labelled "<underlying> ADX, +DI, -DI" (the only underlying ADX left on the page; the Technical Read DI line is the FUND's).
6. **States defined in the view builder and tests:** no underlying (QPUX/SPCL: trend tile "no underlying matched", swing tile shows the FUND's own swing and rank labelled with the fund symbol, so `fund.vol_rank` is used), underlying fetch error, fund fetch error, `map_error`, drag missing while the multiple is known (underlying swing None), empty recovery (price at its closing high: "No higher close in the last 20 sessions" line, no table), first recovery row not the 20-day one (label from `r.window`: 20-day / 60-day / 1-year high), all four rules unknown, void plan.
7. **Accessibility:** screen-reader text "met" / "not met" / "unknown" on every chip, `aria-controls` on both toggles, `aria-label` on the ruler uses the caption text, NO `aria-live` on the app card.
8. **Wording note, on purpose:** "N of 4 rules met" is a count of the user's own rules and sits near the "criteria met" idea removed Day 126; the user approved it with eyes open. The EXAMPLE state of the mock is test fixture only, never app code.
9. **Verification additions:** DRAM/DRAL short-span caption, QPUX no underlying, price-at-high fixture, void-plan fixture, A19 run with both folds closed.
