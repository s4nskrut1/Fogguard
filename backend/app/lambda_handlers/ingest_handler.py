"""EventBridge-scheduled AWS Lambda handler using AWS Lambda Powertools."""

from __future__ import annotations

import json

from aws_lambda_powertools.utilities.data_classes import EventBridgeEvent, event_source

from app.observability import logger, tracer
from app.runtime import build_monitor_service


@logger.inject_lambda_context(clear_state=True)
@tracer.capture_lambda_handler
@event_source(data_class=EventBridgeEvent)
def handler(event: EventBridgeEvent, context):
    logger.info(
        "FogGuard scheduled ingest triggered",
        extra={"source": event.source, "detail_type": event.detail_type},
    )
    service = build_monitor_service()
    summary = service.sync_all_corridors(actor="eventbridge-schedule", role="system")
    return {
        "statusCode": 200 if summary["status"] != "failed" else 502,
        "body": json.dumps(summary),
    }
