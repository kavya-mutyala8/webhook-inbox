import sqlite3
import datetime

DB_FILE = "inbox.db"

DOWNSTREAM_OUTAGE = False

def init_db():
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT UNIQUE NOT NULL,
    order_id TEXT NOT NULL,
    status TEXT NOT NULL,
    version INTEGER NOT NULL,
    source TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    received_at TEXT NOT NULL,
    body_hash TEXT NOT NULL,
    receive_count INTEGER NOT NULL DEFAULT 1,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    processing_state TEXT NOT NULL DEFAULT 'received',
    last_error TEXT
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS order_state (
    order_id TEXT PRIMARY KEY,
    current_status TEXT NOT NULL,
    current_version INTEGER NOT NULL
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS replay_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL,
    who TEXT,
    when_timestamp TEXT NOT NULL,
    result TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()
    print("Database 'inbox.db' initialized with WAL mode and W10/W11 tables.")

def get_event_by_id(event_id):
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT event_id, order_id, status, version, source, body_hash, receive_count, attempt_count, processing_state, last_error FROM events WHERE event_id = ?", (event_id,))
        return cursor.fetchone()
    finally:
        conn.close()

def get_failed_events():
    """W11: Fetches all events currently in the 'failed' state."""
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT * FROM events WHERE processing_state = 'failed'")
        return [dict(row) for row in cursor.fetchall()]
    finally:
        conn.close()

def log_replay_audit(event_id, who, result):
    """W11: Writes an audit record for every replay attempt."""
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    cursor = conn.cursor()
    try:
        when_timestamp = datetime.datetime.utcnow().isoformat()
        cursor.execute(
            """INSERT INTO replay_audit (event_id, who, when_timestamp, result)
               VALUES (?, ?, ?, ?)""",
            (event_id, who, when_timestamp, result)
        )
        conn.commit()
    finally:
        conn.close()

def save_event_and_state(event_id, order_id, status, version, source, event_timestamp, body_hash):
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    cursor = conn.cursor()
    try:
        received_at = datetime.datetime.utcnow().isoformat()

        cursor.execute("SELECT body_hash FROM events WHERE event_id = ?", (event_id,))
        existing_event = cursor.fetchone()

        if existing_event:
            cursor.execute(
                "UPDATE events SET receive_count = receive_count + 1 WHERE event_id = ?",
                (event_id,)
            )
            stored_hash = existing_event[0]
            conn.commit()
            
            if stored_hash != body_hash:
                return "conflict"
            return "duplicate"

        cursor.execute("SELECT current_version FROM order_state WHERE order_id = ?", (order_id,))
        order_row = cursor.fetchone()
        current_order_version = order_row[0] if order_row else 0

        cursor.execute("""INSERT INTO events 
               (event_id, order_id, status, version, source, event_timestamp, received_at, body_hash, receive_count, attempt_count, processing_state)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 'received')""",
            (event_id, order_id, status, version, source, event_timestamp, received_at, body_hash))
        
        if version > current_order_version:
            cursor.execute("""INSERT INTO order_state (order_id, current_status, current_version)
                   VALUES (?, ?, ?)
                   ON CONFLICT(order_id) DO UPDATE SET
                   current_status = excluded.current_status,
                   current_version = excluded.current_version""",
                (order_id, status, version))
            conn.commit()
            return "success"
        else:
            conn.commit()
            return "ignored_stale"
            
    except sqlite3.Error:
        conn.rollback()
        return "db_error"
    finally:
        conn.close()

def process_event_attempt(event_id, max_attempts=3):
    conn = sqlite3.connect(DB_FILE, timeout=30.0)
    cursor = conn.cursor()
    
    try:
        cursor.execute(
            "SELECT attempt_count, processing_state FROM events WHERE event_id = ?", 
            (event_id,)
        )
        row = cursor.fetchone()
        if not row:
            return {"status": "error", "message": "Event not found"}, 404
        
        attempts, state = row[0], row[1]
        
        if state == 'processed':
            return {"status": "ignored", "message": "Event already processed"}, 200
        
        if attempts >= max_attempts:
            return {"status": "failed", "message": "Max retry attempts exceeded"}, 400

        new_attempts = attempts + 1

        if DOWNSTREAM_OUTAGE:
            cursor.execute("""
                UPDATE events 
                SET attempt_count = ?, processing_state = 'failed', last_error = 'Simulated downstream outage'
                WHERE event_id = ?
            """, (new_attempts, event_id))
            conn.commit()
            return {"status": "failed", "attempt": new_attempts, "reason": "Downstream outage"}, 503
        else:
            cursor.execute("""
                UPDATE events 
                SET attempt_count = ?, processing_state = 'processed', last_error = NULL
                WHERE event_id = ?
            """, (new_attempts, event_id))
            conn.commit()
            return {"status": "success", "attempt": new_attempts}, 200
            
    finally:
        conn.close()

if __name__ == "__main__":
    init_db()