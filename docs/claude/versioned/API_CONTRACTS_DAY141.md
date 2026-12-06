# API Contracts — Day 141 (changes since API_CONTRACTS_DAY140.md; everything else there and in DAY139/DAY137 still holds)

## Changed — `GET /api/sr/<ticker>` (simple engine; Backend v2.67), plan `TQQQ_FUND_AND_LEVELS_PRICE_PLAN_DAY140.md`
- New `meta.levelsPrice` (number, 2 dp): the last **completed** close. Zone sides, the nearest zone, the 20% / 30% window and `meta.proximityFilter` are placed around it. Before, the live price placed them.
- If there is no usable completed close (missing or NaN) the live price is used and the reason is logged.
- `currentPrice`, `change` and `volume` stay live. The legacy engine is unchanged and has no `levelsPrice`.
- Consumers: `utils/levelsPrice.js`, `utils/keyLevels.js`, `utils/planStatus.js`, `components/KeyLevels.jsx`, `components/PullbackPlan.jsx`, `App.jsx`, `audit_cards.py`, `audit_leveraged_card.py`.

## Changed — `GET /api/leveraged/<ticker>`
- Now applies to `TQQQ` (3x, underlying `QQQ`) and `TQQQ.TO` (1x CAD twin of `TQQQ`, then `QQQ`). 33 funds are mapped. No field changed.
