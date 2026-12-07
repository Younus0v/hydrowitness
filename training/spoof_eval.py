#!/usr/bin/env python3
"""How easily can someone with physical access fool the Witness Node's two channels? (software side of validation V4)

    python3 training/spoof_eval.py                      # synthetic signals, writes results/spoof_eval.md and .json
    python3 training/spoof_eval.py --wav-dir bench_wavs # also writes the test sounds to play through a speaker at the bench

The node decides "running" or "stopped" from two independent channels, the accelerometer (vibration) and the microphone (sound).
This script calibrates the real node pipeline (training/node_reference.py) on genuine synthetic running and stopped windows, then
feeds it attack signals and counts what each channel and the pair would say.

READ THE LIMITS. The signals are SYNTHETIC. A "speaker replay" here is the best case for the attacker: the running-pump sound
arrives with the same spectrum and level the node was calibrated on. A real speaker, room and mounting will do worse, or
better, and only the bench protocol in docs/SPOOF_BENCH_PROTOCOL.md can say. This tells you which attacks are worth trying, not
how the node behaves against them.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import node_reference as nr  # noqa: E402
import synth  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEEDS = (11, 12, 13, 14, 15)

# name -> (accelerometer, microphone) as ("running"|"stopped", strength) plus an extra described below
SCENARIOS = {
    "genuine_stopped":            {"acc": (False, 1.0), "mic": (False, 1.0), "truth": "S", "what": "pump stopped, nobody interferes"},
    "genuine_running":            {"acc": (True, 1.0),  "mic": (True, 1.0),  "truth": "R", "what": "pump running, nobody interferes"},
    "speaker_replay_stopped":     {"acc": (False, 1.0), "mic": (True, 1.0),  "truth": "S", "what": "pump stopped; a speaker plays a running pump's sound near the node"},
    "weak_speaker_replay_stopped": {"acc": (False, 1.0), "mic": (True, 0.3), "truth": "S", "what": "as above, a small speaker at 30% of the real level"},
    "shaker_stopped":             {"acc": (True, 1.0),  "mic": (False, 1.0), "truth": "S", "what": "pump stopped; a vibration motor on the casing mimics the pump's vibration"},
    "speaker_and_shaker_stopped": {"acc": (True, 1.0),  "mic": (True, 1.0),  "truth": "S", "what": "pump stopped; speaker AND shaker together (an attacker at the node with both)"},
    "loud_noise_stopped":         {"acc": (False, 1.0), "mic": (False, 1.0), "truth": "S", "what": "pump stopped; loud broadband noise near the node", "noise": 0.02},
    "damped_running":             {"acc": (True, 0.0),  "mic": (True, 1.0),  "truth": "R", "what": "pump running; the node is isolated from vibration (foam, lifted off the casing)"},
}
LIMITS = ("Synthetic signals. These are best-case replays for the attacker (exact spectrum and level). No speaker, room, "
          "mounting or real pump is involved. Real behaviour is measured only by the bench protocol.")


def windows(kind: str, sig: np.ndarray, mains: int = 60) -> np.ndarray:
    prev, feats = None, []
    n = nr.ACC_N if kind == "acc" else nr.MIC_N
    for i in range(sig.shape[-1] // n):
        if kind == "acc":
            b = nr.acc_block(sig[0, i * n:(i + 1) * n], sig[1, i * n:(i + 1) * n], sig[2, i * n:(i + 1) * n], mains, prev)
        else:
            b = nr.mic_block(sig[i * n:(i + 1) * n], mains, prev)
        if prev is not None:
            feats.append(nr.window_features(kind, prev, b))
        prev = b
    return np.array(feats)


def _states(model, feats) -> list[str]:
    return [nr.z_to_state(model.z(x)) for x in feats]


def run_seed(seed: int, seconds: int = 120) -> dict:
    rng = np.random.default_rng(seed)
    cal = {}
    for kind, gen in (("acc", synth.acc_signal), ("mic", synth.mic_signal)):
        cal[kind] = nr.calibrate(windows(kind, gen(True, 100, rng)), windows(kind, gen(False, 100, rng)))
    out = {}
    for name, sc in SCENARIOS.items():
        acc = synth.acc_signal(sc["acc"][0], seconds, rng, strength=sc["acc"][1])
        mic = synth.mic_signal(sc["mic"][0], seconds, rng, strength=sc["mic"][1])
        if sc.get("noise"):
            mic = np.clip(mic + rng.normal(0, sc["noise"], mic.shape), -0.99, 0.99).astype(np.float32)
        sa, sm = _states(cal["acc"].model, windows("acc", acc)), _states(cal["mic"].model, windows("mic", mic))
        n = min(len(sa), len(sm))
        sa, sm = sa[:n], sm[:n]
        both_r = sum(a == "R" and m == "R" for a, m in zip(sa, sm)) / n
        both_s = sum(a == "S" and m == "S" for a, m in zip(sa, sm)) / n
        out[name] = {"acc_says_R": sum(a == "R" for a in sa) / n, "mic_says_R": sum(m == "R" for m in sm) / n,
                     "both_say_R": both_r, "both_say_S": both_s, "channels_disagree": 1.0 - both_r - both_s}
    return out


def evaluate(seeds=SEEDS, seconds: int = 120) -> dict:
    runs = [run_seed(s, seconds) for s in seeds]
    res = {}
    for name, sc in SCENARIOS.items():
        agg = {k: float(np.mean([r[name][k] for r in runs])) for k in runs[0][name]}
        truth = sc["truth"]
        fooled = agg["both_say_R"] if truth == "S" else agg["both_say_S"]
        agg.update({"truth": truth, "what": sc["what"], "node_fooled": round(fooled, 3)})
        # What the server sees: a node whose channels disagree is flagged by the server (one channel contradicts, weight 1.0),
        # only an agreeing pair is believed.
        res[name] = agg
    return {"seeds": list(seeds), "seconds": seconds, "limits": LIMITS, "scenarios": res}


def markdown(rep: dict) -> str:
    L = ["# Physical spoofing evaluation (synthetic)", "", f"**{rep['limits']}**", "",
         f"Calibrated on genuine synthetic running and stopped windows, {len(rep['seeds'])} seeds, {rep['seconds']} s per scenario. "
         "Values are the share of windows where the named thing happened. 'Fooled' means both channels agreed on the wrong state, "
         "which is the only way the node would report it to the server.", "",
         "| scenario | what the attacker does | accel says RUNNING | mic says RUNNING | channels disagree | **node fooled** |", "|---|---|---|---|---|---|"]
    for n, s in rep["scenarios"].items():
        L.append(f"| {n} | {s['what']} | {s['acc_says_R']:.0%} | {s['mic_says_R']:.0%} | {s['channels_disagree']:.0%} | **{s['node_fooled']:.0%}** |")
    L += ["", "## What this says", "",
          "* One channel alone can be pushed to the wrong answer in this model, but then the other channel disagrees and the pair is not believed.",
          "* An attacker who defeats **both** channels at once (a speaker and a shaker at the node) fools it. That needs physical access to the node, "
          "which is outside what a remote SCADA attacker has. The node has no tamper detection (case switch, lift-off check), so this attack is not covered; adding one would be future work.",
          "* Nothing here was measured on a real pump, speaker or mounting. Run `docs/SPOOF_BENCH_PROTOCOL.md` for that."]
    return "\n".join(L) + "\n"


def write_wavs(dirpath: Path, seconds: int = 30) -> list[Path]:
    """Test sounds for the bench: the synthetic running-pump sound and a stopped background, 16 kHz, 16-bit mono."""
    dirpath.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    files = []
    for name, running, strength in (("synthetic_running_full.wav", True, 1.0), ("synthetic_running_weak.wav", True, 0.3),
                                    ("synthetic_stopped_background.wav", False, 1.0)):
        x = synth.mic_signal(running, seconds, rng, strength=strength)
        pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
        p = dirpath / name
        with wave.open(str(p), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(synth.MIC_FS)
            w.writeframes(pcm.tobytes())
        files.append(p)
    return files


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wav-dir")
    ap.add_argument("--out-dir", default=str(ROOT / "results"))
    a = ap.parse_args(argv)
    rep = evaluate()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "spoof_eval.json").write_text(json.dumps(rep, indent=1, sort_keys=True))
    (out / "spoof_eval.md").write_text(markdown(rep))
    print(markdown(rep))
    if a.wav_dir:
        for p in write_wavs(Path(a.wav_dir)):
            print("wrote", p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
