"""One-way transport: signed datagrams, no replay, no return path."""
import inspect
import socket
import threading
import time

import pytest

from hydrowitness.adapters import oneway
from hydrowitness.adapters.oneway import OneWaySender, Rejected, Verifier, encode, receive_loop

KEY = b"diode-test-key-0123456789abcdef"
SNAP = {"t": 1000.0, "tank_level_ft": 14.2, "pump_status": {"P1": True}, "pump_flow_gpm": {"P1": 183.0}}


def test_a_good_datagram_is_accepted_and_returns_the_snapshot():
    v = Verifier(KEY)
    assert v.check(encode(KEY, 1, SNAP, now=500.0), now=501.0) == SNAP


@pytest.mark.parametrize("make,why", [
    (lambda: encode(b"another-key-another-key-another!", 1, SNAP, now=500.0), "bad_signature"),
    (lambda: encode(KEY, 1, SNAP, now=500.0).replace(b"14.2", b"99.9"), "bad_signature"),     # edited in transit
    (lambda: b"garbage", "malformed"),
    (lambda: encode(KEY, 1, SNAP, now=100.0), "stale_or_future"),                              # a recording from long ago
])
def test_forged_edited_malformed_and_stale_datagrams_are_rejected(make, why):
    v = Verifier(KEY)
    with pytest.raises(Rejected, match=why):
        v.check(make(), now=500.0)
    assert v.rejected[why] == 1


def test_a_recorded_datagram_cannot_be_replayed_and_the_sequence_must_rise():
    v = Verifier(KEY)
    d1, d2 = encode(KEY, 5, SNAP, now=500.0), encode(KEY, 6, SNAP, now=501.0)
    v.check(d1, now=502.0)
    v.check(d2, now=502.0)
    for old in (d1, d2, encode(KEY, 4, SNAP, now=502.0)):
        with pytest.raises(Rejected, match="replayed"):
            v.check(old, now=503.0)


def test_oversize_snapshots_are_refused_at_the_sender():
    with pytest.raises(ValueError, match="too large"):
        encode(KEY, 1, {"pad": "x" * 2000})


def test_end_to_end_over_loopback_and_the_receiver_never_transmits(monkeypatch):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    got, stop = [], threading.Event()
    sent_by_receiver = []
    orig = socket.socket.sendto

    def watch(self, data, *a):                                    # any sendto from the receiving thread is a failure
        if threading.current_thread().name == "receiver":
            sent_by_receiver.append(data)
        return orig(self, data, *a)

    monkeypatch.setattr(socket.socket, "sendto", watch)
    t = threading.Thread(target=lambda: receive_loop(KEY, port, got.append, "127.0.0.1", stop.is_set), name="receiver", daemon=True)
    t.start()
    time.sleep(0.3)
    tx = OneWaySender(KEY, "127.0.0.1", port)
    for i in range(3):
        tx.send({**SNAP, "t": 1000.0 + i})
    junk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    junk.sendto(b"not a datagram", ("127.0.0.1", port))
    junk.close()
    for _ in range(50):
        if len(got) == 3:
            break
        time.sleep(0.1)
    stop.set()
    t.join(3)
    assert [g["t"] for g in got] == [1000.0, 1001.0, 1002.0]
    assert sent_by_receiver == []


def test_the_receiver_code_has_no_send_call():
    src = inspect.getsource(oneway.receive_loop) + inspect.getsource(oneway.Verifier)
    assert "send" not in src.replace("sender", "").replace("OneWaySender", "")
