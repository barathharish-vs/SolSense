"""Routes for fault detection evaluation and alert management (Phase F)."""
from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.extensions import db
from app.models import FaultAlert, Plant
from app.services.fault_service import (
    FaultServiceError,
    evaluate_plant_faults,
    list_fault_alerts,
    update_alert_status,
)
from app.services.prediction_service import (
    PredictionServiceError,
    reconcile_predictions_with_actuals,
)

faults_bp = Blueprint('faults', __name__)


@faults_bp.route('/faults', methods=['GET'])
@require_firebase_auth
def faults():
    """GET /api/faults - Returns persistent fault alerts strictly for an owned plant."""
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

    filter_param = request.args.get('filter', 'all')
    try:
        data = list_fault_alerts(plant_id=plant.id, severity_filter=filter_param)
        return jsonify(data), 200
    except FaultServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code


@faults_bp.route('/faults/evaluate', methods=['POST'])
@require_firebase_auth
def evaluate_faults():
    """POST /api/faults/evaluate - Evaluate PredictionResult deviations for an owned plant only."""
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
        reconciliation = reconcile_predictions_with_actuals(plant.id)
        result = evaluate_plant_faults(
            plant_id=plant.id,
            warning_threshold=payload.get('warning_threshold'),
            critical_threshold=payload.get('critical_threshold'),
        )
        return jsonify({
            "status": "success",
            "reconciliation": reconciliation,
            **result,
        }), 200
    except (FaultServiceError, PredictionServiceError) as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code


@faults_bp.route('/faults/<alert_id>', methods=['PATCH'])
@require_firebase_auth
def patch_fault_alert(alert_id):
    """PATCH /api/faults/<alert_id> - Update status only if parent plant belongs to current user."""
    uid = g.firebase_user['uid']
    existing = db.session.get(FaultAlert, alert_id)
    if not existing or not get_owned_plant(existing.plant_id, uid):
        return jsonify({"status": "error", "message": "Alert not found"}), 404

    payload = request.get_json(silent=True) or {}
    new_status = payload.get('status')
    if not new_status:
        return jsonify({"status": "error", "message": "Missing required field 'status'"}), 400

    try:
        alert = update_alert_status(alert_id, new_status)
        return jsonify({"status": "success", "alert": alert}), 200
    except FaultServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code
