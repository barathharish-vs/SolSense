"""Tests for SolSense ML Phase D: Flask + MySQL Prediction Integration."""
from unittest.mock import patch
import pytest
from app import create_app
from app.extensions import db
from app.models import Plant, PredictionResult
from app.services.prediction_service import PredictionServiceError, create_and_store_prediction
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
        p1 = Plant(id="PVDAQ-10", name="NREL CIS -1", location="Golden, CO", capacity_kw=1.12, owner_uid=TEST_UID)
        p2 = Plant(id="PLANT-500", name="Alpha 500kW", location="Sector 4", capacity_kw=500.0, owner_uid=TEST_UID)
        db.session.add_all([p1, p2])
        db.session.commit()


def test_predict_success_and_persistence(client, app, seed_plants):
    res = client.post("/api/predict", json={
        "plant_id": "PVDAQ-10",
        "timestamp": "2023-01-01T12:00:00",
        "solar_irradiance": 820.0,
        "panel_temperature": 25.0,
        "ambient_temperature": 4.0,
        "actual_solar_power": 0.80,
    })
    assert res.status_code == 201
    data = res.get_json()
    assert data["status"] == "success"
    assert data["prediction"]["plant_id"] == "PVDAQ-10"
    assert data["prediction"]["prediction_model_name"] == "SolSense-v2.0"
    assert data["prediction"]["deviation_percent"] is not None
    assert data["ml_output"]["capacity_kw"] == 1.12

    # Verify DB persistence & GET /api/predictions retrieval
    with app.app_context():
        assert PredictionResult.query.count() == 1

    get_res = client.get("/api/predictions?plant_id=PVDAQ-10")
    assert get_res.status_code == 200
    assert get_res.get_json()["total"] == 1


def test_predict_capacity_scaling_from_db(client, seed_plants):
    r_small = client.post("/api/predict", json={
        "plant_id": "PVDAQ-10",
        "timestamp": "2023-01-01T12:00:00",
        "solar_irradiance": 800.0,
    }).get_json()

    r_large = client.post("/api/predict", json={
        "plant_id": "PLANT-500",
        "timestamp": "2023-01-01T12:00:00",
        "solar_irradiance": 800.0,
    }).get_json()

    assert r_small["ml_output"]["predicted_normalized_power"] == pytest.approx(
        r_large["ml_output"]["predicted_normalized_power"], abs=1e-6
    )
    assert r_large["prediction"]["predicted_solar_power"] > r_small["prediction"]["predicted_solar_power"] * 400


def test_predict_missing_plant_returns_404(client):
    res = client.post("/api/predict", json={
        "plant_id": "NON_EXISTENT",
        "timestamp": "2023-01-01T12:00:00",
        "solar_irradiance": 800.0,
    })
    assert res.status_code == 404


def test_predict_invalid_inputs_return_400(client, seed_plants):
    # Missing irradiance
    r1 = client.post("/api/predict", json={"plant_id": "PVDAQ-10", "timestamp": "2023-01-01T12:00:00"})
    assert r1.status_code == 400

    # Invalid timestamp
    r2 = client.post("/api/predict", json={"plant_id": "PVDAQ-10", "timestamp": "bad-ts", "solar_irradiance": 500.0})
    assert r2.status_code == 400

    # Invalid JSON body
    r3 = client.post("/api/predict", data="not-json", content_type="application/json")
    assert r3.status_code == 400


def test_predict_missing_model_returns_503(app, seed_plants, tmp_path):
    with app.app_context():
        with pytest.raises(PredictionServiceError) as exc_info:
            create_and_store_prediction({
                "plant_id": "PVDAQ-10",
                "timestamp": "2023-01-01T12:00:00",
                "solar_irradiance": 800.0,
            }, model_path=tmp_path / "missing.joblib")
        assert exc_info.value.status_code == 503


def test_predict_db_rollback_on_commit_failure(app, seed_plants):
    with app.app_context():
        with patch.object(db.session, "commit", side_effect=RuntimeError("DB write error")):
            with pytest.raises(PredictionServiceError) as exc_info:
                create_and_store_prediction({
                    "plant_id": "PVDAQ-10",
                    "timestamp": "2023-01-01T12:00:00",
                    "solar_irradiance": 800.0,
                })
            assert exc_info.value.status_code == 500
        assert PredictionResult.query.count() == 0
