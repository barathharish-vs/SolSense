from datetime import datetime, timezone
from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class Plant(db.Model):
    """Solar Power Plant master entity."""
    __tablename__ = 'plants'

    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    location = db.Column(db.String(200), nullable=False)
    latitude = db.Column(db.Numeric(9, 6), nullable=True)
    longitude = db.Column(db.Numeric(9, 6), nullable=True)
    capacity_kw = db.Column(db.Numeric(10, 2), nullable=False)
    owner_uid = db.Column(db.String(128), nullable=True, index=True)
    installation_date = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    # Relationships
    data_sources = db.relationship('SolarDataSource', backref='plant', lazy=True, cascade='all, delete-orphan')
    devices = db.relationship('SolarDevice', backref='plant', lazy=True, cascade='all, delete-orphan')
    weather_readings = db.relationship('WeatherReading', backref='plant', lazy=True, cascade='all, delete-orphan')
    solar_readings = db.relationship('SolarReading', backref='plant', lazy=True, cascade='all, delete-orphan')
    predictions = db.relationship('PredictionResult', backref='plant', lazy=True, cascade='all, delete-orphan')
    fault_alerts = db.relationship('FaultAlert', backref='plant', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'owner_uid': self.owner_uid,
            'name': self.name,
            'location': self.location,
            'latitude': float(self.latitude) if self.latitude is not None else None,
            'longitude': float(self.longitude) if self.longitude is not None else None,
            'capacity_kw': float(self.capacity_kw) if self.capacity_kw is not None else None,
            'installation_date': self.installation_date.isoformat() if self.installation_date else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class SolarDataSource(db.Model):
    """Registered solar data sources per plant (CSV, Simulation, ESP32, Inverter)."""
    __tablename__ = 'solar_data_sources'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plant_id = db.Column(db.String(50), db.ForeignKey('plants.id', ondelete='CASCADE'), nullable=False, index=True)
    source_type = db.Column(
        db.Enum('csv_historical', 'python_simulation', 'esp32_sensor', 'college_inverter', name='solar_source_type_enum', native_enum=False),
        nullable=False,
        index=True
    )
    source_name = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=False)
    config_json = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    solar_readings = db.relationship('SolarReading', backref='data_source', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'plant_id': self.plant_id,
            'source_type': self.source_type,
            'source_name': self.source_name,
            'is_active': self.is_active,
            'config_json': self.config_json,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class SolarDevice(db.Model):
    """Physical devices and inverters (ESP32, Inverter, Weather Station)."""
    __tablename__ = 'solar_devices'

    id = db.Column(db.String(50), primary_key=True)
    plant_id = db.Column(db.String(50), db.ForeignKey('plants.id', ondelete='CASCADE'), nullable=False, index=True)
    device_type = db.Column(
        db.Enum('esp32', 'inverter', 'weather_station', name='device_type_enum', native_enum=False),
        nullable=False
    )
    name = db.Column(db.String(100), nullable=False)
    serial_number = db.Column(db.String(100), nullable=True, unique=True)
    api_key_hash = db.Column(db.String(255), nullable=True)
    status = db.Column(
        db.Enum('online', 'offline', 'maintenance', name='device_status_enum', native_enum=False),
        nullable=False,
        default='offline'
    )
    last_seen_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    solar_readings = db.relationship('SolarReading', backref='device', lazy=True)

    def to_dict(self):
        # Never expose api_key_hash in API responses
        return {
            'id': self.id,
            'plant_id': self.plant_id,
            'device_type': self.device_type,
            'name': self.name,
            'serial_number': self.serial_number,
            'status': self.status,
            'last_seen_at': self.last_seen_at.isoformat() if self.last_seen_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class WeatherReading(db.Model):
    """Weather and meteorological station readings (independent environmental input)."""
    __tablename__ = 'weather_readings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plant_id = db.Column(db.String(50), db.ForeignKey('plants.id', ondelete='CASCADE'), nullable=False, index=True)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    temperature = db.Column(db.Numeric(5, 2), nullable=False)
    humidity = db.Column(db.Numeric(5, 2), nullable=False)
    wind_speed = db.Column(db.Numeric(5, 2), nullable=False)
    wind_direction = db.Column(db.String(20), default='NE')
    cloud_cover = db.Column(db.Numeric(5, 2), nullable=False)
    solar_irradiance = db.Column(db.Numeric(8, 2), nullable=False)
    sensor_status = db.Column(db.String(50), default='Online (99.8%)')
    source_type = db.Column(
        db.Enum('external_api', 'physical_sensor', 'csv_historical', 'python_simulation', name='weather_source_type_enum', native_enum=False),
        nullable=False,
        default='python_simulation'
    )
    is_simulated = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utc_now)

    def to_dict(self):
        return {
            'id': self.id,
            'plant_id': self.plant_id,
            'timestamp': self.timestamp.isoformat(),
            'temperature': float(self.temperature),
            'humidity': float(self.humidity),
            'wind_speed': float(self.wind_speed),
            'wind_direction': self.wind_direction,
            'cloud_cover': float(self.cloud_cover),
            'solar_irradiance': float(self.solar_irradiance),
            'sensor_status': self.sensor_status,
            'source_type': self.source_type,
            'is_simulated': self.is_simulated
        }


class SolarReading(db.Model):
    """Normalized solar array electrical and environmental telemetry readings."""
    __tablename__ = 'solar_readings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plant_id = db.Column(db.String(50), db.ForeignKey('plants.id', ondelete='CASCADE'), nullable=False, index=True)
    data_source_id = db.Column(db.Integer, db.ForeignKey('solar_data_sources.id', ondelete='SET NULL'), nullable=True, index=True)
    device_id = db.Column(db.String(50), db.ForeignKey('solar_devices.id', ondelete='SET NULL'), nullable=True, index=True)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)

    # Legacy / summary fields (nullable for partial sources; no 0.0 default)
    voltage = db.Column(db.Numeric(8, 2), nullable=True)
    current = db.Column(db.Numeric(8, 2), nullable=True)
    actual_power = db.Column(db.Numeric(10, 5), nullable=True)
    energy_generated = db.Column(db.Numeric(12, 2), nullable=True)  # Interval energy (kWh)

    # Extended DC/AC & cumulative measurements (nullable; NULL != 0.0)
    dc_voltage = db.Column(db.Numeric(8, 2), nullable=True)
    dc_current = db.Column(db.Numeric(8, 2), nullable=True)
    dc_power = db.Column(db.Numeric(10, 5), nullable=True)
    ac_voltage = db.Column(db.Numeric(8, 2), nullable=True)
    ac_current = db.Column(db.Numeric(8, 2), nullable=True)
    ac_power = db.Column(db.Numeric(10, 5), nullable=True)
    cumulative_energy_kwh = db.Column(db.Numeric(14, 2), nullable=True)
    panel_temperature = db.Column(db.Numeric(5, 2), nullable=True)
    solar_irradiance = db.Column(db.Numeric(8, 2), nullable=True)

    # Origin & validation metadata
    source_type = db.Column(
        db.Enum('csv_historical', 'python_simulation', 'esp32_sensor', 'college_inverter', name='solar_source_type_enum', native_enum=False),
        nullable=False,
        default='python_simulation',
        index=True
    )
    is_simulated = db.Column(db.Boolean, nullable=False, default=False, index=True)
    validation_status = db.Column(
        db.Enum('valid', 'warning', 'invalid', name='validation_status_enum', native_enum=False),
        nullable=False,
        default='valid'
    )
    created_at = db.Column(db.DateTime, default=utc_now)

    # Child string readings
    string_readings = db.relationship('SolarStringReading', backref='solar_reading', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id': self.id,
            'plant_id': self.plant_id,
            'data_source_id': self.data_source_id,
            'device_id': self.device_id,
            'timestamp': self.timestamp.isoformat(),
            'voltage': float(self.voltage) if self.voltage is not None else None,
            'current': float(self.current) if self.current is not None else None,
            'actual_power': float(self.actual_power) if self.actual_power is not None else None,
            'energy_generated': float(self.energy_generated) if self.energy_generated is not None else None,
            'dc_voltage': float(self.dc_voltage) if self.dc_voltage is not None else None,
            'dc_current': float(self.dc_current) if self.dc_current is not None else None,
            'dc_power': float(self.dc_power) if self.dc_power is not None else None,
            'ac_voltage': float(self.ac_voltage) if self.ac_voltage is not None else None,
            'ac_current': float(self.ac_current) if self.ac_current is not None else None,
            'ac_power': float(self.ac_power) if self.ac_power is not None else None,
            'cumulative_energy_kwh': float(self.cumulative_energy_kwh) if self.cumulative_energy_kwh is not None else None,
            'panel_temperature': float(self.panel_temperature) if self.panel_temperature is not None else None,
            'solar_irradiance': float(self.solar_irradiance) if self.solar_irradiance is not None else None,
            'source_type': self.source_type,
            'is_simulated': self.is_simulated,
            'validation_status': self.validation_status,
            'strings': [s.to_dict() for s in self.string_readings]
        }


class SolarStringReading(db.Model):
    """Individual solar string measurements linked to a parent SolarReading."""
    __tablename__ = 'solar_string_readings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    solar_reading_id = db.Column(db.Integer, db.ForeignKey('solar_readings.id', ondelete='CASCADE'), nullable=False, index=True)
    string_identifier = db.Column(db.String(50), nullable=False)
    dc_voltage = db.Column(db.Numeric(8, 2), nullable=True)
    dc_current = db.Column(db.Numeric(8, 2), nullable=True)
    power_kw = db.Column(db.Numeric(10, 2), nullable=True)
    panel_temperature = db.Column(db.Numeric(5, 2), nullable=True)
    status = db.Column(
        db.Enum('Optimal', 'Warning', 'Critical', 'Offline', name='string_status_enum', native_enum=False),
        nullable=False,
        default='Optimal'
    )
    created_at = db.Column(db.DateTime, default=utc_now)

    def to_dict(self):
        return {
            'id': self.id,
            'solar_reading_id': self.solar_reading_id,
            'string_identifier': self.string_identifier,
            'dc_voltage': float(self.dc_voltage) if self.dc_voltage is not None else None,
            'dc_current': float(self.dc_current) if self.dc_current is not None else None,
            'power_kw': float(self.power_kw) if self.power_kw is not None else None,
            'panel_temperature': float(self.panel_temperature) if self.panel_temperature is not None else None,
            'status': self.status
        }


class PredictionResult(db.Model):
    """ML prediction outcomes and model comparisons."""
    __tablename__ = 'prediction_results'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    plant_id = db.Column(db.String(50), db.ForeignKey('plants.id', ondelete='CASCADE'), nullable=False, index=True)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    predicted_solar_power = db.Column(db.Numeric(10, 2), nullable=False)
    actual_solar_power = db.Column(db.Numeric(10, 2), nullable=True)
    prediction_model_name = db.Column(db.String(100), nullable=False)
    deviation_percent = db.Column(db.Numeric(6, 2), nullable=True)
    created_at = db.Column(db.DateTime, default=utc_now)

    def to_dict(self):
        return {
            'id': self.id,
            'plant_id': self.plant_id,
            'timestamp': self.timestamp.isoformat(),
            'predicted_solar_power': float(self.predicted_solar_power),
            'actual_solar_power': float(self.actual_solar_power) if self.actual_solar_power is not None else None,
            'prediction_model_name': self.prediction_model_name,
            'deviation_percent': float(self.deviation_percent) if self.deviation_percent is not None else None
        }


class FaultAlert(db.Model):
    """Detected electrical, thermal, and mechanical anomalies."""
    __tablename__ = 'fault_alerts'

    id = db.Column(db.String(50), primary_key=True)
    plant_id = db.Column(db.String(50), db.ForeignKey('plants.id', ondelete='CASCADE'), nullable=False, index=True)
    timestamp = db.Column(db.DateTime, nullable=False, index=True)
    fault_category = db.Column(db.String(100), nullable=False)
    severity = db.Column(
        db.Enum('critical', 'warning', 'info', name='fault_severity_enum', native_enum=False),
        nullable=False,
        default='warning'
    )
    description = db.Column(db.Text, nullable=False)
    component = db.Column(db.String(100), nullable=True)
    confidence_score = db.Column(db.Numeric(5, 2), nullable=True)
    status = db.Column(db.String(50), nullable=False, default='Open Investigation')
    created_at = db.Column(db.DateTime, default=utc_now)

    def to_dict(self):
        return {
            'id': self.id,
            'plant_id': self.plant_id,
            'timestamp': self.timestamp.isoformat(),
            'fault_category': self.fault_category,
            'severity': self.severity,
            'description': self.description,
            'component': self.component,
            'confidence_score': float(self.confidence_score) if self.confidence_score is not None else None,
            'status': self.status
        }


class UserSetting(db.Model):
    """User preferences, performance thresholds, and alerts."""
    __tablename__ = 'user_settings'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    firebase_uid = db.Column(db.String(128), nullable=True, unique=True, index=True)
    user_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), nullable=False, unique=True)
    role = db.Column(db.String(100), nullable=False)
    permissions = db.Column(db.String(100), nullable=False)
    two_factor_enabled = db.Column(db.Boolean, default=True)
    critical_voltage_drop = db.Column(db.Numeric(5, 2), default=15.0)
    soiling_threshold = db.Column(db.Numeric(5, 2), default=12.0)
    inverter_temp_alert = db.Column(db.Numeric(5, 2), default=65.0)
    email_alerts = db.Column(db.Boolean, default=True)
    sms_alerts = db.Column(db.Boolean, default=False)
    daily_report_summary = db.Column(db.Boolean, default=True)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    def to_dict(self):
        return {
            'id': self.id,
            'firebase_uid': self.firebase_uid,
            'user_name': self.user_name,
            'email': self.email,
            'role': self.role,
            'permissions': self.permissions,
            'two_factor_enabled': self.two_factor_enabled,
            'critical_voltage_drop': float(self.critical_voltage_drop) if self.critical_voltage_drop is not None else 15.0,
            'soiling_threshold': float(self.soiling_threshold) if self.soiling_threshold is not None else 12.0,
            'inverter_temp_alert': float(self.inverter_temp_alert) if self.inverter_temp_alert is not None else 65.0,
            'email_alerts': self.email_alerts,
            'sms_alerts': self.sms_alerts,
            'daily_report_summary': self.daily_report_summary
        }


class FcmDeviceToken(db.Model):
    """Registered Firebase Cloud Messaging (FCM) device tokens per Firebase UID."""
    __tablename__ = 'fcm_device_tokens'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    firebase_uid = db.Column(db.String(128), nullable=False, index=True)
    token = db.Column(db.String(512), nullable=False, unique=True)
    device_label = db.Column(db.String(100), nullable=True, default='Web Browser')
    created_at = db.Column(db.DateTime, default=utc_now)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    def to_dict(self):
        return {
            'id': self.id,
            'firebase_uid': self.firebase_uid,
            'device_label': self.device_label,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
