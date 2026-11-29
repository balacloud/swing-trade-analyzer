# Leveraged Board

Refresh the user's one-page board of leveraged ETFs: STA's Leveraged Fund Check facts (trend rules met, swing and its rank, daily-reset drag, recovery) next to live IBKR data (price, day change, bid-ask gap, volume, options-implied daily swing). Plan: `docs/claude/design/LEVERAGED_BOARD_SKILL_PLAN_DAY137.md`. Generator and tests: `docs/claude/design/artifacts_src/leveraged_board/` (`build_board.py`, `test_build_board.py`).

**Why it exists (user, Day 137):** reduce decision fatigue. STA knows the history (trend rules, swings, drag); IBKR knows today (price, gap, volume, what the options market expects). One page answers: is anything worth looking at today, is it calm, is it trending, can I get in and out, and is the market pricing more or less swing than it has delivered. **Facts only: no buy/sell/avoid wording, ever.** The skill never creates an order, alert or watchlist change.

**Published page:** https://claude.ai/artifact/DW4B3yCGzw9fZJeZ7i2Jhd (private). Always publish with `url` set to this link; never create a second copy. Source file: `docs/claude/design/artifacts_src/leveraged_board/latest/board.html`.

## Step 1: Find the three lists (contract ids come from the lists, never from a symbol search: Golden Rule 58)
1. `get_watchlists`. Use these by NAME (ids can change): `AI_Leveraged` (was id 122), `Rotation_4_Single_Stock_2X` (was 128), `Rotation_2_Sector_Leverage` (was 126). If one is missing, say so and continue with the others. If the user names other leveraged lists, add them.
2. `get_watchlist` for each id. Each instrument gives `contract_description` (the symbol) and `contract_id_ex` (the contract id; some already carry an exchange, such as `854950287@VALUE`). Use the id as given; if it has no `@exchange`, add `@SMART`.

## Step 2: IBKR snapshots
`get_price_snapshot` with `contract_id_exs` and `market_data_names = ["last","bid_ask","volume","change","implied_vol_underlying"]`, at most 20 contracts per call (the batch limit is 100 data points: 20 x 5). One call per list works for today's sizes. Do not repeat a batch because a field is missing: null means unavailable, not zero. Keep each raw entry exactly as returned (hyphenated keys such as `bid-ask`, `implied-vol-underlying`): the generator parses them.
- `implied-vol-underlying` is the fund's OWN options' implied move (daily_iv, annual_iv, fractions). Only funds that have options return it; a missing one is normal.
- Outside market hours the last trade is old and bid-ask gaps are wide. The generator detects this (newest trade older than 30 minutes) and puts a banner on the page. Do not hide it.

## Step 3: Check STA is up, then write the input file
1. `curl -s -m 5 localhost:5001/api/health`. If it does not answer, tell the user the page will have no trend, swing or drag columns and ask whether to start STA (`./start.sh` from the repo root). Do not start or restart it without asking.
2. Write `docs/claude/design/artifacts_src/leveraged_board/latest/ibkr_input.json`:
```
{"lists":[{"name":"AI_Leveraged","funds":[{"symbol":"QPUX","conid":"866508540","snapshot":{<the raw entry for that contract>}}, ...]}, ...]}
```
Do NOT write `generated_epoch` (the generator uses the real clock). Keep list and fund order as IBKR returned them.

## Step 4: Build
`python3 docs/claude/design/artifacts_src/leveraged_board/build_board.py docs/claude/design/artifacts_src/leveraged_board/latest/ibkr_input.json docs/claude/design/artifacts_src/leveraged_board/latest/board.html`
It asks STA (`/api/leveraged/<ticker>`) for every fund. IBKR symbol to STA ticker: `GDXU` to `GDXU.TO`, `SOXL` to `SOXL.NE` (the user's Canadian listings); everything else is the same symbol (see memory `reference_user_tickers_in_sta`). It prints the one-sentence summary. If `test_build_board.py` has not been run since the generator changed, run it first (`python3 docs/claude/design/artifacts_src/leveraged_board/test_build_board.py`).

## Step 5: Publish
Artifact tool: `file_path` = `.../latest/board.html`, `url` = the published link above. If the publish says the live version was not viewed, read it once with `action: "read"`, then publish again (the live page is generated, so nothing is lost).

## Step 6: Report in plain English (very short sentences, Golden Rule 62)
1. The sentence from the page's top line (how many funds meet 3 or more of the user's 4 trend rules, and which).
2. What stands out TODAY, as facts: funds whose options-implied daily swing is far from the swing they have actually had (both numbers), funds with a wide bid-ask gap or tiny volume, funds at the top of their own swing history. No advice, no "worth buying".
3. What is missing and why: funds with no STA data, no underlying (QPUX, SPCL), no multiple (GDXU.TO, SPCL), no options (so no implied swing), stale quotes (market closed), STA down.
4. The link.
Keep it under about 12 lines. Do not list all 30 funds: the page does that.

## Honest limits (say them when relevant)
- The four trend rules are the user's Reddit-notes rules. STA has not tested them. The "3 of 4" line in the top sentence is a display line, not a signal.
- Trend, swing, drag and recovery come from STA's saved DAILY bars (completed days), not from IBKR. Price, gap, volume and implied swing come from IBKR, as of the time shown.
- The implied swing is the market's expectation for the fund over the next day, from its own options; it is not a forecast of anything the user should do. It is shown next to the fund's realized swing so the gap is visible.
- A new fund on a watchlist needs an entry in `backend/reference/leveraged_underlyings.json` (measure its underlying first, as on Day 137) and in `backend/providers/fallback_policy.NO_TRADIER`, plus a first fetch. Until then the row shows "no STA data". That is an STA code change, so it needs a plan.
- The page shows the quotes as of the last refresh only. It does not update itself.
