"""
SolSense — ML Phase C: Source-Independent Solar Power Prediction Engine.

Loads the trained normalized-power model (`solar_power_model_v2.joblib`),
validates canonical inputs, extracts features via `ml/features.py`, and
returns structured expected-power predictions in kW.
"""

import sys
from pathlib import Path
from typing import Any, Dict, Optional
import joblib
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.features import (
    STANDARD_FEATURE_NAMES,
    FeatureValidationError,
    extract_feature_vector,
)

DEFAULT_MODEL_PATH = PROJECT_ROOT / "ml" / "models" / "solar_power_model_v2.joblib"
_MODEL_CACHE: Dict[Path, Dict[str, Any]] = {}


class ModelLoadError(RuntimeError):
    """Raised when the trained model artifact is missing, corrupted, or invalid."""
    pass


class PredictionInputError(ValueError):
    """Raised when a canonical prediction input fails validation."""
    pass


def load_model_artifact(
    model_path: Path = DEFAULT_MODEL_PATH,
    force_reload: bool = False,
) -> Dict[str, Any]:
    """Load and cache the trained joblib artifact safely."""
    resolved = Path(model_path).resolve()
    if not force_reload and resolved in _MODEL_CACHE:
        return _MODEL_CACHE[resolved]

    if not resolved.exists() or not resolved.is_file():
        raise ModelLoadError(f"Model artifact not found at: {resolved}")

    try:
        artifact = joblib.load(resolved)
    except Exception as exc:
        raise ModelLoadError(f"Failed to load model artifact '{resolved}': {exc}") from exc

    if not isinstance(artifact, dict) or "model" not in artifact or "feature_names" not in artifact:
        raise ModelLoadError(f"Corrupted or invalid model artifact structure in '{resolved}'")

    if list(artifact["feature_names"]) != list(STANDARD_FEATURE_NAMES):
        raise ModelLoadError(
            f"Feature contract mismatch: model expects {artifact['feature_names']}, "
            f"but pipeline uses {STANDARD_FEATURE_NAMES}"
        )

    _MODEL_CACHE[resolved] = artifact
    return artifact


def predict_solar_power(
    reading: Dict[str, Any],
    model_path: Path = DEFAULT_MODEL_PATH,
) -> Dict[str, Any]:
    """
    Generate a structured solar AC power prediction (kW) from a canonical reading.
    Preserves raw model output without silently clamping.
    """
    if not isinstance(reading, dict):
        raise PredictionInputError("Reading must be a dictionary")

    plant_id = reading.get("plant_id")
    if not plant_id or not isinstance(plant_id, str) or not plant_id.strip():
        raise PredictionInputError("Missing or invalid 'plant_id'")

    # Require solar_irradiance for meaningful power prediction
    if reading.get("solar_irradiance") is None or (
        isinstance(reading.get("solar_irradiance"), str) and reading.get("solar_irradiance").strip() == ""
    ):
        raise PredictionInputError("Missing required 'solar_irradiance' for prediction")

    try:
        vec = extract_feature_vector(reading)
    except FeatureValidationError as exc:
        raise PredictionInputError(str(exc)) from exc

    artifact = load_model_artifact(model_path=model_path)
    model = artifact["model"]
    model_version = artifact.get("model_version", "unknown")
    capacity_kw = float(reading["capacity_kw"])

    X = np.array([[np.nan if v is None else float(v) for v in vec]], dtype=float)
    predicted_normalized = float(model.predict(X)[0])
    predicted_power_kw = predicted_normalized * capacity_kw

    # Report physically unusual predictions clearly without clamping
    if predicted_normalized < 0.0 or predicted_normalized > 1.2:
        status = "warning_unusual_prediction"
    else:
        status = "ok"

    return {
        "plant_id": plant_id.strip(),
        "timestamp": str(reading["timestamp"]),
        "model_version": model_version,
        "capacity_kw": capacity_kw,
        "predicted_normalized_power": round(predicted_normalized, 6),
        "predicted_power_kw": round(predicted_power_kw, 5),
        "status": status,
    }
