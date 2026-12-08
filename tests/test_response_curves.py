"""The response-curve tool for direct-pumping sites: curves from an EPANET model feed the direct-mode clock."""
import json

import pytest

wntr = pytest.importorskip("wntr")

from hydrowitness.demo import demo_profile  # noqa: E402
from hydrowitness.engine.time_to_trouble import compute_clock  # noqa: E402
from hydrowitness.schemas import ResponseCurve  # noqa: E402
from tools.make_response_curves import build_curves, main  # noqa: E402

FT = 0.3048


def small_system():
    """Pumped reservoir, an elevated 2,000 gal tank on the main, a junction for customers."""
    wn = wntr.network.WaterNetworkModel()
    wn.options.time.duration = 3600
    wn.add_reservoir("R", base_head=10 * FT)
    wn.add_junction("JP", elevation=10 * FT)
    wn.add_pipe("P0", "R", "JP", length=10, diameter=0.5, roughness=130)
    wn.add_junction("J1", elevation=100 * FT)
    wn.add_curve("pc", "HEAD", [(0.0, 330 * FT), (6.3e-3, 250 * FT), (1.1e-2, 100 * FT)])
    wn.add_pump("PU1", "JP", "J1", pump_type="HEAD", pump_parameter="pc")
    wn.add_tank("T1", elevation=100 * FT, init_level=6 * FT, min_level=0.0, max_level=8 * FT, diameter=5 * FT)
    wn.add_pipe("PT", "J1", "T1", length=20, diameter=0.3, roughness=130)
    wn.add_junction("J2", base_demand=6.3e-5, elevation=40 * FT)          # 1 gpm base, scaled by the tool
    wn.add_pipe("P2", "J1", "J2", length=1500 * FT, diameter=0.2, roughness=120)
    return wn


def test_curves_fall_with_the_pumps_lost_and_more_demand_falls_faster():
    wn = small_system()
    before = wn.pump_name_list[:]
    cs = build_curves(wn, "J2", ["PU1"], [20.0, 60.0], hours=1.0, step_s=60)
    assert wn.get_link("PU1").initial_status.name != "Closed" and wn.pump_name_list == before        # the model is not changed
    assert [c["demand_gpm"] for c in cs] == [20.0, 60.0]
    assert all(len(c["minutes"]) == len(c["psi"]) > 10 for c in cs)
    assert cs[0]["psi"][-1] < cs[0]["psi"][0] and cs[1]["psi"][-1] < cs[1]["psi"][0]
    assert cs[1]["psi"][-1] <= cs[0]["psi"][-1]


def test_curves_load_into_a_direct_profile_and_give_a_clock():
    cs = build_curves(small_system(), "J2", ["PU1"], [20.0, 300.0], hours=1.0, step_s=60)
    p = demo_profile().model_copy(update={"mode": "direct", "response_curves": [ResponseCurve(**c) for c in cs],
                                          "min_pressure_psi": 20.0, "peak_demand_gpm": 300.0})
    r = compute_clock(p, 1_000_000.0, None)
    assert r.ok and r.mode == "direct" and r.quality == "model_only"
    assert r.worst_min is not None and r.worst_min <= (r.expected_min or 1e9)


def test_bad_inputs_are_refused_with_a_clear_message(tmp_path):
    wn = small_system()
    with pytest.raises(ValueError, match="critical node"):
        build_curves(wn, "NOPE", ["PU1"], [10.0])
    with pytest.raises(ValueError, match="pump"):
        build_curves(wn, "J2", ["NOPE"], [10.0])
    inp = tmp_path / "s.inp"
    wntr.network.write_inpfile(wn, str(inp))
    out = tmp_path / "c.json"
    assert main(["--inp", str(inp), "--critical", "J2", "--pumps", "PU1", "--demands", "30", "--hours", "0.5", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["mode"] == "direct"
    assert main(["--inp", str(inp), "--critical", "ZZ", "--pumps", "PU1", "--demands", "30", "--out", str(out)]) == 2
