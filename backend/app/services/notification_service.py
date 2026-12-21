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


def send_test_notification(device_tokens, title="SolSense Test Notification", body="Browser push notifications are working."):
    """
    Send a one-time test push notification to the provided device tokens.
    Does not use fault alert duplicate suppression or expose tokens in its return payload.
    """
    if not device_tokens:
        return {"sent_count": 0, "failed_count": 0, "reason": "missing_device_token"}

    if not is_firebase_configured():
        return {"sent_count": 0, "failed_count": len(device_tokens), "reason": "firebase_not_configured"}

    try:
        import firebase_admin
        from firebase_admin import credentials, messaging

        if not firebase_admin._apps:
            cred = credentials.Certificate(os.getenv("FIREBASE_CREDENTIALS_PATH"))
            firebase_admin.initialize_app(cred)
    except Exception:
        return {"sent_count": 0, "failed_count": len(device_tokens), "reason": "firebase_init_error"}

    sent_count = 0
    failed_count = 0
    message_ids = []
    errors = []
    for token in device_tokens:
        try:
            message = messaging.Message(
                notification=messaging.Notification(title=title, body=body),
                token=token,
                data={"type": "test_notification"},
            )
            msg_id = messaging.send(message)
            sent_count += 1
            if msg_id:
                message_ids.append(str(msg_id))
        except Exception as exc:
            failed_count += 1
            errors.append(type(exc).__name__)

    return {
        "sent_count": sent_count,
        "failed_count": failed_count,
        "message_ids": message_ids,
        "errors": errors,
    }
