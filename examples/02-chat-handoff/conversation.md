User: Our checkout service is timing out under load. We're on Python 3.11 with FastAPI 0.110.
Assistant: Can you share the error? Also what's the p95 latency?
User: The log says `TimeoutError: upstream payments-api exceeded 30s`. p95 is 4.2s on normal days.
Assistant: Thanks. The payments client creates a new HTTP connection per request. I'd suggest a shared httpx.AsyncClient with a connection pool.
User: Sounds good, we decided to go with a shared AsyncClient with max_connections=100.
User: Constraint: we must not retry POST /v1/charges automatically, it can double-charge customers.
Assistant: Agreed. Retries only for idempotent GET requests, max 3 attempts with exponential backoff.
User: Also never log the full card number; mask it to the last 4 digits.
Assistant: Understood. Open question: should the timeout be 10s or 15s? I need to confirm the SLA with the payments team.
User: TODO: update the runbook at docs/runbooks/payments.md after the change.
Assistant: I'll make the change in services/checkout/payments_client.py and add tests in tests/test_payments_client.py.
User: Great, thanks so much!
