"""
SolSense — Phase A: Standardized, Source-Independent ML Feature Extraction Layer.

Accepts canonical solar/environmental dictionaries (independent of CSV, ESP32,
simulation, or inverter column names) and produces deterministic feature vectors
with explicit missing-value indicators.
"""

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

STANDARD_FEATURE_NAMES: List[str] = [
    "solar_irradiance",
    "panel_temperature",
    "ambient_temperature",
    "capacity_kw",
    "hour",
    "minute",
    "time_sin",
    "time_cos",
    "has_solar_irradiance",
    "has_panel_temperature",
    "has_ambient_temperature",
]


class FeatureValidationError(ValueError):
    """Raised when canonical feature inputs fail type or physical range validation."""
    pass


def _parse_timestamp(ts_value: Any) -> datetime:
    if isinstance(ts_value, datetime):
        dt = ts_value
    elif isinstance(ts_value, str) and ts_value.strip():
        raw = ts_value.strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise FeatureValidationError(f"Invalid ISO-8601 timestamp: '{ts_value}'") from exc
    else:
        raise FeatureValidationError("Missing or invalid 'timestamp'")

    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _to_optional_float(val: Any, field_name: str) -> Optional[float]:
    if val is None or (isinstance(val, str) and val.strip() == ""):
        return None
    if isinstance(val, bool):
        raise FeatureValidationError(f"Field '{field_name}' must be numeric, got boolean")
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise FeatureValidationError(f"Field '{field_name}' must be numeric, got '{val}'") from exc
    if math.isnan(num) or math.isinf(num):
        raise FeatureValidationError(f"Field '{field_name}' cannot be NaN or Inf")
    return num


def extract_features(record: Dict[str, Any]) -> Dict[str, Optional[float]]:
    """
    Extract standardized ML features from a canonical dictionary.
    Missing optional sensors remain None and are paired with binary
    `has_<feature>` indicators (1.0 = present, 0.0 = missing).
    """
    if not isinstance(record, dict):
        raise FeatureValidationError("Input record must be a dictionary")

    dt = _parse_timestamp(record.get("timestamp"))

    capacity_kw = _to_optional_float(record.get("capacity_kw"), "capacity_kw")
    if capacity_kw is None or capacity_kw <= 0:
        raise FeatureValidationError(f"'capacity_kw' must be > 0 (got {capacity_kw})")

    solar_irradiance = _to_optional_float(record.get("solar_irradiance"), "solar_irradiance")
    if solar_irradiance is not None and (solar_irradiance < -20.0 or solar_irradiance > 2000.0):
        raise FeatureValidationError(f"'solar_irradiance' out of range (-20..2000 W/m²): {solar_irradiance}")

    panel_temperature = _to_optional_float(record.get("panel_temperature"), "panel_temperature")
    if panel_temperature is not None and (panel_temperature < -60.0 or panel_temperature > 150.0):
        raise FeatureValidationError(f"'panel_temperature' out of range (-60..150 °C): {panel_temperature}")

    ambient_temperature = _to_optional_float(record.get("ambient_temperature"), "ambient_temperature")
    if ambient_temperature is not None and (ambient_temperature < -60.0 or ambient_temperature > 70.0):
        raise FeatureValidationError(f"'ambient_temperature' out of range (-60..70 °C): {ambient_temperature}")

    hour = float(dt.hour)
    minute = float(dt.minute)
    minutes_of_day = hour * 60.0 + minute
    time_sin = math.sin(2.0 * math.pi * minutes_of_day / 1440.0)
    time_cos = math.cos(2.0 * math.pi * minutes_of_day / 1440.0)

    return {
        "solar_irradiance": solar_irradiance,
        "panel_temperature": panel_temperature,
        "ambient_temperature": ambient_temperature,
        "capacity_kw": capacity_kw,
        "hour": hour,
        "minute": minute,
        "time_sin": time_sin,
        "time_cos": time_cos,
        "has_solar_irradiance": 1.0 if solar_irradiance is not None else 0.0,
        "has_panel_temperature": 1.0 if panel_temperature is not None else 0.0,
        "has_ambient_temperature": 1.0 if ambient_temperature is not None else 0.0,
    }


def extract_feature_vector(record: Dict[str, Any]) -> List[Optional[float]]:
    """Return features in the exact deterministic order of STANDARD_FEATURE_NAMES."""
    feats = extract_features(record)
    return [feats[name] for name in STANDARD_FEATURE_NAMES]
