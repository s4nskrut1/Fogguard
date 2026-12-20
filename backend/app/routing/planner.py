"""OSRM driving-route fetcher, multi-waypoint fog risk scorer, and departure advisor.

Uses free, keyless APIs:
- OSRM public router (`router.project-osrm.org`) for driving geometry
- Open-Meteo forecast API (via existing WeatherProvider) sampled at 5 points
  along the route to highlight hazardous highway stretches and estimate the
  safest 24-hour departure window.
"""

from __future__ import annotations

import logging
import math
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Optional

import httpx

from app.config import RiskThresholds
from app.models import (
    Corridor,
    DataSourceType,
    FreshnessStatus,
    RouteBriefingResponse,
    RouteDepartureHour,
    RoutePlanRequest,
    RouteSegment,
    RouteWaypointAssessment,
    SafestWindow,
    WeatherObservation,
    utc_now_iso,
)
from app.risk.engine import assess_risk, classify_score, score_forecast_point
from app.weather import WeatherProvider

logger = logging.getLogger(__name__)

OSRM_BASE_URL = "https://router.project-osrm.org/route/v1/driving"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def downsample_coords(coords: list[list[float]], max_points: int = 240) -> list[list[float]]:
    if len(coords) <= max_points:
        return coords
    step = (len(coords) - 1) / (max_points - 1)
    sampled = [coords[round(i * step)] for i in range(max_points - 1)]
    sampled.append(coords[-1])
    return sampled


def fetch_osrm_route(
    orig_lat: float,
    orig_lon: float,
    dest_lat: float,
    dest_lon: float,
    timeout_s: float = 8.0,
    http_client: Optional[httpx.Client] = None,
) -> tuple[list[list[float]], float, Optional[float], str, Optional[str]]:
    """Return (coords_latlon, distance_km, duration_min, geometry_source, warning)."""
    url = f"{OSRM_BASE_URL}/{orig_lon:.5f},{orig_lat:.5f};{dest_lon:.5f},{dest_lat:.5f}"
    params = {"overview": "full", "geometries": "geojson"}
    try:
        if http_client is not None:
            resp = http_client.get(url, params=params, timeout=timeout_s)
        else:
            with httpx.Client(timeout=timeout_s) as client:
                resp = client.get(url, params=params)
        resp.raise_for_status()
        data = resp.json()
        routes = data.get("routes") or []
        if data.get("code") == "Ok" and routes:
            route = routes[0]
            raw_lonlat = route["geometry"]["coordinates"]
            coords_latlon = [[round(float(lat), 5), round(float(lon), 5)] for lon, lat in raw_lonlat]
            dist_km = round(float(route["distance"]) / 1000.0, 1)
            dur_min = round(float(route["duration"]) / 60.0, 0)
            return downsample_coords(coords_latlon, 240), dist_km, dur_min, "osrm_driving_route", None
    except Exception as exc:
        logger.warning("OSRM routing unavailable, using straight-line fallback: %s", exc)

    # Honest straight-line interpolation fallback
    steps = 20
    interp = [
        [
            round(orig_lat + (dest_lat - orig_lat) * (i / steps), 5),
            round(orig_lon + (dest_lon - orig_lon) * (i / steps), 5),
        ]
        for i in range(steps + 1)
    ]
    dist_km = round(haversine_km(orig_lat, orig_lon, dest_lat, dest_lon), 1)
    return (
        interp,
        dist_km,
        None,
        "straight_line_fallback",
        "OSRM driving-route service unavailable; showing approximate straight-line path instead of road geometry.",
    )


def pick_sample_indices(total_points: int, count: int) -> list[int]:
    if total_points <= 1:
        return [0]
    count = max(2, min(count, total_points))
    raw = [round(i * (total_points - 1) / (count - 1)) for i in range(count)]
    # Preserve order and remove duplicates
    seen: set[int] = set()
    return [idx for idx in raw if not (idx in seen or seen.add(idx))]


def plan_route_briefing(
    req: RoutePlanRequest,
    weather_provider: WeatherProvider,
    thresholds: RiskThresholds,
    http_client: Optional[httpx.Client] = None,
) -> RouteBriefingResponse:
    coords, dist_km, dur_min, geom_source, geom_warning = fetch_osrm_route(
        req.origin_lat,
        req.origin_lon,
        req.dest_lat,
        req.dest_lon,
        http_client=http_client,
    )
    sample_idxs = pick_sample_indices(len(coords), req.waypoints)
    total_samples = len(sample_idxs)

    def _label_for(pos: int) -> str:
        if pos == 0:
            return f"Origin · {req.origin_name}"
        if pos == total_samples - 1:
            return f"Destination · {req.dest_name}"
        pct = round((pos / (total_samples - 1)) * 100)
        return f"Waypoint {pos} ({pct}% · ~{dist_km * pos / (total_samples - 1):.0f} km)"

    def _fetch_point(pos: int, coord_idx: int) -> tuple[int, int, Optional[WeatherObservation], list[dict[str, Any]], Optional[str]]:
        lat, lon = coords[coord_idx]
        cid = f"route-wp-{pos}"
        try:
            obs, hourly, _ = weather_provider.fetch_bundle(
                corridor_id=cid,
                lat=lat,
                lon=lon,
                forecast_days=2,
                past_days=0,
            )
            return pos, coord_idx, obs, hourly, None
        except Exception as exc:
            return pos, coord_idx, None, [], str(exc)

    with ThreadPoolExecutor(max_workers=min(5, total_samples)) as pool:
        fetched = list(pool.map(lambda item: _fetch_point(item[0], item[1]), enumerate(sample_idxs)))
    fetched.sort(key=lambda x: x[0])

    waypoints: list[RouteWaypointAssessment] = []
    hourly_by_wp: list[list[dict[str, Any]]] = []
    warnings: list[str] = [geom_warning] if geom_warning else []
    failed_points = 0

    for pos, coord_idx, obs, hourly, err in fetched:
        lat, lon = coords[coord_idx]
        pct = round((pos / max(1, total_samples - 1)) * 100, 0)
        dist_here = round(dist_km * (pos / max(1, total_samples - 1)), 1)
        pseudo = Corridor(
            corridor_id=f"route-wp-{pos}",
            name=_label_for(pos),
            highway_code="RTE",
            region="Route briefing",
            start_city=req.origin_name,
            end_city=req.dest_name,
            length_km=dist_km,
            center_lat=lat,
            center_lon=lon,
            coordinates=[[lat, lon]],
            historical_fog_index=0.5,  # neutral baseline prior
            is_custom=True,
        )
        if obs is None:
            failed_points += 1
            obs = WeatherObservation(
                corridor_id=pseudo.corridor_id,
                observed_at="",
                fetched_at=utc_now_iso(),
                source=DataSourceType.UNAVAILABLE,
                provider="Open-Meteo (unavailable)",
                observation_kind="unavailable",
                missing_fields=[
                    "visibility_m",
                    "temperature_c",
                    "dew_point_c",
                    "relative_humidity_pct",
                    "precipitation_mm",
                    "wind_speed_kmh",
                    "weather_code",
                ],
                freshness=FreshnessStatus.UNAVAILABLE,
                warning=f"Live weather unavailable for waypoint {pos + 1}: {err}",
            )
        asm = assess_risk(pseudo, obs, thresholds)
        waypoints.append(
            RouteWaypointAssessment(
                index=pos,
                label=_label_for(pos),
                latitude=lat,
                longitude=lon,
                progress_pct=pct,
                distance_from_origin_km=dist_here,
                assessment=asm,
            )
        )
        hourly_by_wp.append(hourly)

    if failed_points > 0:
        warnings.append(
            f"Live weather could not be retrieved for {failed_points}/{total_samples} route waypoints."
        )

    # Color each sub-segment by the higher (more conservative) risk of its two endpoints
    segments: list[RouteSegment] = []
    for i in range(len(sample_idxs) - 1):
        start_i = sample_idxs[i]
        end_i = sample_idxs[i + 1]
        seg_coords = coords[start_i : end_i + 1]
        wp_a = waypoints[i].assessment
        wp_b = waypoints[i + 1].assessment
        both_unavail = (
            wp_a.source == DataSourceType.UNAVAILABLE and wp_b.source == DataSourceType.UNAVAILABLE
        )
        worst = wp_a if wp_a.score >= wp_b.score else wp_b
        vis_pair = [
            v
            for v in (wp_a.observation.visibility_m, wp_b.observation.visibility_m)
            if v is not None
        ]
        segments.append(
            RouteSegment(
                index=i,
                coordinates=seg_coords,
                risk_score=worst.score,
                risk_category=worst.category,
                source=DataSourceType.UNAVAILABLE if both_unavail else worst.source,
                min_visibility_m=min(vis_pair) if vis_pair else None,
                label=f"{waypoints[i].label} → {waypoints[i + 1].label}",
            )
        )

    # Compute overall route summary from available waypoints
    avail_wps = [w for w in waypoints if w.assessment.source != DataSourceType.UNAVAILABLE]
    if avail_wps:
        worst_wp = max(avail_wps, key=lambda w: w.assessment.score)
        overall_score = worst_wp.assessment.score
        overall_cat = worst_wp.assessment.category
        vis_vals = [
            w.assessment.observation.visibility_m
            for w in avail_wps
            if w.assessment.observation.visibility_m is not None
        ]
        min_vis = min(vis_vals) if vis_vals else None
        worst_label = worst_wp.label
        data_source = DataSourceType.LIVE
    else:
        overall_score = 0.0
        overall_cat = classify_score(0.0, thresholds)
        min_vis = None
        worst_label = "Unavailable"
        data_source = DataSourceType.UNAVAILABLE

    departure_hours, safest_window = _compute_departure_windows(
        waypoints, hourly_by_wp, thresholds
    )

    return RouteBriefingResponse(
        origin_name=req.origin_name,
        dest_name=req.dest_name,
        distance_km=dist_km,
        duration_min=dur_min,
        geometry_source=geom_source,
        weather_source=data_source,
        generated_at=utc_now_iso(),
        overall_risk_score=overall_score,
        overall_risk_category=overall_cat,
        min_visibility_m=min_vis,
        worst_stretch_label=worst_label,
        waypoints=waypoints,
        segments=segments,
        departure_hours=departure_hours,
        safest_window=safest_window,
        warnings=warnings,
    )


def _compute_departure_windows(
    waypoints: list[RouteWaypointAssessment],
    hourly_by_wp: list[list[dict[str, Any]]],
    thresholds: RiskThresholds,
) -> tuple[list[RouteDepartureHour], Optional[SafestWindow]]:
    """Aggregate next 24 forecast hours across all sampled waypoints."""
    by_ts: dict[str, list[tuple[float, Optional[float]]]] = {}
    pseudo_base = Corridor(
        corridor_id="route-fc",
        name="Route",
        highway_code="RTE",
        region="Route",
        start_city="Origin",
        end_city="Destination",
        length_km=0.0,
        center_lat=0.0,
        center_lon=0.0,
        coordinates=[[0.0, 0.0]],
        historical_fog_index=0.5,
    )

    for wp_hourly in hourly_by_wp:
        future_rows = [r for r in wp_hourly if r.get("data_type") == DataSourceType.FORECAST.value][:24]
        for row in future_rows:
            ts = row.get("timestamp")
            if not ts:
                continue
            score, _ = score_forecast_point(
                visibility_m=row.get("visibility_m"),
                humidity_pct=row.get("relative_humidity_pct"),
                temp_c=row.get("temperature_c"),
                dew_c=row.get("dew_point_c"),
                precip_mm=row.get("precipitation_mm"),
                weather_code=row.get("weather_code"),
                timestamp=ts,
                corridor=pseudo_base,
                thresholds=thresholds,
            )
            by_ts.setdefault(ts, []).append((score, row.get("visibility_m")))

    hours: list[RouteDepartureHour] = []
    for ts in sorted(by_ts.keys())[:24]:
        entries = by_ts[ts]
        scores = [e[0] for e in entries]
        vis_vals = [e[1] for e in entries if e[1] is not None]
        max_score = round(max(scores), 1)
        avg_score = round(sum(scores) / len(scores), 1)
        min_vis = round(min(vis_vals), 0) if vis_vals else None
        hours.append(
            RouteDepartureHour(
                timestamp=ts,
                max_risk_score=max_score,
                avg_risk_score=avg_score,
                risk_category=classify_score(max_score, thresholds),
                min_visibility_m=min_vis,
            )
        )

    if len(hours) < 3:
        return hours, None

    best_idx = 0
    best_avg = float("inf")
    for i in range(len(hours) - 2):
        window = hours[i : i + 3]
        avg_max = sum(h.max_risk_score for h in window) / 3.0
        if avg_max < best_avg:
            best_avg = avg_max
            best_idx = i

    chosen = hours[best_idx : best_idx + 3]
    vis_list = [h.min_visibility_m for h in chosen if h.min_visibility_m is not None]
    min_w_vis = round(min(vis_list), 0) if vis_list else None
    peak_w_score = round(max(h.max_risk_score for h in chosen), 1)
    cat = classify_score(peak_w_score, thresholds)

    summary = (
        f"Lowest forecast route risk ({peak_w_score:.0f}/100 peak, "
        f"min {min_w_vis:.0f} m visibility) occurs in this 3-hour window."
        if min_w_vis is not None
        else f"Lowest forecast route risk ({peak_w_score:.0f}/100 peak) occurs in this 3-hour window."
    )
    return hours, SafestWindow(
        start_timestamp=chosen[0].timestamp,
        end_timestamp=chosen[-1].timestamp,
        peak_risk_score=peak_w_score,
        min_visibility_m=min_w_vis,
        risk_category=cat,
        summary=summary,
    )
