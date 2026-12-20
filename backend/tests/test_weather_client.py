"""Tests for Open-Meteo parsing, missing fields, and failure/stale fallback."""

from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.corridors import DEFAULT_CORRIDORS
from app.models import DataSourceType, FreshnessStatus
from app.services.monitor import FogGuardMonitorService
from app.storage.local_adapter import (
    LocalMetricsPublisher,
    LocalNotifier,
    LocalObjectStore,
    LocalRepository,
)
from app.weather import WeatherProvider, WeatherProviderError
from app.weather.open_meteo import OpenMeteoClient


def test_open_meteo_parses_verified_fields_and_missing_values():
    now_str = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat().replace("+00:00", "")
    sample_payload = {
        "current": {
            "time": now_str,
            "temperature_2m": 7.5,
            "relative_humidity_2m": 96,
            "dew_point_2m": 7.0,
            "precipitation": 0.0,
            "weather_code": 45,
            "wind_speed_10m": 3.2,
            "visibility": None,  # simulate missing visibility field
            "is_day": 0,
        },
        "hourly": {
            "time": [now_str, "2099-01-01T01:00"],
            "temperature_2m": [7.5, 8.0],
            "relative_humidity_2m": [96, 90],
            "dew_point_2m": [7.0, 6.8],
            "precipitation": [0.0, 0.0],
            "weather_code": [45, 3],
            "wind_speed_10m": [3.2, 4.0],
            "visibility": [300, 1200],
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert "visibility" in request.url.params["current"]
        assert "visibility" in request.url.params["hourly"]
        return httpx.Response(200, json=sample_payload)

    settings = Settings(open_meteo_retries=0)
    http_client = httpx.Client(transport=httpx.MockTransport(handler))
    client = OpenMeteoClient(settings, http_client=http_client)
    obs, hourly, raw = client.fetch_bundle("test-corridor", 28.0, 77.5)

    assert obs.source == DataSourceType.LIVE
    assert obs.visibility_m is None
    assert "visibility_m" in obs.missing_fields
    assert obs.weather_label == "Fog"
    assert obs.warning is not None
    assert len(hourly) == 2
    assert hourly[0]["data_type"] == "historical"
    assert hourly[1]["data_type"] == "forecast"
    assert raw["current"]["weather_code"] == 45


def test_open_meteo_failure_marks_cached_observation_stale(tmp_path: Path):
    class GoodThenFailProvider(WeatherProvider):
        def __init__(self):
            self.should_fail = False

        def fetch_bundle(self, corridor_id, lat, lon, forecast_days=7, past_days=2):
            if self.should_fail:
                raise WeatherProviderError("Simulated network outage")
            from app.models import WeatherObservation, utc_now_iso

            now = utc_now_iso()
            obs = WeatherObservation(
                corridor_id=corridor_id,
                observed_at=now,
                fetched_at=now,
                source=DataSourceType.LIVE,
                provider="Open-Meteo",
                observation_kind="model_current",
                visibility_m=1500.0,
                temperature_c=11.0,
                dew_point_c=9.0,
                relative_humidity_pct=82.0,
                precipitation_mm=0.0,
                wind_speed_kmh=5.0,
                weather_code=3,
                weather_label="Overcast",
                freshness=FreshnessStatus.FRESH,
                age_minutes=0.0,
            )
            return obs, [], {"ok": True}

    settings = Settings(local_data_dir=tmp_path)
    provider = GoodThenFailProvider()
    svc = FogGuardMonitorService(
        settings=settings,
        repo=LocalRepository(tmp_path),
        object_store=LocalObjectStore(tmp_path),
        notifier=LocalNotifier(tmp_path),
        metrics=LocalMetricsPublisher(),
        weather_provider=provider,
    )
    corridor = DEFAULT_CORRIDORS[0]
    svc.repo.seed_corridors([corridor])

    svc.ingest_corridor_live(corridor)
    assert svc.repo.get_latest_observation(corridor.corridor_id).freshness == FreshnessStatus.FRESH

    provider.should_fail = True
    with pytest.raises(WeatherProviderError):
        svc.ingest_corridor_live(corridor)

    latest = svc.repo.get_latest_observation(corridor.corridor_id)
    assert latest is not None
    assert latest.freshness == FreshnessStatus.STALE
    assert "failed" in (latest.warning or "").lower()
