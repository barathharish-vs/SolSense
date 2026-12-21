from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services import get_weather_telemetry
from app.services.weather_service import WeatherServiceError, sync_plant_weather

weather_bp = Blueprint('weather', __name__)


@weather_bp.route('/weather', methods=['GET'])
@require_firebase_auth
def weather():
    """GET /api/weather - Returns weather telemetry strictly for an owned plant."""
    uid = g.firebase_user['uid']
    plant_id = request.args.get('plant_id')
    if plant_id:
        plant = get_owned_plant(plant_id, uid)
        if not plant:
            return jsonify({"status": "error", "message": "Plant not found"}), 404
    else:
        plant = Plant.query.filter_by(owner_uid=uid).order_by(Plant.created_at.asc()).first()
        if not plant:
            return jsonify({"status": "error", "message": "No owned plant found"}), 404

    range_param = request.args.get('range', '7D')
    data = get_weather_telemetry(plant_id=plant.id, range_param=range_param)
    return jsonify(data), 200


@weather_bp.route('/weather/sync', methods=['POST'])
@require_firebase_auth
def sync_weather():
    """POST /api/weather/sync - Fetch and store weather observation for an owned plant only."""
    uid = g.firebase_user['uid']
    payload = request.get_json(silent=True) or {}
    plant_id = payload.get('plant_id')
    if plant_id:
        plant = get_owned_plant(plant_id, uid)
        if not plant:
            return jsonify({"status": "error", "message": "Plant not found"}), 404
    else:
        plant = Plant.query.filter_by(owner_uid=uid).order_by(Plant.created_at.asc()).first()
        if not plant:
            return jsonify({"status": "error", "message": "No owned plant found"}), 404

    try:
        result = sync_plant_weather(
            plant_id=plant.id,
            latitude=payload.get('latitude'),
            longitude=payload.get('longitude'),
        )
        status_code = 201 if result["created"] else 200
        return jsonify({
            "status": "success",
            "created": result["created"],
            "reading": result["reading"],
        }), status_code
    except WeatherServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code
