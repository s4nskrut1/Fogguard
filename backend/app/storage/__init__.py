"""Abstract storage, object archive, notification, and metrics interfaces.

Allows seamless switching between local demonstration adapters (no AWS
credentials required) and real AWS boto3 adapters (DynamoDB, S3, SNS, CloudWatch).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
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


class Repository(ABC):
    mode: str  # "local_mock" or "aws_dynamodb"

    @abstractmethod
    def seed_corridors(self, corridors: list[Corridor]) -> None: ...

    @abstractmethod
    def list_corridors(self) -> list[Corridor]: ...

    @abstractmethod
    def get_corridor(self, corridor_id: str) -> Optional[Corridor]: ...

    @abstractmethod
    def save_corridor(self, corridor: Corridor) -> None: ...

    @abstractmethod
    def delete_corridor(self, corridor_id: str) -> bool: ...

    @abstractmethod
    def save_observation(self, obs: WeatherObservation) -> None: ...

    @abstractmethod
    def get_latest_observation(self, corridor_id: str) -> Optional[WeatherObservation]: ...

    @abstractmethod
    def list_observation_history(self, corridor_id: str, limit: int = 48) -> list[WeatherObservation]: ...

    @abstractmethod
    def save_assessment(self, assessment: RiskAssessment) -> None: ...

    @abstractmethod
    def get_latest_assessment(self, corridor_id: str) -> Optional[RiskAssessment]: ...

    @abstractmethod
    def list_assessment_history(self, corridor_id: str, limit: int = 48) -> list[RiskAssessment]: ...

    @abstractmethod
    def save_forecast(self, forecast: CorridorForecast) -> None: ...

    @abstractmethod
    def get_forecast(self, corridor_id: str) -> Optional[CorridorForecast]: ...

    @abstractmethod
    def save_alert(self, alert: AlertRecord) -> None: ...

    @abstractmethod
    def list_alerts(self, corridor_id: Optional[str] = None, limit: int = 100) -> list[AlertRecord]: ...

    @abstractmethod
    def get_alert(self, alert_id: str) -> Optional[AlertRecord]: ...

    @abstractmethod
    def save_subscription(self, sub: Subscription) -> None: ...

    @abstractmethod
    def list_subscriptions(self, corridor_id: Optional[str] = None) -> list[Subscription]: ...

    @abstractmethod
    def delete_subscription(self, subscription_id: str) -> bool: ...

    @abstractmethod
    def save_audit_log(self, entry: AuditLogEntry) -> None: ...

    @abstractmethod
    def list_audit_logs(self, limit: int = 100) -> list[AuditLogEntry]: ...


class ObjectStore(ABC):
    mode: str  # "local_archive" or "aws_s3"

    @abstractmethod
    def put_json(self, key: str, payload: dict[str, Any]) -> str: ...

    @abstractmethod
    def list_keys(self, prefix: str = "", limit: int = 25) -> list[str]: ...


class Notifier(ABC):
    mode: str  # "local_mock" or "aws_sns"

    @abstractmethod
    def publish_alert(
        self,
        alert: AlertRecord,
        subscriber_emails: list[str],
    ) -> dict[str, Any]: ...


class MetricsPublisher(ABC):
    mode: str  # "local_log" or "aws_cloudwatch"

    @abstractmethod
    def put_metric(self, name: str, value: float, unit: str = "Count", dimensions: Optional[dict[str, str]] = None) -> None: ...
