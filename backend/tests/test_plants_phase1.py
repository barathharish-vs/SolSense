"""Tests for Phase 1: Plant Management & Multi-Plant Support."""
import pytest
from app import create_app
from app.extensions import db
from conftest import AuthenticatedClient, enable_test_firebase_auth


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app, monkeypatch):
    enable_test_firebase_auth(monkeypatch)
    return AuthenticatedClient(app.test_client())


def test_multi_plant_crud_with_coordinates(client):
    # Create two plants for the same user
    r1 = client.post("/api/plants", json={
        "id": "P-ONE", "name": "Plant One", "location": "Austin, TX",
        "capacity_kw": 12.5, "latitude": 30.2672, "longitude": -97.7431,
    })
    assert r1.status_code == 201
    assert r1.get_json()["plant"]["latitude"] == pytest.approx(30.2672, abs=1e-4)

    r2 = client.post("/api/plants", json={
        "id": "P-TWO", "name": "Plant Two", "location": "Denver, CO",
        "capacity_kw": 25.0,
    })
    assert r2.status_code == 201

    # Duplicate ID rejected
    dup = client.post("/api/plants", json={
        "id": "P-ONE", "name": "Dup", "location": "X", "capacity_kw": 5.0,
    })
    assert dup.status_code == 409

    # List returns both owned plants
    listed = client.get("/api/plants").get_json()
    assert listed["total"] == 2

    # Update name, capacity, and coordinates
    upd = client.put("/api/plants/P-TWO", json={
        "name": "Plant Two Updated", "capacity_kw": 30.0,
        "latitude": 39.7392, "longitude": -104.9903,
    })
    assert upd.status_code == 200
    assert upd.get_json()["plant"]["name"] == "Plant Two Updated"
    assert upd.get_json()["plant"]["latitude"] == pytest.approx(39.7392, abs=1e-4)

    # Delete one plant
    assert client.delete("/api/plants/P-ONE").status_code == 200
    assert client.get("/api/plants").get_json()["total"] == 1


def test_plant_validation_errors(client):
    assert client.post("/api/plants", json={
        "id": "BAD-CAP", "name": "Bad", "location": "X", "capacity_kw": 0,
    }).status_code == 400
    assert client.post("/api/plants", json={
        "id": "BAD-LAT", "name": "Bad", "location": "X", "capacity_kw": 5, "latitude": 120,
    }).status_code == 400
    assert client.post("/api/plants", json={
        "id": "BAD-LON", "name": "Bad", "location": "X", "capacity_kw": 5, "longitude": -200,
    }).status_code == 400
