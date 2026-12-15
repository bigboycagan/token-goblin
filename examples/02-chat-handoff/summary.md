Checkout (Python 3.11, FastAPI 0.110) times out: `TimeoutError: upstream payments-api exceeded 30s`; p95 is 4.2s normally.
Cause: new HTTP connection per request. Decided: shared httpx.AsyncClient, max_connections=100.
Constraints: must not auto-retry POST /v1/charges (double-charge risk). Retries only for idempotent GET requests, max 3 attempts, exponential backoff. Never log the full card number; mask to last 4 digits.
Open: timeout 10s or 15s? Need to confirm SLA with payments team. TODO: update docs/runbooks/payments.md.
Files: services/checkout/payments_client.py, tests/test_payments_client.py.
