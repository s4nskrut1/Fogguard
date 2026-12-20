"""Tests for Open-Meteo geocoding search and custom pinned locations."""

from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.weather.geocoding import OpenMeteoGeocoder


def test_geocoder_parses_results():
    payload = {
        "results": [
            {
                "id": 1273294,
                "name": "Chandigarh",
                "latitude": 30.73629,
                "longitude": 76.7884,
                "admin1": "Chandigarh",
                "country": "India",
                "country_code": "IN",
                "timezone": "Asia/Kolkata",
                "population": 960787,
            }
        ]
    }
    client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)))
    geocoder = OpenMeteoGeocoder(http_client=client)
    results = geocoder.search("Chandigarh")
    assert len(results) == 1
    assert results[0].name == "Chandigarh"
    assert results[0].country == "India"


def test_add_and_remove_custom_location_api(tmp_path: Path):
    app = create_app(settings=Settings(local_data_dir=tmp_path))
    # Inject mocked geocoder
    payload = {
        "results": [
            {
                "id": 1269515,
                "name": "Jaipur",
                "latitude": 26.91962,
                "longitude": 75.78781,
                "admin1": "Rajasthan",
                "country": "India",
            }
        ]
    }
    http_client = httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=payload)))
    app.state.geocoder = OpenMeteoGeocoder(http_client=http_client)
    client = TestClient(app)

    # Search
    sr = client.get("/api/locations/search?q=Jaipur")
    assert sr.status_code == 200
    assert sr.json()["results"][0]["name"] == "Jaipur"

    # Pin location (in offline sandbox live weather fails gracefully -> UNAVAILABLE assessment)
    added = client.post(
        "/api/locations",
        json={
            "name": "Jaipur",
            "latitude": 26.91962,
            "longitude": 75.78781,
            "admin1": "Rajasthan",
            "country": "India",
        },
    )
    assert added.status_code == 201
    cid = added.json()["corridor"]["corridor_id"]
    assert added.json()["corridor"]["is_custom"] is True

    # Built-in corridor cannot be deleted
    refused = client.delete("/api/locations/yamuna-exp-noida-mathura")
    assert refused.status_code == 400

    # Custom location appears in dashboard and can be deleted
    dash = client.get("/api/dashboard")
    assert any(c["corridor"]["corridor_id"] == cid for c in dash.json()["corridors"])

    removed = client.delete(f"/api/locations/{cid}")
    assert removed.status_code == 200
    assert removed.json()["deleted"] is True
