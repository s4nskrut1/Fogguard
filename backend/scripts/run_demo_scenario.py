"""End-to-end FogGuard hackathon demonstration script.

Simulates a complete 8-step lifecycle locally (no AWS credentials or external
network required):
1. Corridor starts at clear visibility (Low Risk)
2. Visibility deteriorates to dense winter fog (High/Critical Risk)
3. Risk engine scores factors and preserves source provenance
4. Alert engine triggers automated alert (and suppresses duplicate in cooldown)
5. Authority signs in with RBAC token and acknowledges alert
6. Event is recorded in alert history and audit log
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(local_data_dir=Path(tmpdir))
        client = TestClient(create_app(settings=settings))
        corridor_id = "yamuna-exp-noida-mathura"

        print("\n=== FogGuard End-to-End Demo Scenario ===\n")

        # Step 1: Clear conditions
        r1 = client.post("/api/demo/simulate", json={"corridor_id": corridor_id, "preset": "clear"})
        a1 = r1.json()["assessment"]
        print(f"[1] Clear baseline      -> {a1['category'].upper()} ({a1['score']}/100) | vis={a1['observation']['visibility_m']} m | source={a1['source']}")

        # Step 2-5: Dense fog deterioration -> alert generated
        r2 = client.post("/api/demo/simulate", json={"corridor_id": corridor_id, "preset": "dense_fog"})
        a2 = r2.json()["assessment"]
        alert = r2.json()["alert"]
        print(f"[2] Dense fog simulated -> {a2['category'].upper()} ({a2['score']}/100) | vis={a2['observation']['visibility_m']} m | source={a2['source']}")
        print(f"[3] Automated alert     -> ID={alert['alert_id']} | conditions={alert['triggering_conditions'][0]}")

        # Step 6: Verify cooldown prevents duplicate alert
        r3 = client.post("/api/demo/simulate", json={"corridor_id": corridor_id, "preset": "dense_fog"})
        print(f"[4] Duplicate check     -> alert_fired={r3.json()['alert'] is not None} | reason={r3.json()['alert_reason']}")

        # Step 7: Authority sign-in & acknowledgement
        login = client.post(
            "/api/auth/login",
            json={"email": "authority@fogguard.demo", "password": settings.demo_authority_password},
        )
        token = login.json()["token"]
        ack = client.post(
            f"/api/alerts/{alert['alert_id']}/acknowledge",
            json={"note": "Patrol dispatched and VMS fog warning enabled."},
            headers={"Authorization": f"Bearer {token}"},
        )
        print(f"[5] Authority ack       -> status={ack.json()['status']} | by={ack.json()['acknowledged_by']}")

        # Step 8: Confirm audit trail & history
        logs = client.get("/api/audit-logs", headers={"Authorization": f"Bearer {token}"}).json()["logs"]
        print(f"[6] Audit trail entries -> {len(logs)} recorded (latest action: {logs[0]['action']})\n")
        print("Demo scenario completed successfully.\n")


if __name__ == "__main__":
    main()
