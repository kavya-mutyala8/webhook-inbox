# Shared Event Contract (Nostalgia <-> Webhook-Inbox)

## Allowed Order Statuses
- placed, paid, packed, out_for_delivery, delivered, cancelled

## Allowed Order Moves
- placed -> paid, cancelled
- paid -> packed, cancelled
- packed -> out_for_delivery, cancelled
- out_for_delivery -> delivered, cancelled
- delivered -> none
- cancelled -> none

## Internal Forwarding Endpoint
POST http://127.0.0.1:5000/internal/order-status with header X-Internal-Secret
