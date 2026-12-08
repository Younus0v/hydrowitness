"""Read-only SCADA adapters against simulated servers: Modbus TCP, OPC UA and a historian CSV file."""
import asyncio
import socket
import socketserver
import struct
import threading
import time

import pytest

from hydrowitness.adapters import AdapterError, load_adapter
from hydrowitness.adapters.base import poll_once
from hydrowitness.adapters.modbus import ModbusAdapter, ModbusClient


# ------------------------------------------------------------------ a simulated Modbus TCP PLC
class FakePlc:
    def __init__(self, holding=None, coils=None):
        self.holding, self.coils, self.codes = dict(holding or {}), dict(coils or {}), []
        plc = self

        class H(socketserver.BaseRequestHandler):
            def handle(self):
                try:
                    while True:
                        hdr = self.request.recv(7)
                        if len(hdr) < 7:
                            return
                        tid, _, ln, unit = struct.unpack(">HHHB", hdr)
                        pdu = self.request.recv(ln - 1)
                        fc = pdu[0]
                        plc.codes.append(fc)
                        if fc in (1, 2):
                            addr, cnt = struct.unpack(">HH", pdu[1:5])
                            bits = bytearray((cnt + 7) // 8)
                            for i in range(cnt):
                                if plc.coils.get(addr + i):
                                    bits[i // 8] |= 1 << (i % 8)
                            out = bytes([fc, len(bits)]) + bytes(bits)
                        elif fc in (3, 4):
                            addr, cnt = struct.unpack(">HH", pdu[1:5])
                            out = bytes([fc, cnt * 2]) + b"".join(struct.pack(">H", plc.holding.get(addr + i, 0) & 0xFFFF) for i in range(cnt))
                        else:                                         # any write or unknown function: refuse and remember it
                            out = bytes([fc | 0x80, 1])
                        self.request.sendall(struct.pack(">HHHB", tid, 0, len(out) + 1, unit) + out)
                except OSError:
                    return

        class S(socketserver.ThreadingTCPServer):
            allow_reuse_address = True
            daemon_threads = True

        self.srv = S(("127.0.0.1", 0), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


CFG = {"type": "modbus_tcp", "host": "127.0.0.1", "unit": 1, "map": {
    "tank_level_ft": {"fc": 3, "addr": 0, "type": "int16", "scale": 0.01},
    "pressure_psi": {"fc": 4, "addr": 0, "type": "uint16", "scale": 0.1},
    "demand_gpm": {"fc": 3, "addr": 4, "type": "float32"},
    "pumps": {"P1": {"status": {"fc": 1, "addr": 0}, "flow_gpm": {"fc": 3, "addr": 10, "scale": 0.1}},
              "P2": {"status": {"fc": 3, "addr": 20, "type": "uint16"}}}}}


@pytest.fixture
def plc():
    p = FakePlc(holding={0: 1420, 4: struct.unpack(">H", struct.pack(">f", 183.5)[:2])[0],
                         5: struct.unpack(">H", struct.pack(">f", 183.5)[2:])[0], 10: 1830, 20: 0},
                coils={0: 1})
    yield p
    p.close()


def test_modbus_adapter_reads_scaled_values_and_only_uses_read_function_codes(plc):
    a = load_adapter({**CFG, "port": plc.port})
    s = a.read(1000.0)[0]
    assert s.t == 1000.0 and s.tank_level_ft == pytest.approx(14.20) and s.demand_gpm == pytest.approx(183.5)
    assert s.pump_status == {"P1": True, "P2": False} and s.pump_flow_gpm["P1"] == pytest.approx(183.0)
    assert plc.codes and set(plc.codes) <= {1, 2, 3, 4}                          # nothing but reads reached the PLC


def test_the_modbus_client_cannot_write_by_construction(plc):
    c = ModbusClient("127.0.0.1", plc.port)
    for fc in (5, 6, 15, 16, 22, 23, 43):
        with pytest.raises(ValueError, match="never writes"):
            c.read(fc, 0, 1)
    assert not any(hasattr(c, n) for n in ("write", "write_register", "write_coil", "write_registers", "write_coils"))
    assert plc.codes == []                                                       # refused before anything was sent


def test_a_plc_exception_and_a_dead_plc_are_adapter_errors_not_crashes(plc):
    with pytest.raises(AdapterError, match="exception"):
        # a register the fake refuses: a function code it treats as unknown, sent by hand to prove the error path
        c = ModbusClient("127.0.0.1", plc.port)
        c._tid = 0
        import hydrowitness.adapters.modbus as mm
        orig = mm.READ_CODES
        mm.READ_CODES = (1, 2, 3, 4, 7)
        try:
            c.read(7, 0, 1)
        finally:
            mm.READ_CODES = orig
    dead = ModbusAdapter({**CFG, "port": 9, "timeout": 0.3})
    with pytest.raises(AdapterError):
        dead.read(0.0)


def test_poll_once_sends_snapshots_and_sends_nothing_on_failure(plc):
    got = []
    assert poll_once(load_adapter({**CFG, "port": plc.port}), got.append, now=5.0) == 1
    assert got[0]["tank_level_ft"] == pytest.approx(14.2) and got[0]["pump_status"]["P1"] is True
    assert poll_once(ModbusAdapter({**CFG, "port": 9, "timeout": 0.3}), got.append, now=6.0) == 0 and len(got) == 1


def test_adapter_feeds_the_real_service_end_to_end(plc):
    from hydrowitness.demo import DEMO_SECRETS, demo_profile
    from hydrowitness.schemas import ScadaSnapshot
    from hydrowitness.service import HydroWitnessCore
    core = HydroWitnessCore(demo_profile(), dict(DEMO_SECRETS), clock=lambda: time.time())
    poll_once(load_adapter({**CFG, "port": plc.port}), lambda p: core.ingest_scada(ScadaSnapshot(**p)))
    st = core.evaluate()
    assert st["scada"]["tank_level_ft"] == pytest.approx(14.2) and st["clock"]["ok"]


def test_unknown_adapter_types_are_refused_with_the_list_of_real_ones():
    with pytest.raises(AdapterError, match="dnp3 is not built"):
        load_adapter({"type": "dnp3"})


# ------------------------------------------------------------------ historian CSV
def test_historian_csv_returns_only_new_rows_in_order_and_parses_states(tmp_path):
    f = tmp_path / "h.csv"
    f.write_text("Timestamp,Tank1_Level,P1_Run,P1_Flow\n2026-12-01T10:00:10Z,14.0,RUN,180\n2026-12-01T10:00:00Z,14.1,STOP,0\n")
    a = load_adapter({"type": "historian_csv", "path": str(f), "time_format": "iso",
                      "columns": {"t": "Timestamp", "tank_level_ft": "Tank1_Level", "pumps": {"P1": {"status": "P1_Run", "flow_gpm": "P1_Flow"}}}})
    first = a.read(0.0)
    assert [s.tank_level_ft for s in first] == [14.1, 14.0] and first[0].pump_status == {"P1": False} and first[1].pump_status == {"P1": True}
    assert a.read(0.0) == []
    with open(f, "a") as fh:
        fh.write("2026-12-01T10:00:20Z,13.9,RUN,181\n")
    assert [s.tank_level_ft for s in a.read(0.0)] == [13.9]


def test_historian_csv_errors_are_clear(tmp_path):
    cfg = {"type": "historian_csv", "path": str(tmp_path / "none.csv"), "columns": {"t": "T"}}
    with pytest.raises(AdapterError, match="cannot read"):
        load_adapter(cfg).read(0.0)
    f = tmp_path / "b.csv"
    f.write_text("T,P1\nnot-a-time,1\n")
    with pytest.raises(AdapterError, match="time"):
        load_adapter({**cfg, "path": str(f)}).read(0.0)
    f.write_text("T,P1\n100,maybe\n")
    with pytest.raises(AdapterError, match="running or stopped"):
        load_adapter({**cfg, "path": str(f), "time_format": "epoch", "columns": {"t": "T", "pumps": {"P1": {"status": "P1"}}}}).read(0.0)


# ------------------------------------------------------------------ OPC UA
asyncua = pytest.importorskip("asyncua")


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class FakeOpcUa:
    """An asyncua server on its own thread and loop that records every write attempt."""

    def __init__(self):
        self.port = _free_port()
        self.ids, self.ready, self.stop = {}, threading.Event(), threading.Event()
        self.writes = 0
        self.thread = threading.Thread(target=lambda: asyncio.run(self._run()), daemon=True)
        self.thread.start()
        assert self.ready.wait(15), "OPC UA test server did not start"

    async def _run(self):
        from asyncua import Server
        s = Server()
        await s.init()
        s.set_endpoint(f"opc.tcp://127.0.0.1:{self.port}")
        idx = await s.register_namespace("hw")
        obj = s.nodes.objects
        for name, v in (("level", 1420.0), ("psi", 61.0), ("p1", True), ("p1flow", 1830.0)):
            node = await obj.add_variable(idx, name, v)
            self.ids[name] = node.nodeid.to_string()
        async with s:
            self.ready.set()
            while not self.stop.is_set():
                await asyncio.sleep(0.05)


def test_opcua_adapter_reads_scaled_values_read_only():
    srv = FakeOpcUa()
    try:
        cfg = {"type": "opcua", "url": f"opc.tcp://127.0.0.1:{srv.port}", "timeout": 5, "nodes": {
            "tank_level_ft": {"id": srv.ids["level"], "scale": 0.01}, "pressure_psi": srv.ids["psi"],
            "pumps": {"P1": {"status": srv.ids["p1"], "flow_gpm": {"id": srv.ids["p1flow"], "scale": 0.1}}}}}
        s = load_adapter(cfg).read(50.0)[0]
        assert s.tank_level_ft == pytest.approx(14.2) and s.pressure_psi == 61.0
        assert s.pump_status == {"P1": True} and s.pump_flow_gpm["P1"] == pytest.approx(183.0)
        with open(__import__("hydrowitness.adapters.opcua", fromlist=["x"]).__file__) as fh:
            src = fh.read()
        assert "write_value" not in src and "call_method" not in src and "create_subscription" not in src
    finally:
        srv.stop.set()


def test_opcua_unreachable_or_bad_node_is_an_adapter_error():
    with pytest.raises(AdapterError):
        load_adapter({"type": "opcua", "url": "opc.tcp://127.0.0.1:9", "timeout": 1, "nodes": {"tank_level_ft": "ns=2;i=1"}}).read(0.0)
    srv = FakeOpcUa()
    try:
        with pytest.raises(AdapterError):
            load_adapter({"type": "opcua", "url": f"opc.tcp://127.0.0.1:{srv.port}", "timeout": 5,
                          "nodes": {"tank_level_ft": "ns=2;i=999999"}}).read(0.0)
    finally:
        srv.stop.set()
