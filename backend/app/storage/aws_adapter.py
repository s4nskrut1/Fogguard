"""Real AWS boto3 adapters for DynamoDB, S3, SNS, and CloudWatch.

Imports boto3 lazily so local development works without AWS packages or
credentials. Activated when STORAGE_BACKEND=aws in environment variables.
"""

from __future__ import annotations

import json
import logging
from decimal import Decimal
from typing import Any, Optional

from app.config import Settings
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


def _to_dynamodb(value: Any) -> Any:
    """Recursively convert floats to Decimal for boto3 DynamoDB compatibility."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamodb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamodb(v) for v in value]
    return value


def _from_dynamodb(value: Any) -> Any:
    """Recursively convert DynamoDB Decimals back to float/int."""
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {k: _from_dynamodb(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb(v) for v in value]
    return value


class DynamoDBRepository(Repository):
    mode = "aws_dynamodb"

    def __init__(self, settings: Settings, dynamodb_resource: Any = None) -> None:
        if dynamodb_resource is None:
            import boto3  # type: ignore

            dynamodb_resource = boto3.resource("dynamodb", region_name=settings.aws_region)
        self._ddb = dynamodb_resource
        self.corridors_table = self._ddb.Table(settings.ddb_corridors_table)
        self.observations_table = self._ddb.Table(settings.ddb_observations_table)
        self.assessments_table = self._ddb.Table(settings.ddb_assessments_table)
        self.alerts_table = self._ddb.Table(settings.ddb_alerts_table)
        self.subscriptions_table = self._ddb.Table(settings.ddb_subscriptions_table)
        self.audit_table = self._ddb.Table(settings.ddb_audit_table)

    def seed_corridors(self, corridors: list[Corridor]) -> None:
        for c in corridors:
            self.corridors_table.put_item(Item=_to_dynamodb(c.model_dump()))

    def list_corridors(self) -> list[Corridor]:
        resp = self.corridors_table.scan()
        return [Corridor(**_from_dynamodb(item)) for item in resp.get("Items", [])]

    def get_corridor(self, corridor_id: str) -> Optional[Corridor]:
        resp = self.corridors_table.get_item(Key={"corridor_id": corridor_id})
        item = resp.get("Item")
        return Corridor(**_from_dynamodb(item)) if item else None

    def save_corridor(self, corridor: Corridor) -> None:
        self.corridors_table.put_item(Item=_to_dynamodb(corridor.model_dump()))

    def delete_corridor(self, corridor_id: str) -> bool:
        self.corridors_table.delete_item(Key={"corridor_id": corridor_id})
        return True

    def save_observation(self, obs: WeatherObservation) -> None:
        item = obs.model_dump()
        item["sk"] = obs.observed_at
        self.observations_table.put_item(Item=_to_dynamodb(item))

    def get_latest_observation(self, corridor_id: str) -> Optional[WeatherObservation]:
        history = self.list_observation_history(corridor_id, limit=1)
        return history[-1] if history else None

    def list_observation_history(self, corridor_id: str, limit: int = 48) -> list[WeatherObservation]:
        from boto3.dynamodb.conditions import Key  # type: ignore

        resp = self.observations_table.query(
            KeyConditionExpression=Key("corridor_id").eq(corridor_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        items = [_from_dynamodb(x) for x in resp.get("Items", [])]
        items.reverse()
        return [WeatherObservation(**{k: v for k, v in x.items() if k != "sk"}) for x in items]

    def save_assessment(self, assessment: RiskAssessment) -> None:
        item = assessment.model_dump()
        item["sk"] = assessment.assessed_at
        self.assessments_table.put_item(Item=_to_dynamodb(item))

    def get_latest_assessment(self, corridor_id: str) -> Optional[RiskAssessment]:
        history = self.list_assessment_history(corridor_id, limit=1)
        return history[-1] if history else None

    def list_assessment_history(self, corridor_id: str, limit: int = 48) -> list[RiskAssessment]:
        from boto3.dynamodb.conditions import Key  # type: ignore

        resp = self.assessments_table.query(
            KeyConditionExpression=Key("corridor_id").eq(corridor_id),
            ScanIndexForward=False,
            Limit=limit,
        )
        items = [_from_dynamodb(x) for x in resp.get("Items", [])]
        items.reverse()
        return [RiskAssessment(**{k: v for k, v in x.items() if k != "sk"}) for x in items]

    def save_forecast(self, forecast: CorridorForecast) -> None:
        # Forecasts are stored in corridors table under a dedicated meta record key
        # to minimize table sprawl while keeping DynamoDB schema simple.
        item = {
            "corridor_id": f"FORECAST#{forecast.corridor_id}",
            "forecast_payload": forecast.model_dump(),
        }
        self.corridors_table.put_item(Item=_to_dynamodb(item))

    def get_forecast(self, corridor_id: str) -> Optional[CorridorForecast]:
        resp = self.corridors_table.get_item(Key={"corridor_id": f"FORECAST#{corridor_id}"})
        item = resp.get("Item")
        if not item or "forecast_payload" not in item:
            return None
        return CorridorForecast(**_from_dynamodb(item["forecast_payload"]))

    def save_alert(self, alert: AlertRecord) -> None:
        self.alerts_table.put_item(Item=_to_dynamodb(alert.model_dump()))

    def list_alerts(self, corridor_id: Optional[str] = None, limit: int = 100) -> list[AlertRecord]:
        resp = self.alerts_table.scan(Limit=max(limit * 2, 100))
        items = [AlertRecord(**_from_dynamodb(x)) for x in resp.get("Items", [])]
        if corridor_id:
            items = [a for a in items if a.corridor_id == corridor_id]
        items.sort(key=lambda a: a.created_at, reverse=True)
        return items[:limit]

    def get_alert(self, alert_id: str) -> Optional[AlertRecord]:
        resp = self.alerts_table.get_item(Key={"alert_id": alert_id})
        item = resp.get("Item")
        return AlertRecord(**_from_dynamodb(item)) if item else None

    def save_subscription(self, sub: Subscription) -> None:
        self.subscriptions_table.put_item(Item=_to_dynamodb(sub.model_dump()))

    def list_subscriptions(self, corridor_id: Optional[str] = None) -> list[Subscription]:
        resp = self.subscriptions_table.scan()
        items = [Subscription(**_from_dynamodb(x)) for x in resp.get("Items", [])]
        if corridor_id:
            items = [s for s in items if s.corridor_id == corridor_id]
        return items

    def delete_subscription(self, subscription_id: str) -> bool:
        self.subscriptions_table.delete_item(Key={"subscription_id": subscription_id})
        return True

    def save_audit_log(self, entry: AuditLogEntry) -> None:
        self.audit_table.put_item(Item=_to_dynamodb(entry.model_dump()))

    def list_audit_logs(self, limit: int = 100) -> list[AuditLogEntry]:
        resp = self.audit_table.scan(Limit=max(limit, 100))
        items = [AuditLogEntry(**_from_dynamodb(x)) for x in resp.get("Items", [])]
        items.sort(key=lambda l: l.timestamp, reverse=True)
        return items[:limit]


class S3ObjectStore(ObjectStore):
    mode = "aws_s3"

    def __init__(self, settings: Settings, s3_client: Any = None) -> None:
        if not settings.s3_archive_bucket:
            raise ValueError("S3_ARCHIVE_BUCKET must be set when STORAGE_BACKEND=aws")
        if s3_client is None:
            import boto3  # type: ignore

            s3_client = boto3.client("s3", region_name=settings.aws_region)
        self.bucket = settings.s3_archive_bucket
        self._s3 = s3_client

    def put_json(self, key: str, payload: dict[str, Any]) -> str:
        clean_key = key.lstrip("/")
        self._s3.put_object(
            Bucket=self.bucket,
            Key=clean_key,
            Body=json.dumps(payload).encode("utf-8"),
            ContentType="application/json",
        )
        return f"s3://{self.bucket}/{clean_key}"

    def list_keys(self, prefix: str = "", limit: int = 25) -> list[str]:
        resp = self._s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix, MaxKeys=limit)
        return [obj["Key"] for obj in resp.get("Contents", [])]


class SNSNotifier(Notifier):
    mode = "aws_sns"

    def __init__(self, settings: Settings, sns_client: Any = None) -> None:
        if not settings.sns_alert_topic_arn:
            raise ValueError("SNS_ALERT_TOPIC_ARN must be set when using SNSNotifier")
        if sns_client is None:
            import boto3  # type: ignore

            sns_client = boto3.client("sns", region_name=settings.aws_region)
        self.topic_arn = settings.sns_alert_topic_arn
        self._sns = sns_client

    def publish_alert(
        self,
        alert: AlertRecord,
        subscriber_emails: list[str],
    ) -> dict[str, Any]:
        subject = f"[FogGuard {alert.risk_category.value.upper()}] {alert.corridor_name}"
        vis_str = f"{alert.visibility_m:.0f} m" if alert.visibility_m is not None else "Unavailable"
        message = (
            f"FogGuard Road-Visibility Advisory\n"
            f"Corridor: {alert.corridor_name} ({alert.region})\n"
            f"Risk Level: {alert.risk_category.value.upper()} ({alert.risk_score:.1f}/100)\n"
            f"Visibility: {vis_str}\n"
            f"Source: {alert.source.value}\n"
            f"Conditions:\n- " + "\n- ".join(alert.triggering_conditions) + "\n\n"
            f"Recommended Precaution: {alert.precaution}\n"
            f"Timestamp: {alert.created_at}\n\n"
            f"Note: Advisory prototype alert — follow official traffic authority guidance."
        )
        resp = self._sns.publish(
            TopicArn=self.topic_arn,
            Subject=subject[:100],
            Message=message,
            MessageAttributes={
                "corridor_id": {"DataType": "String", "StringValue": alert.corridor_id},
                "risk_category": {"DataType": "String", "StringValue": alert.risk_category.value},
            },
        )
        return {
            "delivered": True,
            "mode": self.mode,
            "message_id": resp.get("MessageId"),
            "channels": ["in_app", "aws_sns"],
        }


class CloudWatchMetricsPublisher(MetricsPublisher):
    mode = "aws_cloudwatch"

    def __init__(self, settings: Settings, cw_client: Any = None) -> None:
        if cw_client is None:
            import boto3  # type: ignore

            cw_client = boto3.client("cloudwatch", region_name=settings.aws_region)
        self.namespace = settings.cloudwatch_namespace
        self._cw = cw_client

    def put_metric(
        self,
        name: str,
        value: float,
        unit: str = "Count",
        dimensions: Optional[dict[str, str]] = None,
    ) -> None:
        dims = [{"Name": k, "Value": v} for k, v in (dimensions or {}).items()]
        try:
            self._cw.put_metric_data(
                Namespace=self.namespace,
                MetricData=[{"MetricName": name, "Value": value, "Unit": unit, "Dimensions": dims}],
            )
        except Exception as exc:
            logger.warning("CloudWatch put_metric failed for %s: %s", name, exc)
