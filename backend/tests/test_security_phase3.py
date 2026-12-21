"""Tests for Multi-User Security Phase 3 (dashboard, solar, weather, predictions, faults, analytics)."""
from datetime import datetime
import pytest
from app import create_app
from app.extensions import db
from app.models import FaultAlert, Plant, PredictionResult, SolarReading, WeatherReading

FAKE_TOKENS = {
    "tok-alice": {"uid": "uid-alice", "email": "alice@solsense.local", "name": "Alice"},
    "tok-bob": {"uid": "uid-bob", "email": "bob@solsense.local", "name": "Bob"},
}


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def mock_auth(monkeypatch):
    monkeypatch.setattr("app.auth.is_firebase_admin_configured", lambda: True)

    def _verify(token):
        if token in FAKE_TOKENS:
            return FAKE_TOKENS[token]
        raise ValueError("Invalid token")

    monkeypatch.setattr("app.auth._verify_bearer_token", _verify)


def test_phase3_routes_require_firebase_auth(client):
    assert client.get("/api/dashboard").status_code == 401
    assert client.get("/api/solar").status_code == 401
    assert client.get("/api/weather").status_code == 401
    assert client.post("/api/weather/sync", json={}).status_code == 401
    assert client.post("/api/predict", json={}).status_code == 401
    assert client.get("/api/predictions").status_code == 401
    assert client.get("/api/faults").status_code == 401
    assert client.post("/api/faults/evaluate", json={}).status_code == 401
    assert client.patch("/api/faults/ALT-1", json={"status": "Resolved"}).status_code == 401
    assert client.get("/api/analytics").status_code == 401
    assert client.get("/api/analytics/export/csv").status_code == 401


def test_phase3_two_user_cross_tenant_isolation(client, app, mock_auth):
    alice = {"Authorization": "Bearer tok-alice"}
    bob = {"Authorization": "Bearer tok-bob"}

    with app.app_context():
        db.session.add(Plant(id="A-PLANT", name="Alice Plant", location="A", capacity_kw=10.0, owner_uid="uid-alice"))
        db.session.add(Plant(id="B-PLANT", name="Bob Plant", location="B", capacity_kw=10.0, owner_uid="uid-bob"))
        db.session.add(Plant(id="LEGACY-1", name="Legacy", location="L", capacity_kw=5.0, owner_uid=None))
        ts = datetime(2026, 6, 15, 12, 0, 0)
        db.session.add(SolarReading(
            plant_id="A-PLANT", timestamp=ts, ac_power=5.0, actual_power=5.0,
            solar_irradiance=800.0, is_simulated=False, validation_status="valid"
        ))
        db.session.add(WeatherReading(
            plant_id="A-PLANT", timestamp=ts, temperature=25.0, humidity=50.0,
            solar_irradiance=800.0, wind_speed=3.0, cloud_cover=10.0
        ))
        db.session.add(PredictionResult(
            plant_id="A-PLANT", timestamp=ts, predicted_solar_power=5.1,
            actual_solar_power=5.0, prediction_model_name="v2"
        ))
        db.session.add(FaultAlert(
            id="ALT-ALICE", plant_id="A-PLANT", timestamp=ts, fault_category="Deviation",
            severity="warning", description="Alice alert", status="Open Investigation"
        ))
        db.session.commit()

    # Alice can read her own plant & CSV
    assert client.get("/api/dashboard?plant_id=A-PLANT", headers=alice).status_code == 200
    assert client.get("/api/solar?plant_id=A-PLANT", headers=alice).status_code == 200
    assert client.get("/api/weather?plant_id=A-PLANT", headers=alice).status_code == 200
    assert client.get("/api/predictions?plant_id=A-PLANT", headers=alice).get_json()["total"] == 1
    assert client.get("/api/faults?plant_id=A-PLANT", headers=alice).status_code == 200
    csv_a = client.get("/api/analytics/export/csv?plant_id=A-PLANT", headers=alice)
    assert csv_a.status_code == 200
    assert "A-PLANT" in csv_a.get_data(as_text=True)

    # Bob CANNOT access Alice's or legacy plant resources
    assert client.get("/api/dashboard?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.get("/api/dashboard?plant_id=LEGACY-1", headers=bob).status_code == 404
    assert client.get("/api/solar?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.get("/api/weather?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.post("/api/weather/sync", headers=bob, json={"plant_id": "A-PLANT"}).status_code == 404
    assert client.post("/api/predict", headers=bob, json={"plant_id": "A-PLANT"}).status_code == 404
    assert client.get("/api/predictions?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.get("/api/predictions", headers=bob).get_json()["total"] == 0
    assert client.get("/api/faults?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.post("/api/faults/evaluate", headers=bob, json={"plant_id": "A-PLANT"}).status_code == 404
    assert client.patch("/api/faults/ALT-ALICE", headers=bob, json={"status": "Resolved"}).status_code == 404
    assert client.get("/api/analytics?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.get("/api/analytics/export/csv?plant_id=A-PLANT", headers=bob).status_code == 404

    # Bob's own CSV export never contains Alice's plant ID
    csv_b = client.get("/api/analytics/export/csv?plant_id=B-PLANT", headers=bob)
    assert csv_b.status_code == 200
    assert "A-PLANT" not in csv_b.get_data(as_text=True)
