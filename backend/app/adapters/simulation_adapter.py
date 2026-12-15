"""Python-based solar simulation adapter."""
import math
import random
from datetime import datetime, timezone
from app.adapters.base import BaseSolarAdapter
from app.services.ingestion_service import ingest_solar_reading


class SimulationAdapter(BaseSolarAdapter):
    source_type = 'python_simulation'

    def to_canonical(self, raw_data, plant_id, **kwargs):
        return {
            'plant_id': plant_id,
            'source_type': self.source_type,
            'timestamp': raw_data['timestamp'],
            'is_simulated': True,
            'measurements': raw_data['measurements'],
            'strings': raw_data.get('strings', []),
        }

    def generate_reading(self, plant_id, timestamp=None, scenario='normal'):
        """Generate realistic time-based solar telemetry (explicitly marked is_simulated=True)."""
        dt = timestamp or datetime.now(timezone.utc)
        hour = dt.hour + dt.minute / 60.0

        # Daylight curve (6:00 to 18:00)
        solar_factor = max(0.0, math.sin(math.pi * (hour - 6.0) / 12.0)) if 6.0 <= hour <= 18.0 else 0.0
        irradiance = round(950.0 * solar_factor * random.uniform(0.95, 1.05), 2) if solar_factor > 0 else 0.0
        panel_temp = round(22.0 + 25.0 * solar_factor + random.uniform(-1.0, 1.0), 2)

        if scenario == 'fault_voltage_drop':
            dc_voltage = round(520.0 * (0.8 if solar_factor > 0 else 0.0), 2)
            dc_current = round(14.0 * solar_factor, 2)
        else:
            dc_voltage = round(780.0 + 20.0 * solar_factor, 2) if solar_factor > 0 else 0.0
            dc_current = round(24.5 * solar_factor * random.uniform(0.96, 1.04), 2)

        dc_power = round((dc_voltage * dc_current) / 1000.0, 2)
        ac_power = round(dc_power * 0.96, 2)
        ac_voltage = 415.0 if solar_factor > 0 else 0.0
        ac_current = round((ac_power * 1000.0) / (ac_voltage * 1.732), 2) if ac_voltage > 0 else 0.0

        raw = {
            'timestamp': dt.isoformat(),
            'measurements': {
                'dc_voltage': dc_voltage,
                'dc_current': dc_current,
                'dc_power': dc_power,
                'ac_voltage': ac_voltage,
                'ac_current': ac_current,
                'ac_power': ac_power,
                'energy_generated': round(ac_power * 0.25, 2),  # 15-min interval kWh
                'cumulative_energy_kwh': None,
                'panel_temperature': panel_temp,
                'solar_irradiance': irradiance,
            },
            'strings': [
                {
                    'string_identifier': 'String A-01',
                    'dc_voltage': dc_voltage,
                    'dc_current': round(dc_current * 0.5, 2),
                    'power_kw': round(dc_power * 0.5, 2),
                    'panel_temperature': panel_temp,
                    'status': 'Warning' if scenario == 'fault_voltage_drop' else 'Optimal',
                },
                {
                    'string_identifier': 'String A-02',
                    'dc_voltage': dc_voltage,
                    'dc_current': round(dc_current * 0.5, 2),
                    'power_kw': round(dc_power * 0.5, 2),
                    'panel_temperature': panel_temp,
                    'status': 'Optimal',
                },
            ],
        }
        return self.to_canonical(raw, plant_id)

    def run_and_ingest(self, plant_id, timestamp=None, scenario='normal'):
        payload = self.generate_reading(plant_id, timestamp=timestamp, scenario=scenario)
        return ingest_solar_reading(payload, mode='live')
