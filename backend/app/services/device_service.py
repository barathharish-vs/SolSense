"""Service layer for physical device registration and API-key authentication."""
import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from app.extensions import db
from app.models import Plant, SolarDevice

VALID_DEVICE_TYPES = ('esp32', 'inverter', 'weather_station')


class DeviceServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _hash_api_key(raw_key):
    return hashlib.sha256(raw_key.encode('utf-8')).hexdigest()


def register_device(device_id, plant_id, device_type, name, serial_number=None):
    """Register a device and return (device, raw_api_key). Raw key is only returned once."""
    if not db.session.get(Plant, plant_id):
        raise DeviceServiceError(f"Plant '{plant_id}' not found", 404)
    if device_type not in VALID_DEVICE_TYPES:
        raise DeviceServiceError(f"Invalid device_type '{device_type}'", 400)
    if db.session.get(SolarDevice, device_id):
        raise DeviceServiceError(f"Device '{device_id}' already exists", 409)
    if serial_number and SolarDevice.query.filter_by(serial_number=serial_number).first():
        raise DeviceServiceError(f"Serial number '{serial_number}' already registered", 409)

    raw_key = f"sol_dev_{secrets.token_urlsafe(24)}"
    device = SolarDevice(
        id=device_id,
        plant_id=plant_id,
        device_type=device_type,
        name=name,
        serial_number=serial_number,
        api_key_hash=_hash_api_key(raw_key),
        status='offline',
    )
    db.session.add(device)
    db.session.commit()
    return device, raw_key


def authenticate_device(device_id, raw_api_key):
    """Verify device_id + raw_api_key and update heartbeat."""
    if not device_id or not raw_api_key:
        raise DeviceServiceError("Missing device credentials", 401)
    device = db.session.get(SolarDevice, device_id)
    if not device or not device.api_key_hash:
        raise DeviceServiceError("Invalid device credentials", 401)

    candidate_hash = _hash_api_key(raw_api_key)
    if not hmac.compare_digest(device.api_key_hash, candidate_hash):
        raise DeviceServiceError("Invalid device credentials", 401)

    device.status = 'online'
    device.last_seen_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()
    return device


def list_devices(plant_id=None):
    query = SolarDevice.query
    if plant_id:
        query = query.filter_by(plant_id=plant_id)
    return query.order_by(SolarDevice.created_at.desc()).all()
