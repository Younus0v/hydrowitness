"""Live real-wire industrial protocol and mTLS integration tests (Modbus TCP, OPC UA, Modbus RTU, mTLS)."""
from __future__ import annotations

import json
from pathlib import Path

from tools import live_protocol_bench as lpb

ROOT = Path(__file__).resolve().parent.parent


def test_live_modbus_tcp_end_to_end_read_only_and_red_escalation():
    r = lpb.run_modbus_tcp_bench()
    assert r["passed"] is True
    assert r["write_fcs_on_wire"] == 0
    assert r["client_write_attempts_blocked"] == 6
    assert r["forged_plc_final_state"] == "red"
    assert r["disconnect_handled"] is True
    assert r["reconnect_recovered"] is True
    assert r["evidence_log_chain_valid"] is True


def test_live_opcua_server_end_to_end_and_red_escalation():
    r = lpb.run_opcua_bench()
    assert r["passed"] is True
    assert r["live_polls_completed"] == 7
    assert r["forged_plc_final_state"] == "red"
    assert r["shutdown_error_handled"] is True
    assert r["evidence_log_chain_valid"] is True


def test_passive_modbus_rtu_crc16_and_write_ignore():
    r = lpb.run_modbus_rtu_passive_bench()
    assert r["passed"] is True
    assert r["corrupt_crc_rejected"] == 2
    assert r["write_frames_ignored"] == 2
    assert r["zero_tx_methods_verified"] is True


def test_live_mtls_handshake_accepts_valid_and_rejects_untrusted():
    r = lpb.run_mtls_handshake_bench()
    assert r["passed"] is True
    assert r["valid_node_cert_accepted"] is True
    assert r["verified_client_cn"] == "NB"
    assert r["missing_client_cert_rejected"] is True
    assert r["rogue_ca_client_cert_rejected"] is True


def test_saved_protocol_bench_report_is_current_and_passing():
    data = json.loads((ROOT / "results" / "protocol_bench.json").read_text(encoding="utf-8"))
    assert data["all_passed"] is True
    assert data["passed_count"] == 4
    assert (ROOT / "results" / "protocol_bench.md").read_text(encoding="utf-8") == lpb.render_markdown(data)
