export type RiskCategory = 'low' | 'moderate' | 'high' | 'critical';
export type DataSourceType = 'live' | 'forecast' | 'historical' | 'simulated' | 'unavailable';
export type FreshnessStatus = 'fresh' | 'stale' | 'simulated' | 'unavailable';
export type UserRole = 'commuter' | 'authority';

export interface Corridor {
  corridor_id: string;
  name: string;
  highway_code: string;
  region: string;
  start_city: string;
  end_city: string;
  length_km: number;
  center_lat: number;
  center_lon: number;
  coordinates: [number, number][];
  historical_fog_index: number;
  monitoring_active: boolean;
  is_custom?: boolean;
  notes: string;
}

export interface LocationSearchResult {
  id: number;
  name: string;
  latitude: number;
  longitude: number;
  admin1: string | null;
  country: string | null;
  country_code: string | null;
  timezone: string | null;
  population: number | null;
}

export interface WeatherObservation {
  corridor_id: string;
  observed_at: string;
  fetched_at: string;
  source: DataSourceType;
  provider: string;
  observation_kind: string;
  visibility_m: number | null;
  temperature_c: number | null;
  dew_point_c: number | null;
  relative_humidity_pct: number | null;
  precipitation_mm: number | null;
  wind_speed_kmh: number | null;
  weather_code: number | null;
  weather_label: string | null;
  is_day: boolean | null;
  missing_fields: string[];
  freshness: FreshnessStatus;
  age_minutes: number | null;
  warning: string | null;
  raw_ref: string | null;
}

export interface FactorContribution {
  factor: string;
  label: string;
  raw_value: string;
  points: number;
  max_points: number;
  explanation: string;
}

export interface RiskAssessment {
  assessment_id: string;
  corridor_id: string;
  assessed_at: string;
  source: DataSourceType;
  score: number;
  category: RiskCategory;
  factors: FactorContribution[];
  precautions: string[];
  confidence_pct: number;
  data_quality: string;
  missing_inputs: string[];
  observation: WeatherObservation;
  thresholds_snapshot: Record<string, number>;
  disclaimer: string;
}

export interface CorridorSnapshot {
  corridor: Corridor;
  assessment: RiskAssessment;
  trend: string;
  trend_detail: string;
}

export interface AlertRecord {
  alert_id: string;
  corridor_id: string;
  corridor_name: string;
  region: string;
  created_at: string;
  risk_score: number;
  risk_category: RiskCategory;
  previous_category: RiskCategory | null;
  visibility_m: number | null;
  source: DataSourceType;
  triggering_conditions: string[];
  precaution: string;
  status: 'active' | 'acknowledged' | 'resolved';
  acknowledged_by: string | null;
  acknowledged_at: string | null;
  acknowledgement_note: string | null;
  notification_channels: string[];
}

export interface DashboardSummary {
  total_corridors: number;
  high_risk_corridors: number;
  critical_corridors: number;
  average_visibility_m: number | null;
  active_alerts_count: number;
  total_alerts_count: number;
  risk_distribution: Record<RiskCategory, number>;
  source_breakdown: Record<string, number>;
  last_sync_at: string | null;
  last_sync_status: string;
  last_sync_errors: string[];
  cloud_mode: {
    storage: string;
    archive: string;
    notifier: string;
    metrics: string;
  };
  corridors: CorridorSnapshot[];
  recent_alerts: AlertRecord[];
}

export interface ForecastPoint {
  timestamp: string;
  data_type: DataSourceType;
  visibility_m: number | null;
  temperature_c: number | null;
  dew_point_c: number | null;
  relative_humidity_pct: number | null;
  precipitation_mm: number | null;
  wind_speed_kmh: number | null;
  weather_code: number | null;
  weather_label: string | null;
  risk_score: number | null;
  risk_category: RiskCategory | null;
}

export interface DailyForecastSummary {
  date: string;
  data_type: DataSourceType;
  min_visibility_m: number | null;
  avg_visibility_m: number | null;
  max_visibility_m: number | null;
  peak_risk_score: number | null;
  peak_risk_category: RiskCategory | null;
  dominant_weather: string | null;
  hours_below_500m: number;
  derived_note: string;
}

export interface CorridorForecast {
  corridor_id: string;
  corridor_name: string;
  region: string;
  source: DataSourceType;
  provider: string;
  generated_at: string;
  trend: string;
  trend_detail: string;
  hourly: ForecastPoint[];
  daily: DailyForecastSummary[];
  warning: string | null;
}

export interface ForecastListItem {
  corridor_id: string;
  corridor_name: string;
  region: string;
  source: DataSourceType;
  provider: string;
  trend: string;
  trend_detail: string;
  daily: DailyForecastSummary[];
  warning: string | null;
}

export interface Subscription {
  subscription_id: string;
  user_email: string;
  user_name: string;
  corridor_id: string;
  min_category: RiskCategory;
  channel: string;
  active: boolean;
  created_at: string;
  delivery_mode: string;
}

export interface AuditLogEntry {
  log_id: string;
  timestamp: string;
  actor: string;
  role: string;
  action: string;
  resource: string;
  details: Record<string, unknown>;
}

export interface AuthUser {
  email: string;
  name: string;
  role: UserRole;
}

export interface ThresholdConfig {
  visibility_low_m: number;
  visibility_moderate_m: number;
  visibility_high_m: number;
  score_moderate_min: number;
  score_high_min: number;
  score_critical_min: number;
  weight_visibility: number;
  weight_humidity_dew: number;
  weight_precipitation: number;
  weight_weather_condition: number;
  weight_time_of_day: number;
  weight_historical: number;
  alert_trigger_score: number;
  alert_cooldown_minutes: number;
  stale_after_minutes: number;
}

export interface RouteWaypointAssessment {
  index: number;
  label: string;
  latitude: number;
  longitude: number;
  progress_pct: number;
  distance_from_origin_km: number;
  assessment: RiskAssessment;
}

export interface RouteSegment {
  index: number;
  coordinates: [number, number][];
  risk_score: number;
  risk_category: RiskCategory;
  source: DataSourceType;
  min_visibility_m: number | null;
  label: string;
}

export interface RouteDepartureHour {
  timestamp: string;
  max_risk_score: number;
  avg_risk_score: number;
  risk_category: RiskCategory;
  min_visibility_m: number | null;
}

export interface SafestWindow {
  start_timestamp: string;
  end_timestamp: string;
  peak_risk_score: number;
  min_visibility_m: number | null;
  risk_category: RiskCategory;
  summary: string;
}

export interface TelemetrySnapshot {
  metrics_adapter_mode: string;
  aws_open_source: {
    powertools_service: string;
    metrics_format: string;
    tracing: string;
    packages: Record<string, string>;
  };
  recent_emf_metrics: Record<string, unknown>[];
  recent_structured_logs: Record<string, unknown>[];
  emf_count_buffered: number;
  log_count_buffered: number;
}

export interface RouteBriefingResponse {
  origin_name: string;
  dest_name: string;
  distance_km: number;
  duration_min: number | null;
  geometry_source: string;
  weather_source: DataSourceType;
  generated_at: string;
  overall_risk_score: number;
  overall_risk_category: RiskCategory;
  min_visibility_m: number | null;
  worst_stretch_label: string;
  waypoints: RouteWaypointAssessment[];
  segments: RouteSegment[];
  departure_hours: RouteDepartureHour[];
  safest_window: SafestWindow | null;
  warnings: string[];
  disclaimer: string;
}
