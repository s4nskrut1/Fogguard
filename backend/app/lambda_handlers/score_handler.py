"""On-demand AWS Lambda handler using AWS Lambda Powertools."""

from __future__ import annotations

import json

from app.observability import logger, tracer
from app.runtime import build_monitor_service


@logger.inject_lambda_context(clear_state=True)
@tracer.capture_lambda_handler
def handler(event, context):
    corridor_id = (event or {}).get("corridor_id")
    if not corridor_id:
        return {"statusCode": 400, "body": json.dumps({"error": "corridor_id is required"})}
    logger.info("On-demand corridor risk scoring", extra={"corridor_id": corridor_id})
    service = build_monitor_service()
    corridor = service.repo.get_corridor(corridor_id)
    if corridor is None:
        return {"statusCode": 404, "body": json.dumps({"error": f"Unknown corridor: {corridor_id}"})}
    result = service.ingest_corridor_live(corridor)
    return {"statusCode": 200, "body": json.dumps(result)}
