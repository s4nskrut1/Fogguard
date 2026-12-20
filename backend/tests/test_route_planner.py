"""Tests for OSRM route fog briefing planner and safest departure window."""

from datetime import datetime, timedelta, timezone

import httpx

from app.config import RiskThresholds
from app.models import DataSourceType, FreshnessStatus, RoutePlanRequest, WeatherObservation
from app.routing.planner import fetch_osrm_route, plan_route_briefing
from app.weather import WeatherProvider


class FakeRouteWeatherProvider(WeatherProvider):
    """Returns clear conditions at origin and dense fog near midpoint,
    plus a 24h hourly forecast with a clear afternoon safest window.
    """

    def fetch_bundle(self, corridor_id, lat, lon, forecast_days=2, past_days=0):
        is_fog_zone = 27.6 <= lat <= 28.1
        vis = 240.0 if is_fog_zone else 5500.0
        obs = WeatherObservation(
            corridor_id=corridor_id,
            observed_at="2026-12-20T01:00:00Z",
            fetched_at="2026-12-20T01:00:00Z",
            source=DataSourceType.LIVE,
            provider="FakeTest",
            observation_kind="model_current",
            visibility_m=vis,
            temperature_c=6.0 if is_fog_zone else 15.0,
            dew_point_c=5.8 if is_fog_zone else 7.0,
            relative_humidity_pct=98.0 if is_fog_zone else 55.0,
            precipitation_mm=0.0,
            wind_speed_kmh=2.0,
            weather_code=45 if is_fog_zone else 0,
            weather_label="Fog" if is_fog_zone else "Clear sky",
            freshness=FreshnessStatus.FRESH,
        )
        base = datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc)
        hourly = []
        for h in range(24):
            # Hours 10-14 are clearest across the whole route
            clear_window = 10 <= h <= 14
            hourly.append(
                {
                    "timestamp": (base + timedelta(hours=h)).isoformat().replace("+00:00", "Z"),
                    "data_type": "forecast",
                    "visibility_m": 6000.0 if clear_window else 300.0,
                    "temperature_c": 16.0 if clear_window else 6.0,
                    "dew_point_c": 7.0 if clear_window else 5.8,
                    "relative_humidity_pct": 52.0 if clear_window else 97.0,
                    "precipitation_mm": 0.0,
                    "wind_speed_kmh": 8.0,
                    "weather_code": 0 if clear_window else 45,
                    "weather_label": "Clear sky" if clear_window else "Fog",
                }
            )
        return obs, hourly, {}


def test_fetch_osrm_route_flips_lonlat_and_handles_fallback():
    mock_osrm = {
        "code": "Ok",
        "routes": [
            {
                "distance": 212400,
                "duration": 10800,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [77.209, 28.6139],
                        [77.674, 27.898],
                        [78.0081, 27.1767],
                    ],
                },
            }
        ],
    }
    ok_client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=mock_osrm)))
    coords, dist_km, dur_min, src, warn = fetch_osrm_route(28.6139, 77.209, 27.1767, 78.0081, http_client=ok_client)
    assert src == "osrm_driving_route"
    assert warn is None
    assert dist_km == 212.4
    assert dur_min == 180.0
    assert coords[0] == [28.6139, 77.209]

    def fail_handler(req):
        raise httpx.ConnectError("offline")

    fail_client = httpx.Client(transport=httpx.MockTransport(fail_handler))
    f_coords, f_dist, f_dur, f_src, f_warn = fetch_osrm_route(28.6139, 77.209, 27.1767, 78.0081, http_client=fail_client)
    assert f_src == "straight_line_fallback"
    assert f_dur is None
    assert f_dist > 150
    assert f_warn is not None
    assert len(f_coords) == 21


def test_plan_route_briefing_finds_worst_stretch_and_safest_window():
    mock_osrm = {
        "code": "Ok",
        "routes": [
            {
                "distance": 210000,
                "duration": 10500,
                "geometry": {
                    "type": "LineString",
                    "coordinates": [
                        [77.209, 28.6139],
                        [77.45, 28.25],
                        [77.674, 27.898],
                        [77.84, 27.54],
                        [78.0081, 27.1767],
                    ],
                },
            }
        ],
    }
    osrm_client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=mock_osrm)))
    req = RoutePlanRequest(
        origin_name="New Delhi",
        origin_lat=28.6139,
        origin_lon=77.209,
        dest_name="Agra",
        dest_lat=27.1767,
        dest_lon=78.0081,
        waypoints=5,
    )
    res = plan_route_briefing(req, FakeRouteWeatherProvider(), RiskThresholds(), http_client=osrm_client)
    assert len(res.waypoints) == 5
    assert len(res.segments) == 4
    assert res.min_visibility_m == 240.0
    assert "Waypoint 2" in res.worst_stretch_label
    assert res.safest_window is not None
    assert "2026-12-20T10:00:00Z" <= res.safest_window.start_timestamp <= "2026-12-20T12:00:00Z"
