import { AnimatedValue } from './AnimatedValue';

export function StatCard({
  label,
  value,
  meta,
  accentColor,
  className = '',
}: {
  label: string;
  value: string;
  meta: string;
  accentColor?: string;
  className?: string;
}) {
  return (
    <div
      className={`frost-panel animate-fade-up rounded-xl border border-hairline p-5 transition-[transform,border-color,background-color] duration-200 hover:-translate-y-0.5 hover:border-frost/35 ${className}`}
    >
      <p className="text-xs font-normal text-sky-100/65">{label}</p>
      <p
        className="mt-2 font-mono text-3xl font-medium tabular-nums tracking-tight text-slate-50"
        style={accentColor ? { color: accentColor } : undefined}
      >
        <AnimatedValue value={value} />
      </p>
      <p className="mt-1.5 text-xs text-slate-400">{meta}</p>
    </div>
  );
}
