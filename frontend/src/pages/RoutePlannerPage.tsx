import { useEffect, useRef, useState, type FormEvent } from 'react';
import { ArrowLeftRight, Clock, Loader2, MapPin, Navigation } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import type { LocationSearchResult, RouteBriefingResponse } from '../types/fogguard';
import { RouteMap } from '../components/RouteMap';
import { RiskBadge, RISK_COLORS } from '../components/RiskBadge';
import { SourceBadge } from '../components/SourceBadge';

interface RouteEndpoint {
  name: string;
  lat: number;
  lon: number;
  meta?: string;
}

const QUICK_ROUTES: { label: string; origin: RouteEndpoint; dest: RouteEndpoint }[] = [
  {
    label: 'New Delhi → Agra',
    origin: { name: 'New Delhi', lat: 28.6139, lon: 77.209, meta: 'Delhi, India' },
    dest: { name: 'Agra', lat: 27.1767, lon: 78.0081, meta: 'Uttar Pradesh, India' },
  },
  {
    label: 'Delhi → Chandigarh',
    origin: { name: 'New Delhi', lat: 28.6139, lon: 77.209, meta: 'Delhi, India' },
    dest: { name: 'Chandigarh', lat: 30.7333, lon: 76.7794, meta: 'Chandigarh, India' },
  },
  {
    label: 'Jaipur → Agra',
    origin: { name: 'Jaipur', lat: 26.9124, lon: 75.7873, meta: 'Rajasthan, India' },
    dest: { name: 'Agra', lat: 27.1767, lon: 78.0081, meta: 'Uttar Pradesh, India' },
  },
];

function PlacePicker({
  label,
  text,
  onTextChange,
  value,
  onChange,
  placeholder,
}: {
  label: string;
  text: string;
  onTextChange: (next: string) => void;
  value: RouteEndpoint | null;
  onChange: (endpoint: RouteEndpoint | null) => void;
  placeholder: string;
}) {
  const [results, setResults] = useState<LocationSearchResult[]>([]);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const boxRef = useRef<HTMLDivElement | null>(null);
  const skipNextLookupRef = useRef(false);

  useEffect(() => {
    const onClickOutside = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onClickOutside);
    return () => document.removeEventListener('mousedown', onClickOutside);
  }, []);

  useEffect(() => {
    if (skipNextLookupRef.current) {
      skipNextLookupRef.current = false;
      return;
    }
    const q = text.trim();
    if (q.length < 2) {
      setResults([]);
      setErr(null);
      setOpen(false);
      return;
    }
    // Skip re-searching if the text already matches the confirmed selection
    if (value && value.name.toLowerCase() === q.toLowerCase()) {
      return;
    }

    const timer = window.setTimeout(async () => {
      setLoading(true);
      setErr(null);
      try {
        const res = await api.searchLocations(q);
        setResults(res.results);
        setOpen(true);
      } catch (e) {
        setErr(e instanceof Error ? e.message : 'Lookup failed');
        setResults([]);
        setOpen(true);
      } finally {
        setLoading(false);
      }
    }, 300);

    return () => window.clearTimeout(timer);
  }, [text, value]);

  return (
    <div ref={boxRef} className="relative min-w-[200px] flex-1">
      <label className="block text-[11px] text-slate-400">{label}</label>
      <div className="mt-1 flex h-9 items-center gap-2 rounded-lg border border-hairline bg-panel px-2.5 focus-within:border-accent/60">
        {loading ? (
          <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-accent" />
        ) : (
          <MapPin className="h-3.5 w-3.5 shrink-0 text-slate-400" strokeWidth={1.6} />
        )}
        <input
          type="text"
          value={text}
          onFocus={() => {
            if (results.length > 0 || err) setOpen(true);
          }}
          onChange={(e) => {
            onTextChange(e.target.value);
            // Clear stale selected coordinates as soon as the user edits the city name
            if (value) onChange(null);
          }}
          placeholder={placeholder}
          className="w-full bg-transparent text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none"
        />
      </div>
      {value ? (
        <p className="mt-1 truncate font-mono text-[10px] text-emerald-300/80">
          {value.name}
          {value.meta ? ` · ${value.meta}` : ''} ({value.lat.toFixed(2)}, {value.lon.toFixed(2)})
        </p>
      ) : (
        <p className="mt-1 truncate text-[10px] text-slate-500">
          {text.trim().length >= 2 ? 'Select a match or click Analyze to auto-find' : 'Type any city worldwide'}
        </p>
      )}
      {open && (
        <div className="absolute left-0 right-0 top-[62px] z-[900] overflow-hidden rounded-xl border border-hairline bg-surface shadow-2xl">
          {err ? (
            <p className="px-3 py-2 text-xs text-red-300">{err}</p>
          ) : results.length === 0 && !loading ? (
            <p className="px-3 py-2 text-xs text-slate-400">No matches found</p>
          ) : (
            <ul className="divide-y divide-hairline">
              {results.map((r) => (
                <li key={`${r.id}-${r.latitude}-${r.longitude}`}>
                  <button
                    type="button"
                    onClick={() => {
                      skipNextLookupRef.current = true;
                      onChange({
                        name: r.name,
                        lat: r.latitude,
                        lon: r.longitude,
                        meta: [r.admin1, r.country].filter(Boolean).join(', '),
                      });
                      onTextChange(r.name);
                      setOpen(false);
                    }}
                    className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs hover:bg-raised"
                  >
                    <span className="truncate font-medium text-slate-100">{r.name}</span>
                    <span className="ml-2 truncate text-[11px] text-slate-400">
                      {[r.admin1, r.country].filter(Boolean).join(', ')}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

function fmtHour(ts: string): string {
  try {
    return new Date(ts).toLocaleTimeString('en-IN', {
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  } catch {
    return ts;
  }
}

export function RoutePlannerPage() {
  const [origin, setOrigin] = useState<RouteEndpoint | null>(null);
  const [dest, setDest] = useState<RouteEndpoint | null>(null);
  const [originText, setOriginText] = useState('');
  const [destText, setDestText] = useState('');
  const [briefing, setBriefing] = useState<RouteBriefingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const resolveEndpoint = async (
    current: RouteEndpoint | null,
    rawText: string,
    label: string
  ): Promise<RouteEndpoint> => {
    if (current) return current;
    const q = rawText.trim();
    if (q.length < 2) {
      throw new Error(`Enter a valid ${label} city (at least 2 characters).`);
    }
    const res = await api.searchLocations(q);
    if (!res.results.length) {
      throw new Error(`Could not find location "${q}" for ${label}.`);
    }
    const top = res.results[0];
    return {
      name: top.name,
      lat: top.latitude,
      lon: top.longitude,
      meta: [top.admin1, top.country].filter(Boolean).join(', '),
    };
  };

  const runPlan = async (origOverride?: RouteEndpoint, dstOverride?: RouteEndpoint) => {
    setLoading(true);
    setError(null);
    try {
      const resolvedOrig =
        origOverride ?? (await resolveEndpoint(origin, originText, 'origin'));
      const resolvedDest =
        dstOverride ?? (await resolveEndpoint(dest, destText, 'destination'));

      setOrigin(resolvedOrig);
      setOriginText(resolvedOrig.name);
      setDest(resolvedDest);
      setDestText(resolvedDest.name);

      const res = await api.planRoute({
        origin_name: resolvedOrig.name,
        origin_lat: resolvedOrig.lat,
        origin_lon: resolvedOrig.lon,
        dest_name: resolvedDest.name,
        dest_lat: resolvedDest.lat,
        dest_lon: resolvedDest.lon,
        waypoints: 5,
      });
      setBriefing(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Route briefing failed.');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    runPlan();
  };

  const handleSwap = () => {
    const nextOrig = dest;
    const nextDest = origin;
    const nextOrigText = destText;
    const nextDestText = originText;
    setOrigin(nextOrig);
    setDest(nextDest);
    setOriginText(nextOrigText);
    setDestText(nextDestText);
  };

  const applyPreset = (preset: (typeof QUICK_ROUTES)[number]) => {
    setOrigin(preset.origin);
    setDest(preset.dest);
    setOriginText(preset.origin.name);
    setDestText(preset.dest.name);
    runPlan(preset.origin, preset.dest);
  };

  const windowChartData = (briefing?.departure_hours || []).map((h) => {
    const inSafest =
      briefing?.safest_window &&
      h.timestamp >= briefing.safest_window.start_timestamp &&
      h.timestamp <= briefing.safest_window.end_timestamp;
    return {
      timestamp: h.timestamp,
      label: fmtHour(h.timestamp),
      risk: h.max_risk_score,
      category: h.risk_category,
      minVis: h.min_visibility_m,
      inSafest: Boolean(inSafest),
    };
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-medium tracking-tight text-slate-100">
          Route fog briefing &amp; departure advisor
        </h1>
        <p className="mt-1 text-xs text-slate-400">
          Snaps driving routes via OSRM/OpenStreetMap and samples live Open-Meteo visibility across 5 waypoints to find hazardous stretches and the safest 3-hour departure window
        </p>
      </div>

      {/* Planner controls */}
      <form
        onSubmit={handleSubmit}
        className="space-y-3 rounded-xl border border-hairline bg-surface p-5"
      >
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[11px] text-slate-400">Quick routes:</span>
          {QUICK_ROUTES.map((q) => (
            <button
              key={q.label}
              type="button"
              onClick={() => applyPreset(q)}
              className="rounded-md border border-hairline bg-panel px-2.5 py-1 text-[11px] text-slate-300 transition-colors hover:border-accent/40 hover:text-slate-100"
            >
              {q.label}
            </button>
          ))}
        </div>

        <div className="flex flex-col gap-3 lg:flex-row lg:items-end">
          <PlacePicker
            label="Origin"
            text={originText}
            onTextChange={setOriginText}
            value={origin}
            onChange={setOrigin}
            placeholder="e.g. Mumbai, London, Shimla..."
          />
          <button
            type="button"
            onClick={handleSwap}
            aria-label="Swap origin and destination"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-hairline bg-panel text-slate-300 hover:bg-raised lg:mb-5"
          >
            <ArrowLeftRight className="h-4 w-4" strokeWidth={1.6} />
          </button>
          <PlacePicker
            label="Destination"
            text={destText}
            onTextChange={setDestText}
            value={dest}
            onChange={setDest}
            placeholder="e.g. Pune, Manchester, Manali..."
          />
          <button
            type="submit"
            disabled={loading}
            className="inline-flex h-9 shrink-0 items-center justify-center gap-2 rounded-lg bg-slate-100 px-5 text-xs font-medium text-slate-900 hover:bg-white disabled:opacity-50 lg:mb-5"
          >
            {loading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Navigation className="h-3.5 w-3.5" strokeWidth={1.75} />
            )}
            {loading ? 'Analyzing route...' : 'Analyze route fog'}
          </button>
        </div>

        {error && (
          <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
            {error}
          </p>
        )}
      </form>

      {!briefing && !loading && (
        <div className="rounded-xl border border-hairline bg-surface p-10 text-center">
          <Navigation className="mx-auto h-6 w-6 text-slate-500" strokeWidth={1.5} />
          <p className="mt-3 text-sm font-medium text-slate-200">
            Select an origin and destination to generate a fog risk briefing
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Try clicking one of the quick routes above (requires internet for live OSRM + Open-Meteo data)
          </p>
        </div>
      )}

      {briefing && (
        <div className="space-y-5">
          {briefing.warnings.length > 0 && (
            <div className="space-y-1 rounded-xl border border-amber-500/25 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
              {briefing.warnings.map((w, idx) => (
                <p key={idx}>{w}</p>
              ))}
            </div>
          )}

          {/* Summary KPIs */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-xl border border-hairline bg-surface p-5">
              <p className="text-xs text-slate-400">Route distance</p>
              <p className="mt-2 font-mono text-2xl font-medium tabular-nums text-slate-100">
                {briefing.distance_km.toFixed(0)} km
              </p>
              <p className="mt-1 text-[11px] text-slate-400">
                {briefing.duration_min != null
                  ? `~${Math.floor(briefing.duration_min / 60)}h ${Math.round(briefing.duration_min % 60)}m driving · `
                  : ''}
                {briefing.geometry_source === 'osrm_driving_route'
                  ? 'OSRM road route'
                  : 'Straight-line fallback'}
              </p>
            </div>
            <div className="rounded-xl border border-hairline bg-surface p-5">
              <p className="text-xs text-slate-400">Worst stretch risk</p>
              <div className="mt-2 flex items-center gap-2">
                <span className="font-mono text-2xl font-medium tabular-nums text-slate-100">
                  {briefing.weather_source === 'unavailable'
                    ? '—'
                    : `${briefing.overall_risk_score.toFixed(0)}/100`}
                </span>
                {briefing.weather_source !== 'unavailable' && (
                  <RiskBadge category={briefing.overall_risk_category} />
                )}
              </div>
              <p className="mt-1 truncate text-[11px] text-slate-400">
                {briefing.worst_stretch_label}
              </p>
            </div>
            <div className="rounded-xl border border-hairline bg-surface p-5">
              <p className="text-xs text-slate-400">Lowest visibility on route</p>
              <p className="mt-2 font-mono text-2xl font-medium tabular-nums text-slate-100">
                {briefing.min_visibility_m != null
                  ? `${briefing.min_visibility_m.toFixed(0)} m`
                  : 'Unavailable'}
              </p>
              <div className="mt-1">
                <SourceBadge source={briefing.weather_source} />
              </div>
            </div>
            <div className="rounded-xl border border-hairline bg-surface p-5">
              <div className="flex items-center gap-1.5 text-xs text-slate-400">
                <Clock className="h-3.5 w-3.5 text-accent" />
                <span>Safest 3-hour window</span>
              </div>
              {briefing.safest_window ? (
                <>
                  <p className="mt-2 font-mono text-xl font-medium tabular-nums text-emerald-300">
                    {fmtHour(briefing.safest_window.start_timestamp)} –{' '}
                    {fmtHour(briefing.safest_window.end_timestamp)}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">
                    Peak risk {briefing.safest_window.peak_risk_score.toFixed(0)}/100
                    {briefing.safest_window.min_visibility_m != null
                      ? ` · min ${briefing.safest_window.min_visibility_m.toFixed(0)} m`
                      : ''}
                  </p>
                </>
              ) : (
                <p className="mt-2 text-xs text-slate-400">Forecast window unavailable</p>
              )}
            </div>
          </div>

          {/* Segmented Map + 24h Departure Chart */}
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
            <div className="xl:col-span-2 space-y-2">
              <h2 className="text-sm font-medium text-slate-200">
                Color-coded route segments ({briefing.origin_name} → {briefing.dest_name})
              </h2>
              <RouteMap briefing={briefing} height={420} />
            </div>

            <div className="flex flex-col rounded-xl border border-hairline bg-surface p-5">
              <h2 className="text-sm font-medium text-slate-200">Next 24h peak route risk</h2>
              <p className="mt-0.5 text-[11px] text-slate-400">
                Highlighted bars mark the lowest-risk 3-hour departure window
              </p>
              {windowChartData.length === 0 ? (
                <div className="flex flex-1 items-center justify-center text-xs text-slate-400">
                  Forecast data unavailable
                </div>
              ) : (
                <div className="mt-4 h-[290px] w-full">
                  <ResponsiveContainer>
                    <BarChart data={windowChartData} margin={{ top: 8, right: 6, left: -16, bottom: 0 }}>
                      <CartesianGrid stroke="rgba(226,232,240,0.06)" vertical={false} />
                      <XAxis
                        dataKey="label"
                        tick={{ fill: '#94a3b8', fontSize: 10, fontFamily: 'IBM Plex Mono' }}
                        tickLine={false}
                        axisLine={{ stroke: 'rgba(226,232,240,0.08)' }}
                        minTickGap={22}
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: '#94a3b8', fontSize: 10, fontFamily: 'IBM Plex Mono' }}
                        tickLine={false}
                        axisLine={false}
                      />
                      <Tooltip
                        cursor={{ fill: 'rgba(186, 230, 253, 0.08)' }}
                        contentStyle={{
                          backgroundColor: '#102236',
                          borderColor: 'rgba(224, 242, 254, 0.22)',
                          borderRadius: '8px',
                          fontSize: '12px',
                          color: '#f8fafc',
                        }}
                        itemStyle={{ color: '#f8fafc' }}
                        labelStyle={{ color: '#bae6fd', fontWeight: 500, marginBottom: '2px' }}
                        formatter={(val: unknown) => [`${Number(val).toFixed(1)}/100`, 'Peak risk']}
                        labelFormatter={(lbl, payload) => {
                          const row = payload?.[0]?.payload;
                          const vis = row?.minVis != null ? `· ${Number(row.minVis).toFixed(0)} m min vis` : '';
                          return `${lbl}${row?.inSafest ? ' · Safest window' : ''} ${vis}`.trim();
                        }}
                      />
                      <Bar dataKey="risk" radius={[3, 3, 0, 0]} isAnimationActive={false}>
                        {windowChartData.map((entry, idx) => (
                          <Cell
                            key={idx}
                            fill={entry.inSafest ? '#7dd3fc' : RISK_COLORS[entry.category]}
                            fillOpacity={entry.inSafest ? 1 : 0.72}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              {briefing.safest_window && (
                <p className="mt-3 rounded-lg border border-sky-500/20 bg-sky-500/10 px-3 py-2 text-[11px] text-sky-200">
                  {briefing.safest_window.summary}
                </p>
              )}
            </div>
          </div>

          {/* Waypoint Breakdown Table */}
          <div className="rounded-xl border border-hairline bg-surface p-5">
            <h2 className="mb-3 text-sm font-medium text-slate-200">
              Sampled waypoint conditions along route
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-hairline text-slate-400">
                    <th className="py-2 pr-4 font-medium">Waypoint</th>
                    <th className="py-2 pr-4 font-medium">Distance</th>
                    <th className="py-2 pr-4 font-medium">Visibility</th>
                    <th className="py-2 pr-4 font-medium">Humidity</th>
                    <th className="py-2 pr-4 font-medium">Condition</th>
                    <th className="py-2 pr-4 font-medium">Risk</th>
                    <th className="py-2 font-medium">Source</th>
                  </tr>
                </thead>
                <tbody>
                  {briefing.waypoints.map((wp) => (
                    <tr key={wp.index} className="border-b border-hairline/60 last:border-0">
                      <td className="py-2.5 pr-4 font-medium text-slate-200">{wp.label}</td>
                      <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-300">
                        {wp.distance_from_origin_km.toFixed(0)} km
                      </td>
                      <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-200">
                        {wp.assessment.observation.visibility_m != null
                          ? `${wp.assessment.observation.visibility_m.toFixed(0)} m`
                          : 'Unavailable'}
                      </td>
                      <td className="py-2.5 pr-4 font-mono tabular-nums text-slate-300">
                        {wp.assessment.observation.relative_humidity_pct != null
                          ? `${wp.assessment.observation.relative_humidity_pct.toFixed(0)}%`
                          : '—'}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-300">
                        {wp.assessment.observation.weather_label || 'Unavailable'}
                      </td>
                      <td className="py-2.5 pr-4">
                        <RiskBadge
                          category={wp.assessment.category}
                          score={wp.assessment.score}
                        />
                      </td>
                      <td className="py-2.5">
                        <SourceBadge
                          source={wp.assessment.source}
                          freshness={wp.assessment.observation.freshness}
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-3 text-[11px] text-slate-400">{briefing.disclaimer}</p>
          </div>
        </div>
      )}
    </div>
  );
}
