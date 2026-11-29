# Leveraged Board: a separate artifact and a skill (`/leveraged-board`) that pairs IBKR live data with STA's Leveraged Fund Check (Day 137)

## Context
The user holds 29 leveraged ETFs on three IBKR watchlists (AI_Leveraged id 122, Rotation_4_Single_Stock_2X id 128, Rotation_2_Sector_Leverage id 126) and wants ONE page that shows all of them at a glance so that deciding costs little attention, plus a skill that refreshes it. STA (backend :5001) already computes, per fund, the underlying's trend rules met (x of 4), the swing and its rank, the daily-reset drag and the recovery maths (`GET /api/leveraged/<ticker>`, shipped Day 137). IBKR adds what STA does not have: live price and day change, bid/ask spread, today's volume, and the options market's own expected daily swing (`implied-vol-underlying`, returned for funds that have options). Together they answer "is it calm, is it trending, can I get in and out, and is the market pricing more or less swing than it has delivered". The page is a separate artifact (not the old Leveraged ETF Board `HdErxTqUhq8KYs6McSU5V7`, which stays as the adopted-rules page).

Scope note on process (Golden Rules 55/64): the files live outside `frontend/src`, `frontend/scripts` and `backend` (so the stop hook does not cover them): a generator `docs/claude/design/artifacts_src/leveraged_board/build_board.py` (stdlib only), its tests, and the skill file `.claude/commands/leveraged-board.md`. No STA app code changes. No Opus review was run for this plan (offered to the user at close).

## Design (decision-fatigue first, facts only, no verdict words)
1. **One sentence at the top** that answers "is there anything to decide today": "0 of 29 funds meet 3 or more of your 4 trend rules." (count of the user's own rules; the threshold 3 is a display line only, stated on the page).
2. **Scatter "Where your funds sit":** x = trend rules met (0 to 4), y = swing rank of the underlying among its last-2-years 20-day windows (wildest at the top). Dots labelled, collision-relaxed. The corner "more rules met, calmer" is shaded softly. Hover/tap a dot highlights its row.
3. **One compact row per fund** (grouped by IBKR list, filter chips, sort buttons: Rules met, Calmest, Tightest spread, Biggest day move, List order): fund + underlying, IBKR last price and day %, rules met x/4 with four squares, underlying swing with mini ruler, fund swing, 15-session drag, "options expect X% a day / fund moved Y% a day" (IBKR vs STA), spread % and volume (IBKR). Tap a row for recovery to the 20-day high and the stop note.
4. Missing data is said once per row, never zero: STA backend down -> IBKR-only columns and a banner; fund not in STA's map -> "no STA data"; IBKR field null -> dash; market closed (newest trade older than 30 minutes at generation) -> banner "quotes are from the last session; spreads are wider than during the day".
5. Footer: data sources and as-of times, the rules' origin ("your Reddit notes, not tested"), the IV definition (the fund's own options), "facts only".

## Parts
A. `build_board.py IN.json OUT.html`: reads the IBKR snapshot JSON the skill writes, fetches `/api/leveraged/<sta ticker>` from the running backend (IBKR symbol -> STA ticker map: GDXU -> GDXU.TO, SOXL -> SOXL.NE; everything else the same), merges, renders one self-contained HTML page (dark-first tokens + light, inline data, no external fetch). Pure helpers (`spread_pct`, `parse_snapshot`, `sta_ticker`, `rules_met`, `summary_line`, `market_closed`) are unit-tested.
B. `test_build_board.py`: helper tests + a render test (every fund present, no NaN/undefined/Infinity, valid embedded JSON, phrase correct for 0 / 1 / 5 qualifying funds, missing STA, missing IBKR fields, stale quotes).
C. Skill `.claude/commands/leveraged-board.md`: steps (1 resolve the three watchlists by name with `get_watchlists`, read members with `get_watchlist`; contract ids come from the lists, never from a symbol search, Golden Rule 58; 2 `get_price_snapshot` in batches of at most 20 contracts with fields last, bid_ask, volume, change, implied_vol_underlying; 3 check STA is up (`/api/health`), write the IN.json; 4 run the generator; 5 publish with the Artifact tool, first time new then always `url` = the board's URL; 6 report in plain English: the top sentence, what changed since the last run, what was missing). Honest limits stated in the skill.
D. Memory: the board URL and the three list ids; the skill pointer.

## Verification
Unit tests; run the skill end to end today (live IBKR + live STA); screenshots at 1280 and 390 px; every number on the page recomputed from the inputs by an independent check in the test (spread, rules count, drag, sorting); the artifact published private.

## Not in scope
Alerts, scheduling, any buy/sell wording, orders (the IBKR connector can create order instructions; this skill never does), STA app changes, the old Leveraged ETF Board.
