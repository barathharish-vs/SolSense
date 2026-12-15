"""College solar inverter adapter (future authorized integration)."""
from app.adapters.base import BaseSolarAdapter


class CollegeInverterAdapter(BaseSolarAdapter):
    source_type = 'college_inverter'

    def __init__(self, field_mapping=None):
        self.field_mapping = field_mapping or {
            'timestamp': 'timestamp',
            'ac_power': 'ac_power_kw',
            'ac_voltage': 'grid_voltage_v',
            'ac_current': 'grid_current_a',
            'dc_voltage': 'pv_voltage_v',
            'dc_current': 'pv_current_a',
            'dc_power': 'pv_power_kw',
            'cumulative_energy_kwh': 'total_yield_kwh',
            'panel_temperature': 'inverter_temp_c',
        }

    def to_canonical(self, raw_data, plant_id, device_id=None):
        """Map authorized inverter payload using configured field_mapping."""
        if not isinstance(raw_data, dict):
            raise ValueError("Inverter payload must be a JSON object")

        m = self.field_mapping
        return {
            'plant_id': plant_id,
            'source_type': self.source_type,
            'device_id': device_id,
            'timestamp': raw_data.get(m.get('timestamp', 'timestamp')),
            'is_simulated': False,
            'measurements': {
                'dc_voltage': raw_data.get(m.get('dc_voltage')),
                'dc_current': raw_data.get(m.get('dc_current')),
                'dc_power': raw_data.get(m.get('dc_power')),
                'ac_voltage': raw_data.get(m.get('ac_voltage')),
                'ac_current': raw_data.get(m.get('ac_current')),
                'ac_power': raw_data.get(m.get('ac_power')),
                'energy_generated': raw_data.get(m.get('energy_generated')),
                'cumulative_energy_kwh': raw_data.get(m.get('cumulative_energy_kwh')),
                'panel_temperature': raw_data.get(m.get('panel_temperature')),
                'solar_irradiance': raw_data.get(m.get('solar_irradiance')),
            },
            'strings': raw_data.get('strings', []),
        }
