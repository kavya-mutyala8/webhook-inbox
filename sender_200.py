import os
import json
import time
import hmac
import hashlib
import requests
from dotenv import load_dotenv

load_dotenv()
SECRET_KEY = (os.getenv("WEBHOOK_SECRET") or "").strip()

if not SECRET_KEY:
    raise RuntimeError("CRITICAL: WEBHOOK_SECRET is missing from environment variables or .env file!")

url = (os.getenv("WEBHOOK_EVENT_URL") or "http://127.0.0.1:5000/event").strip()


def run_200_deliveries():
    print("Starting 200-delivery simulation...")

    success_count = 0
    other_count = 0

    for i in range(1, 201):
        current_timestamp = str(int(time.time()))

        if i <= 140:
            data_to_send = {
                "event_id": f"evt_batch_{i}",
                "order_id": f"sim_ord_{i}",
                "status": "placed",
                "version": 1,
                "timestamp": "2026-11-18T12:00:00Z",
                "source": "payment",
            }
        elif i <= 180:
            data_to_send = {
                "event_id": "evt_batch_1",
                "order_id": "sim_ord_1",
                "status": "placed",
                "version": 1,
                "timestamp": "2026-11-18T12:00:00Z",
                "source": "payment",
            }
        else:
            data_to_send = {
                "event_id": f"evt_bad_{i}",
                "order_id": f"sim_ord_{i}",
                "status": "placed",
                "version": 1,
                "timestamp": "2026-11-18T12:00:00Z",
                "source": "payment",
            }

        # Use compact JSON serialization for exact signature match
        payload_string = json.dumps(data_to_send, separators=(",", ":"))
        combined_message = f"{current_timestamp}.".encode("utf-8") + payload_string.encode("utf-8")

        if i <= 180:
            signature = hmac.new(
                SECRET_KEY.encode("utf-8"),
                combined_message,
                hashlib.sha256,
            ).hexdigest()
        else:
            signature = "invalid_forged_signature_hash"

        headers = {
            "X-Signature": signature,
            "X-Timestamp": current_timestamp,
            "Content-Type": "application/json",
        }

        try:
            response = requests.post(url, data=payload_string, headers=headers, timeout=5)
            if response.status_code in [200, 201]:
                success_count += 1
            else:
                other_count += 1
        except Exception:
            other_count += 1

        # Small pause to prevent database lock contention
        time.sleep(0.01)

        if i % 50 == 0:
            print(f"Progress: Sent {i}/200 requests...")

    print("\nFinished 200 deliveries!")
    print(f"Successful / Accepted / Duplicate (200/201): {success_count}")
    print(f"Rejected / Other responses: {other_count}")


if __name__ == "__main__":
    run_200_deliveries()