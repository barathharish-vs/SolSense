from flask import Blueprint, jsonify, request
from app.models import Plant
from app.services import get_weather_telemetry
from app.services.weather_service import WeatherServiceError, sync_plant_weather

weather_bp = Blueprint('weather', __name__)


@weather_bp.route('/weather', methods=['GET'])
def weather():
    """
    GET /api/weather
    Returns current weather telemetry (irradiance, temp, humidity, wind) and historical correlation trends.
    Query parameters: plant_id (optional), range (optional: 7D, 30D, 1Y)
    """
    plant_id = request.args.get('plant_id')
    if not plant_id:
        first_plant = Plant.query.order_by(Plant.created_at.asc()).first()
        plant_id = first_plant.id if first_plant else 'alpha'

    range_param = request.args.get('range', '7D')
    data = get_weather_telemetry(plant_id=plant_id, range_param=range_param)
    return jsonify(data), 200


@weather_bp.route('/weather/sync', methods=['POST'])
def sync_weather():
    """
    POST /api/weather/sync
    Fetch real weather observation from Open-Meteo for a registered plant and store in weather_readings.
    """
    payload = request.get_json(silent=True) or {}
    plant_id = payload.get('plant_id')
    if not plant_id:
        first_plant = Plant.query.order_by(Plant.created_at.asc()).first()
        if not first_plant:
            return jsonify({"status": "error", "message": "No registered plant found"}), 404
        plant_id = first_plant.id

    try:
        result = sync_plant_weather(
            plant_id=plant_id,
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
