import type { RiskAssessment } from '../types/fogguard';
import { RiskBadge } from './RiskBadge';
import { SourceBadge } from './SourceBadge';

export function RiskBreakdown({ assessment }: { assessment: RiskAssessment }) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-mono text-2xl font-medium tabular-nums text-slate-100">
            {assessment.score.toFixed(1)}
          </span>
          <span className="text-xs text-slate-400">/ 100 index</span>
        </div>
        <div className="flex items-center gap-2">
          <RiskBadge category={assessment.category} />
          <SourceBadge source={assessment.source} freshness={assessment.observation.freshness} />
        </div>
      </div>

      {assessment.observation.warning && (
        <div className="rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
          {assessment.observation.warning}
        </div>
      )}

      <div className="space-y-2.5">
        <p className="text-xs font-medium text-slate-300">Factor contribution breakdown</p>
        {assessment.factors.map((f) => {
          const pct = f.max_points > 0 ? Math.min(100, (f.points / f.max_points) * 100) : 0;
          return (
            <div key={f.factor} className="space-y-1">
              <div className="flex items-baseline justify-between gap-2 text-xs">
                <span className="text-slate-200">{f.label}</span>
                <span className="font-mono tabular-nums text-slate-300">
                  {f.points.toFixed(1)} / {f.max_points.toFixed(0)} pts
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full transition-[width] duration-300"
                  style={{
                    width: `${pct}%`,
                    backgroundColor:
                      pct >= 75 ? '#ef4444' : pct >= 50 ? '#f97316' : pct >= 25 ? '#eab308' : '#4a9eff',
                  }}
                />
              </div>
              <div className="flex items-center justify-between gap-2 text-[11px] text-slate-400">
                <span>{f.explanation}</span>
                <span className="shrink-0 font-mono text-slate-300">{f.raw_value}</span>
              </div>
            </div>
          );
        })}
      </div>

      <div className="rounded-lg border border-hairline bg-panel/70 p-3">
        <div className="mb-2 flex items-center justify-between text-xs">
          <span className="font-medium text-slate-300">Data confidence &amp; quality</span>
          <span className="font-mono tabular-nums text-slate-200">
            {assessment.confidence_pct.toFixed(0)}% ({assessment.data_quality})
          </span>
        </div>
        {assessment.missing_inputs.length > 0 ? (
          <p className="text-[11px] text-slate-400">
            Missing inputs: {assessment.missing_inputs.join(', ')}
          </p>
        ) : (
          <p className="text-[11px] text-slate-400">All core meteorological inputs present</p>
        )}
      </div>

      <div className="space-y-1.5">
        <p className="text-xs font-medium text-slate-300">Recommended precautions</p>
        <ul className="space-y-1 text-xs text-slate-300">
          {assessment.precautions.map((p, idx) => (
            <li key={idx} className="flex gap-2">
              <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-accent" />
              <span>{p}</span>
            </li>
          ))}
        </ul>
      </div>

      <p className="border-t border-hairline pt-2 text-[11px] leading-relaxed text-slate-400">
        {assessment.disclaimer}
      </p>
    </div>
  );
}
