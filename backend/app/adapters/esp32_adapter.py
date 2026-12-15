"""ESP32 physical sensor adapter (future hardware integration)."""
from app.adapters.base import BaseSolarAdapter


class Esp32Adapter(BaseSolarAdapter):
    source_type = 'esp32_sensor'

    def to_canonical(self, raw_data, plant_id, device_id=None):
        """
        Normalize ESP32 JSON payload to canonical format.
        Expected ESP32 payload keys: timestamp, v_dc, i_dc, p_dc, v_ac, i_ac, p_ac,
        temp_c, irradiance_wm2, energy_kwh (all measurements optional).
        """
        if not isinstance(raw_data, dict):
            raise ValueError("ESP32 payload must be a JSON object")

        return {
            'plant_id': plant_id,
            'source_type': self.source_type,
            'device_id': device_id,
            'timestamp': raw_data.get('timestamp'),
            'is_simulated': False,
            'measurements': {
                'dc_voltage': raw_data.get('v_dc'),
                'dc_current': raw_data.get('i_dc'),
                'dc_power': raw_data.get('p_dc'),
                'ac_voltage': raw_data.get('v_ac'),
                'ac_current': raw_data.get('i_ac'),
                'ac_power': raw_data.get('p_ac'),
                'energy_generated': raw_data.get('energy_kwh'),
                'cumulative_energy_kwh': raw_data.get('total_energy_kwh'),
                'panel_temperature': raw_data.get('temp_c'),
                'solar_irradiance': raw_data.get('irradiance_wm2'),
            },
            'strings': raw_data.get('strings', []),
        }
