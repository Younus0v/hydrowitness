"""Historian export (CSV) polling. Opens the file read-only; each poll returns only rows newer than the last one seen."""
from __future__ import annotations

import csv
from datetime import datetime, timezone
from typing import Any

from ..schemas import ScadaSnapshot
from .base import AdapterError

_TRUE = {"1", "true", "on", "run", "running", "start", "started", "yes"}
_FALSE = {"0", "false", "off", "stop", "stopped", "no", ""}


def _t(v: str, fmt: str) -> float:
    if fmt == "epoch":
        return float(v)
    d = datetime.fromisoformat(v.strip().replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()


def _bool(v: str) -> bool | None:
    s = v.strip().lower()
    if s in _TRUE:
        return True
    if s in _FALSE:
        return False if s else None
    raise AdapterError(f"cannot read {v!r} as running or stopped")


class HistorianCsvAdapter:
    """Config: {"type": "historian_csv", "path": "...", "time_format": "iso" | "epoch",
    "columns": {"t": "Timestamp", "tank_level_ft": "Tank1_Level", "pressure_psi": "...", "demand_gpm": "...",
                "pumps": {"P1": {"status": "P1_Run", "flow_gpm": "P1_Flow"}}}}"""

    def __init__(self, cfg: dict[str, Any]):
        self.path, self.cols = cfg["path"], cfg["columns"]
        self.fmt = cfg.get("time_format", "iso")
        self.last_t = float("-inf")

    def read(self, now: float) -> list[ScadaSnapshot]:
        try:
            with open(self.path, newline="", encoding="utf-8-sig") as fh:          # read-only
                rows = list(csv.DictReader(fh))
        except OSError as e:
            raise AdapterError(f"cannot read {self.path}: {e}") from e
        out = []
        c = self.cols
        for r in rows:
            try:
                t = _t(r[c["t"]], self.fmt)
            except (KeyError, ValueError) as e:
                raise AdapterError(f"bad or missing time column: {e}") from e
            if t <= self.last_t:
                continue
            kw: dict[str, Any] = {}
            try:
                for k in ("tank_level_ft", "pressure_psi", "demand_gpm"):
                    if k in c and r.get(c[k], "").strip() != "":
                        kw[k] = float(r[c[k]])
                status, flow = {}, {}
                for pid, spec in (c.get("pumps") or {}).items():
                    if "status" in spec and spec["status"] in r:
                        status[pid] = _bool(r[spec["status"]])
                    if "flow_gpm" in spec and r.get(spec["flow_gpm"], "").strip() != "":
                        flow[pid] = max(0.0, float(r[spec["flow_gpm"]]))
                out.append(ScadaSnapshot(t=t, pump_status=status, pump_flow_gpm=flow, **kw))
            except (ValueError, TypeError) as e:
                raise AdapterError(f"bad numeric value in historian CSV row: {e}") from e
        out.sort(key=lambda s: s.t)
        if out:
            self.last_t = out[-1].t
        return out
