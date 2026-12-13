"""Passive RX-only Modbus RTU serial eavesdropper.

Reads existing master/slave traffic on an RS-485 or RS-232 serial bus (with the
adapter's TX line physically disconnected) so legacy rural PLCs such as SLC500
or MicroLogix panels need zero ladder-logic edits and zero spare ports.

Read-only by construction: there is no transmit method, no write function-code
handler, and all write frames (FC 5, 6, 15, 16, etc.) are ignored.
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Any, Optional

from ..schemas import ScadaSnapshot
from .base import AdapterError
from .modbus import READ_CODES, _WIDTH, _decode

WRITE_CODES = frozenset({5, 6, 15, 16, 22, 23})


def crc16_modbus(data: bytes) -> int:
    """Standard Modbus RTU CRC-16 (polynomial 0xA001, initial value 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
    return crc & 0xFFFF


def verify_crc16(frame: bytes) -> bool:
    """Return True if *frame* is at least 4 bytes long and ends with a valid little-endian CRC-16."""
    if len(frame) < 4:
        return False
    expected = crc16_modbus(frame[:-2])
    actual = struct.unpack("<H", frame[-2:])[0]
    return actual == expected


def build_rtu_frame(payload: bytes) -> bytes:
    """Append the little-endian Modbus RTU CRC-16 to *payload* (used for tests and offline replay)."""
    return payload + struct.pack("<H", crc16_modbus(payload))


class ModbusRtuPassiveParser:
    """Pairs overheard Modbus RTU master read requests (FC 1-4) with slave replies.

    Uses the same register ``map`` structure as :class:`ModbusAdapter` so one plant
    configuration works for both active Modbus TCP and passive RS-485 eavesdropping.
    """

    def __init__(self, unit: int, register_map: dict[str, Any], *, pair_timeout_s: float = 2.0):
        if not (1 <= int(unit) <= 247):
            raise AdapterError(f"Modbus RTU unit id must be 1..247, got {unit!r}")
        self.unit = int(unit)
        self.map = register_map
        self.pair_timeout_s = float(pair_timeout_s)

        # Pending master read request: (fc, start_addr, count, ts)
        self._pending: Optional[tuple[int, int, int, float]] = None
        # Last observed values keyed by (fc, addr): 0/1 for FC 1/2, uint16 for FC 3/4
        self._values: dict[tuple[int, int], int] = {}
        self._mapped_keys = self._collect_mapped_keys(register_map)
        self._buf = bytearray()

        # Diagnostic counters
        self.frames_parsed = 0
        self.snapshots_emitted = 0
        self.corrupt_frames = 0
        self.ignored_write_frames = 0
        self.other_unit_frames = 0

    @staticmethod
    def _collect_mapped_keys(m: dict[str, Any]) -> set[tuple[int, int]]:
        keys: set[tuple[int, int]] = set()

        def add_spec(spec: dict[str, Any]) -> None:
            fc = int(spec["fc"])
            addr = int(spec["addr"])
            width = 1 if fc in (1, 2) else _WIDTH.get(spec.get("type", "int16"), 1)
            for i in range(width):
                keys.add((fc, addr + i))

        for field in ("tank_level_ft", "pressure_psi", "demand_gpm"):
            if field in m:
                add_spec(m[field])
        for spec in (m.get("pumps") or {}).values():
            if "status" in spec:
                add_spec(spec["status"])
            if "flow_gpm" in spec:
                add_spec(spec["flow_gpm"])
        return keys

    @staticmethod
    def _expected_response_bytes(fc: int, count: int) -> int:
        if fc in (1, 2):
            return (count + 7) // 8
        return count * 2

    def _matches_pending_response(self, frame: bytes, now: float) -> bool:
        if self._pending is None:
            return False
        p_fc, _p_addr, p_cnt, p_ts = self._pending
        if now - p_ts > self.pair_timeout_s:
            self._pending = None
            return False
        if len(frame) < 5 or frame[1] != p_fc:
            return False
        byte_count = frame[2]
        return byte_count == self._expected_response_bytes(p_fc, p_cnt) and len(frame) == 5 + byte_count

    def feed_frame(self, frame: bytes, now: float) -> Optional[ScadaSnapshot]:
        """Process one complete RTU frame. Returns a ScadaSnapshot when a mapped value updates."""
        if not verify_crc16(frame):
            self.corrupt_frames += 1
            return None

        unit, fc = frame[0], frame[1]
        if unit != self.unit:
            self.other_unit_frames += 1
            return None

        # Exception reply (high bit set): clear pending request and ignore.
        if fc & 0x80:
            self._pending = None
            self.frames_parsed += 1
            return None

        # Write or unsupported function codes: strictly ignored, never acted on.
        if fc not in READ_CODES:
            self.ignored_write_frames += 1
            self._pending = None
            return None

        self.frames_parsed += 1

        # Check matching slave response first (disambiguates 8-byte FC 1/2 replies with byte_count=3).
        if self._matches_pending_response(frame, now) and self._pending is not None:
            p_fc, p_addr, p_cnt, _ = self._pending
            self._pending = None
            data = frame[3:-2]
            updated_mapped = False
            if p_fc in (1, 2):
                for i in range(p_cnt):
                    bit = (data[i // 8] >> (i % 8)) & 1
                    key = (p_fc, p_addr + i)
                    self._values[key] = bit
                    if key in self._mapped_keys:
                        updated_mapped = True
            else:
                regs = struct.unpack(f">{p_cnt}H", data)
                for i, val in enumerate(regs):
                    key = (p_fc, p_addr + i)
                    self._values[key] = val
                    if key in self._mapped_keys:
                        updated_mapped = True
            if updated_mapped:
                snap = self._build_snapshot(now)
                if snap is not None:
                    self.snapshots_emitted += 1
                    return snap
            return None

        # Master read request is always 8 bytes: [unit][fc][addr:2][count:2][crc:2].
        if len(frame) == 8:
            addr, count = struct.unpack(">HH", frame[2:6])
            max_count = 2000 if fc in (1, 2) else 125
            if 1 <= count <= max_count:
                self._pending = (fc, addr, count, now)
                return None

        self._pending = None
        return None

    def feed_stream(self, chunk: bytes, now: float) -> list[ScadaSnapshot]:
        """Extract complete CRC-validated RTU frames from a raw byte stream chunk."""
        if not chunk:
            return []
        self._buf.extend(chunk)
        snapshots: list[ScadaSnapshot] = []

        while len(self._buf) >= 4:
            matched_len = self._find_frame_len_at_head(now)
            if matched_len is not None:
                frame = bytes(self._buf[:matched_len])
                del self._buf[:matched_len]
                snap = self.feed_frame(frame, now)
                if snap is not None:
                    snapshots.append(snap)
            else:
                # Could still be an incomplete frame at the tail if short; wait if <= 256 bytes and plausible header.
                if len(self._buf) < 256 and self._could_be_partial(now):
                    break
                self.corrupt_frames += 1
                del self._buf[0]
        return snapshots

    def _could_be_partial(self, now: float) -> bool:
        buf = self._buf
        unit, fc = buf[0], buf[1]
        if unit != self.unit:
            return False
        if self._pending is not None and now - self._pending[3] <= self.pair_timeout_s:
            p_fc, _, p_cnt, _ = self._pending
            if fc == p_fc:
                want_len = 5 + self._expected_response_bytes(p_fc, p_cnt)
                if len(buf) < want_len:
                    return True
        if fc in READ_CODES and len(buf) < 8:
            return True
        if fc in (5, 6) and len(buf) < 8:
            return True
        if fc in (15, 16) and (len(buf) < 7 or len(buf) < 9 + buf[6]):
            return True
        if (fc & 0x80) and len(buf) < 5:
            return True
        return False

    def _find_frame_len_at_head(self, now: float) -> Optional[int]:
        buf = self._buf
        n = len(buf)
        unit, fc = buf[0], buf[1]

        candidates: list[int] = []
        # Pending slave response length takes precedence for our unit.
        if unit == self.unit and self._pending is not None and now - self._pending[3] <= self.pair_timeout_s:
            p_fc, _, p_cnt, _ = self._pending
            if fc == p_fc and n >= 3:
                want_len = 5 + self._expected_response_bytes(p_fc, p_cnt)
                if buf[2] == self._expected_response_bytes(p_fc, p_cnt) and n >= want_len:
                    candidates.append(want_len)

        # Standard 8-byte master read request or single write request/reply.
        if n >= 8 and fc in (1, 2, 3, 4, 5, 6, 15, 16):
            candidates.append(8)

        # Multi-write request: [unit][fc][addr:2][qty:2][byte_count:1][data:byte_count][crc:2].
        if n >= 9 and fc in (15, 16):
            multi_len = 9 + buf[6]
            if n >= multi_len:
                candidates.append(multi_len)

        # Exception reply: 5 bytes.
        if n >= 5 and (fc & 0x80):
            candidates.append(5)

        # Generic read reply (e.g. another unit or un-paired slave reply).
        if n >= 5 and fc in READ_CODES:
            resp_len = 5 + buf[2]
            if resp_len <= n and resp_len not in candidates:
                candidates.append(resp_len)

        for ln in candidates:
            if verify_crc16(bytes(buf[:ln])):
                return ln
        return None

    def _read_spec(self, spec: dict[str, Any]) -> Optional[float]:
        fc = int(spec["fc"])
        addr = int(spec["addr"])
        if fc in (1, 2):
            val = self._values.get((fc, addr))
            return None if val is None else float(val)
        typ = spec.get("type", "int16")
        width = _WIDTH.get(typ, 1)
        regs = [self._values.get((fc, addr + i)) for i in range(width)]
        if any(r is None for r in regs):
            return None
        return _decode([int(r) for r in regs], typ) * float(spec.get("scale", 1.0)) + float(spec.get("offset", 0.0))

    def _build_snapshot(self, now: float) -> Optional[ScadaSnapshot]:
        m = self.map
        pump_status: dict[str, Optional[bool]] = {}
        pump_flow: dict[str, float] = {}
        for pid, spec in (m.get("pumps") or {}).items():
            if "status" in spec:
                v = self._read_spec(spec["status"])
                if v is not None:
                    pump_status[pid] = bool(v)
            if "flow_gpm" in spec:
                v = self._read_spec(spec["flow_gpm"])
                if v is not None:
                    pump_flow[pid] = max(0.0, v)
        kw: dict[str, float] = {}
        for field in ("tank_level_ft", "pressure_psi", "demand_gpm"):
            if field in m:
                v = self._read_spec(m[field])
                if v is not None:
                    kw[field] = v
        if not pump_status and not pump_flow and not kw:
            return None
        return ScadaSnapshot(t=now, pump_status=pump_status, pump_flow_gpm=pump_flow, **kw)


class ModbusRtuPassiveAdapter:
    """Read-only adapter feeding HydroWitness from a passive RS-485 capture file or serial RX line.

    Config example::

        {"type": "modbus_rtu_passive", "unit": 1, "capture_path": "rtu_tap.bin", "map": {...}}

    Or with an RX-only serial device (requires optional ``pyserial``)::

        {"type": "modbus_rtu_passive", "unit": 1, "port": "/dev/ttyUSB0", "baudrate": 9600, "map": {...}}
    """

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        if "map" not in cfg:
            raise AdapterError("modbus_rtu_passive config requires 'map'")
        self.parser = ModbusRtuPassiveParser(
            int(cfg.get("unit", 1)),
            cfg["map"],
            pair_timeout_s=float(cfg.get("pair_timeout_s", 2.0)),
        )
        self._capture_path: Optional[Path] = Path(cfg["capture_path"]) if "capture_path" in cfg else None
        self._port_name: Optional[str] = cfg.get("port")
        if self._capture_path is None and not self._port_name:
            raise AdapterError("modbus_rtu_passive config requires 'capture_path' or 'port'")
        self._offset = 0
        self._serial: Any = None

    def _read_bytes(self) -> bytes:
        if self._capture_path is not None:
            try:
                data = self._capture_path.read_bytes()
            except OSError as e:
                raise AdapterError(f"cannot read RTU capture {self._capture_path}: {e}") from e
            if len(data) < self._offset:
                self._offset = 0
            chunk = data[self._offset:]
            self._offset = len(data)
            return chunk

        if self._port_name is None:
            raise AdapterError("modbus_rtu_passive has no serial port configured")
        if self._serial is None:
            try:
                import serial  # type: ignore
            except ImportError as e:
                raise AdapterError("serial port listening requires optional package 'pyserial'") from e
            try:
                self._serial = serial.Serial(
                    port=self._port_name,
                    baudrate=int(self.cfg.get("baudrate", 9600)),
                    bytesize=int(self.cfg.get("bytesize", 8)),
                    parity=str(self.cfg.get("parity", "N")),
                    stopbits=int(self.cfg.get("stopbits", 1)),
                    timeout=float(self.cfg.get("timeout", 0.5)),
                    write_timeout=0,
                )
            except OSError as e:
                raise AdapterError(f"cannot open serial port {self._port_name}: {e}") from e
        try:
            waiting = getattr(self._serial, "in_waiting", 0)
            return bytes(self._serial.read(max(1, int(waiting))))
        except OSError as e:
            self.close()
            raise AdapterError(f"serial read failed on {self._port_name}: {e}") from e

    def read(self, now: float) -> list[ScadaSnapshot]:
        """Read any newly captured bytes passively and return parsed SCADA snapshots."""
        chunk = self._read_bytes()
        if not chunk:
            return []
        return self.parser.feed_stream(chunk, now)

    def close(self) -> None:
        if self._serial is not None:
            try:
                self._serial.close()
            finally:
                self._serial = None
