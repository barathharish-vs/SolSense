"""Canonical solar reading schema and validation."""
from datetime import datetime, timezone

VALID_SOURCE_TYPES = ('csv_historical', 'python_simulation', 'esp32_sensor', 'college_inverter')
LIVE_SOURCE_TYPES = ('python_simulation', 'esp32_sensor', 'college_inverter')
VALID_STRING_STATUSES = ('Optimal', 'Warning', 'Critical', 'Offline')

MEASUREMENT_FIELDS = (
    'dc_voltage', 'dc_current', 'dc_power',
    'ac_voltage', 'ac_current', 'ac_power',
    'energy_generated', 'cumulative_energy_kwh',
    'panel_temperature', 'solar_irradiance',
)


class ValidationError(ValueError):
    """Raised when a canonical payload fails validation."""
    pass


def parse_timestamp(ts_value):
    """Parse ISO-8601 string or datetime into naive UTC datetime."""
    if isinstance(ts_value, datetime):
        dt = ts_value
    elif isinstance(ts_value, str) and ts_value.strip():
        raw = ts_value.strip()
        if raw.endswith('Z'):
            raw = raw[:-1] + '+00:00'
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError as exc:
            raise ValidationError(f"Invalid ISO-8601 timestamp: '{ts_value}'") from exc
    else:
        raise ValidationError("Missing or invalid 'timestamp'")

    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _to_optional_float(val, field_name):
    """Convert to float if not None; preserve None (never convert missing to 0.0)."""
    if val is None or (isinstance(val, str) and val.strip() == ''):
        return None
    if isinstance(val, bool):
        raise ValidationError(f"Field '{field_name}' must be numeric, got boolean")
    try:
        num = float(val)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Field '{field_name}' must be numeric, got '{val}'") from exc
    if num != num:  # NaN check
        raise ValidationError(f"Field '{field_name}' cannot be NaN")
    return num


# Documented physical tolerances for nighttime inverter standby/tare draw and sensor zero-offset drift.
# Values within [tolerance, 0) are preserved as-is and flagged with validation_status='warning'.
# Values below tolerance are rejected as ValidationError.
NEGATIVE_TOLERANCES = {
    'ac_power': -0.05,         # Up to 50 W inverter nighttime standby/tare draw (in kW)
    'dc_power': -0.05,         # Up to 50 W DC bus nighttime leakage/offset (in kW)
    'dc_voltage': -5.0,        # Up to 5 V DC ADC/sensor zero-offset drift
    'dc_current': -0.5,        # Up to 0.5 A shunt/hall-effect zero-offset drift
    'solar_irradiance': -20.0, # Pyranometer nighttime radiative cooling / zero-offset (W/m²)
}


def validate_canonical_payload(payload):
    """Validate and normalize a canonical solar reading payload."""
    if not isinstance(payload, dict):
        raise ValidationError("Payload must be a JSON object")

    plant_id = payload.get('plant_id')
    if not plant_id or not isinstance(plant_id, str):
        raise ValidationError("Missing or invalid 'plant_id'")

    source_type = payload.get('source_type')
    if source_type not in VALID_SOURCE_TYPES:
        raise ValidationError(f"Invalid 'source_type': '{source_type}'. Must be one of {VALID_SOURCE_TYPES}")

    timestamp = parse_timestamp(payload.get('timestamp'))
    is_simulated = bool(payload.get('is_simulated', source_type == 'python_simulation'))

    raw_meas = payload.get('measurements')
    if not isinstance(raw_meas, dict):
        raise ValidationError("'measurements' must be an object")

    measurements = {}
    validation_status = 'valid'
    for field in MEASUREMENT_FIELDS:
        val = _to_optional_float(raw_meas.get(field), field)
        if val is not None:
            if field in NEGATIVE_TOLERANCES:
                min_allowed = NEGATIVE_TOLERANCES[field]
                if val < min_allowed:
                    raise ValidationError(f"Field '{field}' cannot be below {min_allowed} (got {val})")
                if val < 0:
                    validation_status = 'warning'
            elif field in ('ac_voltage', 'ac_current', 'energy_generated', 'cumulative_energy_kwh') and val < 0:
                raise ValidationError(f"Field '{field}' cannot be negative (got {val})")
            if field == 'panel_temperature' and (val < -60 or val > 150):
                raise ValidationError(f"Field 'panel_temperature' out of physical range (-60..150°C): {val}")
            if field == 'solar_irradiance' and val > 2000:
                raise ValidationError(f"Field 'solar_irradiance' out of physical range (0..2000 W/m²): {val}")
        measurements[field] = val

    # Ensure at least one measurement is provided
    if all(v is None for v in measurements.values()):
        raise ValidationError("At least one measurement value must be provided")

    # Validate strings
    raw_strings = payload.get('strings') or []
    if not isinstance(raw_strings, list):
        raise ValidationError("'strings' must be a list")

    strings = []
    for idx, s in enumerate(raw_strings):
        if not isinstance(s, dict):
            raise ValidationError(f"String entry at index {idx} must be an object")
        ident = s.get('string_identifier')
        if not ident or not isinstance(ident, str):
            raise ValidationError(f"String entry at index {idx} missing 'string_identifier'")
        status = s.get('status', 'Optimal')
        if status not in VALID_STRING_STATUSES:
            raise ValidationError(f"Invalid string status '{status}' for '{ident}'")
        strings.append({
            'string_identifier': ident,
            'dc_voltage': _to_optional_float(s.get('dc_voltage'), 'dc_voltage'),
            'dc_current': _to_optional_float(s.get('dc_current'), 'dc_current'),
            'power_kw': _to_optional_float(s.get('power_kw'), 'power_kw'),
            'panel_temperature': _to_optional_float(s.get('panel_temperature'), 'panel_temperature'),
            'status': status,
        })

    return {
        'plant_id': plant_id,
        'source_type': source_type,
        'data_source_id': payload.get('data_source_id'),
        'device_id': payload.get('device_id'),
        'timestamp': timestamp,
        'is_simulated': is_simulated,
        'validation_status': validation_status,
        'measurements': measurements,
        'strings': strings,
    }
