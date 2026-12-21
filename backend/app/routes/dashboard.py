from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services import get_dashboard_summary

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard', methods=['GET'])
@require_firebase_auth
def dashboard():
    """GET /api/dashboard - Returns summary KPIs strictly for an owned plant."""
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

    data = get_dashboard_summary(plant_id=plant.id)
    return jsonify(data), 200
