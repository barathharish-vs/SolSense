"""Prediction service connecting Flask/MySQL to ml/predict.py."""
import sys
from pathlib import Path
from app.extensions import db
from app.models import Plant, PredictionResult, SolarReading

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.features import _parse_timestamp, FeatureValidationError
from ml.predict import (
    DEFAULT_MODEL_PATH,
    ModelLoadError,
    PredictionInputError,
    predict_solar_power,
)


class PredictionServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _find_exact_actual_power(plant_id, ts_dt):
    """
    Find an exact matching real, valid SolarReading for (plant_id, timestamp).
    Uses AC output (ac_power, falling back to actual_power if ac_power is None).
    Never uses simulated readings, warning/invalid readings, or nearest timestamps.
    """
    reading = (
        SolarReading.query.filter_by(
            plant_id=plant_id,
            timestamp=ts_dt,
            is_simulated=False,
            validation_status="valid",
        )
        .order_by(SolarReading.created_at.desc())
        .first()
    )
    if not reading:
        return None
    if reading.ac_power is not None:
        return float(reading.ac_power)
    if reading.actual_power is not None:
        return float(reading.actual_power)
    return None


def reconcile_predictions_with_actuals(plant_id):
    """
    Update existing PredictionResult rows for plant_id where actual_solar_power is NULL
    by matching exact (plant_id, timestamp) against genuine, valid SolarReading rows.
    Unmatched predictions remain NULL.
    """
    if not db.session.get(Plant, plant_id):
        raise PredictionServiceError(f"Plant '{plant_id}' not found", 404)

    pending = (
        PredictionResult.query.filter_by(plant_id=plant_id)
        .filter(PredictionResult.actual_solar_power.is_(None))
        .all()
    )

    updated_count = 0
    unmatched_count = 0

    for pr in pending:
        actual_kw = _find_exact_actual_power(plant_id, pr.timestamp)
        if actual_kw is None:
            unmatched_count += 1
            continue

        pr.actual_solar_power = actual_kw
        pred_kw = float(pr.predicted_solar_power)
        if pred_kw != 0:
            pr.deviation_percent = round(((actual_kw - pred_kw) / pred_kw) * 100.0, 2)
        else:
            pr.deviation_percent = None
        updated_count += 1

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise PredictionServiceError(f"Failed to reconcile predictions: {exc}", 500) from exc

    return {
        "plant_id": plant_id,
        "checked": len(pending),
        "updated": updated_count,
        "unmatched": unmatched_count,
    }


def create_and_store_prediction(payload, model_path=DEFAULT_MODEL_PATH):
    """
    Validate request, look up plant capacity_kw from MySQL, call ml.predict.predict_solar_power,
    and persist the result in prediction_results.
    """
    if not isinstance(payload, dict):
        raise PredictionServiceError("Request body must be a JSON object", 400)

    plant_id = payload.get("plant_id")
    if not plant_id or not isinstance(plant_id, str) or not plant_id.strip():
        raise PredictionServiceError("Missing or invalid 'plant_id'", 400)
    plant_id = plant_id.strip()

    plant = db.session.get(Plant, plant_id)
    if not plant:
        raise PredictionServiceError(f"Plant '{plant_id}' not found", 404)

    if plant.capacity_kw is None or float(plant.capacity_kw) <= 0:
        raise PredictionServiceError(f"Plant '{plant_id}' has invalid capacity_kw", 400)

    capacity_kw = float(plant.capacity_kw)

    # Validate optional actual_solar_power if provided
    actual_kw = payload.get("actual_solar_power")
    if actual_kw is not None:
        try:
            actual_kw = float(actual_kw)
        except (TypeError, ValueError) as exc:
            raise PredictionServiceError("'actual_solar_power' must be numeric", 400) from exc

    canonical_input = {
        "plant_id": plant_id,
        "timestamp": payload.get("timestamp"),
        "capacity_kw": capacity_kw,
        "solar_irradiance": payload.get("solar_irradiance"),
        "panel_temperature": payload.get("panel_temperature"),
        "ambient_temperature": payload.get("ambient_temperature"),
    }

    try:
        pred_result = predict_solar_power(canonical_input, model_path=model_path)
    except PredictionInputError as exc:
        raise PredictionServiceError(str(exc), 400) from exc
    except ModelLoadError as exc:
        raise PredictionServiceError(str(exc), 503) from exc

    try:
        ts_dt = _parse_timestamp(payload.get("timestamp"))
    except FeatureValidationError as exc:
        raise PredictionServiceError(str(exc), 400) from exc

    # When actual_solar_power is omitted, use an eligible exact matching SolarReading if available
    if actual_kw is None:
        actual_kw = _find_exact_actual_power(plant_id, ts_dt)

    predicted_kw = pred_result["predicted_power_kw"]
    deviation_percent = None
    if actual_kw is not None and predicted_kw != 0:
        deviation_percent = round(((actual_kw - predicted_kw) / predicted_kw) * 100.0, 2)

    record = PredictionResult(
        plant_id=plant_id,
        timestamp=ts_dt,
        predicted_solar_power=predicted_kw,
        actual_solar_power=actual_kw,
        prediction_model_name=f"SolSense-{pred_result['model_version']}",
        deviation_percent=deviation_percent,
    )

    try:
        db.session.add(record)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise PredictionServiceError(f"Database persistence failed: {exc}", 500) from exc

    return {
        "prediction": record.to_dict(),
        "ml_output": pred_result,
    }


def list_predictions(plant_id=None, limit=50):
    """Retrieve stored prediction results, optionally filtered by plant_id."""
    query = PredictionResult.query
    if plant_id:
        query = query.filter_by(plant_id=plant_id)
    rows = query.order_by(PredictionResult.timestamp.desc()).limit(limit).all()
    return [r.to_dict() for r in rows]
