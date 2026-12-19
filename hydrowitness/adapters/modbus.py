"""Modbus TCP, read-only. Only function codes 1 to 4 exist in this client (read coils, discrete inputs, holding and input registers)."""
from __future__ import annotations

import socket
import struct
from typing import Any

from ..schemas import ScadaSnapshot
from .base import AdapterError

READ_CODES = (1, 2, 3, 4)


class ModbusClient:
    def __init__(self, host: str, port: int = 502, unit: int = 1, timeout: float = 3.0):
        self.host, self.port, self.unit, self.timeout = host, port, unit, timeout
        self._sock: socket.socket | None = None
        self._tid = 0

    def _connect(self) -> socket.socket:
        if self._sock is None:
            try:
                self._sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
            except OSError as e:
                raise AdapterError(f"cannot connect to Modbus {self.host}:{self.port}: {e}") from e
        return self._sock

    def close(self) -> None:
        if self._sock is not None:
            self._sock.close()
            self._sock = None

    def _recv(self, n: int) -> bytes:
        s, buf = self._connect(), b""
        while len(buf) < n:
            chunk = s.recv(n - len(buf))
            if not chunk:
                self.close()
                raise AdapterError("Modbus connection closed")
            buf += chunk
        return buf

    def read(self, fc: int, addr: int, count: int = 1) -> list[int]:
        """Returns register values (fc 3, 4) or 0/1 bits (fc 1, 2)."""
        if fc not in READ_CODES:
            raise ValueError(f"function code {fc} is not a read; this client never writes")
        if not (0 <= addr <= 0xFFFF and 1 <= count <= 125):
            raise ValueError("address or count out of range")
        self._tid = (self._tid + 1) & 0xFFFF
        pdu = struct.pack(">BHH", fc, addr, count)
        try:
            self._connect().sendall(struct.pack(">HHHB", self._tid, 0, len(pdu) + 1, self.unit) + pdu)
            tid, proto, length, unit = struct.unpack(">HHHB", self._recv(7))
            body = self._recv(length - 1)
        except (OSError, struct.error) as e:
            self.close()
            raise AdapterError(f"Modbus read failed: {e}") from e
        if tid != self._tid or proto != 0:
            self.close()
            raise AdapterError("Modbus reply does not match the request")
        if body[0] == fc | 0x80:
            raise AdapterError(f"Modbus exception {body[1] if len(body) > 1 else '?'} for function {fc} at {addr}")
        if body[0] != fc:
            raise AdapterError("Modbus reply has the wrong function code")
        data = body[2:2 + body[1]]
        if fc in (1, 2):
            return [(data[i // 8] >> (i % 8)) & 1 for i in range(count)]
        return list(struct.unpack(f">{count}H", data[:count * 2]))


def _decode(regs: list[int], typ: str) -> float:
    raw = b"".join(struct.pack(">H", r) for r in regs)
    if typ == "uint16":
        return float(regs[0])
    if typ == "int16":
        return float(struct.unpack(">h", raw[:2])[0])
    if typ == "uint32":
        return float(struct.unpack(">I", raw[:4])[0])
    if typ == "int32":
        return float(struct.unpack(">i", raw[:4])[0])
    if typ == "float32":
        return float(struct.unpack(">f", raw[:4])[0])
    raise AdapterError(f"unknown register type {typ!r}")


_WIDTH = {"uint16": 1, "int16": 1, "uint32": 2, "int32": 2, "float32": 2}


class ModbusAdapter:
    """Config example in docs/ADAPTERS.md. ``map`` entries: {"fc": 3, "addr": 0, "type": "int16", "scale": 0.01, "offset": 0}.
    A pump "status" may be a coil or discrete input (fc 1, 2) or a register (non-zero = running)."""

    def __init__(self, cfg: dict[str, Any]):
        self.cfg = cfg
        self.client = ModbusClient(cfg["host"], int(cfg.get("port", 502)), int(cfg.get("unit", 1)), float(cfg.get("timeout", 3.0)))
        self.map = cfg["map"]

    def _value(self, spec: dict) -> float:
        fc, typ = int(spec["fc"]), spec.get("type", "int16")
        if fc in (1, 2):
            return float(self.client.read(fc, int(spec["addr"]), 1)[0])
        regs = self.client.read(fc, int(spec["addr"]), _WIDTH.get(typ, 1))
        return _decode(regs, typ) * float(spec.get("scale", 1.0)) + float(spec.get("offset", 0.0))

    def read(self, now: float) -> list[ScadaSnapshot]:
        m = self.map
        pump_status: dict[str, bool | None] = {}
        pump_flow: dict[str, float] = {}
        for pid, spec in (m.get("pumps") or {}).items():
            if "status" in spec:
                pump_status[pid] = bool(self._value(spec["status"]))
            if "flow_gpm" in spec:
                pump_flow[pid] = max(0.0, self._value(spec["flow_gpm"]))
        kw = {k: self._value(m[k]) for k in ("tank_level_ft", "pressure_psi", "demand_gpm") if k in m}
        return [ScadaSnapshot(t=now, pump_status=pump_status, pump_flow_gpm=pump_flow, **kw)]
