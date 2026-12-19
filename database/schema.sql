-- SolSense MySQL Database Schema Definition (Phase 2: 9-Table Architecture)
-- Database: solsense_db

CREATE DATABASE IF NOT EXISTS solsense_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE solsense_db;

-- 1. Plants Table
CREATE TABLE IF NOT EXISTS plants (
    id VARCHAR(50) NOT NULL PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    location VARCHAR(200) NOT NULL,
    latitude DECIMAL(9, 6) NULL,
    longitude DECIMAL(9, 6) NULL,
    capacity_kw DECIMAL(10, 2) NOT NULL,
    installation_date DATE NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Solar Data Sources Table
CREATE TABLE IF NOT EXISTS solar_data_sources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plant_id VARCHAR(50) NOT NULL,
    source_type VARCHAR(20) NOT NULL,
    source_name VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    config_json JSON NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_solar_data_sources_plant_id (plant_id),
    INDEX ix_solar_data_sources_source_type (source_type),
    CONSTRAINT fk_sources_plant FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Solar Devices Table
CREATE TABLE IF NOT EXISTS solar_devices (
    id VARCHAR(50) NOT NULL PRIMARY KEY,
    plant_id VARCHAR(50) NOT NULL,
    device_type VARCHAR(20) NOT NULL,
    name VARCHAR(100) NOT NULL,
    serial_number VARCHAR(100) NULL UNIQUE,
    api_key_hash VARCHAR(255) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'offline',
    last_seen_at DATETIME NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_solar_devices_plant_id (plant_id),
    CONSTRAINT fk_devices_plant FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Weather Readings Table
CREATE TABLE IF NOT EXISTS weather_readings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plant_id VARCHAR(50) NOT NULL,
    timestamp DATETIME NOT NULL,
    temperature DECIMAL(5, 2) NOT NULL,
    humidity DECIMAL(5, 2) NOT NULL,
    wind_speed DECIMAL(5, 2) NOT NULL,
    wind_direction VARCHAR(20) DEFAULT 'NE',
    cloud_cover DECIMAL(5, 2) NOT NULL,
    solar_irradiance DECIMAL(8, 2) NOT NULL,
    sensor_status VARCHAR(50) DEFAULT 'Online (99.8%)',
    source_type VARCHAR(20) NOT NULL DEFAULT 'python_simulation',
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_weather_readings_plant_id (plant_id),
    INDEX ix_weather_readings_timestamp (timestamp),
    CONSTRAINT fk_weather_plant FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Solar Readings Table
CREATE TABLE IF NOT EXISTS solar_readings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plant_id VARCHAR(50) NOT NULL,
    data_source_id INT NULL,
    device_id VARCHAR(50) NULL,
    timestamp DATETIME NOT NULL,
    voltage DECIMAL(8, 2) NULL,
    current DECIMAL(8, 2) NULL,
    actual_power DECIMAL(10, 5) NULL,
    energy_generated DECIMAL(12, 2) NULL,
    dc_voltage DECIMAL(8, 2) NULL,
    dc_current DECIMAL(8, 2) NULL,
    dc_power DECIMAL(10, 5) NULL,
    ac_voltage DECIMAL(8, 2) NULL,
    ac_current DECIMAL(8, 2) NULL,
    ac_power DECIMAL(10, 5) NULL,
    cumulative_energy_kwh DECIMAL(14, 2) NULL,
    panel_temperature DECIMAL(5, 2) NULL,
    solar_irradiance DECIMAL(8, 2) NULL,
    source_type VARCHAR(20) NOT NULL DEFAULT 'python_simulation',
    is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    validation_status VARCHAR(20) NOT NULL DEFAULT 'valid',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_solar_readings_plant_id (plant_id),
    INDEX ix_solar_readings_data_source_id (data_source_id),
    INDEX ix_solar_readings_device_id (device_id),
    INDEX ix_solar_readings_timestamp (timestamp),
    INDEX ix_solar_readings_source_type (source_type),
    INDEX ix_solar_readings_is_simulated (is_simulated),
    CONSTRAINT fk_solar_plant FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE,
    CONSTRAINT fk_solar_readings_data_source_id FOREIGN KEY (data_source_id) REFERENCES solar_data_sources(id) ON DELETE SET NULL,
    CONSTRAINT fk_solar_readings_device_id FOREIGN KEY (device_id) REFERENCES solar_devices(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Solar String Readings Table
CREATE TABLE IF NOT EXISTS solar_string_readings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    solar_reading_id INT NOT NULL,
    string_identifier VARCHAR(50) NOT NULL,
    dc_voltage DECIMAL(8, 2) NULL,
    dc_current DECIMAL(8, 2) NULL,
    power_kw DECIMAL(10, 2) NULL,
    panel_temperature DECIMAL(5, 2) NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'Optimal',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_solar_string_readings_solar_reading_id (solar_reading_id),
    CONSTRAINT fk_string_solar_reading FOREIGN KEY (solar_reading_id) REFERENCES solar_readings(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Prediction Results Table
CREATE TABLE IF NOT EXISTS prediction_results (
    id INT AUTO_INCREMENT PRIMARY KEY,
    plant_id VARCHAR(50) NOT NULL,
    timestamp DATETIME NOT NULL,
    predicted_solar_power DECIMAL(10, 2) NOT NULL,
    actual_solar_power DECIMAL(10, 2) NULL,
    prediction_model_name VARCHAR(100) NOT NULL,
    deviation_percent DECIMAL(6, 2) NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_prediction_results_plant_id (plant_id),
    INDEX ix_prediction_results_timestamp (timestamp),
    CONSTRAINT fk_prediction_plant FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Fault Alerts Table
CREATE TABLE IF NOT EXISTS fault_alerts (
    id VARCHAR(50) NOT NULL PRIMARY KEY,
    plant_id VARCHAR(50) NOT NULL,
    timestamp DATETIME NOT NULL,
    fault_category VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'warning',
    description TEXT NOT NULL,
    component VARCHAR(100) NULL,
    confidence_score DECIMAL(5, 2) NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'Open Investigation',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_fault_alerts_plant_id (plant_id),
    INDEX ix_fault_alerts_timestamp (timestamp),
    CONSTRAINT fk_fault_plant FOREIGN KEY (plant_id) REFERENCES plants(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. User Settings Table
CREATE TABLE IF NOT EXISTS user_settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    role VARCHAR(100) NOT NULL,
    permissions VARCHAR(100) NOT NULL,
    two_factor_enabled BOOLEAN DEFAULT TRUE,
    critical_voltage_drop DECIMAL(5, 2) DEFAULT 15.0,
    soiling_threshold DECIMAL(5, 2) DEFAULT 12.0,
    inverter_temp_alert DECIMAL(5, 2) DEFAULT 65.0,
    email_alerts BOOLEAN DEFAULT TRUE,
    sms_alerts BOOLEAN DEFAULT FALSE,
    daily_report_summary BOOLEAN DEFAULT TRUE,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
