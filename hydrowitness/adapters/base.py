from __future__ import annotations

import json
import time
from typing import Any, Optional

from ..schemas import ScadaSnapshot


class AdapterError(Exception):
    """The plant could not be read (connection, timeout, bad reply, bad configuration)."""


def snapshot_to_payload(s: ScadaSnapshot) -> dict[str, Any]:
    return s.model_dump(exclude_none=True)


def load_adapter(config: dict):
    kind = config.get("type")
    if kind == "modbus_tcp":
        from .modbus import ModbusAdapter
        return ModbusAdapter(config)
    if kind == "modbus_rtu_passive":
        from .modbus_rtu_passive import ModbusRtuPassiveAdapter
        return ModbusRtuPassiveAdapter(config)
    if kind == "dnp3_passive":
        from .dnp3_readonly import Dnp3PassiveAdapter
        return Dnp3PassiveAdapter(config)
    if kind == "opcua":
        from .opcua import OpcUaAdapter
        return OpcUaAdapter(config)
    if kind == "historian_csv":
        from .historian_csv import HistorianCsvAdapter
        return HistorianCsvAdapter(config)
    raise AdapterError(
        f"unknown adapter type {kind!r}; use modbus_tcp, modbus_rtu_passive, dnp3_passive, opcua or historian_csv (active dnp3 is not built)"
    )


def poll_once(adapter, post, now: Optional[float] = None) -> int:
    """Read once and hand every snapshot to ``post`` (a callable taking the payload dict). Returns how many were sent.
    A read failure sends nothing: HydroWitness then sees SCADA going stale, which is the truth."""
    try:
        snaps = adapter.read(time.time() if now is None else now)
    except AdapterError:
        return 0
    for s in snaps:
        post(snapshot_to_payload(s))
    return len(snaps)


def http_poster(server: str, token: str):
    import httpx

    def post(payload: dict) -> None:
        r = httpx.post(server.rstrip("/") + "/api/scada", json=payload, headers={"Authorization": f"Bearer {token}"}, timeout=5.0)
        r.raise_for_status()
    return post


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Poll a plant read-only and feed HydroWitness. Config: a JSON file (docs/ADAPTERS.md).")
    ap.add_argument("--config", required=True)
    ap.add_argument("--server", default="http://127.0.0.1:8000")
    ap.add_argument("--token", required=True, help="a token with the operator role (the SCADA feed needs it)")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args(argv)
    cfg = json.load(open(a.config, encoding="utf-8"))
    adapter, post = load_adapter(cfg), http_poster(a.server, a.token)
    while True:
        try:
            n = poll_once(adapter, post)
            print(f"{time.strftime('%H:%M:%S')} sent {n} snapshot(s)", flush=True)
        except Exception as exc:
            print(f"{time.strftime('%H:%M:%S')} post error (retrying): {exc}", flush=True)
        if a.once:
            return 0
        time.sleep(float(cfg.get("poll_s", 5)))


if __name__ == "__main__":
    raise SystemExit(main())
