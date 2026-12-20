<div align="center">

<img src="frontend/public/winter-hero.jpg" alt="FogGuard — foggy winter mountain expressway at twilight" width="100%" />

# FogGuard

**Intelligent Winter Road Visibility & Risk Alert System**

*See the Risk Before the Road Disappears.*

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18%20%2B%20TypeScript-61DAFB?style=flat-square&logo=react&logoColor=0b111b)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-Frost%20UI-38BDF8?style=flat-square&logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![AWS Powertools](https://img.shields.io/badge/AWS-Lambda%20Powertools-FF9900?style=flat-square&logo=amazonaws&logoColor=white)](https://docs.powertools.aws.dev/lambda/python/)
[![cfn-lint](https://img.shields.io/badge/cfn--lint-0%20errors-22c55e?style=flat-square)](infra/template.yaml)
[![Tests](https://img.shields.io/badge/pytest-16%20passed-22c55e?style=flat-square)](backend/tests/)
[![Open-Meteo](https://img.shields.io/badge/Data-Open--Meteo%20%7C%20OSRM%20%7C%20OSM-7dd3fc?style=flat-square)](https://open-meteo.com/)

[Features](#key-features) · [Architecture](#system-architecture) · [Quick Start](#quick-start) · [Risk Engine](#transparent-risk-engine-0100) · [AWS Integration](#aws-open-source--serverless-architecture) · [API](#rest-api-highlights) · [Demo Script](#hackathon-demo-script)

</div>

---

> **Advisory Disclaimer:** FogGuard is a prototype road-safety advisory platform. Risk scores (`0–100`) and visibility thresholds are provisional prototype indicators — **not** validated accident probabilities or official traffic-authority warnings.

## Why FogGuard?

Dense winter fog cuts highway visibility down to metres with little warning. City-level weather apps miss corridor-level fog pockets near rivers, canals, and open farmland — and black-box danger badges rarely explain *why* a road is risky or *how fresh* the reading is.

**FogGuard** turns live weather intelligence into clear, explainable road-safety decisions:

1. **What is the current visibility** along any monitored corridor or searched city?
2. **How risky are current conditions**, and which weather factors drive the score?
3. **Which highway stretch** between **A → B** has the worst fog?
4. **When is the safest 3-hour window** to depart in the next 24 hours?
5. **What precautions** should commuters take, and **which corridors** should authorities monitor first?

---

## Key Features

| Module | What It Does |
| --- | --- |
| **Interactive Overview Dashboard** | Frosted winter operations console with animated KPI counters, risk distribution bar, active source breakdown, live visibility trend chart, highest-risk corridor queue, and recent alerts. |
| **Global Location Search** | Search and pin **any city worldwide** via the keyless **Open-Meteo Geocoding API** — instantly fetches live visibility, risk score, and 7-day hourly forecast, and flies the map to the pin. |
| **A → B Route Fog Briefing** | Live debounced origin/destination autocomplete, **OSRM** road-snapped driving geometry (with honest straight-line fallback), **5-waypoint concurrent Open-Meteo sampling**, color-coded route stretches, and a **24h peak-risk chart highlighting the safest 3-hour departure window**. |
| **Live Risk Map (Zero API Key)** | Interactive **Leaflet** map over keyless **OpenStreetMap** tiles styled as a dark icy-twilight basemap. Color-codes routes (`Low` green, `Moderate` yellow, `High` orange, `Critical` red, `No data` slate grey dashed), with risk filters, tooltips, popups, and a collapsible desktop sidebar. |
| **Transparent Risk Engine (0–100)** | Configurable rule-based index with exact factor-by-factor point breakdowns, confidence/data-quality scoring, missing-field penalties, precautions, and preserved threshold snapshots. |
| **Forecast & Visibility Trends** | Combines `past_days=2` historical context and `forecast_days=7` hourly predictions with a clear divider line, worsening/improving/stable corridor classification, and daily min/avg/max rollups derived from hourly visibility. |
| **Automated Alert System** | Fires alerts when corridors cross configured thresholds, suppresses duplicate spam via configurable **cooldown logic**, permits immediate re-alerts on severity escalation (`high` → `critical`), and tracks subscriptions & history. |
| **Role-Based Authority Panel** | PBKDF2 + HMAC-SHA256 auth protecting authority actions: corridor priority queue, regional risk distribution, alert acknowledgement with operator notes, threshold configuration, and audit logging. |
| **Frost & Winter UI** | Arctic glacial glass cards, moody twilight highway hero banner, smooth motion transitions (respects `prefers-reduced-motion`), animated counters, and toggleable layered snowfall & rolling fog banks (`Frost atmosphere ON/OFF`). |

---

## System Architecture

```mermaid
flowchart LR
    subgraph External["Free, Keyless External APIs"]
        OM["Open-Meteo Forecast API<br/>(current + hourly + past_days=2)"]
        GEO["Open-Meteo Geocoding<br/>(global city lookup)"]
        OSRM["OSRM Public Router<br/>(driving route geometry)"]
        OSM["OpenStreetMap Tiles<br/>(dark frost CSS filter)"]
    end

    subgraph Frontend["Frontend — React + TypeScript"]
        UI["FogGuard Console<br/>(Vite · Tailwind · Leaflet · Recharts)"]
    end

    subgraph Backend["Backend — FastAPI / AWS Lambda"]
        API["REST API & RBAC<br/>(app/main.py)"]
        RISK["Risk Engine (0–100)<br/>(app/risk/engine.py)"]
        ROUTE["Route Briefing Planner<br/>(app/routing/planner.py)"]
        ALERT["Alert & Cooldown Engine<br/>(app/alerts/engine.py)"]
        PT["AWS Lambda Powertools<br/>(Logger · CloudWatch EMF · Tracer)"]
    end

    subgraph AWS["AWS Cloud Layer (infra/template.yaml)"]
        EB["EventBridge<br/>(15-min schedule)"]
        APIGW["API Gateway<br/>(HTTP API)"]
        DDB["DynamoDB<br/>(6 tables)"]
        S3["S3 Archive<br/>(90-day lifecycle)"]
        SNS["SNS Topic<br/>(email alerts)"]
        CW["CloudWatch<br/>(metrics & alarms)"]
    end

    UI --> OSM
    UI --> API
    UI -.->|"Prod via Mangum"| APIGW --> API
    EB -.-> API
    API --> OM
    API --> GEO
    API --> ROUTE --> OSRM
    ROUTE --> OM
    API --> RISK --> ALERT
    API --> PT --> CW
    API --> DDB
    API --> S3
    ALERT --> SNS
```

---

## Transparent Risk Engine (0–100)

Every assessment stores its source observation, exact factor points, confidence score, and active threshold snapshot.

| Factor | Max Points | Basis |
| --- | :---: | --- |
| **Visibility distance** | `60` | Provisional prototype bands: `>1000 m` lower · `500–1000 m` moderate · `200–500 m` high · `<200 m` very high |
| **Humidity & dew-point spread** | `14` | Relative humidity (`≥78%` / `≥88%` / `≥95%`) + narrow `T − Td` spread favoring radiation fog |
| **Precipitation** | `10` | Active drizzle, rain, or spray reducing braking and sight distance |
| **Weather condition (WMO)** | `8` | Fog (`45`/`48`), freezing rain/drizzle (`56`/`57`/`66`/`67`), or heavy precip codes |
| **Time of day (IST)** | `4` | Pre-dawn radiation-fog peak (`02:00–07:00 IST`) and night low-contrast window |
| **Seasonal corridor prior** | `4` | Illustrative prototype baseline (`0.72–0.88` on built-in fog corridors; neutral `0.50` on custom pins) |

- **Missing fields never get invented:** unavailable inputs contribute `0` points and reduce the **confidence %** and **data quality** label (`high`, `medium`, `low`, `degraded`).
- **Stale-data protection:** if Open-Meteo fails during a refresh, FogGuard retains the last known observation with its exact age and an explicit `STALE` warning.

---

## AWS Open-Source & Serverless Architecture

FogGuard cleanly separates **what runs locally today** from **what deploys to an AWS account**:

| Component | Status | Implementation |
| --- | --- | --- |
| **`aws-lambda-powertools` `3.42.1`** | **Active locally & in Lambda** | Structured JSON `Logger`, spec-compliant **CloudWatch EMF** `Metrics`, X-Ray compatible `Tracer`, and typed `EventBridgeEvent` Lambda handlers ([observability.py](backend/app/observability.py)). Live output available at `GET /api/telemetry`. |
| **`boto3` / `botocore` `1.45.5`** | **Installed & unit-tested** | Real `DynamoDBRepository`, `S3ObjectStore`, `SNSNotifier`, and `CloudWatchMetricsPublisher` adapters ([aws_adapter.py](backend/app/storage/aws_adapter.py)), verified with `botocore.stub.Stubber`. |
| **`cfn-lint` `1.64.0`** | **Validated (`0 errors`)** | Validates [infra/template.yaml](infra/template.yaml) (API Gateway HTTP API, Lambda, 6 DynamoDB tables, encrypted S3 bucket w/ 90-day lifecycle, SNS topic, EventBridge 15-min rule, CloudWatch error alarm). |
| **Live AWS Cloud Account** | **Ready to deploy** | Defaults to `STORAGE_BACKEND=local` (`local_mock` JSON adapters) with zero credentials needed. Deploy via [infra/deploy.md](infra/deploy.md) and set `STORAGE_BACKEND=aws` to switch live. |

---

## Honest Data Provenance

Every card, map segment, chart point, and alert displays a source badge:

- **`Live model`** — Real Open-Meteo API response (gridded numerical weather model estimate, *not* a physical roadside transmissometer).
- **`Forecast`** — Forward hourly Open-Meteo forecast (daily min/avg/max visibility is computed client/backend-side because Open-Meteo has no native `&daily=visibility`).
- **`Historical`** — Recent past-model context (`past_days=2`).
- **`Simulated`** — Clearly labelled demo scenario presets used only in scripted/demo mode.
- **`Stale`** — Last cached observation shown with age and warning after an API failure.
- **`Unavailable`** — Shown honestly before initial sync or when a field/API is missing.

---

## Quick Start

### Prerequisites
- **Python 3.12+** (tested on 3.13)
- **Node.js 20+** & npm

### 1. Backend (FastAPI — port `8000`)

```bash
git clone https://github.com/s4nskrut1/Fogguard.git
cd Fogguard/backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- Interactive Swagger docs: `http://localhost:8000/docs`
- Live AWS Powertools CloudWatch EMF telemetry: `http://localhost:8000/api/telemetry`

### 2. Frontend (React + Vite — port `5173`)

```bash
cd Fogguard/frontend
npm install
npm run dev
```

Open **`http://localhost:5173`** and click **Sync live weather** in the top bar.

> **Custom ports / deployment:** Set `VITE_API_BASE_URL` on the frontend and `CORS_ORIGINS` on the backend. Copy [.env.example](.env.example) to `backend/.env` to customize thresholds, cooldowns, passwords, or AWS resource names.

### Demo Accounts

| Role | Email | Default Password (env-overridable) | Permissions |
| --- | --- | --- | --- |
| **Authority** | `authority@fogguard.demo` | `Authority@2026` | Acknowledge alerts, edit thresholds, inspect audit logs |
| **Commuter** | `commuter@fogguard.demo` | `Commuter@2026` | Monitor corridors, search locations, plan routes, subscribe to alerts |

---

## Hackathon Demo Script

Run the automated **Low → High → Alert → Cooldown Suppression → Authority Ack → Audit Log** CLI walkthrough:

```bash
cd backend
python scripts/run_demo_scenario.py
```

And run the full test suite + AWS template validation:

```bash
cd backend
pytest                                   # 16 passed (risk, weather, alerts, routing, Powertools EMF, boto3 Stubber)
cfn-lint ../infra/template.yaml          # 0 errors, 0 warnings
```

---

## REST API Highlights

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Health check & active `cloud_mode` adapters |
| `GET` | `/api/telemetry` | Live AWS Powertools package versions, CloudWatch EMF envelopes & structured logs |
| `GET` | `/api/dashboard` | KPIs, risk distribution, source breakdown, corridor snapshots, recent alerts |
| `POST` | `/api/weather/sync` | Fetch live Open-Meteo data across all corridors, score risk, archive & trigger alerts |
| `GET` | `/api/locations/search?q=...` | Global city search (Open-Meteo Geocoding API) |
| `POST` / `DELETE` | `/api/locations` | Pin or remove custom monitored locations |
| `POST` | `/api/routes/plan` | A → B route fog briefing (OSRM + 5-waypoint risk + safest 3-hour window) |
| `GET` | `/api/forecasts/{id}` | Past + 7-day hourly visibility series & derived daily summaries |
| `GET` / `POST` | `/api/alerts` · `/{id}/acknowledge` | Alert history & RBAC-protected authority acknowledgement |
| `POST` | `/api/demo/simulate` | Trigger clearly labelled simulated deterioration scenarios |

Full spec: [docs/API.md](docs/API.md)

---

## Project Structure

```text
Fogguard/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI REST endpoints & RBAC
│   │   ├── config.py            # Env settings & provisional risk thresholds
│   │   ├── auth.py              # PBKDF2 hashing, HMAC-SHA256 tokens, RBAC guards
│   │   ├── corridors.py         # 6 Northern India winter-fog highway corridors
│   │   ├── observability.py     # AWS Lambda Powertools (Logger, EMF Metrics, Tracer)
│   │   ├── weather/             # Open-Meteo Forecast & Geocoding clients
│   │   ├── risk/                # Transparent 0–100 scoring engine
│   │   ├── routing/             # OSRM driving router + 5-waypoint departure advisor
│   │   ├── forecast/            # Historical vs forecast trend & daily aggregator
│   │   ├── alerts/              # Threshold crossing, cooldown & escalation engine
│   │   ├── storage/             # Local fallback + real boto3 DynamoDB/S3/SNS/CW adapters
│   │   ├── services/            # End-to-end monitoring orchestration
│   │   └── lambda_handlers/     # API Gateway, EventBridge ingest, score & forecast Lambdas
│   ├── scripts/run_demo_scenario.py
│   └── tests/                   # 16 pytest tests incl. botocore Stubber & Powertools EMF
├── frontend/
│   ├── public/winter-hero.jpg   # Atmospheric winter highway banner
│   └── src/
│       ├── components/          # Layout, RiskMap, RouteMap, LocationSearch, TrendChart, WinterAtmosphere
│       ├── pages/               # Overview, LiveRiskMap, RoutePlanner, Weather, Forecast, Alerts, Authority, Settings
│       ├── api/client.ts        # Typed API client with env-based VITE_API_BASE_URL
│       └── hooks/useAuth.ts
├── infra/
│   ├── template.yaml            # cfn-lint verified AWS SAM / CloudFormation stack
│   └── deploy.md                # Step-by-step AWS deployment guide
├── docs/                        # ARCHITECTURE.md · API.md · DATABASE_SCHEMA.md · HACKATHON_PITCH.md
├── .env.example
└── .gitignore
```

---

## Documentation

- [System Architecture](docs/ARCHITECTURE.md)
- [REST API Reference](docs/API.md)
- [DynamoDB & S3 Schema](docs/DATABASE_SCHEMA.md)
- [AWS Deployment Guide](infra/deploy.md)
- [Hackathon Pitch & Presentation Guide](docs/HACKATHON_PITCH.md)

## Limitations & Roadmap

- **Current limitations:** Open-Meteo visibility is a gridded weather-model estimate (not physical roadside fog sensors); risk weights are provisional prototype values; local mode uses file-backed storage until `infra/template.yaml` is deployed to AWS.
- **Future scope:** IoT roadside transmissometer & CCTV fog-density feeds, calibration against multi-year highway incident datasets, geofenced mobile push notifications, and real-time VMS highway sign integrations.

---

<div align="center">

Built with care for safer winter roads · **FogGuard**

</div>
