"""Regression tests for external engineering feedback fixes (Review 4, Dec 20, 2026)."""
from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from hydrowitness.api import create_app
from hydrowitness.demo import DEMO_SECRETS, demo_profile
from hydrowitness.schemas import ManualReading
from hydrowitness.sim.drills import DrillRunner

ROOT = Path(__file__).resolve().parent.parent


def _client():
    app = create_app(demo_profile(), dict(DEMO_SECRETS), run_background=False)
    return TestClient(app), app.state.hw


def _scada(level=22.0, p2=True, psi=26.8):
    return {
        "t": time.time(),
        "tank_level_ft": level,
        "pump_status": {"P1": False, "P2": p2},
        "pump_flow_gpm": {"P1": 0.0, "P2": 180.0 if p2 else 0.0},
        "demand_gpm": 180.0,
        "pressure_psi": psi,
    }


def test_power_outage_flags_backup_power_and_prioritizes_mains_check():
    r = DrillRunner("power_loss_lookalike", seed=1)
    r.advance(300)
    v = r.last_view
    assert v["trust"]["state"] == "red"
    assert "all_nodes_backup_power" in v["trust"]["flags"]
    assert v["next_check"]["primary"]["id"] == "check_mains_power"
    assert "power" in v["next_check"]["primary"]["title"].lower()
    assert "untrusted" in v["next_check"]["primary"]["why"].lower()


def test_two_customer_calls_trigger_valve_and_gauge_check_while_staying_green():
    r = DrillRunner("hidden_valve_closure", seed=1)
    # Customer call 1 at +120 s, call 2 at +150 s, call 3 (Amber) at +180 s
    r.advance(160)
    v = r.last_view
    assert v["trust"]["state"] == "green"
    assert any(c["id"] == "customers_watch" for c in v["trust"]["info_cards"])
    nc = v["next_check"]
    assert nc["primary"] is not None
    assert nc["primary"]["id"] == "customer_calls_watch"
    assert "valves" in nc["primary"]["title"].lower()
    assert "Nothing needs checking" not in nc["text"]
    assert nc["primary"]["enter"]["kind"] == "gauge_psi"
    # After 3rd call at +180 s, Amber escalates normally
    r.advance(30)
    assert r.last_view["trust"]["state"] == "amber"


def test_out_of_range_manual_readings_are_rejected_and_never_logged():
    c, st = _client()
    c.post("/api/scada", json=_scada())
    baseline = c.get("/api/state").json()
    before_state = baseline["trust"]["state"]
    before_score = baseline["trust"]["score"]
    before_count = len(st.live.log.records)
    before_hash = st.live.log.head_hash

    # Negative tank level must be rejected (HTTP 422) and never written to the SHA-256 chain
    r_neg = c.post("/api/manual", json={"kind": "tank_level_ft", "value": -5.0, "operator": "Sam"})
    assert r_neg.status_code == 422
    assert "tank_level_ft must be between 0 and" in r_neg.json()["detail"]

    # Tank level above tank height (30 ft in demo profile) must also be rejected
    r_high = c.post("/api/manual", json={"kind": "tank_level_ft", "value": 99.0, "operator": "Sam"})
    assert r_high.status_code == 422

    # Negative or implausible gauge psi must be rejected
    assert c.post("/api/manual", json={"kind": "gauge_psi", "value": -10.0, "operator": "Sam"}).status_code == 422
    assert c.post("/api/manual", json={"kind": "gauge_psi", "value": 500.0, "operator": "Sam"}).status_code == 422

    # Evidence log and trust score must remain completely untouched
    assert len(st.live.log.records) == before_count
    assert st.live.log.head_hash == before_hash
    v = c.get("/api/state").json()
    assert v["trust"]["state"] == before_state
    assert v["trust"]["score"] == before_score
    assert not any(card["kind"] == "operator" for card in v["trust"]["cards"])

    # Valid boundary values still succeed
    assert c.post("/api/manual", json={"kind": "tank_level_ft", "value": 0.0, "operator": "Sam"}).status_code == 200
    assert c.post("/api/manual", json={"kind": "tank_level_ft", "value": 30.0, "operator": "Sam"}).status_code == 200
    assert c.post("/api/manual", json={"kind": "gauge_psi", "value": 0.0, "operator": "Sam"}).status_code == 200


def test_core_ingest_manual_directly_rejects_impossible_values():
    r = DrillRunner("frozen_screen", seed=1)
    before = len(r.core.log.records)
    try:
        r.core.ingest_manual(ManualReading(t=r.sys.t, kind="tank_level_ft", value=-1.5, operator="Sam"))
        raise AssertionError("expected ValueError for negative tank level")
    except ValueError as exc:
        assert "between 0 and" in str(exc)
    assert len(r.core.log.records) == before


def test_limitations_homepage_provenance_and_mobile_console_are_in_sync():
    lim = (ROOT / "docs" / "LIMITATIONS.md").read_text(encoding="utf-8")
    assert "Every performance number is from simulation.** A simulated plant" not in lim
    assert "2026-12-18-airstylist-eval" in lim and "194/194" in lim and "13/13" in lim

    idx = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    for label in ("Bench hardware", "EPANET (310 nets)", "Public benchmark", "Simulated"):
        assert f'<em class="stat-src">{label}</em>' in idx

    demo = (ROOT / "site" / "demo.html").read_text(encoding="utf-8")
    assert 'id="full-mobile"' in demo and "Open full-screen console" in demo

    app = (ROOT / "site" / "demo" / "app.html").read_text(encoding="utf-8")
    assert "Likely power outage (screen untrusted)" in app
    assert "Outage check first:" in app
    assert "Large jump check:" in app
    assert "#enter { order: 3;" in app

    shim = (ROOT / "site" / "demo" / "shim.js").read_text(encoding="utf-8")
    assert "tank_level_ft must be between 0 and " in shim
    assert "customer_calls_watch" in shim
