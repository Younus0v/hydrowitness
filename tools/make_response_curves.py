"""Response curves for a direct-pumping (no ground-storage tank) site, from an EPANET model of that site.

    python tools/make_response_curves.py --inp site.inp --critical J12 --pumps PU1 PU2 --demands 100 200 300 --hours 6 --out curves.json

For each total demand, every named pump is closed at time 0 and the pressure at the critical junction is simulated forward
(WNTR / EPANET, Hazen-Williams, demand-driven). The output is the list that goes into the site profile as `response_curves`
with `"mode": "direct"`. The server only interpolates these curves; it does not simulate.

What this is not: the curves are only as good as the EPANET model of the site. A model that was never calibrated to the real
system gives curves with the same error. Without any storage downstream of the pumps, pressure collapses within a minute or
two, and the curves will say so.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import warnings
from pathlib import Path

PSI_PER_M = 1.42233


def build_curves(wn, critical: str, pumps: list[str], demands: list[float], hours: float = 6.0, step_s: int = 60,
                 scenario: str = "all_pumps_off") -> list[dict]:
    """wn: a WNTR WaterNetworkModel (it is copied, never changed). demands: total system demand in gpm for each curve."""
    import copy

    import wntr

    if critical not in wn.node_name_list:
        raise ValueError(f"critical node {critical!r} is not in the model")
    for p in pumps:
        if p not in wn.pump_name_list:
            raise ValueError(f"pump {p!r} is not in the model")
    gpm_to_m3s = 6.30902e-5
    junctions = [wn.get_node(n) for n in wn.junction_name_list]
    base_total = sum(j.base_demand for j in junctions)               # m3/s, before any pattern
    if base_total <= 0:
        raise ValueError("the model has no base demand to scale")
    out = []
    for d in sorted(demands):
        m = copy.deepcopy(wn)
        m.options.time.duration = int(hours * 3600)
        m.options.time.hydraulic_timestep = step_s
        m.options.time.report_timestep = step_s
        m.options.hydraulic.demand_model = "DDA"
        m.options.hydraulic.headloss = "H-W"
        m.options.hydraulic.demand_multiplier = (d * gpm_to_m3s) / base_total
        for n in m.junction_name_list:                                # a flat demand: patterns would hide the number asked for
            for dem in m.get_node(n).demand_timeseries_list:
                dem.pattern_name = None
        for p in pumps:
            m.get_link(p).initial_status = "Closed"
        with warnings.catch_warnings(), tempfile.TemporaryDirectory() as tmp:       # EPANET writes scratch files; keep them out of the repo
            warnings.simplefilter("ignore")
            res = wntr.sim.EpanetSimulator(m).run_sim(file_prefix=os.path.join(tmp, "sim"))
        s = res.node["pressure"][critical]
        out.append({"demand_gpm": float(d), "scenario": scenario,
                    "minutes": [round(float(t) / 60.0, 3) for t in s.index],
                    "psi": [round(float(v) * PSI_PER_M, 2) for v in s.values]})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--critical", required=True, help="node id of the critical service point")
    ap.add_argument("--pumps", nargs="+", required=True, help="link ids of the pumps lost in the scenario")
    ap.add_argument("--demands", nargs="+", type=float, required=True, help="total demands in gpm, one curve each")
    ap.add_argument("--hours", type=float, default=6.0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    import wntr
    try:
        curves = build_curves(wntr.network.WaterNetworkModel(a.inp), a.critical, a.pumps, a.demands, a.hours)
    except ValueError as e:
        print("error:", e, file=sys.stderr)
        return 2
    Path(a.out).write_text(json.dumps({"mode": "direct", "response_curves": curves}, indent=1))
    print(f"wrote {len(curves)} curves to {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
