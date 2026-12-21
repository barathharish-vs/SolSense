"""Routes for ML solar power prediction and retrieval."""
from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services.prediction_service import (
    PredictionServiceError,
    create_and_store_prediction,
    list_predictions,
)

predictions_bp = Blueprint("predictions", __name__)


@predictions_bp.route("/predict", methods=["POST"])
@require_firebase_auth
def predict():
    """POST /api/predict - Generate and store an ML prediction for an owned plant only."""
    uid = g.firebase_user["uid"]
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON"}), 400

    plant_id = payload.get("plant_id")
    if not get_owned_plant(plant_id, uid):
        return jsonify({"status": "error", "message": "Plant not found"}), 404

    try:
        result = create_and_store_prediction(payload)
        return jsonify({
            "status": "success",
            "prediction": result["prediction"],
            "ml_output": result["ml_output"],
        }), 201
    except PredictionServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code


@predictions_bp.route("/predictions", methods=["GET"])
@require_firebase_auth
def get_predictions():
    """GET /api/predictions - Retrieve predictions strictly for owned plants."""
    uid = g.firebase_user["uid"]
    plant_id = request.args.get("plant_id")
    limit = request.args.get("limit", default=50, type=int)
    if limit is None or limit <= 0 or limit > 500:
        return jsonify({"status": "error", "message": "'limit' must be between 1 and 500"}), 400

    if plant_id:
        if not get_owned_plant(plant_id, uid):
            return jsonify({"status": "error", "message": "Plant not found"}), 404
        rows = list_predictions(plant_id=plant_id, limit=limit)
    else:
        owned_ids = {p.id for p in Plant.query.filter_by(owner_uid=uid).all()}
        rows = [r for r in list_predictions(limit=limit) if r.get("plant_id") in owned_ids]

    return jsonify({
        "status": "success",
        "total": len(rows),
        "predictions": rows,
    }), 200
