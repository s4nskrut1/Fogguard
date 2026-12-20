"""Free, keyless Open-Meteo Geocoding API client for global location search."""

from __future__ import annotations

import logging
from typing import Optional

import httpx

from app.models import LocationSearchResult

logger = logging.getLogger(__name__)

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"


class GeocodingError(RuntimeError):
    """Raised when the geocoding service cannot be reached or returns invalid data."""


class OpenMeteoGeocoder:
    def __init__(
        self,
        base_url: str = GEOCODING_URL,
        timeout_s: float = 8.0,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.base_url = base_url
        self.timeout_s = timeout_s
        self._http_client = http_client

    def search(self, query: str, count: int = 6) -> list[LocationSearchResult]:
        clean = query.strip()
        if len(clean) < 2:
            return []

        params = {
            "name": clean,
            "count": max(1, min(10, count)),
            "language": "en",
            "format": "json",
        }
        try:
            if self._http_client is not None:
                resp = self._http_client.get(self.base_url, params=params, timeout=self.timeout_s)
            else:
                with httpx.Client(timeout=self.timeout_s) as client:
                    resp = client.get(self.base_url, params=params)
            resp.raise_for_status()
            payload = resp.json()
        except Exception as exc:
            logger.warning("Open-Meteo geocoding failed for '%s': %s", clean, exc)
            raise GeocodingError(f"Location search unavailable: {exc}")

        raw_results = payload.get("results") or []
        results: list[LocationSearchResult] = []
        for item in raw_results:
            try:
                results.append(
                    LocationSearchResult(
                        id=int(item["id"]),
                        name=str(item["name"]),
                        latitude=round(float(item["latitude"]), 5),
                        longitude=round(float(item["longitude"]), 5),
                        admin1=item.get("admin1"),
                        country=item.get("country"),
                        country_code=item.get("country_code"),
                        timezone=item.get("timezone"),
                        population=item.get("population"),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return results
