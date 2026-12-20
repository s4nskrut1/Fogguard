"""Pydantic data models for FogGuard."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class RiskCategory(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class DataSourceType(str, Enum):
    LIVE = "live"
    FORECAST = "forecast"
    HISTORICAL = "historical"
    SIMULATED = "simulated"
    UNAVAILABLE = "unavailable"


class FreshnessStatus(str, Enum):
    FRESH = "fresh"
    STALE = "stale"
    SIMULATED = "simulated"
    UNAVAILABLE = "unavailable"


class UserRole(str, Enum):
    COMMUTER = "commuter"
    AUTHORITY = "authority"


class Corridor(BaseModel):
    corridor_id: str
    name: str
    highway_code: str
    region: str
    start_city: str
    end_city: str
    length_km: float
    center_lat: float
    center_lon: float
    coordinates: list[list[float]]  # [[lat, lon], ...]
    historical_fog_index: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Prototype seasonal fog exposure prior (0-1); illustrative baseline.",
    )
    monitoring_active: bool = True
    is_custom: bool = False
    notes: str = ""


class LocationSearchResult(BaseModel):
    id: int
    name: str
    latitude: float
    longitude: float
    admin1: Optional[str] = None
    country: Optional[str] = None
    country_code: Optional[str] = None
    timezone: Optional[str] = None
    population: Optional[int] = None


class AddLocationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    admin1: Optional[str] = Field(default=None, max_length=100)
    country: Optional[str] = Field(default=None, max_length=100)


class RoutePlanRequest(BaseModel):
    origin_name: str = Field(min_length=1, max_length=120)
    origin_lat: float = Field(ge=-90, le=90)
    origin_lon: float = Field(ge=-180, le=180)
    dest_name: str = Field(min_length=1, max_length=120)
    dest_lat: float = Field(ge=-90, le=90)
    dest_lon: float = Field(ge=-180, le=180)
    waypoints: int = Field(default=5, ge=2, le=7)


class RouteWaypointAssessment(BaseModel):
    index: int
    label: str
    latitude: float
    longitude: float
    progress_pct: float
    distance_from_origin_km: float
    assessment: RiskAssessment


class RouteSegment(BaseModel):
    index: int
    coordinates: list[list[float]]  # [[lat, lon], ...]
    risk_score: float
    risk_category: RiskCategory
    source: DataSourceType
    min_visibility_m: Optional[float] = None
    label: str


class RouteDepartureHour(BaseModel):
    timestamp: str
    max_risk_score: float
    avg_risk_score: float
    risk_category: RiskCategory
    min_visibility_m: Optional[float] = None


class SafestWindow(BaseModel):
    start_timestamp: str
    end_timestamp: str
    peak_risk_score: float
    min_visibility_m: Optional[float] = None
    risk_category: RiskCategory
    summary: str


class RouteBriefingResponse(BaseModel):
    origin_name: str
    dest_name: str
    distance_km: float
    duration_min: Optional[float] = None
    geometry_source: str  # "osrm_driving_route" or "straight_line_fallback"
    weather_source: DataSourceType
    generated_at: str
    overall_risk_score: float
    overall_risk_category: RiskCategory
    min_visibility_m: Optional[float] = None
    worst_stretch_label: str
    waypoints: list[RouteWaypointAssessment]
    segments: list[RouteSegment]
    departure_hours: list[RouteDepartureHour]
    safest_window: Optional[SafestWindow] = None
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Advisory prototype briefing based on Open-Meteo model forecasts and OSRM routing — "
        "not official road-closure or accident-probability guidance."
    )


class WeatherObservation(BaseModel):
    corridor_id: str
    observed_at: str  # ISO-8601 UTC
    fetched_at: str  # ISO-8601 UTC
    source: DataSourceType
    provider: str
    observation_kind: str = Field(
        description="model_current, hourly_forecast, simulated_scenario, or unavailable"
    )
    visibility_m: Optional[float] = None
    temperature_c: Optional[float] = None
    dew_point_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    weather_code: Optional[int] = None
    weather_label: Optional[str] = None
    is_day: Optional[bool] = None
    missing_fields: list[str] = Field(default_factory=list)
    freshness: FreshnessStatus = FreshnessStatus.UNAVAILABLE
    age_minutes: Optional[float] = None
    warning: Optional[str] = None
    raw_ref: Optional[str] = None  # S3 / local archive key


class FactorContribution(BaseModel):
    factor: str
    label: str
    raw_value: str
    points: float
    max_points: float
    explanation: str


class RiskAssessment(BaseModel):
    assessment_id: str
    corridor_id: str
    assessed_at: str
    source: DataSourceType
    score: float = Field(ge=0.0, le=100.0)
    category: RiskCategory
    factors: list[FactorContribution]
    precautions: list[str]
    confidence_pct: float = Field(ge=0.0, le=100.0)
    data_quality: str  # high, medium, low, degraded
    missing_inputs: list[str] = Field(default_factory=list)
    observation: WeatherObservation
    thresholds_snapshot: dict[str, Any]
    disclaimer: str = (
        "Advisory prototype index (0-100), not a validated accident probability "
        "or official traffic-authority warning."
    )


class ForecastPoint(BaseModel):
    timestamp: str
    data_type: DataSourceType  # historical or forecast
    visibility_m: Optional[float] = None
    temperature_c: Optional[float] = None
    dew_point_c: Optional[float] = None
    relative_humidity_pct: Optional[float] = None
    precipitation_mm: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    weather_code: Optional[int] = None
    weather_label: Optional[str] = None
    risk_score: Optional[float] = None
    risk_category: Optional[RiskCategory] = None


class DailyForecastSummary(BaseModel):
    date: str
    data_type: DataSourceType
    min_visibility_m: Optional[float] = None
    avg_visibility_m: Optional[float] = None
    max_visibility_m: Optional[float] = None
    peak_risk_score: Optional[float] = None
    peak_risk_category: Optional[RiskCategory] = None
    dominant_weather: Optional[str] = None
    hours_below_500m: int = 0
    derived_note: str = "Aggregated from Open-Meteo hourly visibility forecasts."


class CorridorForecast(BaseModel):
    corridor_id: str
    corridor_name: str
    region: str
    source: DataSourceType
    provider: str
    generated_at: str
    trend: str  # improving, deteriorating, stable, unavailable
    trend_detail: str
    hourly: list[ForecastPoint]
    daily: list[DailyForecastSummary]
    warning: Optional[str] = None


class AlertRecord(BaseModel):
    alert_id: str
    corridor_id: str
    corridor_name: str
    region: str
    created_at: str
    risk_score: float
    risk_category: RiskCategory
    previous_category: Optional[RiskCategory] = None
    visibility_m: Optional[float] = None
    source: DataSourceType
    triggering_conditions: list[str]
    precaution: str
    status: str = "active"  # active, acknowledged, resolved
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[str] = None
    acknowledgement_note: Optional[str] = None
    notification_channels: list[str] = Field(default_factory=list)


class Subscription(BaseModel):
    subscription_id: str
    user_email: str
    user_name: str
    corridor_id: str
    min_category: RiskCategory = RiskCategory.HIGH
    channel: str = "email_and_inapp"
    active: bool = True
    created_at: str
    delivery_mode: str = "local_mock"


class SubscriptionCreateRequest(BaseModel):
    user_email: str = Field(min_length=5, max_length=120)
    user_name: str = Field(default="Commuter", max_length=80)
    corridor_id: str
    min_category: RiskCategory = RiskCategory.HIGH
    channel: str = "email_and_inapp"


class AcknowledgeAlertRequest(BaseModel):
    note: str = Field(default="", max_length=300)


class SimulateScenarioRequest(BaseModel):
    corridor_id: str
    preset: str = Field(
        default="dense_fog",
        description="clear, mist, dense_fog, extreme_fog, freezing_rain, reset_live",
    )
    visibility_m: Optional[float] = Field(default=None, ge=0, le=50000)
    relative_humidity_pct: Optional[float] = Field(default=None, ge=0, le=100)
    temperature_c: Optional[float] = Field(default=None, ge=-40, le=60)
    dew_point_c: Optional[float] = Field(default=None, ge=-40, le=60)
    precipitation_mm: Optional[float] = Field(default=None, ge=0, le=200)
    wind_speed_kmh: Optional[float] = Field(default=None, ge=0, le=180)
    weather_code: Optional[int] = None


class ThresholdUpdateRequest(BaseModel):
    visibility_low_m: Optional[float] = Field(default=None, gt=0, le=20000)
    visibility_moderate_m: Optional[float] = Field(default=None, gt=0, le=20000)
    visibility_high_m: Optional[float] = Field(default=None, gt=0, le=20000)
    alert_trigger_score: Optional[float] = Field(default=None, ge=10, le=100)
    alert_cooldown_minutes: Optional[int] = Field(default=None, ge=0, le=1440)


class AuditLogEntry(BaseModel):
    log_id: str
    timestamp: str
    actor: str
    role: str
    action: str
    resource: str
    details: dict[str, Any] = Field(default_factory=dict)


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthUser(BaseModel):
    email: str
    name: str
    role: UserRole


class AuthResponse(BaseModel):
    token: str
    user: AuthUser
    expires_at: str


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
