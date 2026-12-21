from flask import Blueprint, g, jsonify, request
from datetime import datetime
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.extensions import db

plants_bp = Blueprint('plants', __name__)


def _parse_optional_coord(value, name, min_val, max_val):
    if value is None or value == '':
        return None, None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None, f"Invalid {name}: must be a number."
    if not (min_val <= num <= max_val):
        return None, f"{name} must be between {min_val} and {max_val}."
    return num, None


@plants_bp.route('/plants', methods=['GET'])
@require_firebase_auth
def list_plants():
    """GET /api/plants - Retrieve only solar plants owned by the authenticated user."""
    uid = g.firebase_user['uid']
    plants = Plant.query.filter_by(owner_uid=uid).order_by(Plant.created_at.asc()).all()
    return jsonify({
        "status": "success",
        "total": len(plants),
        "plants": [p.to_dict() for p in plants]
    }), 200


@plants_bp.route('/plants', methods=['POST'])
@require_firebase_auth
def create_plant():
    """POST /api/plants - Register a new solar plant owned by the authenticated user."""
    uid = g.firebase_user['uid']
    data = request.get_json(silent=True) or {}
    for field in ('id', 'name', 'location', 'capacity_kw'):
        if data.get(field) is None or str(data.get(field)).strip() == '':
            return jsonify({"status": "error", "message": f"Missing required field '{field}'"}), 400

    plant_id = str(data['id']).strip()
    if db.session.get(Plant, plant_id):
        return jsonify({"status": "error", "message": f"Plant with ID '{plant_id}' already exists"}), 409

    try:
        cap = float(data['capacity_kw'])
    except (TypeError, ValueError):
        return jsonify({"status": "error", "message": "capacity_kw must be a valid number."}), 400
    if cap <= 0:
        return jsonify({"status": "error", "message": "capacity_kw must be greater than 0."}), 400

    lat, err = _parse_optional_coord(data.get('latitude'), 'latitude', -90, 90)
    if err:
        return jsonify({"status": "error", "message": err}), 400
    lon, err = _parse_optional_coord(data.get('longitude'), 'longitude', -180, 180)
    if err:
        return jsonify({"status": "error", "message": err}), 400

    inst_date = None
    if data.get('installation_date'):
        try:
            inst_date = datetime.strptime(data['installation_date'], '%Y-%m-%d').date()
        except ValueError:
            return jsonify({"status": "error", "message": "Invalid date format. Use YYYY-MM-DD"}), 400

    new_plant = Plant(
        id=plant_id,
        owner_uid=uid,
        name=str(data['name']).strip(),
        location=str(data['location']).strip(),
        latitude=lat,
        longitude=lon,
        capacity_kw=cap,
        installation_date=inst_date
    )
    db.session.add(new_plant)
    db.session.commit()
    return jsonify({"status": "success", "message": "Plant created successfully", "plant": new_plant.to_dict()}), 201


@plants_bp.route('/plants/<plant_id>', methods=['PUT'])
@require_firebase_auth
def update_plant(plant_id):
    """PUT /api/plants/<plant_id> - Update metadata for an owned plant only."""
    uid = g.firebase_user['uid']
    plant = get_owned_plant(plant_id, uid)
    if not plant:
        return jsonify({"status": "error", "message": "Plant not found"}), 404

    data = request.get_json(silent=True) or {}
    if 'name' in data:
        if not str(data['name']).strip():
            return jsonify({"status": "error", "message": "Plant name cannot be empty."}), 400
        plant.name = str(data['name']).strip()
    if 'location' in data:
        if not str(data['location']).strip():
            return jsonify({"status": "error", "message": "Location cannot be empty."}), 400
        plant.location = str(data['location']).strip()
    if 'capacity_kw' in data:
        try:
            cap = float(data['capacity_kw'])
        except (TypeError, ValueError):
            return jsonify({"status": "error", "message": "capacity_kw must be a valid number."}), 400
        if cap <= 0:
            return jsonify({"status": "error", "message": "capacity_kw must be greater than 0."}), 400
        plant.capacity_kw = cap
    if 'latitude' in data:
        lat, err = _parse_optional_coord(data.get('latitude'), 'latitude', -90, 90)
        if err:
            return jsonify({"status": "error", "message": err}), 400
        plant.latitude = lat
    if 'longitude' in data:
        lon, err = _parse_optional_coord(data.get('longitude'), 'longitude', -180, 180)
        if err:
            return jsonify({"status": "error", "message": err}), 400
        plant.longitude = lon

    db.session.commit()
    return jsonify({"status": "success", "message": "Plant updated", "plant": plant.to_dict()}), 200


@plants_bp.route('/plants/<plant_id>', methods=['DELETE'])
@require_firebase_auth
def delete_plant(plant_id):
    """DELETE /api/plants/<plant_id> - Delete an owned plant and cascading records."""
    uid = g.firebase_user['uid']
    plant = get_owned_plant(plant_id, uid)
    if not plant:
        return jsonify({"status": "error", "message": "Plant not found"}), 404

    db.session.delete(plant)
    db.session.commit()
    return jsonify({"status": "success", "message": f"Plant '{plant_id}' deleted"}), 200
