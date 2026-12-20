import { useState } from 'react';
import { CheckCircle2, Lock, ShieldCheck } from 'lucide-react';
import type {
  AlertRecord,
  AuditLogEntry,
  AuthUser,
  CorridorSnapshot,
} from '../types/fogguard';
import { RiskBadge } from '../components/RiskBadge';
import { SourceBadge } from '../components/SourceBadge';

export function AuthorityPage({
  user,
  onOpenLogin,
  corridors,
  alerts,
  auditLogs,
  onAcknowledge,
}: {
  user: AuthUser | null;
  onOpenLogin: () => void;
  corridors: CorridorSnapshot[];
  alerts: AlertRecord[];
  auditLogs: AuditLogEntry[];
  onAcknowledge: (alertId: string, note: string) => Promise<void>;
}) {
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const isAuthority = user?.role === 'authority';
  const unacked = alerts.filter((a) => a.status === 'active');

  const handleAck = async (alertId: string) => {
    setBusyId(alertId);
    setErrMsg(null);
    try {
      await onAcknowledge(alertId, notes[alertId] || 'Reviewed by highway control desk.');
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Acknowledgement failed');
    } finally {
      setBusyId(null);
    }
  };

  // Regional distribution
  const byRegion: Record<string, { total: number; highCrit: number }> = {};
  corridors.forEach((c) => {
    const r = c.corridor.region;
    byRegion[r] = byRegion[r] || { total: 0, highCrit: 0 };
    byRegion[r].total += 1;
    if (c.assessment.category === 'high' || c.assessment.category === 'critical') {
      byRegion[r].highCrit += 1;
    }
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-medium tracking-tight text-slate-100">
            Authority monitoring panel
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Prioritize hazardous corridors, acknowledge active alerts, and inspect operational audit logs
          </p>
        </div>

        {!isAuthority && (
          <button
            type="button"
            onClick={onOpenLogin}
            className="inline-flex h-9 items-center gap-2 rounded-lg bg-slate-100 px-4 text-xs font-medium text-slate-900 hover:bg-white"
          >
            <Lock className="h-3.5 w-3.5" />
            Sign in as authority
          </button>
        )}
      </div>

      {!isAuthority && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/25 bg-amber-500/[0.06] p-4 text-xs text-amber-200">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
          <div>
            <p className="font-medium">Read-only preview mode</p>
            <p className="mt-0.5 text-slate-300">
              Alert acknowledgement and audit log inspection require the{' '}
              <span className="font-mono">authority</span> role (demo account:{' '}
              <span className="font-mono">authority@fogguard.demo</span>).
            </p>
          </div>
        </div>
      )}

      {errMsg && (
        <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
          {errMsg}
        </p>
      )}

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* Priority Queue */}
        <div className="xl:col-span-2 rounded-xl border border-hairline bg-surface p-5">
          <h2 className="mb-3 text-sm font-medium text-slate-200">
            Corridor priority queue (sorted by risk index)
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-hairline text-slate-400">
                  <th className="py-2 pr-3 font-medium">Corridor</th>
                  <th className="py-2 pr-3 font-medium">Region</th>
                  <th className="py-2 pr-3 font-medium">Risk</th>
                  <th className="py-2 pr-3 font-medium">Visibility</th>
                  <th className="py-2 pr-3 font-medium">Source</th>
                  <th className="py-2 font-medium">Confidence</th>
                </tr>
              </thead>
              <tbody>
                {corridors.map(({ corridor, assessment }) => (
                  <tr key={corridor.corridor_id} className="border-b border-hairline/60 last:border-0">
                    <td className="py-2.5 pr-3 font-medium text-slate-200">
                      {corridor.highway_code} · {corridor.start_city}–{corridor.end_city}
                    </td>
                    <td className="py-2.5 pr-3 text-slate-400">{corridor.region}</td>
                    <td className="py-2.5 pr-3">
                      <RiskBadge category={assessment.category} score={assessment.score} />
                    </td>
                    <td className="py-2.5 pr-3 font-mono tabular-nums text-slate-200">
                      {assessment.observation.visibility_m != null
                        ? `${assessment.observation.visibility_m.toFixed(0)} m`
                        : 'Unavailable'}
                    </td>
                    <td className="py-2.5 pr-3">
                      <SourceBadge source={assessment.source} freshness={assessment.observation.freshness} />
                    </td>
                    <td className="py-2.5 font-mono tabular-nums text-slate-300">
                      {assessment.confidence_pct.toFixed(0)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Regional summary */}
        <div className="rounded-xl border border-hairline bg-surface p-5">
          <h2 className="mb-3 text-sm font-medium text-slate-200">Risk distribution by region</h2>
          <div className="space-y-3">
            {Object.entries(byRegion).map(([region, stats]) => (
              <div key={region} className="rounded-lg border border-hairline bg-panel p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-200">{region}</span>
                  <span className="font-mono tabular-nums text-slate-300">
                    {stats.highCrit}/{stats.total} elevated
                  </span>
                </div>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-orange-500"
                    style={{ width: `${(stats.highCrit / Math.max(1, stats.total)) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Active Alert Acknowledgement */}
      <div className="rounded-xl border border-hairline bg-surface p-5">
        <h2 className="mb-3 text-sm font-medium text-slate-200">
          Pending alert acknowledgements ({unacked.length})
        </h2>
        {unacked.length === 0 ? (
          <p className="text-xs text-slate-400">
            All alerts are acknowledged or no threshold crossings are active.
          </p>
        ) : (
          <div className="space-y-3">
            {unacked.map((a) => (
              <div
                key={a.alert_id}
                className="flex flex-col gap-3 rounded-lg border border-hairline bg-panel p-4 lg:flex-row lg:items-center lg:justify-between"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-slate-100">{a.corridor_name}</span>
                    <RiskBadge category={a.risk_category} score={a.risk_score} />
                    <SourceBadge source={a.source} />
                  </div>
                  <p className="mt-1 text-xs text-slate-400">{a.precaution}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="text"
                    placeholder="Dispatch / operator note"
                    value={notes[a.alert_id] || ''}
                    onChange={(e) => setNotes((prev) => ({ ...prev, [a.alert_id]: e.target.value }))}
                    disabled={!isAuthority}
                    className="h-8 w-56 rounded-lg border border-hairline bg-surface px-2.5 text-xs text-slate-100 focus:border-accent focus:outline-none disabled:opacity-50"
                  />
                  <button
                    type="button"
                    disabled={!isAuthority || busyId === a.alert_id}
                    onClick={() => handleAck(a.alert_id)}
                    className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-slate-100 px-3 text-xs font-medium text-slate-900 hover:bg-white disabled:opacity-40"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    {busyId === a.alert_id ? 'Saving...' : 'Acknowledge'}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Audit Log */}
      {isAuthority && (
        <div className="rounded-xl border border-hairline bg-surface p-5">
          <h2 className="mb-3 text-sm font-medium text-slate-200">Recent audit log</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-hairline text-slate-400">
                  <th className="py-2 pr-4 font-medium">Timestamp</th>
                  <th className="py-2 pr-4 font-medium">Actor</th>
                  <th className="py-2 pr-4 font-medium">Action</th>
                  <th className="py-2 font-medium">Resource</th>
                </tr>
              </thead>
              <tbody>
                {auditLogs.slice(0, 15).map((log) => (
                  <tr key={log.log_id} className="border-b border-hairline/60 last:border-0">
                    <td className="py-2 pr-4 font-mono text-[11px] text-slate-400">
                      {new Date(log.timestamp).toLocaleString('en-IN')}
                    </td>
                    <td className="py-2 pr-4 text-slate-200">
                      {log.actor} <span className="font-mono text-[10px] text-slate-400">({log.role})</span>
                    </td>
                    <td className="py-2 pr-4 font-mono text-slate-300">{log.action}</td>
                    <td className="py-2 font-mono text-slate-400">{log.resource}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
