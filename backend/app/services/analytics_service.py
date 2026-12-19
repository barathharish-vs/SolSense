"""MySQL-backed Analytics & Reports service for SolSense (Phase G)."""
import csv
import io
import math
from datetime import datetime, timedelta
from app.models import FaultAlert, Plant, PredictionResult, SolarReading

VALID_PERIODS = ("daily", "weekly", "monthly", "yearly", "custom")


class AnalyticsServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _parse_date(val, field_name):
    if not val:
        return None
    try:
        return datetime.strptime(val.strip(), "%Y-%m-%d")
    except ValueError as exc:
        raise AnalyticsServiceError(
            f"Invalid {field_name} '{val}'. Use YYYY-MM-DD format.", 400
        ) from exc


def _bucket_key(dt, period):
    if period == "weekly":
        iso = dt.isocalendar()
        return f"{iso[0]}-W{iso[1]:02d}"
    if period == "monthly":
        return dt.strftime("%Y-%m")
    if period == "yearly":
        return dt.strftime("%Y")
    return dt.strftime("%Y-%m-%d")


def get_analytics_report(plant_id=None, period="daily", start_date=None, end_date=None):
    """Build complete analytics report from real MySQL records."""
    period = (period or "daily").lower()
    if period not in VALID_PERIODS:
        raise AnalyticsServiceError(
            f"Invalid period '{period}'. Allowed: {', '.join(VALID_PERIODS)}.", 400
        )

    start_dt = _parse_date(start_date, "start_date")
    end_dt_raw = _parse_date(end_date, "end_date")
    end_dt = end_dt_raw + timedelta(days=1) if end_dt_raw else None

    if start_dt and end_dt and start_dt >= end_dt:
        raise AnalyticsServiceError("start_date must be on or before end_date.", 400)

    if plant_id:
        plant = Plant.query.filter_by(id=plant_id).first()
        if not plant:
            raise AnalyticsServiceError(f"Plant '{plant_id}' not found.", 404)
    else:
        plant = Plant.query.order_by(Plant.created_at.asc()).first()

    if not plant:
        return {
            "status": "success",
            "data_source": "mysql_database",
            "is_demonstration_data": False,
            "plant": None,
            "period": period,
            "filters": {"start_date": start_date, "end_date": end_date},
            "generation": {
                "reading_count": 0,
                "total_energy_kwh": None,
                "avg_power_kw": None,
                "peak_power_kw": None,
                "trend": [],
            },
            "prediction_performance": {
                "evaluated_count": 0,
                "mae_kw": None,
                "rmse_kw": None,
                "mape_pct": None,
                "accuracy_pct": None,
                "comparison_trend": [],
            },
            "fault_analytics": {
                "total_alerts": 0,
                "critical_count": 0,
                "warning_count": 0,
                "info_count": 0,
                "active_count": 0,
                "resolved_count": 0,
                "trend": [],
            },
        }

    # --- A. Solar Generation Analytics (real, non-simulated, valid only) ---
    sr_q = SolarReading.query.filter_by(
        plant_id=plant.id,
        is_simulated=False,
        validation_status="valid",
    )
    if start_dt:
        sr_q = sr_q.filter(SolarReading.timestamp >= start_dt)
    if end_dt:
        sr_q = sr_q.filter(SolarReading.timestamp < end_dt)
    solar_rows = sr_q.order_by(SolarReading.timestamp.asc()).all()

    energy_values = [float(r.energy_generated) for r in solar_rows if r.energy_generated is not None]
    power_values = [
        float(r.ac_power if r.ac_power is not None else r.actual_power)
        for r in solar_rows
        if (r.ac_power is not None or r.actual_power is not None)
    ]

    gen_buckets = {}
    for r in solar_rows:
        p_val = r.ac_power if r.ac_power is not None else r.actual_power
        if p_val is None and r.energy_generated is None:
            continue
        bk = _bucket_key(r.timestamp, period)
        b = gen_buckets.setdefault(bk, {"powers": [], "energies": []})
        if p_val is not None:
            b["powers"].append(float(p_val))
        if r.energy_generated is not None:
            b["energies"].append(float(r.energy_generated))

    gen_trend = [
        {
            "label": bk,
            "avg_power_kw": round(sum(b["powers"]) / len(b["powers"]), 4) if b["powers"] else None,
            "peak_power_kw": round(max(b["powers"]), 4) if b["powers"] else None,
            "energy_kwh": round(sum(b["energies"]), 3) if b["energies"] else None,
            "reading_count": len(b["powers"]),
        }
        for bk, b in sorted(gen_buckets.items())
    ]

    # --- B & C. Actual vs Predicted & Prediction Performance ---
    pr_q = PredictionResult.query.filter_by(plant_id=plant.id).filter(
        PredictionResult.actual_solar_power.isnot(None)
    )
    if start_dt:
        pr_q = pr_q.filter(PredictionResult.timestamp >= start_dt)
    if end_dt:
        pr_q = pr_q.filter(PredictionResult.timestamp < end_dt)
    pred_rows = pr_q.order_by(PredictionResult.timestamp.asc()).all()

    sim_timestamps = {
        r.timestamp
        for r in SolarReading.query.filter_by(plant_id=plant.id, is_simulated=True).all()
    }
    eligible_preds = [p for p in pred_rows if p.timestamp not in sim_timestamps]

    errors = []
    sq_errors = []
    abs_pct_errors = []
    comparison_trend = []

    for p in eligible_preds:
        actual = float(p.actual_solar_power)
        predicted = float(p.predicted_solar_power)
        err = abs(actual - predicted)
        errors.append(err)
        sq_errors.append((actual - predicted) ** 2)
        if actual != 0:
            abs_pct_errors.append(err / abs(actual) * 100.0)
        comparison_trend.append({
            "timestamp": p.timestamp.isoformat(),
            "label": p.timestamp.strftime("%Y-%m-%d %H:%M"),
            "actual_kw": round(actual, 4),
            "predicted_kw": round(predicted, 4),
            "deviation_percent": float(p.deviation_percent) if p.deviation_percent is not None else None,
        })

    mae_kw = round(sum(errors) / len(errors), 5) if errors else None
    rmse_kw = round(math.sqrt(sum(sq_errors) / len(sq_errors)), 5) if sq_errors else None
    mape_pct = round(sum(abs_pct_errors) / len(abs_pct_errors), 2) if abs_pct_errors else None
    accuracy_pct = round(max(0.0, 100.0 - mape_pct), 2) if mape_pct is not None else None

    # --- D. Fault Analytics ---
    fa_q = FaultAlert.query.filter_by(plant_id=plant.id)
    if start_dt:
        fa_q = fa_q.filter(FaultAlert.timestamp >= start_dt)
    if end_dt:
        fa_q = fa_q.filter(FaultAlert.timestamp < end_dt)
    fault_rows = fa_q.order_by(FaultAlert.timestamp.asc()).all()

    fault_buckets = {}
    for f in fault_rows:
        bk = _bucket_key(f.timestamp, period)
        b = fault_buckets.setdefault(bk, {"critical": 0, "warning": 0, "info": 0, "total": 0})
        if f.severity in b:
            b[f.severity] += 1
        b["total"] += 1

    fault_trend = [{"label": bk, **counts} for bk, counts in sorted(fault_buckets.items())]

    return {
        "status": "success",
        "data_source": "mysql_database",
        "is_demonstration_data": False,
        "plant": plant.to_dict(),
        "period": period,
        "filters": {"start_date": start_date, "end_date": end_date},
        "generation": {
            "reading_count": len(solar_rows),
            "total_energy_kwh": round(sum(energy_values), 3) if energy_values else None,
            "avg_power_kw": round(sum(power_values) / len(power_values), 4) if power_values else None,
            "peak_power_kw": round(max(power_values), 4) if power_values else None,
            "trend": gen_trend,
        },
        "prediction_performance": {
            "evaluated_count": len(eligible_preds),
            "mae_kw": mae_kw,
            "rmse_kw": rmse_kw,
            "mape_pct": mape_pct,
            "accuracy_pct": accuracy_pct,
            "comparison_trend": comparison_trend,
        },
        "fault_analytics": {
            "total_alerts": len(fault_rows),
            "critical_count": sum(1 for f in fault_rows if f.severity == "critical"),
            "warning_count": sum(1 for f in fault_rows if f.severity == "warning"),
            "info_count": sum(1 for f in fault_rows if f.severity == "info"),
            "active_count": sum(1 for f in fault_rows if f.status in ("Open Investigation", "Acknowledged")),
            "resolved_count": sum(1 for f in fault_rows if f.status == "Resolved"),
            "trend": fault_trend,
        },
    }


def generate_analytics_csv(report):
    """Serialize an analytics report dictionary into CSV text."""
    buf = io.StringIO()
    writer = csv.writer(buf)

    plant = report.get("plant") or {}
    gen = report["generation"]
    pred = report["prediction_performance"]
    fault = report["fault_analytics"]

    writer.writerow(["SolSense Analytics Report"])
    writer.writerow(["Plant ID", plant.get("id", "N/A")])
    writer.writerow(["Plant Name", plant.get("name", "N/A")])
    writer.writerow(["Period", report["period"]])
    writer.writerow(["Data Source", report["data_source"]])
    writer.writerow([])

    writer.writerow(["Summary Metric", "Value"])
    writer.writerow(["Solar Readings Count", gen["reading_count"]])
    writer.writerow(["Total Energy (kWh)", gen["total_energy_kwh"] if gen["total_energy_kwh"] is not None else "N/A"])
    writer.writerow(["Average AC Power (kW)", gen["avg_power_kw"] if gen["avg_power_kw"] is not None else "N/A"])
    writer.writerow(["Peak AC Power (kW)", gen["peak_power_kw"] if gen["peak_power_kw"] is not None else "N/A"])
    writer.writerow(["Predictions Evaluated", pred["evaluated_count"]])
    writer.writerow(["MAE (kW)", pred["mae_kw"] if pred["mae_kw"] is not None else "N/A"])
    writer.writerow(["RMSE (kW)", pred["rmse_kw"] if pred["rmse_kw"] is not None else "N/A"])
    writer.writerow(["MAPE (%)", pred["mape_pct"] if pred["mape_pct"] is not None else "N/A"])
    writer.writerow(["Accuracy (%)", pred["accuracy_pct"] if pred["accuracy_pct"] is not None else "N/A"])
    writer.writerow(["Total Fault Alerts", fault["total_alerts"]])
    writer.writerow(["Critical Alerts", fault["critical_count"]])
    writer.writerow(["Warning Alerts", fault["warning_count"]])
    writer.writerow(["Active Alerts", fault["active_count"]])
    writer.writerow(["Resolved Alerts", fault["resolved_count"]])
    writer.writerow([])

    writer.writerow(["Generation Trend"])
    writer.writerow(["Label", "Avg Power (kW)", "Peak Power (kW)", "Energy (kWh)", "Reading Count"])
    for row in gen["trend"]:
        writer.writerow([
            row["label"],
            row["avg_power_kw"] if row["avg_power_kw"] is not None else "N/A",
            row["peak_power_kw"] if row["peak_power_kw"] is not None else "N/A",
            row["energy_kwh"] if row["energy_kwh"] is not None else "N/A",
            row["reading_count"],
        ])

    return buf.getvalue()
