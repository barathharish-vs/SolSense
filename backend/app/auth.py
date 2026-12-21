"""
Firebase ID-Token Verification Middleware for Flask (Email/Password Auth).
Reads service-account path strictly from FIREBASE_CREDENTIALS_PATH env var.
Never hardcodes credentials.
"""
import os
from functools import wraps
from flask import g, jsonify, request


def is_firebase_admin_configured():
    creds_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
    return bool(creds_path and os.path.isfile(creds_path))


def _verify_bearer_token(id_token):
    import firebase_admin
    from firebase_admin import auth as fb_auth, credentials

    if not firebase_admin._apps:
        cred = credentials.Certificate(os.getenv("FIREBASE_CREDENTIALS_PATH"))
        firebase_admin.initialize_app(cred)

    return fb_auth.verify_id_token(id_token)


def require_firebase_auth(fn):
    """
    Decorator to protect Flask endpoints with a verified Firebase ID token.
    Sets `g.firebase_user` with decoded token claims (`uid`, `email`, etc.).
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify({"status": "error", "message": "Missing Authorization Bearer token."}), 401

        token = auth_header.split(" ", 1)[1].strip()
        if not token:
            return jsonify({"status": "error", "message": "Empty Authorization token."}), 401

        if not is_firebase_admin_configured():
            return jsonify({
                "status": "error",
                "message": "Firebase Admin is not configured on the backend (FIREBASE_CREDENTIALS_PATH missing).",
            }), 503

        try:
            decoded = _verify_bearer_token(token)
            g.firebase_user = decoded
        except Exception:
            return jsonify({"status": "error", "message": "Invalid or expired Firebase ID token."}), 401

        return fn(*args, **kwargs)

    return wrapper


def get_owned_plant(plant_id, uid):
    """
    Return the Plant matching (id=plant_id, owner_uid=uid), or None.
    Legacy plants (owner_uid IS NULL) are never accessible via user-scoped calls.
    """
    if not plant_id or not uid:
        return None
    from app.models import Plant
    return Plant.query.filter_by(id=plant_id, owner_uid=uid).first()
