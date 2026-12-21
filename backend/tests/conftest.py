"""Shared test-only Firebase auth helpers for isolated pytest suites.

Note: Never uses autouse=True so explicit unauthenticated and cross-user
security tests keep running against the real @require_firebase_auth decorator.
"""
import pytest

TEST_UID = "test-uid-default"
TEST_EMAIL = "tester@solsense.local"
TEST_NAME = "Test Operator"
TEST_TOKEN = "test-token-default"
TEST_AUTH_HEADERS = {"Authorization": f"Bearer {TEST_TOKEN}"}


def enable_test_firebase_auth(monkeypatch):
    """Mock Firebase Admin verification in-memory for a single test."""
    monkeypatch.setattr("app.auth.is_firebase_admin_configured", lambda: True)

    def _verify(token):
        if token == TEST_TOKEN:
            return {"uid": TEST_UID, "email": TEST_EMAIL, "name": TEST_NAME}
        raise ValueError("Invalid token")

    monkeypatch.setattr("app.auth._verify_bearer_token", _verify)


class AuthenticatedClient:
    """Thin wrapper around Flask test_client that adds TEST_AUTH_HEADERS by default."""

    def __init__(self, raw_client):
        self._client = raw_client

    def _with_auth(self, kwargs):
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("Authorization", f"Bearer {TEST_TOKEN}")
        kwargs["headers"] = headers
        return kwargs

    def get(self, *args, **kwargs):
        return self._client.get(*args, **self._with_auth(kwargs))

    def post(self, *args, **kwargs):
        return self._client.post(*args, **self._with_auth(kwargs))

    def put(self, *args, **kwargs):
        return self._client.put(*args, **self._with_auth(kwargs))

    def patch(self, *args, **kwargs):
        return self._client.patch(*args, **self._with_auth(kwargs))

    def delete(self, *args, **kwargs):
        return self._client.delete(*args, **self._with_auth(kwargs))

    def __getattr__(self, name):
        return getattr(self._client, name)


@pytest.fixture()
def test_uid():
    return TEST_UID


@pytest.fixture()
def auth_client(app, monkeypatch):
    enable_test_firebase_auth(monkeypatch)
    return AuthenticatedClient(app.test_client())
