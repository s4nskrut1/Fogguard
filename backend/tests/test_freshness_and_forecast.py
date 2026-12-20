"""Tests for data freshness validation and forecast trend/daily aggregation."""

from datetime import datetime, timedelta, timezone

from app.config import RiskThresholds
from app.corridors import DEFAULT_CORRIDORS
from app.forecast.analyzer import build_corridor_forecast
from app.models import DataSourceType, FreshnessStatus
from app.weather import evaluate_freshness


def test_freshness_validation():
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    fresh, age_f, warn_f = evaluate_freshness("2026-12-20T11:40:00Z", 45, now_utc=now)
    assert fresh == FreshnessStatus.FRESH
    assert age_f == 20.0
    assert warn_f is None

    stale, age_s, warn_s = evaluate_freshness("2026-12-20T10:00:00Z", 45, now_utc=now)
    assert stale == FreshnessStatus.STALE
    assert age_s == 120.0
    assert warn_s is not None

    unavail, age_u, _ = evaluate_freshness("", 45, now_utc=now)
    assert unavail == FreshnessStatus.UNAVAILABLE
    assert age_u is None


def test_forecast_detects_deteriorating_trend_and_daily_aggregates():
    corridor = DEFAULT_CORRIDORS[0]
    thresholds = RiskThresholds()
    base = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)
    hourly = []
    for h in range(36):
        vis = 2400.0 if h < 12 else 300.0
        hourly.append(
            {
                "timestamp": (base + timedelta(hours=h)).isoformat().replace("+00:00", "Z"),
                "data_type": "forecast",
                "visibility_m": vis,
                "temperature_c": 8.0,
                "dew_point_c": 7.5,
                "relative_humidity_pct": 94.0,
                "precipitation_mm": 0.0,
                "wind_speed_kmh": 3.0,
                "weather_code": 45 if vis < 500 else 1,
                "weather_label": "Fog" if vis < 500 else "Mainly clear",
            }
        )

    fc = build_corridor_forecast(corridor, hourly, thresholds, "Open-Meteo", DataSourceType.FORECAST)
    assert fc.trend == "deteriorating"
    assert len(fc.daily) == 2
    assert fc.daily[0].min_visibility_m == 300.0
    assert fc.daily[0].hours_below_500m == 12
