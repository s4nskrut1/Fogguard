"""Tests for active AWS open-source integrations: Powertools EMF + boto3 Stubber."""

from pathlib import Path

import boto3
from botocore.stub import Stubber
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import AlertRecord, DataSourceType, RiskCategory
from app.observability import PowertoolsMetricsPublisher
from app.storage.aws_adapter import S3ObjectStore, SNSNotifier


def test_powertools_emits_valid_cloudwatch_emf_envelope(tmp_path: Path):
    pub = PowertoolsMetricsPublisher(namespace="FogGuard/Test")
    pub.put_metric("CorridorRiskScore", 68.5, "None", {"Corridor": "yamuna-exp-noida-mathura"})
    assert len(pub.recent) == 1

    app = create_app(settings=Settings(local_data_dir=tmp_path))
    client = TestClient(app)
    res = client.get("/api/telemetry")
    assert res.status_code == 200
    body = res.json()
    assert body["aws_open_source"]["packages"]["aws_lambda_powertools"] != "not_installed"
    assert body["aws_open_source"]["packages"]["boto3"] != "not_installed"
    assert body["emf_count_buffered"] >= 1
    emf = body["recent_emf_metrics"][0]
    assert "_aws" in emf
    assert emf["_aws"]["CloudWatchMetrics"][0]["Namespace"] == "FogGuard/Test"
    assert emf["CorridorRiskScore"] == [68.5]


def test_boto3_s3_and_sns_adapters_with_botocore_stubber():
    s3_client = boto3.client("s3", region_name="ap-south-1")
    with Stubber(s3_client) as stub:
        stub.add_response("put_object", {"ETag": '"abc123"'})
        store = S3ObjectStore(
            Settings(s3_archive_bucket="fogguard-test-bucket"),
            s3_client=s3_client,
        )
        uri = store.put_json("raw-weather/test.json", {"visibility_m": 250})
        assert uri == "s3://fogguard-test-bucket/raw-weather/test.json"

    sns_client = boto3.client("sns", region_name="ap-south-1")
    with Stubber(sns_client) as stub:
        stub.add_response("publish", {"MessageId": "msg-001"})
        notifier = SNSNotifier(
            Settings(sns_alert_topic_arn="arn:aws:sns:ap-south-1:123456789012:fogguard-alerts"),
            sns_client=sns_client,
        )
        alert = AlertRecord(
            alert_id="alt-stub-1",
            corridor_id="yamuna-exp-noida-mathura",
            corridor_name="Yamuna Expressway",
            region="NCR",
            created_at="2026-12-20T12:00:00Z",
            risk_score=76.0,
            risk_category=RiskCategory.CRITICAL,
            visibility_m=110.0,
            source=DataSourceType.SIMULATED,
            triggering_conditions=["Visibility distance: 110 m"],
            precaution="Avoid non-essential travel.",
        )
        out = notifier.publish_alert(alert, ["ops@example.com"])
        assert out["delivered"] is True
        assert out["message_id"] == "msg-001"
