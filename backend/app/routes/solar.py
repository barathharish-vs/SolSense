from flask import Blueprint, jsonify, request
from app.services import get_solar_performance

solar_bp = Blueprint('solar', __name__)

@solar_bp.route('/solar', methods=['GET'])
def solar():
    """
    GET /api/solar
    Returns real AC/DC power, voltage, current, irradiance, panel temperature, trends,
    and string telemetry from MySQL.
    Query parameters: plant_id (optional), start_date (YYYY-MM-DD), end_date (YYYY-MM-DD)
    """
    plant_id = request.args.get('plant_id')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    data = get_solar_performance(plant_id=plant_id, start_date=start_date, end_date=end_date)
    return jsonify(data), 200
