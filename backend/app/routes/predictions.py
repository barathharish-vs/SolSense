"""Routes for ML solar power prediction and retrieval."""
from flask import Blueprint, jsonify, request
from app.services.prediction_service import (
    PredictionServiceError,
    create_and_store_prediction,
    list_predictions,
)

predictions_bp = Blueprint("predictions", __name__)


@predictions_bp.route("/predict", methods=["POST"])
def predict():
    """POST /api/predict - Generate and store an ML solar power prediction."""
    payload = request.get_json(silent=True)
    if payload is None:
        return jsonify({"status": "error", "message": "Request body must be valid JSON"}), 400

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
def get_predictions():
    """GET /api/predictions - Retrieve stored prediction_results records."""
    plant_id = request.args.get("plant_id")
    limit = request.args.get("limit", default=50, type=int)
    if limit is None or limit <= 0 or limit > 500:
        return jsonify({"status": "error", "message": "'limit' must be between 1 and 500"}), 400

    rows = list_predictions(plant_id=plant_id, limit=limit)
    return jsonify({
        "status": "success",
        "total": len(rows),
        "predictions": rows,
    }), 200
