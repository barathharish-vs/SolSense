"""Fault detection and alert management service for SolSense (Phase F)."""
from datetime import datetime, timezone
from app.extensions import db
from app.models import FaultAlert, Plant, PredictionResult, SolarReading, UserSetting

DEFAULT_WARNING_DEVIATION_PCT = 15.0
DEFAULT_CRITICAL_DEVIATION_PCT = 30.0
ALLOWED_ALERT_STATUSES = (
    "Open Investigation",
    "Acknowledged",
    "Resolved",
    "Dismissed",
)
VALID_SEVERITIES = ("all", "critical", "warning", "info")


class FaultServiceError(Exception):
    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_thresholds(warning_override=None, critical_override=None):
    warning_pct = DEFAULT_WARNING_DEVIATION_PCT
    critical_pct = DEFAULT_CRITICAL_DEVIATION_PCT

    setting = UserSetting.query.first()
    if setting and setting.critical_voltage_drop is not None:
        critical_pct = float(setting.critical_voltage_drop)
        warning_pct = max(5.0, round(critical_pct * 0.5, 2))

    if warning_override is not None:
        warning_pct = float(warning_override)
    if critical_override is not None:
        critical_pct = float(critical_override)

    if warning_pct <= 0 or critical_pct <= 0 or warning_pct >= critical_pct:
        raise FaultServiceError(
            "Invalid thresholds: require 0 < warning_threshold < critical_threshold",
            400,
        )
    return warning_pct, critical_pct


def evaluate_plant_faults(plant_id, warning_threshold=None, critical_threshold=None):
    """
    Evaluate PredictionResult deviations for a plant and create persistent
    FaultAlert records with duplicate prevention.
    Simulated SolarReading timestamps are skipped so demo/simulated data
    never generates real fault alerts.
    """
    plant = db.session.get(Plant, plant_id)
    if not plant:
        raise FaultServiceError(f"Plant '{plant_id}' not found", 404)

    warning_pct, critical_pct = _get_thresholds(warning_threshold, critical_threshold)

    preds = (
        PredictionResult.query.filter_by(plant_id=plant_id)
        .filter(PredictionResult.deviation_percent.isnot(None))
        .order_by(PredictionResult.timestamp.asc())
        .all()
    )

    created_alerts = []
    skipped_duplicates = 0
    skipped_simulated = 0

    for pr in preds:
        # Never generate real fault alerts from simulated solar readings
        sim_reading = SolarReading.query.filter_by(
            plant_id=plant_id,
            timestamp=pr.timestamp,
            is_simulated=True,
        ).first()
        if sim_reading:
            skipped_simulated += 1
            continue

        dev = float(pr.deviation_percent)
        if dev <= -critical_pct:
            severity = "critical"
            category = "Severe Underperformance"
        elif dev <= -warning_pct:
            severity = "warning"
            category = "Moderate Underperformance"
        else:
            continue

        alert_id = f"PRED-{pr.id}"
        if db.session.get(FaultAlert, alert_id):
            skipped_duplicates += 1
            continue

        actual_str = f"{float(pr.actual_solar_power):.3f} kW" if pr.actual_solar_power is not None else "N/A"
        pred_str = f"{float(pr.predicted_solar_power):.3f} kW"
        alert = FaultAlert(
            id=alert_id,
            plant_id=plant_id,
            timestamp=pr.timestamp,
            fault_category=category,
            severity=severity,
            description=(
                f"Actual AC output ({actual_str}) deviated by {dev:+.2f}% "
                f"from predicted output ({pred_str}) using {pr.prediction_model_name}."
            ),
            component="Plant Output",
            confidence_score=None,
            status="Open Investigation",
        )
        db.session.add(alert)
        created_alerts.append(alert)

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise FaultServiceError(f"Failed to persist fault alerts: {exc}", 500) from exc

    # Dispatch FCM push notifications only for genuinely new alerts to the plant owner's devices
    notifications_sent = 0
    notifications_skipped = 0
    if created_alerts and plant.owner_uid:
        try:
            from app.models import FcmDeviceToken, UserSetting
            from app.services.notification_service import send_fault_notification

            owner_tokens = [
                row.token for row in FcmDeviceToken.query.filter_by(firebase_uid=plant.owner_uid).all()
            ]
            owner_settings = UserSetting.query.filter_by(firebase_uid=plant.owner_uid).first()
            prefs = {
                "critical_alerts": True,
                "warning_alerts": True if owner_settings is None else bool(owner_settings.email_alerts),
            }
            for alert in created_alerts:
                if alert.severity not in ("warning", "critical"):
                    continue
                if not owner_tokens:
                    notifications_skipped += 1
                    continue
                for token in owner_tokens:
                    res = send_fault_notification(
                        alert_id=alert.id,
                        severity=alert.severity,
                        title=f"SolSense {alert.severity.title()} Fault: {alert.fault_category}",
                        body=alert.description,
                        device_token=token,
                        prefs=prefs,
                    )
                    if res.get("sent"):
                        notifications_sent += 1
                    else:
                        notifications_skipped += 1
        except Exception:
            notifications_skipped += len(created_alerts)

    return {
        "plant_id": plant_id,
        "evaluated_predictions": len(preds),
        "created_count": len(created_alerts),
        "skipped_duplicates": skipped_duplicates,
        "skipped_simulated": skipped_simulated,
        "notifications_sent": notifications_sent,
        "notifications_skipped": notifications_skipped,
        "thresholds": {
            "warning_deviation_pct": warning_pct,
            "critical_deviation_pct": critical_pct,
        },
        "alerts": [a.to_dict() for a in created_alerts],
    }


def list_fault_alerts(plant_id=None, severity_filter="all"):
    """Retrieve persistent FaultAlert records from MySQL with honest derived metrics."""
    if severity_filter not in VALID_SEVERITIES:
        raise FaultServiceError(
            f"Invalid filter '{severity_filter}'. Allowed values are: {', '.join(VALID_SEVERITIES)}.",
            400,
        )

    base_query = FaultAlert.query
    if plant_id:
        base_query = base_query.filter_by(plant_id=plant_id)

    all_alerts = base_query.order_by(FaultAlert.timestamp.desc()).all()
    crit_count = sum(1 for a in all_alerts if a.severity == "critical")
    warn_count = sum(1 for a in all_alerts if a.severity == "warning")
    info_count = sum(1 for a in all_alerts if a.severity == "info")

    if severity_filter != "all":
        filtered = [a for a in all_alerts if a.severity == severity_filter]
    else:
        filtered = all_alerts

    return {
        "status": "success",
        "data_source": "mysql_database",
        "is_demonstration_data": False,
        "plant_id": plant_id,
        "health_score": None,
        "health_delta": None,
        "active_strings": None,
        "ai_engine": "Rule-Based Deviation Evaluator",
        "critical_count": crit_count,
        "warning_count": warn_count,
        "info_count": info_count,
        "ai_confidence": None,
        "filter": severity_filter,
        "total_anomalies": len(filtered),
        "anomalies": [a.to_dict() for a in filtered],
    }


def update_alert_status(alert_id, new_status):
    """Update persistent status of a FaultAlert record (Acknowledge / Resolve / Dismiss)."""
    if new_status not in ALLOWED_ALERT_STATUSES:
        raise FaultServiceError(
            f"Invalid status '{new_status}'. Allowed: {', '.join(ALLOWED_ALERT_STATUSES)}",
            400,
        )
    alert = db.session.get(FaultAlert, alert_id)
    if not alert:
        raise FaultServiceError(f"Fault alert '{alert_id}' not found", 404)

    alert.status = new_status
    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        raise FaultServiceError(f"Failed to update alert status: {exc}", 500) from exc

    return alert.to_dict()
