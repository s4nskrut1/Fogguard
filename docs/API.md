# FogGuard REST API Reference

Base URL (local): `http://localhost:8000`
Interactive OpenAPI docs: `http://localhost:8000/docs`

## System & Auth

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Health check, active `cloud_mode` adapters, last sync status, recent archive keys |
| `POST` | `/api/auth/login` | Public | Authenticate demo commuter/authority account, returns signed bearer token |
| `GET` | `/api/auth/me` | Bearer | Return authenticated user profile & role |

## Dashboard, Corridors & Weather

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/dashboard` | Public | Aggregated KPIs, risk distribution, source breakdown, corridor snapshots, recent alerts |
| `GET` | `/api/corridors` | Public | List corridors with optional `?region=...&risk=high` filters |
| `GET` | `/api/corridors/{corridor_id}` | Public | Full corridor detail, latest assessment, observation/assessment history, forecast, alerts |
| `POST` | `/api/weather/sync` | Public / Bearer | Fetch live Open-Meteo data across all corridors, score risk, archive raw JSON, run alert engine |
| `GET` | `/api/forecasts` | Public | Summary trends and derived daily min/avg/max visibility across all corridors |
| `GET` | `/api/forecasts/{corridor_id}` | Public | Detailed hourly past+forecast series and daily summaries |
| `GET` | `/api/locations/search?q=...` | Public | Global place search via Open-Meteo Geocoding API (no key required) |
| `POST` | `/api/locations` | Public / Bearer | Pin a searched location and fetch live Open-Meteo weather & risk score |
| `DELETE` | `/api/locations/{corridor_id}` | Public / Bearer | Remove a user-pinned custom location (built-in corridors protected) |
| `POST` | `/api/routes/plan` | Public / Bearer | A→B route fog briefing (OSRM driving geometry + 5-waypoint Open-Meteo risk + safest 3-hour departure window) |

## Alerts, Subscriptions & Authority Actions

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/alerts` | Public | Alert history with optional `?corridor_id=...&status=active` |
| `POST` | `/api/alerts/{alert_id}/acknowledge` | **Authority** | Acknowledge an alert with an optional operator note (logged in audit trail) |
| `GET` | `/api/subscriptions` | Public | List corridor alert subscriptions |
| `POST` | `/api/subscriptions` | Public | Subscribe email to a corridor above a minimum risk category |
| `DELETE` | `/api/subscriptions/{subscription_id}` | Public | Remove a subscription |
| `GET` | `/api/settings/thresholds` | Public | Read active prototype visibility & alert thresholds |
| `PUT` | `/api/settings/thresholds` | **Authority** | Update thresholds (`high < moderate < low`) and alert cooldown |
| `GET` | `/api/audit-logs` | **Authority** | Read recent audit log entries |

## Demonstration Mode

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/demo/presets` | Public | List simulation presets (`clear`, `mist`, `dense_fog`, `extreme_fog`, `freezing_rain`) |
| `POST` | `/api/demo/load-baseline` | Public / Bearer | Populate all corridors with clearly labelled `SIMULATED` winter scenarios |
| `POST` | `/api/demo/simulate` | Public / Bearer | Inject a simulated reading (or `preset: "reset_live"`), recalculate risk, trigger alert if crossed |
