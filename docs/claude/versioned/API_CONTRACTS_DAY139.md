# API Contracts — Day 139 (changes since API_CONTRACTS_DAY137.md; everything else there still holds)

## Changed — `GET /api/leveraged/<ticker>` (Backend v2.65)
`underlying` gains a `read` object, built from the underlying's saved daily bars already fetched for the route (no extra provider call). Each part is computed on its own; one failure sets that part to `null` and writes a short note in `errors`, never a 500. Every number that can be NaN/inf is `null`.

```
underlying.read = {
  levels:   { support: Zone|null, resistance: Zone|null,
              support_window_pct: 20.0, resistance_window_pct: 30.0 } | null,
  breakout: { level, pct_from_level, date|null } | null,
  rsi2:     number | null,
  errors:   { levels?: str, breakout?: str, rsi2?: str }
}
Zone = { low, high, swings }
```
- `levels`: `simple_sr.compute_simple_sr` nearest zone per side (`nearest === true`); windows from `constants.py`; needs 60 bars.
- `breakout`: `breakout_detection.detect_breakout` on `prepare_breakout_frame`; needs 80 bars and a volume column. `date` is the close above the 60-day high in the last 10 sessions, else `null`.
- `rsi2`: `mean_reversion.calculate_rsi_short(close, 2)`; `null` with fewer than 10 closes (`RSI2_MIN_CLOSES`) or no movement.
- An unexpected failure puts only the exception class name in `errors` (no message text, no URL).
- RSI(14) is not returned (STA's RSI is not seeded Wilder).

Consumers: `utils/leveragedCheck.js` (`view.read`, `stop.zone`), `components/LeveragedCheck.jsx` (`lev-read`), `utils/nearestZone.js` (the one nearest-zone helper, also used by `planStatus.js`, `keyLevels.js`, `PullbackPlan.jsx`), page check A19, `backend/audit_leveraged_card.py`, `design/artifacts_src/leveraged_board/build_board.py` (ignores the new field).

No other endpoint changed.
