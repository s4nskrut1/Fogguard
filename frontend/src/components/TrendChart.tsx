import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { ForecastPoint } from '../types/fogguard';

function formatShortTime(ts: string): string {
  try {
    const dt = new Date(ts);
    return dt.toLocaleString('en-IN', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
    });
  } catch {
    return ts;
  }
}

export function TrendChart({
  points,
  height = 280,
}: {
  points: ForecastPoint[];
  height?: number;
}) {
  if (!points || points.length === 0) {
    return (
      <div
        className="flex items-center justify-center rounded-lg border border-hairline bg-panel/50 text-xs text-slate-400"
        style={{ height }}
      >
        No visibility series available. Sync live weather or load demo mode.
      </div>
    );
  }

  // Subsample evenly to keep chart legible across 7-day hourly windows
  const step = points.length > 96 ? 2 : 1;
  const chartData = points
    .filter((_, idx) => idx % step === 0)
    .map((p) => ({
      timestamp: p.timestamp,
      label: formatShortTime(p.timestamp),
      visibility: p.visibility_m,
      risk: p.risk_score,
      type: p.data_type,
      weather: p.weather_label || 'Unavailable',
    }));

  const firstForecast = chartData.find((d) => d.type === 'forecast');

  return (
    <div style={{ width: '100%', height }}>
      <ResponsiveContainer>
        <AreaChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
          <defs>
            <linearGradient id="visFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#7dd3fc" stopOpacity={0.32} />
              <stop offset="95%" stopColor="#7dd3fc" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="rgba(226,232,240,0.06)" vertical={false} />
          <XAxis
            dataKey="label"
            tick={{ fill: '#94a3b8', fontSize: 11, fontFamily: 'IBM Plex Mono' }}
            tickLine={false}
            axisLine={{ stroke: 'rgba(226,232,240,0.08)' }}
            minTickGap={36}
          />
          <YAxis
            tick={{ fill: '#94a3b8', fontSize: 11, fontFamily: 'IBM Plex Mono' }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v) => (v >= 1000 ? `${(v / 1000).toFixed(1)}k` : `${v}`)}
            width={44}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: '#102236',
              borderColor: 'rgba(224, 242, 254, 0.22)',
              borderRadius: '8px',
              fontSize: '12px',
              color: '#f8fafc',
            }}
            itemStyle={{ color: '#f8fafc' }}
            labelStyle={{ color: '#bae6fd', fontWeight: 500, marginBottom: '2px' }}
            formatter={(val: unknown, name: string) => {
              if (name === 'visibility') {
                return [val != null ? `${Number(val).toFixed(0)} m` : 'Unavailable', 'Visibility'];
              }
              return [val != null ? `${Number(val).toFixed(1)}/100` : 'Unavailable', 'Risk index'];
            }}
            labelFormatter={(label, payload) => {
              const row = payload?.[0]?.payload;
              const tag = row?.type === 'historical' ? 'Past/Observed' : 'Forecast';
              return `${label} · ${tag} · ${row?.weather || ''}`;
            }}
          />
          <ReferenceLine
            y={500}
            stroke="#f97316"
            strokeDasharray="4 4"
            strokeOpacity={0.7}
            label={{ value: '500m high', position: 'insideTopRight', fill: '#fdba74', fontSize: 10 }}
          />
          <ReferenceLine
            y={200}
            stroke="#ef4444"
            strokeDasharray="4 4"
            strokeOpacity={0.7}
            label={{ value: '200m very high', position: 'insideBottomRight', fill: '#fca5a5', fontSize: 10 }}
          />
          {firstForecast && (
            <ReferenceLine
              x={firstForecast.label}
              stroke="#94a3b8"
              strokeDasharray="3 3"
              label={{ value: 'Forecast →', position: 'top', fill: '#cbd5e1', fontSize: 10 }}
            />
          )}
          <Area
            type="monotone"
            dataKey="visibility"
            stroke="#7dd3fc"
            strokeWidth={2}
            fill="url(#visFill)"
            connectNulls={false}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
