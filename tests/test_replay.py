import database
from conftest import signed_post, admin_headers

def test_failed_list_and_replay_workflow(client, monkeypatch):
    
    import sqlite3
    conn = sqlite3.connect(database.DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO events (event_id, order_id, status, version, source, event_timestamp, received_at, body_hash, receive_count, attempt_count, processing_state, last_error)
        VALUES ('evt_fail_1', 'ord_fail_100', 'placed', 1, 'payment', '2026-11-18T12:00:00Z', '2026-11-18T12:00:00Z', 'dummyhash', 1, 1, 'failed', 'Simulated downstream outage')
    """)
    conn.commit()
    conn.close()

    assert client.get("/failed").status_code == 401                  
    assert client.get("/failed", headers=admin_headers("bad-token")).status_code == 403 
    
    r_list = client.get("/failed", headers=admin_headers())
    assert r_list.status_code == 200
    assert r_list.get_json()["count"] == 1
    
    r_replay_success = client.post("/replay/evt_fail_1", headers=admin_headers())
    assert r_replay_success.status_code == 200
    
    r_replay_again = client.post("/replay/evt_fail_1", headers=admin_headers())
    assert r_replay_again.status_code == 409
    
    r_404 = client.post("/replay/evt_nonexistent", headers=admin_headers())
    assert r_404.status_code == 404