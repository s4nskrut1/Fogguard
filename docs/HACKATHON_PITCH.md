# FogGuard — Hackathon Presentation & Pitch Guide

**Project Name:** FogGuard  
**Tagline:** *See the Risk Before the Road Disappears.*  
**Core Concept:** *From Weather Intelligence to Road Safety Alerts.*

## Abstract

Dense winter fog regularly reduces visibility below safe stopping distances across major expressways, creating hazardous conditions for commuters and straining highway monitoring teams. **FogGuard** is an advisory road-visibility monitoring and alerting platform built on live Open-Meteo weather intelligence, geographically grounded road corridors, a transparent rule-based risk engine, and an AWS serverless architecture. It distinguishes live, forecast, historical, simulated, and stale observations explicitly so decision-makers always understand data provenance.

## Problem Statement

1. Commuters typically check city-level weather forecasts that hide sharp corridor-level visibility drops near rivers, canals, and open farmland.
2. Black-box risk indicators fail to explain *why* a stretch of highway is marked dangerous or how fresh the underlying observation is.
3. Uncoordinated alerts lead to fatigue from duplicate notifications when conditions remain unchanged.

## Proposed Solution

FogGuard delivers an end-to-end advisory pipeline:
- **Verified Weather Ingestion:** Fetches Open-Meteo current and hourly model variables (`visibility`, `temperature_2m`, `dew_point_2m`, `relative_humidity_2m`, `precipitation`, `wind_speed_10m`, `weather_code`) with retries, missing-field handling, and stale-data warnings.
- **Transparent Risk Scoring (0–100):** Combines provisional visibility thresholds (`>1000 m`, `500–1000 m`, `200–500 m`, `<200 m`) with humidity/dew-point spread, precipitation, WMO codes, IST time-of-day window, and a seasonal corridor baseline. Every score lists exact point contributions and a confidence/data-quality indicator.
- **Interactive Geographic Map:** Color-codes six major Northern India winter-fog corridors using Leaflet + OpenStreetMap with corridor filtering and inspection drawers.
- **Automated Alerts with Cooldown Logic:** Fires alerts when thresholds are crossed, suppresses duplicates inside the configurable cooldown window, and permits immediate escalation re-alerts (`high` → `critical`).
- **Role-Based Authority Panel:** Enables highway control operators to prioritize corridors, acknowledge alerts with audit notes, and tune thresholds.
- **AWS Serverless Integration:** Complete SAM template integrating API Gateway, Lambda, DynamoDB, S3, SNS, EventBridge, and CloudWatch — with an explicit local mock adapter mode for credential-free development.

## 3–5 Minute Live Demo Script

1. **Overview (0:30):** Open the FogGuard dashboard. Highlight the KPIs, data-source badges (`LIVE` vs `SIMULATED` vs `UNAVAILABLE`), and cloud adapter status indicator.
2. **Live Weather & Sync (0:30):** Click **Sync live weather** (or **Load demo baseline** if conference Wi-Fi is restricted). Point out explicit source labelling and Open-Meteo model disclaimer.
3. **Interactive Risk Map (0:45):** Switch to **Live Risk Map**. Filter by risk level, click **NH-44 Grand Trunk** or **Yamuna Expressway**, and inspect the visibility reading and factor breakdown.
4. **Explain the Score (0:30):** Walk through the transparent factor bar chart (`Visibility distance`, `Humidity & dew-point spread`, `WMO condition`, `Time of day IST`). Emphasize it is an advisory prototype index, not a validated accident probability.
5. **Forecast & Trends (0:30):** Open **Forecast & Trends**. Show the historical-to-forecast divider line and derived daily minimum visibility table (explaining Open-Meteo does not provide native daily visibility aggregates).
6. **Trigger Visibility Deterioration (0:45):** Use the **Demo Scenario Bar** to switch **Yamuna Expressway** from `Clear` (Low risk) → `Dense fog` (High risk) or `Extreme fog` (Critical risk). Watch the score recalculate, map route turn orange/red, and an automated alert fire in real time!
7. **Authority Acknowledgement (0:45):** Sign in as `authority@fogguard.demo`, open **Authority Panel**, acknowledge the new alert with a dispatch note, and show the recorded event in **Alert History** and **Audit Logs**.
8. **AWS Architecture (0:30):** Briefly summarize `infra/template.yaml` (EventBridge → Lambda → DynamoDB/S3/SNS/CloudWatch → API Gateway).

## Novelty & Differentiation

- **Honest provenance everywhere:** Every reading, chart point, and alert carries its exact source (`LIVE`, `FORECAST`, `HISTORICAL`, `SIMULATED`, `STALE`, or `UNAVAILABLE`).
- **Explainable scoring with confidence:** Zero opaque ML claims; every point is traceable to a named weather variable and configurable threshold snapshot.
- **Built-in offline hackathon reliability:** Full 8-step scenario works deterministically without relying on live weather cooperation.

## Limitations & Future Scope

- **Limitations:** Open-Meteo visibility is a gridded model estimate rather than roadside physical transmissometer data. Risk thresholds and weights are provisional prototype values, not validated highway-safety standards or accident probability predictions.
- **Future Scope:** Ingest IoT roadside visibility/fog sensors and CCTV fog-density estimates; calibrate corridor weights against historical traffic-incident datasets; add geofenced mobile push notifications and regional VMS sign integrations.
