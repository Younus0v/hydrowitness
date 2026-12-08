"""Independent witnesses can make the light red together; a pressure transient is reported but never changes the light."""
from hydrowitness.demo import DEMO_SECRETS, demo_profile
from hydrowitness.engine.transients import detect_transient
from hydrowitness.schemas import ScadaSnapshot
from hydrowitness.service import HydroWitnessCore


def series(vals, t0=1000.0, dt=2.0):
    return [(t0 + i * dt, v) for i, v in enumerate(vals)]


def test_a_fast_surge_is_reported():
    s = series([60] * 20 + [60, 71, 66, 61, 60, 60])
    now = s[-1][0]
    d = detect_transient(s, now)
    assert d and d["change_psi"] >= 8 and "not proof" in d["text"]


def test_slow_drift_and_noise_are_not_transients():
    drift = series([60 - 0.1 * i for i in range(60)])
    assert detect_transient(drift, drift[-1][0]) is None
    noisy = series([60 + (0.8 if i % 2 else -0.8) for i in range(60)])
    assert detect_transient(noisy, noisy[-1][0]) is None


def test_too_little_or_too_slow_data_says_nothing():
    assert detect_transient(series([60, 75, 60]), 1010.0) is None
    slow = series([60] * 5 + [80] * 5, dt=40.0)
    assert detect_transient(slow, slow[-1][0]) is None


def test_the_transient_never_touches_the_light():
    p = demo_profile()
    base_psi = (p.tank_floor_elev_ft + 18.0 - p.pressure_tap_elev_ft) / 2.31

    def run(spike):
        core = HydroWitnessCore(p, dict(DEMO_SECRETS), clock=lambda: 2000.0)
        for i in range(40):
            psi = base_psi + (spike if i == 30 else 0.0)
            core.ingest_scada(ScadaSnapshot(t=1900.0 + i * 2, tank_level_ft=18.0, pump_status={"P1": False, "P2": False},
                                            pump_flow_gpm={}, demand_gpm=10.0, pressure_psi=psi))
        return core.evaluate(1980.0)

    with_spike, without = run(12.0), run(0.0)
    assert with_spike["pressure_transient"] and with_spike["pressure_transient"]["change_psi"] > 8
    assert without["pressure_transient"] is None
    assert with_spike["trust"]["state"] == without["trust"]["state"]          # the detector informs; it never decides


# ------------------------------------------------------------------ corroboration
from hydrowitness import config as C  # noqa: E402
from hydrowitness.engine.trust import TrustEngine  # noqa: E402
from tests.test_trust import NOW, inputs, nmsg, snap  # noqa: E402


def test_two_nodes_each_with_one_channel_corroborate_each_other_into_red(profile):
    s = snap(claims={"P1": True, "P2": True})
    one = {"acc": "STOPPED", "mic": "UNKNOWN"}
    nodes = {"NA": nmsg("NA", "STOPPED", **one), "NB": nmsg("NB", "STOPPED", **one)}
    r = TrustEngine(profile).evaluate(inputs(profile, scada=s, nodes=nodes))
    assert r.score < C.RED_AT                                         # the weights alone would stay amber
    assert r.state == "red" and any(f.startswith("corroborated:") for f in r.flags)


def test_one_node_alone_never_corroborates_itself(profile):
    s = snap(claims={"P1": False, "P2": True})
    nodes = {"NA": nmsg("NA", "STOPPED"), "NB": nmsg("NB", "STOPPED")}      # only NB contradicts
    r = TrustEngine(profile).evaluate(inputs(profile, scada=s, nodes=nodes))
    assert r.state == "amber" and not any(f.startswith("corroborated") for f in r.flags)


def test_a_stale_witness_does_not_count_as_a_second_source(profile):
    s = snap(claims={"P1": True, "P2": True})
    one = {"acc": "STOPPED", "mic": "UNKNOWN"}
    old = NOW - 800                                                          # freshness 0.11, below the 0.2 floor
    nodes = {"NA": nmsg("NA", "STOPPED", received=old, **one), "NB": nmsg("NB", "STOPPED", **one)}
    r = TrustEngine(profile).evaluate(inputs(profile, scada=s, nodes=nodes))
    assert r.state == "amber"
