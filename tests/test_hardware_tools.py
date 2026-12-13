"""Unit tests for physical drawdown and physical spoofing evaluation harnesses and probe hooks."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "training"))

import eval_drawdown as ED  # noqa: E402
import eval_physical_spoof as EPS  # noqa: E402
import measure as M  # noqa: E402
import node_reference as nr  # noqa: E402


def test_eval_drawdown_self_check_passes():
    assert ED.main(["--self-check"]) == 0


def test_eval_drawdown_metric_metadata_and_report_output(tmp_path):
    # Metric rig: 60 cm diameter bucket, 90 cm tall, 90 cm above discharge, 105 cm min head (~1.49 psi), 7.5 L/min steady, 9.5 L/min peak
    meta = {
        "site_name": "Karaganda 60cm Gravity Bucket Rig",
        "tank_diameter_cm": 60.0,
        "tank_height_cm": 90.0,
        "tank_floor_elev_cm": 90.0,
        "critical_point_elev_cm": 0.0,
        "min_head_cm": 105.0,
        "headloss_margin_cm": 3.0,
        "typical_demand_lpm": 7.5,
        "peak_demand_lpm": 9.5,
        "setup_uncertainty_cm": 0.0,
    }
    meta_path = tmp_path / "rig_metric.json"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    # Generate metric CSV (time_s,level_cm,head_cm) every 15 s draining at 7.5 L/min
    # Tank area = pi * 30^2 = 2827.43 cm^2 -> 7.5 L/min = 7500 cm^3/min -> 2.6526 cm/min = 0.6631 cm per 15 s
    csv_path = tmp_path / "run_steady.csv"
    lines = ["time_s,level_cm,head_cm"]
    lvl_cm = 80.0
    hl_cm = 3.0 * (7.5 / 9.5) ** 1.852
    for step in range(140):
        t_s = step * 15.0
        head_cm = 90.0 + lvl_cm - hl_cm
        lines.append(f"{t_s:.1f},{lvl_cm:.2f},{head_cm:.2f}")
        lvl_cm = max(0.0, lvl_cm - 0.66315)
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    out_base = tmp_path / "out" / "drawdown_validation"
    assert ED.main(["--meta", str(meta_path), "--runs", str(csv_path), "--out", str(out_base)]) == 0
    rep = json.loads(out_base.with_suffix(".json").read_text(encoding="utf-8"))
    md = out_base.with_suffix(".md").read_text(encoding="utf-8")
    assert rep["rig_name"] == "Karaganda 60cm Gravity Bucket Rig"
    assert rep["total_checkpoints"] >= 20
    assert rep["total_worst_late"] == 0
    assert rep["total_worst_bound_held"] == rep["total_checkpoints"]
    assert "Karaganda 60cm Gravity Bucket Rig" in md and "95% Clopper-Pearson CI" in md


def test_eval_physical_spoof_self_check_passes():
    assert EPS.main(["--self-check"]) == 0


def test_eval_physical_spoof_cli_and_live_slip_detection(tmp_path):
    rng = np.random.default_rng(42)
    base_s = np.zeros(nr.NFEAT)
    base_r = np.full(nr.NFEAT, 5.5)

    dev_lines = []
    ms = 1000
    for _ in range(3):
        for lbl, mean in (("S", base_s), ("R", base_r)):
            for _w in range(45):
                for ch in ("a", "m"):
                    vec = mean + rng.normal(0.0, 0.4, nr.NFEAT)
                    dev_lines.append(f"F,{ms},{lbl},{ch}," + ",".join(f"{v:.4f}" for v in vec))
                ms += 512
            ms += 2000
    dev_path = tmp_path / "dev" / "serial.log"
    dev_path.parent.mkdir(parents=True)
    dev_path.write_text("\n".join(dev_lines) + "\n", encoding="utf-8")

    # Audio-only spoof: acc stays STOPPED, mic sees RUNNING
    aud_lines = []
    ms = 200000
    for _ in range(25):
        va = base_s + rng.normal(0.0, 0.4, nr.NFEAT)
        vm = base_r + rng.normal(0.0, 0.4, nr.NFEAT)
        aud_lines.append(f"F,{ms},S,a," + ",".join(f"{v:.4f}" for v in va))
        aud_lines.append(f"F,{ms},S,m," + ",".join(f"{v:.4f}" for v in vm))
        ms += 512
    aud_lines.append("I,pump U conf 200 (acc S, mic R)")
    aud_lines.append("S,phase=1,state=U,conf=200,acc=S,mic=R")
    aud_path = tmp_path / "spoof_audio" / "serial.log"
    aud_path.parent.mkdir(parents=True)
    aud_path.write_text("\n".join(aud_lines) + "\n", encoding="utf-8")

    # Vib-only spoof: acc sees RUNNING, mic stays STOPPED
    vib_lines = []
    ms = 300000
    for _ in range(25):
        va = base_r + rng.normal(0.0, 0.4, nr.NFEAT)
        vm = base_s + rng.normal(0.0, 0.4, nr.NFEAT)
        vib_lines.append(f"F,{ms},S,a," + ",".join(f"{v:.4f}" for v in va))
        vib_lines.append(f"F,{ms},S,m," + ",".join(f"{v:.4f}" for v in vm))
        ms += 512
    vib_lines.append("I,pump U conf 200 (acc R, mic S)")
    vib_path = tmp_path / "spoof_vib" / "serial.log"
    vib_path.parent.mkdir(parents=True)
    vib_path.write_text("\n".join(vib_lines) + "\n", encoding="utf-8")

    out_base = tmp_path / "out" / "physical_spoof"
    rc = EPS.main([
        "--dev", str(dev_path),
        "--audio-spoof", str(aud_path),
        "--vib-spoof", str(vib_path),
        "--out", str(out_base),
    ])
    assert rc == 0
    rep = json.loads(out_base.with_suffix(".json").read_text(encoding="utf-8"))
    md = out_base.with_suffix(".md").read_text(encoding="utf-8")
    assert rep["all_passed"] is True
    assert rep["total_paired_windows"] == 50 and rep["total_dual_fooled"] == 0
    assert "0 / 50" in md and "PASS" in md

    # Negative check: if live board ever emits state=R during spoof, audit catches it
    bad = EPS.evaluate_spoof_log([dev_lines], aud_lines + ["I,pump R conf 900 (acc R, mic R)"], name="slip", attack_kind="audio_replay")
    assert bad["passed"] is False and bad["live_telemetry"]["events_fooled_running"] == 1


def test_measure_forwards_mpu_and_mic_probe_commands(tmp_path):
    sent = []
    cap = M.Capture(tmp_path, send=sent.append)
    assert cap.on_command("mpu") and cap.on_command("MIC")
    cap.close()
    assert sent == ["mpu", "mic"]


def test_witness_node_sketch_has_mic_probe_and_sph0645_support():
    ino = (ROOT / "firmware" / "witness_node" / "witness_node.ino").read_text(encoding="utf-8")
    cfg = (ROOT / "firmware" / "witness_node" / "config.h").read_text(encoding="utf-8")
    assert "static void mic_probe()" in ino
    assert 'else if (!strcmp(line, "mic"))' in ino
    assert "first_raw=0x%08lx" in ino
    assert "evbuf_pending=%lu,backfill_sent=%lu" in ino
    assert "#if MIC_TYPE == 1" in ino
    assert "#if HAVE_MAINS_SENSE" in ino
    assert "#define MIC_BCLK_INV" in cfg
