import sqlite3

def show_tables():
    conn = sqlite3.connect("inbox.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    print("=== EVENTS TABLE ===")
    cursor.execute("SELECT event_id, order_id, status, version, processing_state, attempt_count, last_error FROM events")
    for row in cursor.fetchall():
        print(dict(row))
        
    print("\n=== ORDER STATE TABLE ===")
    cursor.execute("SELECT order_id, current_status, current_version FROM order_state")
    for row in cursor.fetchall():
        print(dict(row))

    print("\n=== REPLAY AUDIT TABLE ===")
    cursor.execute("SELECT id, event_id, who, when_timestamp, result FROM replay_audit")
    for row in cursor.fetchall():
        print(dict(row))
        
    conn.close()

if __name__ == "__main__":
    show_tables()