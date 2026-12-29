"""Strictly read-only IEEE 1815 DNP3 passive outstation-response decoder.

Built directly from municipal water PLC integrator feedback (SCADAPack / Micro800 lift
and booster stations). Decodes overheard DNP3 Data Link frames carrying Application
Layer Read Responses (FC 0x81) or Unsolicited Responses (FC 0x82) for Group 1 Binary
Inputs (pump states) and Group 30 Analog Inputs (tank level, pressure, flow, demand).

Read-only by construction:
  - Zero transmit / write / select / operate methods.
  - Hard-ignores every control and write function code (WRITE 0x02, SELECT 0x03,
    OPERATE 0x04, DIRECT_OPERATE 0x05, DIRECT_OPERATE_NR 0x06, COLD_RESTART 0x0D,
    WARM_RESTART 0x0E).
  - Standard library only; genuine IEEE 1815 CRC-16 (polynomial 0x3D65 / reflected 0xA6BC).
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Any, Optional

from ..schemas import ScadaSnapshot
from .base import AdapterError

DNP3_START = b"\x05\x64"
DNP3_READ_RESPONSES = frozenset({0x81, 0x82})  # RESPONSE, UNSOLICITED_RESPONSE
DNP3_CONTROL_CODES = frozenset({0x02, 0x03, 0x04, 0x05, 0x06, 0x0D, 0x0E})


def crc16_dnp3(data: bytes) -> int:
    """IEEE 1815 DNP3 CRC-16 (reflected polynomial 0xA6BC, init 0x0000, final XOR 0xFFFF)."""
    crc = 0x0000
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA6BC
            else:
                crc >>= 1
    return (crc ^ 0xFFFF) & 0xFFFF


def verify_dnp3_block(block_with_crc: bytes) -> bool:
    """Return True when a DNP3 header or payload block ends with its valid little-endian CRC-16."""
    if len(block_with_crc) < 3:
        return False
    expected = crc16_dnp3(block_with_crc[:-2])
    actual = struct.unpack("<H", block_with_crc[-2:])[0]
    return actual == expected


def build_dnp3_frame(
    *,
    src: int,
    dst: int,
    ctrl: int,
    user_data: bytes,
) -> bytes:
    """Build a genuine IEEE 1815 DNP3 Data Link frame with per-block CRCs (for tests/replay)."""
    length = 5 + len(user_data)
    if length > 255:
        raise ValueError("DNP3 Data Link frame length cannot exceed 255")
    hdr = struct.pack("<2sBBHH", DNP3_START, length, ctrl & 0xFF, dst & 0xFFFF, src & 0xFFFF)
    out = bytearray(hdr)
    out += struct.pack("<H", crc16_dnp3(hdr))
    for off in range(0, len(user_data), 16):
        chunk = user_data[off : off + 16]
        out += chunk
        out += struct.pack("<H", crc16_dnp3(chunk))
    return bytes(out)


def _strip_dnp3_payload(frame: bytes) -> Optional[tuple[int, int, int, bytes]]:
    """Validate Data Link header and every 16-byte block CRC; return (ctrl, dst, src, payload)."""
    if len(frame) < 10 or frame[:2] != DNP3_START:
        return None
    if not verify_dnp3_block(frame[:10]):
        return None
    length = frame[2]
    if length < 5:
        return None
    ctrl = frame[3]
    dst, src = struct.unpack("<HH", frame[4:8])
    user_len = length - 5
    pos = 10
    payload = bytearray()
    rem = user_len
    while rem > 0:
        chunk_len = min(16, rem)
        if pos + chunk_len + 2 > len(frame):
            return None
        block = frame[pos : pos + chunk_len + 2]
        if not verify_dnp3_block(block):
            return None
        payload += block[:-2]
        pos += chunk_len + 2
        rem -= chunk_len
    if pos != len(frame):
        return None
    return ctrl, dst, src, bytes(payload)


class Dnp3PassiveParser:
    """Passively decodes overheard IEEE 1815 DNP3 outstation responses into ScadaSnapshots.

    Map example:
      {
        "tank_level_ft": {"group": 30, "index": 0, "scale": 0.01},
        "pressure_psi":  {"group": 30, "index": 1, "scale": 0.1},
        "demand_gpm":    {"group": 30, "index": 2, "scale": 1.0},
        "pumps": {
          "P1": {"status": {"group": 1, "index": 0}, "flow_gpm": {"group": 30, "index": 3}}
        }
      }
    """

    def __init__(self, outstation_addr: int, point_map: dict[str, Any]):
        if not (0 <= int(outstation_addr) <= 65519):
            raise AdapterError(f"DNP3 outstation address out of range: {outstation_addr!r}")
        self.outstation_addr = int(outstation_addr)
        self.map = point_map
        self._binaries: dict[int, bool] = {}
        self._analogs: dict[int, float] = {}

        self.frames_parsed = 0
        self.snapshots_emitted = 0
        self.corrupt_frames = 0
        self.ignored_control_frames = 0
        self.other_station_frames = 0

    def _parse_objects(self, app_data: bytes) -> bool:
        """Parse Group 1 (Binary Input) and Group 30 (Analog Input) objects with 1-byte start/stop range."""
        pos = 0
        updated = False
        n = len(app_data)
        while pos + 3 <= n:
            group = app_data[pos]
            var = app_data[pos + 1]
            qual = app_data[pos + 2]
            pos += 3
            if qual == 0x00:  # 1-byte start, 1-byte stop index
                if pos + 2 > n:
                    break
                start_idx, stop_idx = app_data[pos], app_data[pos + 1]
                pos += 2
            elif qual == 0x01:  # 2-byte start, 2-byte stop index
                if pos + 4 > n:
                    break
                start_idx, stop_idx = struct.unpack("<HH", app_data[pos : pos + 4])
                pos += 4
            else:
                break
            if stop_idx < start_idx:
                break
            count = stop_idx - start_idx + 1

            if group == 1 and var == 1:  # Packed binary inputs
                nbytes = (count + 7) // 8
                if pos + nbytes > n:
                    break
                raw = app_data[pos : pos + nbytes]
                pos += nbytes
                for i in range(count):
                    self._binaries[start_idx + i] = bool((raw[i // 8] >> (i % 8)) & 1)
                    updated = True
            elif group == 1 and var == 2:  # Binary inputs with flags (1 byte each; bit 7 = state)
                if pos + count > n:
                    break
                for i in range(count):
                    self._binaries[start_idx + i] = bool(app_data[pos + i] & 0x80)
                    updated = True
                pos += count
            elif group == 30 and var == 1:  # 32-bit int analog with 1-byte flag (5 bytes)
                if pos + count * 5 > n:
                    break
                for i in range(count):
                    _flg, val = struct.unpack("<Bi", app_data[pos : pos + 5])
                    pos += 5
                    self._analogs[start_idx + i] = float(val)
                    updated = True
            elif group == 30 and var == 2:  # 16-bit int analog with 1-byte flag (3 bytes)
                if pos + count * 3 > n:
                    break
                for i in range(count):
                    _flg, val = struct.unpack("<Bh", app_data[pos : pos + 3])
                    pos += 3
                    self._analogs[start_idx + i] = float(val)
                    updated = True
            elif group == 30 and var == 3:  # 32-bit int analog without flag (4 bytes)
                if pos + count * 4 > n:
                    break
                for i in range(count):
                    val = struct.unpack("<i", app_data[pos : pos + 4])[0]
                    pos += 4
                    self._analogs[start_idx + i] = float(val)
                    updated = True
            elif group == 30 and var == 4:  # 16-bit int analog without flag (2 bytes)
                if pos + count * 2 > n:
                    break
                for i in range(count):
                    val = struct.unpack("<h", app_data[pos : pos + 2])[0]
                    pos += 2
                    self._analogs[start_idx + i] = float(val)
                    updated = True
            elif group == 30 and var == 5:  # 32-bit float analog with 1-byte flag (5 bytes)
                if pos + count * 5 > n:
                    break
                for i in range(count):
                    _flg, val = struct.unpack("<Bf", app_data[pos : pos + 5])
                    pos += 5
                    self._analogs[start_idx + i] = float(val)
                    updated = True
            else:
                break
        return updated

    def _read_spec(self, spec: dict[str, Any]) -> Optional[float | bool]:
        grp = int(spec["group"])
        idx = int(spec["index"])
        if grp == 1:
            return self._binaries.get(idx)
        if grp == 30:
            v = self._analogs.get(idx)
            if v is None:
                return None
            return v * float(spec.get("scale", 1.0)) + float(spec.get("offset", 0.0))
        return None

    def _build_snapshot(self, now: float) -> Optional[ScadaSnapshot]:
        m = self.map
        kw: dict[str, Any] = {}
        for field in ("tank_level_ft", "pressure_psi", "demand_gpm"):
            if field in m:
                v = self._read_spec(m[field])
                if v is not None:
                    kw[field] = float(v)
        pump_status: dict[str, bool | None] = {}
        pump_flow: dict[str, float] = {}
        for pid, spec in (m.get("pumps") or {}).items():
            if "status" in spec:
                sv = self._read_spec(spec["status"])
                if sv is not None:
                    pump_status[pid] = bool(sv)
            if "flow_gpm" in spec:
                fv = self._read_spec(spec["flow_gpm"])
                if fv is not None:
                    pump_flow[pid] = max(0.0, float(fv))
        if not kw and not pump_status and not pump_flow:
            return None
        return ScadaSnapshot(t=now, pump_status=pump_status, pump_flow_gpm=pump_flow, **kw)

    def feed_frame(self, frame: bytes, now: float) -> Optional[ScadaSnapshot]:
        """Decode one complete DNP3 Data Link frame (single-fragment FIN+FIR responses)."""
        stripped = _strip_dnp3_payload(frame)
        if stripped is None:
            self.corrupt_frames += 1
            return None
        _ctrl, _dst, src, payload = stripped
        # Transport (1 byte: FIN=0x80 | FIR=0x40) + App control (1 byte) + App FC (1 byte)
        if len(payload) < 3:
            self.corrupt_frames += 1
            return None
        app_fc = payload[2]
        if app_fc in DNP3_CONTROL_CODES:
            self.ignored_control_frames += 1
            return None
        if src != self.outstation_addr:
            self.other_station_frames += 1
            return None
        if app_fc not in DNP3_READ_RESPONSES:
            return None
        # Response frames have 2-byte IIN after FC (payload[3:5]); objects start at payload[5:]
        if len(payload) < 5:
            self.corrupt_frames += 1
            return None
        self.frames_parsed += 1
        if not self._parse_objects(payload[5:]):
            return None
        snap = self._build_snapshot(now)
        if snap is not None:
            self.snapshots_emitted += 1
        return snap


class Dnp3PassiveAdapter:
    """File-capture or passive-stream adapter for strictly read-only DNP3 outstation decoding."""

    def __init__(self, cfg: dict[str, Any]):
        if "map" not in cfg or not isinstance(cfg["map"], dict):
            raise AdapterError("dnp3_passive requires a point 'map'")
        self.cfg = cfg
        self.parser = Dnp3PassiveParser(int(cfg.get("outstation", 10)), cfg["map"])
        self._capture_path = Path(cfg["capture_file"]) if cfg.get("capture_file") else None
        self._file_pos = 0
        self._partial = ""
        self.truncation_resets = 0

    def read(self, now: float) -> list[ScadaSnapshot]:
        if self._capture_path is None:
            raise AdapterError("dnp3_passive needs 'capture_file' (hex lines of captured DNP3 frames)")
        if not self._capture_path.is_file():
            raise AdapterError(f"DNP3 capture file not found: {self._capture_path}")
        raw = self._capture_path.read_text(encoding="utf-8")
        if len(raw) < self._file_pos:
            # Capture file was rotated or truncated: reset cleanly from the beginning.
            self._file_pos = 0
            self._partial = ""
            self.truncation_resets += 1
        if self._file_pos >= len(raw):
            return []
        chunk = self._partial + raw[self._file_pos :]
        self._file_pos = len(raw)
        if "\n" not in chunk:
            self._partial = chunk
            return []
        last_nl = chunk.rfind("\n")
        complete, self._partial = chunk[:last_nl], chunk[last_nl + 1 :]
        out: list[ScadaSnapshot] = []
        for line in complete.splitlines():
            h = line.strip().replace(" ", "")
            if not h or h.startswith("#"):
                continue
            try:
                frame = bytes.fromhex(h)
            except ValueError:
                self.parser.corrupt_frames += 1
                continue
            snap = self.parser.feed_frame(frame, now)
            if snap is not None:
                out.append(snap)
        return out
