"""OPC UA, read-only: connects, reads node values, disconnects. No write, method call or subscription is ever made."""
from __future__ import annotations

import asyncio
from typing import Any

from ..schemas import ScadaSnapshot
from .base import AdapterError


class OpcUaAdapter:
    """Config: {"type": "opcua", "url": "opc.tcp://host:4840", "timeout": 4,
    "nodes": {"tank_level_ft": "ns=2;i=2", "pressure_psi": "...", "pumps": {"P1": {"status": "ns=2;i=5", "flow_gpm": "..."}}}}
    Optional per-value scaling: use {"id": "ns=2;i=2", "scale": 0.1}."""

    def __init__(self, cfg: dict[str, Any]):
        try:
            import asyncua  # noqa: F401
        except ImportError as e:
            raise AdapterError("OPC UA needs the asyncua package: pip install asyncua") from e
        self.cfg = cfg

    @staticmethod
    def _spec(v):
        return (v, 1.0) if isinstance(v, str) else (v["id"], float(v.get("scale", 1.0)))

    async def _read(self, now: float) -> ScadaSnapshot:
        from asyncua import Client
        nodes = self.cfg["nodes"]
        async with Client(self.cfg["url"], timeout=float(self.cfg.get("timeout", 4.0))) as c:
            async def val(spec):
                nid, scale = self._spec(spec)
                v = await c.get_node(nid).read_value()                      # the only call made on a node
                return v if isinstance(v, bool) else float(v) * scale
            kw = {k: await val(nodes[k]) for k in ("tank_level_ft", "pressure_psi", "demand_gpm") if k in nodes}
            status, flow = {}, {}
            for pid, spec in (nodes.get("pumps") or {}).items():
                if "status" in spec:
                    status[pid] = bool(await val(spec["status"]))
                if "flow_gpm" in spec:
                    flow[pid] = max(0.0, float(await val(spec["flow_gpm"])))
            return ScadaSnapshot(t=now, pump_status=status, pump_flow_gpm=flow, **kw)

    def read(self, now: float) -> list[ScadaSnapshot]:
        try:
            return [asyncio.run(asyncio.wait_for(self._read(now), timeout=float(self.cfg.get("timeout", 4.0)) + 2.0))]
        except Exception as e:                                           # connection, timeout, bad node id, bad value
            raise AdapterError(f"OPC UA read failed: {e}") from e
