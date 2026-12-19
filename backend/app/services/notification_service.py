"""
SolSense Notification Service (Phase I).
Provides Firebase Cloud Messaging (FCM) delivery with graceful degradation
when Firebase credentials or device tokens are not configured.
"""
import os

_SENT_ALERT_KEYS = set()


def is_firebase_configured():
    creds_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
    return bool(creds_path and os.path.isfile(creds_path))


def send_fault_notification(alert_id, severity, title, body, device_token=None, prefs=None):
    """
    Attempt to send an FCM notification for a genuine backend fault event.
    Never raises or blocks fault evaluation if Firebase is unavailable.
    """
    prefs = prefs or {}
    if severity == "critical" and not prefs.get("critical_alerts", True):
        return {"sent": False, "reason": "disabled_by_preference"}
    if severity == "warning" and not prefs.get("warning_alerts", True):
        return {"sent": False, "reason": "disabled_by_preference"}

    dedup_key = f"{alert_id}:{severity}:{device_token or 'none'}"
    if dedup_key in _SENT_ALERT_KEYS:
        return {"sent": False, "reason": "duplicate_skipped"}

    if not device_token:
        return {"sent": False, "reason": "missing_device_token"}

    if not is_firebase_configured():
        return {"sent": False, "reason": "firebase_not_configured"}

    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        if not firebase_admin._apps:
            cred = credentials.Certificate(os.getenv("FIREBASE_CREDENTIALS_PATH"))
            firebase_admin.initialize_app(cred)

        message = messaging.Message(
            notification=messaging.Notification(title=title, body=body),
            token=device_token,
            data={"alert_id": str(alert_id), "severity": str(severity)},
        )
        msg_id = messaging.send(message)
        _SENT_ALERT_KEYS.add(dedup_key)
        return {"sent": True, "message_id": msg_id}
    except Exception as exc:
        return {"sent": False, "reason": "delivery_error", "detail": str(exc)}
