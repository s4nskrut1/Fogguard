"""Tests for transparent risk-scoring calculations, thresholds, and missing inputs."""

from app.config import RiskThresholds
from app.corridors import DEFAULT_CORRIDORS
from app.models import DataSourceType, FreshnessStatus, RiskCategory, WeatherObservation
from app.risk.engine import assess_risk, classify_score


def _make_obs(**overrides) -> WeatherObservation:
    base = dict(
        corridor_id="yamuna-exp-noida-mathura",
        observed_at="2026-12-20T00:30:00Z",  # 06:00 IST (pre-dawn fog window)
        fetched_at="2026-12-20T00:30:00Z",
        source=DataSourceType.LIVE,
        provider="Open-Meteo",
        observation_kind="model_current",
        visibility_m=6000.0,
        temperature_c=16.0,
        dew_point_c=8.0,
        relative_humidity_pct=52.0,
        precipitation_mm=0.0,
        wind_speed_kmh=10.0,
        weather_code=0,
        weather_label="Clear sky",
        is_day=False,
        freshness=FreshnessStatus.FRESH,
        age_minutes=1.0,
    )
    base.update(overrides)
    return WeatherObservation(**base)


def test_visibility_threshold_bands():
    corridor = DEFAULT_CORRIDORS[0]
    thresholds = RiskThresholds()

    clear = assess_risk(corridor, _make_obs(visibility_m=4500.0, observed_at="2026-12-20T08:00:00Z"), thresholds)
    mod = assess_risk(corridor, _make_obs(visibility_m=750.0, relative_humidity_pct=88.0, dew_point_c=14.0), thresholds)
    high = assess_risk(corridor, _make_obs(visibility_m=350.0, relative_humidity_pct=96.0, dew_point_c=15.5, weather_code=45, weather_label="Fog"), thresholds)
    crit = assess_risk(corridor, _make_obs(visibility_m=90.0, relative_humidity_pct=99.0, dew_point_c=15.9, weather_code=48, weather_label="Depositing rime fog", precipitation_mm=0.5), thresholds)

    assert clear.category == RiskCategory.LOW
    assert mod.score > clear.score
    assert high.category in (RiskCategory.HIGH, RiskCategory.CRITICAL)
    assert crit.category == RiskCategory.CRITICAL
    assert clear.score < mod.score < high.score < crit.score


def test_missing_weather_fields_reduce_confidence():
    corridor = DEFAULT_CORRIDORS[0]
    thresholds = RiskThresholds()

    obs = _make_obs(
        visibility_m=None,
        relative_humidity_pct=None,
        dew_point_c=None,
        precipitation_mm=None,
        weather_code=None,
        weather_label=None,
    )
    asm = assess_risk(corridor, obs, thresholds)
    assert "visibility_m" in asm.missing_inputs
    assert asm.confidence_pct <= 30.0
    assert asm.data_quality in ("low", "degraded")
    vis_factor = next(f for f in asm.factors if f.factor == "visibility")
    assert vis_factor.raw_value == "Unavailable"
    assert vis_factor.points == 0.0


def test_factor_sum_matches_score():
    corridor = DEFAULT_CORRIDORS[1]
    thresholds = RiskThresholds()
    obs = _make_obs(visibility_m=420.0, relative_humidity_pct=92.0, dew_point_c=14.5, precipitation_mm=2.0, weather_code=45, weather_label="Fog")
    asm = assess_risk(corridor, obs, thresholds)
    factor_sum = round(sum(f.points for f in asm.factors), 1)
    assert asm.score == min(100.0, factor_sum)
    assert asm.category == classify_score(asm.score, thresholds)
