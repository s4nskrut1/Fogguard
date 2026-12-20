"""AWS Lambda handler returning 3-7 day forecast trend rollups."""

from __future__ import annotations

import json

from app.runtime import build_monitor_service


def handler(event, context):
    service = build_monitor_service()
    items = []
    for corridor in service.repo.list_corridors():
        fc = service.repo.get_forecast(corridor.corridor_id)
        if fc:
            items.append(
                {
                    "corridor_id": fc.corridor_id,
                    "corridor_name": fc.corridor_name,
                    "trend": fc.trend,
                    "trend_detail": fc.trend_detail,
                    "source": fc.source.value,
                }
            )
    return {"statusCode": 200, "body": json.dumps({"forecasts": items})}
