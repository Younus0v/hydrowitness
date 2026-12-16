"""Tests for BLE passive walk-by beacon, read-only IEEE 1815 DNP3 parser, auto hydraulic delivery, and 3D enclosure STLs."""
from __future__ import annotations

import struct
from pathlib import Path

import pytest

from hydrowitness.adapters import AdapterError, load_adapter
from hydrowitness.adapters.ble_walkby import (
    BEACON_LEN,
    WalkByReceiver,
    decode_walkby_beacon,
    encode_walkby_beacon,
)
from hydrowitness.adapters.dnp3_readonly import (
    Dnp3PassiveParser,
    build_dnp3_frame,
    crc16_dnp3,
    verify_dnp3_block,
)
from hydrowitness.demo import DEMO_SECRETS, demo_profile
from hydrowitness.schemas import ScadaSnapshot
from hydrowitness.security.nodesig import make_wire
from hydrowitness.service import HydroWitnessCore
from tools import build_enclosure_stl as stl_tool

ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ BLE passive walk-by beacon
def test_ble_walkby_beacon_roundtrip_auth_and_anti_replay():
    secret = DEMO_SECRETS["NB"]
    secrets = {"NB": secret}
    pkt = encode_walkby_beacon(
        secret,
        node_id="NB",
        boot=49,
        seq=12,
        state="R",
        confidence=960,
        acc_state="R",
        mic_state="R",
        mains_ok=True,
        offline=False,
    )
    assert len(pkt) == BEACON_LEN
    ok, reason, rd = decode_walkby_beacon(pkt, secrets, rssi_dbm=-62)
    assert ok and reason == "ok" and rd is not None
    assert rd.node_id == "NB" and rd.boot == 49 and rd.seq == 12
    assert rd.state == "R" and rd.confidence == 960 and rd.acc_state == "R" and rd.mic_state == "R"
    assert rd.mains_ok is True and rd.offline is False and rd.rssi_dbm == -62

    # Tampering any payload byte fails HMAC verification
    tampered = bytearray(pkt)
    tampered[9] ^= 0x03
    ok_t, reason_t, _ = decode_walkby_beacon(bytes(tampered), secrets)
    assert not ok_t and reason_t == "bad_signature"

    # Unknown node rejected
    ok_u, reason_u, _ = decode_walkby_beacon(pkt, {"NA": DEMO_SECRETS["NA"]})
    assert not ok_u and reason_u == "unknown_node"

    # Stateful anti-replay receiver
    rx = WalkByReceiver(secrets)
    assert rx.ingest(pkt)[0] is True
    assert rx.ingest(pkt) == (False, "replay", None)
    pkt2 = encode_walkby_beacon(
        secret, node_id="NB", boot=49, seq=13, state="S", confidence=950,
        acc_state="S", mic_state="S", mains_ok=True, offline=True,
    )
    ok2, _, rd2 = rx.ingest(pkt2)
    assert ok2 and rd2 is not None and rd2.state == "S" and rd2.offline is True
    assert rx.accepted == 2 and rx.rejected == 1


# ------------------------------------------------------------------ IEEE 1815 DNP3 read-only
def test_dnp3_crc16_matches_ieee_1815_specification_vector():
    # Official IEEE 1815 Data Link header test vector: 05 64 05 C0 01 00 00 04 -> CRC bytes E9 21 (0x21E9 LE)
    hdr = bytes.fromhex("05 64 05 C0 01 00 00 04")
    crc = crc16_dnp3(hdr)
    assert struct.pack("<H", crc) == bytes.fromhex("E9 21")
    assert verify_dnp3_block(hdr + bytes.fromhex("E9 21")) is True
    assert verify_dnp3_block(hdr + bytes.fromhex("E9 22")) is False


def test_dnp3_passive_decodes_binary_and_analog_inputs_and_ignores_controls(tmp_path):
    pmap = {
        "tank_level_ft": {"group": 30, "index": 0, "scale": 0.01},
        "pressure_psi": {"group": 30, "index": 1, "scale": 0.1},
        "demand_gpm": {"group": 30, "index": 2, "scale": 1.0},
        "pumps": {
            "P1": {"status": {"group": 1, "index": 0}, "flow_gpm": {"group": 30, "index": 3}},
            "P2": {"status": {"group": 1, "index": 1}},
        },
    }
    parser = Dnp3PassiveParser(outstation_addr=10, point_map=pmap)

    # Build App Response (FC 0x81) with IIN=0x0000 + Group 1 Var 2 (2 binaries: P1 ON, P2 OFF)
    # + Group 30 Var 4 (4 x 16-bit analogs: level=1825, psi=253, demand=175, p1_flow=250)
    app = bytearray([0xC0, 0xC0, 0x81, 0x00, 0x00])  # transport FIN|FIR, app ctrl, FC 0x81, IIN(2)
    app += bytes([1, 2, 0x00, 0, 1, 0x81, 0x01])      # Group 1 Var 2: idx 0..1 (bit7=1 ON, bit7=0 OFF)
    app += bytes([30, 4, 0x00, 0, 3]) + struct.pack("<hhhh", 1825, 253, 175, 250)
    frame = build_dnp3_frame(src=10, dst=1, ctrl=0x44, user_data=bytes(app))

    snap = parser.feed_frame(frame, 1_800_000_000.0)
    assert snap is not None
    assert snap.tank_level_ft == pytest.approx(18.25)
    assert snap.pressure_psi == pytest.approx(25.3)
    assert snap.demand_gpm == pytest.approx(175.0)
    assert snap.pump_status == {"P1": True, "P2": False}
    assert snap.pump_flow_gpm["P1"] == pytest.approx(250.0)

    # Corrupt CRC rejected
    bad = bytearray(frame)
    bad[-1] ^= 0xFF
    assert parser.feed_frame(bytes(bad), 1_800_000_010.0) is None
    assert parser.corrupt_frames == 1

    # Control / write function codes ignored (WRITE 0x02, SELECT 0x03, OPERATE 0x04, DIRECT_OPERATE 0x05)
    for fc in (0x02, 0x03, 0x04, 0x05, 0x0D):
        ctl = build_dnp3_frame(src=1, dst=10, ctrl=0xC4, user_data=bytes([0xC0, 0xC0, fc, 0x0C, 0x01]))
        assert parser.feed_frame(ctl, 1_800_000_020.0) is None
    assert parser.ignored_control_frames == 5
    assert not any(hasattr(parser, m) for m in ("write", "send", "select", "operate", "direct_operate"))

    # File-capture adapter via load_adapter("dnp3_passive")
    cap = tmp_path / "dnp3_capture.hex"
    cap.write_text(f"# captured frames\n{frame.hex()}\n", encoding="utf-8")
    adapter = load_adapter({"type": "dnp3_passive", "outstation": 10, "capture_file": str(cap), "map": pmap})
    snaps = adapter.read(1_800_000_030.0)
    assert len(snaps) == 1 and snaps[0].tank_level_ft == pytest.approx(18.25)

    # Active DNP3 polling still explicitly reported as not built
    with pytest.raises(AdapterError, match="dnp3 is not built"):
        load_adapter({"type": "dnp3"})


# ------------------------------------------------------------------ Auto hydraulic delivery check
def test_core_evaluate_auto_flags_sheared_coupling_without_altering_cyber_trust():
    now_box = [1_800_050_000.0]
    core = HydroWitnessCore(demo_profile(), dict(DEMO_SECRETS), clock=lambda: now_box[0], name="hyd_test")

    def step(flow_p1: float, level: float, seq: int) -> dict:
        now_box[0] += 10.0
        core.ingest_scada(ScadaSnapshot(
            t=now_box[0], tank_level_ft=level, pressure_psi=25.1, demand_gpm=170.0,
            pump_status={"P1": True, "P2": False}, pump_flow_gpm={"P1": flow_p1, "P2": 0.0},
        ))
        core.ingest_node(make_wire(
            DEMO_SECRETS["NA"], n="NA", b=1, s=seq, t_ms=int(now_box[0] * 1000),
            k="ev", st="R", c=960, ca="R", cm="R", p=1, f="test1234",
        ), now_box[0])
        core.ingest_node(make_wire(
            DEMO_SECRETS["NB"], n="NB", b=1, s=seq, t_ms=int(now_box[0] * 1000),
            k="ev", st="S", c=960, ca="S", cm="S", p=1, f="test1234",
        ), now_box[0])
        return core.evaluate(now_box[0])

    # 35 s of normal operation with healthy flow -> GREEN, 0 maintenance advisories
    for i in range(1, 5):
        v = step(250.0, 18.0 + i * 0.005, i)
    assert v["trust"]["state"] == "green"
    assert v["maintenance_advisories"] == []

    # Motor still physically spinning + SCADA claims P1 ON, but flow drops to 0 (sheared coupling / closed valve)
    # Must stay strictly non-cyber advisory (affects_cyber_trust=False)
    v2 = step(0.0, 18.01, 5)
    assert v2["trust"]["state"] == "green"
    advisories = [a for a in v2["maintenance_advisories"] if a["kind"] == "hydraulic_delivery_mismatch"]
    assert len(advisories) == 1
    assert advisories[0]["pump_id"] == "P1"
    assert advisories[0]["affects_cyber_trust"] is False

    # Flow returns -> advisory clears cleanly
    v3 = step(245.0, 18.02, 6)
    assert v3["maintenance_advisories"] == []


# ------------------------------------------------------------------ 3D-printable enclosure CAD/STL
def test_3d_printable_enclosure_stls_are_current_and_watertight():
    assert (ROOT / "hardware" / "enclosure" / "witness_node_enclosure.scad").is_file()
    parts = stl_tool.build_all()
    for name, (expected, meta) in parts.items():
        p = ROOT / "hardware" / "enclosure" / name
        assert p.is_file(), f"missing {p}"
        actual = p.read_bytes()
        assert actual == expected
        assert meta["closed_volume_match"] is True
        assert meta["volume_cm3"] > 10.0
        parsed = stl_tool.verify_stl_binary(actual)
        assert parsed["triangles"] == meta["triangles"]
        assert parsed["volume_cm3"] == pytest.approx(meta["volume_cm3"], abs=0.05)
