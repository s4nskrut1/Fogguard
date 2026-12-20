"""Forecast & trend analyzer built from hourly Open-Meteo series.

Explicitly separates historical/past-model points from forward forecast points
and computes daily aggregates (since Open-Meteo lacks native daily visibility).
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Optional

from app.config import RiskThresholds
from app.models import (
    Corridor,
    CorridorForecast,
    DailyForecastSummary,
    DataSourceType,
    ForecastPoint,
)
from app.risk.engine import classify_score, score_forecast_point


def build_corridor_forecast(
    corridor: Corridor,
    hourly_raw: list[dict[str, Any]],
    thresholds: RiskThresholds,
    provider: str,
    source: DataSourceType,
    warning: Optional[str] = None,
) -> CorridorForecast:
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

    if not hourly_raw:
        return CorridorForecast(
            corridor_id=corridor.corridor_id,
            corridor_name=corridor.name,
            region=corridor.region,
            source=DataSourceType.UNAVAILABLE,
            provider=provider,
            generated_at=now_iso,
            trend="unavailable",
            trend_detail="No hourly visibility forecast data is currently available.",
            hourly=[],
            daily=[],
            warning=warning or "Forecast data unavailable.",
        )

    points: list[ForecastPoint] = []
    by_day: dict[str, list[ForecastPoint]] = defaultdict(list)

    for row in hourly_raw:
        ts = row.get("timestamp", "")
        dt_type = (
            DataSourceType.HISTORICAL
            if row.get("data_type") == DataSourceType.HISTORICAL.value
            else DataSourceType.FORECAST
        )
        score, cat = score_forecast_point(
            visibility_m=row.get("visibility_m"),
            humidity_pct=row.get("relative_humidity_pct"),
            temp_c=row.get("temperature_c"),
            dew_c=row.get("dew_point_c"),
            precip_mm=row.get("precipitation_mm"),
            weather_code=row.get("weather_code"),
            timestamp=ts,
            corridor=corridor,
            thresholds=thresholds,
        )
        pt = ForecastPoint(
            timestamp=ts,
            data_type=dt_type,
            visibility_m=row.get("visibility_m"),
            temperature_c=row.get("temperature_c"),
            dew_point_c=row.get("dew_point_c"),
            relative_humidity_pct=row.get("relative_humidity_pct"),
            precipitation_mm=row.get("precipitation_mm"),
            wind_speed_kmh=row.get("wind_speed_kmh"),
            weather_code=row.get("weather_code"),
            weather_label=row.get("weather_label"),
            risk_score=score,
            risk_category=cat,
        )
        points.append(pt)
        if len(ts) >= 10:
            by_day[ts[:10]].append(pt)

    daily: list[DailyForecastSummary] = []
    for day_key in sorted(by_day.keys()):
        day_pts = by_day[day_key]
        vis_vals = [p.visibility_m for p in day_pts if p.visibility_m is not None]
        scores = [p.risk_score for p in day_pts if p.risk_score is not None]
        labels = [p.weather_label for p in day_pts if p.weather_label]
        peak_score = max(scores) if scores else None
        # Mark day historical only if every point is historical
        is_hist = all(p.data_type == DataSourceType.HISTORICAL for p in day_pts)
        daily.append(
            DailyForecastSummary(
                date=day_key,
                data_type=DataSourceType.HISTORICAL if is_hist else DataSourceType.FORECAST,
                min_visibility_m=round(min(vis_vals), 0) if vis_vals else None,
                avg_visibility_m=round(sum(vis_vals) / len(vis_vals), 0) if vis_vals else None,
                max_visibility_m=round(max(vis_vals), 0) if vis_vals else None,
                peak_risk_score=round(peak_score, 1) if peak_score is not None else None,
                peak_risk_category=classify_score(peak_score, thresholds) if peak_score is not None else None,
                dominant_weather=Counter(labels).most_common(1)[0][0] if labels else None,
                hours_below_500m=sum(1 for v in vis_vals if v < 500),
            )
        )

    trend, trend_detail = compute_trend(points)
    return CorridorForecast(
        corridor_id=corridor.corridor_id,
        corridor_name=corridor.name,
        region=corridor.region,
        source=source,
        provider=provider,
        generated_at=now_iso,
        trend=trend,
        trend_detail=trend_detail,
        hourly=points,
        daily=daily,
        warning=warning,
    )


def compute_trend(points: list[ForecastPoint]) -> tuple[str, str]:
    """Compare near-term (next 12h) vs subsequent (12-36h) forecast visibility."""
    future = [p for p in points if p.data_type == DataSourceType.FORECAST and p.visibility_m is not None]
    if len(future) < 12:
        return "unavailable", "Insufficient future hourly visibility points to compute trend."

    near_slice = [p.visibility_m for p in future[:12] if p.visibility_m is not None]
    later_slice = [p.visibility_m for p in future[12:36] if p.visibility_m is not None]
    if not near_slice or not later_slice:
        return "stable", "Limited forecast horizon; conditions appear stable."

    near_avg = sum(near_slice) / len(near_slice)
    later_avg = sum(later_slice) / len(later_slice)
    delta = later_avg - near_avg
    pct = (delta / max(1.0, near_avg)) * 100.0

    if delta <= -250 or pct <= -20:
        return (
            "deteriorating",
            f"Average visibility forecast drops from {near_avg:.0f} m (next 12h) to {later_avg:.0f} m (12–36h).",
        )
    if delta >= 250 or pct >= 20:
        return (
            "improving",
            f"Average visibility forecast rises from {near_avg:.0f} m (next 12h) to {later_avg:.0f} m (12–36h).",
        )
    return (
        "stable",
        f"Average visibility forecast holds steady around {near_avg:.0f}–{later_avg:.0f} m over next 36h.",
    )
