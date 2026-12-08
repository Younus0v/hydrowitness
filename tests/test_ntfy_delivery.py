"""Private-alert delivery over HTTP, with retry and escalation.

These run against a small local server that behaves like ntfy's publish endpoint (POST /<topic>, Bearer token, Title and
Priority headers, 4xx for a bad token, 5xx during an outage). It is a STAND-IN: it proves our client and outbox against the
documented behaviour, not against the real ntfy program, which this build environment could not download. The last test runs
the same checks against a real ntfy server when HW_NTFY_URL, HW_NTFY_TOPIC and HW_NTFY_TOKEN are set (see docs/NTFY_TESTING.md).
"""
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from hydrowitness import config as C
from hydrowitness.alerts import AlertManager, NtfySink


class FakeNtfy:
    def __init__(self, token="tk_secret"):
        self.token, self.received, self.fail_next, self.delay = token, [], 0, 0.0
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(n).decode("utf-8")
                if outer.delay:
                    time.sleep(outer.delay)
                if self.headers.get("Authorization") != f"Bearer {outer.token}":
                    return self._reply(401)
                if outer.fail_next > 0:
                    outer.fail_next -= 1
                    return self._reply(503)
                outer.received.append({"topic": self.path.lstrip("/"), "body": body, "title": self.headers.get("Title"),
                                       "priority": self.headers.get("Priority")})
                self._reply(200)

            def _reply(self, code):
                self.send_response(code)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *a):
                pass

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


@pytest.fixture
def ntfy():
    s = FakeNtfy()
    yield s
    s.close()


def manager(sink, **kw):
    return AlertManager([sink], deferred=True, **kw)


def test_an_alert_is_delivered_with_title_priority_and_message(ntfy):
    m = manager(NtfySink(ntfy.url, "plant-secret-topic", ntfy.token))
    m.on_state(100.0, "green", "red", "Demo Valley", "Do not trust the screen", ["manager", "second"])
    assert m.deliver_pending(100.0) == 1
    got = ntfy.received[0]
    assert got["topic"] == "plant-secret-topic" and got["title"] == "HydroWitness RED at Demo Valley"
    assert got["priority"] == "urgent" and got["body"] == "Do not trust the screen"
    m2 = manager(NtfySink(ntfy.url, "t", ntfy.token))
    m2.on_state(100.0, "green", "amber", "Demo Valley", "Check the pump", ["manager"])
    m2.deliver_pending(100.0)
    assert ntfy.received[-1]["priority"] == "high"
    assert m.delivery(101.0)["channel"] == "ok"


def test_a_wrong_token_is_refused_and_the_alert_stays_queued(ntfy):
    m = manager(NtfySink(ntfy.url, "t", "wrong-token"))
    m.on_state(100.0, "green", "red", "S", "x", ["a"])
    m.deliver_pending(100.0)
    assert ntfy.received == []
    d = m.delivery(101.0)
    assert d["channel"] == "waiting" and d["waiting"] == 1


def test_an_outage_is_retried_with_backoff_and_the_late_message_says_so(ntfy):
    ntfy.fail_next = 2
    m = manager(NtfySink(ntfy.url, "t", ntfy.token))
    m.on_state(100.0, "green", "red", "S", "Do not trust the screen", ["a"])
    m.deliver_pending(100.0)                                   # 503
    assert m.delivery(100.0)["waiting"] == 1 and ntfy.received == []
    assert m.deliver_pending(100.5) == 0                       # too soon: backoff has not elapsed
    t = 100.0 + C.ALERT_RETRY_S + 1
    m.deliver_pending(t)                                       # 503 again
    t2 = t + 2 * C.ALERT_RETRY_S + 1
    m.deliver_pending(t2)                                      # accepted
    assert len(ntfy.received) == 1 and "Delayed: first tried" in ntfy.received[0]["body"]
    assert m.delivery(t2 + 1)["channel"] == "ok"


def test_an_unreachable_server_never_raises_and_returns_false():
    assert NtfySink("http://127.0.0.1:9", "t", "x", timeout=0.5)({"message": "m", "title": "t", "level": "red"}) is False


def test_a_slow_server_times_out_instead_of_stalling_the_monitor(ntfy):
    ntfy.delay = 1.5
    t0 = time.time()
    ok = NtfySink(ntfy.url, "t", ntfy.token, timeout=0.3)({"message": "m", "title": "t", "level": "red"})
    assert ok is False and time.time() - t0 < 1.2


def test_nobody_acknowledging_escalates_once_to_the_second_contact_and_ack_stops_it(ntfy):
    m = manager(NtfySink(ntfy.url, "t", ntfy.token), escalate_after_s=60.0)
    m.on_state(0.0, "green", "red", "S", "Do not trust the screen", ["manager", "second"])
    m.deliver_pending(0.0)
    m.tick(30.0, True, "S", "Do not trust the screen", ["manager", "second"])
    assert len(ntfy.received) == 1                              # not yet
    m.tick(61.0, True, "S", "Do not trust the screen", ["manager", "second"])
    m.deliver_pending(61.0)
    assert len(ntfy.received) == 2 and ntfy.received[1]["title"].startswith("ESCALATION")
    m.tick(200.0, True, "S", "Do not trust the screen", ["manager", "second"])
    m.deliver_pending(200.0)
    assert len(ntfy.received) == 2                              # once only
    m3 = manager(NtfySink(ntfy.url, "t", ntfy.token), escalate_after_s=60.0)
    m3.on_state(0.0, "green", "red", "S", "x", ["manager", "second"])
    m3.tick(30.0, False, "S", "x", ["manager", "second"])      # acknowledged
    m3.tick(120.0, False, "S", "x", ["manager", "second"])
    assert all(a["kind"] == "alert" for a in m3.history)


@pytest.mark.skipif(not (os.environ.get("HW_NTFY_URL") and os.environ.get("HW_NTFY_TOKEN")),
                    reason="optional: set HW_NTFY_URL, HW_NTFY_TOPIC and HW_NTFY_TOKEN to run against a real ntfy server (docs/NTFY_TESTING.md)")
def test_delivery_to_a_real_ntfy_server():
    sink = NtfySink(os.environ["HW_NTFY_URL"], os.environ.get("HW_NTFY_TOPIC", "hydrowitness-test"), os.environ["HW_NTFY_TOKEN"], timeout=5.0)
    assert sink({"message": "HydroWitness test alert", "title": "HydroWitness AMBER at test", "level": "amber"}) is True
    assert NtfySink(os.environ["HW_NTFY_URL"], "x", "wrong", timeout=5.0)({"message": "m", "title": "t", "level": "red"}) is False
