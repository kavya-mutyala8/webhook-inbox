from conftest import signed_post

def test_version_ordering_sequence(client):
    """Versions arriving as 1, 3, 2 end up correctly managed (stale ignored)."""
    order_id = "ord_ver_100"
    
    r1 = signed_post(client, {
        "event_id": "evt_v1", "order_id": order_id, "status": "placed", "version": 1, "source": "payment", "timestamp": "2026-11-18T12:00:00Z"
    })
    assert r1.status_code == 201

    r3 = signed_post(client, {
        "event_id": "evt_v3", "order_id": order_id, "status": "out_for_delivery", "version": 3, "source": "rider", "timestamp": "2026-11-18T12:01:00Z"
    })
    assert r3.status_code == 201

    r2 = signed_post(client, {
        "event_id": "evt_v2", "order_id": order_id, "status": "paid", "version": 2, "source": "warehouse", "timestamp": "2026-11-18T11:59:00Z"
    })
    assert r2.status_code == 200
    assert r2.get_json().get("result") == "ignored_stale"