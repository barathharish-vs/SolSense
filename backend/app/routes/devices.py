"""Routes for physical device registration and status."""
from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services.device_service import register_device, list_devices, DeviceServiceError

devices_bp = Blueprint('devices', __name__)


@devices_bp.route('/devices', methods=['GET'])
@require_firebase_auth
def get_devices():
    uid = g.firebase_user['uid']
    plant_id = request.args.get('plant_id')
    if plant_id:
        if not get_owned_plant(plant_id, uid):
            return jsonify({'status': 'error', 'message': 'Plant not found'}), 404
        devices = list_devices(plant_id=plant_id)
    else:
        owned_ids = [p.id for p in Plant.query.filter_by(owner_uid=uid).all()]
        devices = [d for d in list_devices() if d.plant_id in owned_ids]
    return jsonify({
        'status': 'success',
        'total': len(devices),
        'devices': [d.to_dict() for d in devices],
    }), 200


@devices_bp.route('/devices', methods=['POST'])
@require_firebase_auth
def create_device():
    uid = g.firebase_user['uid']
    data = request.get_json() or {}
    for field in ('id', 'plant_id', 'device_type', 'name'):
        if not data.get(field):
            return jsonify({'status': 'error', 'message': f"Missing required field '{field}'"}), 400

    if not get_owned_plant(data['plant_id'], uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404

    try:
        device, raw_api_key = register_device(
            device_id=data['id'],
            plant_id=data['plant_id'],
            device_type=data['device_type'],
            name=data['name'],
            serial_number=data.get('serial_number'),
        )
        return jsonify({
            'status': 'success',
            'device': device.to_dict(),
            'api_key': raw_api_key,
            'notice': 'Store this API key securely; it will not be shown again.',
        }), 201
    except DeviceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code
