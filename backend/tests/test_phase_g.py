"""Tests for SolSense Phase G: Analytics & Reports."""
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
def seed_analytics(app):
    with app.app_context():
        p = Plant(id="PVDAQ-10", name="NREL CIS -1", location="Golden, CO", capacity_kw=1.12, owner_uid=TEST_UID)
        db.session.add(p)
        db.session.flush()

        # Real valid readings across two days
        r1 = SolarReading(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 1, 12, 0), ac_power=0.8, energy_generated=0.2, is_simulated=False, validation_status="valid", source_type="csv_historical")
        r2 = SolarReading(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 2, 12, 0), ac_power=0.6, energy_generated=0.15, is_simulated=False, validation_status="valid", source_type="csv_historical")
        # Simulated reading -> excluded
        r_sim = SolarReading(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 3, 12, 0), ac_power=5.0, energy_generated=10.0, is_simulated=True, validation_status="valid", source_type="python_simulation")
        # Warning reading -> excluded from real valid analytics
        r_warn = SolarReading(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 1, 0, 0), ac_power=-0.003, is_simulated=False, validation_status="warning", source_type="csv_historical")

        # Matched predictions (one with zero actual to verify safe MAPE)
        pr1 = PredictionResult(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 1, 12, 0), predicted_solar_power=1.0, actual_solar_power=0.8, prediction_model_name="SolSense-v2.0", deviation_percent=-20.0)
        pr2 = PredictionResult(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 2, 12, 0), predicted_solar_power=0.5, actual_solar_power=0.0, prediction_model_name="SolSense-v2.0", deviation_percent=-100.0)
        # Unmatched prediction -> excluded from metrics
        pr_null = PredictionResult(plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 4, 12, 0), predicted_solar_power=0.7, actual_solar_power=None, prediction_model_name="SolSense-v2.0")

        # Fault alerts
        f1 = FaultAlert(id="F1", plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 1, 12, 0), fault_category="Underperformance", severity="warning", description="Test warning", status="Open Investigation")
        f2 = FaultAlert(id="F2", plant_id="PVDAQ-10", timestamp=datetime(2023, 1, 2, 12, 0), fault_category="Severe Drop", severity="critical", description="Test critical", status="Resolved")

        db.session.add_all([r1, r2, r_sim, r_warn, pr1, pr2, pr_null, f1, f2])
        db.session.commit()


def test_analytics_report_real_calculations_and_exclusions(client, seed_analytics):
    res = client.get("/api/analytics?plant_id=PVDAQ-10&period=daily")
    assert res.status_code == 200
    d = res.get_json()
    assert d["is_demonstration_data"] is False
    assert d["data_source"] == "mysql_database"

    # Only 2 valid real readings counted (simulated + warning excluded)
    assert d["generation"]["reading_count"] == 2
    assert d["generation"]["total_energy_kwh"] == pytest.approx(0.35)
    assert d["generation"]["peak_power_kw"] == pytest.approx(0.8)
    assert len(d["generation"]["trend"]) == 2

    # Prediction metrics: pr1 (|0.8-1.0|=0.2), pr2 (|0.0-0.5|=0.5) -> MAE=0.35
    pred = d["prediction_performance"]
    assert pred["evaluated_count"] == 2
    assert pred["mae_kw"] == pytest.approx(0.35)
    assert pred["mape_pct"] == pytest.approx(25.0)  # only pr1 has non-zero actual: 0.2/0.8*100
    assert pred["accuracy_pct"] == pytest.approx(75.0)

    # Fault stats
    f = d["fault_analytics"]
    assert f["total_alerts"] == 2
    assert f["critical_count"] == 1
    assert f["warning_count"] == 1
    assert f["active_count"] == 1
    assert f["resolved_count"] == 1


def test_analytics_date_filter_and_csv_export(client, seed_analytics):
    res = client.get("/api/analytics?plant_id=PVDAQ-10&period=custom&start_date=2023-01-01&end_date=2023-01-01")
    assert res.status_code == 200
    assert res.get_json()["generation"]["reading_count"] == 1

    csv_res = client.get("/api/analytics/export/csv?plant_id=PVDAQ-10&period=daily")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    assert "SolSense Analytics Report" in csv_res.get_data(as_text=True)


def test_analytics_empty_and_errors(client, app):
    empty = client.get("/api/analytics")
    assert empty.status_code == 404

    with app.app_context():
        db.session.add(Plant(id="PVDAQ-10", name="NREL CIS -1", location="Golden, CO", capacity_kw=1.12, owner_uid=TEST_UID))
        db.session.commit()

    assert client.get("/api/analytics?period=invalid").status_code == 400
    assert client.get("/api/analytics?plant_id=NO_SUCH").status_code == 404
    assert client.get("/api/analytics?start_date=2023-01-10&end_date=2023-01-01").status_code == 400
