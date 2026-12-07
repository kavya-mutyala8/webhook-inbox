# Threat Model: Webhook Inbox API

## 1. Assets

- **`WEBHOOK_SECRET`**: The shared HMAC secret key used to sign and authenticate incoming webhook payloads. If compromised, attackers can forge valid requests.
- **`ADMIN_TOKEN`**: The secret token required to access administrative endpoints (`/failed`, `/replay/<id>`).
- **`inbox.db`**: The SQLite database storing all received events, order states, body hashes, and replay audit logs.
- **Order State Integrity**: Ensuring orders progress correctly without being corrupted by out-of-order execution, stale events, or malicious tampering.

## 2. Threat Actors & Attackers

- **External Malicious Client**: Attempts to send fake events, steal or brute-force the HMAC secret, replay old webhooks, flood the system with oversized payloads, or inject malicious payloads.
- **Network Eavesdropper**: Attempts man-in-the-middle attacks to capture webhooks and replay them (mitigated by HTTPS/TLS in production and local replay timestamp validation).

## 3. Attack Vectors & Defenses

| Attack Vector                 | Impact                                                                  | Defense Mechanism                                                                                                    |
| :---------------------------- | :---------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------- |
| **Forged Signatures**         | Attackers send fake payloads with random signatures.                    | HMAC-SHA256 signature verification using `hmac.compare_digest` to prevent timing attacks.                            |
| **Replay Attacks**            | Attackers capture a valid webhook and resend it later.                  | Strict 5-minute replay window and 1-minute future allowance checked via the `X-Timestamp` header.                    |
| **Payload Flooding / DoS**    | Attackers send massive payloads (e.g., gigabytes) to crash the server.  | Enforced `MAX_CONTENT_LENGTH` (10 KB limit) returning HTTP `413`.                                                    |
| **Duplicate Delivery Floods** | Payment or partner systems resend identical webhooks repeatedly.        | Unique `event_id` database constraint and idempotency handling (returns `200 OK` without duplicating state changes). |
| **Payload Conflicts**         | An attacker reuses an existing `event_id` with a modified body.         | Body fingerprinting via SHA-256 hash comparison against stored records (returns `409 Conflict`).                     |
| **Unauthorized Admin Access** | Unauthorized users attempting to view failed events or trigger replays. | Enforced bearer token authentication via `ADMIN_TOKEN` header check.                                                 |

## 4. Security Tests & Verification

Security resilience is validated automatically using the `attack-tests/run_attacks.py` test suite, covering 15 distinct attack scenarios (bad signatures, expired timestamps, missing headers, oversized payloads, duplicate conflicts, and boundary conditions) with a 100% pass rate.

## 5. What is NOT Covered (Out of Scope)

- **Key Rotation**: The system uses a single static shared secret in `.env` without automated rotation mechanisms.
- **TLS Termination**: Handled externally by a reverse proxy or cloud gateway in production environments.
- **Distributed Replication**: The SQLite database runs locally on a single machine; multi-node replication and clustering are out of scope.
