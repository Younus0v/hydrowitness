"""Witness Node message signing, verification, replay protection and heartbeat tracking.

The node signs a canonical ASCII string with a per-device secret (HMAC-SHA256). The
canonical string is built only from integers and short tokens so the ESP32 firmware and
this module produce byte-identical strings.
"""
from __future__ import annotations

import hashlib
import hmac
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

from pydantic import ValidationError

from ..schemas import NodeMessage, NodeWire, message_from_wire

BACKFILL_MAX = 20                 # records per batch
BACKFILL_MAX_AGE_S = 7 * 86400.0  # nothing older than a week is taken


def parse_secret(text: str) -> bytes:
    """A node secret as written in the server's secrets file. The firmware's secrets.h holds 64 hex characters
    (32 random bytes) and signs with the decoded bytes, so a 64-hex-character value here is decoded the same way.
    Any other text (the demo secrets) is used as its UTF-8 bytes."""
    t = text.strip()
    if len(t) == 64 and all(c in "0123456789abcdefABCDEF" for c in t):
        return bytes.fromhex(t)
    return t.encode("utf-8")


def canonical_string(w: NodeWire | dict) -> str:
    g = (lambda k: w[k]) if isinstance(w, dict) else (lambda k: getattr(w, k))
    return "|".join(str(g(k)) for k in ("n", "b", "s", "t", "k", "st", "c", "ca", "cm", "p", "f"))


def sign(secret: bytes, w: NodeWire | dict) -> str:
    return hmac.new(secret, canonical_string(w).encode("ascii"), hashlib.sha256).hexdigest()


def make_wire(secret: bytes, *, n: str, b: int, s: int, t_ms: int, k: str, st: str, c: int,
              ca: str, cm: str, p: int, f: str) -> dict:
    body = dict(n=n, b=b, s=s, t=t_ms, k=k, st=st, c=c, ca=ca, cm=cm, p=p, f=f)
    body["sig"] = sign(secret, body)
    return body


@dataclass
class NodeState:
    last_boot: int = -1
    last_seq: int = -1
    last_msg: Optional[NodeMessage] = None
    last_seen_t: Optional[float] = None
    state_since: Optional[float] = None
    first_seen_t: Optional[float] = None
    events: deque = field(default_factory=lambda: deque(maxlen=200))  # accepted state changes
    backfill_ec: int = -1                                              # highest buffered-event counter already accepted
    seen_bs: set = field(default_factory=set)                          # (boot, seq) of every backfilled record, so none counts twice


class NodeKeys(dict):
    """Node secrets (id -> bytes) plus their lifecycle: `previous` (id -> (old secret, accepted until epoch seconds)) while a
    rotation is rolling out, and `revoked` (ids that are no longer trusted at all)."""

    def __init__(self, current: dict[str, bytes], previous: Optional[dict] = None, revoked=()):
        super().__init__(current)
        self.previous = dict(previous or {})
        self.revoked = set(revoked)


def parse_key_file(raw: dict) -> NodeKeys:
    """A secrets file maps node id to either a hex string (as before) or an object
    {"current": hex, "previous": hex, "previous_until": epoch seconds, "revoked": true|false}."""
    cur, prev, rev = {}, {}, set()
    for nid, v in raw.items():
        if isinstance(v, str):
            cur[nid] = parse_secret(v)
            continue
        cur[nid] = parse_secret(v["current"])
        if v.get("previous"):
            prev[nid] = (parse_secret(v["previous"]), float(v.get("previous_until", 0)))
        if v.get("revoked"):
            rev.add(nid)
    return NodeKeys(cur, prev, rev)


class NodeRegistry:
    def __init__(self, secrets: dict[str, bytes], *, max_skew_s: float = 60.0,
                 heartbeat_interval_s: float = 10.0):
        self.previous: dict[str, tuple[bytes, float]] = dict(getattr(secrets, "previous", {}))
        self.revoked: set[str] = set(getattr(secrets, "revoked", ()))
        self.secrets = dict(secrets)
        self.max_skew_s = max_skew_s
        self.heartbeat_interval_s = heartbeat_interval_s
        self.nodes: dict[str, NodeState] = {nid: NodeState() for nid in secrets}
        self.rejected: deque[tuple[float, str, str]] = deque(maxlen=500)  # (t, node, reason)

    def candidates(self, node: str, now: float) -> list[bytes]:
        """The secrets a message from this node may be signed with right now: none if revoked, the current one, and the previous
        one until its grace period ends."""
        if node in self.revoked or node not in self.secrets:
            return []
        out = [self.secrets[node]]
        old = self.previous.get(node)
        if old and now <= old[1]:
            out.append(old[0])
        return out

    def revoke(self, node: str) -> bool:
        if node not in self.secrets:
            return False
        self.revoked.add(node)
        return True

    def _reject(self, now: float, node: str, reason: str):
        self.rejected.append((now, node, reason))
        return False, reason, None

    def accept(self, wire: dict, now: float):
        """Returns (accepted, reason, message). Every rejection is remembered as evidence."""
        try:
            w = NodeWire.model_validate(wire)
        except ValidationError:
            return self._reject(now, str(wire.get("n", "?"))[:16] if isinstance(wire, dict) else "?", "malformed")
        if w.n not in self.secrets:
            return self._reject(now, w.n, "unknown_node")
        if w.n in self.revoked:
            return self._reject(now, w.n, "revoked_node")
        if not any(hmac.compare_digest(sign(s, w), w.sig) for s in self.candidates(w.n, now)):
            return self._reject(now, w.n, "bad_signature")
        st = self.nodes[w.n]
        if (w.b, w.s) <= (st.last_boot, st.last_seq):
            return self._reject(now, w.n, "replay")
        if abs(now - w.t / 1000.0) > self.max_skew_s:
            return self._reject(now, w.n, "stale_timestamp")
        msg = message_from_wire(w, received_t=now)
        prev = st.last_msg
        st.last_boot, st.last_seq = w.b, w.s
        st.last_msg = msg
        st.last_seen_t = now
        if st.first_seen_t is None:
            st.first_seen_t = now
        if prev is None or prev.state != msg.state:
            st.state_since = msg.ts
            st.events.append((msg.ts, msg.state, msg.confidence))
        return True, "ok", msg

    def accept_backfill(self, env: dict, now: float):
        """Buffered events from a node that was offline. Returns (accepted, reason, info).

        Rules: the envelope is signed over the node id, the first and last event counter, the count and the number of events the node
        had to drop; every record carries its own signature, made when the event happened; nothing older than a week, nothing from
        the future, no (boot, sequence) seen before, and the counters must rise. The whole batch is taken or none of it. A batch that was
        already accepted (a retry after a lost reply) is answered with the same acknowledgement and applies nothing twice."""
        try:
            n, recs, lost, sig = str(env["n"]), list(env["r"]), int(env["lost"]), str(env["sig"])
            ecs = [int(r["ec"]) for r in recs]
            wires = [NodeWire.model_validate(r["w"]) for r in recs]
        except (KeyError, TypeError, ValueError, ValidationError):
            return self._reject(now, "?", "backfill_malformed")
        if n not in self.secrets:
            return self._reject(now, n[:16], "unknown_node")
        if n in self.revoked:
            return self._reject(now, n, "revoked_node")
        keys = self.candidates(n, now)
        if not (1 <= len(recs) <= BACKFILL_MAX) or lost < 0 or any(b <= a for a, b in zip(ecs, ecs[1:])) or ecs[0] < 0:
            return self._reject(now, n, "backfill_malformed")
        if not any(hmac.compare_digest(sign_backfill(k, n, ecs[0], ecs[-1], len(recs), lost), sig) for k in keys):
            return self._reject(now, n, "backfill_bad_signature")
        st = self.nodes[n]
        fresh: list[tuple[int, NodeWire]] = []
        prev_bs = None
        for ec, w in zip(ecs, wires):
            if w.n != n or not any(hmac.compare_digest(sign(k, w), w.sig) for k in keys):
                return self._reject(now, n, "backfill_bad_signature")
            if w.t / 1000.0 > now + self.max_skew_s or now - w.t / 1000.0 > BACKFILL_MAX_AGE_S:
                return self._reject(now, n, "backfill_bad_time")
            if prev_bs is not None and (w.b, w.s) <= prev_bs:
                return self._reject(now, n, "backfill_order")
            prev_bs = (w.b, w.s)
            if ec <= st.backfill_ec:
                continue                                              # already accepted earlier
            if (w.b, w.s) in st.seen_bs:
                return self._reject(now, n, "backfill_replay")
            fresh.append((ec, w))
        msgs = []
        for _ec, w in fresh:
            st.seen_bs.add((w.b, w.s))
            msgs.append(message_from_wire(w, received_t=now))
        if len(st.seen_bs) > 20000:
            st.seen_bs.clear()
        st.backfill_ec = max(st.backfill_ec, ecs[-1])
        return True, "ok", {"messages": msgs, "lost": lost, "acked_ec": st.backfill_ec, "duplicates": len(recs) - len(fresh)}

    def latest(self, node_id: str) -> Optional[NodeMessage]:
        st = self.nodes.get(node_id)
        return st.last_msg if st else None

    def silent(self, node_id: str, now: float) -> bool:
        """A node that has gone quiet is itself evidence: trust can't be green."""
        st = self.nodes.get(node_id)
        if st is None or st.last_seen_t is None:
            return True
        return (now - st.last_seen_t) > 3 * self.heartbeat_interval_s

    def rejected_recent(self, now: float, window_s: float) -> list[tuple[float, str, str]]:
        return [r for r in self.rejected if now - r[0] <= window_s]


# ---- buffered events sent after the node was offline
def backfill_canonical(node: str, first_ec: int, last_ec: int, count: int, lost: int) -> str:
    return f"BF|{node}|{first_ec}|{last_ec}|{count}|{lost}"


def sign_backfill(secret: bytes, node: str, first_ec: int, last_ec: int, count: int, lost: int) -> str:
    return hmac.new(secret, backfill_canonical(node, first_ec, last_ec, count, lost).encode("ascii"), hashlib.sha256).hexdigest()


# ---- signed time for the node's clock
def time_canonical(node: str, nonce: str, t_ms: int) -> str:
    return f"TIME|{node}|{nonce}|{t_ms}"


def sign_time(secret: bytes, node: str, nonce: str, t_ms: int) -> str:
    return hmac.new(secret, time_canonical(node, nonce, t_ms).encode("ascii"), hashlib.sha256).hexdigest()


def verify_time(secret: bytes, node: str, nonce: str, t_ms: int, sig: str) -> bool:
    """What the node runs on the reply: the signature must cover the nonce the node itself just chose, so a
    recorded reply from an earlier request (or a forger without the secret) cannot set the node's clock."""
    return hmac.compare_digest(sign_time(secret, node, nonce, t_ms), sig)
