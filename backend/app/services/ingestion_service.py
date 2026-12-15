"""Common solar reading ingestion service shared by all four data sources."""
from app.extensions import db
from app.models import Plant, SolarDataSource, SolarDevice, SolarReading, SolarStringReading
from app.schemas.solar_reading_schema import validate_canonical_payload, ValidationError, LIVE_SOURCE_TYPES


class IngestionError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def ingest_solar_reading(payload, mode='live'):
    """
    Validate, enforce source rules, and persist a canonical solar reading + strings.
    mode: 'live' (must match active live source) or 'historical' (csv_historical only).
    """
    try:
        norm = validate_canonical_payload(payload)
    except ValidationError as exc:
        raise IngestionError(str(exc), 400) from exc

    plant_id = norm['plant_id']
    source_type = norm['source_type']

    if not db.session.get(Plant, plant_id):
        raise IngestionError(f"Plant '{plant_id}' not found", 404)

    # Enforce live vs historical separation
    data_source_id = norm.get('data_source_id')
    if mode == 'historical':
        if source_type != 'csv_historical':
            raise IngestionError("Historical ingestion mode only accepts 'csv_historical' source_type", 400)
        if data_source_id is not None:
            ds = db.session.get(SolarDataSource, data_source_id)
            if not ds or ds.plant_id != plant_id:
                raise IngestionError("Invalid data_source_id for plant", 400)
    else:
        if source_type not in LIVE_SOURCE_TYPES:
            raise IngestionError(f"Source type '{source_type}' cannot be ingested in live mode", 400)
        active_source = SolarDataSource.query.filter_by(plant_id=plant_id, is_active=True).first()
        if not active_source or active_source.source_type != source_type:
            raise IngestionError(
                f"Source type '{source_type}' is not the active live source for plant '{plant_id}'",
                409
            )
        if data_source_id is not None and data_source_id != active_source.id:
            raise IngestionError("Provided data_source_id does not match the active live source", 409)
        data_source_id = active_source.id

    # Verify device ownership if device_id is provided
    device_id = norm.get('device_id')
    if device_id is not None:
        device = db.session.get(SolarDevice, device_id)
        if not device or device.plant_id != plant_id:
            raise IngestionError(f"Device '{device_id}' not registered for plant '{plant_id}'", 400)

    # Duplicate check: same plant_id, timestamp, source_type
    existing = SolarReading.query.filter_by(
        plant_id=plant_id,
        timestamp=norm['timestamp'],
        source_type=source_type
    ).first()
    if existing:
        raise IngestionError(
            f"Duplicate reading for plant '{plant_id}' at {norm['timestamp'].isoformat()} ({source_type})",
            409
        )

    meas = norm['measurements']
    # actual_power is AC output when available (never silently substitute DC power for AC output)
    actual_power = meas['ac_power']
    voltage = meas['ac_voltage'] if meas['ac_voltage'] is not None else meas['dc_voltage']
    current = meas['ac_current'] if meas['ac_current'] is not None else meas['dc_current']

    try:
        reading = SolarReading(
            plant_id=plant_id,
            data_source_id=data_source_id,
            device_id=device_id,
            timestamp=norm['timestamp'],
            voltage=voltage,
            current=current,
            actual_power=actual_power,
            energy_generated=meas['energy_generated'],
            dc_voltage=meas['dc_voltage'],
            dc_current=meas['dc_current'],
            dc_power=meas['dc_power'],
            ac_voltage=meas['ac_voltage'],
            ac_current=meas['ac_current'],
            ac_power=meas['ac_power'],
            cumulative_energy_kwh=meas['cumulative_energy_kwh'],
            panel_temperature=meas['panel_temperature'],
            solar_irradiance=meas['solar_irradiance'],
            source_type=source_type,
            is_simulated=norm['is_simulated'],
            validation_status=norm.get('validation_status', 'valid'),
        )
        db.session.add(reading)
        db.session.flush()

        for s in norm['strings']:
            db.session.add(SolarStringReading(
                solar_reading_id=reading.id,
                string_identifier=s['string_identifier'],
                dc_voltage=s['dc_voltage'],
                dc_current=s['dc_current'],
                power_kw=s['power_kw'],
                panel_temperature=s['panel_temperature'],
                status=s['status'],
            ))

        db.session.commit()
        return reading
    except Exception as exc:
        db.session.rollback()
        raise IngestionError(f"Database ingestion failed: {exc}", 500) from exc
