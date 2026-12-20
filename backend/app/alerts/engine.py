"""Automated alert generation engine with cooldown & deduplication."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from app.config import RiskThresholds
from app.models import (
    AlertRecord,
    Corridor,
    RiskAssessment,
    RiskCategory,
)
from app.weather import parse_iso_utc

CATEGORY_RANK = {
    RiskCategory.LOW: 0,
    RiskCategory.MODERATE: 1,
    RiskCategory.HIGH: 2,
    RiskCategory.CRITICAL: 3,
}


def should_trigger_alert(
    corridor: Corridor,
    assessment: RiskAssessment,
    previous_assessment: Optional[RiskAssessment],
    recent_alerts: list[AlertRecord],
    thresholds: RiskThresholds,
    now_utc: Optional[datetime] = None,
    bypass_cooldown_on_escalation: bool = True,
) -> tuple[bool, str]:
    """Determine whether an alert should fire.

    Rules:
    1. Score must meet or exceed `alert_trigger_score` (default 50, i.e. High/Critical).
    2. Prevent repeated notifications for unchanged conditions within `alert_cooldown_minutes`.
    3. Allow immediate re-alert when escalating to a strictly higher severity category
       (e.g., High -> Critical) when `bypass_cooldown_on_escalation=True`.
    """
    if assessment.score < thresholds.alert_trigger_score:
        return False, "Score below alert trigger threshold."

    now = now_utc or datetime.now(timezone.utc)
    corridor_alerts = [a for a in recent_alerts if a.corridor_id == corridor.corridor_id]
    corridor_alerts.sort(key=lambda a: a.created_at, reverse=True)

    if not corridor_alerts:
        return True, "No prior alerts for corridor; threshold crossed."

    latest = corridor_alerts[0]
    latest_dt = parse_iso_utc(latest.created_at)
    age_min = (
        (now - latest_dt).total_seconds() / 60.0 if latest_dt is not None else 999999.0
    )

    prev_rank = CATEGORY_RANK[latest.risk_category]
    curr_rank = CATEGORY_RANK[assessment.category]

    if bypass_cooldown_on_escalation and curr_rank > prev_rank:
        return True, f"Severity escalated from {latest.risk_category.value} to {assessment.category.value}."

    if age_min < thresholds.alert_cooldown_minutes:
        return (
            False,
            f"Suppressed by cooldown ({age_min:.0f}/{thresholds.alert_cooldown_minutes} min) for unchanged severity.",
        )

    # Even after cooldown, skip if already acknowledged? No, re-alert only if still above threshold
    # and cooldown elapsed.
    return True, "Cooldown expired while corridor remains above risk threshold."


def build_alert_record(
    corridor: Corridor,
    assessment: RiskAssessment,
    previous_category: Optional[RiskCategory],
    channels: list[str],
) -> AlertRecord:
    """Construct a structured AlertRecord from a RiskAssessment."""
    triggering = [
        f"{f.label}: {f.raw_value} (+{f.points:.1f} pts)"
        for f in sorted(assessment.factors, key=lambda x: x.points, reverse=True)
        if f.points > 0
    ][:4]
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    return AlertRecord(
        alert_id=f"alt-{uuid.uuid4().hex[:10]}",
        corridor_id=corridor.corridor_id,
        corridor_name=corridor.name,
        region=corridor.region,
        created_at=now_iso,
        risk_score=assessment.score,
        risk_category=assessment.category,
        previous_category=previous_category,
        visibility_m=assessment.observation.visibility_m,
        source=assessment.source,
        triggering_conditions=triggering or [f"Composite score {assessment.score:.1f}/100"],
        precaution=assessment.precautions[0] if assessment.precautions else "Drive with caution.",
        status="active",
        notification_channels=channels,
    )
