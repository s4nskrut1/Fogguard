import { useCallback, useEffect, useMemo, useState } from 'react';
import { api } from './api/client';
import { useAuth } from './hooks/useAuth';
import { Layout, type NavSection } from './components/Layout';
import { LoginModal } from './components/LoginModal';
import { OverviewPage } from './pages/OverviewPage';
import { LiveRiskMapPage } from './pages/LiveRiskMapPage';
import { RoutePlannerPage } from './pages/RoutePlannerPage';
import { WeatherPage } from './pages/WeatherPage';
import { ForecastPage } from './pages/ForecastPage';
import { AlertsPage } from './pages/AlertsPage';
import { AuthorityPage } from './pages/AuthorityPage';
import { SettingsPage } from './pages/SettingsPage';
import type {
  AlertRecord,
  AuditLogEntry,
  CorridorForecast,
  DashboardSummary,
  ForecastListItem,
  LocationSearchResult,
  RiskCategory,
  Subscription,
  ThresholdConfig,
} from './types/fogguard';

export default function App() {
  const { user, login, logout } = useAuth();
  const [activeSection, setActiveSection] = useState<NavSection>('overview');
  const [selectedRegion, setSelectedRegion] = useState<string>('all');
  const [selectedCorridorId, setSelectedCorridorId] = useState<string>('');
  const [loginOpen, setLoginOpen] = useState(false);

  const [dashboard, setDashboard] = useState<DashboardSummary | null>(null);
  const [forecastList, setForecastList] = useState<ForecastListItem[]>([]);
  const [activeForecast, setActiveForecast] = useState<CorridorForecast | null>(null);
  const [alerts, setAlerts] = useState<AlertRecord[]>([]);
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [thresholds, setThresholds] = useState<ThresholdConfig | null>(null);
  const [thresholdNote, setThresholdNote] = useState('');
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [addingLocation, setAddingLocation] = useState(false);
  const [busy, setBusy] = useState(false);
  const [banner, setBanner] = useState<{ kind: 'info' | 'error'; text: string } | null>(null);

  const refreshAll = useCallback(async () => {
    const [dash, fcList, al, subs, th] = await Promise.all([
      api.dashboard(),
      api.forecasts(),
      api.alerts(),
      api.subscriptions(),
      api.thresholds(),
    ]);
    setDashboard(dash);
    setForecastList(fcList.forecasts);
    setAlerts(al.alerts);
    setSubscriptions(subs.subscriptions);
    setThresholds(th.thresholds);
    setThresholdNote(th.note);

    setSelectedCorridorId((prev) => {
      if (prev && dash.corridors.some((c) => c.corridor.corridor_id === prev)) return prev;
      return dash.corridors[0]?.corridor.corridor_id || '';
    });
  }, []);

  useEffect(() => {
    refreshAll()
      .catch((err) => {
        setBanner({
          kind: 'error',
          text: `Could not reach FogGuard API: ${err instanceof Error ? err.message : 'Unknown error'}. Start the FastAPI backend on port 8000.`,
        });
      })
      .finally(() => setLoading(false));
  }, [refreshAll]);

  useEffect(() => {
    if (!selectedCorridorId) return;
    api
      .forecastDetail(selectedCorridorId)
      .then((fc) => setActiveForecast(fc))
      .catch(() => setActiveForecast(null));
  }, [selectedCorridorId, dashboard?.last_sync_at]);

  useEffect(() => {
    if (user?.role === 'authority') {
      api
        .auditLogs()
        .then((res) => setAuditLogs(res.logs))
        .catch(() => setAuditLogs([]));
    } else {
      setAuditLogs([]);
    }
  }, [user, alerts]);

  const regions = useMemo(() => {
    if (!dashboard) return [];
    return Array.from(new Set(dashboard.corridors.map((c) => c.corridor.region))).sort();
  }, [dashboard]);

  const filteredCorridors = useMemo(() => {
    if (!dashboard) return [];
    if (selectedRegion === 'all') return dashboard.corridors;
    return dashboard.corridors.filter((c) => c.corridor.region === selectedRegion);
  }, [dashboard, selectedRegion]);

  const handleSync = async () => {
    setSyncing(true);
    setBanner(null);
    try {
      const res = await api.syncWeather();
      await refreshAll();
      if (res.status === 'failed') {
        setBanner({
          kind: 'error',
          text: `Live Open-Meteo sync failed for all corridors. Use "Load demo baseline" for offline demonstrations. (${res.errors[0] || ''})`,
        });
      } else if (res.status === 'partial') {
        setBanner({
          kind: 'info',
          text: `Partial sync completed with ${res.errors.length} error(s). ${res.alerts_triggered} alert(s) triggered.`,
        });
      } else {
        setBanner({
          kind: 'info',
          text: `Synced ${res.corridors_processed} corridors from Open-Meteo. ${res.alerts_triggered} alert(s) triggered.`,
        });
      }
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Weather sync failed',
      });
    } finally {
      setSyncing(false);
    }
  };

  const handleSimulate = async (corridorId: string, preset: string) => {
    setBusy(true);
    setBanner(null);
    try {
      const res = await api.simulate({ corridor_id: corridorId, preset });
      await refreshAll();
      const fc = await api.forecastDetail(corridorId).catch(() => null);
      setActiveForecast(fc);
      setBanner({
        kind: 'info',
        text: res.alert
          ? `Simulated "${preset}" on ${corridorId} — Alert ${res.alert.alert_id} triggered (${res.alert.risk_category.toUpperCase()}).`
          : `Simulated "${preset}" on ${corridorId} — ${res.alert_reason}`,
      });
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Simulation failed',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleLoadBaseline = async () => {
    setBusy(true);
    setBanner(null);
    try {
      await api.loadDemoBaseline();
      await refreshAll();
      if (selectedCorridorId) {
        const fc = await api.forecastDetail(selectedCorridorId).catch(() => null);
        setActiveForecast(fc);
      }
      setBanner({
        kind: 'info',
        text: 'Loaded simulated winter baseline across all 6 corridors (explicitly labelled SIMULATED).',
      });
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to load demo baseline',
      });
    } finally {
      setBusy(false);
    }
  };

  const handleAcknowledge = async (alertId: string, note: string) => {
    await api.acknowledgeAlert(alertId, note);
    await refreshAll();
    if (user?.role === 'authority') {
      const res = await api.auditLogs();
      setAuditLogs(res.logs);
    }
    setBanner({ kind: 'info', text: `Alert ${alertId} acknowledged and recorded in audit trail.` });
  };

  const handleCreateSubscription = async (payload: {
    user_email: string;
    user_name: string;
    corridor_id: string;
    min_category: RiskCategory;
    channel: string;
  }) => {
    await api.createSubscription(payload);
    await refreshAll();
  };

  const handleDeleteSubscription = async (id: string) => {
    await api.deleteSubscription(id);
    await refreshAll();
  };

  const handleUpdateThresholds = async (payload: Partial<ThresholdConfig>) => {
    await api.updateThresholds(payload);
    await refreshAll();
  };

  const handleSelectSearchLocation = async (loc: LocationSearchResult) => {
    setAddingLocation(true);
    setBanner(null);
    try {
      const res = await api.addLocation({
        name: loc.name,
        latitude: loc.latitude,
        longitude: loc.longitude,
        admin1: loc.admin1,
        country: loc.country,
      });
      setSelectedRegion('all');
      await refreshAll();
      const cid = res.corridor.corridor_id;
      setSelectedCorridorId(cid);
      setActiveSection('map');
      const fc = await api.forecastDetail(cid).catch(() => null);
      setActiveForecast(fc);
      setBanner({
        kind: res.live_error ? 'error' : 'info',
        text: res.live_error
          ? `Pinned ${loc.name}, but live Open-Meteo fetch failed (${res.live_error}). Showing unavailable state.`
          : `Pinned ${loc.name} (${loc.country || 'Custom'}) with live Open-Meteo visibility & risk assessment.`,
      });
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Could not add location.',
      });
    } finally {
      setAddingLocation(false);
    }
  };

  const handleRemoveLocation = async (corridorId: string) => {
    try {
      await api.deleteLocation(corridorId);
      setSelectedCorridorId('');
      await refreshAll();
      setBanner({ kind: 'info', text: 'Removed custom pinned location.' });
    } catch (err) {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Could not remove location.',
      });
    }
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-sm text-slate-400">
        Loading FogGuard console...
      </div>
    );
  }

  if (!dashboard) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 bg-canvas p-6 text-center">
        <p className="text-base font-medium text-slate-100">FogGuard backend is unreachable</p>
        <p className="max-w-md text-xs text-slate-400">
          {banner?.text || 'Start the FastAPI backend with uvicorn app.main:app --port 8000'}
        </p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="h-9 rounded-lg bg-slate-100 px-4 text-xs font-medium text-slate-900"
        >
          Retry connection
        </button>
      </div>
    );
  }

  return (
    <>
      <Layout
        activeSection={activeSection}
        onNavigate={setActiveSection}
        regions={regions}
        selectedRegion={selectedRegion}
        onSelectRegion={setSelectedRegion}
        lastSyncAt={dashboard.last_sync_at}
        lastSyncStatus={dashboard.last_sync_status}
        activeAlertsCount={dashboard.active_alerts_count}
        cloudStorageMode={dashboard.cloud_mode.storage}
        syncing={syncing}
        onSync={handleSync}
        user={user}
        onOpenLogin={() => setLoginOpen(true)}
        onLogout={logout}
        onSelectSearchLocation={handleSelectSearchLocation}
        addingLocation={addingLocation}
      >
        {banner && (
          <div
            className={`mb-5 flex items-center justify-between gap-3 rounded-lg border px-4 py-2.5 text-xs ${
              banner.kind === 'error'
                ? 'border-red-500/30 bg-red-500/10 text-red-200'
                : 'border-sky-500/25 bg-sky-500/10 text-sky-200'
            }`}
          >
            <span>{banner.text}</span>
            <button
              type="button"
              onClick={() => setBanner(null)}
              className="shrink-0 font-mono text-[11px] opacity-80 hover:opacity-100"
            >
              Dismiss
            </button>
          </div>
        )}

        <div key={activeSection} className="animate-fade-up">
          {activeSection === 'overview' && (
            <OverviewPage
              dashboard={dashboard}
              corridors={filteredCorridors}
              selectedCorridorId={selectedCorridorId}
              onSelectCorridor={setSelectedCorridorId}
              activeForecast={activeForecast}
              onNavigate={setActiveSection}
            />
          )}

          {activeSection === 'map' && (
            <LiveRiskMapPage
              corridors={filteredCorridors}
              selectedCorridorId={selectedCorridorId}
              onSelectCorridor={setSelectedCorridorId}
              onRemoveLocation={handleRemoveLocation}
            />
          )}

          {activeSection === 'route' && <RoutePlannerPage />}

          {activeSection === 'weather' && (
            <WeatherPage corridors={filteredCorridors} onSync={handleSync} syncing={syncing} />
          )}

          {activeSection === 'forecast' && (
            <ForecastPage
              corridors={filteredCorridors}
              forecastList={forecastList}
              selectedCorridorId={selectedCorridorId}
              onSelectCorridor={setSelectedCorridorId}
              activeForecast={activeForecast}
            />
          )}

          {activeSection === 'alerts' && (
            <AlertsPage
              alerts={alerts}
              corridors={dashboard.corridors}
              subscriptions={subscriptions}
              onCreateSubscription={handleCreateSubscription}
              onDeleteSubscription={handleDeleteSubscription}
              cloudNotifierMode={dashboard.cloud_mode.notifier}
            />
          )}

          {activeSection === 'authority' && (
            <AuthorityPage
              user={user}
              onOpenLogin={() => setLoginOpen(true)}
              corridors={filteredCorridors}
              alerts={alerts}
              auditLogs={auditLogs}
              onAcknowledge={handleAcknowledge}
            />
          )}

          {activeSection === 'settings' && (
            <SettingsPage
              user={user}
              onOpenLogin={() => setLoginOpen(true)}
              thresholds={thresholds}
              thresholdNote={thresholdNote}
              onUpdateThresholds={handleUpdateThresholds}
              cloudMode={dashboard.cloud_mode}
            />
          )}
        </div>
      </Layout>

      <LoginModal open={loginOpen} onClose={() => setLoginOpen(false)} onLogin={login} />
    </>
  );
}
