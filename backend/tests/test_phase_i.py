"""Tests for Phase I: Settings persistence and FCM notification fallback."""
import pytest
from app import create_app
from app.extensions import db
from app.models import UserSetting
from app.services.notification_service import send_fault_notification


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


def test_settings_put_and_get_persistence(client, app):
    payload = {
        "user_name": "Aarav Sharma",
        "email": "aarav@solsense.local",
        "two_factor_enabled": False,
        "critical_voltage_drop": 18.5,
        "inverter_temp_alert": 70.0,
        "email_alerts": True,
        "sms_alerts": True,
        "daily_report_summary": False,
    }
    res = client.put("/api/settings", json=payload)
    assert res.status_code == 200
    body = res.get_json()
    assert body["data_source"] == "mysql_database"
    assert body["settings"]["user_name"] == "Aarav Sharma"
    assert body["settings"]["critical_voltage_drop"] == 18.5

    res_get = client.get("/api/settings")
    assert res_get.status_code == 200
    with app.app_context():
        saved = UserSetting.query.filter_by(email="aarav@solsense.local").first()
        assert saved is not None
        assert float(saved.inverter_temp_alert) == 70.0
        assert saved.sms_alerts is True


def test_settings_validation_rejects_invalid_threshold(client, app):
    with app.app_context():
        db.session.add(UserSetting(
            user_name="Test", email="test@solsense.local", role="Op", permissions="Read"
        ))
        db.session.commit()
    res = client.put("/api/settings", json={"critical_voltage_drop": 150})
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
