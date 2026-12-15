"""CSV and Excel (.xlsx) historical dataset adapter."""
import csv
import io
import openpyxl
from app.adapters.base import BaseSolarAdapter
from app.services.source_service import register_source
from app.services.ingestion_service import ingest_solar_reading, IngestionError


class CsvExcelAdapter(BaseSolarAdapter):
    source_type = 'csv_historical'

    def to_canonical(self, raw_row, plant_id, column_mapping=None, data_source_id=None, unit_scales=None):
        """Map a single row dict using explicit column_mapping to canonical payload."""
        if not column_mapping or not isinstance(column_mapping, dict):
            raise ValueError("Explicit 'column_mapping' is required for CSV/Excel import")

        ts_col = column_mapping.get('timestamp')
        if not ts_col or ts_col not in raw_row:
            raise ValueError(f"Mapped timestamp column '{ts_col}' not found in row")

        measurements = {}
        meas_keys = (
            'dc_voltage', 'dc_current', 'dc_power',
            'ac_voltage', 'ac_current', 'ac_power',
            'energy_generated', 'cumulative_energy_kwh',
            'panel_temperature', 'solar_irradiance',
        )
        scales = unit_scales or {}
        for key in meas_keys:
            col_name = column_mapping.get(key)
            if col_name and col_name in raw_row:
                raw_val = raw_row[col_name]
                if raw_val is not None and str(raw_val).strip() != '' and key in scales:
                    measurements[key] = float(raw_val) * float(scales[key])
                else:
                    measurements[key] = raw_val
            else:
                measurements[key] = None

        return {
            'plant_id': plant_id,
            'source_type': self.source_type,
            'data_source_id': data_source_id,
            'timestamp': str(raw_row[ts_col]),
            'is_simulated': False,
            'measurements': measurements,
            'strings': [],
        }

    def parse_csv_bytes(self, file_bytes):
        text = file_bytes.decode('utf-8-sig')
        reader = csv.DictReader(io.StringIO(text))
        return list(reader)

    def parse_excel_bytes(self, file_bytes):
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h).strip() if h is not None else '' for h in rows[0]]
        result = []
        for row in rows[1:]:
            if all(cell is None for cell in row):
                continue
            result.append({headers[i]: row[i] for i in range(min(len(headers), len(row)))})
        return result

    def bulk_import(self, plant_id, filename, file_bytes, column_mapping, unit_scales=None):
        """Register a historical source record and ingest all rows with accepted/rejected summary."""
        ext = filename.lower().rsplit('.', 1)[-1] if '.' in filename else ''
        if ext == 'csv':
            rows = self.parse_csv_bytes(file_bytes)
        elif ext == 'xlsx':
            rows = self.parse_excel_bytes(file_bytes)
        else:
            raise ValueError("Unsupported file format. Only .csv and .xlsx are supported.")

        # Register source (is_active=False; never activates or deactivates live source)
        source = register_source(
            plant_id=plant_id,
            source_type=self.source_type,
            source_name=f"Import: {filename}",
            config_json={'filename': filename, 'row_count': len(rows)},
            activate=False,
        )

        accepted = 0
        rejected = 0
        errors = []

        for idx, row in enumerate(rows, start=1):
            try:
                payload = self.to_canonical(
                    row,
                    plant_id,
                    column_mapping=column_mapping,
                    data_source_id=source.id,
                    unit_scales=unit_scales,
                )
                ingest_solar_reading(payload, mode='historical')
                accepted += 1
            except (ValueError, IngestionError) as exc:
                rejected += 1
                errors.append({'row': idx, 'error': str(exc)})

        return {
            'data_source_id': source.id,
            'filename': filename,
            'total_rows': len(rows),
            'accepted': accepted,
            'rejected': rejected,
            'errors': errors[:25],
        }
