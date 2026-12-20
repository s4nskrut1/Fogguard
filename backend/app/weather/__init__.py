"""Weather provider interfaces, WMO weather codes, and freshness utilities."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Optional

from app.models import FreshnessStatus, WeatherObservation

# Verified WMO weather interpretation codes returned by Open-Meteo
WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def describe_wmo_code(code: Optional[int]) -> Optional[str]:
    if code is None:
        return None
    return WMO_WEATHER_CODES.get(int(code), f"WMO code {code}")


def parse_iso_utc(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        normalized = value.replace("Z", "+00:00")
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def evaluate_freshness(
    observed_at: Optional[str],
    stale_after_minutes: int,
    now_utc: Optional[datetime] = None,
    is_simulated: bool = False,
) -> tuple[FreshnessStatus, Optional[float], Optional[str]]:
    """Compute data freshness status, age in minutes, and optional warning."""
    if is_simulated:
        return (
            FreshnessStatus.SIMULATED,
            0.0,
            "Simulated demonstration observation — not live weather data.",
        )

    parsed = parse_iso_utc(observed_at or "")
    if parsed is None:
        return (
            FreshnessStatus.UNAVAILABLE,
            None,
            "Observation timestamp is unavailable or invalid.",
        )

    now = now_utc or datetime.now(timezone.utc)
    age_min = max(0.0, round((now - parsed).total_seconds() / 60.0, 1))
    if age_min > stale_after_minutes:
        return (
            FreshnessStatus.STALE,
            age_min,
            f"Stale observation ({age_min:.0f} min old; threshold {stale_after_minutes} min). Weather refresh may have failed.",
        )
    return (FreshnessStatus.FRESH, age_min, None)


class WeatherProviderError(RuntimeError):
    """Raised when an external weather API request fails after retries."""


class WeatherProvider(ABC):
    @abstractmethod
    def fetch_bundle(
        self,
        corridor_id: str,
        lat: float,
        lon: float,
        forecast_days: int = 7,
        past_days: int = 2,
    ) -> tuple[WeatherObservation, list[dict[str, Any]], dict[str, Any]]:
        """Fetch current weather, combined past+forecast hourly series, and raw payload."""
