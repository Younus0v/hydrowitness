# Live private ntfy server verification (audit item 33)

Verified on **2026-12-10** against the real **ntfy version 2.38.4** server binary (mode: `deny-all (private user + bearer token + per-topic rw ACL)`), running on Windows-11-10.0.26300-SP0, Python 3.12.10.

| check | result | observed behaviour |
|---|---|---|
| `private_auth_enforced` | PASS | deny-all enforced: unauthenticated HTTP 403, wrong-token HTTP 401, 0 messages cached |
| `pytest_ntfy_delivery_suite` | PASS | tests/test_ntfy_delivery.py passed with zero skips (============================= 7 passed in 10.08s ==============================) |
| `live_amber_and_red_delivery` | PASS | AMBER (priority 4/high) and RED (priority 5/urgent) delivered and read back verbatim from ntfy JSON cache |
| `live_escalation` | PASS | Unacknowledged RED escalated and verified on server (title='ESCALATION: nobody has acknowledged HydroWitness at Demo Valley', priority=5) |
| `real_outage_queue_and_retry` | PASS | ntfy process stopped -> RED queued (waiting=1) -> ntfy restarted -> retry delivered with 'Delayed: first tried' marker and verified in cache |

**What this proves:** HydroWitness's `NtfySink` and `AlertManager` deliver authenticated AMBER/RED alerts, reject unauthenticated/wrong-token requests, queue alerts across a real `ntfy` server process outage, automatically retry with a delayed-delivery marker once the server returns, and deliver unacknowledged-RED escalations to a live private `ntfy` server.

**What it does not prove:** Push delivery to an iOS/Android phone over a real cellular network or TLS certificate verification with a public domain (this test ran over `127.0.0.1` HTTP).

Re-run with any installed `ntfy` binary: `python3 tools/verify_ntfy_live.py --ntfy /path/to/ntfy`.
