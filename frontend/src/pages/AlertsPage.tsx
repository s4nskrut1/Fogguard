import { useState, type FormEvent } from 'react';
import { BellPlus, Trash2 } from 'lucide-react';
import type {
  AlertRecord,
  CorridorSnapshot,
  RiskCategory,
  Subscription,
} from '../types/fogguard';
import { RiskBadge } from '../components/RiskBadge';
import { SourceBadge } from '../components/SourceBadge';

export function AlertsPage({
  alerts,
  corridors,
  subscriptions,
  onCreateSubscription,
  onDeleteSubscription,
  cloudNotifierMode,
}: {
  alerts: AlertRecord[];
  corridors: CorridorSnapshot[];
  subscriptions: Subscription[];
  onCreateSubscription: (payload: {
    user_email: string;
    user_name: string;
    corridor_id: string;
    min_category: RiskCategory;
    channel: string;
  }) => Promise<void>;
  onDeleteSubscription: (id: string) => Promise<void>;
  cloudNotifierMode: string;
}) {
  const [statusFilter, setStatusFilter] = useState('all');
  const [email, setEmail] = useState('');
  const [name, setName] = useState('');
  const [corridorId, setCorridorId] = useState(corridors[0]?.corridor.corridor_id || '');
  const [minCategory, setMinCategory] = useState<RiskCategory>('high');
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const visibleAlerts =
    statusFilter === 'all' ? alerts : alerts.filter((a) => a.status === statusFilter);

  const handleSubscribe = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setFeedback(null);
    try {
      await onCreateSubscription({
        user_email: email,
        user_name: name || 'Commuter',
        corridor_id: corridorId || corridors[0]?.corridor.corridor_id || '',
        min_category: minCategory,
        channel: 'email_and_inapp',
      });
      setEmail('');
      setName('');
      setFeedback(
        cloudNotifierMode === 'aws_sns'
          ? 'Subscription registered for AWS SNS dispatch.'
          : 'Subscription saved locally (configure AWS SNS_ALERT_TOPIC_ARN for live email delivery).'
      );
    } catch (err) {
      setFeedback(err instanceof Error ? err.message : 'Subscription failed');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-medium tracking-tight text-slate-100">
            Alerts &amp; corridor subscriptions
          </h1>
          <p className="mt-1 text-xs text-slate-400">
            Cooldown-protected threshold notifications. Active delivery mode:{' '}
            <span className="font-mono text-slate-300">{cloudNotifierMode}</span>
          </p>
        </div>

        <div className="flex items-center gap-1.5">
          {['all', 'active', 'acknowledged'].map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`h-8 rounded-lg border px-3 text-xs capitalize transition-colors ${
                statusFilter === st
                  ? 'border-accent/40 bg-raised text-slate-100'
                  : 'border-hairline bg-surface text-slate-400 hover:text-slate-200'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* Alert history */}
        <div className="xl:col-span-2 space-y-3">
          {visibleAlerts.length === 0 ? (
            <div className="rounded-xl border border-hairline bg-surface p-8 text-center text-xs text-slate-400">
              No alerts match the selected filter.
            </div>
          ) : (
            visibleAlerts.map((a) => (
              <div key={a.alert_id} className="rounded-xl border border-hairline bg-surface p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-medium text-slate-100">{a.corridor_name}</span>
                      <RiskBadge category={a.risk_category} score={a.risk_score} />
                      <SourceBadge source={a.source} />
                    </div>
                    <p className="mt-1 font-mono text-[11px] text-slate-400">
                      {a.region} · {new Date(a.created_at).toLocaleString('en-IN')} · Vis:{' '}
                      {a.visibility_m != null ? `${a.visibility_m.toFixed(0)} m` : 'Unavailable'}
                    </p>
                  </div>
                  <span
                    className={`rounded-md border px-2 py-0.5 text-[11px] capitalize ${
                      a.status === 'acknowledged'
                        ? 'border-emerald-500/25 bg-emerald-500/10 text-emerald-300'
                        : 'border-orange-500/25 bg-orange-500/10 text-orange-300'
                    }`}
                  >
                    {a.status}
                  </span>
                </div>

                <ul className="mt-3 space-y-1 text-xs text-slate-300">
                  {a.triggering_conditions.map((c, idx) => (
                    <li key={idx} className="font-mono text-[11px] text-slate-300">
                      • {c}
                    </li>
                  ))}
                </ul>
                <p className="mt-2.5 text-xs text-slate-200">{a.precaution}</p>
                {a.acknowledged_by && (
                  <p className="mt-2 border-t border-hairline pt-2 text-[11px] text-emerald-300/90">
                    Acknowledged by {a.acknowledged_by} on{' '}
                    {a.acknowledged_at ? new Date(a.acknowledged_at).toLocaleString('en-IN') : ''}
                    {a.acknowledgement_note ? ` — "${a.acknowledgement_note}"` : ''}
                  </p>
                )}
              </div>
            ))
          )}
        </div>

        {/* Subscription form */}
        <div className="space-y-4">
          <form
            onSubmit={handleSubscribe}
            className="space-y-3 rounded-xl border border-hairline bg-surface p-5"
          >
            <div className="flex items-center gap-2">
              <BellPlus className="h-4 w-4 text-accent" strokeWidth={1.6} />
              <h2 className="text-sm font-medium text-slate-100">Subscribe to corridor</h2>
            </div>

            <div>
              <label className="block text-xs text-slate-400">Name</label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Daily commuter"
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 text-xs text-slate-100 focus:border-accent focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs text-slate-400">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="driver@example.com"
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 text-xs text-slate-100 focus:border-accent focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs text-slate-400">Corridor</label>
              <select
                value={corridorId}
                onChange={(e) => setCorridorId(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 text-xs text-slate-100 focus:border-accent focus:outline-none"
              >
                {corridors.map((c) => (
                  <option key={c.corridor.corridor_id} value={c.corridor.corridor_id}>
                    {c.corridor.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs text-slate-400">Minimum alert level</label>
              <select
                value={minCategory}
                onChange={(e) => setMinCategory(e.target.value as RiskCategory)}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 text-xs text-slate-100 focus:border-accent focus:outline-none"
              >
                <option value="moderate">Moderate &amp; above</option>
                <option value="high">High &amp; critical</option>
                <option value="critical">Critical only</option>
              </select>
            </div>

            <button
              type="submit"
              disabled={saving}
              className="h-9 w-full rounded-lg bg-slate-100 text-xs font-medium text-slate-900 hover:bg-white disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Create alert subscription'}
            </button>

            {feedback && <p className="text-[11px] text-slate-300">{feedback}</p>}
          </form>

          <div className="rounded-xl border border-hairline bg-surface p-5">
            <h3 className="mb-3 text-xs font-medium text-slate-200">
              Active subscriptions ({subscriptions.length})
            </h3>
            {subscriptions.length === 0 ? (
              <p className="text-xs text-slate-400">No corridor subscriptions configured.</p>
            ) : (
              <div className="space-y-2">
                {subscriptions.map((s) => (
                  <div
                    key={s.subscription_id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-hairline bg-panel p-2.5 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-medium text-slate-200">{s.user_email}</p>
                      <p className="truncate font-mono text-[10px] text-slate-400">
                        {s.corridor_id} · ≥ {s.min_category}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onDeleteSubscription(s.subscription_id)}
                      aria-label="Delete subscription"
                      className="rounded p-1 text-slate-400 hover:bg-raised hover:text-red-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
