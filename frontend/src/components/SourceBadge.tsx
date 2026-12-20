import type { DataSourceType, FreshnessStatus } from '../types/fogguard';

const SOURCE_STYLES: Record<DataSourceType, { label: string; classes: string; dot: string }> = {
  live: {
    label: 'Live model',
    classes: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/20',
    dot: 'bg-emerald-400',
  },
  forecast: {
    label: 'Forecast',
    classes: 'text-sky-300 bg-sky-500/10 border-sky-500/20',
    dot: 'bg-sky-400',
  },
  historical: {
    label: 'Historical',
    classes: 'text-slate-300 bg-slate-500/10 border-slate-500/20',
    dot: 'bg-slate-400',
  },
  simulated: {
    label: 'Simulated',
    classes: 'text-amber-300 bg-amber-500/10 border-amber-500/25',
    dot: 'bg-amber-400',
  },
  unavailable: {
    label: 'Unavailable',
    classes: 'text-slate-400 bg-slate-500/10 border-slate-500/20',
    dot: 'bg-slate-500',
  },
};

export function SourceBadge({
  source,
  freshness,
}: {
  source: DataSourceType;
  freshness?: FreshnessStatus;
}) {
  if (freshness === 'stale') {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-md border border-orange-500/30 bg-orange-500/10 px-2 py-0.5 font-mono text-[11px] font-medium text-orange-300">
        <span className="h-1.5 w-1.5 rounded-full bg-orange-400" />
        Stale
      </span>
    );
  }
  const style = SOURCE_STYLES[source] || SOURCE_STYLES.unavailable;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium ${style.classes}`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${style.dot} ${source === 'live' ? 'live-breath' : ''}`}
      />
      {style.label}
    </span>
  );
}
