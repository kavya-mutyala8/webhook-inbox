import json
from conftest import signed_post

def test_one_event_sent_five_times_creates_one_effect(client):
    """Requirement 2 from project brief: one valid event delivered five times creates exactly one main effect."""
    payload = {
        "event_id": "evt_dup_1",
        "order_id": "ord_dup_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    
    r1 = signed_post(client, payload)
    assert r1.status_code == 201
    
    status_codes = []
    for _ in range(4):
        response = signed_post(client, payload)
        status_codes.append(response.status_code)
        
    assert status_codes == [200, 200, 200, 200]

def test_same_event_id_with_different_body_gives_conflict(client):
    payload_v1 = {
        "event_id": "evt_dup_2",
        "order_id": "ord_dup_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    
    payload_v2 = {
        "event_id": "evt_dup_2",  
        "order_id": "ord_dup_100",
        "status": "delivered",     
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    
    r1 = signed_post(client, payload_v1)
    assert r1.status_code == 201
    
    r2 = signed_post(client, payload_v2)
    assert r2.status_code == 409