"""Verified Open-Meteo API client with retries, missing-field handling, and freshness checks.

Verified Open-Meteo parameters used (v1/forecast):
- current: temperature_2m, relative_humidity_2m, dew_point_2m, precipitation,
           weather_code, wind_speed_10m, visibility, is_day
- hourly:  temperature_2m, relative_humidity_2m, dew_point_2m, precipitation,
           weather_code, wind_speed_10m, visibility
- past_days=2, forecast_days=7, timezone=UTC

NOTE: Open-Meteo does NOT offer daily visibility aggregates under &daily=.
Daily min/avg/max visibility summaries are computed explicitly from hourly data.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from app.config import Settings
from app.models import DataSourceType, WeatherObservation
from app.weather import (
    WeatherProvider,
    WeatherProviderError,
    describe_wmo_code,
    evaluate_freshness,
)

logger = logging.getLogger(__name__)

CURRENT_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
    "visibility",
    "is_day",
]

HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "dew_point_2m",
    "precipitation",
    "weather_code",
    "wind_speed_10m",
    "visibility",
]


def _safe_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        return round(float(val), 2)
    except (TypeError, ValueError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _normalize_open_meteo_time(ts: Optional[str]) -> str:
    if not ts:
        return ""
    if ts.endswith("Z") or "+" in ts[10:]:
        return ts
    return ts + "Z"


class OpenMeteoClient(WeatherProvider):
    def __init__(
        self,
        settings: Settings,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.base_url = settings.open_meteo_base_url
        self.timeout_s = settings.open_meteo_timeout_s
        self.retries = max(0, settings.open_meteo_retries)
        self.stale_after_minutes = settings.thresholds.stale_after_minutes
        self._http_client = http_client

    def _get_json(self, params: dict[str, Any]) -> dict[str, Any]:
        last_error: Optional[Exception] = None
        for attempt in range(self.retries + 1):
            try:
                if self._http_client is not None:
                    resp = self._http_client.get(
                        self.base_url, params=params, timeout=self.timeout_s
                    )
                else:
                    with httpx.Client(timeout=self.timeout_s) as client:
                        resp = client.get(self.base_url, params=params)
                resp.raise_for_status()
                payload = resp.json()
                if not isinstance(payload, dict):
                    raise WeatherProviderError("Unexpected non-object JSON from Open-Meteo")
                return payload
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "Open-Meteo request failed (attempt %d/%d): %s",
                    attempt + 1,
                    self.retries + 1,
                    exc,
                )
                if attempt < self.retries:
                    time.sleep(0.3 * (2**attempt))
        raise WeatherProviderError(f"Open-Meteo unavailable after {self.retries + 1} attempts: {last_error}")

    def fetch_bundle(
        self,
        corridor_id: str,
        lat: float,
        lon: float,
        forecast_days: int = 7,
        past_days: int = 2,
    ) -> tuple[WeatherObservation, list[dict[str, Any]], dict[str, Any]]:
        params = {
            "latitude": round(lat, 5),
            "longitude": round(lon, 5),
            "current": ",".join(CURRENT_VARS),
            "hourly": ",".join(HOURLY_VARS),
            "past_days": past_days,
            "forecast_days": forecast_days,
            "timezone": "UTC",
        }
        payload = self._get_json(params)
        fetched_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        current = payload.get("current") or {}

        observed_at = _normalize_open_meteo_time(current.get("time")) or fetched_at
        vis = _safe_float(current.get("visibility"))
        temp = _safe_float(current.get("temperature_2m"))
        dew = _safe_float(current.get("dew_point_2m"))
        hum = _safe_float(current.get("relative_humidity_2m"))
        precip = _safe_float(current.get("precipitation"))
        wind = _safe_float(current.get("wind_speed_10m"))
        wmo = _safe_int(current.get("weather_code"))
        is_day_raw = current.get("is_day")
        is_day = None if is_day_raw is None else bool(int(is_day_raw))

        missing: list[str] = []
        field_map = {
            "visibility_m": vis,
            "temperature_c": temp,
            "dew_point_c": dew,
            "relative_humidity_pct": hum,
            "precipitation_mm": precip,
            "wind_speed_kmh": wind,
            "weather_code": wmo,
        }
        for name, val in field_map.items():
            if val is None:
                missing.append(name)

        freshness, age_min, warning = evaluate_freshness(
            observed_at=observed_at,
            stale_after_minutes=self.stale_after_minutes,
        )
        if missing:
            missing_note = f"Unavailable Open-Meteo fields: {', '.join(missing)}."
            warning = f"{warning} {missing_note}".strip() if warning else missing_note

        observation = WeatherObservation(
            corridor_id=corridor_id,
            observed_at=observed_at,
            fetched_at=fetched_at,
            source=DataSourceType.LIVE,
            provider="Open-Meteo (model current estimate)",
            observation_kind="model_current",
            visibility_m=vis,
            temperature_c=temp,
            dew_point_c=dew,
            relative_humidity_pct=hum,
            precipitation_mm=precip,
            wind_speed_kmh=wind,
            weather_code=wmo,
            weather_label=describe_wmo_code(wmo),
            is_day=is_day,
            missing_fields=missing,
            freshness=freshness,
            age_minutes=age_min,
            warning=warning,
        )

        hourly_records = _parse_hourly_series(payload.get("hourly") or {}, observed_at)
        return observation, hourly_records, payload


def _parse_hourly_series(
    hourly: dict[str, Any],
    reference_iso: str,
) -> list[dict[str, Any]]:
    times = hourly.get("time") or []
    if not isinstance(times, list):
        return []

    records: list[dict[str, Any]] = []
    for idx, ts in enumerate(times):
        norm_ts = _normalize_open_meteo_time(ts)

        def _at(key: str) -> Any:
            arr = hourly.get(key)
            if isinstance(arr, list) and idx < len(arr):
                return arr[idx]
            return None

        wmo = _safe_int(_at("weather_code"))
        data_type = (
            DataSourceType.HISTORICAL.value
            if norm_ts and reference_iso and norm_ts <= reference_iso
            else DataSourceType.FORECAST.value
        )
        records.append(
            {
                "timestamp": norm_ts,
                "data_type": data_type,
                "visibility_m": _safe_float(_at("visibility")),
                "temperature_c": _safe_float(_at("temperature_2m")),
                "dew_point_c": _safe_float(_at("dew_point_2m")),
                "relative_humidity_pct": _safe_float(_at("relative_humidity_2m")),
                "precipitation_mm": _safe_float(_at("precipitation")),
                "wind_speed_kmh": _safe_float(_at("wind_speed_10m")),
                "weather_code": wmo,
                "weather_label": describe_wmo_code(wmo),
            }
        )
    return records
