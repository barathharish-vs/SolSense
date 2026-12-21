"""Comprehensive Phase 2 tests for 9-table schema, adapters, ingestion, and APIs."""
import io
import json
import openpyxl
import pytest
from app import create_app
from app.extensions import db
from app.models import Plant, SolarDataSource, SolarDevice, SolarReading, SolarStringReading
from conftest import AuthenticatedClient, TEST_UID, enable_test_firebase_auth


@pytest.fixture
def app():
    app = create_app('testing')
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
def seed_plant(app):
    with app.app_context():
        p = Plant(id='plant_alpha', name='Alpha Array', location='Sector 4', capacity_kw=500.0, owner_uid=TEST_UID)
        db.session.add(p)
        db.session.commit()
    return 'plant_alpha'


def test_one_active_live_source_and_csv_restriction(client, seed_plant):
    # Register simulation source & activate
    r1 = client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'python_simulation',
        'source_name': 'Sim Engine',
        'activate': True,
    })
    assert r1.status_code == 201
    s1_id = r1.get_json()['source']['id']
    assert r1.get_json()['source']['is_active'] is True

    # Register esp32 source & activate -> should deactivate s1
    r2 = client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'esp32_sensor',
        'source_name': 'ESP32 Node',
        'activate': True,
    })
    assert r2.status_code == 201
    s2_id = r2.get_json()['source']['id']

    sources = client.get(f'/api/sources?plant_id={seed_plant}').get_json()['sources']
    active_ids = [s['id'] for s in sources if s['is_active']]
    assert active_ids == [s2_id]

    # Historical CSV cannot be activated as live
    r_csv = client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'csv_historical',
        'source_name': 'Old CSV',
        'activate': True,
    })
    assert r_csv.status_code == 400


def test_null_vs_zero_and_partial_payload(client, seed_plant):
    client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'python_simulation',
        'source_name': 'Sim',
        'activate': True,
    })

    # Partial payload: ac_power=0.0 (measured zero), energy_generated=None (unavailable)
    res = client.post('/api/ingest/solar?mode=live', json={
        'plant_id': seed_plant,
        'source_type': 'python_simulation',
        'timestamp': '2026-12-15T02:00:00Z',
        'is_simulated': True,
        'measurements': {
            'ac_power': 0.0,
            'energy_generated': None,
        },
        'strings': [],
    })
    assert res.status_code == 201
    reading = res.get_json()['reading']
    assert reading['ac_power'] == 0.0
    assert reading['actual_power'] == 0.0
    assert reading['energy_generated'] is None
    assert reading['dc_voltage'] is None
    assert reading['is_simulated'] is True


def test_simulation_ingestion_and_strings_cascade(client, app, seed_plant):
    client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'python_simulation',
        'source_name': 'Sim',
        'activate': True,
    })
    res = client.post('/api/ingest/simulate', json={'plant_id': seed_plant, 'scenario': 'normal'})
    assert res.status_code == 201
    reading = res.get_json()['reading']
    assert reading['is_simulated'] is True
    assert len(reading['strings']) == 2

    # Cascade delete check
    with app.app_context():
        assert SolarStringReading.query.count() == 2
        sr = db.session.get(SolarReading, reading['id'])
        db.session.delete(sr)
        db.session.commit()
        assert SolarStringReading.query.count() == 0


def test_csv_and_excel_import_while_live_source_active(client, seed_plant):
    # Activate live simulation source
    s_live = client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'python_simulation',
        'source_name': 'Live Sim',
        'activate': True,
    }).get_json()['source']

    # 1. CSV import
    csv_content = b"ts,ac_kw,irr\n2026-12-14T10:00:00Z,12.5,600\n2026-12-14T11:00:00Z,-5.0,700\n"
    mapping = json.dumps({'timestamp': 'ts', 'ac_power': 'ac_kw', 'solar_irradiance': 'irr'})
    res_csv = client.post('/api/ingest/csv', data={
        'plant_id': seed_plant,
        'column_mapping': mapping,
        'file': (io.BytesIO(csv_content), 'hist.csv'),
    }, content_type='multipart/form-data')
    assert res_csv.status_code == 201
    summary = res_csv.get_json()['summary']
    assert summary['accepted'] == 1
    assert summary['rejected'] == 1  # negative ac_kw rejected

    # 2. Excel (.xlsx) import
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(['ts', 'ac_kw'])
    ws.append(['2026-12-13T12:00:00Z', 18.2])
    xlsx_buf = io.BytesIO()
    wb.save(xlsx_buf)
    xlsx_buf.seek(0)

    res_xlsx = client.post('/api/ingest/csv', data={
        'plant_id': seed_plant,
        'column_mapping': json.dumps({'timestamp': 'ts', 'ac_power': 'ac_kw'}),
        'file': (xlsx_buf, 'hist.xlsx'),
    }, content_type='multipart/form-data')
    assert res_xlsx.status_code == 201
    assert res_xlsx.get_json()['summary']['accepted'] == 1

    # Verify live source remained active
    sources = client.get(f'/api/sources?plant_id={seed_plant}').get_json()['sources']
    active = [s for s in sources if s['is_active']]
    assert len(active) == 1 and active[0]['id'] == s_live['id']


def test_esp32_device_auth_and_ingestion(client, seed_plant):
    # Activate ESP32 source
    client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'esp32_sensor',
        'source_name': 'ESP32',
        'activate': True,
    })

    # Register device
    dev_res = client.post('/api/devices', json={
        'id': 'ESP32-01',
        'plant_id': seed_plant,
        'device_type': 'esp32',
        'name': 'Roof Node 1',
        'serial_number': 'SN-998877',
    })
    assert dev_res.status_code == 201
    api_key = dev_res.get_json()['api_key']
    assert 'api_key_hash' not in dev_res.get_json()['device']

    # Auth failure
    bad_res = client.post('/api/ingest/esp32', headers={
        'X-Device-Id': 'ESP32-01',
        'X-Device-Key': 'wrong_key',
    }, json={'timestamp': '2026-12-15T12:00:00Z', 'p_ac': 4.5})
    assert bad_res.status_code == 401

    # Valid auth & ingestion
    ok_res = client.post('/api/ingest/esp32', headers={
        'X-Device-Id': 'ESP32-01',
        'X-Device-Key': api_key,
    }, json={'timestamp': '2026-12-15T12:00:00Z', 'p_ac': 4.5, 'temp_c': 41.2})
    assert ok_res.status_code == 201
    assert ok_res.get_json()['reading']['device_id'] == 'ESP32-01'
    assert ok_res.get_json()['reading']['is_simulated'] is False

    # Duplicate rejection
    dup_res = client.post('/api/ingest/esp32', headers={
        'X-Device-Id': 'ESP32-01',
        'X-Device-Key': api_key,
    }, json={'timestamp': '2026-12-15T12:00:00Z', 'p_ac': 4.5})
    assert dup_res.status_code == 409


def test_college_inverter_contract(client, seed_plant):
    client.post('/api/sources', json={
        'plant_id': seed_plant,
        'source_type': 'college_inverter',
        'source_name': 'College Inverter',
        'activate': True,
    })
    res = client.post('/api/ingest/inverter', json={
        'plant_id': seed_plant,
        'payload': {
            'timestamp': '2026-12-15T13:00:00Z',
            'ac_power_kw': 120.5,
            'total_yield_kwh': 54320.0,
        },
    })
    assert res.status_code == 201
    r = res.get_json()['reading']
    assert r['ac_power'] == 120.5
    assert r['cumulative_energy_kwh'] == 54320.0
    assert r['energy_generated'] is None


def test_pvdaq_watt_to_kw_scaling_and_nighttime_negative_warning(client, app, seed_plant):
    # Daytime row (808.59 W -> 0.80859 kW), nighttime row (-3.91 W -> -0.00391 kW, irr -11.52),
    # and clearly invalid row (-5000 W -> -5.0 kW, exceeds -0.05 kW tolerance)
    csv_content = (
        b"measured_on,ac_power__423,dc_power__422,poa_irradiance__421\n"
        b"2023-01-01 12:00:00,808.59,980.37,901.49\n"
        b"2023-01-01 00:00:00,-3.9144,-8.1769,-11.524\n"
        b"2023-01-01 01:00:00,-5000.0,-8.0,0.0\n"
    )
    mapping = json.dumps({
        'timestamp': 'measured_on',
        'ac_power': 'ac_power__423',
        'dc_power': 'dc_power__422',
        'solar_irradiance': 'poa_irradiance__421',
    })
    unit_scales = json.dumps({'ac_power': 0.001, 'dc_power': 0.001})

    res = client.post('/api/ingest/csv', data={
        'plant_id': seed_plant,
        'column_mapping': mapping,
        'unit_scales': unit_scales,
        'file': (io.BytesIO(csv_content), 'pvdaq_sample.csv'),
    }, content_type='multipart/form-data')

    assert res.status_code == 201
    summary = res.get_json()['summary']
    assert summary['accepted'] == 2
    assert summary['rejected'] == 1

    with app.app_context():
        readings = SolarReading.query.filter_by(plant_id=seed_plant).order_by(SolarReading.timestamp.asc()).all()
        assert len(readings) == 2

        night, day = readings[0], readings[1]
        assert night.validation_status == 'warning'
        assert float(night.solar_irradiance) < 0  # preserved raw negative sensor offset
        assert float(night.ac_power) <= 0         # not inflated to positive
        assert night.energy_generated is None
        assert night.cumulative_energy_kwh is None

        assert day.validation_status == 'valid'
        assert abs(float(day.ac_power) - 0.81) < 0.01
        assert abs(float(day.dc_power) - 0.98) < 0.01


def test_dashboard_pvdaq10_default_plant_hourly_aggregation_and_missing_predictions(client, app):
    with app.app_context():
        p = Plant(id='PVDAQ-10', name='NREL CIS -1', location='Golden, CO', capacity_kw=1.12, owner_uid=TEST_UID)
        db.session.add(p)
        db.session.flush()
        # Two readings in hour 12, one reading in hour 13, no PredictionResult, no SolarStringReading
        from datetime import datetime
        r1 = SolarReading(plant_id='PVDAQ-10', timestamp=datetime(2023, 1, 1, 12, 0), ac_power=0.800, actual_power=0.800, source_type='csv_historical')
        r2 = SolarReading(plant_id='PVDAQ-10', timestamp=datetime(2023, 1, 1, 12, 1), ac_power=0.820, actual_power=0.820, source_type='csv_historical')
        r3 = SolarReading(plant_id='PVDAQ-10', timestamp=datetime(2023, 1, 1, 13, 0), ac_power=0.750, actual_power=0.750, source_type='csv_historical')
        db.session.add_all([r1, r2, r3])
        db.session.commit()

    # Call /api/dashboard WITHOUT ?plant_id= -> should default to PVDAQ-10
    res = client.get('/api/dashboard')
    assert res.status_code == 200
    data = res.get_json()
    assert data['data_source'] == 'mysql_database'
    assert data['is_demonstration_data'] is False
    assert data['plant_id'] == 'PVDAQ-10'
    assert data['plant_name'] == 'NREL CIS -1'

    metrics = {m['id']: m for m in data['summary_metrics']}
    assert metrics['actual-power']['value'] == '0.750'
    assert metrics['predicted-power']['value'] == 'N/A'
    assert metrics['performance-deviation']['value'] == 'N/A'
    assert metrics['system-health']['value'] == 'N/A'

    # Hourly aggregation: 12:00 (avg 0.81) and 13:00 (avg 0.75), predicted=None
    assert len(data['generation_history']) == 2
    assert data['generation_history'][0] == {'time': '12:00', 'actual': 0.81, 'predicted': None}
    assert data['generation_history'][1] == {'time': '13:00', 'actual': 0.75, 'predicted': None}

    # Empty telemetry_table when no SolarStringReading exists
    assert data['telemetry_table'] == []


