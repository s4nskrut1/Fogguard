import type { RiskCategory } from '../types/fogguard';

export const RISK_COLORS: Record<RiskCategory, string> = {
  low: '#22c55e',
  moderate: '#eab308',
  high: '#f97316',
  critical: '#ef4444',
};

const RISK_META: Record<RiskCategory, { label: string; classes: string; dot: string }> = {
  low: {
    label: 'Low risk',
    classes: 'text-emerald-300 bg-emerald-500/10 border-emerald-500/25',
    dot: 'bg-emerald-500',
  },
  moderate: {
    label: 'Moderate risk',
    classes: 'text-yellow-300 bg-yellow-500/10 border-yellow-500/25',
    dot: 'bg-yellow-400',
  },
  high: {
    label: 'High risk',
    classes: 'text-orange-300 bg-orange-500/10 border-orange-500/25',
    dot: 'bg-orange-500',
  },
  critical: {
    label: 'Critical risk',
    classes: 'text-red-300 bg-red-500/10 border-red-500/30',
    dot: 'bg-red-500',
  },
};

export function RiskBadge({ category, score }: { category: RiskCategory; score?: number }) {
  const meta = RISK_META[category] || RISK_META.low;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-xs font-medium ${meta.classes}`}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
      <span>{meta.label}</span>
      {score !== undefined && (
        <span className="font-mono text-[11px] tabular-nums opacity-90">{score.toFixed(0)}</span>
      )}
    </span>
  );
}
