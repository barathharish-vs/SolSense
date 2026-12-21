"""Tests for Phase I & Firebase UID-based user isolation."""
import pytest
from app import create_app
from app.extensions import db
from app.models import UserSetting
from app.services.notification_service import send_fault_notification


FAKE_TOKENS = {
    "tok-alice": {"uid": "uid-alice", "email": "alice@solsense.local", "name": "Alice"},
    "tok-bob": {"uid": "uid-bob", "email": "bob@solsense.local", "name": "Bob"},
}


@pytest.fixture()
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def mock_firebase_auth(monkeypatch):
    monkeypatch.setattr("app.auth.is_firebase_admin_configured", lambda: True)

    def _fake_verify(token):
        if token in FAKE_TOKENS:
            return FAKE_TOKENS[token]
        raise ValueError("Invalid token")

    monkeypatch.setattr("app.auth._verify_bearer_token", _fake_verify)


def test_settings_requires_auth(client):
    assert client.get("/api/settings").status_code == 401
    assert client.put("/api/settings", json={"user_name": "Anon"}).status_code == 401


def test_settings_invalid_token_rejected(client, mock_firebase_auth):
    res = client.get("/api/settings", headers={"Authorization": "Bearer bad-token"})
    assert res.status_code == 401


def test_two_user_firebase_uid_isolation(client, app, mock_firebase_auth):
    alice_hdr = {"Authorization": "Bearer tok-alice"}
    bob_hdr = {"Authorization": "Bearer tok-bob"}

    # Alice saves her settings (attempting to spoof firebase_uid and email)
    res_put_a = client.put(
        "/api/settings",
        headers=alice_hdr,
        json={
            "firebase_uid": "uid-bob",
            "user_name": "Alice Updated",
            "email": "spoofed@evil.com",
            "critical_voltage_drop": 22.0,
            "inverter_temp_alert": 72.0,
            "sms_alerts": True,
        },
    )
    assert res_put_a.status_code == 200
    assert res_put_a.get_json()["settings"]["firebase_uid"] == "uid-alice"
    assert res_put_a.get_json()["settings"]["email"] == "alice@solsense.local"

    # Bob has NO row yet; must NOT fall back to Alice's record
    res_get_b = client.get("/api/settings", headers=bob_hdr)
    assert res_get_b.status_code == 200
    body_b = res_get_b.get_json()
    assert body_b["data_source"] == "default_user_settings"
    assert body_b["profile"]["firebase_uid"] == "uid-bob"
    assert body_b["profile"]["email"] == "bob@solsense.local"
    assert body_b["thresholds"]["critical_voltage_drop"] == 15.0

    # Bob saves his own settings
    res_put_b = client.put(
        "/api/settings",
        headers=bob_hdr,
        json={"user_name": "Bob Operator", "critical_voltage_drop": 10.0, "sms_alerts": False},
    )
    assert res_put_b.status_code == 200

    # Alice's settings remain completely unchanged
    res_get_a = client.get("/api/settings", headers=alice_hdr)
    assert res_get_a.status_code == 200
    body_a = res_get_a.get_json()
    assert body_a["profile"]["name"] == "Alice Updated"
    assert body_a["thresholds"]["critical_voltage_drop"] == 22.0
    assert body_a["notifications"]["sms_alerts"] is True

    with app.app_context():
        assert UserSetting.query.count() == 2


def test_settings_validation_rejects_invalid_threshold(client, mock_firebase_auth):
    res = client.put(
        "/api/settings",
        headers={"Authorization": "Bearer tok-alice"},
        json={"critical_voltage_drop": 150},
    )
    assert res.status_code == 400


def test_notification_graceful_without_firebase(monkeypatch):
    monkeypatch.delenv("FIREBASE_CREDENTIALS_PATH", raising=False)
    r1 = send_fault_notification("ALT-1", "critical", "Fault", "Drop", device_token=None)
    assert r1["sent"] is False
    assert r1["reason"] == "missing_device_token"

    r2 = send_fault_notification("ALT-1", "critical", "Fault", "Drop", device_token="tok-123")
    assert r2["sent"] is False
    assert r2["reason"] == "firebase_not_configured"

    r3 = send_fault_notification(
        "ALT-1", "warning", "Warn", "Temp", device_token="tok-123", prefs={"warning_alerts": False}
    )
    assert r3["sent"] is False
    assert r3["reason"] == "disabled_by_preference"
