"""Tests for the BATADAL public water-cyberattack benchmark runner (tools/batadal_eval.py)."""
from __future__ import annotations

import importlib.util
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _mod():
    spec = importlib.util.spec_from_file_location("batadal_eval", ROOT / "tools" / "batadal_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_rows(n_hours: int, start: datetime, *, replay_slice: tuple[int, int, int] | None = None) -> list[dict[str, str]]:
    """Build synthetic BATADAL-formatted hourly C-Town rows."""
    p_cols = ["P_J280", "P_J269", "P_J300", "P_J256", "P_J289", "P_J415", "P_J302", "P_J306", "P_J307", "P_J317", "P_J14", "P_J422"]
    rows: list[dict[str, str]] = []
    for i in range(n_hours):
        dt = (start + timedelta(hours=i)).strftime("%d/%m/%y %H")
        row: dict[str, str] = {"DATETIME": dt, "ATT_FLAG": "0"}
        for ti in range(1, 8):
            # Distinct non-repeating smooth wave with slight slow drift per tank
            lv = 2.5 + 1.1 * math.sin((i + 3 * ti) * 0.27) + 0.002 * i + 0.07 * math.cos(i * 0.11 * ti)
            row[f"L_T{ti}"] = f"{lv:.2f}"
        for pi in range(1, 12):
            on = 1 if (pi in (1, 2, 4, 7, 8, 10) and (i + pi) % 3 != 0) else 0
            row[f"S_PU{pi}"] = f"{on}.00"
            row[f"F_PU{pi}"] = f"{(40.0 + 2.0 * pi + 0.5 * (i % 5)) if on else 0.0:.2f}"
        v_on = 1 if i % 2 == 0 else 0
        row["S_V2"] = f"{v_on}.00"
        row["F_V2"] = f"{(60.0 + 0.5 * (i % 4)) if v_on else 0.0:.2f}"
        for idx, pc in enumerate(p_cols):
            row[pc] = f"{30.0 + idx + 0.3 * math.sin(i * 0.2 + idx):.2f}"
        rows.append(row)
    if replay_slice is not None:
        src, dst, length = replay_slice
        for k in range(length):
            # Partial-channel replay: only L_T4 replays earlier trajectory while pressures stay live
            rows[dst + k]["L_T4"] = rows[src + k]["L_T4"]
    return rows


def test_batadal_scoring_matches_taormina_equations():
    m = _mod()
    rows = _make_synthetic_rows(20, datetime(2017, 1, 1, 0, tzinfo=timezone.utc))
    attacks = (
        {"id": 1, "start": rows[2]["DATETIME"], "end": rows[5]["DATETIME"], "kind": "test", "description": "a1"},   # 4h
        {"id": 2, "start": rows[10]["DATETIME"], "end": rows[13]["DATETIME"], "kind": "test", "description": "a2"},  # 4h
    )
    # Attack 1 detected at +1h (hours 3,4,5 flagged); Attack 2 missed; 1 FP at hour 0.
    alerts = [(r["DATETIME"], [("T1", "replay")] if i in (0, 3, 4, 5) else []) for i, r in enumerate(rows)]
    sc = m.score_split(alerts, rows, attacks)
    assert (sc["tp"], sc["fn"], sc["fp"], sc["tn"]) == (3, 5, 1, 11)
    assert sc["attacks_detected"] == 1 and sc["attacks_total"] == 2
    assert sc["per_attack"][0]["ttd_h"] == 1 and sc["per_attack"][1]["ttd_h"] is None
    # S_TTD = 1 - 0.5*(1/4 + 1.0) = 0.375; TPR = 3/8 = 0.375, TNR = 11/12 = 0.9167 -> S_CM = 0.6458
    assert sc["s_ttd"] == pytest.approx(0.375, abs=1e-4)
    assert sc["s_cm"] == pytest.approx(0.5 * (3 / 8 + 11 / 12), abs=1e-4)
    assert sc["s_total"] == pytest.approx(0.5 * (sc["s_ttd"] + sc["s_cm"]), abs=1e-4)
    assert sc["precision"] == pytest.approx(3 / 4, abs=1e-4)
    assert sc["fpr"] == pytest.approx(1 / 12, abs=1e-4)
    assert sc["ttd_median_h"] == pytest.approx(1.0, abs=1e-4)


def test_batadal_pipeline_catches_partial_replay_with_zero_false_alarms_on_normal():
    m = _mod()
    train = _make_synthetic_rows(80, datetime(2014, 1, 1, 0, tzinfo=timezone.utc))
    # Inject a 16-hour partial-channel replay of L_T4 (hours 10..25 copied to 50..65)
    ev = _make_synthetic_rows(80, datetime(2016, 7, 1, 0, tzinfo=timezone.utc), replay_slice=(10, 50, 16))
    profiles = m.build_profiles(train)
    norm_alerts = m.run_hydrowitness_scada(profiles, train, train)
    assert sum(1 for _, h in norm_alerts if h) == 0

    ev_alerts = m.run_hydrowitness_scada(profiles, train, ev)
    attacks = ({"id": 1, "start": ev[50]["DATETIME"], "end": ev[65]["DATETIME"], "kind": "replay_partial", "description": "synth"},)
    sc = m.score_split(ev_alerts, ev, attacks)
    assert sc["fp"] == 0
    assert sc["attacks_detected"] == 1
    assert sc["per_attack"][0]["ttd_h"] == m.REPLAY_K - 1
    assert "T4:replay" in sc["per_attack"][0]["rules"]


def test_committed_batadal_results_are_internally_consistent_and_match_markdown():
    m = _mod()
    js_path = ROOT / "results" / "batadal.json"
    md_path = ROOT / "results" / "batadal.md"
    assert js_path.is_file() and md_path.is_file()
    data = json.loads(js_path.read_text(encoding="utf-8"))
    assert data["schema"] == m.SCHEMA
    assert set(data["benchmark"]["files"]) == {"dataset03", "dataset04", "test"}
    for info in data["benchmark"]["files"].values():
        assert len(info["sha256"]) == 64 and info["rows"] > 0

    for sys_name, splits in data["systems"].items():
        for split_name, sc in splits.items():
            assert sc["tp"] + sc["fn"] == sc["attack_hours"], (sys_name, split_name)
            assert sc["fp"] + sc["tn"] == sc["normal_hours"], (sys_name, split_name)
            assert sc["attack_hours"] + sc["normal_hours"] == sc["rows"], (sys_name, split_name)
            if sc["s_ttd"] is not None:
                assert sc["s_total"] == pytest.approx(0.5 * (sc["s_ttd"] + sc["s_cm"]), abs=2e-4)

    # Zero false alarms across all 365 clean days of dataset03
    assert data["systems"]["hydrowitness_scada_only"]["dataset03_normal"]["fp"] == 0
    assert md_path.read_text(encoding="utf-8") == m.markdown(data)


def test_batadal_check_cli_succeeds():
    m = _mod()
    # Runs full re-evaluation if data/batadal/ CSVs are present, otherwise validates saved JSON vs Markdown.
    assert m.check_saved(ROOT / "results", ROOT / "data" / "batadal") == 0
