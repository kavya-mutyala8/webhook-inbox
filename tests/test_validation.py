from conftest import signed_post

def test_normal_event_is_accepted(client):
    payload = {
        "event_id": "evt_001",
        "order_id": "ord_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    response = signed_post(client, payload)
    assert response.status_code == 201

def test_missing_field_is_rejected(client):
    payload = {
        "event_id": "evt_002",
        "order_id": "ord_100",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    response = signed_post(client, payload)
    assert response.status_code == 400