"""Routes for unified solar data ingestion across all four sources."""
import json
from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.adapters import CsvExcelAdapter, SimulationAdapter, Esp32Adapter, CollegeInverterAdapter
from app.services.device_service import authenticate_device, DeviceServiceError
from app.services.ingestion_service import ingest_solar_reading, IngestionError

ingestion_bp = Blueprint('ingestion', __name__)


@ingestion_bp.route('/ingest/solar', methods=['POST'])
@require_firebase_auth
def ingest_canonical():
    """Common canonical ingestion endpoint (user-authenticated)."""
    uid = g.firebase_user['uid']
    payload = request.get_json() or {}
    plant_id = payload.get('plant_id')
    if not get_owned_plant(plant_id, uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404

    mode = request.args.get('mode', 'live')
    try:
        reading = ingest_solar_reading(payload, mode=mode)
        return jsonify({'status': 'success', 'reading': reading.to_dict()}), 201
    except IngestionError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code


@ingestion_bp.route('/ingest/csv', methods=['POST'])
@require_firebase_auth
def ingest_csv():
    """Historical CSV/Excel upload endpoint (user-authenticated)."""
    uid = g.firebase_user['uid']
    plant_id = request.form.get('plant_id')
    mapping_raw = request.form.get('column_mapping')
    file = request.files.get('file')

    if not plant_id or not mapping_raw or not file:
        return jsonify({'status': 'error', 'message': 'plant_id, column_mapping, and file are required'}), 400

    if not get_owned_plant(plant_id, uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404

    try:
        column_mapping = json.loads(mapping_raw)
    except json.JSONDecodeError:
        return jsonify({'status': 'error', 'message': 'column_mapping must be valid JSON'}), 400

    unit_scales_raw = request.form.get('unit_scales')
    unit_scales = None
    if unit_scales_raw:
        try:
            unit_scales = json.loads(unit_scales_raw)
        except json.JSONDecodeError:
            return jsonify({'status': 'error', 'message': 'unit_scales must be valid JSON'}), 400

    adapter = CsvExcelAdapter()
    try:
        summary = adapter.bulk_import(
            plant_id=plant_id,
            filename=file.filename or 'upload.csv',
            file_bytes=file.read(),
            column_mapping=column_mapping,
            unit_scales=unit_scales,
        )
        return jsonify({'status': 'success', 'summary': summary}), 201
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 400


@ingestion_bp.route('/ingest/simulate', methods=['POST'])
@require_firebase_auth
def ingest_simulation():
    """Controlled Python simulation ingestion endpoint (user-authenticated)."""
    uid = g.firebase_user['uid']
    data = request.get_json() or {}
    plant_id = data.get('plant_id')
    if not plant_id:
        return jsonify({'status': 'error', 'message': "Missing required field 'plant_id'"}), 400
    if not get_owned_plant(plant_id, uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404

    adapter = SimulationAdapter()
    try:
        reading = adapter.run_and_ingest(plant_id=plant_id, scenario=data.get('scenario', 'normal'))
        return jsonify({'status': 'success', 'reading': reading.to_dict()}), 201
    except IngestionError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code


@ingestion_bp.route('/ingest/esp32', methods=['POST'])
def ingest_esp32():
    """Authenticated ESP32 sensor ingestion endpoint (preserves device API-key auth)."""
    device_id = request.headers.get('X-Device-Id')
    api_key = request.headers.get('X-Device-Key')
    try:
        device = authenticate_device(device_id, api_key)
    except DeviceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code

    raw_data = request.get_json() or {}
    adapter = Esp32Adapter()
    try:
        payload = adapter.to_canonical(raw_data, plant_id=device.plant_id, device_id=device.id)
        reading = ingest_solar_reading(payload, mode='live')
        return jsonify({'status': 'success', 'reading': reading.to_dict()}), 201
    except (ValueError, IngestionError) as exc:
        code = getattr(exc, 'status_code', 400)
        return jsonify({'status': 'error', 'message': str(exc)}), code


@ingestion_bp.route('/ingest/inverter', methods=['POST'])
@require_firebase_auth
def ingest_inverter():
    """College solar inverter ingestion contract endpoint (user-authenticated)."""
    uid = g.firebase_user['uid']
    data = request.get_json() or {}
    plant_id = data.get('plant_id')
    raw_data = data.get('payload')
    if not plant_id or not isinstance(raw_data, dict):
        return jsonify({'status': 'error', 'message': "Missing 'plant_id' or 'payload' object"}), 400
    if not get_owned_plant(plant_id, uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404

    adapter = CollegeInverterAdapter(field_mapping=data.get('field_mapping'))
    try:
        payload = adapter.to_canonical(raw_data, plant_id=plant_id, device_id=data.get('device_id'))
        reading = ingest_solar_reading(payload, mode='live')
        return jsonify({'status': 'success', 'reading': reading.to_dict()}), 201
    except (ValueError, IngestionError) as exc:
        code = getattr(exc, 'status_code', 400)
        return jsonify({'status': 'error', 'message': str(exc)}), code
