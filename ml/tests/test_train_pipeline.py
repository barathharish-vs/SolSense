"""Tests for SolSense Phase B source-independent ML training pipeline."""
import sys
from pathlib import Path
import numpy as np
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.features import FeatureValidationError
from ml.train_model import (
    chronological_split_per_plant,
    prepare_training_samples,
    train_and_save,
)


def _sample_records():
    return [
        {"plant_id": "P1", "timestamp": "2026-01-01T09:00:00", "capacity_kw": 100.0, "solar_irradiance": 400.0, "panel_temperature": 30.0, "ambient_temperature": 20.0, "actual_power_kw": 40.0, "is_simulated": False},
        {"plant_id": "P1", "timestamp": "2026-01-01T10:00:00", "capacity_kw": 100.0, "solar_irradiance": 600.0, "panel_temperature": None, "ambient_temperature": None, "actual_power_kw": 60.0, "is_simulated": False},
        {"plant_id": "P1", "timestamp": "2026-01-01T11:00:00", "capacity_kw": 100.0, "solar_irradiance": 800.0, "panel_temperature": 40.0, "ambient_temperature": 25.0, "actual_power_kw": 80.0, "is_simulated": False},
        {"plant_id": "P1", "timestamp": "2026-01-01T12:00:00", "capacity_kw": 100.0, "solar_irradiance": 900.0, "panel_temperature": 42.0, "ambient_temperature": 26.0, "actual_power_kw": 90.0, "is_simulated": False},
        {"plant_id": "P1", "timestamp": "2026-01-01T13:00:00", "capacity_kw": 100.0, "solar_irradiance": 850.0, "panel_temperature": 41.0, "ambient_temperature": 25.0, "actual_power_kw": 85.0, "is_simulated": False},
        # Simulated record -> must be excluded
        {"plant_id": "P1", "timestamp": "2026-01-01T14:00:00", "capacity_kw": 100.0, "solar_irradiance": 999.0, "panel_temperature": 40.0, "ambient_temperature": 25.0, "actual_power_kw": 99.0, "is_simulated": True},
        # Nighttime record -> excluded from daylight generation training
        {"plant_id": "P1", "timestamp": "2026-01-01T02:00:00", "capacity_kw": 100.0, "solar_irradiance": 0.0, "panel_temperature": 10.0, "ambient_temperature": 10.0, "actual_power_kw": -0.01, "is_simulated": False},
    ]


def test_normalized_target_and_simulated_exclusion():
    meta, X, y = prepare_training_samples(_sample_records())
    assert len(meta) == 5  # 1 simulated + 1 nighttime excluded
    assert np.allclose(y, [0.40, 0.60, 0.80, 0.90, 0.85])


def test_invalid_capacity_raises_error():
    bad = [{"plant_id": "P1", "timestamp": "2026-01-01T12:00:00", "capacity_kw": 0.0, "solar_irradiance": 500.0, "actual_power_kw": 10.0, "is_simulated": False}]
    with pytest.raises(FeatureValidationError):
        prepare_training_samples(bad)


def test_chronological_split_and_missing_features_pipeline(tmp_path):
    meta, X, y = prepare_training_samples(_sample_records())
    X_tr, X_te, y_tr, y_te = chronological_split_per_plant(meta, X, y, train_ratio=0.8)
    assert len(X_tr) == 4
    assert len(X_te) == 1
    assert y_te[0] == pytest.approx(0.85)

    art = train_and_save(_sample_records(), dataset_source="unit_test", model_path=tmp_path / "m.joblib")
    assert art["model_version"] == "v2.0"
    assert art["target_type"] == "normalized_power"
    assert art["plant_ids"] == ["P1"]


def test_filter_real_records_strict_is_simulated():
    from ml.data_loader import filter_real_records
    records = [
        {"id": 1, "is_simulated": False},      # keep
        {"id": 2, "is_simulated": True},       # exclude
        {"id": 3, "is_simulated": None},       # exclude (null)
        {"id": 4},                             # exclude (missing)
        {"id": 5, "is_simulated": "false"},    # exclude (unrecognized string)
        {"id": 6, "is_simulated": 0},          # exclude (int, not bool)
    ]
    real = filter_real_records(records)
    assert [r["id"] for r in real] == [1]

