import { useEffect, useState, type FormEvent } from 'react';
import { Cloud, Lock } from 'lucide-react';
import type { AuthUser, DashboardSummary, ThresholdConfig } from '../types/fogguard';

export function SettingsPage({
  user,
  onOpenLogin,
  thresholds,
  thresholdNote,
  onUpdateThresholds,
  cloudMode,
}: {
  user: AuthUser | null;
  onOpenLogin: () => void;
  thresholds: ThresholdConfig | null;
  thresholdNote: string;
  onUpdateThresholds: (payload: Partial<ThresholdConfig>) => Promise<void>;
  cloudMode: DashboardSummary['cloud_mode'];
}) {
  const [lowM, setLowM] = useState(1000);
  const [modM, setModM] = useState(500);
  const [highM, setHighM] = useState(200);
  const [triggerScore, setTriggerScore] = useState(50);
  const [cooldown, setCooldown] = useState(30);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (thresholds) {
      setLowM(thresholds.visibility_low_m);
      setModM(thresholds.visibility_moderate_m);
      setHighM(thresholds.visibility_high_m);
      setTriggerScore(thresholds.alert_trigger_score);
      setCooldown(thresholds.alert_cooldown_minutes);
    }
  }, [thresholds]);

  const isAuthority = user?.role === 'authority';

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg(null);
    try {
      await onUpdateThresholds({
        visibility_low_m: Number(lowM),
        visibility_moderate_m: Number(modM),
        visibility_high_m: Number(highM),
        alert_trigger_score: Number(triggerScore),
        alert_cooldown_minutes: Number(cooldown),
      });
      setMsg('Threshold configuration updated and logged.');
    } catch (err) {
      setMsg(err instanceof Error ? err.message : 'Failed to update settings.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-medium tracking-tight text-slate-100">
          Settings &amp; cloud architecture status
        </h1>
        <p className="mt-1 text-xs text-slate-400">{thresholdNote}</p>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <form onSubmit={handleSave} className="space-y-4 rounded-xl border border-hairline bg-surface p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-medium text-slate-200">Provisional risk &amp; alert thresholds</h2>
            {!isAuthority && (
              <button
                type="button"
                onClick={onOpenLogin}
                className="inline-flex items-center gap-1 text-xs text-accent hover:text-sky-300"
              >
                <Lock className="h-3 w-3" /> Sign in as authority to edit
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="block text-xs text-slate-400">Lower risk above (m)</label>
              <input
                type="number"
                value={lowM}
                disabled={!isAuthority}
                onChange={(e) => setLowM(Number(e.target.value))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 font-mono text-xs text-slate-100 focus:border-accent focus:outline-none disabled:opacity-50"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Moderate band (m)</label>
              <input
                type="number"
                value={modM}
                disabled={!isAuthority}
                onChange={(e) => setModM(Number(e.target.value))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 font-mono text-xs text-slate-100 focus:border-accent focus:outline-none disabled:opacity-50"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Very high below (m)</label>
              <input
                type="number"
                value={highM}
                disabled={!isAuthority}
                onChange={(e) => setHighM(Number(e.target.value))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 font-mono text-xs text-slate-100 focus:border-accent focus:outline-none disabled:opacity-50"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs text-slate-400">Alert trigger score (0–100)</label>
              <input
                type="number"
                value={triggerScore}
                disabled={!isAuthority}
                onChange={(e) => setTriggerScore(Number(e.target.value))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 font-mono text-xs text-slate-100 focus:border-accent focus:outline-none disabled:opacity-50"
              />
            </div>
            <div>
              <label className="block text-xs text-slate-400">Duplicate cooldown (min)</label>
              <input
                type="number"
                value={cooldown}
                disabled={!isAuthority}
                onChange={(e) => setCooldown(Number(e.target.value))}
                className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 font-mono text-xs text-slate-100 focus:border-accent focus:outline-none disabled:opacity-50"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={!isAuthority || saving}
            className="h-9 rounded-lg bg-slate-100 px-4 text-xs font-medium text-slate-900 hover:bg-white disabled:opacity-40"
          >
            {saving ? 'Saving...' : 'Save thresholds'}
          </button>

          {msg && <p className="text-xs text-slate-300">{msg}</p>}
        </form>

        <div className="space-y-4 rounded-xl border border-hairline bg-surface p-5">
          <div className="flex items-center gap-2">
            <Cloud className="h-4 w-4 text-accent" strokeWidth={1.6} />
            <h2 className="text-sm font-medium text-slate-200">Active AWS / adapter configuration</h2>
          </div>

          <div className="grid grid-cols-2 gap-3 text-xs">
            {Object.entries(cloudMode).map(([k, v]) => (
              <div key={k} className="rounded-lg border border-hairline bg-panel p-3">
                <p className="capitalize text-slate-400">{k}</p>
                <p className="mt-1 font-mono text-slate-100">{v}</p>
              </div>
            ))}
          </div>

          <div className="rounded-lg border border-hairline bg-panel p-3 text-xs leading-relaxed text-slate-400">
            <p className="font-medium text-slate-200">Switching to AWS Serverless</p>
            <p className="mt-1">
              Deploy <span className="font-mono text-slate-300">infra/template.yaml</span> with AWS
              SAM. The backend automatically activates DynamoDB, S3 archival, SNS notifications, and
              CloudWatch metrics when <span className="font-mono text-slate-300">STORAGE_BACKEND=aws</span>.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
