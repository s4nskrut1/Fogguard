"""Tests for alert threshold crossing, cooldown deduplication, and escalation."""

from datetime import datetime, timedelta, timezone

from app.alerts.engine import build_alert_record, should_trigger_alert
from app.config import RiskThresholds
from app.corridors import DEFAULT_CORRIDORS
from app.models import DataSourceType, FreshnessStatus, WeatherObservation
from app.risk.engine import assess_risk


def _obs(vis: float, wmo: int = 45) -> WeatherObservation:
    return WeatherObservation(
        corridor_id=DEFAULT_CORRIDORS[0].corridor_id,
        observed_at="2026-12-20T00:00:00Z",
        fetched_at="2026-12-20T00:00:00Z",
        source=DataSourceType.SIMULATED,
        provider="Simulator",
        observation_kind="simulated_scenario",
        visibility_m=vis,
        temperature_c=5.0,
        dew_point_c=4.8,
        relative_humidity_pct=98.0,
        precipitation_mm=0.0,
        wind_speed_kmh=2.0,
        weather_code=wmo,
        weather_label="Fog",
        freshness=FreshnessStatus.SIMULATED,
    )


def test_alert_threshold_cooldown_and_escalation():
    corridor = DEFAULT_CORRIDORS[0]
    thresholds = RiskThresholds(alert_trigger_score=50, alert_cooldown_minutes=30)
    now = datetime.now(timezone.utc)

    low_asm = assess_risk(corridor, _obs(6000, wmo=0), thresholds)
    fire_low, _ = should_trigger_alert(corridor, low_asm, None, [], thresholds, now_utc=now)
    assert fire_low is False

    high_asm = assess_risk(corridor, _obs(340, wmo=45), thresholds)
    fire_high, _ = should_trigger_alert(corridor, high_asm, low_asm, [], thresholds, now_utc=now)
    assert fire_high is True

    alert = build_alert_record(corridor, high_asm, low_asm.category, ["in_app"])
    alert.created_at = now.replace(microsecond=0).isoformat().replace("+00:00", "Z")

    # Duplicate inside cooldown -> suppressed
    fire_dup, reason = should_trigger_alert(
        corridor, high_asm, high_asm, [alert], thresholds, now_utc=now + timedelta(minutes=10)
    )
    assert fire_dup is False
    assert "cooldown" in reason.lower()

    # Escalation High -> Critical inside cooldown -> allowed!
    crit_asm = assess_risk(corridor, _obs(75, wmo=48), thresholds)
    fire_esc, reason_esc = should_trigger_alert(
        corridor, crit_asm, high_asm, [alert], thresholds, now_utc=now + timedelta(minutes=5)
    )
    assert fire_esc is True
    assert "escalated" in reason_esc.lower()

    # Same severity after cooldown expired -> allowed
    fire_after, _ = should_trigger_alert(
        corridor, high_asm, high_asm, [alert], thresholds, now_utc=now + timedelta(minutes=35)
    )
    assert fire_after is True
