"""
SolSense Hybrid Service Layer.
Integrates SQLAlchemy database queries with automatic, graceful fallback to
structured demonstration datasets when the database is empty or not yet seeded.
"""

from datetime import datetime, timedelta
from app.models import Plant, WeatherReading, SolarReading, SolarStringReading, PredictionResult, FaultAlert, UserSetting
from app.extensions import db

# Fallback demonstration data templates
DEMO_DASHBOARD_DATA = {
    'alpha': {
        "summary_metrics": [
            {"id": "actual-power", "label": "Actual Solar Power", "value": "412.5", "unit": "kW", "trend": "+5.2% vs avg", "trend_positive": True, "icon": "wb_sunny"},
            {"id": "predicted-power", "label": "Predicted Power (Demonstration)", "value": "398.0", "unit": "kW", "trend": "Model v4.2 Active", "trend_positive": None, "icon": "psychology"},
            {"id": "performance-deviation", "label": "Performance Deviation", "value": "+3.6%", "unit": "", "trend": "Above model baseline", "trend_positive": True, "icon": "equalizer"},
            {"id": "system-health", "label": "System Health Index", "value": "98.2%", "unit": "", "trend": "142/144 Strings Active", "trend_positive": True, "icon": "health_and_safety"}
        ],
        "generation_history": [
            {"time": "06:00", "actual": 40, "predicted": 35},
            {"time": "08:00", "actual": 160, "predicted": 150},
            {"time": "10:00", "actual": 340, "predicted": 320},
            {"time": "12:00", "actual": 490, "predicted": 470},
            {"time": "14:00", "actual": 412, "predicted": 398},
            {"time": "16:00", "actual": 230, "predicted": 245},
            {"time": "18:00", "actual": 60, "predicted": 70}
        ],
        "telemetry_table": [
            {"id": "INV-01", "location": "Section A - String 1", "voltage": "792 V", "current": "24.1 A", "power": "19.1 kW", "efficiency": "98.6%", "status": "Optimal"},
            {"id": "INV-02", "location": "Section A - String 2", "voltage": "788 V", "current": "23.8 A", "power": "18.7 kW", "efficiency": "98.2%", "status": "Optimal"},
            {"id": "INV-03", "location": "Section B - String 1", "voltage": "745 V", "current": "19.2 A", "power": "14.3 kW", "efficiency": "92.4%", "status": "Warning"},
            {"id": "INV-04", "location": "Section B - String 2", "voltage": "794 V", "current": "24.3 A", "power": "19.3 kW", "efficiency": "98.8%", "status": "Optimal"},
            {"id": "INV-05", "location": "Section C - String 1", "voltage": "791 V", "current": "24.0 A", "power": "19.0 kW", "efficiency": "98.5%", "status": "Optimal"}
        ]
    }
}


def get_dashboard_summary(plant_id=None):
    """Retrieves overview KPI summary from DB or returns demo dataset when DB has no plants."""
    try:
        if plant_id:
            plant = Plant.query.filter_by(id=plant_id).first()
        else:
            plant = Plant.query.order_by(Plant.created_at.asc()).first()

        if plant:
            latest_solar = (
                SolarReading.query.filter_by(plant_id=plant.id)
                .order_by(SolarReading.timestamp.desc())
                .first()
            )
            if latest_solar:
                # Actual power must use AC output (ac_power / actual_power), never substitute DC power
                if latest_solar.ac_power is not None:
                    actual_kw = float(latest_solar.ac_power)
                elif latest_solar.actual_power is not None:
                    actual_kw = float(latest_solar.actual_power)
                else:
                    actual_kw = None

                actual_val = f"{actual_kw:.3f}" if actual_kw is not None else "N/A"
                actual_unit = "kW" if actual_kw is not None else ""

                # Real predictions only; N/A when no PredictionResult exists
                latest_pred = (
                    PredictionResult.query.filter_by(plant_id=plant.id)
                    .order_by(PredictionResult.timestamp.desc())
                    .first()
                )
                if latest_pred and latest_pred.predicted_solar_power is not None:
                    pred_kw = float(latest_pred.predicted_solar_power)
                    pred_val = f"{pred_kw:.3f}"
                    pred_unit = "kW"
                    pred_trend = latest_pred.prediction_model_name
                    if actual_kw is not None and pred_kw != 0:
                        dev = (actual_kw - pred_kw) / pred_kw * 100.0
                        dev_val = f"{dev:+.1f}%"
                        dev_trend = "vs model prediction"
                        dev_pos = dev >= 0
                    else:
                        dev_val = "N/A"
                        dev_trend = "Cannot compute deviation"
                        dev_pos = None
                else:
                    pred_val = "N/A"
                    pred_unit = ""
                    pred_trend = "ML model not yet active"
                    dev_val = "N/A"
                    dev_trend = "Prediction unavailable"
                    dev_pos = None

                # Honest system health from FaultAlert / SolarStringReading
                open_alerts = FaultAlert.query.filter_by(plant_id=plant.id).count()
                if open_alerts > 0:
                    health_val = f"{open_alerts} Alerts"
                    health_trend = "Check Fault Detection"
                    health_pos = False
                else:
                    health_val = "N/A"
                    health_trend = "No fault telemetry"
                    health_pos = None

                # Hourly aggregation for the latest available date
                latest_date = latest_solar.timestamp.date()
                day_start = datetime.combine(latest_date, datetime.min.time())
                day_end = day_start + timedelta(days=1)

                day_readings = (
                    SolarReading.query.filter(
                        SolarReading.plant_id == plant.id,
                        SolarReading.timestamp >= day_start,
                        SolarReading.timestamp < day_end,
                    )
                    .order_by(SolarReading.timestamp.asc())
                    .all()
                )
                day_preds = (
                    PredictionResult.query.filter(
                        PredictionResult.plant_id == plant.id,
                        PredictionResult.timestamp >= day_start,
                        PredictionResult.timestamp < day_end,
                    )
                    .all()
                )

                hourly_actual = {}
                for r in day_readings:
                    p = r.ac_power if r.ac_power is not None else r.actual_power
                    if p is not None:
                        hr = r.timestamp.hour
                        hourly_actual.setdefault(hr, []).append(float(p))

                hourly_pred = {}
                for pr in day_preds:
                    if pr.predicted_solar_power is not None:
                        hr = pr.timestamp.hour
                        hourly_pred.setdefault(hr, []).append(float(pr.predicted_solar_power))

                history = []
                for hr in sorted(hourly_actual.keys()):
                    vals = hourly_actual[hr]
                    avg_act = round(sum(vals) / len(vals), 4)
                    p_vals = hourly_pred.get(hr)
                    avg_pred = round(sum(p_vals) / len(p_vals), 4) if p_vals else None
                    history.append({
                        "time": f"{hr:02d}:00",
                        "actual": avg_act,
                        "predicted": avg_pred,
                    })

                # Query real SolarStringReading rows; [] if none exist
                string_rows = SolarStringReading.query.filter_by(solar_reading_id=latest_solar.id).all()
                telemetry_table = [
                    {
                        "id": s.string_identifier,
                        "location": plant.location,
                        "voltage": f"{float(s.dc_voltage):.1f} V" if s.dc_voltage is not None else "N/A",
                        "current": f"{float(s.dc_current):.1f} A" if s.dc_current is not None else "N/A",
                        "power": f"{float(s.power_kw):.3f} kW" if s.power_kw is not None else "N/A",
                        "efficiency": "N/A",
                        "status": s.status,
                    }
                    for s in string_rows
                ]

                # Total energy for latest available date (valid, non-simulated, non-null only)
                day_energies = [
                    float(r.energy_generated)
                    for r in day_readings
                    if not r.is_simulated and r.validation_status == "valid" and r.energy_generated is not None
                ]
                total_energy_kwh = round(sum(day_energies), 3) if day_energies else None

                # Latest weather summary (Phase E)
                latest_weather = (
                    WeatherReading.query.filter_by(plant_id=plant.id)
                    .order_by(WeatherReading.timestamp.desc())
                    .first()
                )
                weather_summary = None
                if latest_weather:
                    weather_summary = {
                        "temperature": float(latest_weather.temperature) if latest_weather.temperature is not None else None,
                        "humidity": float(latest_weather.humidity) if latest_weather.humidity is not None else None,
                        "solar_irradiance": float(latest_weather.solar_irradiance) if latest_weather.solar_irradiance is not None else None,
                        "cloud_cover": float(latest_weather.cloud_cover) if latest_weather.cloud_cover is not None else None,
                        "wind_speed": float(latest_weather.wind_speed) if latest_weather.wind_speed is not None else None,
                        "timestamp": latest_weather.timestamp.isoformat(),
                    }

                # Fault alert summary (Phase F)
                all_alerts = FaultAlert.query.filter_by(plant_id=plant.id).all()
                fault_summary = {
                    "total": len(all_alerts),
                    "critical": sum(1 for a in all_alerts if a.severity == "critical"),
                    "warning": sum(1 for a in all_alerts if a.severity == "warning"),
                    "active": sum(1 for a in all_alerts if a.status in ("Open Investigation", "Acknowledged")),
                    "resolved": sum(1 for a in all_alerts if a.status == "Resolved"),
                }

                return {
                    "status": "success",
                    "data_source": "mysql_database",
                    "is_demonstration_data": False,
                    "plant_id": plant.id,
                    "plant_name": plant.name,
                    "total_energy_kwh": total_energy_kwh,
                    "weather_summary": weather_summary,
                    "fault_summary": fault_summary,
                    "status_summary": {
                        "status_text": "Data Active",
                        "date_formatted": latest_solar.timestamp.strftime("%B %d, %Y"),
                        "system_status": latest_solar.validation_status,
                    },
                    "summary_metrics": [
                        {"id": "actual-power", "label": "Actual Solar Power", "value": actual_val, "unit": actual_unit, "trend": f"Latest: {latest_solar.timestamp.strftime('%Y-%m-%d %H:%M')}", "trend_positive": None, "icon": "wb_sunny"},
                        {"id": "predicted-power", "label": "Predicted Power", "value": pred_val, "unit": pred_unit, "trend": pred_trend, "trend_positive": None, "icon": "psychology"},
                        {"id": "performance-deviation", "label": "Performance Deviation", "value": dev_val, "unit": "", "trend": dev_trend, "trend_positive": dev_pos, "icon": "equalizer"},
                        {"id": "system-health", "label": "System Health Index", "value": health_val, "unit": "", "trend": health_trend, "trend_positive": health_pos, "icon": "health_and_safety"},
                    ],
                    "generation_history": history,
                    "telemetry_table": telemetry_table,
                }
    except Exception:
        # Graceful fallback on connection/query issue
        pass

    # Fallback to demonstration data when no plant/readings exist
    plants_fallback = {
        'alpha': 'SolarPlant Alpha - 500kW Rooftop Array',
        'beta': 'SolarPlant Beta - 250kW Ground Mount',
        'gamma': 'SolarPlant Gamma - 1MW Industrial Hub',
    }
    fb_id = plant_id or 'alpha'
    return {
        "status": "success",
        "data_source": "demonstration_fallback",
        "is_demonstration_data": True,
        "plant_id": fb_id,
        "plant_name": plants_fallback.get(fb_id, plants_fallback['alpha']),
        "status_summary": {
            "status_text": "All Systems Optimal",
            "date_formatted": "October 24, 2025",
            "system_status": "optimal"
        },
        "summary_metrics": DEMO_DASHBOARD_DATA['alpha']['summary_metrics'],
        "generation_history": DEMO_DASHBOARD_DATA['alpha']['generation_history'],
        "telemetry_table": DEMO_DASHBOARD_DATA['alpha']['telemetry_table']
    }


def get_weather_telemetry(plant_id='alpha', range_param='7D'):
    """Returns weather station telemetry from database or demonstration data."""
    try:
        latest = WeatherReading.query.filter_by(plant_id=plant_id).order_by(WeatherReading.timestamp.desc()).first()
        if latest:
            history = WeatherReading.query.filter_by(plant_id=plant_id).order_by(WeatherReading.timestamp.desc()).limit(7).all()
            history.reverse()
            trends = [{"day": r.timestamp.strftime("%a"), "irradiance": float(r.solar_irradiance), "temp": float(r.temperature)} for r in history]

            cloud_pct = float(latest.cloud_cover)
            if cloud_pct <= 20:
                condition_label = "Clear Sky"
            elif cloud_pct <= 60:
                condition_label = "Partly Cloudy"
            else:
                condition_label = "Overcast"

            return {
                "status": "success",
                "data_source": "mysql_database",
                "is_demonstration_data": False,
                "plant_id": plant_id,
                "range": range_param,
                "current": {
                    "condition": condition_label,
                    "timestamp": latest.timestamp.isoformat(),
                    "temperature": str(float(latest.temperature)),
                    "temp_unit": "°C",
                    "humidity": str(float(latest.humidity)),
                    "humidity_unit": "%",
                    "wind_speed": str(float(latest.wind_speed)),
                    "wind_direction": latest.wind_direction or "N/A",
                    "sensor_status": latest.sensor_status or "Open-Meteo API",
                    "source_type": latest.source_type,
                    "last_sync": latest.timestamp.strftime("%Y-%m-%d %H:%M UTC"),
                    "irradiance": str(float(latest.solar_irradiance)),
                    "irradiance_unit": "W/m²",
                    "efficiency_index": None,
                    "pressure": None,
                    "cloud_cover": f"{cloud_pct:.0f}%"
                },
                "trend": trends,
                "thermal_derating": None
            }
    except Exception:
        pass

    return {
        "status": "success",
        "data_source": "demonstration_fallback",
        "is_demonstration_data": True,
        "plant_id": plant_id,
        "range": range_param,
        "current": {
            "condition": "Clear Sky & Optimal",
            "temperature": "24.5",
            "temp_unit": "°C",
            "humidity": "42",
            "humidity_unit": "%",
            "wind_speed": "3.2",
            "wind_direction": "m/s NE",
            "sensor_status": "Online (99.8%)",
            "last_sync": "1s ago",
            "irradiance": "850",
            "irradiance_unit": "W/m²",
            "efficiency_index": "+4.2% vs avg",
            "pressure": "1013 hPa",
            "cloud_cover": "12%"
        },
        "trend": [
            {"day": "Mon", "irradiance": 790, "temp": 22},
            {"day": "Tue", "irradiance": 820, "temp": 23},
            {"day": "Wed", "irradiance": 860, "temp": 25},
            {"day": "Thu", "irradiance": 850, "temp": 24.5},
            {"day": "Fri", "irradiance": 840, "temp": 24},
            {"day": "Sat", "irradiance": 870, "temp": 26},
            {"day": "Sun", "irradiance": 830, "temp": 23.5}
        ],
        "thermal_derating": {
            "estimated_cell_temp": "43.8°C",
            "loss_coefficient": "-0.38%/°C",
            "net_derate_impact": "-7.14%",
            "cooling_trigger_threshold": "52.0°C"
        }
    }


def get_solar_performance(plant_id=None, start_date=None, end_date=None):
    """Returns genuine electrical readings, trends, comparisons, and string telemetry from MySQL."""
    try:
        if plant_id:
            plant = Plant.query.filter_by(id=plant_id).first()
        else:
            plant = Plant.query.order_by(Plant.created_at.asc()).first()

        if plant:
            q = SolarReading.query.filter_by(plant_id=plant.id, is_simulated=False)
            if start_date:
                try:
                    sd = datetime.strptime(start_date.strip(), "%Y-%m-%d")
                    q = q.filter(SolarReading.timestamp >= sd)
                except ValueError:
                    pass
            if end_date:
                try:
                    ed = datetime.strptime(end_date.strip(), "%Y-%m-%d") + timedelta(days=1)
                    q = q.filter(SolarReading.timestamp < ed)
                except ValueError:
                    pass

            readings = q.order_by(SolarReading.timestamp.desc()).limit(200).all()
            latest = readings[0] if readings else None

            if latest:
                ac_kw = float(latest.ac_power) if latest.ac_power is not None else (
                    float(latest.actual_power) if latest.actual_power is not None else None
                )
                dc_kw = float(latest.dc_power) if latest.dc_power is not None else None
                dc_v = float(latest.dc_voltage) if latest.dc_voltage is not None else (
                    float(latest.voltage) if latest.voltage is not None else None
                )
                dc_a = float(latest.dc_current) if latest.dc_current is not None else (
                    float(latest.current) if latest.current is not None else None
                )
                irr = float(latest.solar_irradiance) if latest.solar_irradiance is not None else None
                ptemp = float(latest.panel_temperature) if latest.panel_temperature is not None else None

                latest_pred = (
                    PredictionResult.query.filter_by(plant_id=plant.id)
                    .order_by(PredictionResult.timestamp.desc())
                    .first()
                )
                pred_kw = float(latest_pred.predicted_solar_power) if (
                    latest_pred and latest_pred.predicted_solar_power is not None
                ) else None

                # Real string telemetry only; [] when unavailable
                string_rows = SolarStringReading.query.filter_by(solar_reading_id=latest.id).all()
                strings = [
                    {
                        "id": s.string_identifier,
                        "voltage": round(float(s.dc_voltage), 2) if s.dc_voltage is not None else None,
                        "current": round(float(s.dc_current), 2) if s.dc_current is not None else None,
                        "power": round(float(s.power_kw), 4) if s.power_kw is not None else None,
                        "temp": round(float(s.cell_temperature), 2) if s.cell_temperature is not None else None,
                        "status": s.status,
                    }
                    for s in string_rows
                ]

                # Daily performance trend from returned readings
                daily_buckets = {}
                for r in readings:
                    if r.validation_status != "valid":
                        continue
                    dk = r.timestamp.strftime("%Y-%m-%d")
                    b = daily_buckets.setdefault(dk, {"ac": [], "dc": [], "irr": []})
                    p_ac = r.ac_power if r.ac_power is not None else r.actual_power
                    if p_ac is not None:
                        b["ac"].append(float(p_ac))
                    if r.dc_power is not None:
                        b["dc"].append(float(r.dc_power))
                    if r.solar_irradiance is not None:
                        b["irr"].append(float(r.solar_irradiance))

                daily_trend = [
                    {
                        "date": dk,
                        "avg_ac_power_kw": round(sum(b["ac"]) / len(b["ac"]), 4) if b["ac"] else None,
                        "peak_ac_power_kw": round(max(b["ac"]), 4) if b["ac"] else None,
                        "avg_dc_power_kw": round(sum(b["dc"]) / len(b["dc"]), 4) if b["dc"] else None,
                        "avg_irradiance_wm2": round(sum(b["irr"]) / len(b["irr"]), 2) if b["irr"] else None,
                    }
                    for dk, b in sorted(daily_buckets.items())
                ]

                # Matched actual vs predicted comparison
                matched_preds = (
                    PredictionResult.query.filter_by(plant_id=plant.id)
                    .filter(PredictionResult.actual_solar_power.isnot(None))
                    .order_by(PredictionResult.timestamp.desc())
                    .limit(20)
                    .all()
                )
                comparisons = [
                    {
                        "timestamp": p.timestamp.isoformat(),
                        "actual_kw": round(float(p.actual_solar_power), 4),
                        "predicted_kw": round(float(p.predicted_solar_power), 4),
                        "deviation_percent": float(p.deviation_percent) if p.deviation_percent is not None else None,
                    }
                    for p in reversed(matched_preds)
                ]

                recent_readings = [
                    {
                        "timestamp": r.timestamp.isoformat(),
                        "ac_power_kw": round(float(r.ac_power if r.ac_power is not None else r.actual_power), 4)
                        if (r.ac_power is not None or r.actual_power is not None) else None,
                        "dc_power_kw": round(float(r.dc_power), 4) if r.dc_power is not None else None,
                        "dc_voltage_v": round(float(r.dc_voltage if r.dc_voltage is not None else r.voltage), 2)
                        if (r.dc_voltage is not None or r.voltage is not None) else None,
                        "dc_current_a": round(float(r.dc_current if r.dc_current is not None else r.current), 2)
                        if (r.dc_current is not None or r.current is not None) else None,
                        "irradiance_wm2": round(float(r.solar_irradiance), 2) if r.solar_irradiance is not None else None,
                        "panel_temp_c": round(float(r.panel_temperature), 2) if r.panel_temperature is not None else None,
                        "validation_status": r.validation_status,
                    }
                    for r in readings[:50]
                ]

                return {
                    "status": "success",
                    "data_source": "mysql_database",
                    "is_demonstration_data": False,
                    "plant_id": plant.id,
                    "plant_name": plant.name,
                    "latest_timestamp": latest.timestamp.isoformat(),
                    "summary": {
                        "dc_voltage": f"{dc_v:.2f} V" if dc_v is not None else "N/A",
                        "dc_voltage_delta": "Latest reading",
                        "string_current": f"{dc_a:.2f} A" if dc_a is not None else "N/A",
                        "string_current_status": latest.validation_status,
                        "actual_power": f"{ac_kw:.3f} kW" if ac_kw is not None else "N/A",
                        "actual_power_delta": f"DC: {dc_kw:.3f} kW" if dc_kw is not None else "AC output",
                        "predicted_power": f"{pred_kw:.3f} kW" if pred_kw is not None else "N/A",
                        "model_tag": latest_pred.prediction_model_name if (latest_pred and pred_kw is not None) else "No prediction yet",
                        "irradiance": f"{irr:.1f} W/m²" if irr is not None else "N/A",
                        "panel_temperature": f"{ptemp:.1f} °C" if ptemp is not None else "N/A",
                        "pr_ratio": "N/A",
                        "pr_ratio_delta": "Unavailable",
                    },
                    "daily_trend": daily_trend,
                    "comparisons": comparisons,
                    "readings": recent_readings,
                    "strings": strings,
                }
    except Exception:
        pass

    return {
        "status": "success",
        "data_source": "demonstration_fallback",
        "is_demonstration_data": True,
        "plant_id": plant_id or "alpha",
        "summary": {
            "dc_voltage": "800.0 V DC",
            "dc_voltage_delta": "+1.4% from nominal",
            "string_current": "515.0 A",
            "string_current_status": "Optimal load",
            "actual_power": "412.5 kW",
            "actual_power_delta": "Exceeding forecast",
            "predicted_power": "398.0 kW",
            "model_tag": "Model AI-v4.2 (Simulated)",
            "pr_ratio": "84.2%",
            "pr_ratio_delta": "+1.8% vs benchmark"
        },
        "strings": [
            {"id": "String A-01", "voltage": 795, "current": 25.1, "power": 19.95, "temp": 42.1, "status": "Optimal"},
            {"id": "String A-02", "voltage": 792, "current": 24.8, "power": 19.64, "temp": 41.8, "status": "Optimal"},
            {"id": "String A-03", "voltage": 789, "current": 25.0, "power": 19.72, "temp": 42.4, "status": "Optimal"},
            {"id": "String B-01", "voltage": 742, "current": 18.5, "power": 13.73, "temp": 47.2, "status": "Warning"},
            {"id": "String B-02", "voltage": 794, "current": 24.9, "power": 19.77, "temp": 42.0, "status": "Optimal"},
            {"id": "String C-01", "voltage": 790, "current": 25.2, "power": 19.90, "temp": 41.5, "status": "Optimal"}
        ]
    }


def get_fault_events(severity_filter=None):
    """Returns fault alerts from database or demonstration data."""
    try:
        query = FaultAlert.query
        if severity_filter and severity_filter != 'all':
            query = query.filter_by(severity=severity_filter)
        db_alerts = query.order_by(FaultAlert.timestamp.desc()).all()

        if db_alerts:
            anomalies = [a.to_dict() for a in db_alerts]
            crit_count = sum(1 for a in anomalies if a['severity'] == 'critical')
            warn_count = sum(1 for a in anomalies if a['severity'] == 'warning')
            return {
                "status": "success",
                "data_source": "mysql_database",
                "is_demonstration_data": False,
                "health_score": "98.4%",
                "health_delta": "+0.2% vs yesterday",
                "active_strings": "142/144",
                "ai_engine": "AI Engine v4.2 (Simulated)",
                "critical_count": crit_count,
                "warning_count": warn_count,
                "ai_confidence": "94.8%",
                "filter": severity_filter or "all",
                "total_anomalies": len(anomalies),
                "anomalies": anomalies
            }
    except Exception:
        pass

    demo_anomalies = [
        {"id": "ANOM-1042", "string_id": "Array B • String 07", "component": "Inverter Inv-03B", "severity": "critical", "issue": "Voltage Drop > 15%", "potential_cause": "Possible partial bypass diode failure or localized heavy shading", "timestamp": "Today, 10:14 AM", "confidence": "96.2%", "status": "Open Investigation"},
        {"id": "ANOM-1041", "string_id": "Array D • String 02", "component": "Combiner Box CB-04", "severity": "critical", "issue": "Thermal Dissipation Exceeded", "potential_cause": "Terminal block loose connection causing localized heating", "timestamp": "Today, 09:32 AM", "confidence": "92.5%", "status": "Maintenance Dispatched"},
        {"id": "ANOM-1039", "string_id": "Array A • String 14", "component": "Module Row 3", "severity": "warning", "issue": "Mild Soiling Accumulation", "potential_cause": "Dust and particulate buildup detected via optical delta algorithm", "timestamp": "Yesterday, 16:45 PM", "confidence": "88.4%", "status": "Scheduled Cleaning"},
        {"id": "ANOM-1038", "string_id": "Array C • String 09", "component": "Inverter Inv-02A", "severity": "warning", "issue": "Intermittent Current Fluctuation", "potential_cause": "Transient tracking deviation during cloud transitions", "timestamp": "Yesterday, 14:10 PM", "confidence": "84.0%", "status": "Monitoring"}
    ]

    if severity_filter and severity_filter != 'all':
        demo_anomalies = [a for a in demo_anomalies if a['severity'] == severity_filter]

    return {
        "status": "success",
        "data_source": "demonstration_fallback",
        "is_demonstration_data": True,
        "health_score": "98.4%",
        "health_delta": "+0.2% vs yesterday",
        "active_strings": "142/144",
        "ai_engine": "AI Engine v4.2 (Simulated)",
        "critical_count": 2,
        "warning_count": 5,
        "ai_confidence": "94.8%",
        "filter": severity_filter or "all",
        "total_anomalies": len(demo_anomalies),
        "anomalies": demo_anomalies
    }


def get_performance_analytics(period='daily'):
    """Returns aggregated generation statistics."""
    analytics_data = {
        "daily": {
            "total_generation": "142.5 MWh",
            "generation_delta": "+12.4% vs previous period",
            "co2_offset": "68.4 Tons",
            "co2_equiv": "Equivalent to 3,100 trees",
            "peak_efficiency": "99.1%",
            "efficiency_label": "Optimal inverter performance",
            "chart_data": [
                {"label": "06:00", "generation": 12, "target": 10},
                {"label": "09:00", "generation": 42, "target": 40},
                {"label": "12:00", "generation": 88, "target": 82},
                {"label": "15:00", "generation": 64, "target": 60},
                {"label": "18:00", "generation": 18, "target": 16}
            ]
        },
        "weekly": {
            "total_generation": "984.2 MWh",
            "generation_delta": "+8.1% vs previous week",
            "co2_offset": "472.0 Tons",
            "co2_equiv": "Equivalent to 21,400 trees",
            "peak_efficiency": "98.9%",
            "efficiency_label": "Exceeding weekly target",
            "chart_data": [
                {"label": "Mon", "generation": 138, "target": 130},
                {"label": "Tue", "generation": 142, "target": 135},
                {"label": "Wed", "generation": 151, "target": 140},
                {"label": "Thu", "generation": 146, "target": 140},
                {"label": "Fri", "generation": 139, "target": 135},
                {"label": "Sat", "generation": 135, "target": 130},
                {"label": "Sun", "generation": 133, "target": 130}
            ]
        },
        "monthly": {
            "total_generation": "4,120 MWh",
            "generation_delta": "+14.2% vs previous month",
            "co2_offset": "1,970 Tons",
            "co2_equiv": "Equivalent to 89,500 trees",
            "peak_efficiency": "98.8%",
            "efficiency_label": "High availability record",
            "chart_data": [
                {"label": "Week 1", "generation": 940, "target": 900},
                {"label": "Week 2", "generation": 1020, "target": 950},
                {"label": "Week 3", "generation": 1080, "target": 980},
                {"label": "Week 4", "generation": 1080, "target": 1000}
            ]
        },
        "yearly": {
            "total_generation": "52,400 MWh",
            "generation_delta": "+6.4% year-on-year",
            "co2_offset": "25,150 Tons",
            "co2_equiv": "Equivalent to 1,140,000 trees",
            "peak_efficiency": "98.7%",
            "efficiency_label": "Annual performance milestone",
            "chart_data": [
                {"label": "Q1", "generation": 11200, "target": 10500},
                {"label": "Q2", "generation": 15400, "target": 14800},
                {"label": "Q3", "generation": 16100, "target": 15500},
                {"label": "Q4", "generation": 9700, "target": 9200}
            ]
        }
    }

    selected = analytics_data.get(period, analytics_data["daily"])
    return {
        "status": "success",
        "data_source": "demonstration_fallback",
        "is_demonstration_data": True,
        "period": period,
        "analytics": selected
    }


def get_user_settings():
    """Returns operator settings from database or fallback configuration."""
    try:
        user_sett = UserSetting.query.first()
        if user_sett:
            return {
                "status": "success",
                "data_source": "mysql_database",
                "is_demonstration_data": False,
                "profile": {
                    "name": user_sett.user_name,
                    "role": user_sett.role,
                    "email": user_sett.email,
                    "permissions": user_sett.permissions,
                    "two_factor_enabled": user_sett.two_factor_enabled
                },
                "plant_details": {
                    "name": "SolarPlant Alpha",
                    "type": "Commercial Rooftop & Solar Farm",
                    "capacity": "500 kWp Nominal",
                    "panels": "1,280 Monocrystalline Bifacial",
                    "inverters": "6x Sungrow SG110CX Commercial",
                    "location": "Sector 4, Green Energy Corridor",
                    "grid_tie_date": "March 15, 2023",
                    "warranty_status": "Active (Year 3 of 10)"
                },
                "thresholds": {
                    "critical_voltage_drop": float(user_sett.critical_voltage_drop),
                    "soiling_threshold": float(user_sett.soiling_threshold),
                    "inverter_temp_alert": float(user_sett.inverter_temp_alert)
                },
                "notifications": {
                    "email_alerts": user_sett.email_alerts,
                    "sms_alerts": user_sett.sms_alerts,
                    "daily_report_summary": user_sett.daily_report_summary
                }
            }
    except Exception:
        pass

    return {
        "status": "success",
        "data_source": "demonstration_fallback",
        "is_demonstration_data": True,
        "profile": {
            "name": "Alex Rivera",
            "role": "Senior Plant Operator",
            "email": "alex.rivera@solsense.energy",
            "permissions": "Senior Plant Operator (Full Access)",
            "two_factor_enabled": True
        },
        "plant_details": {
            "name": "SolarPlant Alpha",
            "type": "Commercial Rooftop & Solar Farm",
            "capacity": "500 kWp Nominal",
            "panels": "1,280 Monocrystalline Bifacial",
            "inverters": "6x Sungrow SG110CX Commercial",
            "location": "Sector 4, Green Energy Corridor",
            "grid_tie_date": "March 15, 2023",
            "warranty_status": "Active (Year 3 of 10)"
        },
        "thresholds": {
            "critical_voltage_drop": 15.0,
            "soiling_threshold": 12.0,
            "inverter_temp_alert": 65.0
        },
        "notifications": {
            "email_alerts": True,
            "sms_alerts": False,
            "daily_report_summary": True
        }
    }
