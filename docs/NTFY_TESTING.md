# Testing alert delivery against a real ntfy server

`tests/test_ntfy_delivery.py` checks delivery, a wrong token, an outage with retry and backoff, a timeout, and escalation
against a **local stand-in** that behaves like ntfy's publish endpoint. The stand-in proves our client and our outbox. It does
**not** prove the real ntfy program accepts our requests, because the environment these tests were written in could not download
or run it.

To run the same client against a real server (about ten minutes, needs Docker or the ntfy binary):

1. Start a private server with access control on, for example
   `docker run -p 8080:80 -v ntfy-cache:/var/cache/ntfy binwiederhier/ntfy serve --auth-default-access deny-all`.
2. Create a user and an access token for it (see the ntfy documentation for `ntfy user add` and `ntfy token add`).
3. In a terminal: set `HW_NTFY_URL=http://localhost:8080`, `HW_NTFY_TOPIC=hydrowitness-test`, `HW_NTFY_TOKEN=<the token>`, then run
   `python -m pytest tests/test_ntfy_delivery.py -q`. The last test, which is skipped otherwise, sends one real alert and one with a wrong token.
4. Open the topic in the ntfy app on a phone and confirm the alert arrived with the title and priority shown.

Record the date and ntfy version in `docs/VALIDATION_MATRIX.md` when it passes.

## Verified live run (Dec 10 2026)

`python3 tools/verify_ntfy_live.py --ntfy <path-to-ntfy>` passed all 5 checks against the real **ntfy version 2.38.4** server binary in `deny-all` private mode (user + per-topic `rw` ACL + bearer token), including `tests/test_ntfy_delivery.py` (7 passed, 0 skipped), verbatim readback of AMBER (`priority=4`) and RED (`priority=5`) messages from ntfy's cache, unacknowledged-RED escalation, and a real process stop/restart outage with outbox queuing and delayed retry. Full report: `results/ntfy_live.md`. Remaining real-world gap: delivery over public TLS to a mobile app on a cellular network.
