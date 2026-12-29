"""Regression tests for hydraulic clock, schema validation, ingestion framing, and restart durability."""
from __future__ import annotations

import json
import math

import pytest

from hydrowitness.adapters.base import AdapterError, poll_once
from hydrowitness.adapters.dnp3_readonly import Dnp3PassiveAdapter
from hydrowitness.adapters.historian_csv import HistorianCsvAdapter
from hydrowitness.alerts import AlertManager
from hydrowitness.engine.maintenance import PumpEnergyAndCycleMonitor, VibrationDriftMonitor
from hydrowitness.engine.time_to_trouble import CreditedFlow, LevelReading, compute_clock
from hydrowitness.evidence_log import EvidenceLog
from hydrowitness.schemas import Command, ScadaSnapshot, SiteProfile


def _simple_profile() -> SiteProfile:
    return SiteProfile(
        tank_area_sqft=100.0,
        tank_height_ft=30.0,
        tank_floor_elev_ft=0.0,
        critical_point_elev_ft=0.0,
        min_pressure_psi=1.0,
        headloss_margin_ft=0.0,
        setup_uncertainty_ft=0.0,
        peak_demand_gpm=100.0,
        typical_demand_gpm_by_hour=[50.0] * 24,
    )


def test_below_threshold_tank_never_hides_as_not_falling_when_recovering():
    prof = _simple_profile()
    # Effective level (1.0 - 0.5 = 0.5 ft) is already below l_min (2.31 ft) even though inflow > peak demand.
    res = compute_clock(
        prof,
        0.0,
        LevelReading(1.0, 0.0, "operator"),
        [CreditedFlow("P1", 150.0, 0.0, "operator")],
    )
    assert res.ok is True
    assert res.state == "empty"
    assert res.worst_min == 0.0
    assert res.worst_level_now_ft < res.l_min_ft
    assert any("already at or below" in note for note in res.notes)


def test_staggered_inflow_credits_integrate_piecewise_without_phantom_storage():
    prof = _simple_profile()
    res = compute_clock(
        prof,
        600.0,
        LevelReading(20.0, 0.0, "operator"),
        [
            CreditedFlow("P1", 20.0, 0.0, "operator"),
            CreditedFlow("P2", 20.0, 600.0, "operator"),
        ],
    )
    # Over [0, 600 s], only P1 (20 gpm) is active: net outflow = 80 gpm * 10 min = 800 gal.
    gpf = 100.0 * 7.48052
    expected_level_w = 20.0 - 800.0 / gpf - res.uncertainty_ft
    expected_worst_min = (expected_level_w - res.l_min_ft) * gpf / 60.0
    assert res.worst_level_now_ft == pytest.approx(expected_level_w, abs=1e-6)
    assert res.worst_min == pytest.approx(expected_worst_min, abs=1e-4)

    # Order of CreditedFlow entries must not affect result.
    res_rev = compute_clock(
        prof,
        600.0,
        LevelReading(20.0, 0.0, "operator"),
        [
            CreditedFlow("P2", 20.0, 600.0, "operator"),
            CreditedFlow("P1", 20.0, 0.0, "operator"),
        ],
    )
    assert res_rev.worst_min == pytest.approx(res.worst_min, abs=1e-9)


def test_site_profile_rejects_invalid_geometry_and_zero_demand():
    for bad in (
        dict(tank_area_sqft=-1.0),
        dict(tank_diameter_ft=-4.0),
        dict(tank_area_sqft=10.0, tank_height_ft=-5.0),
        dict(tank_area_sqft=10.0, peak_demand_gpm=0.0, typical_demand_gpm_by_hour=[0.0] * 24),
        dict(tank_area_sqft=float("nan")),
        dict(tank_area_sqft=10.0, min_pressure_psi=-1.0),
    ):
        with pytest.raises(ValueError):
            SiteProfile(**bad)


def test_scada_snapshot_and_command_reject_nonfinite_values():
    with pytest.raises(ValueError):
        ScadaSnapshot(t=float("inf"), tank_level_ft=10.0)
    with pytest.raises(ValueError):
        ScadaSnapshot(t=100.0, tank_level_ft=float("nan"))
    with pytest.raises(ValueError):
        ScadaSnapshot(t=100.0, pump_flow_gpm={"P1": float("inf")})
    with pytest.raises(ValueError):
        Command(t=float("nan"), pump_id="P1", action="START")
    ok = ScadaSnapshot(t=100.0, tank_level_ft=15.0, pressure_psi=25.0)
    assert math.isfinite(ok.t)


def test_vibration_baseline_requires_accumulated_exposure_not_sparse_wall_time():
    mon = VibrationDriftMonitor(baseline_runtime_s=3600.0, min_baseline_samples=3, max_sample_gap_s=600.0)
    for t in (0.0, 1.0, 3600.0):
        mon.observe("P1", 1.0, t, running=True)
    # Only 1 s of valid running exposure occurred (3599 s gap exceeded max_sample_gap_s).
    assert mon.baseline_rms("P1") is None


def test_energy_monitor_status_recovers_when_delivery_returns_while_preserving_totals():
    mon = PumpEnergyAndCycleMonitor(wasted_advisory_s=30.0)
    mon.observe("P1", running=True, t=0.0, delivering_water=False)
    advs = mon.observe("P1", running=True, t=30.0, delivering_water=False)
    assert any(a.kind == "energy_waste" for a in advs)
    assert mon.summary(30.0)["P1"]["status"] == "watch"

    # Delivery recovers: status returns to normal, while cumulative wasted_kwh stays recorded.
    advs_ok = mon.observe("P1", running=True, t=60.0, delivering_water=True)
    assert not any(a.kind == "energy_waste" for a in advs_ok)
    s = mon.summary(60.0)["P1"]
    assert s["status"] == "normal"
    assert s["wasted_kwh"] > 0.0


def test_historian_csv_bad_numeric_raises_adapter_error_caught_by_poll_once(tmp_path):
    csv_file = tmp_path / "historian.csv"
    csv_file.write_text("t,level\n1,broken\n", encoding="utf-8")
    adapter = HistorianCsvAdapter(
        {"path": str(csv_file), "time_format": "epoch", "columns": {"t": "t", "tank_level_ft": "level"}}
    )
    with pytest.raises(AdapterError):
        adapter.read(1.0)
    posted = []
    assert poll_once(adapter, posted.append, now=1.0) == 0
    assert posted == []


def test_dnp3_capture_adapter_buffers_partial_lines_and_handles_truncation(tmp_path):
    cap = tmp_path / "capture.txt"
    cap.write_text("ab", encoding="utf-8")
    adapter = Dnp3PassiveAdapter({"capture_file": str(cap), "map": {}})
    seen: list[str] = []
    adapter.parser.feed_frame = lambda frame, now: (seen.append(frame.hex()), None)[1]

    adapter.read(0.0)
    assert seen == []
    with cap.open("a", encoding="utf-8") as fh:
        fh.write("cd\n")
    adapter.read(1.0)
    assert seen == ["abcd"]

    # File truncated/rotated to shorter length: resets cleanly and reads new complete line.
    cap.write_text("ef\n", encoding="utf-8")
    adapter.read(2.0)
    assert seen == ["abcd", "ef"]
    assert adapter.truncation_resets == 1


def test_evidence_log_quarantines_torn_final_line_but_rejects_corrupt_interior(tmp_path):
    path = tmp_path / "evidence.jsonl"
    log = EvidenceLog(str(path))
    log.append("scada", "snap", {"ok": True}, ts=10.0)
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"unfinished":')

    recovered = EvidenceLog(str(path))
    assert recovered.recovered_torn_tail is True
    assert len(recovered.records) == 1
    assert recovered.verify()[0] is True
    assert (tmp_path / "evidence.jsonl.torn_tail").exists()

    # Interior corruption must still raise rather than being silently dropped.
    bad_interior = tmp_path / "interior.jsonl"
    bad_interior.write_text('{"bad":\n' + json.dumps(recovered.records[0]) + "\n", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        EvidenceLog(str(bad_interior))


def test_alert_manager_persists_pending_outbox_across_restart(tmp_path):
    state_file = str(tmp_path / "alert_outbox.json")
    mgr1 = AlertManager(sinks=[lambda event: False], deferred=True, state_path=state_file)
    mgr1.on_state(100.0, "green", "red", "P2 disagreement", "local test", [])
    assert mgr1.delivery(100.0)["waiting"] == 1

    delivered: list[dict] = []
    mgr2 = AlertManager(sinks=[lambda event: (delivered.append(event), True)[1]], deferred=True, state_path=state_file)
    assert mgr2.delivery(100.0)["waiting"] == 1
    assert mgr2.deliver_pending(100.0) == 1
    assert len(delivered) == 1
    assert mgr2.delivery(100.0)["waiting"] == 0


def test_pilot_log_html_report_escapes_fields_and_states_estimate(tmp_path):
    from tools import analyze_pilot_log as apl

    csv_path = tmp_path / "booster.csv"
    csv_path.write_text(
        "t,state,confidence,acc_state,mic_state,rms_g,flow_gpm,mains_ok,i2c_errs,mic_errs\n"
        "0,STOPPED,0.99,STOPPED,STOPPED,0.02,0,1,0,0\n"
        "60,RUNNING,0.98,RUNNING,RUNNING,0.61,45,1,0,0\n"
        "420,RUNNING,0.98,RUNNING,RUNNING,0.62,0,1,0,0\n"
        "780,RUNNING,0.98,RUNNING,RUNNING,0.64,0,1,0,0\n"
        "1080,STOPPED,0.99,STOPPED,STOPPED,0.02,0,1,0,0\n",
        encoding="utf-8",
    )
    out_stem = tmp_path / "pilot_report"
    rc = apl.main([
        "--log", str(csv_path),
        "--facility", "North <Booster> & Tank",
        "--pump", "P1",
        "--quote", "Caught <script>deadhead</script> run.",
        "--out", str(out_stem),
        "--html",
    ])
    assert rc == 0
    html_text = out_stem.with_suffix(".html").read_text(encoding="utf-8")
    assert "North &lt;Booster&gt; &amp; Tank" in html_text
    assert "<script>" not in html_text
    assert "modeled estimates (rated kW x observed runtime)" in html_text
    assert "Attention Recommended" in html_text


def test_homepage_and_demo_include_guided_attack_replay_controls():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    idx = (root / "site" / "index.html").read_text(encoding="utf-8")
    demo = (root / "site" / "demo.html").read_text(encoding="utf-8")
    assert 'id="hero-watch-attack"' in idx
    assert 'data-scope-scen="frozen"' in idx and 'data-scope-scen="replay"' in idx and 'data-scope-scen="forged"' in idx
    assert 'id="scope-clock"' in idx and 'id="scope-alert"' in idx and 'id="wave-sound"' in idx
    assert 'id="demo-watch-replay"' in demo
