"""Open-Meteo weather integration service for SolSense."""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from app.extensions import db
from app.models import Plant, WeatherReading

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
REQUEST_TIMEOUT_SECONDS = 10


class WeatherServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_coordinates(latitude, longitude):
    """Validate latitude (-90..90) and longitude (-180..180)."""
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise WeatherServiceError("Invalid latitude or longitude format", 400) from exc

    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise WeatherServiceError(
            f"Coordinates out of range: lat={lat}, lon={lon}", 400
        )
    return lat, lon


def parse_plant_coordinates(location_str):
    """Extract (latitude, longitude) from Plant.location if formatted with coordinates."""
    if not location_str or not isinstance(location_str, str):
        return None
    match = re.search(r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)", location_str)
    if not match:
        return None
    return validate_coordinates(match.group(1), match.group(2))


def _parse_utc_timestamp(ts_str):
    if not ts_str or not isinstance(ts_str, str):
        raise WeatherServiceError("Missing or invalid timestamp from weather API", 502)
    raw = ts_str.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise WeatherServiceError(f"Invalid timestamp '{ts_str}' from weather API", 502) from exc
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def fetch_open_meteo_current(latitude, longitude):
    """Fetch current weather & solar radiation from Open-Meteo API."""
    lat, lon = validate_coordinates(latitude, longitude)
    params = urllib.parse.urlencode({
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,cloud_cover,wind_speed_10m,precipitation,shortwave_radiation",
        "wind_speed_unit": "ms",
        "timezone": "UTC",
    })
    url = f"{OPEN_METEO_URL}?{params}"

    try:
        with urllib.request.urlopen(url, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
            if resp.status != 200:
                raise WeatherServiceError(f"Open-Meteo returned HTTP {resp.status}", 502)
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise WeatherServiceError(f"Open-Meteo HTTP error: {exc.code}", 502) from exc
    except urllib.error.URLError as exc:
        raise WeatherServiceError(f"Open-Meteo network/timeout error: {exc.reason}", 504) from exc
    except TimeoutError as exc:
        raise WeatherServiceError("Open-Meteo request timed out", 504) from exc
    except json.JSONDecodeError as exc:
        raise WeatherServiceError("Invalid JSON response from Open-Meteo", 502) from exc

    current = payload.get("current")
    if not isinstance(current, dict):
        raise WeatherServiceError("Missing 'current' block in Open-Meteo response", 502)

    required_keys = ("time", "temperature_2m", "relative_humidity_2m", "cloud_cover", "wind_speed_10m", "shortwave_radiation")
    for k in required_keys:
        if current.get(k) is None:
            raise WeatherServiceError(f"Missing required weather field '{k}' from Open-Meteo", 502)

    return {
        "timestamp": _parse_utc_timestamp(current["time"]),
        "temperature": float(current["temperature_2m"]),
        "humidity": float(current["relative_humidity_2m"]),
        "cloud_cover": float(current["cloud_cover"]),
        "wind_speed": float(current["wind_speed_10m"]),
        "solar_irradiance": float(current["shortwave_radiation"]),
        "precipitation": float(current.get("precipitation", 0.0) or 0.0),
        "latitude": lat,
        "longitude": lon,
    }


def sync_plant_weather(plant_id, latitude=None, longitude=None):
    """
    Resolve plant coordinates from MySQL (or explicit args), fetch Open-Meteo
    observation, prevent duplicates, and store in weather_readings.
    """
    plant = db.session.get(Plant, plant_id)
    if not plant:
        raise WeatherServiceError(f"Plant '{plant_id}' not found", 404)

    if latitude is not None and longitude is not None:
        lat, lon = validate_coordinates(latitude, longitude)
    elif plant.latitude is not None and plant.longitude is not None:
        lat, lon = validate_coordinates(plant.latitude, plant.longitude)
    else:
        coords = parse_plant_coordinates(plant.location)
        if not coords:
            raise WeatherServiceError(
                f"Plant '{plant_id}' does not have valid latitude/longitude coordinates",
                400,
            )
        lat, lon = coords

    obs = fetch_open_meteo_current(lat, lon)

    existing = WeatherReading.query.filter_by(
        plant_id=plant_id,
        timestamp=obs["timestamp"],
        source_type="external_api",
    ).first()
    if existing:
        return {
            "created": False,
            "reading": existing.to_dict(),
            "message": "Weather observation already recorded for this timestamp",
        }

    reading = WeatherReading(
        plant_id=plant_id,
        timestamp=obs["timestamp"],
        temperature=obs["temperature"],
        humidity=obs["humidity"],
        wind_speed=obs["wind_speed"],
        wind_direction="N/A",
        cloud_cover=obs["cloud_cover"],
        solar_irradiance=obs["solar_irradiance"],
        sensor_status="Open-Meteo API",
        source_type="external_api",
        is_simulated=False,
    )
    try:
        db.session.add(reading)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise WeatherServiceError(f"Failed to persist weather reading: {exc}", 500) from exc

    return {
        "created": True,
        "reading": reading.to_dict(),
        "precipitation_mm": obs["precipitation"],
    }
