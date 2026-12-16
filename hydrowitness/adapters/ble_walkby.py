"""Strictly read-only BLE passive walk-by beacon decoder and HMAC-SHA256 verifier.

Pairs byte-for-byte with firmware/witness_node/hw_beacon.h so an operator walking within
20-30 ft of a pump station with full hands can pull authenticated Witness Node status
without physically tapping the box, pairing over Bluetooth, or relying on Wi-Fi.

Read-only by construction: listens only to non-connectable BLE manufacturer advertisements.
"""
from __future__ import annotations

import hashlib
import hmac
import struct
from dataclasses import dataclass
from typing import Optional

BEACON_LEN = 26
BEACON_VERSION = 1
_STATE_MAP = {0: "U", 1: "R", 2: "S", 3: "T"}
_REV_STATE = {v: k for k, v in _STATE_MAP.items()}


@dataclass(frozen=True)
class WalkByReading:
    node_id: str
    boot: int
    seq: int
    state: str
    confidence: int
    acc_state: str
    mic_state: str
    mains_ok: bool
    offline: bool
    rssi_dbm: Optional[int] = None


def encode_walkby_beacon(
    secret: bytes,
    *,
    node_id: str,
    boot: int,
    seq: int,
    state: str,
    confidence: int,
    acc_state: str,
    mic_state: str,
    mains_ok: bool,
    offline: bool,
) -> bytes:
    """Encode a 26-byte authenticated BLE manufacturer-data payload (matches hw_beacon.h)."""
    nid_raw = node_id.encode("ascii")[:4].ljust(4, b"\x00")
    flags = (
        (_REV_STATE.get(state, 0) & 0x03)
        | ((_REV_STATE.get(acc_state, 0) & 0x03) << 2)
        | ((_REV_STATE.get(mic_state, 0) & 0x03) << 4)
        | (0x40 if mains_ok else 0x00)
        | (0x80 if offline else 0x00)
    )
    conf = max(0, min(1000, int(confidence)))
    body = struct.pack(">2sB4sBHHI", b"HW", BEACON_VERSION, nid_raw, flags, conf, int(boot) & 0xFFFF, int(seq) & 0xFFFFFFFF)
    tag = hmac.new(secret, body, hashlib.sha256).digest()[:8]
    return b"\xff\xff" + body + tag


def decode_walkby_beacon(
    payload: bytes,
    secrets: dict[str, bytes],
    *,
    rssi_dbm: Optional[int] = None,
) -> tuple[bool, str, Optional[WalkByReading]]:
    """Verify and decode one 26-byte BLE walk-by advertisement payload."""
    if len(payload) != BEACON_LEN:
        return False, "bad_length", None
    if payload[:2] != b"\xff\xff" or payload[2:4] != b"HW":
        return False, "bad_magic", None
    version = payload[4]
    if version != BEACON_VERSION:
        return False, "unsupported_version", None
    node_id = payload[5:9].rstrip(b"\x00").decode("ascii", errors="replace")
    secret = secrets.get(node_id)
    if secret is None:
        return False, "unknown_node", None
    expected_tag = hmac.new(secret, payload[2:18], hashlib.sha256).digest()[:8]
    if not hmac.compare_digest(payload[18:26], expected_tag):
        return False, "bad_signature", None
    flags, conf, boot, seq = struct.unpack(">BHHI", payload[9:18])
    reading = WalkByReading(
        node_id=node_id,
        boot=boot,
        seq=seq,
        state=_STATE_MAP[flags & 0x03],
        confidence=conf,
        acc_state=_STATE_MAP[(flags >> 2) & 0x03],
        mic_state=_STATE_MAP[(flags >> 4) & 0x03],
        mains_ok=bool(flags & 0x40),
        offline=bool(flags & 0x80),
        rssi_dbm=rssi_dbm,
    )
    return True, "ok", reading


class WalkByReceiver:
    """Stateful anti-replay receiver for passive BLE walk-by collection."""

    def __init__(self, secrets: dict[str, bytes]):
        self._secrets = dict(secrets)
        self._seen: dict[str, tuple[int, int]] = {}
        self.accepted = 0
        self.rejected = 0

    def ingest(self, payload: bytes, *, rssi_dbm: Optional[int] = None) -> tuple[bool, str, Optional[WalkByReading]]:
        ok, reason, reading = decode_walkby_beacon(payload, self._secrets, rssi_dbm=rssi_dbm)
        if not ok or reading is None:
            self.rejected += 1
            return False, reason, None
        prev = self._seen.get(reading.node_id)
        cur = (reading.boot, reading.seq)
        if prev is not None and cur <= prev:
            self.rejected += 1
            return False, "replay", None
        self._seen[reading.node_id] = cur
        self.accepted += 1
        return True, "ok", reading
