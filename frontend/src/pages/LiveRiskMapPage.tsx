import { useMemo, useState } from 'react';
import { Trash2 } from 'lucide-react';
import type { CorridorSnapshot } from '../types/fogguard';
import { RiskMap } from '../components/RiskMap';
import { RiskBreakdown } from '../components/RiskBreakdown';
import { RiskBadge } from '../components/RiskBadge';

export function LiveRiskMapPage({
  corridors,
  selectedCorridorId,
  onSelectCorridor,
  onRemoveLocation,
}: {
  corridors: CorridorSnapshot[];
  selectedCorridorId: string;
  onSelectCorridor: (id: string) => void;
  onRemoveLocation: (id: string) => Promise<void>;
}) {
  const [riskFilter, setRiskFilter] = useState<string>('all');

  const filtered = useMemo(() => {
    if (riskFilter === 'all') return corridors;
    return corridors.filter((c) => c.assessment.category === riskFilter);
  }, [corridors, riskFilter]);

  const active =
    filtered.find((c) => c.corridor.corridor_id === selectedCorridorId) ||
    corridors.find((c) => c.corridor.corridor_id === selectedCorridorId) ||
    filtered[0] ||
    null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-medium tracking-tight text-slate-100">Live risk map</h1>
          <p className="mt-1 text-xs text-slate-400">
            Select any highway corridor to inspect visibility, contributing factors, and data provenance
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {['all', 'critical', 'high', 'moderate', 'low'].map((lvl) => (
            <button
              key={lvl}
              type="button"
              onClick={() => setRiskFilter(lvl)}
              className={`h-8 rounded-lg border px-3 text-xs capitalize transition-colors ${
                riskFilter === lvl
                  ? 'border-accent/40 bg-raised text-slate-100'
                  : 'border-hairline bg-surface text-slate-400 hover:text-slate-200'
              }`}
            >
              {lvl === 'all' ? 'All levels' : lvl}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2 space-y-4">
          <RiskMap
            corridors={filtered}
            selectedId={active?.corridor.corridor_id || null}
            onSelect={onSelectCorridor}
            height={520}
          />
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map((snap) => (
              <button
                key={snap.corridor.corridor_id}
                type="button"
                onClick={() => onSelectCorridor(snap.corridor.corridor_id)}
                className={`rounded-lg border p-3 text-left transition-colors ${
                  snap.corridor.corridor_id === active?.corridor.corridor_id
                    ? 'border-accent/50 bg-raised'
                    : 'border-hairline bg-surface hover:bg-raised/60'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs text-slate-300">
                    {snap.corridor.highway_code}
                  </span>
                  <RiskBadge category={snap.assessment.category} score={snap.assessment.score} />
                </div>
                <p className="mt-1.5 truncate text-xs font-medium text-slate-100">
                  {snap.corridor.start_city} – {snap.corridor.end_city}
                </p>
                <p className="mt-0.5 font-mono text-[11px] text-slate-400">
                  {snap.assessment.observation.visibility_m != null
                    ? `${snap.assessment.observation.visibility_m.toFixed(0)} m vis`
                    : 'Vis unavailable'}{' '}
                  · {snap.assessment.source}
                </p>
              </button>
            ))}
          </div>
        </div>

        <aside className="rounded-xl border border-hairline bg-surface p-5">
          {active ? (
            <div className="space-y-4">
              <div className="border-b border-hairline pb-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-mono text-[11px] text-slate-400">
                      {active.corridor.highway_code} · {active.corridor.region}
                    </p>
                    <h2 className="mt-0.5 text-base font-medium text-slate-100">
                      {active.corridor.name}
                    </h2>
                  </div>
                  {active.corridor.is_custom && (
                    <button
                      type="button"
                      onClick={() => onRemoveLocation(active.corridor.corridor_id)}
                      title="Remove pinned location"
                      className="inline-flex h-7 items-center gap-1 rounded-md border border-hairline bg-panel px-2 text-[11px] text-slate-400 transition-colors hover:border-red-500/40 hover:text-red-300"
                    >
                      <Trash2 className="h-3 w-3" />
                      Remove
                    </button>
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-400">{active.corridor.notes}</p>
                <p className="mt-2 font-mono text-[11px] text-slate-400">
                  Updated:{' '}
                  {active.assessment.observation.observed_at
                    ? new Date(active.assessment.observation.observed_at).toLocaleString('en-IN')
                    : 'Awaiting sync'}
                </p>
              </div>
              <RiskBreakdown assessment={active.assessment} />
            </div>
          ) : (
            <p className="text-xs text-slate-400">No corridors match the selected filter.</p>
          )}
        </aside>
      </div>
    </div>
  );
}
