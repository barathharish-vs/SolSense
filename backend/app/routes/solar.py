from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services import get_solar_performance

solar_bp = Blueprint('solar', __name__)


@solar_bp.route('/solar', methods=['GET'])
@require_firebase_auth
def solar():
    """GET /api/solar - Returns solar readings strictly for an owned plant."""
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

    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    data = get_solar_performance(plant_id=plant.id, start_date=start_date, end_date=end_date)
    return jsonify(data), 200
