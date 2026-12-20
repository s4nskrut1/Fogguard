"""End-to-end API tests covering health, RBAC, demo scenario, and alert lifecycle."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_client(tmp_path: Path) -> TestClient:
    settings = Settings(local_data_dir=tmp_path)
    app = create_app(settings=settings)
    return TestClient(app)


def test_full_demo_workflow_and_rbac(tmp_path: Path):
    client = _make_client(tmp_path)

    # 1. Health & dashboard
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["cloud_mode"]["storage"] == "local_mock"

    dash = client.get("/api/dashboard")
    assert dash.status_code == 200
    assert dash.json()["total_corridors"] == 6
    corridor_id = "yamuna-exp-noida-mathura"

    # 2. Step 1 of demo: start clear (low risk)
    r_clear = client.post("/api/demo/simulate", json={"corridor_id": corridor_id, "preset": "clear"})
    assert r_clear.status_code == 200
    assert r_clear.json()["assessment"]["category"] == "low"
    assert r_clear.json()["alert"] is None

    # 3. Step 2-6: deteriorate visibility to dense fog -> alert generated
    r_fog = client.post("/api/demo/simulate", json={"corridor_id": corridor_id, "preset": "dense_fog"})
    assert r_fog.status_code == 200
    assert r_fog.json()["assessment"]["category"] in ("high", "critical")
    alert = r_fog.json()["alert"]
    assert alert is not None
    alert_id = alert["alert_id"]

    # 4. Unauthenticated acknowledge must fail (401)
    unauth = client.post(f"/api/alerts/{alert_id}/acknowledge", json={"note": "test"})
    assert unauth.status_code == 401

    # 5. Commuter acknowledge must fail (403)
    c_login = client.post(
        "/api/auth/login",
        json={"email": "commuter@fogguard.demo", "password": "Commuter@2026"},
    )
    assert c_login.status_code == 200
    c_headers = {"Authorization": f"Bearer {c_login.json()['token']}"}
    forbidden = client.post(f"/api/alerts/{alert_id}/acknowledge", json={"note": "try"}, headers=c_headers)
    assert forbidden.status_code == 403

    # 6. Authority acknowledge succeeds and writes audit log
    a_login = client.post(
        "/api/auth/login",
        json={"email": "authority@fogguard.demo", "password": "Authority@2026"},
    )
    assert a_login.status_code == 200
    a_headers = {"Authorization": f"Bearer {a_login.json()['token']}"}
    ack = client.post(
        f"/api/alerts/{alert_id}/acknowledge",
        json={"note": "VMS boards activated; patrol dispatched"},
        headers=a_headers,
    )
    assert ack.status_code == 200
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_by"] == "authority@fogguard.demo"

    logs = client.get("/api/audit-logs", headers=a_headers)
    assert logs.status_code == 200
    assert any(l["action"] == "acknowledge_alert" for l in logs.json()["logs"])

    # 7. Threshold validation rejects inverted order
    bad_th = client.put(
        "/api/settings/thresholds",
        json={"visibility_low_m": 200, "visibility_moderate_m": 500, "visibility_high_m": 1000},
        headers=a_headers,
    )
    assert bad_th.status_code == 400
