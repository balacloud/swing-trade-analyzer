---
type: history
name: engineer-log
description: ENGINEER.md's per-session miss table (Days 127-132) and Feedback Log, moved out on Day 133. Append-only.
last_updated: Day 133 (2026-11-24)
---

# ENGINEER LOG (L3, append-only)

> Moved word for word from `ENGINEER.md` on Day 133. `/sta-end` adds new miss rows and log entries here. The themes table (earlier days) stays in `stable/ENGINEER.md`.

## Misses by session (Days 127-132)

### This session (Days 127-129), mine
| Miss | Habit that catches it |
|---|---|
| Audit read fresh downloads, not the app's saved copy: 15 tickers with an empty newest bar passed (Rule 66) | Read what the check reads; audit the copy the app uses |
| `/api/sr` sent invalid JSON (`NaN`) and `/api/stock` a fake price 0 | Valid JSON always; null or an error, never a plausible fake |
| An existing freshness check read the wrong "last bar" while I said "nothing checks it" | Grep before claiming absence |
| Tradier 400 counted as "provider broken" (Rule 65) | Docs plus a real probe before classifying a code |
| "The audit used up Twelve Data's limit" said before measuring (the cache showed Yahoo already served 61 of 97) | Label measured vs inferred; measure first |
| "Audit took ~8 minutes" (unmeasured); "35k tokens" (forgot the monthly call) | Estimates need a measured basis and every call counted |
| "QPUX/DRAL match IBKR on every completed day" (the truth file covered 5 days) | State the exact window a claim covers |
| C9 included the unfinished day: false QPUX/DRAL alarms | Partial bars (Rule 39), applied to our own tools |
| The "after-close" re-run silently reused the morning's saved downloads (Twelve Data volume still 800) | Check the output changed; look at timestamps and volumes, not exit codes |
| Missed SGRD.TO when batching | Count in, count out; reconcile against the full list |
| A tab-warning plan claimed "the tab shows no warning" and "about 25 tickers" (it was 21, and the tab already warned on some) | Re-derive numbers from the data before writing them into a plan |
| A "JSON safety net" that depends on the same unreadable JSON | Ask: if the thing I rely on fails, does my safety net fail with it? |
| A cache-miss rule that Tradier's 45-minute expiry already made unnecessary | Read the existing mechanism before adding one |
| Alpaca plan v1 missed: `end` makes free-plan requests 403; Twelve Data 404 counted as breaker failure (315 log lines); the API key written in `backend.log` (324 lines); the 16:00-16:30 cache hole; hard-coded source lists in `audit_vs_ibkr.py`; the "primary" role label | Pre-mortem: list every place a new provider is named, every way its API can refuse, every log it can leak into |
| "Twelve Data breaker opened about 82 times" mixed false 404 failures with real rate limits | Break a count into causes before quoting it |
| Test flaws: a file named `NOTAPLAN` tripped a keyword gate; a test assumed a reader returns non-None when all sections pass; a ticker already cached made a "plain ticker" test hit the cache; log capture missed the exception path | Test the test; fresh names, fresh state, read the code under test |
| zsh/macOS slips: `timeout` missing, `sed -i` needs a suffix, `\s` in `sed -E`, unquoted globs | Use portable commands; quote globs; check the shell |
| Edited a module under a running dev server (reloader restarted mid-request) | Know what is running |
| Reported done before the user-facing summary of the last stamp was sent | Close the loop in the user's words |
| Repeated a Known Issues line ("MR route reads Yahoo directly") as a fact and put it in a fix list; the code and one `curl` showed it was stale (Rule 69) | A note is a claim: read the named lines and run one call before repeating or planning it |
| A parity grid that never contained the missing values (None, 0) let a fake-50 bug live for years; JS turned RSI 0 into 50 while Python kept 0 | Put missing and zero values in the grid; mutation-check the new tests |
| Version constants in code (footer v4.64, `BACKEND_VERSION` 2.57) lagged the docs (v4.69, 2.58) | At close, compare the code constants with the docs |
| A "match" that rested on an estimated input was reported as closing a gap (Day 132: one number was an estimate, so the "match" was circular) | Before calling two numbers a match, ask whether either one is built from an estimate; a circular match proves nothing |

## Feedback Log (append-only, most recent first)
- **Day 132:** non-STA task. What worked: held a publish until warnings were explained and cross-checked totals against the broker's own figures, which exposed trades the positions did not hold. What I missed: told the user a gap "closed" using an estimated input (circular), and wrote private figures into repo docs at session close (caught by the push gate; the memory note already said keep it out of STA). Could not prove ENGINEER.md was loaded earlier in the session (post-compaction), so re-read it.
- **Day 131:** first use of the plan-mode flow end to end on a verdict-engine change. What worked: Opus caught two false on-card texts, the `null < 30` trap, and the missing RSI-0 grid row; the baseline-by-input comparison and the mutation check proved nothing moved where inputs are present. What I missed: repeating a stale Known Issues line before reading the code (Rule 69). The user's steer: "we need to see light at the end of the tunnel" (keep fixes small and finished).
- **Day 129 close:** the persona was written mid-session, so this close is its first use. Misses it would have caught earlier, now in Golden Rules 67-68: a provider's "not covered" answer counted as a health failure and the key printed in an error text (found only by the Opus review asking "what does the existing provider do with the same case?"); an audit check (C8) that never read the page it was grading; a cache expiry rule written for one source instead of at the one write point. Process: a "completed" background notification was read as "audit done" without checking `pgrep` and timestamps. The user's reaction to the session: asked for this persona, and said "i dont want to go in to rabit holes" (keep fixes surgical, no side quests).
- **Day 129:** Created. The user asked for "a fantastic coding developer persona who is very surgical and does not miss things", covering data keys, exception handling, testing, performance and edge cases. The misses table above is the Day 127-129 record: the Opus reviews of the Tradier plan (7 changes) and the Alpaca plan (11 changes) caught things this checklist is meant to catch before review.

## Day 133

| Miss | Habit that catches it |
|---|---|
| Layering plan v1 assumed the open priorities were in ROADMAP's header, that KNOWN_ISSUES splits by section, and that the session protocol lived in one place; the Opus review found all three wrong (open priorities sat in a table marked HISTORICAL; open items hid under "Changes from" headings; the protocol was copied in six files) | Read the whole file before planning a move of it (I had read ROADMAP lines 1-268 of 1,104); grep for every copy of a rule before moving it (Rule 59) |

- **Day 133:** docs layering. What worked: Opus plan review before any move; nothing-lost scripts (byte-identical rules, line counts in = out); a cold-start agent as the probe test, which found a vague pointer and a wrong count that no checker would.

## Day 134

| Miss | Habit that catches it |
|---|---|
| Alpaca was "rolled out" Day 129 but the running app never used it for about 4 days: stale keys in the long-lived parent environment beat the fixed `.env` (`load_dotenv` does not override), so Alpaca returned 401 and the chain fell through quietly | After any key or provider change, make one real call through the running process and read which source answered; restart the parent, not only the child |
| A same-size source edit made and reverted inside one second kept a stale Python bytecode cache, so a mutation test showed false failures | Make mutations change the file size, or delete `__pycache__` before trusting a mutant result |
| Two cards used two "now" prices (live quote vs last completed close) and the plan stayed on screen after price fell through it | When two cards show the same idea with different inputs, check the case where the inputs disagree most |
| The Key Levels note appeared beside "no pullback plan" and the page check demanded a tick the card does not draw in the no-ATR state (found in the edge pass) | Drive every card state, including the empty ones, on the real page before calling the build done |

- **Day 134:** void-plan build. What worked: plan and Opus review first (the review forced the "no tuned numbers" rule and the pre/post fact-only split); an independent mirror of the rule in the audit and the page checker, not a copy; 13 edge scenarios on the real page at both widths; mutation checks on the boundary, the quote-state gate, the Size rule and the audit claims. What I missed: the stale-bytecode false alarm (above), and the Alpaca miss which sat unseen for days.
- **Day 135:** env-override build. Misses caught: the plan listed 4 `load_dotenv` sites, there were 6 (the reviewer grepped); a test set fake keys before import and the override would have swapped in real ones; a module moved into a shared helper broke scripts run from a sub-folder (found in pass 1 by importing it from its own folder); Flask's reloader child hid the override from `/api/health` (found only by a real restart). Habit: after centralising a loader, import it from every entry folder, and test through the real two-process launch, not just unit tests.
- **Day 135 (stale price + leveraged):** misses caught by the Opus review or by real data: the new field would never have reached the page (`api.js` rebuilds the object); a `>= 2 sessions behind` rule would have warned on every ticker after a holiday (reuse the tab's rule); the plan's C10 name was already taken; my first SOXL.NE comparison used a raw frame and a misaligned join, and the audit had to compare the copy the app uses (split table first); two of ten mutation checks proved nothing until redone (one never applied, one had no test for its branch). Habit: run the new check on real data before believing a number, and confirm every mutation actually changed the file.
- **Day 135 (data notes):** the plan computed the note on the served frame, but the tab reads the raw cache (served frame has empty-close rows dropped): caught by the Opus review, fixed with ONE shared builder plus a test that compares page and tab text on real tickers. Also caught: a mutation string that never matched (reported as caught for one run); a test that crashed instead of failing (None subscript); a desktop layout where the new line sat beside the price. Habit: after centralising a builder, test both callers against each other on real data; read the screenshot at both widths.


## Day 136

| Miss | Habit that catches it |
|---|---|
| Three older tests ran the real orchestrator and would have written "last fetch failed" for NVDL and VFV.TO into the user's live state file once the attempt log existed | When a new module writes to a shared live file, grep every test that reaches it and redirect it; add a guard test that scans for the missing redirect |
| A legacy direct-yfinance path in `/api/stock` succeeded after the chain failed, leaving "failed" beside fresh prices (pass 1) | List every exit that can deliver data, not just the main one, and record at each |
| An unknown attempt state (new backend value, old frontend) rendered as "failed" (pass 2) | A status switch needs a default that says nothing, not the worst case |
| The audit script read the health payload one level wrong and reported false WRONGs; the Market Backdrop tolerance only passed by luck | Check the checker against a known-true row before trusting its WRONG count |
| Puppeteer headless "new" hangs here, so two new checks timed out in the full run | Default new browser scripts to headless 'shell'; re-run a hung check alone before calling it failed |

- **Day 136 (Data Sources provenance):** plan, Opus review, three passes. What worked: the rare-state page test with planted payloads plus one real forced failure against throwaway databases; mutation checks (remove "no key" from the JSX and the rare-state test failed; disable the hook and the log tests failed).


## Day 137 (second session of the day)

| Miss | Habit that catches it |
|---|---|
| I counted the user's leveraged funds as 29 when the three lists hold 9 + 11 + 10 = 30 | Count from the source lists, not from memory; state the count with its parts |
| The first card was correct but cluttered: seven equal-weight blocks, sentences instead of numbers, n/a cells | Before building a display, name the 2-3 questions the user will ask and give each one number; fold everything else; show a mock first |
| A new route would have crashed on a missing `logger` and logged a traceback containing key text (the route test caught it) | Test the failure path with a message that contains a fake key and assert it appears nowhere |
| Mutation checks "survived" because macOS Python keeps bytecode in `~/Library/Caches/com.apple.python`, not `__pycache__`; a second survivor was a replace that hit a docstring | Delete the module's cached `.pyc` and run with `-B`; assert the mutation applied to code, not text |
| A Tailwind `grid` class overrode the `hidden` attribute, so a folded block showed open | Check computed display after toggling; pair `hidden` with a conditional class |
| Page text "0 of 4" + "rules met" were separate elements with no space | Read `textContent` of the card, not just the look |
| The first mutants missed new rank maths (current window counted, tie counted as max, median over others) until tests used an independent recomputation and an exact-tie fixture built from powers of two | For ranking code, test against separately written maths and build exact ties |
| "Last 2 years" was written into a caption while real series span 5 to 15 months | Put the real span in the data and the words |

- **Day 137 (Leveraged Fund Check):** what worked: two Opus reviews that ran the proposed maths on real saved bars (found the 99.79 vs 100 rank and the short-history captions), an audit that recomputes every number for all 31 funds with separate maths and fails when the formula is broken, and a published mock before the rebuild.

## Day 138 (Leveraged Board, Board and skill only)

| Miss | Habit that catches it |
|---|---|
| I told the user the Board was "refreshed" with midday quotes and they compared it with a closing screenshot: the page never said when its quotes were taken | Put the quote time on the page in plain words, next to anything the user may compare with another screen |
| A new helper named `dir` was shadowed by a `var dir` already inside the plot code, so the chart came out blank; the 73 Python tests passed because they only read page text | After adding a function to a page script, load the page in a headless browser and read the page errors (Puppeteer, `headless: 'shell'`) |
| The first "last price is stale" flag marked NVDL for sitting one cent outside a two-cent gap (normal noise) | Run a new flag on the real data and look at who gets flagged before publishing; set the threshold from the gap, not from a fixed cent |
| The after-hours trade at 4:42 PM kept the "market closed" banner off (newest trade less than 30 minutes old) | Use the real clock as well as the data's own timestamps when the question is "is the market open" |
| Page-code tests matched text that appears in several places, so four breakages survived at first | Make each test match the exact line it protects, then switch that line off and watch the test fail |
| Table the user pasted had TECL as a semis match and SOXL and GDXU listed as needing a Canadian match (both already are); I only caught it by reading the listings | Verify a pasted mapping against the real listings and the app's own twin map before agreeing with it |

- **Day 138:** what worked: asking Questrade and IBKR for the real listings before vetting the user's table; writing the ten contract ids to a separate IBKR list so the skill reads them by name; mutation checks with try/finally restore and an md5 compare. What I would do differently: add the quote time to the first version of the Board, not after the user hit the mismatch.

## Day 139 (Leveraged Fund Check underlying read, Leveraged Board 1.5x mark)

| Miss | Habit that catches it |
|---|---|
| A mock showed an invented "9.4% normal day"; the fund's API is close-only and has no daily range | Every number in a mock comes from a real call; caught before publish |
| My plan said RSI(14) from the shared function; Opus found STA's RSI is not seeded Wilder | Read the function before naming it in a plan |
| A third copy of the nearest-zone rule, and three consumers I had not listed (card audit, A19, `test_leveraged_check.mjs`) | Grep every copy and every consumer before the plan, not after the review |
| A 3-bar RSI(2) gave a false 100 (warm-up) | Short-history case in the edge-case pass; `RSI2_MIN_CLOSES = 10` |
| Three mutations survived the first tests (breakout age, single-price zone guard, above/under at 0%) | Run mutations; a survivor means the test is too loose |
| macOS `sed -i` without a suffix and no `timeout` command: a mutation silently not applied | Confirm a mutation changed the file (diff) before trusting a pass |
| A12 on QPUX failed 3 times, then passed 6 of 6; cause not proven | Say "not proven"; logged as ROADMAP #34 |


## Day 140 (Sectors tab test and fixes)

| Miss | Habit that catches it |
|---|---|
| "1 week" and "1 month" were one session short for months of use; tests only checked the keys existed | Hand-built series with a counted answer, and live numbers recomputed by separate code (Rule 71) |
| A repeated "today" row was counted as a finished day | Edge pass: duplicates, then re-run |
| An Analyze started during a tab Refresh could apply the pre-clear list; not in the approved plan | In a race review, list every writer of the same state, then every start order |
| The Opus review found the server could still return a pre-clear answer after the page-side fix | A race has two sides: the page and the cache behind it |
| A test run did not cover a sector missing from the download until a mutation survived | Run mutations on each new branch |
| A multi-edit script failed halfway on a string that appeared three times | Scope each edit to one function and assert the match count |
| The user's side question was answered but buried under check messages; they had to ask again | Put a side answer where it will be seen: repeat it in the final message of that turn |

## Day 141 (TQQQ fund entries, one price for levels)
| Miss | Habit that catches it |
|---|---|
| The plan fixed Trade Setup and Key Levels but not a fund with no pullback plan (NVDL): Key Levels measured at the last close with no note (found in review pass 2) | List every state the page can be in (plan, no plan, no data) before saying a note covers it |
| The first edge test for a NaN last close asserted the wrong behaviour (expected the previous bar; the code falls back to live) | Read what the code does and decide which is right before writing the assertion |
| The first helper return was used for levels but the engine could round the price; the review had me read `simple['currentPrice']` back | Use the value the engine actually used, not the value you passed in |
| `audit_leveraged_card` 613 PASS ran before the last two fixes | Re-run every proof after the last edit, or say which ran before |
| `sed -i` without a suffix failed on macOS again (version bump) | `sed -i ''` on macOS; check the command output before the next step |
| The close-time version stamp (trivial) covers all 23 uncommitted files, not only the two version strings | Say in the status what the stamp really covered |

