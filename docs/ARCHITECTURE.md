# FogGuard System Architecture

FogGuard is structured around clean adapter interfaces so the **exact same business logic** (Open-Meteo ingestion, transparent rule-based risk scoring, forecast analysis, alert cooldown/deduplication, and audit logging) runs both locally without AWS credentials and serverlessly on AWS.

## Architecture Diagram

```mermaid
flowchart LR
    subgraph Sources["External Data Sources"]
        OM["Open-Meteo Forecast API<br/>(current + hourly + past_days=2)"]
        OSM["OpenStreetMap / CartoDB<br/>Corridor Basemap Tiles"]
    end

    subgraph Schedule["AWS Automation"]
        EB["Amazon EventBridge<br/>(every 15 min)"]
    end

    subgraph Compute["AWS Lambda"]
        ING["Ingest Lambda<br/>(ingest_handler.py)"]
        API["API Lambda<br/>(FastAPI via Mangum)"]
        SCR["Score Lambda<br/>(score_handler.py)"]
    end

    subgraph Data["Persistence & Archive"]
        DDB["Amazon DynamoDB<br/>(6 pay-per-request tables)"]
        S3["Amazon S3<br/>(raw JSON archive & reports)"]
    end

    subgraph Notify["Alerting & Observability"]
        SNS["Amazon SNS<br/>(email & topic fan-out)"]
        CW["Amazon CloudWatch<br/>(logs, metrics, error alarms)"]
    end

    subgraph Client["Frontend (React + TS)"]
        APIGW["Amazon API Gateway<br/>(HTTP API)"]
        UI["FogGuard Web Console<br/>(Leaflet + Recharts + Tailwind)"]
    end

    EB --> ING
    OM --> ING
    ING --> DDB
    ING --> S3
    ING --> SNS
    ING --> CW
    SCR --> DDB
    UI --> APIGW
    UI --> OSM
    APIGW --> API
    API --> DDB
    API --> S3
    API --> SNS
    API --> CW
```

## Service Responsibilities

| AWS Service | Responsibility in FogGuard | Code Implementation |
| --- | --- | --- |
| **Amazon API Gateway** | Exposes HTTPS REST endpoints with CORS to the React frontend | `infra/template.yaml` (`FogGuardHttpApi`) |
| **AWS Lambda** | Runs FastAPI routes, scheduled weather ingestion, on-demand scoring, and forecast rollups | `backend/app/lambda_handlers/*.py` |
| **Amazon DynamoDB** | Stores corridors, weather observations, risk assessments, alerts, subscriptions, and audit logs | `backend/app/storage/aws_adapter.py` (`DynamoDBRepository`) |
| **Amazon S3** | Archives raw Open-Meteo payloads and simulated scenario snapshots with 90-day lifecycle expiry | `backend/app/storage/aws_adapter.py` (`S3ObjectStore`) |
| **Amazon SNS** | Dispatches threshold-crossing advisory alerts to subscribed emails/topics | `backend/app/storage/aws_adapter.py` (`SNSNotifier`) |
| **Amazon EventBridge** | Triggers periodic weather ingestion and corridor risk reassessment every 15 minutes | `infra/template.yaml` (`ScheduledIngest`) |
| **Amazon CloudWatch** | Collects Lambda logs, custom risk/error metrics, and triggers error alarms | `backend/app/storage/aws_adapter.py` (`CloudWatchMetricsPublisher`) |

## Local Development Fallback & AWS Open-Source Runtime

When `STORAGE_BACKEND=local` (the default), FogGuard still runs real **AWS open-source software** directly in its active path:

- **`aws-lambda-powertools`** (`backend/app/observability.py`): `Logger` for structured JSON events, `Metrics` emitting genuine **Amazon CloudWatch EMF** envelopes (`mode="aws_powertools_emf"`), `Tracer` (X-Ray compatible, disabled locally), and `EventBridgeEvent` in Lambda handlers.
- **`boto3` / `botocore`**: real AWS SDK adapters exercised in unit tests via `botocore.stub.Stubber`.
- **`cfn-lint`**: validates `infra/template.yaml` against AWS CloudFormation/SAM specifications.

Persistence and email dispatch use clearly labelled local adapters in `backend/app/storage/local_adapter.py`:

- `LocalRepository` (`mode="local_mock"`): JSON file storage under `backend/data/fogguard_local_state.json`.
- `LocalObjectStore` (`mode="local_archive"`): Archives JSON payloads under `backend/data/s3_archive_mock/`.
- `LocalNotifier` (`mode="local_mock"`): Appends notification records to `backend/data/notifications_mock.jsonl`.

The `/api/health`, `/api/telemetry`, and `/api/dashboard` endpoints explicitly expose `cloud_mode` and active Powertools EMF output so operators and judges always see what runs locally versus in a deployed AWS account.
