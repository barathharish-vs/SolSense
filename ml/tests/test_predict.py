"""Tests for SolSense ML Phase C Prediction Engine (ml/predict.py)."""
import sys
from pathlib import Path
import joblib
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.features import STANDARD_FEATURE_NAMES
from ml.predict import (
    DEFAULT_MODEL_PATH,
    ModelLoadError,
    PredictionInputError,
    load_model_artifact,
    predict_solar_power,
)


def _valid_reading(capacity_kw=500.0):
    return {
        "plant_id": "PVDAQ-10",
        "timestamp": "2023-01-01T12:00:00",
        "capacity_kw": capacity_kw,
        "solar_irradiance": 820.0,
        "panel_temperature": 25.0,
        "ambient_temperature": 4.0,
    }


def test_valid_reading_produces_structured_prediction():
    res = predict_solar_power(_valid_reading(capacity_kw=1.12))
    expected_keys = {
        "plant_id",
        "timestamp",
        "model_version",
        "capacity_kw",
        "predicted_normalized_power",
        "predicted_power_kw",
        "status",
    }
    assert set(res.keys()) == expected_keys
    assert res["plant_id"] == "PVDAQ-10"
    assert res["model_version"] == "v2.0"
    assert res["capacity_kw"] == 1.12
    assert res["predicted_power_kw"] == pytest.approx(
        res["predicted_normalized_power"] * 1.12, abs=1e-4
    )


def test_different_capacities_scale_kw_linearly():
    r_small = predict_solar_power(_valid_reading(capacity_kw=10.0))
    r_large = predict_solar_power(_valid_reading(capacity_kw=500.0))
    assert r_small["predicted_normalized_power"] == pytest.approx(r_large["predicted_normalized_power"], abs=1e-6)
    assert r_large["predicted_power_kw"] == pytest.approx(r_small["predicted_power_kw"] * 50.0, abs=1e-3)


def test_missing_optional_temperatures_supported():
    rec = {
        "plant_id": "PVDAQ-10",
        "timestamp": "2023-01-01T12:00:00",
        "capacity_kw": 100.0,
        "solar_irradiance": 750.0,
        "panel_temperature": None,
        "ambient_temperature": None,
    }
    res = predict_solar_power(rec)
    assert res["capacity_kw"] == 100.0
    assert isinstance(res["predicted_power_kw"], float)


@pytest.mark.parametrize("bad_cap", [0, -5.0, None, "abc", True])
def test_invalid_capacity_rejected(bad_cap):
    rec = _valid_reading(capacity_kw=bad_cap)
    with pytest.raises(PredictionInputError):
        predict_solar_power(rec)


@pytest.mark.parametrize("missing_field", ["plant_id", "timestamp", "solar_irradiance"])
def test_missing_required_inputs_rejected(missing_field):
    rec = _valid_reading()
    del rec[missing_field]
    with pytest.raises(PredictionInputError):
        predict_solar_power(rec)


def test_missing_model_artifact_handled(tmp_path):
    with pytest.raises(ModelLoadError):
        load_model_artifact(model_path=tmp_path / "does_not_exist.joblib", force_reload=True)


def test_corrupted_model_artifact_handled(tmp_path):
    bad_file = tmp_path / "corrupted.joblib"
    bad_file.write_bytes(b"not a valid joblib file")
    with pytest.raises(ModelLoadError):
        load_model_artifact(model_path=bad_file, force_reload=True)


def test_feature_order_matches_training_pipeline():
    art = load_model_artifact(DEFAULT_MODEL_PATH)
    assert list(art["feature_names"]) == list(STANDARD_FEATURE_NAMES)


def test_repeated_predictions_consistent():
    rec = _valid_reading(capacity_kw=250.0)
    r1 = predict_solar_power(rec)
    r2 = predict_solar_power(rec)
    assert r1 == r2
