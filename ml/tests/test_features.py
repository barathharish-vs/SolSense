"""Unit tests for standardized ML feature extraction (ml/features.py)."""
import sys
from pathlib import Path
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml.features import (
    STANDARD_FEATURE_NAMES,
    FeatureValidationError,
    extract_features,
    extract_feature_vector,
)


def test_valid_full_canonical_record():
    rec = {
        "timestamp": "2026-12-15T12:30:00Z",
        "capacity_kw": 500.0,
        "solar_irradiance": 820.0,
        "panel_temperature": 43.5,
        "ambient_temperature": 25.0,
    }
    feats = extract_features(rec)
    assert feats["solar_irradiance"] == 820.0
    assert feats["panel_temperature"] == 43.5
    assert feats["ambient_temperature"] == 25.0
    assert feats["capacity_kw"] == 500.0
    assert feats["hour"] == 12.0
    assert feats["minute"] == 30.0
    assert feats["has_solar_irradiance"] == 1.0
    assert feats["has_panel_temperature"] == 1.0
    assert feats["has_ambient_temperature"] == 1.0

    vec = extract_feature_vector(rec)
    assert len(vec) == len(STANDARD_FEATURE_NAMES)


def test_missing_optional_sensors_preserved_as_none():
    rec = {
        "timestamp": "2026-12-15T08:00:00",
        "capacity_kw": 1.12,
        "solar_irradiance": None,
        "panel_temperature": None,
    }
    feats = extract_features(rec)
    assert feats["solar_irradiance"] is None
    assert feats["panel_temperature"] is None
    assert feats["ambient_temperature"] is None
    assert feats["has_solar_irradiance"] == 0.0
    assert feats["has_panel_temperature"] == 0.0
    assert feats["has_ambient_temperature"] == 0.0


@pytest.mark.parametrize("bad_rec", [
    {"timestamp": "2026-12-15T12:00:00", "capacity_kw": 0},
    {"timestamp": "2026-12-15T12:00:00", "capacity_kw": -10},
    {"timestamp": "not-a-date", "capacity_kw": 100},
    {"timestamp": "2026-12-15T12:00:00", "capacity_kw": 100, "solar_irradiance": -50.0},
    {"timestamp": "2026-12-15T12:00:00", "capacity_kw": 100, "panel_temperature": 200.0},
    {"timestamp": "2026-12-15T12:00:00", "capacity_kw": True},
])
def test_invalid_inputs_raise_validation_error(bad_rec):
    with pytest.raises(FeatureValidationError):
        extract_features(bad_rec)
