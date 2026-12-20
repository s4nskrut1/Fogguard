import { useEffect, useRef, useState } from 'react';

/**
 * Smoothly tweens integer/numeric KPI displays without flickering.
 * Falls back immediately to the target string when `prefers-reduced-motion` is enabled
 * or when the value is non-numeric (e.g. "4.2 km", "320 m", "—").
 */
export function AnimatedValue({ value, durationMs = 520 }: { value: string; durationMs?: number }) {
  const match = value.trim().match(/^(-?\d+(?:\.\d+)?)(.*)$/);
  const numericTarget = match ? parseFloat(match[1]) : null;
  const suffix = match ? match[2] : '';
  const decimals = match && match[1].includes('.') ? match[1].split('.')[1].length : 0;

  const [display, setDisplay] = useState(value);
  const prevRef = useRef<number>(0);

  useEffect(() => {
    if (numericTarget === null || Number.isNaN(numericTarget)) {
      setDisplay(value);
      return;
    }

    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) {
      prevRef.current = numericTarget;
      setDisplay(value);
      return;
    }

    const startVal = prevRef.current;
    const delta = numericTarget - startVal;
    if (Math.abs(delta) < 0.0001) {
      setDisplay(value);
      return;
    }

    let raf = 0;
    const startTime = performance.now();

    const tick = (now: number) => {
      const t = Math.min(1, (now - startTime) / durationMs);
      const eased = 1 - Math.pow(1 - t, 3); // easeOutCubic
      const current = startVal + delta * eased;
      setDisplay(`${current.toFixed(decimals)}${suffix}`);
      if (t < 1) {
        raf = requestAnimationFrame(tick);
      } else {
        prevRef.current = numericTarget;
        setDisplay(value);
      }
    };

    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value, numericTarget, suffix, decimals, durationMs]);

  return <>{display}</>;
}
