"""
SolSense — Phase B: Source-Independent ML Training Pipeline (v2).

- Uses standardized features from `ml/features.py` (`STANDARD_FEATURE_NAMES`).
- Predicts normalized power: `normalized_power = actual_power_kw / capacity_kw`.
- Trains and evaluates on daylight generation (`solar_irradiance > 20.0 W/m^2`);
  nighttime readings are preserved in the dataset for future anomaly detection.
- Uses chronological per-plant splitting (never random).
"""

import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from ml.data_loader import filter_real_records, load_pvdaq_as_canonical
from ml.features import STANDARD_FEATURE_NAMES, FeatureValidationError, extract_feature_vector

DAYLIGHT_IRRADIANCE_THRESHOLD = 20.0
MODEL_VERSION = "v2.0"
MODEL_PATH = PROJECT_ROOT / "ml" / "models" / "solar_power_model_v2.joblib"


def prepare_training_samples(
    records: List[Dict[str, Any]],
    irradiance_threshold: float = DAYLIGHT_IRRADIANCE_THRESHOLD,
) -> Tuple[List[Dict[str, Any]], np.ndarray, np.ndarray]:
    """
    Filter out simulated records, validate features, compute normalized_power
    (actual_power_kw / capacity_kw), and select daylight rows for generation training.
    """
    real_records = filter_real_records(records)
    kept_meta: List[Dict[str, Any]] = []
    X_rows: List[List[Any]] = []
    y_rows: List[float] = []

    for rec in real_records:
        actual_kw = rec.get("actual_power_kw")
        if actual_kw is None:
            continue
        irr = rec.get("solar_irradiance")
        if irr is None or float(irr) <= irradiance_threshold:
            continue

        vec = extract_feature_vector(rec)
        cap_kw = float(rec["capacity_kw"])
        normalized_power = float(actual_kw) / cap_kw

        kept_meta.append({
            "plant_id": rec.get("plant_id", "unknown"),
            "timestamp": str(rec["timestamp"]),
        })
        X_rows.append([np.nan if v is None else float(v) for v in vec])
        y_rows.append(normalized_power)

    if not X_rows:
        raise ValueError("No valid daylight real records available for training.")

    return kept_meta, np.array(X_rows, dtype=float), np.array(y_rows, dtype=float)


def chronological_split_per_plant(
    meta: List[Dict[str, Any]],
    X: np.ndarray,
    y: np.ndarray,
    train_ratio: float = 0.8,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Split chronologically within each plant_id."""
    by_plant: Dict[str, List[int]] = {}
    for idx, m in enumerate(meta):
        by_plant.setdefault(m["plant_id"], []).append(idx)

    train_idx: List[int] = []
    test_idx: List[int] = []
    for pid, indices in by_plant.items():
        indices_sorted = sorted(indices, key=lambda i: meta[i]["timestamp"])
        split = max(1, int(len(indices_sorted) * train_ratio))
        train_idx.extend(indices_sorted[:split])
        test_idx.extend(indices_sorted[split:])

    return X[train_idx], X[test_idx], y[train_idx], y[test_idx]


def evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)) if len(y_true) > 1 else 0.0,
    }


def train_and_save(
    records: List[Dict[str, Any]],
    dataset_source: str,
    model_path: Path = MODEL_PATH,
) -> Dict[str, Any]:
    meta, X, y = prepare_training_samples(records)
    X_train, X_test, y_train, y_test = chronological_split_per_plant(meta, X, y)

    candidates = {
        "LinearRegression": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", LinearRegression()),
        ]),
        "RandomForestRegressor": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("model", RandomForestRegressor(n_estimators=100, random_state=42)),
        ]),
    }

    best_name = None
    best_pipe = None
    best_metrics = None

    for name, pipe in candidates.items():
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)
        metrics = evaluate_predictions(y_test, preds)
        print(f"[{name}] Daylight Normalized -> MAE: {metrics['mae']:.5f} | RMSE: {metrics['rmse']:.5f} | R2: {metrics['r2']:.5f}")
        if best_metrics is None or metrics["rmse"] < best_metrics["rmse"]:
            best_name = name
            best_pipe = pipe
            best_metrics = metrics

    timestamps = sorted(m["timestamp"] for m in meta)
    plant_ids = sorted({m["plant_id"] for m in meta})

    artifact = {
        "model": best_pipe,
        "model_name": best_name,
        "model_version": MODEL_VERSION,
        "feature_names": STANDARD_FEATURE_NAMES,
        "target_type": "normalized_power",
        "inference_formula": "predicted_power_kw = predicted_normalized_power * capacity_kw",
        "daylight_irradiance_threshold_wm2": DAYLIGHT_IRRADIANCE_THRESHOLD,
        "dataset_source": dataset_source,
        "plant_ids": plant_ids,
        "training_period": {"start": timestamps[0], "end": timestamps[-1]},
        "train_rows": len(X_train),
        "test_rows": len(X_test),
        "metrics_daylight_normalized": best_metrics,
        "pipeline_validation_notice": "One-day PVDAQ run validates pipeline execution only; not seasonal performance.",
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_path)
    return artifact


if __name__ == "__main__":
    pvdaq_csv = PROJECT_ROOT / "system_10__date_2023_01_01.csv"
    recs = load_pvdaq_as_canonical(pvdaq_csv, plant_id="PVDAQ-10", capacity_kw=1.12)
    art = train_and_save(recs, dataset_source="system_10__date_2023_01_01.csv (pipeline validation)")
    print(f"Saved {art['model_name']} ({art['model_version']}) to {MODEL_PATH}")
