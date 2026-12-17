# Webhook Inbox

A Flask webhook receiver that rejects forged, replayed and duplicate order events.

Order-status updates arrive from other services (payment, warehouse, rider), and any of them can retry, send the same event twice, or be impersonated. This server sits in front of the order system and only accepts events that are signed, fresh and not duplicates. It was built to power order updates for Nostalgia.

**Demo:** not deployed. It runs locally in about a minute (see [How to run](#how-to-run)).

**Tech stack:** Python 3.11+ · Flask · SQLite (WAL mode) · pytest · GitHub Actions

**Details and specifications:** `docs/EVENT_CONTRACT.md`, `docs/TRADE_OFFS.md`, and `docs/THREAT_MODEL.md`.

## Security design

| Protection        | How it works                                                                                                                                                                                       |
| :---------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Signature check   | Each request is signed with HMAC-SHA256 over `"<timestamp>." + raw_body` using a shared secret. Signatures are compared in constant time (`hmac.compare_digest`). A wrong signature returns `401`. |
| Replay protection | The `X-Timestamp` header must be within 5 minutes in the past and 1 minute in the future, otherwise `401`.                                                                                         |
| Idempotency       | Events are keyed by `event_id` plus a hash of the body. The same event again returns `200` and changes nothing. The same `event_id` with a different body returns `409`.                           |
| Admin access      | `GET /failed` and `POST /replay/<event_id>` need `ADMIN_TOKEN`, also compared in constant time.                                                                                                    |
| Audit trail       | Every replay is written to the `replay_audit` table.                                                                                                                                               |
| Input limits      | Bodies over 10 KB return `413`. Empty, malformed or invalid JSON returns `400`.                                                                                                                    |

## What works today

- **Webhook ingestion (`POST /event`)**: accepts JSON objects with `event_id`, `order_id`, `status`, `version`, `timestamp`, and `source`.
- **HMAC-SHA256 signature verification**: validates every request using a shared secret and constant-time comparison.
- **Replay protection window**: 5-minute past window and 1-minute future allowance, enforced via the `X-Timestamp` header.
- **Payload size limit**: 10 KB (`MAX_CONTENT_LENGTH`), returning HTTP `413` on oversized payloads.
- **Strict input validation**: rejects empty bodies, malformed JSON, missing fields, or invalid types (HTTP `400`).
- **Enforced domain constraints**:
  - `event_id` and `order_id`: non-empty text strings up to 64 characters.
  - `status`: one of `placed`, `paid`, `packed`, `out_for_delivery`, `delivered`, `cancelled`.
  - `source`: one of `payment`, `warehouse`, `rider`.
  - `version`: integer `>= 1`.
- **SQLite storage (`inbox.db`)**: Write-Ahead Logging (WAL mode) and connection timeouts support concurrent writes across three tables (`events`, `order_state`, `replay_audit`).
- **Idempotency and conflict detection**: a duplicate `event_id` returns `200 OK` without changing order state. A payload conflict (same `event_id`, different body hash) returns `409 Conflict`.
- **Admin endpoints (W11)**:
  - `GET /failed`: lists all failed webhook events with error reasons.
  - `POST /replay/<event_id>`: replays an event, with every replay logged in `replay_audit`.
  - Both require `Authorization: Bearer <ADMIN_TOKEN>` or `X-Admin-Token: <ADMIN_TOKEN>`.
- **Automated testing and attack suites (W13 and W14)**:
  - A pytest suite covering security attacks, boundary limits and state transitions.
  - A 200-delivery batch simulation (`sender_200.py`) that checks the system reconciles correctly.

## Reconciliation results (W14 simulation)

- **Total deliveries sent:** 200
- **Accepted, duplicate and successful responses (`200` / `201`):** 180
- **Rejected responses (invalid signatures and security blocks, `401`):** 20
- **Reconciliation status:** matched the expected traffic distribution.

## Security test results

| Attack scenario                        | Expected | Got | Result |
| :------------------------------------- | :------- | :-- | :----- |
| control: a normal letter               | 201      | 201 | PASS   |
| forged signature (wrong key)           | 401      | 401 | PASS   |
| tampered body, old stamp               | 401      | 401 | PASS   |
| replay: signed, but 6 min old          | 401      | 401 | PASS   |
| future time (1 hr ahead)               | 401      | 401 | PASS   |
| time header swapped                    | 401      | 401 | PASS   |
| no signature header                    | 401      | 401 | PASS   |
| no time header                         | 401      | 401 | PASS   |
| strange time (abc)                     | 401      | 401 | PASS   |
| strange signature (accent/invalid)     | 401      | 401 | PASS   |
| boundary: 9 KB under limit             | 201      | 201 | PASS   |
| boundary: 2 MB over limit              | 413      | 413 | PASS   |
| control again: server still alive      | 201      | 201 | PASS   |
| idempotency duplicate event            | 200      | 200 | PASS   |
| body conflict, same id, different body | 409      | 409 | PASS   |

## Known limits

- SQLite is a single-machine file: no multi-node replication.
- Event IDs and body fingerprints are kept indefinitely, with no automated retention or cleanup window.
- Uses a single shared secret in `.env`, with no automated key rotation.
- Runs on the Flask development server. It is suitable for local verification, not for production.

## How to run

Tested on Windows with Python 3.14.

```bash
python -m venv venv
venv\Scripts\activate          # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env         # macOS/Linux: cp .env.example .env
```

Open `.env` and set values for `WEBHOOK_SECRET`, `ADMIN_TOKEN`, `INTERNAL_API_SECRET`, `NOSTALGIA_INTERNAL_URL` (e.g., `http://127.0.0.1:5001/internal/order-status`), and `PORT` (`5000` when Nostalgia runs on `5001`). Then start the server:

```bash
set PORT=5000
python app.py
```

## How to test

```bash
pytest -q                            # unit and security attack test suite
python attack-tests/run_attacks.py   # live attack simulation (the Flask server must be running)
python sender_200.py                 # 200-delivery batch test and reconciliation
```

## AI help

I wrote the code myself. I used Claude as a reviewer, and some documentation was drafted with AI help and then edited by me.
