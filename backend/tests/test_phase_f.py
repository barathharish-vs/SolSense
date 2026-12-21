"""Tests for SolSense Phase F: Fault Detection & Alert Management."""
from datetime import datetime
import pytest
from app import create_app
from app.extensions import db
from app.models import FaultAlert, Plant, PredictionResult, SolarReading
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
def seed_data(app):
    with app.app_context():
        p = Plant(id="PVDAQ-10", name="NREL CIS -1", location="Golden, CO", capacity_kw=1.12, owner_uid=TEST_UID)
        db.session.add(p)
        db.session.flush()

        # Critical deviation (-40%) -> real
        pr_crit = PredictionResult(
            plant_id="PVDAQ-10",
            timestamp=datetime(2026, 12, 19, 12, 0),
            predicted_solar_power=1.0,
            actual_solar_power=0.6,
            prediction_model_name="SolSense-v2.0",
            deviation_percent=-40.0,
        )
        # Warning deviation (-20%) -> real
        pr_warn = PredictionResult(
            plant_id="PVDAQ-10",
            timestamp=datetime(2026, 12, 19, 13, 0),
            predicted_solar_power=1.0,
            actual_solar_power=0.8,
            prediction_model_name="SolSense-v2.0",
            deviation_percent=-20.0,
        )
        # Simulated reading at 14:00 -> must NOT generate real alert
        sim_sr = SolarReading(
            plant_id="PVDAQ-10",
            timestamp=datetime(2026, 12, 19, 14, 0),
            ac_power=0.2,
            is_simulated=True,
            source_type="python_simulation",
        )
        pr_sim = PredictionResult(
            plant_id="PVDAQ-10",
            timestamp=datetime(2026, 12, 19, 14, 0),
            predicted_solar_power=1.0,
            actual_solar_power=0.2,
            prediction_model_name="SolSense-v2.0",
            deviation_percent=-80.0,
        )
        db.session.add_all([pr_crit, pr_warn, sim_sr, pr_sim])
        db.session.commit()


def test_evaluate_faults_and_duplicate_prevention(client, app, seed_data):
    r1 = client.post("/api/faults/evaluate", json={"plant_id": "PVDAQ-10"})
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert d1["created_count"] == 2
    assert d1["skipped_simulated"] == 1

    # Re-run -> duplicates prevented
    r2 = client.post("/api/faults/evaluate", json={"plant_id": "PVDAQ-10"})
    assert r2.status_code == 200
    assert r2.get_json()["created_count"] == 0
    assert r2.get_json()["skipped_duplicates"] == 2

    # Verify filtering
    all_res = client.get("/api/faults?plant_id=PVDAQ-10&filter=all").get_json()
    assert all_res["is_demonstration_data"] is False
    assert all_res["critical_count"] == 1
    assert all_res["warning_count"] == 1
    assert all_res["health_score"] is None

    crit_res = client.get("/api/faults?plant_id=PVDAQ-10&filter=critical").get_json()
    assert crit_res["total_anomalies"] == 1
    alert_id = crit_res["anomalies"][0]["id"]

    # Update status -> Acknowledged -> Resolved
    p1 = client.patch(f"/api/faults/{alert_id}", json={"status": "Acknowledged"})
    assert p1.status_code == 200
    assert p1.get_json()["alert"]["status"] == "Acknowledged"

    p2 = client.patch(f"/api/faults/{alert_id}", json={"status": "Resolved"})
    assert p2.status_code == 200
    assert p2.get_json()["alert"]["status"] == "Resolved"


def test_faults_invalid_and_missing_ids(client, seed_data):
    assert client.get("/api/faults?filter=bogus").status_code == 400
    assert client.post("/api/faults/evaluate", json={"plant_id": "MISSING"}).status_code == 404
    assert client.patch("/api/faults/NO-SUCH-ID", json={"status": "Resolved"}).status_code == 404
    assert client.patch("/api/faults/NO-SUCH-ID", json={"status": "InvalidStatus"}).status_code == 404


def test_reconcile_predictions_with_actuals_and_auto_fault(client, app):
    with app.app_context():
        p = Plant(id="PVDAQ-10", name="NREL CIS -1", location="Golden, CO", capacity_kw=1.12, owner_uid=TEST_UID)
        db.session.add(p)
        db.session.flush()

        # 1. Exact matching real valid reading at 12:00 (0.6 kW vs 1.0 kW pred -> -40% critical)
        sr_match = SolarReading(
            plant_id="PVDAQ-10",
            timestamp=datetime(2023, 1, 1, 12, 0),
            ac_power=0.6,
            is_simulated=False,
            validation_status="valid",
            source_type="csv_historical",
        )
        pr_match = PredictionResult(
            plant_id="PVDAQ-10",
            timestamp=datetime(2023, 1, 1, 12, 0),
            predicted_solar_power=1.0,
            actual_solar_power=None,
            prediction_model_name="SolSense-v2.0",
            deviation_percent=None,
        )
        # 2. Unmatched prediction at 13:00 -> must stay NULL
        pr_unmatched = PredictionResult(
            plant_id="PVDAQ-10",
            timestamp=datetime(2023, 1, 1, 13, 0),
            predicted_solar_power=0.9,
            actual_solar_power=None,
            prediction_model_name="SolSense-v2.0",
            deviation_percent=None,
        )
        # 3. Simulated reading at 14:00 -> must NOT be reconciled
        sr_sim = SolarReading(
            plant_id="PVDAQ-10",
            timestamp=datetime(2023, 1, 1, 14, 0),
            ac_power=0.1,
            is_simulated=True,
            validation_status="valid",
            source_type="python_simulation",
        )
        pr_sim = PredictionResult(
            plant_id="PVDAQ-10",
            timestamp=datetime(2023, 1, 1, 14, 0),
            predicted_solar_power=1.0,
            actual_solar_power=None,
            prediction_model_name="SolSense-v2.0",
            deviation_percent=None,
        )
        db.session.add_all([sr_match, pr_match, pr_unmatched, sr_sim, pr_sim])
        db.session.commit()

    # POST /api/faults/evaluate should reconcile first, then evaluate
    res = client.post("/api/faults/evaluate", json={"plant_id": "PVDAQ-10"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["reconciliation"]["updated"] == 1
    assert body["reconciliation"]["unmatched"] == 2
    assert body["created_count"] == 1
    assert body["alerts"][0]["severity"] == "critical"

    with app.app_context():
        p_m = PredictionResult.query.filter_by(timestamp=datetime(2023, 1, 1, 12, 0)).first()
        p_u = PredictionResult.query.filter_by(timestamp=datetime(2023, 1, 1, 13, 0)).first()
        p_s = PredictionResult.query.filter_by(timestamp=datetime(2023, 1, 1, 14, 0)).first()
        assert float(p_m.actual_solar_power) == pytest.approx(0.6)
        assert float(p_m.deviation_percent) == pytest.approx(-40.0)
        assert p_u.actual_solar_power is None
        assert p_s.actual_solar_power is None

