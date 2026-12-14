import os
import json
import time
import hmac
import hashlib
import pytest
import requests

os.environ["WEBHOOK_SECRET"] = "test-webhook-secret"
os.environ["ADMIN_TOKEN"] = "test-admin-token"
os.environ["INTERNAL_API_SECRET"] = "test-internal-secret"

import app
import database


class _DummyResponse:
    status_code = 200
    text = '{"status": "updated"}'

    def json(self):
        return {"status": "updated"}


@pytest.fixture(autouse=True)
def setup_test_db(tmp_path, monkeypatch):
    test_db_path = str(tmp_path / "test_inbox.db")
    monkeypatch.setattr(database, "DB_FILE", test_db_path)
    database.init_db()


@pytest.fixture(autouse=True)
def mock_nostalgia_http(monkeypatch):
    monkeypatch.setattr(database, "INTERNAL_API_SECRET", "test-internal-secret")
    monkeypatch.setattr(database, "DOWNSTREAM_OUTAGE", False)
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: _DummyResponse())
    monkeypatch.setattr(database.requests, "post", lambda *args, **kwargs: _DummyResponse())


@pytest.fixture
def client():
    app.app.config["TESTING"] = True
    return app.app.test_client()


def signed_post(client, payload, ts=None, secret="test-webhook-secret", body_text=None):
    body = body_text if body_text is not None else json.dumps(payload)
    ts_text = str(int(time.time()) if ts is None else ts)

    combined_message = f"{ts_text}.".encode("utf-8") + body.encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), combined_message, hashlib.sha256).hexdigest()

    return client.post(
        "/event",
        data=body,
        headers={
            "X-Timestamp": ts_text,
            "X-Signature": signature,
            "Content-Type": "application/json",
        },
    )


def admin_headers(token="test-admin-token"):
    """Helper for admin endpoints."""
    return {"Authorization": f"Bearer {token}"}