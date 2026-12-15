"""
SolSense — Phase B: Source-Independent Canonical Data Loaders.

Provides loaders for canonical CSV/JSON records, an optional PVDAQ-to-canonical
adapter for pipeline validation, and a MySQL loader interface for future use.
Always excludes simulated/demo records (`is_simulated=True`) from real ML training.
"""

import json
from pathlib import Path
from typing import Any, Dict, List
import pandas as pd


def filter_real_records(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Only include records explicitly marked as real (`is_simulated is False`).
    Records with `is_simulated=True`, `None`, missing, or non-boolean values
    are excluded for data safety.
    """
    return [r for r in records if isinstance(r.get("is_simulated"), bool) and r.get("is_simulated") is False]


def load_canonical_csv(csv_path: Path) -> List[Dict[str, Any]]:
    """Load records from a canonical CSV file."""
    df = pd.read_csv(csv_path)
    records = df.where(pd.notnull(df), None).to_dict(orient="records")
    return filter_real_records(records)


def load_canonical_json(json_path: Path) -> List[Dict[str, Any]]:
    """Load records from a canonical JSON file."""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Canonical JSON must contain a list of records")
    return filter_real_records(data)


def load_pvdaq_as_canonical(
    csv_path: Path,
    plant_id: str = "PVDAQ-10",
    capacity_kw: float = 1.12,
) -> List[Dict[str, Any]]:
    """
    Convert NREL PVDAQ CSV rows into canonical SolSense dictionaries
    for pipeline validation only.
    """
    df = pd.read_csv(csv_path)
    records: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        mod_temps = [row.get("module_temp_1__429"), row.get("module_temp_2__430"), row.get("module_temp_3__431")]
        valid_temps = [float(t) for t in mod_temps if pd.notnull(t)]
        panel_temp = sum(valid_temps) / len(valid_temps) if valid_temps else None

        records.append({
            "plant_id": plant_id,
            "timestamp": str(row["measured_on"]),
            "capacity_kw": capacity_kw,
            "solar_irradiance": float(row["poa_irradiance__421"]) if pd.notnull(row.get("poa_irradiance__421")) else None,
            "panel_temperature": panel_temp,
            "ambient_temperature": float(row["ambient_temp__428"]) if pd.notnull(row.get("ambient_temp__428")) else None,
            "actual_power_kw": float(row["ac_power__423"]) * 0.001 if pd.notnull(row.get("ac_power__423")) else None,
            "is_simulated": False,
        })
    return records
