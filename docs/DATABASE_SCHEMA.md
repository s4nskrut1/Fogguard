# FogGuard Database Schema (Amazon DynamoDB & S3)

## DynamoDB Tables (`PAY_PER_REQUEST`)

| Table Name | Partition Key | Sort Key | Stored Attributes |
| --- | --- | --- | --- |
| `fogguard-corridors-<stage>` | `corridor_id` (`S`) | — | Highway code, name, region, polyline coordinates, length, historical fog index, notes, plus `FORECAST#<id>` rollup items |
| `fogguard-observations-<stage>` | `corridor_id` (`S`) | `sk` (`observed_at` ISO UTC) | Visibility (m), temperature, dew point, humidity, precipitation, wind speed, WMO code, source, freshness, `raw_ref` S3 URI |
| `fogguard-assessments-<stage>` | `corridor_id` (`S`) | `sk` (`assessed_at` ISO UTC) | Score (0–100), category, factor breakdown array, precautions, confidence, data quality, embedded observation snapshot, thresholds snapshot |
| `fogguard-alerts-<stage>` | `alert_id` (`S`) | — | Corridor, score, category, previous category, visibility, triggering conditions, status (`active`/`acknowledged`), actor/note/timestamp |
| `fogguard-subscriptions-<stage>` | `subscription_id` (`S`) | — | User email, name, `corridor_id`, minimum risk category, channel, delivery mode |
| `fogguard-audit-logs-<stage>` | `log_id` (`S`) | — | Timestamp, actor, role, action, resource, details map |

> **Numeric handling:** Python `float` values are recursively converted to `Decimal` before `put_item` and restored to `float`/`int` on reads in `backend/app/storage/aws_adapter.py`.

## S3 Bucket Key Layout

```text
s3://fogguard-archive-<account>-<region>-<stage>/
├── raw-weather/<corridor_id>/<fetched_at>.json          # Raw Open-Meteo API payload (90-day lifecycle expiry)
└── simulated-scenarios/<corridor_id>/<timestamp>.json   # Archived demo scenario payloads (explicitly separated)
```
