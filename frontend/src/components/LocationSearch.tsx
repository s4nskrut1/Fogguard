import { useEffect, useRef, useState } from 'react';
import { Loader2, MapPin, Plus, Search, X } from 'lucide-react';
import { api } from '../api/client';
import type { LocationSearchResult } from '../types/fogguard';

export function LocationSearch({
  onSelectLocation,
  adding,
}: {
  onSelectLocation: (loc: LocationSearchResult) => Promise<void>;
  adding: boolean;
}) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<LocationSearchResult[]>([]);
  const [open, setOpen] = useState(false);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const boxRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults([]);
      setError(null);
      return;
    }

    const timer = window.setTimeout(async () => {
      setSearching(true);
      setError(null);
      try {
        const res = await api.searchLocations(trimmed);
        setResults(res.results);
        setOpen(true);
      } catch (err) {
        setResults([]);
        setError(err instanceof Error ? err.message : 'Search failed');
        setOpen(true);
      } finally {
        setSearching(false);
      }
    }, 320);

    return () => window.clearTimeout(timer);
  }, [query]);

  const handlePick = async (loc: LocationSearchResult) => {
    setOpen(false);
    setQuery('');
    setResults([]);
    await onSelectLocation(loc);
  };

  return (
    <div ref={boxRef} className="relative w-full max-w-xs">
      <div className="flex h-8 items-center gap-2 rounded-lg border border-hairline bg-surface px-2.5 focus-within:border-accent/60">
        {searching || adding ? (
          <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-accent" />
        ) : (
          <Search className="h-3.5 w-3.5 shrink-0 text-slate-400" strokeWidth={1.6} />
        )}
        <input
          type="text"
          value={query}
          onFocus={() => {
            if (results.length > 0 || error) setOpen(true);
          }}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search any city or place..."
          aria-label="Search any location"
          className="w-full bg-transparent text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none"
        />
        {query && (
          <button
            type="button"
            onClick={() => {
              setQuery('');
              setResults([]);
              setError(null);
            }}
            aria-label="Clear search"
            className="text-slate-400 hover:text-slate-200"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        )}
      </div>

      {open && (query.trim().length >= 2 || results.length > 0) && (
        <div className="absolute left-0 right-0 top-10 z-[1000] overflow-hidden rounded-xl border border-hairline bg-surface shadow-2xl">
          {error ? (
            <p className="px-3 py-2.5 text-xs text-red-300">{error}</p>
          ) : results.length === 0 && !searching ? (
            <p className="px-3 py-2.5 text-xs text-slate-400">No matching locations found</p>
          ) : (
            <ul className="divide-y divide-hairline">
              {results.map((loc) => (
                <li key={`${loc.id}-${loc.latitude}-${loc.longitude}`}>
                  <button
                    type="button"
                    disabled={adding}
                    onClick={() => handlePick(loc)}
                    className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left transition-colors hover:bg-raised disabled:opacity-50"
                  >
                    <div className="flex min-w-0 items-start gap-2">
                      <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-accent" strokeWidth={1.6} />
                      <div className="min-w-0">
                        <p className="truncate text-xs font-medium text-slate-100">{loc.name}</p>
                        <p className="truncate text-[11px] text-slate-400">
                          {[loc.admin1, loc.country].filter(Boolean).join(', ') || 'Coordinates'}
                          <span className="ml-1.5 font-mono text-[10px] text-slate-500">
                            {loc.latitude.toFixed(2)}, {loc.longitude.toFixed(2)}
                          </span>
                        </p>
                      </div>
                    </div>
                    <Plus className="h-3.5 w-3.5 shrink-0 text-slate-400" />
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="border-t border-hairline bg-panel px-3 py-1.5 text-[10px] text-slate-500">
            Powered by Open-Meteo Geocoding (live lookup)
          </div>
        </div>
      )}
    </div>
  );
}
