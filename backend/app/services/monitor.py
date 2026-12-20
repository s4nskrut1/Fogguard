"""Core orchestration service connecting weather ingestion, risk scoring,
forecast analysis, archival, alerting, metrics, and audit logging.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from app.alerts.engine import CATEGORY_RANK, build_alert_record, should_trigger_alert
from app.config import Settings
from app.corridors import DEFAULT_CORRIDORS
from app.forecast.analyzer import build_corridor_forecast
from app.models import (
    AddLocationRequest,
    AlertRecord,
    AuditLogEntry,
    Corridor,
    DataSourceType,
    FreshnessStatus,
    RiskAssessment,
    RiskCategory,
    SimulateScenarioRequest,
    WeatherObservation,
    utc_now_iso,
)
from app.observability import log_event
from app.risk.engine import assess_risk
from app.storage import MetricsPublisher, Notifier, ObjectStore, Repository
from app.weather import WeatherProvider, WeatherProviderError, describe_wmo_code, evaluate_freshness

logger = logging.getLogger(__name__)


SIMULATION_PRESETS: dict[str, dict[str, Any]] = {
    "clear": {
        "label": "Clear winter afternoon",
        "visibility_m": 6500.0,
        "temperature_c": 19.5,
        "dew_point_c": 7.0,
        "relative_humidity_pct": 44.0,
        "precipitation_mm": 0.0,
        "wind_speed_kmh": 11.0,
        "weather_code": 0,
        "is_day": True,
    },
    "mist": {
        "label": "Moderate evening mist",
        "visibility_m": 780.0,
        "temperature_c": 10.2,
        "dew_point_c": 8.4,
        "relative_humidity_pct": 89.0,
        "precipitation_mm": 0.0,
        "wind_speed_kmh": 4.5,
        "weather_code": 3,
        "is_day": False,
    },
    "dense_fog": {
        "label": "Dense winter fog",
        "visibility_m": 320.0,
        "temperature_c": 6.4,
        "dew_point_c": 6.1,
        "relative_humidity_pct": 98.0,
        "precipitation_mm": 0.0,
        "wind_speed_kmh": 2.1,
        "weather_code": 45,
        "is_day": False,
    },
    "extreme_fog": {
        "label": "Extreme zero-visibility rime fog",
        "visibility_m": 85.0,
        "temperature_c": 3.2,
        "dew_point_c": 3.1,
        "relative_humidity_pct": 99.0,
        "precipitation_mm": 0.2,
        "wind_speed_kmh": 1.4,
        "weather_code": 48,
        "is_day": False,
    },
    "freezing_rain": {
        "label": "Freezing drizzle & poor visibility",
        "visibility_m": 260.0,
        "temperature_c": 0.5,
        "dew_point_c": 0.3,
        "relative_humidity_pct": 98.0,
        "precipitation_mm": 2.4,
        "wind_speed_kmh": 14.0,
        "weather_code": 66,
        "is_day": False,
    },
}


class FogGuardMonitorService:
    def __init__(
        self,
        settings: Settings,
        repo: Repository,
        object_store: ObjectStore,
        notifier: Notifier,
        metrics: MetricsPublisher,
        weather_provider: WeatherProvider,
    ) -> None:
        self.settings = settings
        self.repo = repo
        self.object_store = object_store
        self.notifier = notifier
        self.metrics = metrics
        self.weather_provider = weather_provider
        self.last_sync_at: Optional[str] = None
        self.last_sync_status: str = "not_started"
        self.last_sync_errors: list[str] = []

    def ensure_seeded(self) -> None:
        existing = self.repo.list_corridors()
        if not existing:
            self.repo.seed_corridors(DEFAULT_CORRIDORS)
            self.record_audit("system", "system", "seed_corridors", "corridors", {"count": len(DEFAULT_CORRIDORS)})

        # Ensure every corridor has an initial assessment so UI is immediately usable.
        # On startup we try live Open-Meteo first; if offline/unreachable we create an
        # explicit UNAVAILABLE assessment (NOT fake live data!).
        for corridor in self.repo.list_corridors():
            if self.repo.get_latest_assessment(corridor.corridor_id) is None:
                obs = WeatherObservation(
                    corridor_id=corridor.corridor_id,
                    observed_at="",
                    fetched_at=utc_now_iso(),
                    source=DataSourceType.UNAVAILABLE,
                    provider="Open-Meteo (not yet synced)",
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
                    warning="Awaiting initial live weather sync or demonstration scenario.",
                )
                asm = assess_risk(corridor, obs, self.settings.thresholds)
                self.repo.save_observation(obs)
                self.repo.save_assessment(asm)

    def record_audit(
        self,
        actor: str,
        role: str,
        action: str,
        resource: str,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        self.repo.save_audit_log(
            AuditLogEntry(
                log_id=f"log-{uuid.uuid4().hex[:10]}",
                timestamp=utc_now_iso(),
                actor=actor,
                role=role,
                action=action,
                resource=resource,
                details=details or {},
            )
        )
        log_event(
            f"audit.{action}",
            actor=actor,
            role=role,
            resource=resource,
            **(details or {}),
        )

    def sync_all_corridors(self, actor: str = "system", role: str = "system") -> dict[str, Any]:
        corridors = self.repo.list_corridors()
        results: list[dict[str, Any]] = []
        errors: list[str] = []
        alerts_triggered = 0

        for corridor in corridors:
            try:
                res = self.ingest_corridor_live(corridor)
                results.append(res)
                if res.get("alert_triggered"):
                    alerts_triggered += 1
            except Exception as exc:
                msg = f"{corridor.corridor_id}: {exc}"
                errors.append(msg)
                results.append({"corridor_id": corridor.corridor_id, "status": "error", "error": str(exc)})
                self.metrics.put_metric("WeatherIngestErrors", 1.0, dimensions={"Corridor": corridor.corridor_id})

        self.last_sync_at = utc_now_iso()
        self.last_sync_errors = errors
        if not errors:
            self.last_sync_status = "ok"
        elif len(errors) < len(corridors):
            self.last_sync_status = "partial"
        else:
            self.last_sync_status = "failed"

        self.record_audit(
            actor,
            role,
            "sync_all_corridors",
            "corridors",
            {"total": len(corridors), "errors": len(errors), "alerts_triggered": alerts_triggered},
        )
        return {
            "synced_at": self.last_sync_at,
            "status": self.last_sync_status,
            "corridors_processed": len(corridors),
            "errors": errors,
            "alerts_triggered": alerts_triggered,
            "results": results,
        }

    def ingest_corridor_live(self, corridor: Corridor) -> dict[str, Any]:
        previous_assessment = self.repo.get_latest_assessment(corridor.corridor_id)
        try:
            obs, hourly_raw, raw_payload = self.weather_provider.fetch_bundle(
                corridor_id=corridor.corridor_id,
                lat=corridor.center_lat,
                lon=corridor.center_lon,
                forecast_days=7,
                past_days=2,
            )
            ts_slug = obs.fetched_at.replace(":", "-")
            raw_ref = self.object_store.put_json(
                f"raw-weather/{corridor.corridor_id}/{ts_slug}.json",
                {"corridor_id": corridor.corridor_id, "fetched_at": obs.fetched_at, "payload": raw_payload},
            )
            obs.raw_ref = raw_ref
            self.repo.save_observation(obs)

            assessment = assess_risk(corridor, obs, self.settings.thresholds)
            self.repo.save_assessment(assessment)

            forecast = build_corridor_forecast(
                corridor=corridor,
                hourly_raw=hourly_raw,
                thresholds=self.settings.thresholds,
                provider="Open-Meteo (hourly forecast model)",
                source=DataSourceType.FORECAST,
                warning=obs.warning,
            )
            self.repo.save_forecast(forecast)

            alert = self._evaluate_and_dispatch_alert(corridor, assessment, previous_assessment)
            self.metrics.put_metric("CorridorRiskScore", assessment.score, "None", {"Corridor": corridor.corridor_id})
            return {
                "corridor_id": corridor.corridor_id,
                "status": "ok",
                "source": obs.source.value,
                "score": assessment.score,
                "category": assessment.category.value,
                "alert_triggered": alert is not None,
                "alert_id": alert.alert_id if alert else None,
            }
        except WeatherProviderError as exc:
            # Explicit stale-data fallback: preserve last available observation with age & warning!
            last_obs = self.repo.get_latest_observation(corridor.corridor_id)
            if last_obs and last_obs.source != DataSourceType.UNAVAILABLE:
                freshness, age_min, _ = evaluate_freshness(
                    last_obs.observed_at,
                    self.settings.thresholds.stale_after_minutes,
                    is_simulated=(last_obs.source == DataSourceType.SIMULATED),
                )
                age_label = f"{age_min:.0f} min old" if age_min is not None else "unknown age"
                stale_obs = last_obs.model_copy(
                    update={
                        "freshness": FreshnessStatus.STALE if last_obs.source != DataSourceType.SIMULATED else FreshnessStatus.SIMULATED,
                        "age_minutes": age_min,
                        "warning": f"Live Open-Meteo refresh failed ({exc}). Showing last cached observation ({age_label}).",
                    }
                )
                self.repo.save_observation(stale_obs)
                asm = assess_risk(corridor, stale_obs, self.settings.thresholds)
                self.repo.save_assessment(asm)
            raise

    def simulate_scenario(
        self,
        req: SimulateScenarioRequest,
        actor: str = "demo-user",
        role: str = "commuter",
    ) -> dict[str, Any]:
        corridor = self.repo.get_corridor(req.corridor_id)
        if corridor is None:
            raise KeyError(f"Unknown corridor: {req.corridor_id}")

        if req.preset == "reset_live":
            try:
                res = self.ingest_corridor_live(corridor)
                self.record_audit(actor, role, "reset_to_live", corridor.corridor_id, res)
                return {
                    "mode": "live_reset",
                    "corridor_id": corridor.corridor_id,
                    "assessment": self.repo.get_latest_assessment(corridor.corridor_id),
                    "alert": None,
                    "alert_reason": "Reset corridor to live Open-Meteo reading.",
                }
            except Exception as exc:
                raise RuntimeError(f"Could not reset to live Open-Meteo data: {exc}")

        preset_data = SIMULATION_PRESETS.get(req.preset, SIMULATION_PRESETS["dense_fog"])
        now_iso = utc_now_iso()
        vis = req.visibility_m if req.visibility_m is not None else preset_data["visibility_m"]
        temp = req.temperature_c if req.temperature_c is not None else preset_data["temperature_c"]
        dew = req.dew_point_c if req.dew_point_c is not None else preset_data["dew_point_c"]
        hum = req.relative_humidity_pct if req.relative_humidity_pct is not None else preset_data["relative_humidity_pct"]
        precip = req.precipitation_mm if req.precipitation_mm is not None else preset_data["precipitation_mm"]
        wind = req.wind_speed_kmh if req.wind_speed_kmh is not None else preset_data["wind_speed_kmh"]
        wmo = req.weather_code if req.weather_code is not None else preset_data["weather_code"]

        obs = WeatherObservation(
            corridor_id=corridor.corridor_id,
            observed_at=now_iso,
            fetched_at=now_iso,
            source=DataSourceType.SIMULATED,
            provider=f"FogGuard Demo Simulator ({preset_data['label']})",
            observation_kind="simulated_scenario",
            visibility_m=vis,
            temperature_c=temp,
            dew_point_c=dew,
            relative_humidity_pct=hum,
            precipitation_mm=precip,
            wind_speed_kmh=wind,
            weather_code=wmo,
            weather_label=describe_wmo_code(wmo),
            is_day=preset_data["is_day"],
            missing_fields=[],
            freshness=FreshnessStatus.SIMULATED,
            age_minutes=0.0,
            warning="Simulated demonstration reading — NOT live weather data.",
        )

        raw_ref = self.object_store.put_json(
            f"simulated-scenarios/{corridor.corridor_id}/{now_iso.replace(':', '-')}.json",
            {"preset": req.preset, "observation": obs.model_dump()},
        )
        obs.raw_ref = raw_ref

        previous_assessment = self.repo.get_latest_assessment(corridor.corridor_id)
        self.repo.save_observation(obs)
        assessment = assess_risk(corridor, obs, self.settings.thresholds)
        self.repo.save_assessment(assessment)
        self.metrics.put_metric(
            "CorridorRiskScore",
            assessment.score,
            "None",
            {"Corridor": corridor.corridor_id, "Source": "simulated"},
        )

        # Generate a clearly-labelled simulated 48h visibility projection so Trend charts respond visibly
        self._save_simulated_forecast_preview(corridor, obs, req.preset)

        alert, alert_reason = self._evaluate_and_dispatch_alert_with_reason(
            corridor, assessment, previous_assessment
        )

        self.record_audit(
            actor,
            role,
            "simulate_scenario",
            corridor.corridor_id,
            {
                "preset": req.preset,
                "visibility_m": vis,
                "score": assessment.score,
                "category": assessment.category.value,
                "alert_id": alert.alert_id if alert else None,
            },
        )
        return {
            "mode": "simulated",
            "preset": req.preset,
            "corridor_id": corridor.corridor_id,
            "assessment": assessment,
            "alert": alert,
            "alert_reason": alert_reason,
        }

    def load_full_demo_baseline(self, actor: str = "demo-user", role: str = "commuter") -> dict[str, Any]:
        """Populate every corridor with clearly labelled SIMULATED winter conditions
        for reliable offline / hackathon-hall demonstrations.
        """
        assignments = [
            ("yamuna-exp-noida-mathura", "clear"),
            ("nh44-delhi-panipat-ambala", "dense_fog"),
            ("agra-lucknow-west", "extreme_fog"),
            ("delhi-meerut-exp", "mist"),
            ("epe-kundli-palwal", "mist"),
            ("nh19-mathura-agra", "clear"),
        ]
        applied: list[dict[str, Any]] = []
        for corridor_id, preset in assignments:
            if self.repo.get_corridor(corridor_id):
                res = self.simulate_scenario(
                    SimulateScenarioRequest(corridor_id=corridor_id, preset=preset),
                    actor=actor,
                    role=role,
                )
                applied.append(
                    {
                        "corridor_id": corridor_id,
                        "preset": preset,
                        "score": res["assessment"].score,
                        "category": res["assessment"].category.value,
                        "alert_id": res["alert"].alert_id if res["alert"] else None,
                    }
                )
        self.last_sync_at = utc_now_iso()
        self.last_sync_status = "simulated_demo"
        return {"status": "simulated_demo_loaded", "synced_at": self.last_sync_at, "corridors": applied}

    def _save_simulated_forecast_preview(
        self, corridor: Corridor, obs: WeatherObservation, preset: str
    ) -> None:
        from datetime import timedelta

        base_dt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        base_vis = obs.visibility_m if obs.visibility_m is not None else 1000.0
        hourly_rows: list[dict[str, Any]] = []
        # 24h simulated past + 72h simulated forecast
        for offset in range(-24, 73):
            dt = base_dt + timedelta(hours=offset)
            hour_ist = (dt.hour * 60 + 330) // 60 % 24
            # Realistic diurnal radiation fog cycle: dips in 02:00-07:00 IST, lifts 11:00-17:00 IST
            if 2 <= hour_ist <= 7:
                factor = 0.55 if preset in ("dense_fog", "extreme_fog") else 0.72
            elif 11 <= hour_ist <= 17:
                factor = 1.9 if preset == "clear" else 2.2
            else:
                factor = 1.0
            vis = round(max(60.0, min(10000.0, base_vis * factor + (offset % 5) * 18)), 0)
            hum = min(100.0, max(35.0, (obs.relative_humidity_pct or 85.0) + (8 if 2 <= hour_ist <= 7 else -12)))
            temp = round((obs.temperature_c or 8.0) + (-2.5 if 2 <= hour_ist <= 7 else 5.5 if 12 <= hour_ist <= 16 else 0.0), 1)
            dew = round(temp - max(0.2, (100.0 - hum) / 6.0), 1)
            wmo = 45 if vis < 500 else 3 if vis < 1200 else 0
            hourly_rows.append(
                {
                    "timestamp": dt.isoformat().replace("+00:00", "Z"),
                    "data_type": DataSourceType.HISTORICAL.value if offset <= 0 else DataSourceType.FORECAST.value,
                    "visibility_m": vis,
                    "temperature_c": temp,
                    "dew_point_c": dew,
                    "relative_humidity_pct": round(hum, 0),
                    "precipitation_mm": obs.precipitation_mm or 0.0,
                    "wind_speed_kmh": obs.wind_speed_kmh or 3.0,
                    "weather_code": wmo,
                    "weather_label": describe_wmo_code(wmo),
                }
            )
        forecast = build_corridor_forecast(
            corridor=corridor,
            hourly_raw=hourly_rows,
            thresholds=self.settings.thresholds,
            provider="FogGuard Demo Simulator (diurnal pattern)",
            source=DataSourceType.SIMULATED,
            warning="Simulated forecast trajectory for demonstration — not live Open-Meteo output.",
        )
        self.repo.save_forecast(forecast)

    def _evaluate_and_dispatch_alert(
        self,
        corridor: Corridor,
        assessment: RiskAssessment,
        previous_assessment: Optional[RiskAssessment],
    ) -> Optional[AlertRecord]:
        alert, _ = self._evaluate_and_dispatch_alert_with_reason(
            corridor, assessment, previous_assessment
        )
        return alert

    def _evaluate_and_dispatch_alert_with_reason(
        self,
        corridor: Corridor,
        assessment: RiskAssessment,
        previous_assessment: Optional[RiskAssessment],
    ) -> tuple[Optional[AlertRecord], str]:
        recent_alerts = self.repo.list_alerts(corridor_id=corridor.corridor_id, limit=10)
        trigger, reason = should_trigger_alert(
            corridor=corridor,
            assessment=assessment,
            previous_assessment=previous_assessment,
            recent_alerts=recent_alerts,
            thresholds=self.settings.thresholds,
        )
        if not trigger:
            return None, reason

        subs = [
            s
            for s in self.repo.list_subscriptions(corridor_id=corridor.corridor_id)
            if s.active and CATEGORY_RANK[assessment.category] >= CATEGORY_RANK[s.min_category]
        ]
        emails = [s.user_email for s in subs]
        prev_cat = previous_assessment.category if previous_assessment else None
        alert = build_alert_record(corridor, assessment, prev_cat, channels=["in_app"])
        notify_res = self.notifier.publish_alert(alert, emails)
        alert.notification_channels = notify_res.get("channels", ["in_app"])
        self.repo.save_alert(alert)
        self.metrics.put_metric("AlertsTriggered", 1.0, dimensions={"Category": alert.risk_category.value})
        return alert, reason

    def add_custom_location(
        self,
        req: AddLocationRequest,
        actor: str = "user",
        role: str = "commuter",
    ) -> dict[str, Any]:
        slug = re.sub(r"[^a-z0-9]+", "-", req.name.lower()).strip("-") or "location"
        coord_tag = f"{req.latitude:.2f}-{req.longitude:.2f}".replace(".", "p").replace("-", "m")
        corridor_id = f"custom-{slug[:24]}-{coord_tag}"

        existing = self.repo.get_corridor(corridor_id)
        region_parts = [p for p in (req.admin1, req.country) if p]
        region_label = ", ".join(region_parts) if region_parts else "Custom location"

        if existing is None:
            corridor = Corridor(
                corridor_id=corridor_id,
                name=f"{req.name} ({req.country or 'Pinned'})",
                highway_code="PIN",
                region=region_label,
                start_city=req.name,
                end_city="Point check",
                length_km=0.0,
                center_lat=req.latitude,
                center_lon=req.longitude,
                coordinates=[[req.latitude, req.longitude]],
                historical_fog_index=0.5,
                monitoring_active=True,
                is_custom=True,
                notes=f"User-pinned location at {req.latitude:.4f}, {req.longitude:.4f}. Neutral 50/100 seasonal baseline prior.",
            )
            self.repo.save_corridor(corridor)
        else:
            corridor = existing

        # Attempt immediate live Open-Meteo fetch for the pinned coordinates
        live_error: Optional[str] = None
        alert_id: Optional[str] = None
        try:
            res = self.ingest_corridor_live(corridor)
            alert_id = res.get("alert_id")
        except Exception as exc:
            live_error = str(exc)
            # Ensure honest UNAVAILABLE assessment if live fetch failed
            if self.repo.get_latest_assessment(corridor.corridor_id) is None:
                obs = WeatherObservation(
                    corridor_id=corridor.corridor_id,
                    observed_at="",
                    fetched_at=utc_now_iso(),
                    source=DataSourceType.UNAVAILABLE,
                    provider="Open-Meteo (sync failed)",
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
                    warning=f"Could not fetch live Open-Meteo data for {req.name}: {exc}",
                )
                self.repo.save_observation(obs)
                self.repo.save_assessment(assess_risk(corridor, obs, self.settings.thresholds))

        asm = self.repo.get_latest_assessment(corridor.corridor_id)
        self.record_audit(
            actor,
            role,
            "add_custom_location",
            corridor.corridor_id,
            {"name": req.name, "lat": req.latitude, "lon": req.longitude, "live_error": live_error},
        )
        return {
            "corridor": corridor.model_dump(),
            "assessment": asm.model_dump() if asm else None,
            "live_error": live_error,
            "alert_id": alert_id,
            "already_existed": existing is not None,
        }

    def remove_custom_location(
        self,
        corridor_id: str,
        actor: str = "user",
        role: str = "commuter",
    ) -> bool:
        corridor = self.repo.get_corridor(corridor_id)
        if corridor is None:
            raise KeyError(f"Location not found: {corridor_id}")
        if not corridor.is_custom:
            raise ValueError("Built-in highway corridors cannot be deleted.")
        deleted = self.repo.delete_corridor(corridor_id)
        if deleted:
            self.record_audit(actor, role, "remove_custom_location", corridor_id)
        return deleted

    def acknowledge_alert(
        self,
        alert_id: str,
        actor: str,
        role: str,
        note: str = "",
    ) -> AlertRecord:
        alert = self.repo.get_alert(alert_id)
        if alert is None:
            raise KeyError(f"Alert not found: {alert_id}")
        alert.status = "acknowledged"
        alert.acknowledged_by = actor
        alert.acknowledged_at = utc_now_iso()
        alert.acknowledgement_note = note or "Acknowledged by monitoring authority."
        self.repo.save_alert(alert)
        self.record_audit(actor, role, "acknowledge_alert", alert_id, {"note": alert.acknowledgement_note})
        return alert

    def get_dashboard_summary(self) -> dict[str, Any]:
        corridors = self.repo.list_corridors()
        snapshots: list[dict[str, Any]] = []
        vis_values: list[float] = []
        dist = {"low": 0, "moderate": 0, "high": 0, "critical": 0}
        source_counts: dict[str, int] = {}

        for corridor in corridors:
            asm = self.repo.get_latest_assessment(corridor.corridor_id)
            fc = self.repo.get_forecast(corridor.corridor_id)
            if asm is None:
                continue
            dist[asm.category.value] = dist.get(asm.category.value, 0) + 1
            src = asm.source.value
            source_counts[src] = source_counts.get(src, 0) + 1
            if asm.observation.visibility_m is not None:
                vis_values.append(asm.observation.visibility_m)
            snapshots.append(
                {
                    "corridor": corridor.model_dump(),
                    "assessment": asm.model_dump(),
                    "trend": fc.trend if fc else "unavailable",
                    "trend_detail": fc.trend_detail if fc else "No forecast loaded.",
                }
            )

        snapshots.sort(key=lambda s: s["assessment"]["score"], reverse=True)
        alerts = self.repo.list_alerts(limit=100)
        active_alerts = [a for a in alerts if a.status == "active"]

        avg_vis = round(sum(vis_values) / len(vis_values), 0) if vis_values else None
        return {
            "total_corridors": len(corridors),
            "high_risk_corridors": dist["high"] + dist["critical"],
            "critical_corridors": dist["critical"],
            "average_visibility_m": avg_vis,
            "active_alerts_count": len(active_alerts),
            "total_alerts_count": len(alerts),
            "risk_distribution": dist,
            "source_breakdown": source_counts,
            "last_sync_at": self.last_sync_at,
            "last_sync_status": self.last_sync_status,
            "last_sync_errors": self.last_sync_errors,
            "cloud_mode": {
                "storage": self.repo.mode,
                "archive": self.object_store.mode,
                "notifier": self.notifier.mode,
                "metrics": self.metrics.mode,
            },
            "corridors": snapshots,
            "recent_alerts": [a.model_dump() for a in alerts[:10]],
        }
