from conftest import signed_post
import app as app_module


def test_invalid_signature_returns_401(client):
    payload = {
        "event_id": "evt_bad_sig",
        "order_id": "ord_101",
        "status": "paid",
        "version": 2,
        "source": "payment",
        "timestamp": "2026-12-14T12:00:00Z",
    }
    res = signed_post(client, payload, secret="wrong-secret")
    assert res.status_code == 401


def test_stale_timestamp_returns_401(client):
    payload = {
        "event_id": "evt_old_ts",
        "order_id": "ord_102",
        "status": "paid",
        "version": 2,
        "source": "payment",
        "timestamp": "2026-12-14T12:00:00Z",
    }
    old_ts = 1000000
    res = signed_post(client, payload, ts=old_ts)
    assert res.status_code == 401


def test_invalid_status_returns_400(client):
    payload = {
        "event_id": "evt_bad_status",
        "order_id": "ord_103",
        "status": "flying_drone",
        "version": 2,
        "source": "payment",
        "timestamp": "2026-12-14T12:00:00Z",
    }
    res = signed_post(client, payload)
    assert res.status_code == 400


def test_oversized_payload_returns_413(client):
    huge_payload = {
        "event_id": "evt_huge",
        "order_id": "ord_104",
        "status": "paid",
        "version": 2,
        "source": "payment",
        "timestamp": "2026-12-14T12:00:00Z",
        "extra": "x" * 12000,
    }
    res = signed_post(client, huge_payload)
    assert res.status_code == 413

def test_missing_required_field_returns_400(client):
    incomplete_payload = {
        "event_id": "evt_missing_field",
        "order_id": "ord_105",
        "status": "paid",
        "version": 2,
        "source": "payment",
    }
    res = signed_post(client, incomplete_payload)
    assert res.status_code == 400