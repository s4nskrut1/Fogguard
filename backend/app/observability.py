"""AWS Lambda Powertools observability layer (Logger, Metrics/EMF, Tracer).

Uses official AWS open-source `aws-lambda-powertools` directly in FogGuard's
runtime path:
- Structured JSON logs (`Logger`)
- Spec-compliant Amazon CloudWatch Embedded Metric Format (`Metrics`)
- AWS X-Ray compatible tracing (`Tracer`; disabled locally via env flag)

Recent EMF metric envelopes and structured log events are kept in a small
in-memory ring buffer so `/api/telemetry` and the Settings UI can inspect real
AWS Powertools output without requiring a deployed AWS account.
"""

from __future__ import annotations

import os
from collections import deque
from typing import Any, Optional

# Ensure Tracer runs safely locally without AWS X-Ray daemon
os.environ.setdefault("POWERTOOLS_SERVICE_NAME", "fogguard")
os.environ.setdefault("POWERTOOLS_METRICS_NAMESPACE", "FogGuard/Monitor")
if os.getenv("STORAGE_BACKEND", "local").lower() != "aws":
    os.environ.setdefault("POWERTOOLS_TRACE_DISABLED", "1")

from aws_lambda_powertools import Logger, Metrics
from aws_lambda_powertools.metrics import MetricUnit

from app.models import utc_now_iso
from app.storage import MetricsPublisher

logger = Logger(service="fogguard")

try:
    import aws_xray_sdk  # type: ignore # noqa: F401
    from aws_lambda_powertools import Tracer

    tracer = Tracer(service="fogguard")
    TRACING_STATUS = (
        "AWS X-Ray active"
        if os.getenv("POWERTOOLS_TRACE_DISABLED") != "1"
        else "AWS X-Ray SDK installed (disabled locally)"
    )
except ImportError:
    # `aws-lambda-powertools[tracer]` provides aws_xray_sdk in AWS Lambda deployments
    class _NoopTracer:
        def capture_lambda_handler(self, fn):
            return fn

        def capture_method(self, fn):
            return fn

    tracer = _NoopTracer()  # type: ignore[assignment]
    TRACING_STATUS = "Optional (install aws-lambda-powertools[tracer] for AWS X-Ray)"

# Ring buffers for live UI inspection
_RECENT_EMF: deque[dict[str, Any]] = deque(maxlen=50)
_RECENT_LOGS: deque[dict[str, Any]] = deque(maxlen=50)

_UNIT_MAP: dict[str, MetricUnit] = {
    "Count": MetricUnit.Count,
    "None": MetricUnit.NoUnit,
    "Milliseconds": MetricUnit.Milliseconds,
    "Seconds": MetricUnit.Seconds,
    "Percent": MetricUnit.Percent,
}


_RESERVED_LOG_KEYS = {
    "name", "msg", "args", "levelname", "levelno", "pathname", "filename",
    "module", "exc_info", "exc_text", "stack_info", "lineno", "funcName",
    "created", "msecs", "relativeCreated", "thread", "threadName",
    "processName", "process", "message", "asctime", "taskName",
}


def log_event(event: str, level: str = "info", **fields: Any) -> None:
    """Emit a structured AWS Powertools JSON log and mirror to the recent buffer."""
    safe_fields = {
        (f"detail_{k}" if k in _RESERVED_LOG_KEYS else k): v
        for k, v in fields.items()
    }
    payload = {"timestamp": utc_now_iso(), "level": level.upper(), "event": event, **safe_fields}
    _RECENT_LOGS.appendleft(payload)
    fn = getattr(logger, level.lower(), logger.info)
    fn(event, extra=safe_fields)


class PowertoolsMetricsPublisher(MetricsPublisher):
    """Emits genuine CloudWatch EMF metric envelopes using AWS Powertools."""

    mode = "aws_powertools_emf"

    def __init__(self, namespace: str = "FogGuard/Monitor") -> None:
        self.namespace = namespace
        self._metrics = Metrics(namespace=namespace, service="fogguard")
        self.recent: list[dict[str, Any]] = []

    def put_metric(
        self,
        name: str,
        value: float,
        unit: str = "Count",
        dimensions: Optional[dict[str, str]] = None,
    ) -> None:
        self._metrics.clear_metrics()
        for dim_k, dim_v in (dimensions or {}).items():
            self._metrics.add_dimension(name=dim_k, value=str(dim_v))
        metric_unit = _UNIT_MAP.get(unit, MetricUnit.Count)
        self._metrics.add_metric(name=name, unit=metric_unit, value=float(value))
        emf_payload = self._metrics.serialize_metric_set()
        self._metrics.clear_metrics()

        _RECENT_EMF.appendleft(emf_payload)
        self.recent.append({"name": name, "value": float(value), "unit": unit, "dimensions": dimensions or {}})
        if len(self.recent) > 200:
            self.recent = self.recent[-200:]


def get_telemetry_snapshot() -> dict[str, Any]:
    """Return installed AWS open-source library metadata and recent EMF/logs."""
    versions: dict[str, str] = {}
    for pkg in ("aws_lambda_powertools", "boto3", "botocore", "cfnlint"):
        try:
            mod = __import__(pkg)
            versions[pkg] = getattr(mod, "__version__", "installed")
        except Exception:
            versions[pkg] = "not_installed"

    return {
        "aws_open_source": {
            "powertools_service": "fogguard",
            "metrics_format": "Amazon CloudWatch EMF (via aws-lambda-powertools)",
            "tracing": TRACING_STATUS,
            "packages": versions,
        },
        "recent_emf_metrics": list(_RECENT_EMF)[:20],
        "recent_structured_logs": list(_RECENT_LOGS)[:20],
        "emf_count_buffered": len(_RECENT_EMF),
        "log_count_buffered": len(_RECENT_LOGS),
    }
