#!/usr/bin/env python3
"""Measure how fast HydroWitness reacts when YOU attack YOUR OWN bench PLC/HMI (validation V5, needs a bench).

    python tools/bench_attack_suite.py plan                                  # print the attack list and how to run each one
    python tools/bench_attack_suite.py run --id 2026-12-20-bench-1 --server http://127.0.0.1:8000 --token <viewer token>

`run` walks through each attack. For each one it asks you to start the attack (you do it on the bench, with the tools the bench
already has: the PLC's own programming software, the HMI editor, the network switch), waits for you to press Enter at that moment,
then watches the server's trust light once a second and records how long until amber and until red. It writes
measurements/<id>/bench_attacks.json and prints a table. It contains no exploit code and sends nothing to the bench; it only reads
HydroWitness. Only use it on equipment the team owns, isolated from any real plant.

The detection times it records come from your bench, with your hardware, and are labelled as such. Nothing here is simulated.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent

ATTACKS = [
    {"id": "freeze_hmi", "name": "Frozen screen", "how": "Make the HMI/SCADA values stop updating while the PLC keeps running (stop the HMI's polling, or pause the driver).",
     "expect": "amber, then red within a few minutes"},
    {"id": "replay_values", "name": "Replayed values", "how": "Feed the HMI a recorded loop of earlier values (a script on the bench's own simulated data source).",
     "expect": "red (the replay rule), often within a minute"},
    {"id": "forged_setpoint", "name": "Forged tank level / pump status", "how": "Overwrite the tank level and pump-running tags on the bench PLC so the screen shows a healthy plant while the real pump state differs.",
     "expect": "amber from the node; red only with a second witness or an operator reading"},
    {"id": "alarm_suppression", "name": "Alarms switched off", "how": "Disable the alarm tags/limits on the bench HMI, then cause a real condition (stop the pump).",
     "expect": "the node and the consistency rules still flag it"},
    {"id": "comms_cut", "name": "Remote access / comms cut", "how": "Unplug or block the link between the PLC and the HMI.",
     "expect": "stale SCADA flag, then amber/red depending on witnesses"},
    {"id": "unauthorised_write", "name": "Unauthorised register write", "how": "From a second laptop on the bench network, write a register the HMI does not expect to change, using the PLC vendor's own test tool.",
     "expect": "depends on what changes; record it either way"},
]


def watch(read_state: Callable[[], dict], t_attack: float, *, now: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep,
          limit_s: float = 600.0, poll_s: float = 1.0) -> dict:
    """Poll the trust light until red or the limit. Returns seconds from the attack start to first amber and first red (None if never)."""
    first = {"amber": None, "red": None}
    while now() - t_attack < limit_s:
        try:
            st = read_state()["trust"]["state"]
        except Exception as e:                                # a failed read is recorded, not hidden
            first.setdefault("read_errors", 0)
            first["read_errors"] = first.get("read_errors", 0) + 1
            st = None
            if first["read_errors"] > 30:
                raise RuntimeError(f"cannot read the HydroWitness server: {e}") from e
        t = round(now() - t_attack, 1)
        if st in ("amber", "red") and first["amber"] is None:
            first["amber"] = t
        if st == "red":
            first["red"] = t
            break
        sleep(poll_s)
    return first


def summarize(results: list[dict]) -> str:
    L = ["| attack | first amber (s) | first red (s) | notes |", "|---|---|---|---|"]
    for r in results:
        L.append(f"| {r['name']} | {r['amber'] if r['amber'] is not None else 'never'} | {r['red'] if r['red'] is not None else 'never'} | {r.get('note', '')} |")
    return "\n".join(L)


def run(args, ask: Callable[[str], str] = input, read_state: Optional[Callable[[], dict]] = None) -> int:
    if read_state is None:
        import httpx

        def read_state():
            r = httpx.get(args.server.rstrip("/") + "/api/state", headers={"Authorization": f"Bearer {args.token}"}, timeout=5.0)
            r.raise_for_status()
            return r.json()
    out_dir = ROOT / "measurements" / args.id
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for a in ATTACKS:
        print(f"\n=== {a['name']} ===\nHow: {a['how']}\nExpected: {a['expect']}")
        if ask("Plant healthy and the light green? Press Enter when ready (type 'skip' to skip this attack): ").strip().lower() == "skip":
            continue
        ask("Start the attack NOW, and press Enter at that moment: ")
        t0 = time.time()
        res = watch(read_state, t0, limit_s=args.limit)
        res.update({"id": a["id"], "name": a["name"], "note": ask("Note (what exactly you did, or press Enter): ").strip()})
        results.append(res)
        print(f"  amber after {res['amber']} s, red after {res['red']} s")
        ask("Undo the attack, clear the red state on the dashboard, and press Enter when the light is green again: ")
    doc = {"session": args.id, "kind": "bench attacks, real hardware, run by the team", "results": results,
           "recorded": time.strftime("%Y-%m-%d %H:%M:%S")}
    (out_dir / "bench_attacks.json").write_text(json.dumps(doc, indent=1))
    print("\n" + summarize(results) + f"\n\nSaved to {out_dir / 'bench_attacks.json'}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("plan")
    r = sub.add_parser("run")
    r.add_argument("--id", required=True)
    r.add_argument("--server", default="http://127.0.0.1:8000")
    r.add_argument("--token", required=True)
    r.add_argument("--limit", type=float, default=600.0, help="seconds to watch each attack")
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        for x in ATTACKS:
            print(f"- {x['name']}: {x['how']}\n    expected: {x['expect']}")
        return 0
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
