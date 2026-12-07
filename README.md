# webhook-inbox

A production-grade Flask server that securely receives order-status events as JSON, validates HMAC-SHA256 signatures and timestamps, persists state in SQLite with WAL mode concurrency, handles idempotency and payload conflicts, and provides administrative error tracking and safe event replay capabilities.

Details and specifications: `docs/EVENT_CONTRACT.md`, `docs/TRADE_OFFS.md`, and `docs/THREAT_MODEL.md`.

## What works today

- **Robust Webhook Ingestion (`POST /event`)**: Accepts JSON objects with `event_id`, `order_id`, `status`, `version`, `timestamp`, and `source`.
- **HMAC-SHA256 Signature Verification**: Validates incoming requests using a shared secret and constant-time comparison (`hmac.compare_digest`).
- **Replay Protection Window**: 5-minute past window and 1-minute future allowance enforced via the `X-Timestamp` header.
- **Payload Size Limits**: 10 KB (`MAX_CONTENT_LENGTH`) restriction returning an HTTP `413` error on oversized payloads.
- **Strict Input Validation**: Rejects empty bodies, malformed JSON, missing fields, or invalid types (HTTP `400`).
- **Enforced Domain Constraints**:
  - `event_id` & `order_id`: Non-empty text strings up to 64 characters.
  - `status`: Restricted to `placed`, `paid`, `packed`, `out_for_delivery`, `delivered`, `cancelled`.
  - `source`: Restricted to `payment`, `warehouse`, `rider`.
  - `version`: Strict integer $\ge 1$.
- **SQLite Concurrency & Storage (`inbox.db`)**: Configured with Write-Ahead Logging (WAL mode) and connection timeouts to support high-throughput concurrent writes across three tables (`events`, `order_state`, `replay_audit`).
- **Idempotency & Conflict Detection**: Duplicate `event_id` submissions return `200 OK` safely without altering order state. Payload conflicts (same `event_id`, different body hash) return `409 Conflict`.
- **Admin Endpoints (`W11`)**:
  - `GET /failed`: Admin-only endpoint to list all failed webhook events with error reasons.
  - `POST /replay/<event_id>`: Admin-only secure replay endpoint with complete audit logging in `replay_audit`.
  - _Note: Administrative endpoints require authentication via header: `Authorization: Bearer <ADMIN_TOKEN>` or `X-Admin-Token: <ADMIN_TOKEN>`._
- **Automated Testing & Attack Suites (`W13` & `W14`)**:
  - Comprehensive `pytest` test suite verifying security attacks, boundary limits, and state transitions.
  - 200-delivery batch test simulation (`sender_200.py`) confirming system reconciliation.

### Reconciliation Results (W14 Simulation)

- **Total Deliveries Sent:** 200
- **Successful / Accepted / Duplicate Responses (`200` / `201`):** 180
- **Rejected Responses (Invalid Signatures / Security Blocks `401`):** 20
- **Reconciliation Status:** Perfectly matched expected traffic distribution.

### Security Test Results

| Attack scenario                      | Expected | Got | Result |
| :----------------------------------- | :------: | :-: | :----: |
| control: a normal letter             |   201    | 201 |  PASS  |
| forged signature (wrong key)         |   401    | 401 |  PASS  |
| tampered body, old stamp             |   401    | 401 |  PASS  |
| replay: signed, but 6 min old        |   401    | 401 |  PASS  |
| future time (1 hr ahead)             |   401    | 401 |  PASS  |
| time header swapped                  |   401    | 401 |  PASS  |
| no signature header                  |   401    | 401 |  PASS  |
| no time header                       |   401    | 401 |  PASS  |
| strange time (abc)                   |   401    | 401 |  PASS  |
| strange signature (accent/invalid)   |   401    | 401 |  PASS  |
| boundary: 9 KB under limit           |   201    | 201 |  PASS  |
| boundary: 2 MB over limit            |   413    | 413 |  PASS  |
| control again: server still alive    |   201    | 201 |  PASS  |
| idempotency duplicate event          |   200    | 200 |  PASS  |
| body conflict same id different body |   409    | 409 |  PASS  |

## Known limits

- SQLite is limited to a single machine file: no multi-node replication.
- Event IDs and body fingerprints are retained indefinitely without an automated retention/cleanup window.
- Uses a single shared secret in `.env` without automated key rotation.
- Development server configuration suitable for local verification.

## How to run

Tested on Windows with Python 3.14.

````bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # (Linux/macOS: cp .env.example .env)
# Open .env and set your real WEBHOOK_SECRET and ADMIN_TOKEN values
python app.py

## How to test

```bash
pytest                               # Run unit and security attack test suite
python attack-tests/run_attacks.py   # Run live attack simulation (Flask server must be running)
python sender_200.py                 # Run 200-delivery batch test and reconciliation

## AI help
I wrote the code myself. I used Claude as an reviewer, and
some documentation was drafted with AI help and then edited by me.

````
