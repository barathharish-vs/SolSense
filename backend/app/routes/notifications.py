"""Authenticated routes for FCM browser push notification device token registration."""
from flask import Blueprint, g, jsonify, request
from app.auth import require_firebase_auth
from app.extensions import db
from app.models import FcmDeviceToken
from app.services.notification_service import send_test_notification

notifications_bp = Blueprint('notifications', __name__)


@notifications_bp.route('/notifications/status', methods=['GET'])
@require_firebase_auth
def get_notification_status():
    """Return whether the verified Firebase UID has any registered FCM tokens."""
    uid = g.firebase_user['uid']
    count = FcmDeviceToken.query.filter_by(firebase_uid=uid).count()
    return jsonify({
        'status': 'success',
        'enabled': count > 0,
        'device_count': count,
    }), 200


@notifications_bp.route('/notifications/token', methods=['POST'])
@require_firebase_auth
def register_fcm_token():
    """Register or refresh an FCM device token for the verified Firebase UID."""
    uid = g.firebase_user['uid']
    payload = request.get_json(silent=True) or {}
    token = (payload.get('token') or '').strip()
    if not token or len(token) > 512:
        return jsonify({'status': 'error', 'message': 'A valid FCM token is required.'}), 400

    device_label = (payload.get('device_label') or 'Web Browser').strip()[:100]

    existing = FcmDeviceToken.query.filter_by(token=token).first()
    if existing:
        if existing.firebase_uid != uid:
            return jsonify({'status': 'error', 'message': 'Token belongs to another user.'}), 403
        existing.device_label = device_label
        db.session.commit()
        return jsonify({'status': 'success', 'device': existing.to_dict(), 'updated': True}), 200

    row = FcmDeviceToken(firebase_uid=uid, token=token, device_label=device_label)
    db.session.add(row)
    db.session.commit()
    return jsonify({'status': 'success', 'device': row.to_dict(), 'updated': False}), 201


@notifications_bp.route('/notifications/token', methods=['DELETE'])
@require_firebase_auth
def delete_fcm_token():
    """Remove an FCM device token owned by the verified Firebase UID."""
    uid = g.firebase_user['uid']
    payload = request.get_json(silent=True) or {}
    token = (payload.get('token') or '').strip()
    if not token:
        return jsonify({'status': 'error', 'message': 'FCM token is required.'}), 400

    existing = FcmDeviceToken.query.filter_by(token=token, firebase_uid=uid).first()
    if not existing:
        return jsonify({'status': 'error', 'message': 'Token not found.'}), 404

    db.session.delete(existing)
    db.session.commit()
    return jsonify({'status': 'success', 'message': 'Token removed.'}), 200


@notifications_bp.route('/notifications/test', methods=['POST'])
@require_firebase_auth
def send_test_push():
    """
    Send one test FCM push notification to the authenticated user's own devices.
    Never accepts firebase_uid or device tokens from the request body.
    """
    uid = g.firebase_user['uid']
    rows = FcmDeviceToken.query.filter_by(firebase_uid=uid).all()
    if not rows:
        return jsonify({
            'status': 'error',
            'reason': 'no_device_tokens',
            'message': 'No registered browser push tokens found for your account.',
        }), 400

    tokens = [r.token for r in rows]
    result = send_test_notification(tokens)
    sent_count = result.get('sent_count', 0)
    failed_count = result.get('failed_count', 0)
    if sent_count == 0:
        return jsonify({
            'status': 'error',
            'reason': result.get('reason', 'delivery_failed'),
            'sent_count': sent_count,
            'failed_count': failed_count,
            'total_devices': len(tokens),
            'message': 'Test notification delivery failed.',
        }), 502

    return jsonify({
        'status': 'success',
        'sent_count': sent_count,
        'failed_count': failed_count,
        'total_devices': len(tokens),
        'message': f'Test notification sent to {sent_count} of {len(tokens)} registered device(s).',
    }), 200
