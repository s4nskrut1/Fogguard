import { useState } from 'react';
import { FlaskConical, Play, RotateCcw } from 'lucide-react';
import type { CorridorSnapshot } from '../types/fogguard';

const PRESETS = [
  { id: 'clear', label: 'Clear (6.5 km)' },
  { id: 'mist', label: 'Mist (780 m)' },
  { id: 'dense_fog', label: 'Dense fog (320 m)' },
  { id: 'extreme_fog', label: 'Extreme fog (85 m)' },
  { id: 'freezing_rain', label: 'Freezing drizzle (260 m)' },
];

export function DemoControlBar({
  corridors,
  selectedCorridorId,
  onSelectCorridor,
  onSimulate,
  onLoadBaseline,
  busy,
}: {
  corridors: CorridorSnapshot[];
  selectedCorridorId: string;
  onSelectCorridor: (id: string) => void;
  onSimulate: (corridorId: string, preset: string) => Promise<void>;
  onLoadBaseline: () => Promise<void>;
  busy: boolean;
}) {
  const [preset, setPreset] = useState('dense_fog');

  return (
    <div className="rounded-xl border border-frost/15 bg-sky-300/[0.04] p-4 backdrop-blur-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <FlaskConical className="mt-0.5 h-4 w-4 shrink-0 text-accent" strokeWidth={1.6} />
          <div>
            <p className="text-xs font-medium text-sky-100">
              Demonstration scenario controls
            </p>
            <p className="text-[11px] text-slate-400">
              Simulated readings are explicitly labelled and separated from live Open-Meteo data
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedCorridorId}
            onChange={(e) => onSelectCorridor(e.target.value)}
            aria-label="Corridor for demo simulation"
            className="h-8 rounded-lg border border-hairline bg-panel px-2.5 text-xs text-slate-200 focus:border-accent focus:outline-none"
          >
            {corridors.map((c) => (
              <option key={c.corridor.corridor_id} value={c.corridor.corridor_id}>
                {c.corridor.highway_code} · {c.corridor.start_city}–{c.corridor.end_city}
              </option>
            ))}
          </select>

          <select
            value={preset}
            onChange={(e) => setPreset(e.target.value)}
            aria-label="Condition preset"
            className="h-8 rounded-lg border border-hairline bg-panel px-2.5 text-xs text-slate-200 focus:border-accent focus:outline-none"
          >
            {PRESETS.map((p) => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={busy || !selectedCorridorId}
            onClick={() => onSimulate(selectedCorridorId, preset)}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-slate-100 px-3 text-xs font-medium text-slate-900 transition-colors hover:bg-white disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" strokeWidth={1.75} />
            Run scenario
          </button>

          <button
            type="button"
            disabled={busy}
            onClick={onLoadBaseline}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-hairline bg-surface px-3 text-xs font-medium text-slate-200 transition-colors hover:bg-raised disabled:opacity-50"
          >
            <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.75} />
            Load demo baseline
          </button>
        </div>
      </div>
    </div>
  );
}
