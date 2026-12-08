"""The setup allowance default and the elevation cross-check."""
from hydrowitness.demo import demo_profile
from hydrowitness.engine.setup_checks import elevation_crosscheck, setup_checks
from hydrowitness.schemas import PSI_TO_FT, SiteProfile


def quiet(p, offset_ft=0.0, n=30, level=18.0):
    head = p.tank_floor_elev_ft + level - p.pressure_tap_elev_ft + offset_ft
    return [(level, head / PSI_TO_FT, 10.0) for _ in range(n)]


def test_a_real_site_gets_a_nonzero_allowance_unless_it_says_otherwise():
    d = demo_profile().model_dump()
    d.pop("setup_uncertainty_ft")
    assert SiteProfile(**d).setup_uncertainty_ft == 2.0
    assert demo_profile().setup_uncertainty_ft == 0.0          # the simulated plant has no survey error


def test_the_allowance_makes_the_worst_case_shorter_by_a_known_amount():
    from hydrowitness.engine.time_to_trouble import LevelReading, compute_clock
    p0 = demo_profile()
    p2 = p0.model_copy(update={"setup_uncertainty_ft": 2.0})
    lv = LevelReading(18.0, 1_000_000.0, "scada")
    a, b = compute_clock(p0, 1_000_000.0, lv).worst_min, compute_clock(p2, 1_000_000.0, lv).worst_min
    assert 150 < a - b < 230                                      # about 96 minutes per foot on the demo plant


def test_crosscheck_passes_when_elevations_are_right_and_flags_a_wrong_one():
    p = demo_profile()
    ok = elevation_crosscheck(p, quiet(p))
    assert ok and ok["ok"] and abs(ok["offset_ft"]) < 0.1
    bad = elevation_crosscheck(p, quiet(p, offset_ft=6.0))
    assert bad and not bad["ok"] and bad["offset_ft"] > 5.5 and "tank floor" in bad["text"]
    assert not elevation_crosscheck(p, quiet(p, offset_ft=-6.0))["ok"]


def test_crosscheck_ignores_busy_readings_and_needs_enough_data():
    p = demo_profile()
    assert elevation_crosscheck(p, quiet(p, 6.0, n=5)) is None
    busy = [(lv, psi, 250.0) for lv, psi, _ in quiet(p, 6.0)]           # high demand: friction makes the gap meaningless
    assert elevation_crosscheck(p, busy) is None
    assert elevation_crosscheck(p.model_copy(update={"pressure_tap_elev_ft": None}), quiet(p)) is None


def test_a_larger_allowance_widens_the_tolerance():
    p = demo_profile()
    s = quiet(p, offset_ft=4.0)
    assert not elevation_crosscheck(p, s)["ok"]
    assert elevation_crosscheck(p.model_copy(update={"setup_uncertainty_ft": 4.0}), s)["ok"]


def test_setup_checks_lists_the_zero_allowance_and_the_missing_tap():
    p = demo_profile()
    ids = [c["id"] for c in setup_checks(p, [])]
    assert "allowance_zero" in ids
    ids = [c["id"] for c in setup_checks(p.model_copy(update={"setup_uncertainty_ft": 2.0, "pressure_tap_elev_ft": None}), [])]
    assert ids == ["no_tap_elevation"]


def test_the_core_collects_quiet_samples_only_when_pumps_are_off_and_reports_them():
    from hydrowitness.schemas import ScadaSnapshot
    from hydrowitness.service import HydroWitnessCore
    p = demo_profile()
    from hydrowitness.demo import DEMO_SECRETS
    core = HydroWitnessCore(p, dict(DEMO_SECRETS), clock=lambda: 5000.0)
    for i in range(25):
        core.ingest_scada(ScadaSnapshot(t=4000.0 + i * 10, tank_level_ft=18.0, pump_status={"P1": False, "P2": False},
                                        pump_flow_gpm={}, demand_gpm=10.0,
                                        pressure_psi=(p.tank_floor_elev_ft + 18.0 - p.pressure_tap_elev_ft) / PSI_TO_FT))
    core.ingest_scada(ScadaSnapshot(t=4300.0, tank_level_ft=18.0, pump_status={"P1": True, "P2": False},
                                    pump_flow_gpm={"P1": 200.0}, demand_gpm=10.0, pressure_psi=60.0))
    assert len(core.quiet_samples) == 25
    assert any(c["id"] == "elevation_crosscheck" and c["ok"] for c in core.evaluate(5000.0)["setup_checks"])
