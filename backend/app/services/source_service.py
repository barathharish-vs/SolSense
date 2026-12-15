"""Service layer for managing per-plant solar data sources."""
from app.extensions import db
from app.models import Plant, SolarDataSource
from app.schemas.solar_reading_schema import VALID_SOURCE_TYPES, LIVE_SOURCE_TYPES


class SourceServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def register_source(plant_id, source_type, source_name, config_json=None, activate=False):
    """Register a new solar data source for a plant."""
    if not db.session.get(Plant, plant_id):
        raise SourceServiceError(f"Plant '{plant_id}' not found", 404)
    if source_type not in VALID_SOURCE_TYPES:
        raise SourceServiceError(f"Invalid source_type '{source_type}'", 400)
    if activate and source_type not in LIVE_SOURCE_TYPES:
        raise SourceServiceError("Historical CSV sources ('csv_historical') cannot be activated as a live source", 400)

    source = SolarDataSource(
        plant_id=plant_id,
        source_type=source_type,
        source_name=source_name,
        is_active=False,
        config_json=config_json,
    )
    db.session.add(source)
    db.session.flush()

    if activate:
        activate_live_source(plant_id, source.id)
    else:
        db.session.commit()
    return source


def list_sources(plant_id=None):
    """List registered solar data sources, optionally filtered by plant_id."""
    query = SolarDataSource.query
    if plant_id:
        query = query.filter_by(plant_id=plant_id)
    return query.order_by(SolarDataSource.id.asc()).all()


def activate_live_source(plant_id, source_id):
    """Transactionally activate one live source for a plant, deactivating any others."""
    source = db.session.get(SolarDataSource, source_id)
    if not source or source.plant_id != plant_id:
        raise SourceServiceError(f"Source '{source_id}' not found for plant '{plant_id}'", 404)
    if source.source_type not in LIVE_SOURCE_TYPES:
        raise SourceServiceError("Historical CSV sources cannot be activated as a live source", 400)

    try:
        SolarDataSource.query.filter_by(plant_id=plant_id, is_active=True).update({'is_active': False})
        source.is_active = True
        db.session.commit()
        return source
    except Exception as exc:
        db.session.rollback()
        raise SourceServiceError(f"Failed to activate source: {exc}", 500) from exc


def deactivate_live_source(plant_id, source_id):
    """Deactivate a live source for a plant."""
    source = db.session.get(SolarDataSource, source_id)
    if not source or source.plant_id != plant_id:
        raise SourceServiceError(f"Source '{source_id}' not found for plant '{plant_id}'", 404)
    source.is_active = False
    db.session.commit()
    return source
