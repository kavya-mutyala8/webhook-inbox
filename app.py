import os
import time
import hmac
import hashlib
from functools import wraps
from flask import Flask, request, jsonify
from dotenv import load_dotenv
from database import (
    init_db,
    save_event_and_state,
    get_event_by_id,
    get_failed_events,
    process_event_attempt,
    log_replay_audit,
)

load_dotenv()
SECRET_KEY = os.getenv("WEBHOOK_SECRET")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")

if not SECRET_KEY:
    raise RuntimeError("CRITICAL: WEBHOOK_SECRET is missing from environment variables or .env file!")

if not ADMIN_TOKEN:
    raise RuntimeError("CRITICAL: ADMIN_TOKEN is missing from environment variables or .env file!")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024

init_db()


def verify(secret: str, message: bytes, provided_signature: str) -> bool:
    if not provided_signature or not isinstance(provided_signature, str):
        return False
    try:
        expected_signature = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected_signature, provided_signature)
    except Exception:
        return False


def admin_required(f):
    """W11: Decorator to enforce admin token authentication from environment variables."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get("Authorization") or request.headers.get("X-Admin-Token")

        if not auth_header:
            return jsonify({"error": "Unauthorized: No token provided"}), 401

        token = auth_header.replace("Bearer ", "").strip()

        if not hmac.compare_digest(ADMIN_TOKEN.encode("utf-8"), token.encode("utf-8")):
            return jsonify({"error": "Forbidden: Invalid admin token"}), 403

        return f(*args, **kwargs)
    return decorated_function


ALLOWED_STATUSES = [
    "placed",
    "paid",
    "packed",
    "out_for_delivery",
    "delivered",
    "cancelled",
]
ALLOWED_SOURCES = ["payment", "warehouse", "rider"]

WINDOW_SECONDS = 300
FUTURE_SECONDS = 60


@app.route("/event", methods=["POST"])
def receive_event():
    raw_data = request.data
    incoming_sign = request.headers.get("X-Signature", "")
    incoming_timestamp_str = request.headers.get("X-Timestamp", "")

    if not incoming_timestamp_str or not incoming_timestamp_str.isdigit():
        return {"error": "Unauthorized"}, 401

    try:
        incoming_timestamp = int(incoming_timestamp_str)
    except ValueError:
        return {"error": "Unauthorized"}, 401

    combined_message = f"{incoming_timestamp_str}.".encode("utf-8") + raw_data

    if not verify(SECRET_KEY, combined_message, incoming_sign):
        return {"error": "Unauthorized"}, 401

    current_time = int(time.time())

    if current_time - incoming_timestamp > WINDOW_SECONDS:
        return {"error": "Unauthorized"}, 401

    if incoming_timestamp - current_time > FUTURE_SECONDS:
        return {"error": "Unauthorized"}, 401

    incoming_data = request.get_json(silent=True)
    if not isinstance(incoming_data, dict):
        return {"error": "Invalid or missing JSON object"}, 400

    required_fields = ["event_id", "order_id", "status", "version", "source", "timestamp"]
    for field in required_fields:
        if field not in incoming_data:
            return {"error": f"Missing field: {field}"}, 400

    event_id = incoming_data.get("event_id")
    order_id = incoming_data.get("order_id")
    status = incoming_data.get("status")
    raw_version = incoming_data.get("version")
    source = incoming_data.get("source")
    timestamp = incoming_data.get("timestamp")

    if not isinstance(event_id, str) or not event_id.strip() or len(event_id) > 64:
        return {"error": "event_id must be non-empty text (max 64 chars)"}, 400

    if not isinstance(order_id, str) or not order_id.strip() or len(order_id) > 64:
        return {"error": "order_id must be non-empty text (1 to 64 chars)"}, 400

    if not isinstance(timestamp, str) or not timestamp.strip():
        return {"error": "timestamp must be non-empty text"}, 400

    if status not in ALLOWED_STATUSES:
        return {"error": f"Invalid status. Allowed: {ALLOWED_STATUSES}"}, 400

    if source not in ALLOWED_SOURCES:
        return {"error": f"Invalid source. Allowed: {ALLOWED_SOURCES}"}, 400

    if type(raw_version) is not int or raw_version < 1:
        return {"error": "version must be an integer greater than or equal to 1"}, 400

    incoming_version = raw_version
    body_hash = hashlib.sha256(raw_data).hexdigest()

    save_result = save_event_and_state(
        event_id, order_id, status, incoming_version, source, timestamp, body_hash
    )

    if save_result == "success":
        return {"Message": "success", "data": incoming_data}, 201
    elif save_result == "failed_forward":
        return {"Message": "accepted_delivery_failed", "data": incoming_data}, 202
    elif save_result == "duplicate":
        return {"Message": "duplicate", "data": incoming_data}, 200
    elif save_result == "ignored_stale":
        return {"result": "ignored_stale", "data": incoming_data}, 200
    elif save_result == "conflict":
        return {"error": "Same event_id, different body (suspicious payload conflict)"}, 409
    else:
        return {"error": "Service Unavailable (Database Error)"}, 503


@app.route("/failed", methods=["GET"])
@admin_required
def list_failed_events():
    """W11: Admin-only endpoint to list all failed events with error reasons."""
    failed_events = get_failed_events()
    return jsonify({"failed_events": failed_events, "count": len(failed_events)}), 200


@app.route("/replay/<event_id>", methods=["POST"])
@admin_required
def replay_event(event_id):
    """W11: Admin-only safe replay endpoint for failed events with audit logging."""
    event = get_event_by_id(event_id)

    if not event:
        log_replay_audit(event_id, who="admin", result="404")
        return jsonify({"error": "Event does not exist"}), 404

    if event["processing_state"] != "failed":
        log_replay_audit(event_id, who="admin", result="409")
        return jsonify({"error": "Event is not failed, nothing to replay"}), 409

    result, status_code = process_event_attempt(event_id)

    log_replay_audit(event_id, who="admin", result=str(status_code))

    return jsonify({
        "message": "Replay attempt executed",
        "event_id": event_id,
        "processing_result": result,
    }), status_code


@app.errorhandler(413)
def request_entity_too_large(error):
    return {"error": "Payload too large (max limit is 10KB)"}, 413


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5001))
    debug_enabled = os.getenv("FLASK_DEBUG", "").strip().lower() in ("1", "true", "yes")
    app.run(host="127.0.0.1", port=port, debug=debug_enabled)