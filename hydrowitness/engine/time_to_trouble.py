"""Time-to-Trouble engine (project document section 5.3).

Storage mode: minutes until tank level falls to L_min, the lowest level at which the
critical service point still has the minimum pressure.

    L_min  = critical elevation + (min_psi * 2.31 ft/psi) + headloss margin - tank floor elevation
    V_use  = tank area * (level - L_min) * 7.48 gal/ft3
    worst  : demand at the site's peak, pumps off unless a witness shows water is moving
    expected: typical demand by hour of day, integrated forward. The headloss margin is entered ONCE, as the
             friction loss from the tank to the critical point at the configured peak demand. At lower demand
             there is less friction (it grows with flow^1.852), so the expected case scales the margin down
             with the hour's demand. Validation V1 showed that using the peak-demand margin at every hour made
             the expected case about 36% too pessimistic; the worst case keeps the full margin.

Inflow is credited ONLY when a witness shows water is actually moving. A running motor alone
earns no credit: a pump can run against a closed valve and deliver nothing.

Every estimate states what it is based on and how old that data is. As data ages the worst
case gets more pessimistic (level uncertainty grows), so the displayed range widens.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .. import config as C
from ..schemas import GAL_PER_FT3, PSI_TO_FT, SiteProfile


@dataclass
class LevelReading:
    value_ft: float
    t: float
    source: str  # "scada", "operator", "scada_last_trusted", "scada_untrusted"


@dataclass
class CreditedFlow:
    pump_id: str
    gpm: float          # already includes the 0.8 safety factor
    confirmed_t: float
    reason: str


@dataclass
class ClockResult:
    mode: str
    ok: bool
    basis: str
    level_ft: Optional[float] = None
    level_age_s: Optional[float] = None
    l_min_ft: Optional[float] = None
    usable_gal: Optional[float] = None
    worst_min: Optional[float] = None         # None with ok=True means "not falling"
    expected_min: Optional[float] = None
    credited_gpm: float = 0.0
    credited_pumps: list[str] = field(default_factory=list)
    uncertainty_ft: float = 0.0
    needs_operator_reading: bool = False
    notes: list[str] = field(default_factory=list)
    # How far the estimate can be leaned on, in plain terms (added so the screen never has to guess):
    state: str = "unavailable"            # unavailable | empty | falling | not_falling
    horizon_h: float = C.EXPECTED_HORIZON_H
    level_source: Optional[str] = None
    level_source_text: str = ""
    quality: str = "none"                 # none | fresh | aging | old | model_only
    quality_text: str = ""
    uncertainty_cost_min: Optional[float] = None   # minutes of worst case given up because the reading is not fresh
    worst_level_now_ft: Optional[float] = None     # tank level now in the worst case (reading minus drawdown minus uncertainty)
    assumptions: dict = field(default_factory=dict)
    assumption_lines: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return self.__dict__.copy()


# ------------------------------------------------------------------ small helpers


def format_age(sec: Optional[float]) -> str:
    """'45 s', '12 min', '2 h 05 min'. The same wording the dashboard uses for ages."""
    if sec is None:
        return "unknown age"
    sec = max(0, round(sec))
    if sec < 90:
        return f"{sec} s"
    m = round(sec / 60)
    if m < 90:
        return f"{m} min"
    return f"{m // 60} h {m % 60:02d} min"


LEVEL_SOURCE_TEXT = {
    "scada": "the SCADA tank level (it agrees with the witnesses)",
    "operator": "an operator's own tank reading",
    "scada_last_trusted": "the last SCADA level that could be trusted, rolled forward by the model",
    "scada_untrusted": "a SCADA level that cannot be trusted, rolled forward by the model",
}


def l_min_ft(profile: SiteProfile) -> float:
    """Lowest tank level that still gives the critical point its minimum pressure. Never below 0: a critical
    point far below the tank floor can have pressure to spare, but an empty tank delivers nothing. (Found by
    validation V1: without this floor the clock waited for a tank level below the bottom of the tank.)"""
    head_needed = profile.min_pressure_psi * PSI_TO_FT + profile.headloss_margin_ft
    return max(0.0, profile.critical_point_elev_ft + head_needed - profile.tank_floor_elev_ft)


def tank_area(profile: SiteProfile) -> float:
    return float(profile.tank_area_sqft)


def gal_per_ft_of_level(profile: SiteProfile) -> float:
    return tank_area(profile) * GAL_PER_FT3


def usable_gal(profile: SiteProfile, level_ft: float) -> float:
    return max(0.0, (level_ft - l_min_ft(profile)) * gal_per_ft_of_level(profile))


def local_hour(profile: SiteProfile, t: float) -> int:
    return int(((t / 3600.0) + profile.utc_offset_hours) % 24)


def typical_demand(profile: SiteProfile, t: float) -> float:
    return float(profile.typical_demand_gpm_by_hour[local_hour(profile, t)])


def level_uncertainty_ft(age_s: float, source: str) -> float:
    unc = C.LEVEL_BASE_UNCERTAINTY_FT + C.LEVEL_DRIFT_FT_PER_MIN * max(0.0, age_s) / 60.0
    if source in ("scada_untrusted", "scada_last_trusted"):
        unc += C.UNTRUSTED_EXTRA_UNCERTAINTY_FT
    return unc


def credited_inflow(profile: SiteProfile, pump_id: str, ttl_ok: bool = True) -> float:
    p = profile.pump(pump_id)
    return 0.0 if (p is None or not ttl_ok) else p.rated_gpm * C.INFLOW_SAFETY_FACTOR


def expected_l_min_ft(profile: SiteProfile, demand_gpm: float) -> float:
    """L_min for the expected case: the headloss margin scaled to this hour's demand."""
    ratio = min(max(demand_gpm / profile.peak_demand_gpm, 0.0), 1.0) if profile.peak_demand_gpm > 0 else 1.0
    margin = profile.headloss_margin_ft * ratio ** C.HEADLOSS_EXPONENT
    return max(0.0, profile.critical_point_elev_ft + profile.min_pressure_psi * PSI_TO_FT + margin - profile.tank_floor_elev_ft)


def _cap(profile: SiteProfile, level_ft: float) -> float:
    return min(level_ft, profile.tank_height_ft) if profile.tank_height_ft else level_ft


def _integrate_expected(profile: SiteProfile, t0: float, level_ft: float, q_in: float,
                        horizon_h: float = C.EXPECTED_HORIZON_H) -> Optional[float]:
    """Minutes until the level reaches the expected-case L_min, stepping through the typical hourly demand.

    Returns None if the tank is not falling to it within the horizon.
    """
    gpf = gal_per_ft_of_level(profile)
    t = t0
    lvl = level_ft
    end = t0 + horizon_h * 3600.0
    while t < end:
        demand = typical_demand(profile, t)
        lmin = expected_l_min_ft(profile, demand)
        if lvl <= lmin:
            return (t - t0) / 60.0
        next_hour = (math.floor(t / 3600.0) + 1) * 3600.0
        dt_min = (min(next_hour, end) - t) / 60.0
        net = demand - q_in
        if net > 1e-9:
            drop_ft = net * dt_min / gpf
            if lvl - drop_ft <= lmin:
                return (t - t0) / 60.0 + (lvl - lmin) / (net / gpf)
            lvl -= drop_ft
        else:
            lvl = _cap(profile, lvl + (-net) * dt_min / gpf)
        t = min(next_hour, end)
    return None


# ------------------------------------------------------------------------ the clock


def observed_demand_gpm(profile: SiteProfile, samples: list[tuple[float, float]], now: float,
                        credited_gpm: float = 0.0) -> Optional[float]:
    """How much water the system is drawing, judged from real tank readings alone.

    ``samples`` are (time, level_ft) pairs from readings that can be relied on (trusted SCADA levels and operator readings).
    A straight line is fitted to the last half hour; the tank's fall times its area, plus any inflow a witness confirmed,
    is the demand. Returns None when there is too little to say (few points, short span, or a change inside the level noise).
    Unconfirmed pumps are not added, so this can under-state demand but never over-state it."""
    pts = sorted((t, v) for t, v in samples if 0 <= now - t <= C.OBSERVED_DEMAND_WINDOW_S and math.isfinite(v))
    if len(pts) < C.OBSERVED_DEMAND_MIN_POINTS or pts[-1][0] - pts[0][0] < C.OBSERVED_DEMAND_MIN_SPAN_S:
        return None
    n = len(pts)
    mt = sum(t for t, _ in pts) / n
    mv = sum(v for _, v in pts) / n
    den = sum((t - mt) ** 2 for t, _ in pts)
    if den <= 0:
        return None
    slope = sum((t - mt) * (v - mv) for t, v in pts) / den             # ft per second
    fall_ft = -slope * (pts[-1][0] - pts[0][0])
    if fall_ft < C.OBSERVED_DEMAND_MIN_DROP_FT:
        return None
    return max(0.0, -slope * 60.0 * gal_per_ft_of_level(profile) + credited_gpm)


def compute_clock(profile: SiteProfile, now: float, level: Optional[LevelReading],
                  credits: Optional[list[CreditedFlow]] = None, observed_demand: Optional[float] = None) -> ClockResult:
    credits = credits or []
    if profile.mode == "direct":
        return _compute_direct(profile, now, credits)

    lmin = l_min_ft(profile)
    if level is not None and not math.isfinite(level.value_ft):
        level = None                          # NaN or infinity is not a reading: ask for a person to read the tank
    elif level is not None and profile.tank_height_ft and level.value_ft > profile.tank_height_ft:
        level = LevelReading(profile.tank_height_ft, level.t, level.source)   # a tank cannot hold more than its height
    if level is None:
        return ClockResult(mode="storage", ok=False, l_min_ft=lmin, needs_operator_reading=True,
                           basis="No tank level available. Read the tank sight glass and enter it.",
                           state="unavailable", quality="none",
                           quality_text="There is no tank reading to build an estimate from, so there is no estimate.",
                           assumptions={"worst_demand_gpm": profile.peak_demand_gpm, "horizon_h": C.EXPECTED_HORIZON_H},
                           assumption_lines=["No estimate is shown because no tank level is available. Nothing is guessed."])

    age = max(0.0, now - level.t)
    unc = level_uncertainty_ft(age, level.source)
    q_in = sum(c.gpm for c in credits)
    gpf = gal_per_ft_of_level(profile)

    # Inflow is credited only from the moment each individual witness confirmed it. Integrate
    # piecewise across all staggered confirmation times inside [level.t, now] so a late confirmation
    # never rolls backward onto an earlier pump's interval.
    clamped_credits = [(min(max(c.confirmed_t, level.t), now), max(0.0, float(c.gpm))) for c in credits]
    breakpoints = sorted({level.t, now} | {tc for tc, _ in clamped_credits})

    # Worst case: peak demand, credited inflow only, level uncertainty subtracted. If the tank readings show the system is
    # already drawing more than the configured peak (main break, fire flow), plan for what is observed instead, with its
    # larger friction loss, so the clock is not optimistic during the event it exists for.
    peak_w = profile.peak_demand_gpm
    typ_now = typical_demand(profile, now)
    adaptive = False
    if observed_demand and profile.peak_demand_gpm > 0:
        # Compare what the tank shows with what this hour normally draws, not only with the configured peak: a heat wave
        # or a main break seen at 3 a.m. is far above the night-time demand even though it is below the daytime peak.
        adaptive = bool(observed_demand > profile.peak_demand_gpm * C.OBSERVED_DEMAND_TRIGGER
                        or (typ_now > 0 and observed_demand > typ_now * C.OBSERVED_VS_TYPICAL_TRIGGER))
    if adaptive:
        scale = max(observed_demand / typ_now, 1.0) if typ_now > 0 else 1.0       # a whole-day increase (heat wave)
        extra = max(observed_demand - typ_now, 0.0)                               # an added draw (main break, fire flow)
        peak_w = max(profile.peak_demand_gpm * scale, profile.peak_demand_gpm + extra, observed_demand) * C.OBSERVED_DEMAND_MARGIN
        ratio = peak_w / profile.peak_demand_gpm
        lmin = max(0.0, profile.critical_point_elev_ft + profile.min_pressure_psi * PSI_TO_FT
                   + profile.headloss_margin_ft * ratio ** C.HEADLOSS_EXPONENT - profile.tank_floor_elev_ft)
    net_w = peak_w - q_in
    drop_gal = 0.0
    for a, b in zip(breakpoints, breakpoints[1:]):
        if b <= a:
            continue
        q_seg = sum(gpm for tc, gpm in clamped_credits if tc <= a)
        drop_gal += max(peak_w - q_seg, 0.0) * (b - a) / 60.0
    drop_w_ft = drop_gal / gpf
    setup_allowance = profile.setup_uncertainty_ft
    level_w = level.value_ft - drop_w_ft - unc - setup_allowance
    usable_w = max(0.0, (level_w - lmin) * gpf)
    # Always report an already-below-threshold effective level as 0.0 min ("empty"), even if
    # credited inflow currently exceeds peak demand and the tank is beginning to recover.
    if usable_w <= 0:
        worst: Optional[float] = 0.0
    elif net_w <= 0:
        worst = None
    else:
        worst = usable_w / net_w
    # What the reading's age costs: the same worst case if the reading were exactly right.
    usable_exact = max(0.0, (level.value_ft - drop_w_ft - lmin) * gpf)
    unc_cost = None if (worst is None or net_w <= 0) else max(0.0, usable_exact / net_w - worst)

    # Expected case: typical hourly demand rolled forward piecewise from the reading, then integrated on, with the
    # headloss margin scaled to each hour's demand.
    lvl_now = _roll_expected_level_piecewise(profile, level.t, now, level.value_ft, clamped_credits)
    expected = _integrate_expected(profile, now, lvl_now, q_in)
    if worst is not None and expected is not None:
        expected = max(expected, worst)   # the range never inverts

    basis = {
        "scada": "SCADA level (trusted)",
        "operator": "operator tank reading",
        "scada_last_trusted": "last trusted SCADA level, rolled forward (model only)",
        "scada_untrusted": "SCADA level that can't be trusted (model only)",
    }.get(level.source, level.source)
    notes = []
    if credits:
        notes.append("Inflow credited: " + ", ".join(f"{c.pump_id} {c.gpm:.0f} gpm ({c.reason})" for c in credits))
    else:
        notes.append("No inflow credited: pumps assumed off until a witness shows water moving.")
    if usable_w <= 0 and net_w <= 0:
        notes.append("Effective tank level is already at or below the minimum pressure threshold; inflow is recovering the tank, but confirm pressure on site now.")
    if adaptive:
        notes.append(f"The tank is falling faster than the configured peak of {profile.peak_demand_gpm:.0f} gpm allows: the readings imply "
                     f"about {observed_demand:.0f} gpm. The worst case now plans for {peak_w:.0f} gpm. This can mean a main break, fire flow or a wrong peak setting.")
    else:
        notes.append(f"Worst case assumes demand never exceeds the configured peak of {profile.peak_demand_gpm:.0f} gpm "
                     "unless the tank readings show a faster fall. A burst between readings can still outrun it: re-read the tank to re-anchor this clock.")

    model_only = level.source in ("scada_last_trusted", "scada_untrusted")
    if model_only:
        quality = "model_only"
    elif age <= C.CLOCK_FRESH_S:
        quality = "fresh"
    elif age <= C.CLOCK_OLD_S:
        quality = "aging"
    else:
        quality = "old"
    cost_txt = (f" (about {format_minutes(unc_cost)} of the worst case)" if unc_cost is not None and unc_cost >= 1 else "")
    quality_text = {
        "fresh": f"Fresh: the tank reading is {format_age(age)} old.",
        "aging": f"Aging: the tank reading is {format_age(age)} old. The worst case already subtracts {unc:.1f} ft for that age{cost_txt}.",
        "old": f"Old: the tank reading is {format_age(age)} old. The worst case already subtracts {unc:.1f} ft for that age{cost_txt}. Read the tank again.",
        "model_only": f"Model only: there is no current measurement. The level comes from {format_age(age)} ago and is rolled forward by the model; "
                      f"the worst case subtracts {unc:.1f} ft for that{cost_txt}.",
    }[quality]
    typ_now = typical_demand(profile, now)
    if credits:
        inflow_line = ("Inflow credited: " + ", ".join(f"{c.pump_id} {c.gpm:.0f} gpm ({c.reason})" for c in credits)
                       + ". A pump that only sounds like it is running earns no credit.")
    else:
        inflow_line = "Inflow: none credited. A pump counts only after a person confirms water is moving."
    lines = [
        (f"Worst case: the tank readings show about {observed_demand:.0f} gpm, above the configured peak of {profile.peak_demand_gpm:.0f} gpm, "
         f"so it plans for {peak_w:.0f} gpm. {inflow_line}") if adaptive else
        f"Worst case: demand stays at the configured peak of {profile.peak_demand_gpm:.0f} gpm. {inflow_line}",
        f"Expected case: typical demand for each hour of the day (now about {typ_now:.0f} gpm), looking up to {C.EXPECTED_HORIZON_H} h ahead.",
        f"Level: {LEVEL_SOURCE_TEXT.get(level.source, level.source)}, {format_age(age)} old. "
        f"The worst case subtracts {unc:.1f} ft for that age" + (" and the model's guesswork." if model_only else "."),
        f"Friction: a {profile.headloss_margin_ft:.1f} ft headloss margin at peak demand (scaled down at lower demand in the expected case); "
        f"the line is {profile.min_pressure_psi:.0f} psi at the farthest customer.",
    ]
    if setup_allowance > 0:
        lines.append(f"Setup allowance: the worst case also subtracts {setup_allowance:.1f} ft of tank level, because the elevations typed into setup may be a little off.")
    state = "not_falling" if worst is None else ("empty" if worst <= 0 else "falling")
    return ClockResult(
        mode="storage", ok=True, basis=f"{basis}, {int(age)} s old", level_ft=level.value_ft,
        level_age_s=age, l_min_ft=lmin, usable_gal=usable_w, worst_min=worst, expected_min=expected,
        credited_gpm=q_in, credited_pumps=[c.pump_id for c in credits], uncertainty_ft=unc,
        needs_operator_reading=model_only, notes=notes,
        state=state, level_source=level.source, level_source_text=LEVEL_SOURCE_TEXT.get(level.source, level.source),
        quality=quality, quality_text=quality_text, uncertainty_cost_min=unc_cost, worst_level_now_ft=level_w,
        assumptions={"worst_demand_gpm": peak_w, "demand_from_tank_readings": bool(adaptive), "observed_demand_gpm": observed_demand,
                     "expected_demand_now_gpm": typ_now,
                     "inflow_credited_gpm": q_in, "horizon_h": C.EXPECTED_HORIZON_H,
                     "headloss_margin_ft": profile.headloss_margin_ft, "min_pressure_psi": profile.min_pressure_psi,
                     "level_uncertainty_ft": unc, "setup_allowance_ft": setup_allowance},
        assumption_lines=lines,
    )


def _roll_expected_level(profile: SiteProfile, t0: float, now: float, level0: float, q_in: float,
                         inflow_from: float) -> float:
    """Roll the expected-case tank level forward from the reading time to now. Inflow counts only from the
    time a witness confirmed it."""
    return _roll_expected_level_piecewise(profile, t0, now, level0, [(inflow_from, q_in)] if q_in > 0 else [])


def _roll_expected_level_piecewise(profile: SiteProfile, t0: float, now: float, level0: float,
                                   clamped_credits: list[tuple[float, float]]) -> float:
    """Roll the expected-case tank level forward across both hourly demand boundaries and staggered credit times."""
    gpf = gal_per_ft_of_level(profile)
    lvl = level0
    t = t0
    credit_times = sorted({tc for tc, _ in clamped_credits if t0 < tc < now})
    while t < now:
        nxt = min((math.floor(t / 3600.0) + 1) * 3600.0, now)
        for tc in credit_times:
            if tc > t:
                nxt = min(nxt, tc)
                break
        q = sum(gpm for tc, gpm in clamped_credits if tc <= t)
        lvl = _cap(profile, lvl - (typical_demand(profile, t) - q) * (nxt - t) / 60.0 / gpf)
        t = nxt
    return lvl


# ------------------------------------------------------------------- direct pumping


def _crossing_minutes(curve_min: list[float], curve_psi: list[float], limit_psi: float) -> Optional[float]:
    for i in range(1, len(curve_min)):
        a, b = curve_psi[i - 1], curve_psi[i]
        if a >= limit_psi > b:
            frac = (a - limit_psi) / (a - b) if a != b else 0.0
            return curve_min[i - 1] + frac * (curve_min[i] - curve_min[i - 1])
    if curve_psi and curve_psi[0] < limit_psi:
        return 0.0
    return None


def _compute_direct(profile: SiteProfile, now: float, credits: list[CreditedFlow]) -> ClockResult:
    """No storage: the clock comes from precomputed WNTR response curves."""
    curves = sorted(profile.response_curves, key=lambda c: c.demand_gpm)
    if not curves:
        return ClockResult(mode="direct", ok=False, state="unavailable",
                           basis="Direct-pumping site: response curves are not loaded for this site.",
                           assumption_lines=["No estimate is shown because this site has no response curves."],
                           notes=["Direct-pumping mode needs response curves computed for this site with WNTR/EPANET. "
                                  "Generate them with tools/make_response_curves.py from an EPANET model of the site. "
                                  "Direct-pumping sites are supported only in that model-based way, and none has been tried on a real system."])
    worst_curve = next((c for c in curves if c.demand_gpm >= profile.peak_demand_gpm), curves[-1])
    typ = typical_demand(profile, now)
    exp_curve = next((c for c in curves if c.demand_gpm >= typ), curves[-1])
    worst = _crossing_minutes(worst_curve.minutes, worst_curve.psi, profile.min_pressure_psi)
    expected = _crossing_minutes(exp_curve.minutes, exp_curve.psi, profile.min_pressure_psi)
    if worst is not None and expected is not None:
        expected = max(expected, worst)
    return ClockResult(
        mode="direct", ok=True, worst_min=worst, expected_min=expected,
        basis=f"precomputed response curves (peak {worst_curve.demand_gpm:.0f} gpm / typical {exp_curve.demand_gpm:.0f} gpm)",
        notes=["Direct-pumping systems have minutes, not hours. Confirm on site."],
        state="not_falling" if worst is None else ("empty" if worst <= 0 else "falling"), quality="model_only",
        quality_text="Model only: the estimate comes from precomputed response curves, not from a live measurement.",
        assumptions={"worst_demand_gpm": worst_curve.demand_gpm, "expected_demand_now_gpm": exp_curve.demand_gpm,
                     "horizon_h": C.EXPECTED_HORIZON_H, "min_pressure_psi": profile.min_pressure_psi},
        assumption_lines=[f"Worst case uses the response curve for {worst_curve.demand_gpm:.0f} gpm; expected uses {exp_curve.demand_gpm:.0f} gpm. "
                          "Both assume every pump is lost."],
    )


def format_minutes(m: Optional[float]) -> str:
    if m is None:
        return "stable"
    if m != m:
        return "unknown"
    if math.isinf(m):
        return "stable" if m > 0 else "0 min"
    h, mm = divmod(int(round(m)), 60)
    return f"{h} h {mm:02d} min" if h else f"{mm} min"


def clock_text(r: ClockResult, which: str) -> str:
    """The one wording for the countdown, used by the dashboard, the alerts and the playbook, so they never differ.
    which is "worst" or "expected". Zero is "0 min", never blank or "stable"; no estimate says so."""
    if not r.ok:
        return "estimate unavailable"
    m = r.worst_min if which == "worst" else r.expected_min
    if m is None:
        return "not falling" if which == "worst" else f"not falling within {int(r.horizon_h)} h"
    return format_minutes(max(0.0, m))
