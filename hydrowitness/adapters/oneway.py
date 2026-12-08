"""One-way (data diode friendly) transport: a sender inside the plant network, a receiver outside it, and no path back.

    inside:   python -m hydrowitness.adapters.oneway send    --config plant.json --host 10.9.0.2 --port 5005 --secret-file diode.key
    outside:  python -m hydrowitness.adapters.oneway receive --port 5005 --secret-file diode.key --server http://127.0.0.1:8000 --token <operator token>

The sender polls any read-only adapter and fires signed UDP datagrams. The receiver checks the signature, a rising sequence number and the
clock, then hands the snapshot to HydroWitness. The receiver NEVER transmits: nothing in this file sends from the receiving socket, so
it works across a hardware data diode, a one-fibre link or a mirror port with the reverse path physically absent. UDP means a lost
datagram is simply lost; HydroWitness then sees a stale value, which it already treats as a finding.

Not tested on any real diode or tap. The signature stops a device on the receiving side from forging plant data; it does not
stop someone with the key. Keep the key off the receiving computer's shared storage (see docs/DATA_DIODE_SETUP.md).
"""
from __future__ import annotations

import hashlib
import hmac
import json
import socket
import time
from typing import Callable, Optional

MAX_DATAGRAM = 1400
SKEW_S = 60.0


def encode(secret: bytes, seq: int, payload: dict, now: Optional[float] = None) -> bytes:
    body = json.dumps({"v": 1, "seq": seq, "t": time.time() if now is None else now, "snap": payload}, sort_keys=True, separators=(",", ":"))
    sig = hmac.new(secret, body.encode(), hashlib.sha256).hexdigest()
    out = (body + "\n" + sig).encode()
    if len(out) > MAX_DATAGRAM:
        raise ValueError(f"snapshot too large for one datagram ({len(out)} bytes)")
    return out


class Rejected(Exception):
    pass


class Verifier:
    """Checks datagrams. Keeps the highest sequence seen, so a recorded datagram cannot be replayed."""

    def __init__(self, secret: bytes, skew_s: float = SKEW_S):
        self.secret, self.skew_s, self.last_seq = secret, skew_s, -1
        self.rejected: dict[str, int] = {}

    def check(self, data: bytes, now: Optional[float] = None) -> dict:
        try:
            body, _, sig = data.decode().rpartition("\n")
            msg = json.loads(body)
        except (UnicodeDecodeError, ValueError):
            return self._no("malformed")
        want = hmac.new(self.secret, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(want, sig.strip()):
            return self._no("bad_signature")
        now = time.time() if now is None else now
        if not isinstance(msg.get("seq"), int) or not isinstance(msg.get("snap"), dict):
            return self._no("malformed")
        if abs(now - float(msg.get("t", 0))) > self.skew_s:
            return self._no("stale_or_future")
        if msg["seq"] <= self.last_seq:
            return self._no("replayed")
        self.last_seq = msg["seq"]
        return msg["snap"]

    def _no(self, why: str):
        self.rejected[why] = self.rejected.get(why, 0) + 1
        raise Rejected(why)


class OneWaySender:
    def __init__(self, secret: bytes, host: str, port: int):
        self.secret, self.addr, self.seq = secret, (host, port), int(time.time())    # start high so a restart does not look like a replay
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, payload: dict) -> None:
        self.seq += 1
        self.sock.sendto(encode(self.secret, self.seq, payload), self.addr)


def receive_loop(secret: bytes, port: int, deliver: Callable[[dict], None], bind: str = "127.0.0.1", stop=lambda: False,
                 verifier: Optional[Verifier] = None) -> Verifier:
    v = verifier or Verifier(secret)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((bind, port))
    s.settimeout(0.5)
    try:
        while not stop():
            try:
                data, _ = s.recvfrom(4096)
            except socket.timeout:
                continue
            try:
                deliver(v.check(data))
            except Rejected:
                pass
    finally:
        s.close()
    return v


def main(argv=None) -> int:
    import argparse
    from pathlib import Path

    from .base import http_poster, load_adapter, snapshot_to_payload
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("send")
    s.add_argument("--config", required=True)
    s.add_argument("--host", required=True)
    s.add_argument("--port", type=int, default=5005)
    s.add_argument("--secret-file", required=True)
    r = sub.add_parser("receive")
    r.add_argument("--port", type=int, default=5005)
    r.add_argument("--bind", default="127.0.0.1", help="address of the network card facing the one-way link; the default accepts local traffic only")
    r.add_argument("--secret-file", required=True)
    r.add_argument("--server", default="http://127.0.0.1:8000")
    r.add_argument("--token", required=True)
    a = ap.parse_args(argv)
    secret = Path(a.secret_file).read_bytes().strip()
    if a.cmd == "send":
        adapter = load_adapter(json.load(open(a.config, encoding="utf-8")))
        tx = OneWaySender(secret, a.host, a.port)
        while True:
            try:
                for snap in adapter.read(time.time()):
                    tx.send(snapshot_to_payload(snap))
            except Exception as e:                       # a failed read sends nothing; the receiver sees staleness
                print("read failed:", e, flush=True)
            time.sleep(5)
    post = http_poster(a.server, a.token)
    receive_loop(secret, a.port, post, a.bind)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
