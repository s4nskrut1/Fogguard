"""Environment-driven configuration for FogGuard.

No credentials or secrets are hardcoded. Production AWS values must be
supplied via environment variables or IAM execution roles.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BASE_DIR / ".env")


@dataclass
class RiskThresholds:
    """Provisional prototype visibility thresholds (meters) & alert settings.

    NOTE: These thresholds are configurable prototype values for advisory
    demonstration and are NOT officially validated road-safety standards.
    """

    visibility_low_m: float = float(os.getenv("RISK_VIS_LOW_M", "1000"))
    visibility_moderate_m: float = float(os.getenv("RISK_VIS_MOD_M", "500"))
    visibility_high_m: float = float(os.getenv("RISK_VIS_HIGH_M", "200"))

    score_moderate_min: float = float(os.getenv("RISK_SCORE_MOD_MIN", "25"))
    score_high_min: float = float(os.getenv("RISK_SCORE_HIGH_MIN", "50"))
    score_critical_min: float = float(os.getenv("RISK_SCORE_CRIT_MIN", "75"))

    # Factor weight caps (sum to 100 max before clamping)
    weight_visibility: float = float(os.getenv("RISK_W_VISIBILITY", "60"))
    weight_humidity_dew: float = float(os.getenv("RISK_W_HUMIDITY_DEW", "14"))
    weight_precipitation: float = float(os.getenv("RISK_W_PRECIP", "10"))
    weight_weather_condition: float = float(os.getenv("RISK_W_WEATHER", "8"))
    weight_time_of_day: float = float(os.getenv("RISK_W_TIME", "4"))
    weight_historical: float = float(os.getenv("RISK_W_HISTORY", "4"))

    # Alerting
    alert_trigger_score: float = float(os.getenv("ALERT_TRIGGER_SCORE", "50"))
    alert_cooldown_minutes: int = int(os.getenv("ALERT_COOLDOWN_MINUTES", "30"))
    stale_after_minutes: int = int(os.getenv("WEATHER_STALE_MINUTES", "45"))


@dataclass
class Settings:
    app_name: str = "FogGuard"
    environment: str = os.getenv("FOGGUARD_ENV", "local")
    # "local" uses JSON-backed mock adapters; "aws" uses boto3 adapters
    storage_backend: str = os.getenv("STORAGE_BACKEND", "local").lower()
    weather_provider: str = os.getenv("WEATHER_PROVIDER", "open_meteo").lower()
    open_meteo_base_url: str = os.getenv(
        "OPEN_METEO_BASE_URL", "https://api.open-meteo.com/v1/forecast"
    )
    open_meteo_timeout_s: float = float(os.getenv("OPEN_METEO_TIMEOUT_S", "8"))
    open_meteo_retries: int = int(os.getenv("OPEN_METEO_RETRIES", "2"))

    # Local fallback directory
    local_data_dir: Path = Path(
        os.getenv("LOCAL_DATA_DIR", str(BASE_DIR / "data"))
    )

    # AWS resource names (used only when STORAGE_BACKEND=aws)
    aws_region: str = os.getenv("AWS_REGION", "ap-south-1")
    ddb_corridors_table: str = os.getenv("DDB_CORRIDORS_TABLE", "fogguard-corridors")
    ddb_observations_table: str = os.getenv(
        "DDB_OBSERVATIONS_TABLE", "fogguard-observations"
    )
    ddb_assessments_table: str = os.getenv(
        "DDB_ASSESSMENTS_TABLE", "fogguard-assessments"
    )
    ddb_alerts_table: str = os.getenv("DDB_ALERTS_TABLE", "fogguard-alerts")
    ddb_subscriptions_table: str = os.getenv(
        "DDB_SUBSCRIPTIONS_TABLE", "fogguard-subscriptions"
    )
    ddb_audit_table: str = os.getenv("DDB_AUDIT_TABLE", "fogguard-audit-logs")
    s3_archive_bucket: str = os.getenv("S3_ARCHIVE_BUCKET", "")
    sns_alert_topic_arn: str = os.getenv("SNS_ALERT_TOPIC_ARN", "")
    cloudwatch_namespace: str = os.getenv("CLOUDWATCH_NAMESPACE", "FogGuard/Monitor")

    # Auth — secret MUST be overridden in production
    auth_secret_key: str = os.getenv(
        "AUTH_SECRET_KEY", "dev-only-change-in-production-fogguard-key"
    )
    auth_token_ttl_minutes: int = int(os.getenv("AUTH_TOKEN_TTL_MINUTES", "480"))

    # Demo account passwords (env-overridable; clearly labelled for hackathon demo)
    demo_authority_password: str = os.getenv("DEMO_AUTHORITY_PASSWORD", "Authority@2026")
    demo_commuter_password: str = os.getenv("DEMO_COMMUTER_PASSWORD", "Commuter@2026")

    # CORS
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
            ).split(",")
            if o.strip()
        ]
    )

    thresholds: RiskThresholds = field(default_factory=RiskThresholds)


def get_settings() -> Settings:
    return Settings()
