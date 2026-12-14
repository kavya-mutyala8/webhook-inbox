import argparse
import hashlib
import hmac
import json
import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET")
INBOX_URL = os.getenv("INBOX_URL", "http://127.0.0.1:5001/event")


def sign(ts: str, raw_bytes: bytes, secret: str | None = WEBHOOK_SECRET) -> str:
    if not secret:
        raise RuntimeError("Missing webhook secret")
    msg = f"{ts}.".encode("utf-8") + raw_bytes
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def send_event(payload: dict, secret: str | None = WEBHOOK_SECRET, ts_override: str | None = None) -> None:
    ts = ts_override or str(int(time.time()))
    raw = json.dumps(payload).encode("utf-8")
    sig = sign(ts, raw, secret=secret)
    headers = {
        "Content-Type": "application/json",
        "X-Timestamp": ts,
        "X-Signature": sig,
    }
    res = requests.post(INBOX_URL, data=raw, headers=headers, timeout=5)
    print(f"[{payload['source']}] {payload['status']} -> HTTP {res.status_code}: {res.text.strip()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["normal", "attack"], default="normal")
    parser.add_argument("--order-id", default="1")
    args = parser.parse_args()

    now = str(int(time.time()))
    iso_now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    if args.mode == "normal":
        steps = [
            ("payment", "paid", 2),
            ("warehouse", "packed", 3),
            ("rider", "out_for_delivery", 4),
            ("rider", "delivered", 5),
        ]
        for source, status, version in steps:
            send_event(
                {
                    "event_id": f"evt_{status}_{args.order_id}_{now}",
                    "order_id": str(args.order_id),
                    "status": status,
                    "version": version,
                    "source": source,
                    "timestamp": iso_now,
                }
            )
            time.sleep(1)
    else:
        send_event(
            {
                "event_id": f"evt_forged_{now}",
                "order_id": str(args.order_id),
                "status": "delivered",
                "version": 99,
                "source": "rider",
                "timestamp": iso_now,
            },
            secret="wrong_key",
        )
        dup = {
            "event_id": f"evt_dup_{now}",
            "order_id": str(args.order_id),
            "status": "paid",
            "version": 2,
            "source": "payment",
            "timestamp": iso_now,
        }
        send_event(dup)
        send_event(dup)
        send_event(
            {
                "event_id": f"evt_late_{now}",
                "order_id": str(args.order_id),
                "status": "packed",
                "version": 3,
                "source": "warehouse",
                "timestamp": iso_now,
            },
            ts_override=str(int(time.time()) - 600),
        )
        send_event(
            {
                "event_id": f"evt_big_{now}",
                "order_id": str(args.order_id),
                "status": "packed",
                "version": 3,
                "source": "warehouse",
                "timestamp": iso_now,
                "pad": "X" * 15000,
            }
        )