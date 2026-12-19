from flask import Blueprint, jsonify, request
from app.extensions import db
from app.models import UserSetting
from app.services import get_user_settings

settings_bp = Blueprint('settings', __name__)


@settings_bp.route('/settings', methods=['GET'])
def settings():
    """
    GET /api/settings
    Returns user profile parameters, equipment specifications, telemetry thresholds,
    and notification options.
    """
    data = get_user_settings()
    return jsonify(data), 200


@settings_bp.route('/settings', methods=['PUT'])
def update_settings():
    """
    PUT /api/settings
    Persists user profile, alert thresholds, and notification preferences in MySQL.
    Never stores plaintext passwords.
    """
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "Invalid JSON payload."}), 400

    record = UserSetting.query.order_by(UserSetting.id.asc()).first()
    if not record:
        email = (payload.get("email") or "").strip()
        user_name = (payload.get("user_name") or "").strip()
        if not email or not user_name:
            return jsonify({
                "status": "error",
                "message": "user_name and email are required to create initial settings."
            }), 400
        record = UserSetting(
            user_name=user_name,
            email=email,
            role=payload.get("role") or "Plant Operator",
            permissions=payload.get("permissions") or "Standard Access",
        )
        db.session.add(record)

    if "user_name" in payload and str(payload["user_name"]).strip():
        record.user_name = str(payload["user_name"]).strip()
    if "email" in payload and str(payload["email"]).strip():
        record.email = str(payload["email"]).strip()
    if "two_factor_enabled" in payload:
        record.two_factor_enabled = bool(payload["two_factor_enabled"])
    if "critical_voltage_drop" in payload:
        val = float(payload["critical_voltage_drop"])
        if not (0 <= val <= 100):
            return jsonify({"status": "error", "message": "critical_voltage_drop must be 0–100."}), 400
        record.critical_voltage_drop = val
    if "inverter_temp_alert" in payload:
        val = float(payload["inverter_temp_alert"])
        if not (0 <= val <= 150):
            return jsonify({"status": "error", "message": "inverter_temp_alert must be 0–150."}), 400
        record.inverter_temp_alert = val
    if "email_alerts" in payload:
        record.email_alerts = bool(payload["email_alerts"])
    if "sms_alerts" in payload:
        record.sms_alerts = bool(payload["sms_alerts"])
    if "daily_report_summary" in payload:
        record.daily_report_summary = bool(payload["daily_report_summary"])

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"status": "error", "message": f"Database error: {exc}"}), 500

    return jsonify({
        "status": "success",
        "data_source": "mysql_database",
        "is_demonstration_data": False,
        "settings": record.to_dict(),
    }), 200
