"""Tests for authenticated FCM device token registration and ownership isolation."""
import pytest
from app import create_app
from app.extensions import db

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
def mock_auth(monkeypatch):
    monkeypatch.setattr("app.auth.is_firebase_admin_configured", lambda: True)

    def _verify(token):
        if token in FAKE_TOKENS:
            return FAKE_TOKENS[token]
        raise ValueError("Invalid token")

    monkeypatch.setattr("app.auth._verify_bearer_token", _verify)


def test_fcm_token_requires_auth(client):
    assert client.post("/api/notifications/token", json={"token": "abc"}).status_code == 401
    assert client.delete("/api/notifications/token", json={"token": "abc"}).status_code == 401


def test_fcm_token_registration_multi_device_and_isolation(client, mock_auth):
    alice = {"Authorization": "Bearer tok-alice"}
    bob = {"Authorization": "Bearer tok-bob"}

    # Alice registers two devices
    r1 = client.post("/api/notifications/token", headers=alice, json={"token": "fcm-a1", "device_label": "Laptop"})
    assert r1.status_code == 201
    assert r1.get_json()["device"]["firebase_uid"] == "uid-alice"

    r2 = client.post("/api/notifications/token", headers=alice, json={"token": "fcm-a2", "device_label": "Phone"})
    assert r2.status_code == 201

    # Alice refreshing same token updates it cleanly
    r3 = client.post("/api/notifications/token", headers=alice, json={"token": "fcm-a1", "device_label": "Work Laptop"})
    assert r3.status_code == 200
    assert r3.get_json()["updated"] is True

    # Bob CANNOT hijack or delete Alice's token
    assert client.post("/api/notifications/token", headers=bob, json={"token": "fcm-a1"}).status_code == 403
    assert client.delete("/api/notifications/token", headers=bob, json={"token": "fcm-a1"}).status_code == 404

    # Alice can delete her own token
    assert client.delete("/api/notifications/token", headers=alice, json={"token": "fcm-a1"}).status_code == 200


def test_send_test_notification_auth_isolation_and_delivery(client, mock_auth, monkeypatch):
    alice = {"Authorization": "Bearer tok-alice"}
    bob = {"Authorization": "Bearer tok-bob"}

    # Unauthenticated rejected
    assert client.post("/api/notifications/test").status_code == 401

    # Bob has no registered tokens -> 400
    no_tok = client.post("/api/notifications/test", headers=bob)
    assert no_tok.status_code == 400
    assert no_tok.get_json()["reason"] == "no_device_tokens"

    # Alice registers a device token
    assert client.post("/api/notifications/token", headers=alice, json={"token": "fcm-a-test"}).status_code == 201

    # Mock successful delivery and verify only Alice's token is passed
    called_tokens = []

    def _fake_send(tokens):
        called_tokens.extend(tokens)
        return {"sent_count": len(tokens), "failed_count": 0}

    monkeypatch.setattr("app.routes.notifications.send_test_notification", _fake_send)

    ok_res = client.post("/api/notifications/test", headers=alice)
    assert ok_res.status_code == 200
    assert ok_res.get_json()["sent_count"] == 1
    assert called_tokens == ["fcm-a-test"]
    assert "fcm-a-test" not in ok_res.get_data(as_text=True)

    # Delivery failure returns 502 cleanly
    monkeypatch.setattr(
        "app.routes.notifications.send_test_notification",
        lambda tokens: {"sent_count": 0, "failed_count": len(tokens), "reason": "delivery_error"},
    )
    fail_res = client.post("/api/notifications/test", headers=alice)
    assert fail_res.status_code == 502
