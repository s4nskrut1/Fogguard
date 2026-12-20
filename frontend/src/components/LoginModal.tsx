import { useState, type FormEvent } from 'react';
import { ShieldCheck, X } from 'lucide-react';
import type { AuthUser } from '../types/fogguard';

export function LoginModal({
  open,
  onClose,
  onLogin,
}: {
  open: boolean;
  onClose: () => void;
  onLogin: (email: string, password: string) => Promise<AuthUser>;
}) {
  const [email, setEmail] = useState('authority@fogguard.demo');
  const [password, setPassword] = useState('Authority@2026');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (!open) return null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onLogin(email, password);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-hairline bg-surface p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="h-5 w-5 text-accent" strokeWidth={1.6} />
            <div>
              <h2 className="text-base font-medium text-slate-100">Sign in to FogGuard</h2>
              <p className="text-xs text-slate-400">
                Use a demo role to access commuter or authority actions
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close sign in dialog"
            className="rounded-lg p-1 text-slate-400 transition-colors hover:bg-raised hover:text-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2">
          <button
            type="button"
            onClick={() => {
              setEmail('authority@fogguard.demo');
              setPassword('Authority@2026');
            }}
            className="rounded-lg border border-hairline bg-panel px-3 py-2 text-left text-xs transition-colors hover:border-accent/40"
          >
            <p className="font-medium text-slate-200">Authority demo</p>
            <p className="mt-0.5 font-mono text-[10px] text-slate-400">Acknowledge &amp; config</p>
          </button>
          <button
            type="button"
            onClick={() => {
              setEmail('commuter@fogguard.demo');
              setPassword('Commuter@2026');
            }}
            className="rounded-lg border border-hairline bg-panel px-3 py-2 text-left text-xs transition-colors hover:border-accent/40"
          >
            <p className="font-medium text-slate-200">Commuter demo</p>
            <p className="mt-0.5 font-mono text-[10px] text-slate-400">Monitor &amp; subscribe</p>
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <div>
            <label className="block text-xs text-slate-400">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 text-sm text-slate-100 focus:border-accent focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="mt-1 h-9 w-full rounded-lg border border-hairline bg-panel px-3 text-sm text-slate-100 focus:border-accent focus:outline-none"
            />
          </div>
          {error && (
            <p className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
              {error}
            </p>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="h-9 rounded-lg border border-hairline bg-panel px-4 text-xs font-medium text-slate-300 hover:bg-raised"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="h-9 rounded-lg bg-slate-100 px-4 text-xs font-medium text-slate-900 hover:bg-white disabled:opacity-50"
            >
              {submitting ? 'Signing in...' : 'Sign in'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
