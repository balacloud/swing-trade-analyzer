# Leveraged Fund Check block + stock-take of the user's 30 funds (Day 137)

## Context
User trades 2-3 week holds on 2x/3x funds and will not enter sideways or choppy markets. Checking SOXL.NE against STA (Day 137) showed STA's data is right (closes match the chat's numbers; SOXL.NE and SOXL move the same each day, corr 0.999) but STA never answers the leveraged-fund question: is the UNDERLYING trending and calm enough to hold? Real numbers: SOXX swings about 6.2% a day (last 18 sessions), SOXL.NE about 18%; at that level the daily-reset drag for a 15-session hold is about 17% (formula 1/2 x L x (L-1) x sigma^2 x days), far above the chat's 10%/month guess. STA has: fund-only trend checks and ADX (TechnicalRead), ATR stop sizing (Trade Setup), leveraged-to-underlying correlation (`dataNotes.tracking`, `reference/leveraged_underlyings.json`), VIX in Market Backdrop. It lacks underlying trend, realized-volatility context, drag estimate and recovery math. The user answered "yes" to both: build it for the funds already covered AND bring the 10 sector funds in.

"Volatility" here is REALIZED volatility from daily closes STA already holds, NOT implied volatility (no options data in STA's providers; VIX stays where it is, in Market Backdrop). Implied vol = a separate later item.

Process (Golden Rules 55/64): save as `docs/claude/design/LEVERAGED_FUND_CHECK_PLAN_DAY137.md` -> Opus review (ask user first) -> build -> `/three-pass` -> stamp `--plan`. Note: the Scan-tab removal plan (ROADMAP #31) is separate and parked.

## Stock-take (the user's 30 funds, from the three IBKR watchlists)
- List 1 (9): QPUX, DRAL, SPCL, UBOT, URAA, COPZ, GDXU (= GDXU.TO in STA), SOXL (= SOXL.NE in STA), AVGC. All cached.
- List 2 (11, single-stock 2x): NVDL, AAPU, MSFU, METU, GGLL, NFXL, AMZU, TSLL, BRKU, ELIL, COTG. All cached.
- List 3 (10, sector): TECL, ROM, FAS, UYG, CURE, UGE, ERX, DIG, UTSL, DRN. NOT in STA (cache or map). All US-listed, so the normal chain serves them.
- `leveraged_underlyings.json` has 22 entries; 20 have an underlying; QPUX (quantum basket) and SPCL (space) have none; GDXU.TO has GDX but no multiple.
- Thin or new: COPZ (no price on the list, short history), AVGC (~500 shares/day); BRKU, ELIL, UBOT, SPCL under 50K/day.

## Part 1: backend `leveraged_check` (one place for the maths, Golden Rule 59)
- New `backend/leveraged_check.py`, pure functions plus one orchestrating call, reading `LEVERAGED_MAP` via the existing loader in `data_quality.py` (L316-330).
- Walk the map from the fund to the first non-leveraged underlying (max 2 hops: SOXL.NE -> SOXL -> SOXX). Fetch the underlying's bars through `providers/orchestrator.get_ohlcv` (normal chain, breaker, cache, attempt log).
- Facts returned (all plain numbers, no verdict words):
  1. Underlying trend: close vs 20/50/200-day averages, whether the 50-day is rising, ADX with +DI and -DI (reuse the backend ADX the app already computes for `/api/adx`; find it first and reuse, do not write a third copy).
  2. Realized volatility: standard deviation of daily returns over the last 20 sessions, for the underlying and for the fund; fund's average daily range.
  3. Drag estimate for a 15-session hold: 1/2 x L x (L-1) x sigma_underlying^2 x 15, labelled "rough estimate, not a forecast". Uses the fund's own multiple (2 or 3); no multiple known -> skip, say so.
  4. Recovery table: for the fund's last close and a few reference levels from its own saved bars (20-day high, 60-day high, last 52-week high that is not split-flagged), the fund gain needed and the underlying move that implies on a smooth path (gain^(1/L)), plus the same with the drag added.
  5. Stop width: fund's median daily range next to the Trade Setup stop distance (facts only).
- Source and honesty: say which bars (underlying symbol, newest date, bars used); skip a number whose input is missing (no fake zeros, Rule 44); a 1-source or short-history underlying says "not enough history (N bars)".
- No thresholds, no "too choppy" label (user sets his own line; Facts, Not Verdicts).
- New route `GET /api/leveraged/<ticker>` (not folded into `/api/stock`, so non-leveraged tickers and the first paint pay nothing). Returns `{applicable:false}` for unmapped tickers. Backend v2.63.

## Part 2: frontend block
- `utils/leveragedCheck.js` (pure view builder, same style as `dataNotes.js`) + a small card `components/LeveragedCheck.jsx` rendered under the Analyze header only when `/api/leveraged` says applicable; fetched after the main analysis returns, errors say so, never blank.
- Shows: underlying trend line, ADX (+DI/-DI) for the underlying beside the fund's, the two volatility numbers, drag estimate, recovery table, stop-width line. Copy in simple English (Rule 62), every convention labelled "not tested".
- ADX stays as one line in the Technical Read (not a gate). Add +DI/-DI to that line so it cannot read as "trending up" when it is trending down.
- Page check A19 (`lib/analyzeChecks.js`) + fixtures in `test_analyze_checks.mjs`; view tests `test_leveraged_check.mjs`.

## Part 3: bring the 10 sector funds in
- Measure each fund against its candidate underlying on saved bars (same method as Day 135 C11: correlation, beta, multiple): TECL/ROM -> a technology ETF (test XLK and VGT), FAS/UYG -> financials (XLF), CURE -> health care (XLV), UGE -> staples (XLP), ERX/DIG -> energy (XLE), UTSL -> utilities (XLU), DRN -> real estate (XLRE/VNQ). Pick by measured fit, not by name; record `basis: measured`.
- Add them to `reference/leveraged_underlyings.json` and to the watchlist/audit ticker file so the data audit covers them; run the audit on them (Round 2 checks C1-C11).
- `QPUX`/`SPCL`/`GDXU.TO` stay as they are (no clean underlying / no multiple); the block says "no underlying matched" instead of guessing.

## Out of scope
Implied volatility or options data; any BUY/AVOID-style verdict or "too choppy" cutoff; backtesting the checklist; changing the engine; Scan tab removal (ROADMAP #31).

## Verification
- Backend unit tests `test_leveraged_check.py`: drag formula on known numbers, gain^(1/L) recovery on known numbers (the chat's table: +61% -> ~+17%, +101% -> ~+26%, +348% -> ~+65% at L=3), missing multiple, short history, one-hop and two-hop map walks, unmapped ticker, flat bars, NaN; route test with throwaway DBs (same redirect pattern as `test_provenance_route.py`, including `attempt_log.DB_PATH`).
- Real data: SOXL.NE -> SOXL -> SOXX must give about 6.2% daily SOXX volatility and the Nov 27 close $9.10; compare against my Day 137 hand check (SOXL.NE 20d stdev 17.9%, SMA20/50/200 12.55/23.75/30.63).
- Page: Puppeteer ('shell') on SOXL.NE, NVDL, DRAL, AAPL (not applicable, no block), QPUX (no underlying); 390 px and desktop screenshots; A19 mutation check (break the drag line, check must fail).
- Statement audit: add the new block's sentences to a small audit like `audit_data_sources_tab.py` (recompute each number from the cache DB; 0 WRONG).
- `run_all_checks.sh`, three passes, stamp with `--plan`.

---

## Opus review (Day 137)
Read-only review against the code and the cache DB. The plan is sound and in scope (facts only, own route, engine untouched) but had factual errors and traps that would break existing tests and audits.

**Verdict: GO WITH CHANGES**

## Changes applied after the Opus review (these override the text above)
1. **ADX reuse.** There is no `/api/adx` route. The page's ADX is `backend.calculate_adx()` (`backend.py:378`, returns `{adx, di_plus, di_minus, trend_strength}`), served as `/api/sr` `meta.adx`. Reuse it. It lives inside the Flask module, so importing it from `leveraged_check.py` would be circular: move it to a small `indicators.py` and re-export it from `backend.py` (keeps `B.calculate_adx` working in `test_indicators.py`, `test_sr_volume_unavailable.py`, `indicator_golden.py`). Do NOT touch `mean_reversion.calculate_adx` (pinned to differ on tie bars), `audit_ref.wilder_adx` (independent on purpose) or the frozen backtest copies. Use completed bars (`market_time.drop_forming_bar`) for the underlying too. Fetch with `get_data_provider().get_ohlcv(t, '2y')` (a method, not a module function).
2. **Map facts and walk.** The map has 22 keys = 21 funds + `_about`; 19 funds have a reference (not 20). Walk: follow while the reference is itself a key; effective multiple = product of multiples (SOXL.NE 1 x SOXL 3 = 3); any null multiple skips drag and implied-move; skip `_`-keys; visited set for cycles; a third hop that still lands on a key returns an error, never a silent stop.
3. **GDXU.TO, QPUX, SPCL.** GDXU.TO HAS an underlying (GDX), only its multiple is null: show GDX trend and volatility, skip only drag and implied-move. QPUX (multiple 2, no reference) and SPCL (neither) show fund-only facts (fund volatility, fund gain needed) and "no underlying matched" only for the underlying items.
4. **Volatility definition pinned.** Simple daily returns, last 20 completed sessions, population std (ddof=0) (this gives the 6.2% SOXX figure; ddof=1 gives 6.4%). The card shows sigma, its window and the hold length (a named parameter, default 15). Wording: "if the next 15 sessions swing like the last 20". The 60-session sigma is 4.2% (drag under half), so the window is always shown. Drag is a log-return gap: show it as a percent too (about 0.18 log = about 16.6%). One line: "second-order estimate, ignores fees and financing, rough at swings this size".
5. **Recovery.** Smooth case = (1+G)^(1/L) - 1, labelled "best case: no swings; real swings need more". With drag = ((1+G) x e^D)^(1/L) - 1 (log form, never add percentages).
6. **Highs.** Taken from the split-adjusted frame (`split_adjust.adjust_for_splits`, same as the served frame). Closes, not intraday highs (stated on the card). Drop the vague "split-flagged" wording: skip a level only when the fund's own integrity check reports an unexplained jump inside that window.
7. **Daily range and stop.** Use the MEDIAN daily range everywhere (the plan said average in one place). The Trade Setup stop comes from the `/api/sr` payload the page already has (`sr_plan.py`); the new route does NOT recompute it (Golden Rule 59); the frontend builder takes it from there.
8. **Part 3 consequences.** Adding the 10 funds to the map forces adding them to `providers/fallback_policy.NO_TRADIER` (`test_leveraged_tracking.py:73-75`, `test_tradier_fallback_rule.py:133-142`): **Tradier leaves their price chain**, a real source change, said in the close notes. Add the measured underlyings (from XLK, VGT, XLF, XLV, XLP, XLE, XLU, XLRE, VNQ) to `backend/audit_universe.txt` (the 117 list) so C11 does not report "not in this audit run". Only XLK, XLF, XLE are cached today; fetch the rest and the 10 funds first, then measure. Update the map's `_about` text (it says "ONLY by the audit's C10"; it is C11 and now has a second user). "117" mentions in comments and docs are updated; no test checks the exact count.
9. **run_all_checks.sh.** Backend tests are listed by hand (L24). Add `test_leveraged_tracking` and the new `test_leveraged_check`.
10. **Statement audit T4.** `backend/audit_statements.py:118` matches `Trend strength \(ADX\): ([\d.]+) · (20 or more|below 20)`. Put the +DI/-DI text AFTER the existing ADX sentence (or update the regex and `test_audit_statements.py` together). `deriveTechnicalRead` (`categoricalAssessment.js:859`) reads only `adx`; `di_plus`/`di_minus` already reach `adxData`.
11. **Frontend wiring.** New `fetchLeveragedCheck(ticker)` in `api.js` returning the payload whole, plus a pass-through test (like `test_api_stock_passthrough.mjs`; `fetchStockData` lists fields one by one). Render in `App.jsx` after the `describeDataNotes` lines (~L1025-1029). Guard the card by ticker and reset it on ticker change (a quick switch must never show SOXL.NE's card on AAPL). Page check A19 goes in `frontend/scripts/lib/analyzeChecks.js` (`CHECK_IDS` L24, names map, count comment 16 -> 17) with fixtures in `scripts/test_analyze_checks.mjs`.
12. **More tests.** GDXU.TO (underlying present, multiple missing); a cyclic map and a three-hop map; the averages shown: the card states which averages it uses (underlying 20/50/200-day simple; the fund's own ruler uses the 21-day EMA).
13. **Docs at close.** API_CONTRACTS for `GET /api/leveraged/<ticker>` (Backend v2.63); statement audit for the card recomputes from the cache DB with the same split adjustment and the same ddof.

## Engineer-lens additions (ENGINEER.md checklists, Day 137; added after the Opus review)
- **Limits (Performance):** the route reads the underlying through the normal chain and cache (one in-flight fetch per ticker, the per-ticker lock); it is called only for mapped funds and only once per ticker switch. The 10 sector funds plus about 9 underlyings are one-time fetches (about 19 calls, inside Alpaca's 200/min). No new call on a rate-limited source for an unmapped ticker.
- **Exceptions:** an underlying fetch failure returns the fund-only facts plus `underlying_error` (provider and exception CLASS only, never exception text, never a URL), logs with the ticker, and is NEVER a 500 or a fake zero. The attempt log records it like any fetch.
- **Valid JSON:** every number that can be NaN or inf becomes `null` before `jsonify`; a test posts an all-flat series (sigma 0) and a 1-bar series.
- **Missing is not zero:** sigma 0 on flat bars is "not enough movement to measure", not 0.0%; a drag of 0 only when sigma is really 0 with enough bars.
- **Calendars:** the fund (.NE/.TO) and the US underlying trade on different holidays. Each series gets its own volatility and averages; nothing is computed across the two on a date-by-date basis. The card states the underlying's newest date and the fund's newest date, and says when they differ.
- **Basis:** fund bars and underlying bars may differ in dividend adjustment; the card names the source of each series (cache `source`), and the recovery uses only the fund's own saved bars.
- **One label, one number (Rule 63):** the fund's ADX (Technical Read) and the underlying's ADX (new card) are labelled with their symbol each time, never "ADX" alone.
- **Falsy zero:** every render guard uses `Number.isFinite`, never `value &&` (React 0 bug).
- **Testing:** mutation checks (flip the drag exponent, drop the log form, swap ddof, skip the visited-set) must each fail a test; both sides of the hold-length and window boundaries; a real-data comparison against my Day 137 hand numbers (SOXL.NE 20d stdev 17.9%, SMA 12.55/23.75/30.63, SOXX Nov 27 close) and a second source (IBKR snapshot for the SOXX close if reachable).
- **Rollback:** one line: remove the `LeveragedCheck` render and the route registration; the module and map entries are inert.
- **Close:** add the misses and habits to `history/ENGINEER_LOG.md`.
