import { TrendingDown, TrendingUp, Minus } from 'lucide-react';
import type { CorridorForecast, CorridorSnapshot, ForecastListItem } from '../types/fogguard';
import { TrendChart } from '../components/TrendChart';
import { SourceBadge } from '../components/SourceBadge';
import { RiskBadge } from '../components/RiskBadge';

function TrendPill({ trend }: { trend: string }) {
  if (trend === 'deteriorating') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-orange-500/25 bg-orange-500/10 px-2 py-0.5 text-[11px] text-orange-300">
        <TrendingDown className="h-3 w-3" /> Deteriorating
      </span>
    );
  }
  if (trend === 'improving') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300">
        <TrendingUp className="h-3 w-3" /> Improving
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-hairline bg-panel px-2 py-0.5 text-[11px] text-slate-300">
      <Minus className="h-3 w-3" /> {trend === 'unavailable' ? 'Unavailable' : 'Stable'}
    </span>
  );
}

export function ForecastPage({
  corridors,
  forecastList,
  selectedCorridorId,
  onSelectCorridor,
  activeForecast,
}: {
  corridors: CorridorSnapshot[];
  forecastList: ForecastListItem[];
  selectedCorridorId: string;
  onSelectCorridor: (id: string) => void;
  activeForecast: CorridorForecast | null;
}) {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-medium tracking-tight text-slate-100">
            Forecast &amp; visibility trends
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Daily visibility min/avg/max values are aggregated from hourly forecasts (Open-Meteo does not provide native daily visibility). Forecast estimates are distinct from current observations
          </p>
        </div>

        <select
          value={selectedCorridorId}
          onChange={(e) => onSelectCorridor(e.target.value)}
          aria-label="Select corridor forecast"
          className="h-9 rounded-lg border border-hairline bg-surface px-3 text-xs text-slate-200 focus:border-accent focus:outline-none"
        >
          {corridors.map((c) => (
            <option key={c.corridor.corridor_id} value={c.corridor.corridor_id}>
              {c.corridor.name}
            </option>
          ))}
        </select>
      </div>

      {/* Corridor outlook cards */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
        {forecastList.map((item) => (
          <button
            key={item.corridor_id}
            type="button"
            onClick={() => onSelectCorridor(item.corridor_id)}
            className={`rounded-xl border p-4 text-left transition-colors ${
              item.corridor_id === selectedCorridorId
                ? 'border-accent/50 bg-raised'
                : 'border-hairline bg-surface hover:bg-raised/60'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <TrendPill trend={item.trend} />
              <SourceBadge source={item.source} />
            </div>
            <p className="mt-2 truncate text-xs font-medium text-slate-100">
              {item.corridor_name}
            </p>
            <p className="mt-1 text-[11px] text-slate-400">{item.trend_detail}</p>
          </button>
        ))}
      </div>

      {/* Main forecast chart */}
      <div className="rounded-xl border border-hairline bg-surface p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-medium text-slate-200">
              {activeForecast?.corridor_name || 'Corridor outlook'}
            </h2>
            <p className="text-xs text-slate-400">
              {activeForecast?.provider || 'Select a corridor with loaded weather data'}
            </p>
          </div>
          {activeForecast && (
            <div className="flex items-center gap-2">
              <TrendPill trend={activeForecast.trend} />
              <SourceBadge source={activeForecast.source} />
            </div>
          )}
        </div>

        {activeForecast?.warning && (
          <p className="mb-3 rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            {activeForecast.warning}
          </p>
        )}

        <TrendChart points={activeForecast?.hourly || []} height={320} />
      </div>

      {/* Daily rollup table */}
      <div className="rounded-xl border border-hairline bg-surface p-5">
        <h2 className="mb-3 text-sm font-medium text-slate-200">
          Daily derived outlook (from hourly visibility)
        </h2>
        {!activeForecast || activeForecast.daily.length === 0 ? (
          <p className="text-xs text-slate-400">
            No daily summaries available yet. Sync live weather or run a demo scenario.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-hairline text-slate-400">
                  <th className="py-2 pr-4 font-medium">Date</th>
                  <th className="py-2 pr-4 font-medium">Type</th>
                  <th className="py-2 pr-4 font-medium">Min vis</th>
                  <th className="py-2 pr-4 font-medium">Avg vis</th>
                  <th className="py-2 pr-4 font-medium">Hours &lt;500m</th>
                  <th className="py-2 pr-4 font-medium">Peak risk</th>
                  <th className="py-2 font-medium">Dominant weather</th>
                </tr>
              </thead>
              <tbody>
                {activeForecast.daily.map((d) => (
                  <tr key={d.date} className="border-b border-hairline/60 last:border-0">
                    <td className="py-2.5 pr-4 font-mono text-slate-200">{d.date}</td>
                    <td className="py-2.5 pr-4">
                      <SourceBadge source={d.data_type} />
                    </td>
                    <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-200">
                      {d.min_visibility_m != null ? `${d.min_visibility_m.toFixed(0)} m` : '—'}
                    </td>
                    <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-300">
                      {d.avg_visibility_m != null ? `${d.avg_visibility_m.toFixed(0)} m` : '—'}
                    </td>
                    <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-300">
                      {d.hours_below_500m} h
                    </td>
                    <td className="py-2.5 pr-4">
                      {d.peak_risk_category ? (
                        <RiskBadge
                          category={d.peak_risk_category}
                          score={d.peak_risk_score ?? undefined}
                        />
                      ) : (
                        '—'
                      )}
                    </td>
                    <td className="py-2.5 text-slate-300">{d.dominant_weather || 'Unavailable'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
