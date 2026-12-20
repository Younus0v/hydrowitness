"""Tests for tools/analyze_pilot_log.py real-pump field pilot analyzer."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import analyze_pilot_log as P  # noqa: E402


def test_csv_pilot_analysis_captures_short_cycles_energy_waste_and_unflattering_metrics(tmp_path):
    csv_path = tmp_path / "booster_pilot.csv"
    lines = ["t,state,confidence,acc_state,mic_state,rms_g,flow_gpm,mains_ok,i2c_errs,mic_errs"]
    t = 1_700_000_000.0
    # 6 rapid short cycles within 1 hour
    for _ in range(6):
        lines.append(f"{t},STOPPED,0.95,S,S,0.02,0.0,1,0,0")
        t += 60.0
        lines.append(f"{t},RUNNING,0.95,R,R,0.40,120.0,1,0,0")
        t += 60.0
    # 10 minutes of dead-head running (zero flow while motor spins) + higher RMS drift
    for _ in range(10):
        t += 60.0
        lines.append(f"{t},RUNNING,0.94,R,R,0.46,0.0,1,0,0")
    # 1 communication dropout (10 min gap) + 1 UNKNOWN window + 1 mains power loss
    t += 600.0
    lines.append(f"{t},UNKNOWN,0.40,R,S,0.05,0.0,0,1,0")
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    rows = P.load_pilot_rows(csv_path, pump_id="P1")
    res = P.analyze_pilot(
        rows,
        pump_id="P1",
        facility_name="Sample Municipal Booster Station",
        rated_kw=12.0,
        tariff_usd_per_kwh=0.10,
        max_starts_per_hour=6,
        operator_quote="Caught our float switch chattering twice on Tuesday.",
        operator_attribution="Tariq M., Building Maintenance Lead",
    )
    assert res["total_motor_starts"] == 6
    assert res["peak_starts_per_hour"] == 6
    assert len(res["short_cycle_events"]) >= 1
    assert len(res["energy_waste_events"]) >= 1
    assert res["wasted_kwh"] > 1.5
    assert res["vibration_drift_pct"] is not None and res["vibration_drift_pct"] > 10.0
    # Unflattering data quality stats are preserved honestly
    assert res["communication_dropouts"] == 1
    assert res["state_counts"]["UNKNOWN"] == 1
    assert res["power_loss_events"] == 1
    assert res["max_i2c_errors"] == 1

    md = P.render_markdown(res)
    assert "Sample Municipal Booster Station" in md
    assert "Honest Data Quality & Unflattering Metrics" in md
    assert "Tariq M., Building Maintenance Lead" in md


def test_jsonl_evidence_log_pilot_analysis(tmp_path):
    jpath = tmp_path / "evidence.jsonl"
    recs = [
        {"ts": 100.0, "source": "scada", "type": "digest", "content": {"pump_flow_gpm": {"P1": 150.0}}},
        {"ts": 105.0, "source": "node:NA", "type": "node_state", "content": {"state": "STOPPED", "confidence": 0.95, "mains_ok": True}},
        {"ts": 165.0, "source": "node:NA", "type": "node_state", "content": {"state": "RUNNING", "confidence": 0.96, "mains_ok": True}},
        {"ts": 225.0, "source": "node:NA", "type": "node_state", "content": {"state": "RUNNING", "confidence": 0.96, "mains_ok": True}},
    ]
    jpath.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    rows = P.load_pilot_rows(jpath, pump_id="P1", node_id="NA")
    res = P.analyze_pilot(rows, pump_id="P1", rated_kw=10.0, tariff_usd_per_kwh=0.13)
    assert res["total_motor_starts"] == 1
    assert res["runtime_hours"] > 0
    assert res["wasted_kwh"] == 0.0
