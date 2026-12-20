# FogGuard — Intelligent Winter Road Visibility & Risk Alert System

> **See the Risk Before the Road Disappears.**  
> *From Weather Intelligence to Road Safety Alerts.*

FogGuard is an end-to-end advisory road-safety monitoring platform built for winter fog conditions. It combines **live Open-Meteo weather intelligence**, **geographically grounded highway corridors**, a **transparent rule-based risk engine (0–100)**, **Leaflet corridor mapping**, **3–7 day forecast trend analysis**, **automated cooldown-protected alerts**, and **AWS serverless infrastructure** (API Gateway, Lambda, DynamoDB, S3, SNS, EventBridge, CloudWatch).

> **Advisory Disclaimer:** FogGuard is a prototype advisory system. Risk scores (0–100) and visibility thresholds are provisional prototype indicators, **not** validated accident probabilities or official traffic-authority warnings.

---

## Project Structure

```text
fogguard/
├── backend/                # Python FastAPI backend + AWS Lambda handlers + risk/alert/forecast engines
│   ├── app/
│   │   ├── main.py         # REST API endpoints & RBAC
│   │   ├── config.py       # Env-driven settings & provisional risk thresholds
│   │   ├── corridors.py    # 6 geographically grounded Northern India winter-fog corridors
│   │   ├── weather/        # Verified Open-Meteo client (retries, missing-field & freshness checks)
│   │   ├── risk/           # Transparent factor-by-factor risk engine (0–100)
│   │   ├── alerts/         # Threshold crossing, cooldown & escalation deduplication
│   │   ├── forecast/       # Historical vs forecast trend analysis & daily rollups
│   │   ├── storage/        # Local mock adapters + real AWS boto3 adapters (DynamoDB/S3/SNS/CW)
│   │   └── lambda_handlers/# Serverless entrypoints (api, ingest, score, forecast)
│   ├── scripts/
│   │   └── run_demo_scenario.py # CLI walkthrough: Low -> High -> Alert -> Authority Ack
│   └── tests/              # Comprehensive pytest suite
├── frontend/               # React + TypeScript + Vite + Tailwind + Leaflet + Recharts
├── infra/
│   ├── template.yaml       # Complete AWS SAM / CloudFormation template
│   └── deploy.md           # Deployment instructions
├── docs/                   # Architecture, API reference, DB schema, Hackathon pitch guide
└── .env.example
```

---

## Quick Start (Local Mode — No AWS Credentials Needed)

### 1. Start the Backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Open Swagger docs at `http://localhost:8000/docs`. By default `STORAGE_BACKEND=local` runs clearly labelled local mock adapters (`local_mock`, `local_archive`) persisted under `backend/data/`.

### 2. Start the Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

### 3. Run the Demo Credentials

| Role | Email | Default Password (env-overridable) |
| --- | --- | --- |
| **Authority** (acknowledge alerts, tune thresholds, audit logs) | `authority@fogguard.demo` | `Authority@2026` |
| **Commuter** (view dashboard, subscribe to corridors) | `commuter@fogguard.demo` | `Commuter@2026` |

> **Offline / Sunny-day Demo:** Click **Load demo baseline** inside the app to populate all 6 corridors with clearly labelled `SIMULATED` winter fog scenarios, or use the interactive **Demo Scenario Bar** to push any corridor from `Clear` → `Dense fog` → `Extreme fog` and watch the alert & authority workflow end-to-end.

---

## Run Tests & CLI Demo Script

```bash
cd backend
pytest
python scripts/run_demo_scenario.py
```

---

## Data Source Verification & Honesty

FogGuard integrates the **Open-Meteo Forecast API** (`https://api.open-meteo.com/v1/forecast`) using verified parameters:
- `current`: `temperature_2m`, `relative_humidity_2m`, `dew_point_2m`, `precipitation`, `weather_code`, `wind_speed_10m`, `visibility`, `is_day`
- `hourly`: same core series with `past_days=2` and `forecast_days=7`
- Because Open-Meteo does **not** expose daily visibility aggregates under `&daily=`, daily min/avg/max summaries are explicitly computed from hourly visibility forecasts.
- **Global location search** uses the keyless Open-Meteo Geocoding API (`https://geocoding-api.open-meteo.com/v1/search`).
- **A→B route fog briefing** snaps driving paths via the keyless OSRM public router (`https://router.project-osrm.org`) and falls back transparently to a straight-line estimate if unreachable.
- **Interactive maps** use keyless OpenStreetMap raster tiles styled dark with CSS (no CARTO/Mapbox API key required).
- If a live request fails, FogGuard preserves the last known observation with its age and an explicit `STALE` warning (never fabricating live readings).

---

## AWS Open-Source & Cloud Integration

### Active Right Now (Local Runtime — No AWS Account Needed)
- **`aws-lambda-powertools`** (official AWS open-source library):
  - `Logger` — structured JSON operational logs across API & Lambda handlers.
  - `Metrics` — emits spec-compliant **Amazon CloudWatch Embedded Metric Format (EMF)** envelopes on every corridor sync, risk score, alert, and route briefing (viewable live via `GET /api/telemetry` and the **Settings** page).
  - `Tracer` — AWS X-Ray compatible tracing decorators (`POWERTOOLS_TRACE_DISABLED=1` locally).
  - `utilities.data_classes.EventBridgeEvent` — typed EventBridge trigger parsing in Lambda handlers.
- **`boto3` / `botocore`** — real AWS SDK adapters (`DynamoDBRepository`, `S3ObjectStore`, `SNSNotifier`, `CloudWatchMetricsPublisher`), tested with `botocore.stub.Stubber`.
- **`cfn-lint`** — official AWS CloudFormation/SAM template linter validating [infra/template.yaml](infra/template.yaml).

### Optional Live AWS Cloud Deployment
See [infra/deploy.md](infra/deploy.md) and [infra/template.yaml](infra/template.yaml) to deploy **API Gateway, Lambda, DynamoDB, S3, SNS, EventBridge, and CloudWatch** into your AWS account (`STORAGE_BACKEND=aws`). Additional documentation:
- [Architecture](docs/ARCHITECTURE.md)
- [REST API Reference](docs/API.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Hackathon Presentation & Pitch Guide](docs/HACKATHON_PITCH.md)
