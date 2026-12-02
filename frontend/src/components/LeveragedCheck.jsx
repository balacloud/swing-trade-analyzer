/**
 * LeveragedCheck: the Leveraged Fund Check card, v2 (Day 137). Plans: LEVERAGED_FUND_CHECK_PLAN_DAY137.md, LEVERAGED_CARD_V2_PLAN_DAY137.md.
 * Design: docs/claude/design/mockups/leveraged_fund_check_mockup.html (approved). Three tiles (trend rules met, how wild, what holding costs),
 * one recovery row, one stop line, folded details. Facts and arithmetic, no verdict.
 * Props: data (the /api/leveraged payload or {error}), plan (utils/riskRewardCalc result), planVoid (Trade Setup plan is void), supportZone (utils/nearestZone of /api/sr meta.zones).
 * Folded parts use the `hidden` attribute (not conditional rendering) so the page checker (A19) still reads every number with both folds closed.
 * No loading card and no aria-live on purpose: the route answers instantly for non-leveraged tickers, so a loading card would flash on every ticker.
 */
import React, { useState } from 'react';
import { describeLeveragedCheck } from '../utils/leveragedCheck';

const SR = 'absolute -left-[9999px] w-px h-px overflow-hidden';

export default function LeveragedCheck({ data, plan = null, planVoid = false, supportZone = null }) {
  const [openMore, setOpenMore] = useState(false);
  const [openDet, setOpenDet] = useState(false);
  if (data && data.error) {
    return <div data-testid="card-leveraged-check" className="bg-gray-800 rounded-lg p-6 text-sm text-amber-400">Leveraged fund check unavailable: {data.error}</div>;
  }
  const v = describeLeveragedCheck(data, plan, planVoid, supportZone);
  if (!v) return null;
  const { trend, swing, cost, recovery, stop, read } = v;

  const recRow = (r) => (
    <div key={r.window} data-testid={`lev-rec-${r.window}`} className="grid gap-x-4 gap-y-2 bg-gray-700/40 rounded-lg px-4 py-3 sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1.3fr)] items-center">
      <div className="flex flex-col">
        <span className="text-xs text-gray-400">Back to {r.level} ({r.name})</span>
        <span className="font-mono text-xl font-semibold text-gray-100">fund {r.gain}</span>
      </div>
      <span className="hidden sm:block text-gray-500" aria-hidden="true">{'→'}</span>
      {r.smooth !== null ? (
        <div className="flex flex-wrap gap-x-6 gap-y-1">
          <div className="flex flex-col"><span className="text-xs text-gray-400">{recovery.uSym}, smooth path</span><span className="font-mono text-xl font-semibold text-gray-100">{r.smooth}</span></div>
          {r.withDrag !== null && <div className="flex flex-col"><span className="text-xs text-gray-400">{recovery.uSym}, with drag</span><span className="font-mono text-xl font-semibold text-gray-100">{r.withDrag}</span></div>}
        </div>
      ) : (
        <span className="text-sm text-gray-400">{recovery.uSym ? `${recovery.uSym} move: needs the leverage multiple` : 'No underlying move: no underlying matched'}</span>
      )}
    </div>
  );

  return (
    <div data-testid="card-leveraged-check" className="bg-gray-800 rounded-lg p-5 sm:p-6 space-y-4">
      <div data-card-head className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h3 className="text-lg font-semibold text-blue-400">{'⚖'} {v.head.title}</h3>
        <span className="font-mono text-xs text-gray-400">{v.head.sub}</span>
      </div>
      {v.notes.map((n, i) => <p key={i} className="text-sm text-amber-400">{n}</p>)}

      <div className="grid gap-3 md:grid-cols-3">
        {/* 1: trend rules */}
        <div data-testid="lev-tile-trend" className="bg-gray-700/40 rounded-lg p-4 flex flex-col gap-2 min-w-0">
          <div className="text-xs font-semibold text-gray-400">{trend.title}</div>
          <div className="font-mono text-3xl font-semibold text-gray-100 leading-none">{trend.big}{trend.unit && <>{' '}<small className="text-sm font-medium text-gray-400">{trend.unit}</small></>}</div>
          {trend.chips.length > 0 && (
            <ul className="space-y-1">
              {trend.chips.map((c) => (
                <li key={c.id} data-testid={`lev-rule-${c.id}`} className={`flex items-center gap-2 text-xs ${c.met === true ? 'text-gray-100' : 'text-gray-400'}`}>
                  <span aria-hidden="true" className={`inline-grid place-items-center w-4 h-4 rounded-full text-[10px] font-bold flex-none ${c.met === true ? 'bg-blue-400 text-gray-900' : 'border border-gray-500 text-gray-500'}`}>{c.met === true ? '✓' : c.met === false ? '✕' : '?'}</span>
                  <span>{c.label}<span className={SR}>: {c.met === true ? 'met' : c.met === false ? 'not met' : 'unknown'}</span></span>
                </li>
              ))}
            </ul>
          )}
          {trend.note && <p className="text-xs text-gray-400">{trend.note}</p>}
        </div>

        {/* 2: how wild */}
        <div data-testid="lev-tile-swing" className="bg-gray-700/40 rounded-lg p-4 flex flex-col gap-2 min-w-0">
          <div className="text-xs font-semibold text-gray-400">{swing.title}</div>
          <div className="font-mono text-3xl font-semibold text-gray-100 leading-none">{swing.big}{swing.unit && <>{' '}<small className="text-sm font-medium text-gray-400">{swing.unit}</small></>}</div>
          {swing.ruler && (
            <div className="relative h-8" role="img" aria-label={swing.ariaLabel}>
              <div className="absolute inset-x-0 top-3 h-1.5 rounded bg-gray-600" />
              <div className="absolute left-0 top-3 h-1.5 rounded bg-blue-400/40" style={{ width: `${swing.ruler.pos}%` }} />
              <div className="absolute top-2 w-0.5 h-3.5 bg-gray-400" style={{ left: `${swing.ruler.usualPos}%` }} />
              <div className="absolute top-1 w-[3px] h-5 rounded bg-amber-400" style={{ left: `${swing.ruler.pos}%` }} />
              <div className="absolute inset-x-0 top-5 flex justify-between text-[10px] text-gray-500"><span>{swing.ruler.left}</span><span>{swing.ruler.right}</span></div>
            </div>
          )}
          <p className="text-xs text-gray-400">{swing.caption}</p>
        </div>

        {/* 3: cost */}
        <div data-testid="lev-tile-cost" className="bg-gray-700/40 rounded-lg p-4 flex flex-col gap-2 min-w-0">
          <div className="text-xs font-semibold text-gray-400">{cost.title}</div>
          <div className="font-mono text-3xl font-semibold text-gray-100 leading-none">{cost.big}{cost.unit && <>{' '}<small className="text-sm font-medium text-gray-400">{cost.unit}</small></>}</div>
          <p className="text-xs text-gray-400">{cost.caption}</p>
        </div>
      </div>

      {/* recovery */}
      {(recovery.first || recovery.none) && (
        <div data-testid="lev-recovery" className="space-y-2">
          <div className="text-xs font-semibold text-gray-400">Getting back{recovery.from ? ` from ${recovery.from}` : ''}</div>
          {recovery.first ? recRow(recovery.first) : <p className="text-sm text-gray-300 bg-gray-700/40 rounded-lg px-4 py-3">{recovery.none}</p>}
          {recovery.more.length > 0 && (
            <>
              <div id="lev-more" hidden={!openMore} className="space-y-2">{recovery.more.map(recRow)}</div>
              <button type="button" aria-expanded={openMore} aria-controls="lev-more" onClick={() => setOpenMore((o) => !o)} className="text-sm font-semibold text-blue-400 hover:text-blue-300">
                {openMore ? 'Hide other targets' : `Other targets (${recovery.more.length}) ▾`}
              </button>
            </>
          )}
        </div>
      )}

      {/* underlying read (Day 139): STA's levels / breakout / RSI(2) engines on the underlying, facts only */}
      {read && (
        <div data-testid="lev-read" className="bg-gray-700/40 rounded-lg px-4 py-3 space-y-2">
          <div className="text-xs font-semibold text-gray-400">{read.title}</div>
          {read.rows.map((r) => (
            <div key={r.id} data-testid={`lev-read-${r.id}`} className="grid gap-x-4 gap-y-0.5 sm:grid-cols-[11rem_minmax(0,1fr)] border-t border-dotted border-gray-700 pt-2 first:border-t-0 first:pt-0">
              <span className="text-xs text-gray-400">{r.label}</span>
              <span className="font-mono text-sm text-gray-100">{r.text}</span>
            </div>
          ))}
          {read.note && <p className="text-[11px] text-gray-500">{read.note}</p>}
        </div>
      )}

      {/* stop */}
      {stop.text && (
        <div data-testid="lev-stop" className="bg-gray-700/40 rounded-lg px-4 py-3 space-y-2">
          <div className="text-xs font-semibold text-gray-400">Your stop vs normal movement</div>
          <p className="text-sm text-gray-200">{stop.text}</p>
          {stop.zone && <p data-testid="lev-stop-zone" className="text-sm text-gray-200">{stop.zone}</p>}
          <p data-testid="lev-stop-gap" className="text-sm text-amber-400">{stop.gap}</p>
          {stop.kind === 'ratio' && (
            <div className="flex items-center gap-2 text-[11px] text-gray-500" aria-hidden="true">
              <span className="h-2 rounded-sm bg-gray-500" style={{ width: `${Math.min(300, Math.round(stop.range * 5))}px` }} /><span>normal day</span>
              <span className="h-2 rounded-sm bg-blue-400/80" style={{ width: `${Math.min(300, Math.round(stop.stopPct * 5))}px` }} /><span>your stop</span>
            </div>
          )}
        </div>
      )}

      {/* details + footer */}
      <div className="border-t border-gray-700 pt-3 space-y-2">
        <button type="button" aria-expanded={openDet} aria-controls="lev-details" onClick={() => setOpenDet((o) => !o)} className="text-sm font-semibold text-gray-400 hover:text-gray-200">
          {openDet ? 'Hide all numbers' : 'All numbers ▾'}
        </button>
        {/* `hidden` attribute AND the hidden class: a display utility such as `grid` would otherwise override the attribute and leave the block open */}
        <dl id="lev-details" data-testid="lev-details" hidden={!openDet} className={`${openDet ? 'grid' : 'hidden'} gap-x-6 gap-y-1 text-sm sm:grid-cols-2`}>
          {v.details.map(([k, val]) => (
            <div key={k} className="flex justify-between gap-3 border-b border-dotted border-gray-700 py-0.5"><dt className="text-gray-400">{k}</dt><dd className="font-mono text-gray-200 text-right">{val}</dd></div>
          ))}
        </dl>
        {v.footnotes.map((f, i) => <p key={i} className="text-xs text-amber-400">{f}</p>)}
        <p className="text-[11px] text-gray-500">{v.footer}</p>
      </div>
    </div>
  );
}
