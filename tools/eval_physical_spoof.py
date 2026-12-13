"""Evaluate physical single-channel spoofing resistance on real Witness Node serial recordings.

Usage:
    python tools/eval_physical_spoof.py --self-check
    python tools/eval_physical_spoof.py --dev measurements/dev/serial.log \
        --audio-spoof measurements/spoof-audio/serial.log \
        --vib-spoof measurements/spoof-vib/serial.log \
        --out results/physical_spoof

Checks two independent layers of proof while a real pump is physically STOPPED:
  1. Feature-window replay: fits the exact Witness Node linear classifier (`training/node_reference.py`)
     on development sessions only, then scores paired (acc, mic) windows from each physical spoof
     recording (speaker audio replay or mechanical housing tap/vibration) under HydroWitness's
     dual-channel consensus rule (both channels must agree RUNNING; disagreement vetoes to UNKNOWN).
  2. Live firmware telemetry audit: parses every `I,pump ...` event and `S,...` status line emitted by
     the calibrated ESP32 during the spoof recording to verify the board never reported `state=R`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Iterable

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "training") not in sys.path:
    sys.path.insert(0, str(ROOT / "training"))

from hydrowitness import stats  # noqa: E402
import node_reference as nr  # noqa: E402
import train_classifier as tc  # noqa: E402

_EVENT_RE = re.compile(r"^I,pump\s+([RSTU])\s+conf\s+(\d+)\s+\(acc\s+([RSU]),\s*mic\s+([RSU])\)")


def _extract_paired_windows(lines: Iterable[str], *, max_dt_ms: int = 300) -> list[tuple[int, np.ndarray, np.ndarray]]:
    """Pair accelerometer (`a`) and microphone (`m`) feature rows sharing the same epoch timestamp."""
    acc_rows: list[tuple[int, np.ndarray]] = []
    mic_rows: list[tuple[int, np.ndarray]] = []
    for raw in lines:
        ln = raw.strip()
        if not ln.startswith("F,"):
            continue
        parts = ln.split(",")
        if len(parts) != 4 + nr.NFEAT:
            continue
        try:
            ms = int(parts[1])
            ch = parts[3]
            vec = np.array([float(x) for x in parts[4:]], dtype=np.float64)
        except ValueError:
            continue
        if not np.all(np.isfinite(vec)):
            continue
        if ch == "a":
            acc_rows.append((ms, vec))
        elif ch == "m":
            mic_rows.append((ms, vec))

    paired: list[tuple[int, np.ndarray, np.ndarray]] = []
    j = 0
    for ms_a, va in acc_rows:
        while j < len(mic_rows) and mic_rows[j][0] < ms_a - max_dt_ms:
            j += 1
        if j < len(mic_rows) and abs(mic_rows[j][0] - ms_a) <= max_dt_ms:
            paired.append((ms_a, va, mic_rows[j][1]))
            j += 1
    return paired


def audit_live_telemetry(lines: Iterable[str]) -> dict:
    """Count live ESP32 `I,pump` and `S,` lines during a spoof run and check whether `R` was ever emitted."""
    events_total = 0
    events_fooled_r = 0
    status_total = 0
    status_fooled_r = 0
    disagreements = 0
    for raw in lines:
        ln = raw.strip()
        m = _EVENT_RE.match(ln)
        if m:
            events_total += 1
            st, _conf, ca, cm = m.group(1), int(m.group(2)), m.group(3), m.group(4)
            if st == "R":
                events_fooled_r += 1
            if ca != cm and "R" in (ca, cm):
                disagreements += 1
            continue
        if ln.startswith("S,"):
            kv = {}
            for item in ln[2:].split(","):
                k, _, v = item.partition("=")
                if v:
                    kv[k] = v
            if "state" in kv:
                status_total += 1
                if kv["state"] == "R":
                    status_fooled_r += 1
                if kv.get("acc") != kv.get("mic") and "R" in (kv.get("acc"), kv.get("mic")):
                    disagreements += 1
    return {
        "events_total": events_total,
        "events_fooled_running": events_fooled_r,
        "status_total": status_total,
        "status_fooled_running": status_fooled_r,
        "live_channel_disagreements_seen": disagreements,
        "live_passed": (events_fooled_r == 0 and status_fooled_r == 0),
    }


def evaluate_spoof_log(
    dev_logs: list[list[str]],
    spoof_lines: list[str],
    *,
    name: str,
    attack_kind: str,
) -> dict:
    """Fit acc & mic models on development logs and score a physical spoof recording (pump physically STOPPED)."""
    dev = tc.parse([ln for lg in dev_logs for ln in lg])
    ra = tc.usable_windows(dev.data.get(("a", "R"), []), 5.0)
    sa = tc.usable_windows(dev.data.get(("a", "S"), []), 5.0)
    rm = tc.usable_windows(dev.data.get(("m", "R"), []), 5.0)
    sm = tc.usable_windows(dev.data.get(("m", "S"), []), 5.0)
    if min(len(ra), len(sa), len(rm), len(sm)) < tc.MIN_PER_CLASS:
        raise ValueError("development logs need at least 10 usable running and stopped windows on both acc and mic")

    ma = nr.fit(ra, sa)
    mm = nr.fit(rm, sm)
    paired = _extract_paired_windows(spoof_lines)

    acc_running = 0
    mic_running = 0
    dual_fooled_running = 0
    vetoed_unknown = 0
    clean_stopped = 0

    for _ms, va, vm in paired:
        za = ma.z(va)
        zm = mm.z(vm)
        ca = "R" if za > 0 else "S"
        cm = "R" if zm > 0 else "S"
        if ca == "R":
            acc_running += 1
        if cm == "R":
            mic_running += 1
        if ca == "R" and cm == "R":
            dual_fooled_running += 1
        elif ca != cm:
            vetoed_unknown += 1
        else:
            clean_stopped += 1

    n = len(paired)
    ci_lo, ci_hi = stats.clopper_pearson(dual_fooled_running, n) if n else (0.0, 1.0)
    live = audit_live_telemetry(spoof_lines)
    return {
        "name": name,
        "attack_kind": attack_kind,
        "paired_windows": n,
        "acc_only_fooled": acc_running,
        "mic_only_fooled": mic_running,
        "dual_channel_fooled": dual_fooled_running,
        "dual_channel_fool_rate": round(dual_fooled_running / n, 4) if n else None,
        "dual_channel_fool_ci95": [round(ci_lo, 4), round(ci_hi, 4)],
        "vetoed_unknown": vetoed_unknown,
        "clean_stopped": clean_stopped,
        "live_telemetry": live,
        "passed": (dual_fooled_running == 0 and live["live_passed"] and (n > 0 or live["events_total"] + live["status_total"] > 0)),
    }


def _self_check() -> int:
    """Verify dual-channel spoof veto on synthetic audio-only and vibration-only spoofing logs."""
    rng = np.random.default_rng(7)
    base_s = np.zeros(nr.NFEAT)
    base_r = np.full(nr.NFEAT, 6.0)

    dev_lines: list[str] = []
    t_ms = 1000
    for _run in range(3):
        for lbl, mean in (("S", base_s), ("R", base_r)):
            for _w in range(45):
                for ch in ("a", "m"):
                    vec = mean + rng.normal(0.0, 0.5, nr.NFEAT)
                    dev_lines.append(f"F,{t_ms},{lbl},{ch}," + ",".join(f"{v:.4f}" for v in vec))
                t_ms += 512
            t_ms += 2000

    def _spoof_lines(acc_mean: np.ndarray, mic_mean: np.ndarray, ca: str, cm: str) -> list[str]:
        out = []
        ms = 200000
        for _ in range(30):
            va = acc_mean + rng.normal(0.0, 0.5, nr.NFEAT)
            vm = mic_mean + rng.normal(0.0, 0.5, nr.NFEAT)
            out.append(f"F,{ms},S,a," + ",".join(f"{v:.4f}" for v in va))
            out.append(f"F,{ms},S,m," + ",".join(f"{v:.4f}" for v in vm))
            ms += 512
        out.append(f"I,pump U conf 200 (acc {ca}, mic {cm})")
        out.append(f"S,phase=1,state=U,conf=200,acc={ca},mic={cm}")
        return out

    audio_res = evaluate_spoof_log([dev_lines], _spoof_lines(base_s, base_r, "S", "R"), name="synth_audio_spoof", attack_kind="audio_replay")
    vib_res = evaluate_spoof_log([dev_lines], _spoof_lines(base_r, base_s, "R", "S"), name="synth_vib_spoof", attack_kind="vibration_tap")
    assert audio_res["passed"] and audio_res["mic_only_fooled"] == 30 and audio_res["dual_channel_fooled"] == 0
    assert vib_res["passed"] and vib_res["acc_only_fooled"] == 30 and vib_res["dual_channel_fooled"] == 0
    print(
        f"physical spoof self-check OK: audio spoof {audio_res['dual_channel_fooled']}/{audio_res['paired_windows']} dual fooled "
        f"(vs {audio_res['mic_only_fooled']}/{audio_res['paired_windows']} mic-only); "
        f"vib spoof {vib_res['dual_channel_fooled']}/{vib_res['paired_windows']} dual fooled "
        f"(vs {vib_res['acc_only_fooled']}/{vib_res['paired_windows']} acc-only)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Score physical single-channel spoofing recordings from a real Witness Node.")
    ap.add_argument("--self-check", action="store_true", help="Run synthetic verification without writing results/")
    ap.add_argument("--dev", type=Path, nargs="*", default=[], help="Development serial.log files for fitting")
    ap.add_argument("--audio-spoof", type=Path, nargs="*", default=[], help="Speaker audio-only spoof serial.log files")
    ap.add_argument("--vib-spoof", type=Path, nargs="*", default=[], help="Vibration-only tap/shaker spoof serial.log files")
    ap.add_argument("--out", type=Path, help="Output base path (writes <out>.json and <out>.md)")
    args = ap.parse_args(argv)
    if args.self_check:
        return _self_check()
    if not args.dev or not (args.audio_spoof or args.vib_spoof):
        ap.error("Provide --dev logs and at least one --audio-spoof or --vib-spoof log (or use --self-check).")

    dev_logs = [p.read_text(encoding="utf-8", errors="replace").splitlines() for p in args.dev]
    runs: list[dict] = []
    for p in args.audio_spoof:
        runs.append(evaluate_spoof_log(dev_logs, p.read_text(encoding="utf-8", errors="replace").splitlines(), name=p.parent.name or p.stem, attack_kind="audio_replay"))
    for p in args.vib_spoof:
        runs.append(evaluate_spoof_log(dev_logs, p.read_text(encoding="utf-8", errors="replace").splitlines(), name=p.parent.name or p.stem, attack_kind="vibration_tap"))

    tot_w = sum(r["paired_windows"] for r in runs)
    tot_f = sum(r["dual_channel_fooled"] for r in runs)
    ci_lo, ci_hi = stats.clopper_pearson(tot_f, tot_w) if tot_w else (0.0, 1.0)
    summary = {
        "schema": 1,
        "total_paired_windows": tot_w,
        "total_dual_fooled": tot_f,
        "total_dual_fool_ci95": [round(ci_lo, 4), round(ci_hi, 4)],
        "all_passed": all(r["passed"] for r in runs),
        "runs": runs,
    }
    if args.out:
        jpath = args.out.with_suffix(".json")
        mpath = args.out.with_suffix(".md")
        jpath.parent.mkdir(parents=True, exist_ok=True)
        jpath.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        lines = [
            "# Physical Single-Channel Spoofing Bench Validation",
            "",
            f"- **Combined dual-channel fooled:** **{tot_f} / {tot_w}** paired windows (95% Clopper-Pearson CI: {ci_lo:.1%}–{ci_hi:.1%})",
            f"- **Live firmware verdict:** **{'PASS (0 false RUNNING states)' if summary['all_passed'] else 'CHECK FAILURES'}**",
            "",
            "| Session | Spoof Type | Paired Windows | Single-Channel Fooled (Acc / Mic) | Dual-Channel Fooled | Vetoed UNKNOWN | Live `R` Emitted |",
            "|---|---|---:|---|---:|---:|---:|",
        ]
        for r in runs:
            live = r["live_telemetry"]
            live_r = live["events_fooled_running"] + live["status_fooled_running"]
            lines.append(
                f"| {r['name']} | {r['attack_kind']} | {r['paired_windows']} | "
                f"{r['acc_only_fooled']} / {r['mic_only_fooled']} | {r['dual_channel_fooled']} | {r['vetoed_unknown']} | {live_r} |"
            )
        mpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {jpath} and {mpath}")
    else:
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
