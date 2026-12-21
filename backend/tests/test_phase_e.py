"""Tests for SolSense Phase E: Open-Meteo Weather API Integration."""
import io
import json
from unittest.mock import patch
import urllib.error
import pytest
from app import create_app
from app.extensions import db
from app.models import Plant, WeatherReading
from conftest import AuthenticatedClient, TEST_UID, enable_test_firebase_auth


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app, monkeypatch):
    enable_test_firebase_auth(monkeypatch)
    return AuthenticatedClient(app.test_client())


@pytest.fixture
def seed_plants(app):
    with app.app_context():
        p1 = Plant(
            id="PVDAQ-10",
            name="NREL CIS -1",
            location="Golden, Colorado, USA",
            latitude=39.7404,
            longitude=-105.1774,
            capacity_kw=1.12,
            owner_uid=TEST_UID,
        )
        p2 = Plant(id="PLANT-B", name="Beta Array", location="28.6139, 77.2090", capacity_kw=250.0, owner_uid=TEST_UID)
        p3 = Plant(id="PLANT-NO-COORDS", name="No Coords", location="Building A", capacity_kw=100.0, owner_uid=TEST_UID)
        db.session.add_all([p1, p2, p3])
        db.session.commit()


class _MockHTTPResponse:
    def __init__(self, payload_dict, status=200):
        self.status = status
        self._bytes = json.dumps(payload_dict).encode("utf-8")

    def read(self):
        return self._bytes

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _open_meteo_payload(ts="2026-12-18T12:00", temp=18.5, irr=650.0):
    return {
        "current": {
            "time": ts,
            "temperature_2m": temp,
            "relative_humidity_2m": 45.0,
            "cloud_cover": 15.0,
            "wind_speed_10m": 3.4,
            "precipitation": 0.0,
            "shortwave_radiation": irr,
        }
    }


def test_sync_weather_success_and_duplicate_prevention(client, app, seed_plants):
    with patch("urllib.request.urlopen", return_value=_MockHTTPResponse(_open_meteo_payload())):
        res1 = client.post("/api/weather/sync", json={"plant_id": "PVDAQ-10"})
        assert res1.status_code == 201
        d1 = res1.get_json()
        assert d1["created"] is True
        assert d1["reading"]["solar_irradiance"] == 650.0
        assert d1["reading"]["source_type"] == "external_api"
        assert d1["reading"]["is_simulated"] is False

        # Duplicate timestamp -> 200, not duplicated
        res2 = client.post("/api/weather/sync", json={"plant_id": "PVDAQ-10"})
        assert res2.status_code == 200
        assert res2.get_json()["created"] is False

    with app.app_context():
        assert WeatherReading.query.filter_by(plant_id="PVDAQ-10").count() == 1

    # GET /api/weather should now return real MySQL data
    get_res = client.get("/api/weather?plant_id=PVDAQ-10")
    assert get_res.status_code == 200
    w = get_res.get_json()
    assert w["is_demonstration_data"] is False
    assert w["data_source"] == "mysql_database"


def test_sync_multiple_plant_locations(client, seed_plants):
    with patch("urllib.request.urlopen", return_value=_MockHTTPResponse(_open_meteo_payload(temp=29.0, irr=800.0))):
        res = client.post("/api/weather/sync", json={"plant_id": "PLANT-B"})
        assert res.status_code == 201
        assert res.get_json()["reading"]["temperature"] == 29.0


def test_invalid_coordinates_and_missing_coords(client, seed_plants):
    r1 = client.post("/api/weather/sync", json={"plant_id": "PVDAQ-10", "latitude": 120.0, "longitude": 10.0})
    assert r1.status_code == 400

    r2 = client.post("/api/weather/sync", json={"plant_id": "PLANT-NO-COORDS"})
    assert r2.status_code == 400


def test_missing_weather_values_and_timeout(client, seed_plants):
    bad_payload = {"current": {"time": "2026-12-18T12:00"}}  # missing temperature_2m, etc.
    with patch("urllib.request.urlopen", return_value=_MockHTTPResponse(bad_payload)):
        r1 = client.post("/api/weather/sync", json={"plant_id": "PVDAQ-10"})
        assert r1.status_code == 502

    with patch("urllib.request.urlopen", side_effect=urllib.error.URLError("timed out")):
        r2 = client.post("/api/weather/sync", json={"plant_id": "PVDAQ-10"})
        assert r2.status_code == 504
