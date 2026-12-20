"""Runtime factory wiring FogGuardMonitorService to local or AWS adapters."""

from __future__ import annotations

from typing import Optional

from app.config import Settings, get_settings
from app.observability import PowertoolsMetricsPublisher
from app.services.monitor import FogGuardMonitorService
from app.storage.aws_adapter import (
    CloudWatchMetricsPublisher,
    DynamoDBRepository,
    S3ObjectStore,
    SNSNotifier,
)
from app.storage.local_adapter import (
    LocalNotifier,
    LocalObjectStore,
    LocalRepository,
)
from app.weather import WeatherProvider
from app.weather.open_meteo import OpenMeteoClient


def build_monitor_service(
    settings: Optional[Settings] = None,
    weather_provider: Optional[WeatherProvider] = None,
) -> FogGuardMonitorService:
    cfg = settings or get_settings()
    provider = weather_provider or OpenMeteoClient(cfg)

    if cfg.storage_backend == "aws":
        repo = DynamoDBRepository(cfg)
        obj_store = S3ObjectStore(cfg)
        notifier = SNSNotifier(cfg) if cfg.sns_alert_topic_arn else LocalNotifier(cfg.local_data_dir)
        metrics = CloudWatchMetricsPublisher(cfg)
    else:
        repo = LocalRepository(cfg.local_data_dir)
        obj_store = LocalObjectStore(cfg.local_data_dir)
        notifier = LocalNotifier(cfg.local_data_dir)
        metrics = PowertoolsMetricsPublisher(namespace=cfg.cloudwatch_namespace)

    service = FogGuardMonitorService(
        settings=cfg,
        repo=repo,
        object_store=obj_store,
        notifier=notifier,
        metrics=metrics,
        weather_provider=provider,
    )
    service.ensure_seeded()
    return service
