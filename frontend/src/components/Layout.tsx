import { useState, type ReactNode } from 'react';
import {
  Bell,
  CloudFog,
  LayoutDashboard,
  LogIn,
  LogOut,
  Map,
  Menu,
  Navigation,
  PanelLeftClose,
  PanelLeftOpen,
  RefreshCw,
  Settings,
  ShieldAlert,
  Snowflake,
  TrendingUp,
  X,
} from 'lucide-react';
import type { AuthUser, LocationSearchResult } from '../types/fogguard';
import { LocationSearch } from './LocationSearch';
import { WinterAtmosphere } from './WinterAtmosphere';

export type NavSection =
  | 'overview'
  | 'map'
  | 'route'
  | 'weather'
  | 'forecast'
  | 'alerts'
  | 'authority'
  | 'settings';

const NAV_ITEMS: { id: NavSection; label: string; icon: typeof LayoutDashboard }[] = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'map', label: 'Live risk map', icon: Map },
  { id: 'route', label: 'Route planner', icon: Navigation },
  { id: 'weather', label: 'Weather monitoring', icon: CloudFog },
  { id: 'forecast', label: 'Forecast & trends', icon: TrendingUp },
  { id: 'alerts', label: 'Alerts', icon: Bell },
  { id: 'authority', label: 'Authority panel', icon: ShieldAlert },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function Layout({
  activeSection,
  onNavigate,
  regions,
  selectedRegion,
  onSelectRegion,
  lastSyncAt,
  lastSyncStatus,
  activeAlertsCount,
  cloudStorageMode,
  syncing,
  onSync,
  user,
  onOpenLogin,
  onLogout,
  onSelectSearchLocation,
  addingLocation,
  children,
}: {
  activeSection: NavSection;
  onNavigate: (section: NavSection) => void;
  regions: string[];
  selectedRegion: string;
  onSelectRegion: (region: string) => void;
  lastSyncAt: string | null;
  lastSyncStatus: string;
  activeAlertsCount: number;
  cloudStorageMode: string;
  syncing: boolean;
  onSync: () => void;
  user: AuthUser | null;
  onOpenLogin: () => void;
  onLogout: () => void;
  onSelectSearchLocation: (loc: LocationSearchResult) => Promise<void>;
  addingLocation: boolean;
  children: ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [frostFx, setFrostFx] = useState(true);

  const toggleSidebar = () => {
    setSidebarOpen((prev) => !prev);
    // Let Leaflet maps and Recharts resize cleanly once layout updates
    window.setTimeout(() => window.dispatchEvent(new Event('resize')), 240);
  };

  const syncLabel = lastSyncAt
    ? `${new Date(lastSyncAt).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit', hour12: false })} (${lastSyncStatus})`
    : 'Not synced';

  const navContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <div className="flex items-center gap-2.5 px-2 pb-6 pt-1">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-frost/20 bg-surface/90 text-accent shadow-[inset_0_1px_0_rgba(224,242,254,0.12)]">
            <Snowflake className="h-4 w-4" strokeWidth={1.6} />
          </div>
          <div>
            <p className="text-sm font-semibold leading-tight text-slate-50">FogGuard</p>
            <p className="text-[11px] leading-tight text-sky-200/60">Winter visibility ops</p>
          </div>
        </div>

        <nav className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onNavigate(item.id);
                  setMobileOpen(false);
                }}
                className={`flex h-9 w-full items-center gap-2.5 rounded-lg px-2.5 text-sm transition-colors ${
                  active
                    ? 'border border-frost/25 bg-gradient-to-r from-sky-300/20 to-sky-300/5 text-white shadow-[inset_0_1px_0_rgba(240,249,255,0.16)]'
                    : 'border border-transparent text-sky-100/65 hover:bg-sky-200/10 hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" strokeWidth={1.5} />
                <span className="truncate">{item.label}</span>
                {item.id === 'alerts' && activeAlertsCount > 0 && (
                  <span className="ml-auto font-mono text-[11px] tabular-nums text-orange-300">
                    {activeAlertsCount}
                  </span>
                )}
              </button>
            );
          })}
        </nav>
      </div>

      <div className="space-y-2 border-t border-hairline pt-4">
        <button
          type="button"
          onClick={() => setFrostFx((v) => !v)}
          className="flex h-8 w-full items-center justify-between rounded-lg border border-hairline bg-surface/80 px-3 text-[11px] text-slate-300 transition-colors hover:bg-raised"
        >
          <span className="inline-flex items-center gap-2">
            <Snowflake className={`h-3.5 w-3.5 ${frostFx ? 'text-accent' : 'text-slate-500'}`} strokeWidth={1.6} />
            Frost atmosphere
          </span>
          <span className="font-mono text-[10px] text-slate-400">{frostFx ? 'ON' : 'OFF'}</span>
        </button>

        {user ? (
          <div className="flex items-center justify-between gap-2 rounded-lg border border-hairline bg-surface px-3 py-2">
            <div className="min-w-0">
              <p className="truncate text-xs font-medium text-slate-200">{user.name}</p>
              <p className="font-mono text-[10px] text-slate-400">{user.role}</p>
            </div>
            <button
              type="button"
              onClick={onLogout}
              aria-label="Sign out"
              className="rounded p-1 text-slate-400 transition-colors hover:bg-raised hover:text-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={onOpenLogin}
            className="flex h-9 w-full items-center justify-center gap-2 rounded-lg border border-hairline bg-surface text-xs font-medium text-slate-200 transition-colors hover:bg-raised"
          >
            <LogIn className="h-3.5 w-3.5" strokeWidth={1.6} />
            Sign in
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className="relative flex min-h-screen bg-transparent text-slate-100">
      <WinterAtmosphere enabled={frostFx} />

      {/* Desktop collapsible sidebar */}
      <aside
        className={`sticky top-0 z-10 hidden h-screen shrink-0 overflow-hidden border-r border-hairline bg-panel/80 backdrop-blur-md transition-[width,border-color] duration-200 ease-out lg:block ${
          sidebarOpen ? 'w-60' : 'w-0 border-r-transparent'
        }`}
      >
        <div className="h-full w-60">{navContent}</div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-[900] flex lg:hidden">
          <div className="w-64 border-r border-hairline bg-panel/95 backdrop-blur-md">{navContent}</div>
          <button
            type="button"
            aria-label="Close navigation menu"
            className="flex-1 bg-black/60"
            onClick={() => setMobileOpen(false)}
          >
            <X className="sr-only" />
          </button>
        </div>
      )}

      {/* Main area */}
      <div className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-[500] flex h-14 items-center justify-between gap-3 border-b border-hairline bg-panel/75 px-4 backdrop-blur-md lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="rounded-lg border border-hairline p-1.5 text-slate-300 lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={toggleSidebar}
              aria-label={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
              title={sidebarOpen ? 'Hide sidebar' : 'Show sidebar'}
              className="hidden h-8 w-8 items-center justify-center rounded-lg border border-hairline bg-surface text-slate-300 transition-colors hover:bg-raised hover:text-white lg:inline-flex"
            >
              {sidebarOpen ? (
                <PanelLeftClose className="h-4 w-4" strokeWidth={1.6} />
              ) : (
                <PanelLeftOpen className="h-4 w-4" strokeWidth={1.6} />
              )}
            </button>
            <select
              value={selectedRegion}
              onChange={(e) => onSelectRegion(e.target.value)}
              aria-label="Filter by region"
              className="hidden h-8 rounded-lg border border-hairline bg-surface px-2.5 text-xs text-slate-200 focus:border-accent focus:outline-none sm:block"
            >
              <option value="all">All monitored regions</option>
              {regions.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <LocationSearch onSelectLocation={onSelectSearchLocation} adding={addingLocation} />
            <span className="hidden font-mono text-[11px] text-slate-400 xl:inline">
              Sync: {syncLabel}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onSync}
              disabled={syncing}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-hairline bg-surface px-3 text-xs font-medium text-slate-200 transition-colors hover:bg-raised disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`}
                strokeWidth={1.6}
              />
              <span className="hidden sm:inline">
                {syncing ? 'Syncing...' : 'Sync live weather'}
              </span>
            </button>

            <button
              type="button"
              onClick={() => onNavigate('alerts')}
              aria-label="View alerts"
              className="relative inline-flex h-8 w-8 items-center justify-center rounded-lg border border-hairline bg-surface text-slate-300 transition-colors hover:bg-raised hover:text-slate-100"
            >
              <Bell className="h-3.5 w-3.5" strokeWidth={1.6} />
              {activeAlertsCount > 0 && (
                <span className="live-breath absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-orange-400" />
              )}
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1520px] flex-1 p-4 lg:p-6">{children}</main>

        <footer className="mt-auto border-t border-hairline bg-panel/60 px-4 py-4 text-[11px] text-sky-100/55 backdrop-blur-md lg:px-6">
          <div className="mx-auto flex max-w-[1520px] flex-wrap items-center justify-between gap-2">
            <span>
              <strong className="font-medium text-sky-100/80">FogGuard</strong> · See the risk before the road disappears
            </span>
            <span className="font-mono text-[10px] text-slate-400">
              Open-Meteo · OSRM · OpenStreetMap · AWS Lambda Powertools
            </span>
            <span className="text-slate-400">
              Advisory prototype — follow official traffic-authority guidance
            </span>
          </div>
        </footer>
      </div>
    </div>
  );
}
