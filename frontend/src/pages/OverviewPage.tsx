import { useMemo } from 'react';
import { ArrowRight } from 'lucide-react';
import type { CorridorForecast, CorridorSnapshot, DashboardSummary, RiskCategory } from '../types/fogguard';
import { StatCard } from '../components/StatCard';
import { RiskMap } from '../components/RiskMap';
import { RiskBadge, RISK_COLORS } from '../components/RiskBadge';
import { SourceBadge } from '../components/SourceBadge';
import { TrendChart } from '../components/TrendChart';
import type { NavSection } from '../components/Layout';

export function OverviewPage({
  dashboard,
  corridors,
  selectedCorridorId,
  onSelectCorridor,
  activeForecast,
  onNavigate,
}: {
  dashboard: DashboardSummary;
  corridors: CorridorSnapshot[];
  selectedCorridorId: string;
  onSelectCorridor: (id: string) => void;
  activeForecast: CorridorForecast | null;
  onNavigate: (section: NavSection) => void;
}) {
  const avgVis = useMemo(() => {
    const vals = corridors
      .map((c) => c.assessment.observation.visibility_m)
      .filter((v): v is number => v !== null);
    if (vals.length === 0) return null;
    return vals.reduce((a, b) => a + b, 0) / vals.length;
  }, [corridors]);

  const riskDist = useMemo(() => {
    const counts: Record<RiskCategory, number> = { low: 0, moderate: 0, high: 0, critical: 0 };
    corridors.forEach((c) => {
      counts[c.assessment.category] = (counts[c.assessment.category] || 0) + 1;
    });
    return counts;
  }, [corridors]);

  const highRiskCount = riskDist.high + riskDist.critical;
  const totalForBar = Math.max(1, corridors.length);
  const activeSnap =
    corridors.find((c) => c.corridor.corridor_id === selectedCorridorId) || corridors[0] || null;

  return (
    <div className="space-y-6">
      {/* Frosted Winter Hero Banner with atmospheric foggy mountain highway visual */}
      <div className="winter-hero relative overflow-hidden rounded-2xl p-6 lg:px-8 lg:py-9">
        <img
          src="/winter-hero.jpg"
          alt=""
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 h-full w-full object-cover object-center opacity-70"
        />
        <div
          className="pointer-events-none absolute inset-0"
          aria-hidden="true"
          style={{
            background:
              'linear-gradient(95deg, rgba(7, 19, 32, 0.90) 0%, rgba(9, 25, 43, 0.72) 48%, rgba(12, 34, 58, 0.32) 100%)',
          }}
        />
        <div className="relative z-10 flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-xl">
            <h1 className="animate-text-reveal frost-sheen-text text-2xl font-medium tracking-tight lg:text-3xl">
              Winter corridor risk overview
            </h1>
            <p className="animate-fade-up stagger-1 mt-1.5 text-xs text-sky-100/85 lg:text-sm">
              See the risk before the road disappears · Live visibility, frost risk &amp; highway advisories
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-sky-100/85">
            <span>Sources active:</span>
            {Object.entries(dashboard.source_breakdown).map(([src, count]) => (
              <span
                key={src}
                className="rounded-md border border-frost/25 bg-panel/75 px-2 py-0.5 font-mono text-[11px] text-sky-50 backdrop-blur-md"
              >
                {src}: {count}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Top KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Monitored corridors"
          value={String(corridors.length)}
          meta={`${dashboard.total_corridors} total configured routes`}
          className="stagger-1"
        />
        <StatCard
          label="High & critical corridors"
          value={String(highRiskCount)}
          meta={`${riskDist.critical} critical · ${riskDist.high} high`}
          accentColor={riskDist.critical > 0 ? '#ef4444' : riskDist.high > 0 ? '#f97316' : '#22c55e'}
          className="stagger-2"
        />
        <StatCard
          label="Average visibility"
          value={avgVis != null ? `${avgVis >= 1000 ? `${(avgVis / 1000).toFixed(1)} km` : `${avgVis.toFixed(0)} m`}` : '—'}
          meta={avgVis != null ? 'Across corridors with data' : 'Sync weather or load demo'}
          className="stagger-3"
        />
        <StatCard
          label="Active alerts"
          value={String(dashboard.active_alerts_count)}
          meta={`${dashboard.total_alerts_count} total in alert history`}
          accentColor={dashboard.active_alerts_count > 0 ? '#f97316' : undefined}
          className="stagger-4"
        />
      </div>

      {/* Map + Risk Distribution */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2 space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-medium text-slate-200">Interactive risk map</h2>
            <button
              type="button"
              onClick={() => onNavigate('map')}
              className="inline-flex items-center gap-1 text-xs text-accent hover:text-sky-300"
            >
              Open full map <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <RiskMap
            corridors={corridors}
            selectedId={activeSnap?.corridor.corridor_id || null}
            onSelect={onSelectCorridor}
            height={380}
          />
        </div>

        <div className="flex flex-col justify-between gap-4 rounded-xl border border-hairline bg-surface p-5">
          <div>
            <h2 className="text-sm font-medium text-slate-200">Risk distribution</h2>
            <p className="mt-1 text-xs text-slate-400">
              Current corridor breakdown by advisory category
            </p>

            <div className="mt-4 flex h-2.5 w-full overflow-hidden rounded-full bg-panel">
              {(['low', 'moderate', 'high', 'critical'] as RiskCategory[]).map((cat) => {
                const w = (riskDist[cat] / totalForBar) * 100;
                if (w <= 0) return null;
                return (
                  <div
                    key={cat}
                    className="transition-[width] duration-500 ease-out"
                    style={{ width: `${w}%`, backgroundColor: RISK_COLORS[cat] }}
                    title={`${cat}: ${riskDist[cat]}`}
                  />
                );
              })}
            </div>

            <div className="mt-4 space-y-2.5">
              {(['critical', 'high', 'moderate', 'low'] as RiskCategory[]).map((cat) => (
                <div key={cat} className="flex items-center justify-between text-xs">
                  <span className="inline-flex items-center gap-2 capitalize text-slate-300">
                    <span
                      className="h-2 w-2 rounded-full"
                      style={{ backgroundColor: RISK_COLORS[cat] }}
                    />
                    {cat} risk
                  </span>
                  <span className="font-mono tabular-nums text-slate-200">
                    {riskDist[cat]}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {activeSnap && (
            <div className="border-t border-hairline pt-4">
              <div className="flex items-center justify-between gap-2">
                <p className="truncate text-xs font-medium text-slate-200">
                  {activeSnap.corridor.highway_code} · {activeSnap.corridor.start_city}–
                  {activeSnap.corridor.end_city}
                </p>
                <SourceBadge
                  source={activeSnap.assessment.source}
                  freshness={activeSnap.assessment.observation.freshness}
                />
              </div>
              <div className="mt-2.5 grid grid-cols-3 gap-2 text-xs">
                <div className="rounded-lg border border-hairline bg-panel p-2">
                  <p className="text-[10px] text-slate-400">Visibility</p>
                  <p className="mt-0.5 font-mono tabular-nums text-slate-100">
                    {activeSnap.assessment.observation.visibility_m != null
                      ? `${activeSnap.assessment.observation.visibility_m.toFixed(0)} m`
                      : '—'}
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-2">
                  <p className="text-[10px] text-slate-400">Risk index</p>
                  <p className="mt-0.5 font-mono tabular-nums text-slate-100">
                    {activeSnap.assessment.score.toFixed(0)}/100
                  </p>
                </div>
                <div className="rounded-lg border border-hairline bg-panel p-2">
                  <p className="text-[10px] text-slate-400">Humidity</p>
                  <p className="mt-0.5 font-mono tabular-nums text-slate-100">
                    {activeSnap.assessment.observation.relative_humidity_pct != null
                      ? `${activeSnap.assessment.observation.relative_humidity_pct.toFixed(0)}%`
                      : '—'}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Lower section: Visibility trend chart + Highest-risk corridors + Recent alerts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        <div className="xl:col-span-2 rounded-xl border border-hairline bg-surface p-5">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-medium text-slate-200">
                Visibility trend — {activeSnap?.corridor.name || 'Select corridor'}
              </h2>
              <p className="text-xs text-slate-400">
                Historical &amp; forward forecast visibility in metres (dashed lines mark prototype risk bands)
              </p>
            </div>
            {activeForecast && <SourceBadge source={activeForecast.source} />}
          </div>
          <TrendChart points={activeForecast?.hourly || []} height={260} />
        </div>

        <div className="rounded-xl border border-hairline bg-surface p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-medium text-slate-200">Highest-risk corridors</h2>
            <button
              type="button"
              onClick={() => onNavigate('authority')}
              className="text-xs text-accent hover:text-sky-300"
            >
              Authority view
            </button>
          </div>
          <div className="space-y-2">
            {corridors.slice(0, 6).map((snap) => (
              <button
                key={snap.corridor.corridor_id}
                type="button"
                onClick={() => onSelectCorridor(snap.corridor.corridor_id)}
                className={`flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left transition-colors ${
                  snap.corridor.corridor_id === activeSnap?.corridor.corridor_id
                    ? 'border-accent/40 bg-raised'
                    : 'border-hairline bg-panel hover:bg-raised/60'
                }`}
              >
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-slate-200">
                    {snap.corridor.highway_code} · {snap.corridor.start_city}–{snap.corridor.end_city}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-400">
                    Vis:{' '}
                    {snap.assessment.observation.visibility_m != null
                      ? `${snap.assessment.observation.visibility_m.toFixed(0)} m`
                      : 'Unavailable'}
                  </p>
                </div>
                <RiskBadge category={snap.assessment.category} score={snap.assessment.score} />
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Recent alerts strip */}
      <div className="rounded-xl border border-hairline bg-surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-medium text-slate-200">Recent alerts</h2>
          <button
            type="button"
            onClick={() => onNavigate('alerts')}
            className="text-xs text-accent hover:text-sky-300"
          >
            View alert history
          </button>
        </div>
        {dashboard.recent_alerts.length === 0 ? (
          <p className="text-xs text-slate-400">
            No alerts triggered yet. Trigger a dense fog scenario above to test automated alerting.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-hairline text-slate-400">
                  <th className="py-2 pr-4 font-medium">Corridor</th>
                  <th className="py-2 pr-4 font-medium">Level</th>
                  <th className="py-2 pr-4 font-medium">Visibility</th>
                  <th className="py-2 pr-4 font-medium">Source</th>
                  <th className="py-2 pr-4 font-medium">Status</th>
                  <th className="py-2 font-medium">Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {dashboard.recent_alerts.slice(0, 5).map((a) => (
                  <tr key={a.alert_id} className="border-b border-hairline/60 last:border-0">
                    <td className="py-2.5 pr-4 font-medium text-slate-200">{a.corridor_name}</td>
                    <td className="py-2.5 pr-4">
                      <RiskBadge category={a.risk_category} score={a.risk_score} />
                    </td>
                    <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-300">
                      {a.visibility_m != null ? `${a.visibility_m.toFixed(0)} m` : 'Unavailable'}
                    </td>
                    <td className="py-2.5 pr-4">
                      <SourceBadge source={a.source} />
                    </td>
                    <td className="py-2.5 pr-4 capitalize text-slate-300">{a.status}</td>
                    <td className="py-2.5 font-mono text-[11px] text-slate-400">
                      {new Date(a.created_at).toLocaleString('en-IN')}
                    </td>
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
