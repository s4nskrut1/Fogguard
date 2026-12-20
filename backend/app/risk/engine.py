"""Transparent, configurable rule-based road risk assessment engine.

Produces a provisional advisory index (0-100), risk category, exact factor-by-factor
score contributions, recommended precautions, and a data-quality/confidence indicator.

DISCLAIMER: Thresholds and weights are prototype advisory values, NOT validated
accident probabilities or official highway-authority standards.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Optional

from app.config import RiskThresholds
from app.models import (
    Corridor,
    FactorContribution,
    RiskAssessment,
    RiskCategory,
    WeatherObservation,
)

# WMO codes indicating fog / freezing precipitation / heavy precip
FOG_WMO_CODES = {45, 48}
FREEZING_WMO_CODES = {56, 57, 66, 67}
HEAVY_PRECIP_WMO_CODES = {65, 75, 82, 86, 95, 96, 99}
PRECIP_WMO_CODES = {51, 53, 55, 61, 63, 71, 73, 77, 80, 81, 85}


def classify_score(score: float, thresholds: RiskThresholds) -> RiskCategory:
    if score >= thresholds.score_critical_min:
        return RiskCategory.CRITICAL
    if score >= thresholds.score_high_min:
        return RiskCategory.HIGH
    if score >= thresholds.score_moderate_min:
        return RiskCategory.MODERATE
    return RiskCategory.LOW


def _score_visibility(
    visibility_m: Optional[float], thresholds: RiskThresholds
) -> tuple[float, str, str]:
    max_pts = thresholds.weight_visibility
    if visibility_m is None:
        return 0.0, "Unavailable", "Visibility reading unavailable; zero points assigned (confidence reduced)."

    low = thresholds.visibility_low_m       # default 1000 m
    mod = thresholds.visibility_moderate_m  # default 500 m
    high = thresholds.visibility_high_m     # default 200 m

    if visibility_m > low:
        # Gentle baseline tapering from 0.15*max near 1000m to 0 above 4000m
        ratio = max(0.0, min(1.0, (4000.0 - visibility_m) / max(1.0, 4000.0 - low)))
        pts = round(max_pts * 0.15 * ratio, 1)
        return pts, f"{visibility_m:.0f} m", f"Above {low:.0f} m prototype threshold (lower visibility risk)."
    if visibility_m > mod:
        ratio = (low - visibility_m) / max(1.0, low - mod)
        pts = round(max_pts * (0.25 + 0.25 * ratio), 1)
        return pts, f"{visibility_m:.0f} m", f"Between {mod:.0f} m and {low:.0f} m (moderate visibility risk)."
    if visibility_m > high:
        ratio = (mod - visibility_m) / max(1.0, mod - high)
        pts = round(max_pts * (0.55 + 0.25 * ratio), 1)
        return pts, f"{visibility_m:.0f} m", f"Between {high:.0f} m and {mod:.0f} m (high visibility risk)."
    # Below 200 m: very high visibility risk
    ratio = (high - max(0.0, visibility_m)) / max(1.0, high)
    pts = round(max_pts * (0.85 + 0.15 * ratio), 1)
    return pts, f"{visibility_m:.0f} m", f"Below {high:.0f} m prototype threshold (very high visibility risk)."


def _score_humidity_and_dew(
    humidity: Optional[float],
    temp_c: Optional[float],
    dew_c: Optional[float],
    thresholds: RiskThresholds,
) -> tuple[float, str, str]:
    max_pts = thresholds.weight_humidity_dew
    if humidity is None and (temp_c is None or dew_c is None):
        return 0.0, "Unavailable", "Humidity and dew-point spread unavailable."

    pts = 0.0
    parts: list[str] = []
    explanations: list[str] = []

    if humidity is not None:
        parts.append(f"{humidity:.0f}% RH")
        if humidity >= 95:
            pts += max_pts * 0.65
            explanations.append("near-saturated air (>=95% RH)")
        elif humidity >= 88:
            pts += max_pts * 0.45
            explanations.append("very high humidity (88–94% RH)")
        elif humidity >= 78:
            pts += max_pts * 0.22
            explanations.append("elevated humidity (78–87% RH)")
        else:
            explanations.append("humidity below fog-formation range")

    if temp_c is not None and dew_c is not None:
        spread = max(0.0, temp_c - dew_c)
        parts.append(f"T-Td {spread:.1f} °C")
        if spread <= 1.0:
            pts += max_pts * 0.35
            explanations.append("tiny dew-point spread (<=1 °C) favors dense condensation")
        elif spread <= 2.5:
            pts += max_pts * 0.20
            explanations.append("narrow dew-point spread (<=2.5 °C) favors mist/fog")
        else:
            explanations.append("sufficient dew-point spread")

    pts = round(min(max_pts, pts), 1)
    return pts, " · ".join(parts), "; ".join(explanations).capitalize() + "."


def _score_precipitation(
    precip_mm: Optional[float], thresholds: RiskThresholds
) -> tuple[float, str, str]:
    max_pts = thresholds.weight_precipitation
    if precip_mm is None:
        return 0.0, "Unavailable", "Precipitation reading unavailable."
    if precip_mm >= 5.0:
        return round(max_pts, 1), f"{precip_mm:.1f} mm/h", "Heavy precipitation degrades braking & sight distance."
    if precip_mm >= 1.5:
        return round(max_pts * 0.65, 1), f"{precip_mm:.1f} mm/h", "Moderate precipitation increases spray and glare."
    if precip_mm > 0.0:
        return round(max_pts * 0.3, 1), f"{precip_mm:.1f} mm/h", "Light drizzle or wet road surface."
    return 0.0, "0.0 mm/h", "No active precipitation."


def _score_weather_condition(
    weather_code: Optional[int], weather_label: Optional[str], thresholds: RiskThresholds
) -> tuple[float, str, str]:
    max_pts = thresholds.weight_weather_condition
    if weather_code is None:
        return 0.0, "Unavailable", "Weather condition code unavailable."
    label = weather_label or f"WMO {weather_code}"
    if weather_code in FREEZING_WMO_CODES:
        return round(max_pts, 1), label, "Freezing precipitation creates severe slip and visor icing risk."
    if weather_code in FOG_WMO_CODES:
        return round(max_pts * 0.9, 1), label, "Active fog / rime fog condition reported."
    if weather_code in HEAVY_PRECIP_WMO_CODES:
        return round(max_pts * 0.75, 1), label, "Severe precipitation condition reported."
    if weather_code in PRECIP_WMO_CODES:
        return round(max_pts * 0.35, 1), label, "Active drizzle, rain, or snow condition."
    return 0.0, label, "No hazardous fog or freezing WMO code reported."


def _score_time_of_day(
    observed_at: str, is_day: Optional[bool], thresholds: RiskThresholds
) -> tuple[float, str, str]:
    max_pts = thresholds.weight_time_of_day
    hour_utc: Optional[int] = None
    try:
        dt = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        # Convert to IST (+05:30) for Northern India corridor dawn/night window
        hour_ist = (dt.astimezone(timezone.utc).hour * 60 + dt.minute + 330) // 60 % 24
        hour_utc = hour_ist
    except Exception:
        hour_utc = None

    if hour_utc is not None:
        if 2 <= hour_utc <= 7:
            return round(max_pts, 1), f"{hour_utc:02d}:00 IST", "Pre-dawn / early morning window peaks for radiation fog."
        if hour_utc >= 21 or hour_utc <= 1:
            return round(max_pts * 0.75, 1), f"{hour_utc:02d}:00 IST", "Night-time low-light driving reduces visual contrast."
        if 8 <= hour_utc <= 9:
            return round(max_pts * 0.4, 1), f"{hour_utc:02d}:00 IST", "Morning dissipation window; localized patches possible."
        return 0.0, f"{hour_utc:02d}:00 IST", "Daylight operating window."

    if is_day is False:
        return round(max_pts * 0.75, 1), "Night", "Night-time driving reduces visual contrast."
    if is_day is True:
        return 0.0, "Day", "Daylight operating window."
    return 0.0, "Unavailable", "Time-of-day indicator unavailable."


def _score_historical(
    corridor: Corridor, thresholds: RiskThresholds
) -> tuple[float, str, str]:
    max_pts = thresholds.weight_historical
    idx = max(0.0, min(1.0, corridor.historical_fog_index))
    pts = round(max_pts * idx, 1)
    return (
        pts,
        f"{idx * 100:.0f}/100 prior",
        "Prototype seasonal fog exposure baseline for this corridor (illustrative prior).",
    )


def _build_precautions(
    category: RiskCategory,
    observation: WeatherObservation,
) -> list[str]:
    precautions: list[str] = []
    if category == RiskCategory.CRITICAL:
        precautions.extend(
            [
                "Avoid non-essential travel on this corridor until visibility improves.",
                "Use low-beam headlights and rear fog lamps; never use high beams in dense fog.",
                "Authorities: consider advisory speed restrictions, VMS board warnings, and patrol deployment.",
            ]
        )
    elif category == RiskCategory.HIGH:
        precautions.extend(
            [
                "Reduce speed significantly and maintain extra following distance.",
                "Use low-beam headlights and avoid sudden lane changes or overtaking.",
                "Authorities: monitor corridor closely and prepare roadside fog advisories.",
            ]
        )
    elif category == RiskCategory.MODERATE:
        precautions.extend(
            [
                "Exercise caution near bridges, canals, and open farmland where fog thickens suddenly.",
                "Ensure windshield defogger and exterior lights are operational before departure.",
            ]
        )
    else:
        precautions.append(
            "Normal winter driving precautions apply; monitor forecasts for overnight fog buildup."
        )

    if observation.weather_code in FREEZING_WMO_CODES:
        precautions.append("Watch for black ice on elevated sections and flyovers.")
    if observation.precipitation_mm and observation.precipitation_mm >= 1.5:
        precautions.append("Wet road spray may reduce stopping distance; avoid hard braking.")
    return precautions


def assess_risk(
    corridor: Corridor,
    observation: WeatherObservation,
    thresholds: RiskThresholds,
    assessment_id: Optional[str] = None,
) -> RiskAssessment:
    """Calculate a transparent 0-100 risk assessment preserving all inputs."""
    vis_pts, vis_raw, vis_exp = _score_visibility(observation.visibility_m, thresholds)
    hum_pts, hum_raw, hum_exp = _score_humidity_and_dew(
        observation.relative_humidity_pct,
        observation.temperature_c,
        observation.dew_point_c,
        thresholds,
    )
    pre_pts, pre_raw, pre_exp = _score_precipitation(observation.precipitation_mm, thresholds)
    wx_pts, wx_raw, wx_exp = _score_weather_condition(
        observation.weather_code, observation.weather_label, thresholds
    )
    tod_pts, tod_raw, tod_exp = _score_time_of_day(
        observation.observed_at, observation.is_day, thresholds
    )
    his_pts, his_raw, his_exp = _score_historical(corridor, thresholds)

    factors = [
        FactorContribution(
            factor="visibility",
            label="Visibility distance",
            raw_value=vis_raw,
            points=vis_pts,
            max_points=thresholds.weight_visibility,
            explanation=vis_exp,
        ),
        FactorContribution(
            factor="humidity_dew",
            label="Humidity & dew-point spread",
            raw_value=hum_raw,
            points=hum_pts,
            max_points=thresholds.weight_humidity_dew,
            explanation=hum_exp,
        ),
        FactorContribution(
            factor="precipitation",
            label="Precipitation",
            raw_value=pre_raw,
            points=pre_pts,
            max_points=thresholds.weight_precipitation,
            explanation=pre_exp,
        ),
        FactorContribution(
            factor="weather_condition",
            label="Weather condition (WMO)",
            raw_value=wx_raw,
            points=wx_pts,
            max_points=thresholds.weight_weather_condition,
            explanation=wx_exp,
        ),
        FactorContribution(
            factor="time_of_day",
            label="Time of day (IST)",
            raw_value=tod_raw,
            points=tod_pts,
            max_points=thresholds.weight_time_of_day,
            explanation=tod_exp,
        ),
        FactorContribution(
            factor="historical_pattern",
            label="Seasonal corridor prior",
            raw_value=his_raw,
            points=his_pts,
            max_points=thresholds.weight_historical,
            explanation=his_exp,
        ),
    ]

    total_score = round(min(100.0, max(0.0, sum(f.points for f in factors))), 1)
    category = classify_score(total_score, thresholds)

    # Confidence / data quality reflects missing inputs and freshness
    tracked_fields = [
        ("visibility_m", observation.visibility_m, 40.0),
        ("relative_humidity_pct", observation.relative_humidity_pct, 15.0),
        ("dew_point_c", observation.dew_point_c, 10.0),
        ("precipitation_mm", observation.precipitation_mm, 10.0),
        ("weather_code", observation.weather_code, 10.0),
        ("wind_speed_kmh", observation.wind_speed_kmh, 5.0),
        ("temperature_c", observation.temperature_c, 10.0),
    ]
    confidence = 100.0
    missing_inputs: list[str] = []
    for name, val, penalty in tracked_fields:
        if val is None:
            missing_inputs.append(name)
            confidence -= penalty

    if observation.freshness.value == "stale":
        confidence -= 20.0
    elif observation.freshness.value == "unavailable":
        confidence = min(confidence, 20.0)

    confidence = round(max(0.0, min(100.0, confidence)), 0)
    if confidence >= 80:
        data_quality = "high"
    elif confidence >= 55:
        data_quality = "medium"
    elif confidence >= 30:
        data_quality = "low"
    else:
        data_quality = "degraded"

    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return RiskAssessment(
        assessment_id=assessment_id or f"asm-{uuid.uuid4().hex[:10]}",
        corridor_id=corridor.corridor_id,
        assessed_at=now_iso,
        source=observation.source,
        score=total_score,
        category=category,
        factors=factors,
        precautions=_build_precautions(category, observation),
        confidence_pct=confidence,
        data_quality=data_quality,
        missing_inputs=missing_inputs,
        observation=observation,
        thresholds_snapshot=asdict(thresholds),
    )


def score_forecast_point(
    visibility_m: Optional[float],
    humidity_pct: Optional[float],
    temp_c: Optional[float],
    dew_c: Optional[float],
    precip_mm: Optional[float],
    weather_code: Optional[int],
    timestamp: str,
    corridor: Corridor,
    thresholds: RiskThresholds,
) -> tuple[float, RiskCategory]:
    """Score a single hourly forecast/historical point consistently."""
    vis_pts, _, _ = _score_visibility(visibility_m, thresholds)
    hum_pts, _, _ = _score_humidity_and_dew(humidity_pct, temp_c, dew_c, thresholds)
    pre_pts, _, _ = _score_precipitation(precip_mm, thresholds)
    wx_pts, _, _ = _score_weather_condition(weather_code, None, thresholds)
    tod_pts, _, _ = _score_time_of_day(timestamp, None, thresholds)
    his_pts, _, _ = _score_historical(corridor, thresholds)
    score = round(min(100.0, max(0.0, vis_pts + hum_pts + pre_pts + wx_pts + tod_pts + his_pts)), 1)
    return score, classify_score(score, thresholds)
