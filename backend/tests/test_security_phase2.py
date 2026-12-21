"""Tests for Multi-User Security Phase 2 (plants, devices, sources, user ingestion)."""
import pytest
from app import create_app
from app.extensions import db
from app.models import Plant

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


def test_phase2_routes_require_firebase_auth(client):
    assert client.get("/api/plants").status_code == 401
    assert client.post("/api/plants", json={}).status_code == 401
    assert client.put("/api/plants/P1", json={}).status_code == 401
    assert client.delete("/api/plants/P1").status_code == 401
    assert client.get("/api/devices").status_code == 401
    assert client.post("/api/devices", json={}).status_code == 401
    assert client.get("/api/sources").status_code == 401
    assert client.post("/api/sources", json={}).status_code == 401
    assert client.post("/api/sources/1/activate", json={"plant_id": "P1"}).status_code == 401
    assert client.post("/api/sources/1/deactivate", json={"plant_id": "P1"}).status_code == 401
    assert client.post("/api/ingest/solar", json={}).status_code == 401
    assert client.post("/api/ingest/csv").status_code == 401
    assert client.post("/api/ingest/simulate", json={}).status_code == 401
    assert client.post("/api/ingest/inverter", json={}).status_code == 401
    # ESP32 must NOT return 503 for missing Firebase config — uses device key auth (401 for missing device key)
    assert client.post("/api/ingest/esp32", json={}).status_code == 401


def test_two_user_plant_device_source_isolation(client, app, mock_auth):
    alice = {"Authorization": "Bearer tok-alice"}
    bob = {"Authorization": "Bearer tok-bob"}

    # Seed a legacy plant with owner_uid=None
    with app.app_context():
        db.session.add(Plant(id="LEGACY-1", name="Legacy", location="X", capacity_kw=5.0, owner_uid=None))
        db.session.commit()

    # Alice creates her own plant
    res = client.post(
        "/api/plants",
        headers=alice,
        json={"id": "A-PLANT", "name": "Alice Plant", "location": "Loc A", "capacity_kw": 10.0},
    )
    assert res.status_code == 201
    assert res.get_json()["plant"]["owner_uid"] == "uid-alice"

    # Alice sees only A-PLANT (not LEGACY-1)
    list_a = client.get("/api/plants", headers=alice).get_json()
    assert list_a["total"] == 1
    assert list_a["plants"][0]["id"] == "A-PLANT"

    # Bob sees 0 plants
    list_b = client.get("/api/plants", headers=bob).get_json()
    assert list_b["total"] == 0

    # Bob cannot modify, delete, attach devices/sources, or ingest into A-PLANT or LEGACY-1
    assert client.put("/api/plants/A-PLANT", headers=bob, json={"name": "Hacked"}).status_code == 404
    assert client.delete("/api/plants/A-PLANT", headers=bob).status_code == 404
    assert client.delete("/api/plants/LEGACY-1", headers=bob).status_code == 404
    assert client.get("/api/devices?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.post(
        "/api/devices",
        headers=bob,
        json={"id": "DEV-X", "plant_id": "A-PLANT", "device_type": "esp32", "name": "Evil"},
    ).status_code == 404
    assert client.get("/api/sources?plant_id=A-PLANT", headers=bob).status_code == 404
    assert client.post(
        "/api/sources",
        headers=bob,
        json={"plant_id": "A-PLANT", "source_type": "python_simulation", "source_name": "Evil"},
    ).status_code == 404
    assert client.post(
        "/api/ingest/simulate",
        headers=bob,
        json={"plant_id": "A-PLANT"},
    ).status_code == 404
    assert client.post(
        "/api/ingest/solar",
        headers=bob,
        json={"plant_id": "A-PLANT"},
    ).status_code == 404
    assert client.post(
        "/api/ingest/inverter",
        headers=bob,
        json={"plant_id": "A-PLANT", "payload": {}},
    ).status_code == 404
