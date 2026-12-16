"""Live real-wire industrial protocol and mTLS integration benchmark.

Runs HydroWitness's actual read-only adapters and security stack against live local
protocol endpoints (no mocked sockets):
  1. Modbus TCP: real multi-threaded TCP PLC server -> ModbusAdapter -> HydroWitnessCore
     (wire-level 0 write function-code proof, healthy GREEN hold, live forged-coil RED
     escalation with two HMAC-SHA256 Witness Nodes, and socket disconnect/reconnect recovery).
  2. OPC UA: real standards-compliant asyncua.Server -> OpcUaAdapter -> HydroWitnessCore
     (read_value-only polling, healthy GREEN hold, live forged-tag RED escalation, and
     clean server-shutdown error handling).
  3. Passive Modbus RTU (RS-485): real CRC-16/MODBUS wire frames -> ModbusRtuPassiveParser
     -> HydroWitnessCore (valid FC 1/3/4 pairing, 100% corrupt-CRC rejection, 100% write-FC
     ignore, zero TX methods).
  4. Mutual TLS (mTLS): tools/make_tls_certs.py CA/server/node certs -> real localhost
     ssl.SSLContext TCP handshake (valid node CN accepted; missing cert and rogue-CA cert
     rejected).

Run:
    python tools/live_protocol_bench.py          # run all 4 checks and write results/protocol_bench.{json,md}
    python tools/live_protocol_bench.py --check  # verify saved results/protocol_bench.md matches .json and all passed
"""
from __future__ import annotations

import argparse
import asyncio
import json
import socket
import socketserver
import ssl
import struct
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hydrowitness.adapters import AdapterError  # noqa: E402
from hydrowitness.adapters.modbus import ModbusAdapter, ModbusClient  # noqa: E402
from hydrowitness.adapters.modbus_rtu_passive import ModbusRtuPassiveParser, build_rtu_frame  # noqa: E402
from hydrowitness.adapters.opcua import OpcUaAdapter  # noqa: E402
from hydrowitness.demo import DEMO_SECRETS, demo_profile  # noqa: E402
from hydrowitness.security.nodesig import make_wire  # noqa: E402
from hydrowitness.service import HydroWitnessCore  # noqa: E402
from tools.make_tls_certs import make as make_tls_certs  # noqa: E402

RES = ROOT / "results"
JSON_OUT = RES / "protocol_bench.json"
MD_OUT = RES / "protocol_bench.md"


class _LocalModbusPlc:
    """Real TCP Modbus server that logs every raw wire function code it receives."""

    def __init__(self, holding: dict[int, int], coils: dict[int, int], port: int = 0):
        self.holding = dict(holding)
        self.coils = dict(coils)
        self.observed_fcs: list[int] = []
        self._conns: list[socket.socket] = []
        self._lock = threading.Lock()
        plc = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                with plc._lock:
                    plc._conns.append(self.request)
                try:
                    while True:
                        hdr = self.request.recv(7)
                        if len(hdr) < 7:
                            return
                        tid, _proto, length, unit = struct.unpack(">HHHB", hdr)
                        pdu = self.request.recv(length - 1)
                        if not pdu:
                            return
                        fc = pdu[0]
                        plc.observed_fcs.append(fc)
                        if fc in (1, 2):
                            addr, cnt = struct.unpack(">HH", pdu[1:5])
                            bits = bytearray((cnt + 7) // 8)
                            for i in range(cnt):
                                if plc.coils.get(addr + i):
                                    bits[i // 8] |= 1 << (i % 8)
                            out = bytes([fc, len(bits)]) + bytes(bits)
                        elif fc in (3, 4):
                            addr, cnt = struct.unpack(">HH", pdu[1:5])
                            payload = b"".join(
                                struct.pack(">H", plc.holding.get(addr + i, 0) & 0xFFFF) for i in range(cnt)
                            )
                            out = bytes([fc, cnt * 2]) + payload
                        else:
                            out = bytes([fc | 0x80, 1])
                        self.request.sendall(struct.pack(">HHHB", tid, 0, len(out) + 1, unit) + out)
                except OSError:
                    return

        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        self._srv = Server(("127.0.0.1", port), Handler)
        self.port = self._srv.server_address[1]
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._srv.shutdown()
        self._srv.server_close()
        with self._lock:
            for conn in self._conns:
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    conn.close()
                except OSError:
                    pass
            self._conns.clear()


def _pack_float32_regs(val: float) -> tuple[int, int]:
    raw = struct.pack(">f", val)
    return struct.unpack(">HH", raw)


def _node_report(nid: str, seq: int, now: float, state: str) -> dict:
    return make_wire(
        DEMO_SECRETS[nid],
        n=nid,
        b=1,
        s=seq,
        t_ms=int(now * 1000),
        k="ev",
        st=state,
        c=960,
        ca=state,
        cm=state,
        p=1,
        f="bench123",
    )


def run_modbus_tcp_bench() -> dict[str, Any]:
    """Live TCP Modbus server -> ModbusAdapter -> HydroWitnessCore + disconnect/reconnect."""
    p_hi, p_lo = _pack_float32_regs(25.1)
    holding = {0: 1800, 2: p_hi, 3: p_lo, 4: 170, 10: 250, 11: 0}
    coils = {0: 1, 1: 0}
    plc = _LocalModbusPlc(holding, coils)
    cfg = {
        "type": "modbus_tcp",
        "host": "127.0.0.1",
        "port": plc.port,
        "unit": 1,
        "timeout": 2.0,
        "map": {
            "tank_level_ft": {"fc": 3, "addr": 0, "type": "int16", "scale": 0.01},
            "pressure_psi": {"fc": 4, "addr": 2, "type": "float32"},
            "demand_gpm": {"fc": 3, "addr": 4, "type": "uint16"},
            "pumps": {
                "P1": {"status": {"fc": 1, "addr": 0}, "flow_gpm": {"fc": 3, "addr": 10, "type": "uint16"}},
                "P2": {"status": {"fc": 1, "addr": 1}, "flow_gpm": {"fc": 3, "addr": 11, "type": "uint16"}},
            },
        },
    }
    adapter = ModbusAdapter(cfg)
    now_box = [1_800_000_000.0]
    core = HydroWitnessCore(demo_profile(), dict(DEMO_SECRETS), clock=lambda: now_box[0], name="modbus_bench")
    seq = 1
    try:
        # 1. Healthy cycles: P1 running (coil=1, NA=R), P2 stopped (coil=0, NB=S)
        healthy_states = []
        for step in range(4):
            now_box[0] += 10.0
            plc.holding[0] = 1800 + step  # slight rise matching +80 gpm net inflow
            snap = adapter.read(now_box[0])[0]
            core.ingest_scada(snap)
            core.ingest_node(_node_report("NA", seq, now_box[0], "R"), now_box[0])
            core.ingest_node(_node_report("NB", seq, now_box[0], "S"), now_box[0])
            seq += 1
            healthy_states.append(core.evaluate(now_box[0])["trust"]["state"])

        # 2. Live forged-PLC attack: coils claim BOTH P1 & P2 running while BOTH signed nodes report STOPPED
        plc.coils[0] = 1
        plc.coils[1] = 1
        plc.holding[10] = 250
        plc.holding[11] = 188
        attack_states = []
        last_view = {}
        for _ in range(5):
            now_box[0] += 10.0
            snap = adapter.read(now_box[0])[0]
            core.ingest_scada(snap)
            core.ingest_node(_node_report("NA", seq, now_box[0], "S"), now_box[0])
            core.ingest_node(_node_report("NB", seq, now_box[0], "S"), now_box[0])
            seq += 1
            last_view = core.evaluate(now_box[0])
            attack_states.append(last_view["trust"]["state"])

        # 3. Direct write-FC refusal check on client (must raise ValueError before sending a byte)
        client = ModbusClient("127.0.0.1", plc.port, timeout=1.0)
        write_fcs_blocked = 0
        for fc in (5, 6, 15, 16, 22, 23):
            try:
                client.read(fc, 0, 1)
            except ValueError:
                write_fcs_blocked += 1
        client.close()

        # 4. Live PLC disconnect & reconnect recovery
        saved_port = plc.port
        wire_fcs = list(plc.observed_fcs)
        plc.close()
        disconnect_raised = False
        try:
            adapter.read(now_box[0] + 10.0)
        except AdapterError:
            disconnect_raised = True

        plc2 = _LocalModbusPlc(holding, coils, port=saved_port)
        try:
            recovered_snap = adapter.read(now_box[0] + 20.0)[0]
            reconnect_ok = abs((recovered_snap.tank_level_ft or 0.0) - 18.0) < 0.05
            wire_fcs.extend(plc2.observed_fcs)
        finally:
            plc2.close()
    finally:
        adapter.client.close()
        try:
            plc.close()
        except OSError:
            pass

    write_fcs_on_wire = [fc for fc in wire_fcs if fc not in (1, 2, 3, 4)]
    log_ok = bool(core.log.verify()[0])
    worst_min = last_view.get("clock", {}).get("worst_min")
    passed = (
        all(s == "green" for s in healthy_states)
        and "red" in attack_states
        and len(write_fcs_on_wire) == 0
        and write_fcs_blocked == 6
        and disconnect_raised
        and reconnect_ok
        and log_ok
        and worst_min is not None
        and worst_min > 0
    )
    return {
        "protocol": "Modbus TCP (live local TCP socket server)",
        "passed": passed,
        "wire_packets_audited": len(wire_fcs),
        "observed_function_codes": sorted(set(wire_fcs)),
        "write_fcs_on_wire": len(write_fcs_on_wire),
        "client_write_attempts_blocked": write_fcs_blocked,
        "healthy_states": healthy_states,
        "forged_plc_final_state": attack_states[-1],
        "worst_case_clock_min": round(float(worst_min), 1) if worst_min is not None else None,
        "disconnect_handled": disconnect_raised,
        "reconnect_recovered": reconnect_ok,
        "evidence_log_chain_valid": log_ok,
    }


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def run_opcua_bench() -> dict[str, Any]:
    """Real asyncua.Server -> OpcUaAdapter -> HydroWitnessCore + shutdown check."""
    from asyncua import Server

    port = _pick_free_port()
    endpoint = f"opc.tcp://127.0.0.1:{port}/hydrowitness/plc"
    ready = threading.Event()
    stop_ev = threading.Event()
    node_ids: dict[str, str] = {}
    vars_ref: dict[str, Any] = {}
    loop_ref: list[asyncio.AbstractEventLoop] = []
    err_box: list[BaseException] = []

    async def _serve() -> None:
        srv = Server()
        await srv.init()
        srv.set_endpoint(endpoint)
        idx = await srv.register_namespace("urn:hydrowitness:bench")
        obj = await srv.nodes.objects.add_object(idx, "Plant")
        v_lvl = await obj.add_variable(idx, "TankLevelFt", 18.0)
        v_psi = await obj.add_variable(idx, "PressurePsi", 25.1)
        v_dem = await obj.add_variable(idx, "DemandGpm", 170.0)
        v_p1s = await obj.add_variable(idx, "Pump1Running", True)
        v_p1f = await obj.add_variable(idx, "Pump1FlowGpm", 250.0)
        v_p2s = await obj.add_variable(idx, "Pump2Running", False)
        v_p2f = await obj.add_variable(idx, "Pump2FlowGpm", 0.0)
        vars_ref.update(lvl=v_lvl, psi=v_psi, dem=v_dem, p1s=v_p1s, p1f=v_p1f, p2s=v_p2s, p2f=v_p2f)
        for k, v in vars_ref.items():
            node_ids[k] = v.nodeid.to_string()
        async with srv:
            ready.set()
            while not stop_ev.is_set():
                await asyncio.sleep(0.05)

    def _runner() -> None:
        loop = asyncio.new_event_loop()
        loop_ref.append(loop)
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(_serve())
        except BaseException as exc:  # pragma: no cover - defensive thread capture
            err_box.append(exc)
            ready.set()
        finally:
            loop.close()

    th = threading.Thread(target=_runner, daemon=True)
    th.start()
    if not ready.wait(timeout=15.0):
        stop_ev.set()
        raise RuntimeError("asyncua.Server failed to start within 15s")
    if err_box:
        raise RuntimeError(f"asyncua.Server error: {err_box[0]}")

    def _set_var(key: str, val: Any) -> None:
        fut = asyncio.run_coroutine_threadsafe(vars_ref[key].write_value(val), loop_ref[0])
        fut.result(timeout=5.0)

    cfg = {
        "type": "opcua",
        "url": endpoint,
        "timeout": 4.0,
        "nodes": {
            "tank_level_ft": node_ids["lvl"],
            "pressure_psi": node_ids["psi"],
            "demand_gpm": node_ids["dem"],
            "pumps": {
                "P1": {"status": node_ids["p1s"], "flow_gpm": node_ids["p1f"]},
                "P2": {"status": node_ids["p2s"], "flow_gpm": node_ids["p2f"]},
            },
        },
    }
    adapter = OpcUaAdapter(cfg)
    now_box = [1_800_010_000.0]
    core = HydroWitnessCore(demo_profile(), dict(DEMO_SECRETS), clock=lambda: now_box[0], name="opcua_bench")
    seq = 1
    healthy_states: list[str] = []
    attack_states: list[str] = []
    last_view: dict[str, Any] = {}
    polls = 0
    try:
        # 1. Healthy reads
        for step in range(3):
            now_box[0] += 10.0
            _set_var("lvl", 18.0 + step * 0.01)
            snap = adapter.read(now_box[0])[0]
            polls += 1
            core.ingest_scada(snap)
            core.ingest_node(_node_report("NA", seq, now_box[0], "R"), now_box[0])
            core.ingest_node(_node_report("NB", seq, now_box[0], "S"), now_box[0])
            seq += 1
            healthy_states.append(core.evaluate(now_box[0])["trust"]["state"])

        # 2. Forged OPC UA tags: both pumps claimed ON while both signed nodes report STOPPED
        _set_var("p1s", True)
        _set_var("p2s", True)
        _set_var("p2f", 188.0)
        for _ in range(4):
            now_box[0] += 10.0
            snap = adapter.read(now_box[0])[0]
            polls += 1
            core.ingest_scada(snap)
            core.ingest_node(_node_report("NA", seq, now_box[0], "S"), now_box[0])
            core.ingest_node(_node_report("NB", seq, now_box[0], "S"), now_box[0])
            seq += 1
            last_view = core.evaluate(now_box[0])
            attack_states.append(last_view["trust"]["state"])
    finally:
        stop_ev.set()
        th.join(timeout=10.0)

    # 3. Verify stopped server surfaces clean AdapterError
    shutdown_handled = False
    try:
        adapter.read(now_box[0] + 10.0)
    except AdapterError:
        shutdown_handled = True

    log_ok = bool(core.log.verify()[0])
    passed = (
        all(s == "green" for s in healthy_states)
        and "red" in attack_states
        and shutdown_handled
        and log_ok
        and polls == 7
    )
    return {
        "protocol": "OPC UA (live asyncua.Server over opc.tcp)",
        "passed": passed,
        "live_polls_completed": polls,
        "healthy_states": healthy_states,
        "forged_plc_final_state": attack_states[-1],
        "shutdown_error_handled": shutdown_handled,
        "evidence_log_chain_valid": log_ok,
    }


def run_modbus_rtu_passive_bench() -> dict[str, Any]:
    """Passive RX-only Modbus RTU CRC-16 frame pairing, corruption rejection, and write ignore."""
    reg_map = {
        "tank_level_ft": {"fc": 3, "addr": 0, "type": "int16", "scale": 0.01},
        "pressure_psi": {"fc": 4, "addr": 0, "type": "uint16", "scale": 0.1},
        "pumps": {"P1": {"status": {"fc": 1, "addr": 0}, "flow_gpm": {"fc": 3, "addr": 1, "type": "uint16"}}},
    }
    parser = ModbusRtuPassiveParser(unit=1, register_map=reg_map)
    t = 1_800_020_000.0
    snaps = []

    def feed(payload: bytes, ts: float, corrupt: bool = False) -> None:
        frame = build_rtu_frame(payload)
        if corrupt:
            frame = frame[:-1] + bytes([frame[-1] ^ 0xFF])
        s = parser.feed_frame(frame, ts)
        if s is not None:
            snaps.append(s)

    # Overhear legitimate master read + slave reply pairs (FC 3 holding, FC 4 input, FC 1 coil)
    feed(struct.pack(">BBHH", 1, 3, 0, 2), t)
    feed(struct.pack(">BBBHH", 1, 3, 4, 1825, 250), t + 0.05)
    feed(struct.pack(">BBHH", 1, 4, 0, 1), t + 0.10)
    feed(struct.pack(">BBBH", 1, 4, 2, 252), t + 0.15)
    feed(struct.pack(">BBHH", 1, 1, 0, 1), t + 0.20)
    feed(struct.pack(">BBBB", 1, 1, 1, 1), t + 0.25)

    # Corrupt CRC frames (must be rejected)
    feed(struct.pack(">BBHH", 1, 3, 0, 2), t + 0.30, corrupt=True)
    feed(struct.pack(">BBBHH", 1, 3, 4, 9999, 999), t + 0.35, corrupt=True)

    # Write frames on the bus (FC 6 single register, FC 16 multi-register: must be ignored)
    feed(struct.pack(">BBHH", 1, 6, 0, 100), t + 0.40)
    feed(struct.pack(">BBHHBH", 1, 16, 0, 1, 2, 100), t + 0.45)

    last = snaps[-1] if snaps else None
    no_tx_methods = not any(hasattr(parser, m) for m in ("write", "send", "transmit", "write_coil", "write_register"))
    decoded_ok = (
        last is not None
        and abs((last.tank_level_ft or 0.0) - 18.25) < 0.001
        and abs((last.pressure_psi or 0.0) - 25.2) < 0.01
        and last.pump_status.get("P1") is True
        and abs(last.pump_flow_gpm.get("P1", 0.0) - 250.0) < 0.01
    )
    passed = (
        decoded_ok
        and parser.corrupt_frames == 2
        and parser.ignored_write_frames == 2
        and no_tx_methods
    )
    return {
        "protocol": "Passive RX-only Modbus RTU (CRC-16 RS-485 wire frames)",
        "passed": passed,
        "frames_parsed": parser.frames_parsed,
        "snapshots_emitted": parser.snapshots_emitted,
        "corrupt_crc_rejected": parser.corrupt_frames,
        "write_frames_ignored": parser.ignored_write_frames,
        "zero_tx_methods_verified": no_tx_methods,
    }


def run_mtls_handshake_bench() -> dict[str, Any]:
    """Real localhost TLS mutual-authentication handshake using tools/make_tls_certs.py."""
    with tempfile.TemporaryDirectory(prefix="hw_mtls_") as tmp:
        good_dir = Path(tmp) / "site"
        rogue_dir = Path(tmp) / "rogue"
        make_tls_certs(str(good_dir), ["127.0.0.1"], ["NB"])
        make_tls_certs(str(rogue_dir), ["127.0.0.1"], ["ROGUE"])

        srv_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        srv_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        srv_ctx.load_cert_chain(certfile=str(good_dir / "server.crt"), keyfile=str(good_dir / "server.key"))
        srv_ctx.load_verify_locations(cafile=str(good_dir / "ca.crt"))
        srv_ctx.verify_mode = ssl.CERT_REQUIRED

        lsock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        lsock.bind(("127.0.0.1", 0))
        port = int(lsock.getsockname()[1])
        lsock.listen(5)
        lsock.settimeout(5.0)
        seen_cn: list[str] = []

        def _accept_one() -> None:
            try:
                conn, _ = lsock.accept()
            except OSError:
                return
            with conn:
                try:
                    with srv_ctx.wrap_socket(conn, server_side=True) as tls:
                        cert = tls.getpeercert() or {}
                        cn = ""
                        for rdn in cert.get("subject", ()):
                            for k, v in rdn:
                                if k == "commonName":
                                    cn = v
                        seen_cn.append(cn)
                        tls.sendall(b"OK")
                except ssl.SSLError:
                    pass

        def _probe(client_cert: Path | None, client_key: Path | None) -> bool:
            th = threading.Thread(target=_accept_one, daemon=True)
            th.start()
            cli_ctx = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=str(good_dir / "ca.crt"))
            cli_ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            if client_cert and client_key:
                cli_ctx.load_cert_chain(certfile=str(client_cert), keyfile=str(client_key))
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=3.0) as raw:
                    with cli_ctx.wrap_socket(raw, server_hostname="127.0.0.1") as tls:
                        data = tls.recv(8)
                        return data == b"OK"
            except (ssl.SSLError, OSError):
                return False
            finally:
                th.join(timeout=3.0)

        try:
            valid_ok = _probe(good_dir / "NB.crt", good_dir / "NB.key")
            missing_rejected = not _probe(None, None)
            rogue_rejected = not _probe(rogue_dir / "ROGUE.crt", rogue_dir / "ROGUE.key")
        finally:
            lsock.close()

    cn_matched = seen_cn == ["NB"]
    passed = valid_ok and cn_matched and missing_rejected and rogue_rejected
    return {
        "protocol": "Mutual TLS (tools/make_tls_certs.py + live TLS 1.2+ socket)",
        "passed": passed,
        "valid_node_cert_accepted": valid_ok,
        "verified_client_cn": seen_cn[0] if seen_cn else None,
        "missing_client_cert_rejected": missing_rejected,
        "rogue_ca_client_cert_rejected": rogue_rejected,
    }


def run_all() -> dict[str, Any]:
    checks = [
        run_modbus_tcp_bench(),
        run_opcua_bench(),
        run_modbus_rtu_passive_bench(),
        run_mtls_handshake_bench(),
    ]
    return {
        "suite": "live_industrial_protocol_and_mtls_bench",
        "scope_note": (
            "All four checks execute against real local TCP/OPC-UA sockets and real binary CRC-16/TLS wire frames "
            "using HydroWitness's production adapters and core. They verify wire-level read-only safety, attack "
            "escalation, and transport security without a municipal utility PLC."
        ),
        "all_passed": all(c["passed"] for c in checks),
        "passed_count": sum(1 for c in checks if c["passed"]),
        "total_count": len(checks),
        "checks": checks,
    }


def render_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# Live Industrial Protocol & mTLS Bench Verification",
        "",
        f"> **Result:** **{data['passed_count']}/{data['total_count']} live wire-level checks passed** (`python tools/live_protocol_bench.py`).  ",
        f"> **Honest scope:** {data['scope_note']}",
        "",
        "| Protocol / Transport | Status | Key Wire-Level & End-to-End Evidence |",
        "|---|---|---|",
    ]
    for c in data["checks"]:
        status = "PASS" if c["passed"] else "FAIL"
        proto = c["protocol"]
        if proto.startswith("Modbus TCP"):
            ev = (
                f"{c['wire_packets_audited']} raw TCP packets audited; observed FCs `{c['observed_function_codes']}`; "
                f"**{c['write_fcs_on_wire']} write FCs on wire**; {c['client_write_attempts_blocked']}/6 client writes blocked; "
                f"healthy `{c['healthy_states'][-1]}` -> forged PLC `{c['forged_plc_final_state']}` "
                f"(clock `{c['worst_case_clock_min']} min`); disconnect/reconnect OK; log chain valid"
            )
        elif proto.startswith("OPC UA"):
            ev = (
                f"{c['live_polls_completed']} live `read_value()` polls against real `asyncua.Server`; "
                f"healthy `{c['healthy_states'][-1]}` -> forged tags `{c['forged_plc_final_state']}`; "
                f"shutdown `AdapterError` handled; log chain valid"
            )
        elif proto.startswith("Passive"):
            ev = (
                f"{c['frames_parsed']} binary CRC-16 frames decoded ({c['snapshots_emitted']} snapshots); "
                f"{c['corrupt_crc_rejected']}/2 corrupt-CRC frames rejected; "
                f"{c['write_frames_ignored']}/2 write frames ignored; zero TX methods verified"
            )
        else:
            ev = (
                f"valid CA-signed node cert accepted (`CN={c['verified_client_cn']}`); "
                f"missing client cert rejected={c['missing_client_cert_rejected']}; "
                f"rogue-CA client cert rejected={c['rogue_ca_client_cert_rejected']}"
            )
        lines.append(f"| {proto} | **{status}** | {ev} |")
    lines += [
        "",
        "## What this proves and what remains open",
        "",
        "- **Proven on real sockets & wire frames:** HydroWitness's Modbus TCP, OPC UA (`asyncua`), passive Modbus RTU, and mTLS certificate stack work end-to-end with `HydroWitnessCore`, emit zero write function codes on the wire, recover cleanly from PLC disconnects, and escalate forged PLC states to **Red** when paired with signed Witness Nodes.",
        "- **Still open:** Live integration on a real municipal utility PLC (e.g., Allen-Bradley MicroLogix/CompactLogix or SCADAPack) inside a utility pump station remains for field shadow pilots.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="verify saved protocol_bench.md matches protocol_bench.json and all passed")
    args = ap.parse_args(argv)
    if args.check:
        if not JSON_OUT.is_file() or not MD_OUT.is_file():
            print("FAIL: results/protocol_bench.json or .md missing; run python tools/live_protocol_bench.py")
            return 1
        data = json.loads(JSON_OUT.read_text(encoding="utf-8"))
        expected_md = render_markdown(data)
        actual_md = MD_OUT.read_text(encoding="utf-8")
        if not data.get("all_passed"):
            print("FAIL: saved protocol_bench.json reports failing check(s)")
            return 1
        if actual_md != expected_md:
            print("FAIL: results/protocol_bench.md is out of date with results/protocol_bench.json")
            return 1
        print(f"OK: {data['passed_count']}/{data['total_count']} live protocol & mTLS bench checks verified.")
        return 0

    t0 = time.time()
    data = run_all()
    RES.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    MD_OUT.write_text(render_markdown(data), encoding="utf-8", newline="\n")
    print(f"Wrote {JSON_OUT.name} and {MD_OUT.name} ({data['passed_count']}/{data['total_count']} passed in {time.time() - t0:.1f}s)")
    return 0 if data["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
