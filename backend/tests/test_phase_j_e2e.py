"""
Phase J: Full End-to-End Integration Test for SolSense.
Exercises the complete pipeline against an isolated test database:
  Plant -> CSV Ingestion -> DB Storage -> ML Prediction -> Reconciliation ->
  Fault Evaluation (duplicate prevention + status update) -> Analytics & CSV Export ->
  Dashboard -> Solar Performance -> Settings PUT/GET persistence.
"""
import io
import pytest
from app import create_app
from app.extensions import db
from app.models import FaultAlert, Plant, PredictionResult, SolarReading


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


def test_full_end_to_end_solsense_pipeline(client, app):
    # 1. Create plant
    plant_res = client.post(
        "/api/plants",
        json={
            "id": "E2E-PLANT-1",
            "name": "E2E Test Solar Plant",
            "location": "Golden, CO",
            "capacity_kw": 10.0,
            "latitude": 39.7404,
            "longitude": -105.1774,
        },
    )
    assert plant_res.status_code in (200, 201)

    # 2. Ingest CSV reading with W-to-kW scaling and valid daytime measurement
    csv_content = (
        "measured_on,ac_power__423,dc_power__422,poa_irradiance__421,module_temp_1__429\n"
        "2026-06-15 12:00:00,2000.0,2100.0,800.0,45.0\n"
    )
    ingest_res = client.post(
        "/api/ingest/csv",
        data={
            "plant_id": "E2E-PLANT-1",
            "source_name": "E2E Historical CSV",
            "file": (io.BytesIO(csv_content.encode("utf-8")), "e2e_sample.csv"),
            "column_mapping": (
                '{"timestamp":"measured_on","ac_power":"ac_power__423",'
                '"dc_power":"dc_power__422","solar_irradiance":"poa_irradiance__421",'
                '"panel_temperature":"module_temp_1__429"}'
            ),
            "unit_scales": '{"ac_power":0.001,"dc_power":0.001}',
        },
        content_type="multipart/form-data",
    )
    assert ingest_res.status_code in (200, 201), ingest_res.get_data(as_text=True)

    with app.app_context():
        readings = SolarReading.query.filter_by(plant_id="E2E-PLANT-1").all()
        assert len(readings) == 1
        assert float(readings[0].ac_power) == pytest.approx(2.0, abs=1e-4)
        assert readings[0].is_simulated is False
        assert readings[0].energy_generated is None

    # 3. Run ML prediction at the exact same timestamp
    pred_res = client.post(
        "/api/predict",
        json={
            "plant_id": "E2E-PLANT-1",
            "timestamp": "2026-06-15T12:00:00",
            "solar_irradiance": 800.0,
            "panel_temperature": 45.0,
        },
    )
    assert pred_res.status_code in (200, 201), pred_res.get_data(as_text=True)

    # 4. Evaluate faults (triggers prediction-to-actual reconciliation first)
    eval_res_1 = client.post("/api/faults/evaluate", json={"plant_id": "E2E-PLANT-1"})
    assert eval_res_1.status_code == 200
    eval_body_1 = eval_res_1.get_json()
    assert eval_body_1["status"] == "success"

    # Second run must prevent duplicate alerts
    eval_res_2 = client.post("/api/faults/evaluate", json={"plant_id": "E2E-PLANT-1"})
    assert eval_res_2.status_code == 200

    with app.app_context():
        pred = PredictionResult.query.filter_by(plant_id="E2E-PLANT-1").first()
        assert pred is not None
        assert pred.actual_solar_power is not None
        assert float(pred.actual_solar_power) == pytest.approx(2.0, abs=1e-4)
        alerts = FaultAlert.query.filter_by(plant_id="E2E-PLANT-1").all()
        assert len(alerts) <= 1

    # 5. Analytics report + CSV export
    ana_res = client.get("/api/analytics?plant_id=E2E-PLANT-1&period=daily")
    assert ana_res.status_code == 200
    ana = ana_res.get_json()
    assert ana["data_source"] == "mysql_database"
    assert ana["is_demonstration_data"] is False
    assert ana["generation"]["reading_count"] == 1
    assert ana["generation"]["total_energy_kwh"] is None
    assert ana["prediction_performance"]["evaluated_count"] == 1

    csv_res = client.get("/api/analytics/export/csv?plant_id=E2E-PLANT-1&period=daily")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    assert "E2E-PLANT-1" in csv_res.get_data(as_text=True)

    # 6. Dashboard & Solar Performance endpoints
    dash_res = client.get("/api/dashboard?plant_id=E2E-PLANT-1")
    assert dash_res.status_code == 200
    dash = dash_res.get_json()
    assert dash["data_source"] == "mysql_database"
    assert dash["is_demonstration_data"] is False
    assert dash["plant_id"] == "E2E-PLANT-1"
    assert dash["telemetry_table"] == []

    solar_res = client.get("/api/solar?plant_id=E2E-PLANT-1&start_date=2026-06-15&end_date=2026-06-15")
    assert solar_res.status_code == 200
    solar = solar_res.get_json()
    assert solar["data_source"] == "mysql_database"
    assert len(solar["readings"]) == 1
    assert solar["strings"] == []

    # 7. Settings PUT / fresh GET persistence
    put_res = client.put(
        "/api/settings",
        json={
            "user_name": "E2E Operator",
            "email": "e2e@solsense.local",
            "critical_voltage_drop": 20.0,
            "inverter_temp_alert": 68.0,
            "email_alerts": True,
            "sms_alerts": False,
            "daily_report_summary": True,
        },
    )
    assert put_res.status_code == 200

    get_res = client.get("/api/settings")
    assert get_res.status_code == 200
    sett = get_res.get_json()
    assert sett["data_source"] == "mysql_database"
    assert sett["profile"]["name"] == "E2E Operator"
    assert sett["thresholds"]["critical_voltage_drop"] == 20.0
