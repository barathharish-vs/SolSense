from flask import Blueprint, g, jsonify, request
from app.auth import require_firebase_auth
from app.extensions import db
from app.models import UserSetting

settings_bp = Blueprint('settings', __name__)


def _default_plant_details():
    return {
        "name": "SolarPlant Alpha",
        "type": "Commercial Rooftop & Solar Farm",
        "capacity": "500 kWp Nominal",
        "panels": "1,280 Monocrystalline Bifacial",
        "inverters": "6x Sungrow SG110CX Commercial",
        "location": "Sector 4, Green Energy Corridor",
        "grid_tie_date": "March 15, 2023",
        "warranty_status": "Active (Year 3 of 10)",
    }


@settings_bp.route('/settings', methods=['GET'])
@require_firebase_auth
def settings():
    """
    GET /api/settings
    Returns settings strictly scoped to the verified Firebase UID.
    Never falls back to another user's record.
    """
    fb_user = g.firebase_user
    uid = fb_user["uid"]
    fb_email = (fb_user.get("email") or "").strip()
    fb_name = (fb_user.get("name") or "").strip()

    record = UserSetting.query.filter_by(firebase_uid=uid).first()
    if record:
        return jsonify({
            "status": "success",
            "data_source": "mysql_database",
            "is_demonstration_data": False,
            "profile": {
                "firebase_uid": uid,
                "name": record.user_name,
                "role": record.role,
                "email": fb_email or record.email,
                "permissions": record.permissions,
                "two_factor_enabled": record.two_factor_enabled,
            },
            "plant_details": _default_plant_details(),
            "thresholds": {
                "critical_voltage_drop": float(record.critical_voltage_drop),
                "soiling_threshold": float(record.soiling_threshold),
                "inverter_temp_alert": float(record.inverter_temp_alert),
            },
            "notifications": {
                "email_alerts": record.email_alerts,
                "sms_alerts": record.sms_alerts,
                "daily_report_summary": record.daily_report_summary,
            },
        }), 200

    # No settings row yet for this Firebase UID: return clean defaults scoped to this user
    return jsonify({
        "status": "success",
        "data_source": "default_user_settings",
        "is_demonstration_data": False,
        "profile": {
            "firebase_uid": uid,
            "name": fb_name or (fb_email.split("@")[0] if fb_email else "Operator"),
            "role": "Plant Operator",
            "email": fb_email,
            "permissions": "Standard Access",
            "two_factor_enabled": False,
        },
        "plant_details": _default_plant_details(),
        "thresholds": {
            "critical_voltage_drop": 15.0,
            "soiling_threshold": 12.0,
            "inverter_temp_alert": 65.0,
        },
        "notifications": {
            "email_alerts": True,
            "sms_alerts": False,
            "daily_report_summary": True,
        },
    }), 200


@settings_bp.route('/settings', methods=['PUT'])
@require_firebase_auth
def update_settings():
    """
    PUT /api/settings
    Persists settings strictly for the verified Firebase UID.
    Never trusts frontend-supplied firebase_uid or overwrites verified Firebase email.
    """
    fb_user = g.firebase_user
    uid = fb_user["uid"]
    fb_email = (fb_user.get("email") or "").strip()
    fb_name = (fb_user.get("name") or "").strip()

    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify({"status": "error", "message": "Invalid JSON payload."}), 400

    record = UserSetting.query.filter_by(firebase_uid=uid).first()
    if not record:
        email = fb_email or (payload.get("email") or "").strip()
        user_name = (payload.get("user_name") or fb_name or (email.split("@")[0] if email else "Operator")).strip()
        if not email:
            return jsonify({"status": "error", "message": "Verified email is required to create settings."}), 400
        record = UserSetting(
            firebase_uid=uid,
            user_name=user_name,
            email=email,
            role="Plant Operator",
            permissions="Standard Access",
        )
        db.session.add(record)

    if "user_name" in payload and str(payload["user_name"]).strip():
        record.user_name = str(payload["user_name"]).strip()
    if fb_email:
        record.email = fb_email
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
