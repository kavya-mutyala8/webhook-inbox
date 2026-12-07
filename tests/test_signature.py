import json
import time
import hmac
import hashlib
from conftest import signed_post

def test_valid_signature_is_accepted(client):
    payload = {
        "event_id": "evt_sig_1",
        "order_id": "ord_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    response = signed_post(client, payload)
    assert response.status_code == 201

def test_tampered_body_with_old_signature_is_rejected(client):
    payload_original = {
        "event_id": "evt_sig_2",
        "order_id": "ord_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    payload_tampered = {
        "event_id": "evt_sig_2",
        "order_id": "ord_100",
        "status": "delivered", 
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    
    ts_text = str(int(time.time()))
    original_body_str = json.dumps(payload_original)
    
    combined_message = f"{ts_text}.".encode("utf-8") + original_body_str.encode("utf-8")
    signature = hmac.new("test-webhook-secret".encode("utf-8"), combined_message, hashlib.sha256).hexdigest()
    
    response = client.post(
        "/event",
        data=json.dumps(payload_tampered),
        headers={
            "X-Timestamp": ts_text,
            "X-Signature": signature,
            "Content-Type": "application/json"
        }
    )
    assert response.status_code == 401

def test_wrong_secret_is_rejected(client):
    payload = {
        "event_id": "evt_sig_3",
        "order_id": "ord_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    response = signed_post(client, payload, secret="malicious-secret")
    assert response.status_code == 401

def test_missing_signature_header_is_rejected(client):
    payload = {
        "event_id": "evt_sig_4",
        "order_id": "ord_100",
        "status": "placed",
        "version": 1,
        "source": "payment",
        "timestamp": "2026-11-18T12:00:00Z"
    }
    ts_text = str(int(time.time()))
    response = client.post(
        "/event",
        data=json.dumps(payload),
        headers={
            "X-Timestamp": ts_text,
            "Content-Type": "application/json"
        }
    )
    assert response.status_code == 401