"""API Gateway HTTP API Lambda handler wrapping the FogGuard FastAPI app."""

from __future__ import annotations

try:
    from mangum import Mangum  # type: ignore
except ImportError:  # pragma: no cover
    Mangum = None

from app.main import app

handler = Mangum(app, lifespan="off") if Mangum is not None else None
