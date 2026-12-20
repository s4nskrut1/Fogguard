import type { CorridorSnapshot } from '../types/fogguard';
import { SourceBadge } from '../components/SourceBadge';
import { RiskBadge } from '../components/RiskBadge';

function fmt(val: number | null, suffix: string, digits = 1): string {
  if (val === null || val === undefined) return 'Unavailable';
  return `${val.toFixed(digits)} ${suffix}`;
}

export function WeatherPage({
  corridors,
  onSync,
  syncing,
}: {
  corridors: CorridorSnapshot[];
  onSync: () => void;
  syncing: boolean;
}) {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-medium tracking-tight text-slate-100">
            Weather &amp; visibility monitoring
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Source: Open-Meteo Forecast API model variables (current + hourly). Missing fields are shown explicitly as unavailable
          </p>
        </div>
        <button
          type="button"
          onClick={onSync}
          disabled={syncing}
          className="h-9 rounded-lg bg-slate-100 px-4 text-xs font-medium text-slate-900 hover:bg-white disabled:opacity-50"
        >
          {syncing ? 'Refreshing...' : 'Refresh all corridors'}
        </button>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {corridors.map(({ corridor, assessment }) => {
          const obs = assessment.observation;
          const dewSpread =
            obs.temperature_c != null && obs.dew_point_c != null
              ? obs.temperature_c - obs.dew_point_c
              : null;

          return (
            <div key={corridor.corridor_id} className="rounded-xl border border-hairline bg-surface p-5">
              <div className="flex flex-wrap items-start justify-between gap-2 border-b border-hairline pb-3">
                <div>
                  <p className="font-mono text-[11px] text-slate-400">
                    {corridor.highway_code} · {corridor.region}
                  </p>
                  <h2 className="text-sm font-medium text-slate-100">{corridor.name}</h2>
                  <p className="mt-0.5 text-[11px] text-slate-400">{obs.provider}</p>
                </div>
                <div className="flex items-center gap-2">
                  <SourceBadge source={obs.source} freshness={obs.freshness} />
                  <RiskBadge category={assessment.category} />
                </div>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div className="rounded-lg border border-hairline bg-panel p-3">
                  <p className="text-[11px] text-slate-400">Visibility</p>
                  <p className="mt-1 font-mono text-sm tabular-nums text-slate-100">
                    {fmt(obs.visibility_m, 'm', 0)}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-3">
                  <p className="text-[11px] text-slate-400">Temperature</p>
                  <p className="mt-1 font-mono text-sm tabular-nums text-slate-100">
                    {fmt(obs.temperature_c, '°C', 1)}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-3">
                  <p className="text-[11px] text-slate-400">Humidity</p>
                  <p className="mt-1 font-mono text-sm tabular-nums text-slate-100">
                    {fmt(obs.relative_humidity_pct, '%', 0)}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-3">
                  <p className="text-[11px] text-slate-400">Dew-point spread</p>
                  <p className="mt-1 font-mono text-sm tabular-nums text-slate-100">
                    {dewSpread != null ? `${dewSpread.toFixed(1)} °C` : 'Unavailable'}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-3">
                  <p className="text-[11px] text-slate-400">Precipitation</p>
                  <p className="mt-1 font-mono text-sm tabular-nums text-slate-100">
                    {fmt(obs.precipitation_mm, 'mm', 1)}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-3">
                  <p className="text-[11px] text-slate-400">Wind speed</p>
                  <p className="mt-1 font-mono text-sm tabular-nums text-slate-100">
                    {fmt(obs.wind_speed_kmh, 'km/h', 1)}
                  </p>
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                <span>Condition: {obs.weather_label || 'Unavailable'}</span>
                <span className="font-mono">
                  {obs.observed_at
                    ? `Obs: ${new Date(obs.observed_at).toLocaleString('en-IN')}`
                    : 'Obs time unavailable'}
                  {obs.age_minutes != null && obs.source !== 'simulated'
                    ? ` (${obs.age_minutes.toFixed(0)}m ago)`
                    : ''}
                </span>
              </div>

              {obs.warning && (
                <p className="mt-3 rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-200">
                  {obs.warning}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
