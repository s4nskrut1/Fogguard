import type {
  AlertRecord,
  AuditLogEntry,
  AuthUser,
  Corridor,
  CorridorForecast,
  DashboardSummary,
  ForecastListItem,
  LocationSearchResult,
  RiskAssessment,
  RiskCategory,
  RouteBriefingResponse,
  Subscription,
  TelemetrySnapshot,
  ThresholdConfig,
} from '../types/fogguard';

const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const TOKEN_KEY = 'fogguard_auth_token';

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && body.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // keep default message
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; cloud_mode: Record<string, string>; archive_keys_recent: string[]; last_sync_at: string | null; last_sync_status: string }>('/api/health'),

  telemetry: () => request<TelemetrySnapshot>('/api/telemetry'),

  login: (email: string, password: string) =>
    request<{ token: string; user: AuthUser; expires_at: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<AuthUser>('/api/auth/me'),

  dashboard: () => request<DashboardSummary>('/api/dashboard'),

  searchLocations: (q: string) =>
    request<{ query: string; provider: string; results: LocationSearchResult[] }>(
      `/api/locations/search?q=${encodeURIComponent(q)}&count=6`
    ),

  addLocation: (payload: {
    name: string;
    latitude: number;
    longitude: number;
    admin1?: string | null;
    country?: string | null;
  }) =>
    request<{
      corridor: Corridor;
      assessment: RiskAssessment | null;
      live_error: string | null;
      alert_id: string | null;
      already_existed: boolean;
    }>('/api/locations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteLocation: (corridorId: string) =>
    request<{ deleted: boolean; corridor_id: string }>(
      `/api/locations/${encodeURIComponent(corridorId)}`,
      { method: 'DELETE' }
    ),

  planRoute: (payload: {
    origin_name: string;
    origin_lat: number;
    origin_lon: number;
    dest_name: string;
    dest_lat: number;
    dest_lon: number;
    waypoints?: number;
  }) =>
    request<RouteBriefingResponse>('/api/routes/plan', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  syncWeather: () =>
    request<{
      synced_at: string;
      status: string;
      corridors_processed: number;
      errors: string[];
      alerts_triggered: number;
    }>('/api/weather/sync', { method: 'POST' }),

  loadDemoBaseline: () =>
    request<{ status: string; synced_at: string }>('/api/demo/load-baseline', { method: 'POST' }),

  simulate: (payload: {
    corridor_id: string;
    preset: string;
    visibility_m?: number;
    relative_humidity_pct?: number;
  }) =>
    request<{
      mode: string;
      preset?: string;
      corridor_id: string;
      assessment: unknown;
      alert: AlertRecord | null;
      alert_reason: string;
    }>('/api/demo/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  forecasts: () => request<{ forecasts: ForecastListItem[] }>('/api/forecasts'),

  forecastDetail: (corridorId: string) =>
    request<CorridorForecast>(`/api/forecasts/${encodeURIComponent(corridorId)}`),

  alerts: (params?: { status?: string; corridor_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set('status', params.status);
    if (params?.corridor_id) qs.set('corridor_id', params.corridor_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{ count: number; alerts: AlertRecord[] }>(`/api/alerts${suffix}`);
  },

  acknowledgeAlert: (alertId: string, note: string) =>
    request<AlertRecord>(`/api/alerts/${encodeURIComponent(alertId)}/acknowledge`, {
      method: 'POST',
      body: JSON.stringify({ note }),
    }),

  subscriptions: () => request<{ count: number; subscriptions: Subscription[] }>('/api/subscriptions'),

  createSubscription: (payload: {
    user_email: string;
    user_name: string;
    corridor_id: string;
    min_category: RiskCategory;
    channel: string;
  }) =>
    request<Subscription>('/api/subscriptions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteSubscription: (id: string) =>
    request<{ deleted: boolean }>(`/api/subscriptions/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    }),

  thresholds: () => request<{ thresholds: ThresholdConfig; note: string }>('/api/settings/thresholds'),

  updateThresholds: (payload: Partial<ThresholdConfig>) =>
    request<{ thresholds: ThresholdConfig }>('/api/settings/thresholds', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  auditLogs: () => request<{ logs: AuditLogEntry[] }>('/api/audit-logs'),
};
