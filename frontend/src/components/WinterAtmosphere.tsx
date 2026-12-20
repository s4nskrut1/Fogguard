import { useEffect, useRef } from 'react';

interface Flake {
  x: number;
  y: number;
  r: number;
  speedY: number;
  driftX: number;
  phase: number;
  spin: number;
  angle: number;
  opacity: number;
  kind: 'dot' | 'soft' | 'crystal';
}

function drawCrystal(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  radius: number,
  angle: number,
  opacity: number
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.strokeStyle = `rgba(224, 242, 254, ${opacity})`;
  ctx.lineWidth = 0.85;
  ctx.lineCap = 'round';
  for (let i = 0; i < 6; i++) {
    ctx.rotate(Math.PI / 3);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(0, -radius);
    ctx.moveTo(0, -radius * 0.58);
    ctx.lineTo(-radius * 0.24, -radius * 0.78);
    ctx.moveTo(0, -radius * 0.58);
    ctx.lineTo(radius * 0.24, -radius * 0.78);
    ctx.stroke();
  }
  ctx.restore();
}

/**
 * Layered winter snowfall (dust, soft flakes, and delicate 6-point ice crystals)
 * plus double-layer drifting winter fog banks. Non-blocking and respects reduced motion.
 */
export function WinterAtmosphere({ enabled }: { enabled: boolean }) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    if (!enabled) return;
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) return;

    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let rafId = 0;
    let width = (canvas.width = window.innerWidth);
    let height = (canvas.height = window.innerHeight);

    const onResize = () => {
      width = canvas.width = window.innerWidth;
      height = canvas.height = window.innerHeight;
    };
    window.addEventListener('resize', onResize);

    const total = Math.min(130, Math.max(72, Math.floor(width / 12)));
    const flakes: Flake[] = Array.from({ length: total }, (_, idx) => {
      const roll = idx / total;
      const kind: Flake['kind'] = roll > 0.80 ? 'crystal' : roll > 0.45 ? 'soft' : 'dot';
      return {
        x: Math.random() * width,
        y: Math.random() * height,
        r:
          kind === 'crystal'
            ? 5.0 + Math.random() * 5.2
            : kind === 'soft'
              ? 2.2 + Math.random() * 2.4
              : 0.9 + Math.random() * 1.3,
        speedY:
          kind === 'crystal'
            ? 0.38 + Math.random() * 0.40
            : kind === 'soft'
              ? 0.52 + Math.random() * 0.65
              : 0.30 + Math.random() * 0.48,
        driftX: (Math.random() - 0.5) * 0.44,
        phase: Math.random() * Math.PI * 2,
        spin: (Math.random() - 0.5) * 0.011,
        angle: Math.random() * Math.PI * 2,
        opacity:
          kind === 'crystal'
            ? 0.34 + Math.random() * 0.36
            : kind === 'soft'
              ? 0.30 + Math.random() * 0.36
              : 0.24 + Math.random() * 0.38,
        kind,
      };
    });

    const render = () => {
      ctx.clearRect(0, 0, width, height);
      for (const f of flakes) {
        f.phase += 0.011;
        f.angle += f.spin;
        f.y += f.speedY;
        f.x += f.driftX + Math.sin(f.phase) * 0.28;

        if (f.y > height + 12) {
          f.y = -12;
          f.x = Math.random() * width;
        }
        if (f.x > width + 12) f.x = -12;
        if (f.x < -12) f.x = width + 12;

        if (f.kind === 'crystal') {
          drawCrystal(ctx, f.x, f.y, f.r, f.angle, f.opacity);
        } else if (f.kind === 'soft') {
          const grad = ctx.createRadialGradient(f.x, f.y, 0, f.x, f.y, f.r * 1.8);
          grad.addColorStop(0, `rgba(240, 249, 255, ${f.opacity})`);
          grad.addColorStop(1, 'rgba(186, 230, 253, 0)');
          ctx.beginPath();
          ctx.arc(f.x, f.y, f.r * 1.8, 0, Math.PI * 2);
          ctx.fillStyle = grad;
          ctx.fill();
        } else {
          ctx.beginPath();
          ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(224, 242, 254, ${f.opacity})`;
          ctx.fill();
        }
      }
      rafId = window.requestAnimationFrame(render);
    };

    rafId = window.requestAnimationFrame(render);
    return () => {
      window.cancelAnimationFrame(rafId);
      window.removeEventListener('resize', onResize);
    };
  }, [enabled]);

  if (!enabled) return null;

  return (
    <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
      {/* Subtle frost vignette around top edges */}
      <div
        className="absolute inset-x-0 top-0 h-40"
        style={{
          background:
            'linear-gradient(180deg, rgba(186, 230, 253, 0.08) 0%, transparent 100%)',
        }}
      />

      <canvas ref={canvasRef} className="h-full w-full" />

      {/* Double-layer rolling winter fog banks */}
      <div
        className="winter-mist-band-alt absolute -bottom-24 -left-[18%] h-80 w-[136%]"
        style={{
          background:
            'radial-gradient(ellipse 55% 100% at 22% 100%, rgba(240, 249, 255, 0.20), transparent 72%), radial-gradient(ellipse 50% 100% at 72% 100%, rgba(186, 230, 253, 0.19), transparent 70%)',
        }}
      />
      <div
        className="winter-mist-band absolute -bottom-16 -left-[14%] h-64 w-[128%]"
        style={{
          background:
            'radial-gradient(ellipse 65% 100% at 40% 100%, rgba(255, 255, 255, 0.22), transparent 68%), radial-gradient(ellipse 45% 100% at 88% 100%, rgba(186, 230, 253, 0.20), transparent 68%)',
        }}
      />
    </div>
  );
}
