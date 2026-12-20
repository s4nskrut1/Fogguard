"""FogGuard FastAPI REST backend.

Serves both local development and containerized/Mangum AWS Lambda deployments.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import asdict
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware

from app.auth import (
    create_token,
    get_demo_users,
    get_optional_user,
    require_authority,
    require_user,
    verify_password,
)
from app.config import Settings, get_settings
from app.models import (
    AcknowledgeAlertRequest,
    AddLocationRequest,
    AuthResponse,
    AuthUser,
    LoginRequest,
    RoutePlanRequest,
    SimulateScenarioRequest,
    Subscription,
    SubscriptionCreateRequest,
    ThresholdUpdateRequest,
    utc_now_iso,
)
from app.observability import get_telemetry_snapshot, log_event
from app.routing.planner import plan_route_briefing
from app.runtime import build_monitor_service
from app.services.monitor import SIMULATION_PRESETS, FogGuardMonitorService
from app.weather.geocoding import GeocodingError, OpenMeteoGeocoder

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)


def create_app(
    settings: Optional[Settings] = None,
    service: Optional[FogGuardMonitorService] = None,
) -> FastAPI:
    cfg = settings or get_settings()
    monitor = service or build_monitor_service(cfg)

    app = FastAPI(
        title="FogGuard API",
        description=(
            "Intelligent Winter Road Visibility & Risk Alert System. "
            "Advisory prototype backend integrating Open-Meteo, transparent risk scoring, "
            "alert cooldown logic, and AWS serverless adapters."
        ),
        version="1.0.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.settings = cfg
    app.state.monitor = monitor
    app.state.geocoder = OpenMeteoGeocoder()

    def get_monitor() -> FogGuardMonitorService:
        return app.state.monitor

    def get_geocoder() -> OpenMeteoGeocoder:
        return app.state.geocoder

    # ------------------------------------------------------------------
    # Health & System Status
    # ------------------------------------------------------------------
    @app.get("/api/health", tags=["System"])
    def health(svc: FogGuardMonitorService = Depends(get_monitor)):
        return {
            "status": "ok",
            "app": cfg.app_name,
            "environment": cfg.environment,
            "cloud_mode": {
                "storage": svc.repo.mode,
                "archive": svc.object_store.mode,
                "notifier": svc.notifier.mode,
                "metrics": svc.metrics.mode,
            },
            "last_sync_at": svc.last_sync_at,
            "last_sync_status": svc.last_sync_status,
            "archive_keys_recent": svc.object_store.list_keys(limit=5),
            "timestamp": utc_now_iso(),
        }

    @app.get("/api/telemetry", tags=["System"])
    def telemetry(svc: FogGuardMonitorService = Depends(get_monitor)):
        snap = get_telemetry_snapshot()
        snap["metrics_adapter_mode"] = svc.metrics.mode
        return snap

    # ------------------------------------------------------------------
    # Authentication (Demo Commuter & Authority Accounts + RBAC)
    # ------------------------------------------------------------------
    @app.post("/api/auth/login", response_model=AuthResponse, tags=["Auth"])
    def login(payload: LoginRequest, svc: FogGuardMonitorService = Depends(get_monitor)):
        demo_users = get_demo_users(cfg)
        record = demo_users.get(payload.email.strip().lower())
        if not record or not verify_password(payload.password, record["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        user = AuthUser(email=record["email"], name=record["name"], role=record["role"])
        token, exp = create_token(user, cfg.auth_secret_key, cfg.auth_token_ttl_minutes)
        svc.record_audit(user.email, user.role.value, "login", "auth")
        return AuthResponse(token=token, user=user, expires_at=exp)

    @app.get("/api/auth/me", response_model=AuthUser, tags=["Auth"])
    def me(user: AuthUser = Depends(require_user)):
        return user

    # ------------------------------------------------------------------
    # Dashboard & Corridors
    # ------------------------------------------------------------------
    @app.get("/api/dashboard", tags=["Dashboard"])
    def dashboard(svc: FogGuardMonitorService = Depends(get_monitor)):
        return svc.get_dashboard_summary()

    @app.get("/api/corridors", tags=["Corridors"])
    def list_corridors(
        region: Optional[str] = Query(default=None),
        risk: Optional[str] = Query(default=None),
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        items = []
        for corridor in svc.repo.list_corridors():
            if region and region != "all" and corridor.region != region:
                continue
            asm = svc.repo.get_latest_assessment(corridor.corridor_id)
            fc = svc.repo.get_forecast(corridor.corridor_id)
            if risk and risk != "all" and (asm is None or asm.category.value != risk):
                continue
            items.append(
                {
                    "corridor": corridor.model_dump(),
                    "assessment": asm.model_dump() if asm else None,
                    "trend": fc.trend if fc else "unavailable",
                    "trend_detail": fc.trend_detail if fc else "No forecast loaded.",
                }
            )
        items.sort(key=lambda x: x["assessment"]["score"] if x["assessment"] else -1, reverse=True)
        return {"count": len(items), "corridors": items}

    @app.get("/api/corridors/{corridor_id}", tags=["Corridors"])
    def get_corridor_detail(corridor_id: str, svc: FogGuardMonitorService = Depends(get_monitor)):
        corridor = svc.repo.get_corridor(corridor_id)
        if corridor is None:
            raise HTTPException(status_code=404, detail="Corridor not found")
        return {
            "corridor": corridor.model_dump(),
            "assessment": (asm.model_dump() if (asm := svc.repo.get_latest_assessment(corridor_id)) else None),
            "observation_history": [o.model_dump() for o in svc.repo.list_observation_history(corridor_id, 48)],
            "assessment_history": [
                {"assessed_at": a.assessed_at, "score": a.score, "category": a.category.value, "source": a.source.value}
                for a in svc.repo.list_assessment_history(corridor_id, 48)
            ],
            "forecast": (fc.model_dump() if (fc := svc.repo.get_forecast(corridor_id)) else None),
            "alerts": [a.model_dump() for a in svc.repo.list_alerts(corridor_id=corridor_id, limit=25)],
        }

    # ------------------------------------------------------------------
    # Global Location Search & Custom Pinned Locations (Open-Meteo Geocoding)
    # ------------------------------------------------------------------
    @app.get("/api/locations/search", tags=["Locations"])
    def search_locations(
        q: str = Query(..., min_length=2, max_length=100),
        count: int = Query(default=6, ge=1, le=10),
        geocoder: OpenMeteoGeocoder = Depends(get_geocoder),
    ):
        try:
            results = geocoder.search(q, count=count)
            return {
                "query": q,
                "provider": "Open-Meteo Geocoding API",
                "results": [r.model_dump() for r in results],
            }
        except GeocodingError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    @app.post("/api/locations", status_code=201, tags=["Locations"])
    def add_location(
        payload: AddLocationRequest,
        svc: FogGuardMonitorService = Depends(get_monitor),
        user: Optional[AuthUser] = Depends(get_optional_user),
    ):
        actor = user.email if user else "anonymous-ui"
        role = user.role.value if user else "viewer"
        return svc.add_custom_location(payload, actor=actor, role=role)

    @app.delete("/api/locations/{corridor_id}", tags=["Locations"])
    def delete_location(
        corridor_id: str,
        svc: FogGuardMonitorService = Depends(get_monitor),
        user: Optional[AuthUser] = Depends(get_optional_user),
    ):
        actor = user.email if user else "anonymous-ui"
        role = user.role.value if user else "viewer"
        try:
            deleted = svc.remove_custom_location(corridor_id, actor=actor, role=role)
            return {"deleted": deleted, "corridor_id": corridor_id}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    # ------------------------------------------------------------------
    # A->B Route Fog Briefing & Safest Departure Window
    # ------------------------------------------------------------------
    @app.post("/api/routes/plan", tags=["Routes"])
    def plan_route(
        payload: RoutePlanRequest,
        svc: FogGuardMonitorService = Depends(get_monitor),
        user: Optional[AuthUser] = Depends(get_optional_user),
    ):
        briefing = plan_route_briefing(
            req=payload,
            weather_provider=svc.weather_provider,
            thresholds=svc.settings.thresholds,
        )
        actor = user.email if user else "anonymous-ui"
        role = user.role.value if user else "viewer"
        svc.record_audit(
            actor,
            role,
            "plan_route_briefing",
            f"{payload.origin_name} -> {payload.dest_name}",
            {
                "distance_km": briefing.distance_km,
                "geometry_source": briefing.geometry_source,
                "overall_risk": briefing.overall_risk_score,
            },
        )
        svc.metrics.put_metric(
            "RouteBriefingsPlanned",
            1.0,
            "Count",
            {"Geometry": briefing.geometry_source},
        )
        log_event(
            "route_briefing_planned",
            origin=payload.origin_name,
            destination=payload.dest_name,
            distance_km=briefing.distance_km,
            overall_risk=briefing.overall_risk_score,
            geometry_source=briefing.geometry_source,
        )
        return briefing.model_dump()

    # ------------------------------------------------------------------
    # Weather Sync & Forecasts
    # ------------------------------------------------------------------
    @app.post("/api/weather/sync", tags=["Weather"])
    def sync_weather(
        svc: FogGuardMonitorService = Depends(get_monitor),
        user: Optional[AuthUser] = Depends(get_optional_user),
    ):
        actor = user.email if user else "anonymous-ui"
        role = user.role.value if user else "viewer"
        return svc.sync_all_corridors(actor=actor, role=role)

    @app.get("/api/forecasts", tags=["Forecasts"])
    def list_forecasts(svc: FogGuardMonitorService = Depends(get_monitor)):
        summaries = []
        for corridor in svc.repo.list_corridors():
            fc = svc.repo.get_forecast(corridor.corridor_id)
            if fc:
                summaries.append(
                    {
                        "corridor_id": fc.corridor_id,
                        "corridor_name": fc.corridor_name,
                        "region": fc.region,
                        "source": fc.source.value,
                        "provider": fc.provider,
                        "trend": fc.trend,
                        "trend_detail": fc.trend_detail,
                        "daily": [d.model_dump() for d in fc.daily],
                        "warning": fc.warning,
                    }
                )
            else:
                summaries.append(
                    {
                        "corridor_id": corridor.corridor_id,
                        "corridor_name": corridor.name,
                        "region": corridor.region,
                        "source": "unavailable",
                        "provider": "Open-Meteo (not yet synced)",
                        "trend": "unavailable",
                        "trend_detail": "Sync live weather or load demo mode to inspect outlook.",
                        "daily": [],
                        "warning": "Forecast not yet loaded.",
                    }
                )
        return {"forecasts": summaries}

    @app.get("/api/forecasts/{corridor_id}", tags=["Forecasts"])
    def get_forecast(corridor_id: str, svc: FogGuardMonitorService = Depends(get_monitor)):
        fc = svc.repo.get_forecast(corridor_id)
        if fc is None:
            raise HTTPException(status_code=404, detail="Forecast unavailable for this corridor. Trigger weather sync or demo mode.")
        return fc.model_dump()

    # ------------------------------------------------------------------
    # Alerts & Authority Acknowledgement
    # ------------------------------------------------------------------
    @app.get("/api/alerts", tags=["Alerts"])
    def list_alerts(
        corridor_id: Optional[str] = Query(default=None),
        status_filter: Optional[str] = Query(default=None, alias="status"),
        limit: int = Query(default=100, ge=1, le=200),
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        alerts = svc.repo.list_alerts(corridor_id=corridor_id, limit=limit)
        if status_filter and status_filter != "all":
            alerts = [a for a in alerts if a.status == status_filter]
        return {"count": len(alerts), "alerts": [a.model_dump() for a in alerts]}

    @app.post("/api/alerts/{alert_id}/acknowledge", tags=["Alerts"])
    def acknowledge_alert(
        alert_id: str,
        payload: AcknowledgeAlertRequest,
        user: AuthUser = Depends(require_authority),
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        try:
            updated = svc.acknowledge_alert(alert_id, actor=user.email, role=user.role.value, note=payload.note)
            return updated.model_dump()
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    # ------------------------------------------------------------------
    # Subscriptions
    # ------------------------------------------------------------------
    @app.get("/api/subscriptions", tags=["Subscriptions"])
    def list_subscriptions(
        corridor_id: Optional[str] = Query(default=None),
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        subs = svc.repo.list_subscriptions(corridor_id=corridor_id)
        return {"count": len(subs), "subscriptions": [s.model_dump() for s in subs]}

    @app.post("/api/subscriptions", status_code=201, tags=["Subscriptions"])
    def create_subscription(
        payload: SubscriptionCreateRequest,
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        if svc.repo.get_corridor(payload.corridor_id) is None:
            raise HTTPException(status_code=404, detail="Unknown corridor_id")
        sub = Subscription(
            subscription_id=f"sub-{uuid.uuid4().hex[:8]}",
            user_email=payload.user_email.strip().lower(),
            user_name=payload.user_name.strip() or "Commuter",
            corridor_id=payload.corridor_id,
            min_category=payload.min_category,
            channel=payload.channel,
            active=True,
            created_at=utc_now_iso(),
            delivery_mode=svc.notifier.mode,
        )
        svc.repo.save_subscription(sub)
        svc.record_audit(sub.user_email, "commuter", "create_subscription", sub.corridor_id, {"sub_id": sub.subscription_id})
        return sub.model_dump()

    @app.delete("/api/subscriptions/{subscription_id}", tags=["Subscriptions"])
    def delete_subscription(subscription_id: str, svc: FogGuardMonitorService = Depends(get_monitor)):
        deleted = svc.repo.delete_subscription(subscription_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Subscription not found")
        return {"deleted": True, "subscription_id": subscription_id}

    # ------------------------------------------------------------------
    # Demonstration Mode & Scenario Simulation
    # ------------------------------------------------------------------
    @app.get("/api/demo/presets", tags=["Demo"])
    def list_presets():
        return {"presets": SIMULATION_PRESETS}

    @app.post("/api/demo/load-baseline", tags=["Demo"])
    def load_demo_baseline(
        svc: FogGuardMonitorService = Depends(get_monitor),
        user: Optional[AuthUser] = Depends(get_optional_user),
    ):
        actor = user.email if user else "demo-presenter"
        role = user.role.value if user else "presenter"
        return svc.load_full_demo_baseline(actor=actor, role=role)

    @app.post("/api/demo/simulate", tags=["Demo"])
    def simulate(
        payload: SimulateScenarioRequest,
        svc: FogGuardMonitorService = Depends(get_monitor),
        user: Optional[AuthUser] = Depends(get_optional_user),
    ):
        actor = user.email if user else "demo-presenter"
        role = user.role.value if user else "presenter"
        try:
            res = svc.simulate_scenario(payload, actor=actor, role=role)
            return {
                "mode": res["mode"],
                "preset": res.get("preset"),
                "corridor_id": res["corridor_id"],
                "assessment": res["assessment"].model_dump() if res.get("assessment") else None,
                "alert": res["alert"].model_dump() if res.get("alert") else None,
                "alert_reason": res.get("alert_reason"),
            }
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc))

    # ------------------------------------------------------------------
    # Settings, Threshold Configuration & Audit Logs
    # ------------------------------------------------------------------
    @app.get("/api/settings/thresholds", tags=["Settings"])
    def get_thresholds(svc: FogGuardMonitorService = Depends(get_monitor)):
        return {
            "thresholds": asdict(svc.settings.thresholds),
            "note": "Provisional prototype advisory thresholds — not officially validated road-safety standards.",
        }

    @app.put("/api/settings/thresholds", tags=["Settings"])
    def update_thresholds(
        payload: ThresholdUpdateRequest,
        user: AuthUser = Depends(require_authority),
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        t = svc.settings.thresholds
        new_low = payload.visibility_low_m if payload.visibility_low_m is not None else t.visibility_low_m
        new_mod = payload.visibility_moderate_m if payload.visibility_moderate_m is not None else t.visibility_moderate_m
        new_high = payload.visibility_high_m if payload.visibility_high_m is not None else t.visibility_high_m
        if not (new_high < new_mod < new_low):
            raise HTTPException(
                status_code=400,
                detail="Visibility thresholds must satisfy: high < moderate < low (e.g. 200 < 500 < 1000).",
            )
        t.visibility_low_m = new_low
        t.visibility_moderate_m = new_mod
        t.visibility_high_m = new_high
        if payload.alert_trigger_score is not None:
            t.alert_trigger_score = payload.alert_trigger_score
        if payload.alert_cooldown_minutes is not None:
            t.alert_cooldown_minutes = payload.alert_cooldown_minutes
        svc.record_audit(user.email, user.role.value, "update_thresholds", "settings", asdict(t))
        return {"thresholds": asdict(t)}

    @app.get("/api/audit-logs", tags=["Authority"])
    def list_audit_logs(
        limit: int = Query(default=60, ge=1, le=200),
        user: AuthUser = Depends(require_authority),
        svc: FogGuardMonitorService = Depends(get_monitor),
    ):
        return {"logs": [l.model_dump() for l in svc.repo.list_audit_logs(limit=limit)]}

    return app


app = create_app()
