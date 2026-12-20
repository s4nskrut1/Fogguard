"""Local JSON-backed mock adapters for running FogGuard without AWS credentials.

All responses and health checks explicitly report mode='local_mock' so users
never confuse local fallback storage with deployed AWS services.
"""

from __future__ import annotations

import json
import logging
import threading
from pathlib import Path
from typing import Any, Optional

from app.models import (
    AlertRecord,
    AuditLogEntry,
    Corridor,
    CorridorForecast,
    RiskAssessment,
    Subscription,
    WeatherObservation,
)
from app.storage import MetricsPublisher, Notifier, ObjectStore, Repository

logger = logging.getLogger(__name__)


class LocalRepository(Repository):
    mode = "local_mock"

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.data_dir / "fogguard_local_state.json"
        self._lock = threading.RLock()
        self._state: dict[str, Any] = {
            "corridors": {},
            "observations": {},      # corridor_id -> list[dict]
            "assessments": {},       # corridor_id -> list[dict]
            "forecasts": {},         # corridor_id -> dict
            "alerts": [],            # list[dict]
            "subscriptions": [],     # list[dict]
            "audit_logs": [],        # list[dict]
        }
        self._load()

    def _load(self) -> None:
        with self._lock:
            if self.state_file.exists():
                try:
                    loaded = json.loads(self.state_file.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        self._state.update(loaded)
                except Exception as exc:
                    logger.warning("Failed to load local state %s: %s", self.state_file, exc)

    def _persist(self) -> None:
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._state, indent=2), encoding="utf-8")
        tmp.replace(self.state_file)

    def seed_corridors(self, corridors: list[Corridor]) -> None:
        with self._lock:
            for c in corridors:
                self._state["corridors"][c.corridor_id] = c.model_dump()
            self._persist()

    def list_corridors(self) -> list[Corridor]:
        with self._lock:
            return [Corridor(**v) for v in self._state["corridors"].values()]

    def get_corridor(self, corridor_id: str) -> Optional[Corridor]:
        with self._lock:
            raw = self._state["corridors"].get(corridor_id)
            return Corridor(**raw) if raw else None

    def save_corridor(self, corridor: Corridor) -> None:
        with self._lock:
            self._state["corridors"][corridor.corridor_id] = corridor.model_dump()
            self._persist()

    def delete_corridor(self, corridor_id: str) -> bool:
        with self._lock:
            if corridor_id not in self._state["corridors"]:
                return False
            del self._state["corridors"][corridor_id]
            self._state["observations"].pop(corridor_id, None)
            self._state["assessments"].pop(corridor_id, None)
            self._state["forecasts"].pop(corridor_id, None)
            self._persist()
            return True

    def save_observation(self, obs: WeatherObservation) -> None:
        with self._lock:
            bucket = self._state["observations"].setdefault(obs.corridor_id, [])
            bucket.append(obs.model_dump())
            # Keep bounded history locally
            if len(bucket) > 120:
                self._state["observations"][obs.corridor_id] = bucket[-120:]
            self._persist()

    def get_latest_observation(self, corridor_id: str) -> Optional[WeatherObservation]:
        with self._lock:
            bucket = self._state["observations"].get(corridor_id) or []
            return WeatherObservation(**bucket[-1]) if bucket else None

    def list_observation_history(self, corridor_id: str, limit: int = 48) -> list[WeatherObservation]:
        with self._lock:
            bucket = self._state["observations"].get(corridor_id) or []
            return [WeatherObservation(**x) for x in bucket[-limit:]]

    def save_assessment(self, assessment: RiskAssessment) -> None:
        with self._lock:
            bucket = self._state["assessments"].setdefault(assessment.corridor_id, [])
            bucket.append(assessment.model_dump())
            if len(bucket) > 120:
                self._state["assessments"][assessment.corridor_id] = bucket[-120:]
            self._persist()

    def get_latest_assessment(self, corridor_id: str) -> Optional[RiskAssessment]:
        with self._lock:
            bucket = self._state["assessments"].get(corridor_id) or []
            return RiskAssessment(**bucket[-1]) if bucket else None

    def list_assessment_history(self, corridor_id: str, limit: int = 48) -> list[RiskAssessment]:
        with self._lock:
            bucket = self._state["assessments"].get(corridor_id) or []
            return [RiskAssessment(**x) for x in bucket[-limit:]]

    def save_forecast(self, forecast: CorridorForecast) -> None:
        with self._lock:
            self._state["forecasts"][forecast.corridor_id] = forecast.model_dump()
            self._persist()

    def get_forecast(self, corridor_id: str) -> Optional[CorridorForecast]:
        with self._lock:
            raw = self._state["forecasts"].get(corridor_id)
            return CorridorForecast(**raw) if raw else None

    def save_alert(self, alert: AlertRecord) -> None:
        with self._lock:
            alerts: list[dict[str, Any]] = self._state["alerts"]
            for idx, existing in enumerate(alerts):
                if existing.get("alert_id") == alert.alert_id:
                    alerts[idx] = alert.model_dump()
                    self._persist()
                    return
            alerts.insert(0, alert.model_dump())
            if len(alerts) > 500:
                self._state["alerts"] = alerts[:500]
            self._persist()

    def list_alerts(self, corridor_id: Optional[str] = None, limit: int = 100) -> list[AlertRecord]:
        with self._lock:
            alerts = [AlertRecord(**x) for x in self._state["alerts"]]
            if corridor_id:
                alerts = [a for a in alerts if a.corridor_id == corridor_id]
            alerts.sort(key=lambda a: a.created_at, reverse=True)
            return alerts[:limit]

    def get_alert(self, alert_id: str) -> Optional[AlertRecord]:
        with self._lock:
            for item in self._state["alerts"]:
                if item.get("alert_id") == alert_id:
                    return AlertRecord(**item)
            return None

    def save_subscription(self, sub: Subscription) -> None:
        with self._lock:
            self._state["subscriptions"].insert(0, sub.model_dump())
            self._persist()

    def list_subscriptions(self, corridor_id: Optional[str] = None) -> list[Subscription]:
        with self._lock:
            subs = [Subscription(**x) for x in self._state["subscriptions"]]
            if corridor_id:
                subs = [s for s in subs if s.corridor_id == corridor_id]
            return subs

    def delete_subscription(self, subscription_id: str) -> bool:
        with self._lock:
            subs = self._state["subscriptions"]
            before = len(subs)
            self._state["subscriptions"] = [s for s in subs if s.get("subscription_id") != subscription_id]
            if len(self._state["subscriptions"]) != before:
                self._persist()
                return True
            return False

    def save_audit_log(self, entry: AuditLogEntry) -> None:
        with self._lock:
            self._state["audit_logs"].insert(0, entry.model_dump())
            if len(self._state["audit_logs"]) > 500:
                self._state["audit_logs"] = self._state["audit_logs"][:500]
            self._persist()

    def list_audit_logs(self, limit: int = 100) -> list[AuditLogEntry]:
        with self._lock:
            return [AuditLogEntry(**x) for x in self._state["audit_logs"][:limit]]


class LocalObjectStore(ObjectStore):
    mode = "local_archive"

    def __init__(self, archive_dir: Path) -> None:
        self.archive_dir = archive_dir / "s3_archive_mock"
        self.archive_dir.mkdir(parents=True, exist_ok=True)

    def put_json(self, key: str, payload: dict[str, Any]) -> str:
        safe_key = key.lstrip("/").replace("..", "")
        target = self.archive_dir / safe_key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return f"local://{safe_key}"

    def list_keys(self, prefix: str = "", limit: int = 25) -> list[str]:
        keys: list[str] = []
        base = self.archive_dir
        for path in sorted(base.rglob("*.json"), reverse=True):
            rel = path.relative_to(base).as_posix()
            if not prefix or rel.startswith(prefix):
                keys.append(rel)
            if len(keys) >= limit:
                break
        return keys


class LocalNotifier(Notifier):
    mode = "local_mock"

    def __init__(self, data_dir: Path) -> None:
        self.log_file = data_dir / "notifications_mock.jsonl"
        data_dir.mkdir(parents=True, exist_ok=True)

    def publish_alert(
        self,
        alert: AlertRecord,
        subscriber_emails: list[str],
    ) -> dict[str, Any]:
        record = {
            "mode": self.mode,
            "alert_id": alert.alert_id,
            "corridor_id": alert.corridor_id,
            "category": alert.risk_category.value,
            "score": alert.risk_score,
            "recipients": subscriber_emails,
            "note": "Recorded locally (configure AWS SNS_ALERT_TOPIC_ARN for live email dispatch).",
        }
        with self.log_file.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
        logger.info("Local mock notification logged for alert %s (%d recipients)", alert.alert_id, len(subscriber_emails))
        return {"delivered": False, "mode": self.mode, "channels": ["in_app", "mock_sns_log"]}


class LocalMetricsPublisher(MetricsPublisher):
    mode = "local_log"

    def __init__(self) -> None:
        self.recent: list[dict[str, Any]] = []

    def put_metric(
        self,
        name: str,
        value: float,
        unit: str = "Count",
        dimensions: Optional[dict[str, str]] = None,
    ) -> None:
        self.recent.append({"name": name, "value": value, "unit": unit, "dimensions": dimensions or {}})
        if len(self.recent) > 200:
            self.recent = self.recent[-200:]
