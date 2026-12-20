"""Tests for passive RX-only Modbus RTU eavesdropping, maintenance diagnostics, and dashboard advisory notice."""
from __future__ import annotations

import struct
import time
from pathlib import Path

import pytest

from hydrowitness.adapters import AdapterError, load_adapter
from hydrowitness.adapters.base import poll_once
from hydrowitness.adapters.modbus_rtu_passive import (
    ModbusRtuPassiveAdapter,
    ModbusRtuPassiveParser,
    build_rtu_frame,
    crc16_modbus,
    verify_crc16,
)
from hydrowitness.demo import DEMO_SECRETS, demo_profile
from hydrowitness.engine.maintenance import (
    MaintenanceAdvisory,
    PumpEnergyAndCycleMonitor,
    VibrationDriftMonitor,
    check_hydraulic_delivery,
)
from hydrowitness.schemas import ScadaSnapshot
from hydrowitness.service import HydroWitnessCore

ROOT = Path(__file__).resolve().parent.parent

RTU_MAP = {
    "tank_level_ft": {"fc": 3, "addr": 0, "type": "int16", "scale": 0.01},
    "pressure_psi": {"fc": 4, "addr": 0, "type": "uint16", "scale": 0.1},
    "demand_gpm": {"fc": 3, "addr": 4, "type": "float32"},
    "pumps": {
        "P1": {
            "status": {"fc": 1, "addr": 0},
            "flow_gpm": {"fc": 3, "addr": 10, "scale": 0.1},
        },
        "P2": {
            "status": {"fc": 2, "addr": 2},
        },
    },
}


def _req(unit: int, fc: int, addr: int, count: int) -> bytes:
    return build_rtu_frame(struct.pack(">BBHH", unit, fc, addr, count))


def _resp_regs(unit: int, fc: int, values: list[int]) -> bytes:
    data = b"".join(struct.pack(">H", v & 0xFFFF) for v in values)
    return build_rtu_frame(bytes([unit, fc, len(data)]) + data)


def _resp_bits(unit: int, fc: int, bits: list[int]) -> bytes:
    out = bytearray((len(bits) + 7) // 8)
    for i, b in enumerate(bits):
        if b:
            out[i // 8] |= 1 << (i % 8)
    return build_rtu_frame(bytes([unit, fc, len(out)]) + bytes(out))


# ------------------------------------------------------------------ Passive Modbus RTU


def test_crc16_modbus_known_vector_and_corruption():
    # Standard Modbus RTU test vector: unit 1, FC 3, addr 0, count 2 -> CRC 0x0BC4 (little-endian C4 0B)
    payload = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x02])
    assert crc16_modbus(payload) == 0x0BC4
    frame = build_rtu_frame(payload)
    assert frame.endswith(b"\xC4\x0B")
    assert verify_crc16(frame)
    # Flip a single bit: CRC must reject
    corrupt = bytearray(frame)
    corrupt[3] ^= 0x01
    assert not verify_crc16(bytes(corrupt))
    assert not verify_crc16(b"\x01\x03")


def test_passive_rtu_pairs_fc1_fc2_fc3_fc4_and_scales_values():
    p = ModbusRtuPassiveParser(unit=1, register_map=RTU_MAP)
    f_hi, f_lo = struct.unpack(">HH", struct.pack(">f", 183.5))

    # FC 3 block covering addr 0..10 (tank_level_ft=1420 -> 14.20, demand_gpm=183.5 at 4..5, P1 flow=1830 -> 183.0 at 10)
    regs = [1420, 0, 0, 0, f_hi, f_lo, 0, 0, 0, 0, 1830]
    assert p.feed_frame(_req(1, 3, 0, 11), now=100.0) is None
    s1 = p.feed_frame(_resp_regs(1, 3, regs), now=100.1)
    assert s1 is not None
    assert s1.tank_level_ft == pytest.approx(14.20)
    assert s1.demand_gpm == pytest.approx(183.5)
    assert s1.pump_flow_gpm["P1"] == pytest.approx(183.0)

    # FC 4 input register for pressure_psi (615 -> 61.5)
    assert p.feed_frame(_req(1, 4, 0, 1), now=101.0) is None
    s2 = p.feed_frame(_resp_regs(1, 4, [615]), now=101.1)
    assert s2 is not None and s2.pressure_psi == pytest.approx(61.5)

    # FC 1 coil for P1 status = True, FC 2 discrete input for P2 status = False
    assert p.feed_frame(_req(1, 1, 0, 4), now=102.0) is None
    s3 = p.feed_frame(_resp_bits(1, 1, [1, 0, 0, 0]), now=102.1)
    assert s3 is not None and s3.pump_status["P1"] is True

    assert p.feed_frame(_req(1, 2, 0, 4), now=103.0) is None
    s4 = p.feed_frame(_resp_bits(1, 2, [0, 0, 0, 0]), now=103.1)
    assert s4 is not None and s4.pump_status == {"P1": True, "P2": False}


def test_passive_rtu_disambiguates_8_byte_coil_reply():
    # Reading 20 coils yields byte_count=3, so the slave reply is 5+3=8 bytes long (same length as a master request).
    p = ModbusRtuPassiveParser(unit=1, register_map={"pumps": {"P1": {"status": {"fc": 1, "addr": 18}}}})
    assert p.feed_frame(_req(1, 1, 0, 20), now=10.0) is None
    bits = [0] * 20
    bits[18] = 1
    reply = _resp_bits(1, 1, bits)
    assert len(reply) == 8
    snap = p.feed_frame(reply, now=10.05)
    assert snap is not None and snap.pump_status == {"P1": True}


def test_passive_rtu_ignores_writes_exceptions_other_units_and_has_no_tx_path():
    p = ModbusRtuPassiveParser(unit=1, register_map=RTU_MAP)
    for name in ("write", "send", "sendall", "write_register", "write_coil", "write_registers", "write_coils"):
        assert not hasattr(p, name)
        assert not hasattr(ModbusRtuPassiveAdapter, name)

    # Write frames (FC 5, 6, 15, 16) must be ignored and clear any pending read.
    p.feed_frame(_req(1, 3, 0, 1), now=50.0)
    write_single_coil = build_rtu_frame(struct.pack(">BBHH", 1, 5, 0, 0xFF00))
    write_single_reg = build_rtu_frame(struct.pack(">BBHH", 1, 6, 0, 999))
    write_multi_reg = build_rtu_frame(struct.pack(">BBHHB", 1, 16, 0, 1, 2) + struct.pack(">H", 777))
    assert p.feed_frame(write_single_coil, now=50.1) is None
    assert p.feed_frame(write_single_reg, now=50.2) is None
    assert p.feed_frame(write_multi_reg, now=50.3) is None
    assert p.ignored_write_frames == 3

    # Exception reply and other unit ID and corrupt frame must not produce snapshots.
    exc_frame = build_rtu_frame(bytes([1, 0x83, 0x02]))
    assert p.feed_frame(exc_frame, now=51.0) is None
    assert p.feed_frame(_req(2, 3, 0, 1), now=52.0) is None
    assert p.other_unit_frames == 1
    assert p.feed_frame(b"\x01\x03\x00\x00\x00\x01\x00\x00", now=53.0) is None
    assert p.corrupt_frames == 1
    assert p.snapshots_emitted == 0


def test_passive_rtu_stream_framing_handles_chunked_traffic_and_noise():
    p = ModbusRtuPassiveParser(unit=1, register_map=RTU_MAP)
    wire = (
        b"\xFF\x00"  # line noise before valid frame
        + _req(1, 3, 0, 1)
        + _resp_regs(1, 3, [1550])
        + build_rtu_frame(struct.pack(">BBHH", 1, 6, 0, 100))  # ignored write
        + _req(1, 4, 0, 1)
        + _resp_regs(1, 4, [580])
    )
    snaps = []
    # Feed in awkward 3-byte chunks as an RS-485 UART buffer might deliver them
    for i in range(0, len(wire), 3):
        snaps.extend(p.feed_stream(wire[i : i + 3], now=200.0 + i * 0.01))
    assert len(snaps) == 2
    assert snaps[0].tank_level_ft == pytest.approx(15.50)
    assert snaps[1].tank_level_ft == pytest.approx(15.50)
    assert snaps[1].pressure_psi == pytest.approx(58.0)
    assert p.ignored_write_frames == 1


def test_passive_rtu_adapter_capture_file_tails_and_feeds_real_service(tmp_path):
    cap = tmp_path / "rs485_tap.bin"
    cap.write_bytes(_req(1, 3, 0, 1) + _resp_regs(1, 3, [1420]))
    cfg = {"type": "modbus_rtu_passive", "unit": 1, "capture_path": str(cap), "map": RTU_MAP}
    adapter = load_adapter(cfg)

    core = HydroWitnessCore(demo_profile(), dict(DEMO_SECRETS), clock=lambda: time.time())
    sent = poll_once(adapter, lambda payload: core.ingest_scada(ScadaSnapshot(**payload)), now=time.time())
    assert sent == 1
    st = core.evaluate()
    assert st["scada"]["tank_level_ft"] == pytest.approx(14.20)
    assert st["clock"]["ok"]

    # Second poll with no new bytes sends nothing
    assert adapter.read(time.time()) == []

    # Append a new overheard frame pair; only the new snapshot is emitted
    with open(cap, "ab") as fh:
        fh.write(_req(1, 1, 0, 1) + _resp_bits(1, 1, [1]))
    snaps = adapter.read(time.time())
    assert len(snaps) == 1 and snaps[0].pump_status["P1"] is True


def test_passive_rtu_adapter_rejects_bad_config_cleanly(tmp_path):
    with pytest.raises(AdapterError, match="map"):
        load_adapter({"type": "modbus_rtu_passive", "capture_path": "x.bin"})
    with pytest.raises(AdapterError, match="capture_path"):
        load_adapter({"type": "modbus_rtu_passive", "map": RTU_MAP})
    with pytest.raises(AdapterError, match="unit id"):
        load_adapter({"type": "modbus_rtu_passive", "unit": 0, "capture_path": "x.bin", "map": RTU_MAP})
    missing = load_adapter({"type": "modbus_rtu_passive", "capture_path": str(tmp_path / "missing.bin"), "map": RTU_MAP})
    with pytest.raises(AdapterError, match="cannot read RTU capture"):
        missing.read(0.0)


# ------------------------------------------------------------------ Bearing-Wear Drift Monitor


def test_vibration_drift_learns_baseline_and_respects_user_band():
    mon = VibrationDriftMonitor(
        default_threshold_pct=8.0,
        baseline_runtime_s=3600.0,
        min_baseline_samples=10,
        consecutive_required=3,
    )
    # Stopped samples are ignored
    assert mon.observe("P1", 0.01, t=0.0, running=False) is None

    # Learn baseline around 0.400 g over 1 hour (10 samples)
    for i in range(10):
        assert mon.observe("P1", 0.400, t=i * 400.0, running=True) is None
    assert mon.baseline_rms("P1") == pytest.approx(0.400)

    # Single transient spike above +8% must NOT trigger
    assert mon.observe("P1", 0.450, t=4100.0, running=True) is None
    # Normal reading resets streak
    assert mon.observe("P1", 0.405, t=4200.0, running=True) is None

    # User lowers band for P1 to +5% (sensitive bearing)
    assert mon.set_threshold("P1", 5.0) == 5.0
    assert mon.get_threshold("P1") == 5.0
    assert mon.observe("P1", 0.425, t=4300.0, running=True) is None  # +6.25% (#1)
    assert mon.observe("P1", 0.426, t=4400.0, running=True) is None  # +6.50% (#2)
    adv = mon.observe("P1", 0.428, t=4500.0, running=True)  # +7.00% (#3 -> fires)
    assert isinstance(adv, MaintenanceAdvisory)
    assert adv.kind == "vibration_drift"
    assert adv.severity == "maintenance_advisory"
    assert adv.affects_cyber_trust is False
    assert adv.drift_pct == pytest.approx(7.0)
    assert adv.threshold_pct == 5.0
    assert adv.as_dict()["affects_cyber_trust"] is False

    # Raising band to 10% silences the +7% drift
    mon.set_threshold("P1", 10.0)
    assert mon.observe("P1", 0.428, t=4600.0, running=True) is None


def test_vibration_drift_reset_baseline_after_pump_rebuild():
    mon = VibrationDriftMonitor(default_threshold_pct=8.0, baseline_runtime_s=100.0, min_baseline_samples=4, consecutive_required=2)
    for i in range(4):
        mon.observe("P1", 0.300, t=i * 40.0, running=True)
    assert mon.baseline_rms("P1") == pytest.approx(0.300)

    # Rebuild changes nominal vibration to 0.380 g; operator resets baseline
    mon.reset_baseline("P1", reason="new bearings and shaft alignment")
    assert mon.baseline_rms("P1") is None
    for i in range(4):
        assert mon.observe("P1", 0.380, t=1000.0 + i * 40.0, running=True) is None
    assert mon.baseline_rms("P1") == pytest.approx(0.380)
    # Normal post-rebuild operation produces zero alerts
    assert mon.observe("P1", 0.385, t=1200.0, running=True) is None


def test_vibration_drift_rejects_out_of_range_thresholds():
    with pytest.raises(ValueError, match="between 5% and 25%"):
        VibrationDriftMonitor(default_threshold_pct=2.0)
    mon = VibrationDriftMonitor()
    with pytest.raises(ValueError, match="between 5% and 25%"):
        mon.set_threshold("P1", 30.0)
    assert mon.set_threshold("P1", 5.0) == 5.0
    assert mon.set_threshold("P1", 25.0) == 25.0


# ------------------------------------------------------------------ Hydraulic Delivery Check (L25)


def test_hydraulic_delivery_flags_spinning_motor_with_zero_flow_or_low_pressure():
    # Stopped motor -> no mismatch
    assert check_hydraulic_delivery("P1", motor_running=False, flow_switch_ok=False, discharge_delta_psi=0.0) is None
    # Healthy running motor with flow and head rise -> no mismatch
    assert check_hydraulic_delivery("P1", motor_running=True, flow_switch_ok=True, discharge_delta_psi=22.0) is None

    # Spinning motor with flow switch = False and falling tank -> flags hydraulic check advisory (not cyber lockout)
    adv = check_hydraulic_delivery(
        "P1",
        motor_running=True,
        t=500.0,
        flow_switch_ok=False,
        discharge_delta_psi=1.2,
        min_expected_delta_psi=5.0,
        tank_falling=True,
    )
    assert isinstance(adv, MaintenanceAdvisory)
    assert adv.kind == "hydraulic_delivery_mismatch"
    assert adv.severity == "hydraulic_check"
    assert adv.affects_cyber_trust is False
    assert "zero flow" in adv.summary and "1.2 psi" in adv.summary and "tank level is falling" in adv.summary


# ------------------------------------------------------------------ Advisory-Only Dashboard Notice & Live API Integration


def test_advisory_only_notice_and_transport_controls_in_dashboard_and_web_demo():
    dash = (ROOT / "hydrowitness" / "static" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "site" / "demo" / "app.html").read_text(encoding="utf-8")
    for html in (dash, app):
        assert 'id="advisorybar"' in html
        assert "Advisory only" in html
        assert "never overrides SCADA" in html
        assert 'data-focus="drillbar-pause"' in html
        assert 'data-focus="drillbar-step"' in html
        assert 'id="maintenance"' in html
        assert "Loading HydroWitness" in html


def test_maintenance_wired_into_core_and_api_never_alters_cyber_trust():
    from fastapi.testclient import TestClient
    from hydrowitness.api import create_app

    prof = demo_profile()
    for p in prof.pumps:
        p.node_id = None
    app = create_app(prof, {}, token="tok", run_background=False)
    client = TestClient(app)
    hdr = {"Authorization": "Bearer tok"}
    # Post a fresh healthy SCADA snapshot so cyber trust starts strictly green with score 0.0
    r_scada = client.post(
        "/api/scada",
        json={"t": time.time(), "tank_level_ft": 20.0, "pressure_psi": 26.0, "demand_gpm": 150.0,
              "pump_status": {"P1": True, "P2": False}, "pump_flow_gpm": {"P1": 180.0, "P2": 0.0}},
        headers=hdr,
    )
    assert r_scada.status_code == 200
    before = client.get("/api/state", headers=hdr).json()["trust"]
    assert before["state"] == "green" and before["score"] == 0.0

    core = app.state.hw.live
    core.maintenance = VibrationDriftMonitor(
        default_threshold_pct=8.0,
        baseline_runtime_s=100.0,
        min_baseline_samples=4,
        consecutive_required=2,
    )

    # Seed normal baseline via API
    for i in range(4):
        r = client.post("/api/maintenance/vibration", json={"pump_id": "P1", "rms_g": 0.400, "running": True, "t": i * 40.0}, headers=hdr)
        assert r.status_code == 200 and r.json()["advisory"] is None

    # Operator lowers band to 6%
    r = client.put("/api/maintenance/threshold/P1", json={"threshold_pct": 6.0}, headers=hdr)
    assert r.status_code == 200 and r.json()["threshold_pct"] == 6.0

    # Two consecutive +10% readings raise a non-cyber advisory while trust remains green
    r1 = client.post("/api/maintenance/vibration", json={"pump_id": "P1", "rms_g": 0.440, "running": True, "t": 200.0}, headers=hdr)
    assert r1.status_code == 200 and r1.json()["advisory"] is None
    r2 = client.post("/api/maintenance/vibration", json={"pump_id": "P1", "rms_g": 0.442, "running": True, "t": 210.0}, headers=hdr)
    assert r2.status_code == 200 and r2.json()["advisory"]["kind"] == "vibration_drift"
    assert r2.json()["advisory"]["affects_cyber_trust"] is False

    # Hydraulic delivery check flags spinning motor with zero flow
    rh = client.post(
        "/api/maintenance/hydraulic-check",
        json={"pump_id": "P1", "motor_running": True, "flow_switch_ok": False, "discharge_delta_psi": 1.0, "tank_falling": True, "t": 220.0},
        headers=hdr,
    )
    assert rh.status_code == 200 and rh.json()["advisory"]["kind"] == "hydraulic_delivery_mismatch"

    # /api/state exposes both advisories while trust stays green
    st = client.get("/api/state", headers=hdr).json()
    assert st["trust"]["state"] == "green"
    assert len(st["maintenance_advisories"]) == 2
    assert all(a["affects_cyber_trust"] is False for a in st["maintenance_advisories"])
    assert st["maintenance_thresholds"]["P1"] == 6.0

    # Baseline reset clears vibration drift advisory
    rr = client.post("/api/maintenance/reset/P1", json={"reason": "bearing replacement"}, headers=hdr)
    assert rr.status_code == 200
    st2 = client.get("/api/state", headers=hdr).json()
    assert [a["kind"] for a in st2["maintenance_advisories"]] == ["hydraulic_delivery_mismatch"]


def test_pump_energy_and_cycle_monitor_flags_short_cycling_and_wasted_energy():
    mon = PumpEnergyAndCycleMonitor(rated_kw=10.0, tariff_usd_per_kwh=0.15, max_starts_per_hour=4, wasted_advisory_s=300.0)
    t = 1000.0
    # 4 rapid STOPPED -> RUNNING cycles within one hour trigger non-cyber short_cycling
    last_advs = []
    for _ in range(4):
        mon.observe("P1", running=False, t=t)
        t += 60.0
        last_advs = mon.observe("P1", running=True, t=t, delivering_water=True)
        t += 60.0
    assert any(a.kind == "short_cycling" and a.affects_cyber_trust is False for a in last_advs)

    # Sustained dead-head spin (6 minutes = 360 s with zero water delivery) triggers energy_waste
    t -= 60.0  # align cleanly to last observe timestamp so each step below is exactly 60 s
    advs = []
    for _ in range(6):
        t += 60.0
        advs = mon.observe("P1", running=True, t=t, delivering_water=False)
    ew = next(a for a in advs if a.kind == "energy_waste")
    assert ew.affects_cyber_trust is False
    assert "kWh" in ew.summary and "$" in ew.summary

    s = mon.summary(t)["P1"]
    assert s["status"] == "watch"
    assert s["starts_last_hour"] == 4
    assert s["wasted_kwh"] == pytest.approx(1.0, abs=0.05)   # 6 min = 0.1 h * 10 kW = 1.0 kWh
    assert s["wasted_usd"] == pytest.approx(0.15, abs=0.01)


def test_core_exposes_pump_health_summary_without_altering_cyber_trust():
    from hydrowitness.sim.drills import DrillRunner

    r = DrillRunner("frozen_screen", seed=1)
    v = r.last_view
    assert v["trust"]["state"] == "green"
    assert "pump_health" in v and "P2" in v["pump_health"]
    assert v["pump_health"]["P2"]["runtime_min"] > 0
    assert v["pump_health"]["P2"]["wasted_kwh"] == 0.0
    assert v["pump_health"]["P2"]["status"] == "normal"
