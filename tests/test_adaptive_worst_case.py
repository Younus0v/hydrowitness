"""The worst case adapts when the tank readings show demand above the configured peak (main break, fire flow, heat wave)."""
from hydrowitness.demo import demo_profile
from hydrowitness.engine.time_to_trouble import LevelReading, compute_clock, gal_per_ft_of_level, observed_demand_gpm

NOW = 86400.0 * 3 + 3 * 3600.0


def falling(profile, gpm, minutes=20, step_min=4, start=22.0):
    """Tank readings for a net draw of `gpm`, ending at NOW."""
    gpf = gal_per_ft_of_level(profile)
    pts = []
    for k in range(minutes // step_min + 1):
        t = NOW - (minutes - k * step_min) * 60.0
        pts.append((t, start - gpm * (k * step_min) / gpf))
    return pts


def test_observed_demand_recovers_the_draw_from_readings():
    p = demo_profile()
    got = observed_demand_gpm(p, falling(p, 900.0), NOW)
    assert got is not None and abs(got - 900.0) < 5.0
    assert abs(observed_demand_gpm(p, falling(p, 900.0), NOW, credited_gpm=100.0) - 1000.0) < 5.0   # confirmed inflow is added back


def test_it_says_nothing_when_there_is_too_little_to_go_on():
    p = demo_profile()
    assert observed_demand_gpm(p, falling(p, 900.0)[:2], NOW) is None                    # two points
    assert observed_demand_gpm(p, falling(p, 400.0, minutes=4, step_min=2), NOW) is None  # under five minutes
    flat = [(NOW - 600 + 100 * k, 20.0) for k in range(7)]
    assert observed_demand_gpm(p, flat, NOW) is None                                      # no fall
    assert observed_demand_gpm(p, [(t, v + (0.05 if i % 2 else -0.05)) for i, (t, v) in enumerate(flat)], NOW) is None   # noise only
    old = [(t - 7200, v) for t, v in falling(p, 900.0)]
    assert observed_demand_gpm(p, old, NOW) is None                                       # readings too old to count


def test_worst_case_gets_earlier_when_the_tank_shows_demand_above_the_peak():
    p = demo_profile()
    level = LevelReading(18.0, NOW, "scada")
    base = compute_clock(p, NOW, level)
    heavy = compute_clock(p, NOW, level, observed_demand=3.0 * p.peak_demand_gpm)
    assert heavy.worst_min < base.worst_min
    assert heavy.assumptions["demand_from_tank_readings"] and not base.assumptions["demand_from_tank_readings"]
    assert heavy.assumptions["worst_demand_gpm"] > 3.0 * p.peak_demand_gpm
    assert any("falling faster" in n for n in heavy.notes)
    assert any("tank readings show" in x for x in heavy.assumption_lines)


def test_ordinary_demand_changes_nothing():
    p = demo_profile()
    level = LevelReading(18.0, NOW, "scada")
    base = compute_clock(p, NOW, level)
    same = compute_clock(p, NOW, level, observed_demand=0.5 * p.peak_demand_gpm)
    assert same.worst_min == base.worst_min and not same.assumptions["demand_from_tank_readings"]


def test_a_big_draw_at_night_is_caught_even_below_the_daytime_peak():
    p = demo_profile()
    level = LevelReading(18.0, NOW, "scada")
    typ = p.typical_demand_gpm_by_hour[int(((NOW / 3600) + p.utc_offset_hours) % 24)]
    obs = typ * 2.0
    assert obs < p.peak_demand_gpm                    # below the daytime peak, so only the comparison with this hour's normal can catch it
    res = compute_clock(p, NOW, level, observed_demand=obs)
    assert res.assumptions["demand_from_tank_readings"]
    assert res.worst_min < compute_clock(p, NOW, level).worst_min


def test_service_feeds_operator_readings_into_the_clock():
    from hydrowitness.schemas import ManualReading
    from hydrowitness.service import HydroWitnessCore
    p = demo_profile()
    t = {"now": NOW}
    svc = HydroWitnessCore(p, {}, clock=lambda: t["now"])
    for ts, v in falling(p, 3.0 * p.peak_demand_gpm):
        svc.manual.append(ManualReading(t=ts, kind="tank_level_ft", value=v, operator="olga"))
    assert svc._observed_demand(NOW) is not None and svc._observed_demand(NOW) > 2.5 * p.peak_demand_gpm
