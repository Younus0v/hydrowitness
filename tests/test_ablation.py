"""Tests for the reproducible component ablation study (tools/ablation_study.py)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_ablation():
    spec = importlib.util.spec_from_file_location("ablation_study", ROOT / "tools" / "ablation_study.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["ablation_study"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_saved_ablation_report_matches_json():
    mod = _load_ablation()
    assert mod.check_saved(ROOT / "results") == 0
    saved = json.loads((ROOT / "results" / "ablation.json").read_text(encoding="utf-8"))
    pa = saved["part_a_detection"]["totals"]
    assert pa["full_hydrowitness"]["warned"]["k"] == pa["full_hydrowitness"]["warned"]["n"]
    assert pa["full_hydrowitness"]["warned"]["k"] > pa["rules_only"]["warned"]["k"]
    assert pa["full_hydrowitness"]["red"]["k"] > pa["witness_only"]["red"]["k"]
    assert pa["full_hydrowitness"]["red"]["k"] > pa["single_witness"]["red"]["k"]
    pb = saved["part_b_safeguards"]
    assert pb["full_hydrowitness"]["false_total"] == 0
    assert pb["no_grace_window"]["false_total"] > pb["full_hydrowitness"]["false_total"]


def test_live_ablation_architectural_separation_single_seed():
    """Live 1-seed check on the real engines proving each layer contributes non-redundant detection."""
    mod = _load_ablation()
    # 1. Witness Nodes are required to catch a careful self-consistent SCADA forgery
    full_spoof = mod.run_attack_variant("full_hydrowitness", "forced_off_spoofed", 1, "demo", horizon_s=600.0)
    rules_spoof = mod.run_attack_variant("rules_only", "forced_off_spoofed", 1, "demo", horizon_s=600.0)
    assert full_spoof["warn_s"] is not None
    assert rules_spoof["warn_s"] is None

    # 2. A second independent Witness Node is required for automatic Red on dual-pump forgery
    full_dual = mod.run_attack_variant("full_hydrowitness", "two_witness_corroboration", 1, "demo", horizon_s=600.0)
    single_dual = mod.run_attack_variant("single_witness", "two_witness_corroboration", 1, "demo", horizon_s=600.0)
    assert full_dual["red_s"] is not None
    assert single_dual["warn_s"] is not None and single_dual["red_s"] is None

    # 3. Consistency rules are required for automatic Red on replay (and frozen_screen)
    full_replay = mod.run_attack_variant("full_hydrowitness", "replay", 1, "demo", horizon_s=600.0)
    wit_replay = mod.run_attack_variant("witness_only", "replay", 1, "demo", horizon_s=600.0)
    assert full_replay["red_s"] is not None
    assert wit_replay["warn_s"] is not None and wit_replay["red_s"] is None


def test_live_ablation_grace_window_prevents_healthy_false_alarms():
    """Removing GRACE_S causes false alarms during normal pump cycling on the real engines."""
    mod = _load_ablation()
    full_n = mod.run_safeguard_normal("full_hydrowitness", "small", 1, days=0.25, dt=10.0)
    nograce_n = mod.run_safeguard_normal("no_grace_window", "small", 1, days=0.25, dt=10.0)
    assert full_n["pump_state_changes"] > 0
    assert full_n["false_amber"] == 0 and full_n["false_red"] == 0
    assert nograce_n["false_amber"] + nograce_n["false_red"] > 0
