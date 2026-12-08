"""Checks on the numbers typed at setup, made from what the plant itself reports.

The clock trusts the tank-floor, tap and critical-point elevations typed in. A wrong one moves the countdown by about
an hour and a half per foot (see results/sensitivity.md). Two checks:

* the allowance: a profile that sets `setup_uncertainty_ft` to 0 is saying its elevations are exact;
* the elevation cross-check: when the tank is at rest (low demand, pumps off), the transmitter pressure must equal the
  water depth above the transmitter. The median gap over many such readings is the combined error of the typed floor
  elevation, tap elevation and level sensor zero, and it can be compared with the allowance.

Both only report. Neither changes the clock, the trust light or anything on the plant.
"""
from __future__ import annotations

import statistics
from typing import Iterable, Optional

from .. import config as C
from ..schemas import PSI_TO_FT, SiteProfile

MIN_SAMPLES = 20
QUIET_DEMAND_FRACTION = 0.25        # only readings taken at under a quarter of the configured peak
TRANSMITTER_NOISE_FT = 1.0          # about 0.4 psi: a typical transmitter's accuracy plus reading noise


def elevation_crosscheck(profile: SiteProfile, samples: Iterable[tuple[float, float, Optional[float]]]) -> Optional[dict]:
    """samples: (tank level ft, pressure psi, demand gpm or None) from times SCADA was trusted and all pumps were off.
    Returns None when there is not enough quiet data to judge, otherwise a dict with the offset and a verdict."""
    tap = profile.pressure_tap_elev_ft
    if tap is None:
        return None
    gaps = []
    for level, psi, demand in samples:
        if level is None or psi is None:
            continue
        if demand is not None and profile.peak_demand_gpm > 0 and demand > QUIET_DEMAND_FRACTION * profile.peak_demand_gpm:
            continue
        gaps.append(psi * PSI_TO_FT - (profile.tank_floor_elev_ft + level - tap))
    if len(gaps) < MIN_SAMPLES:
        return None
    offset = statistics.median(gaps)
    friction = profile.headloss_margin_ft * QUIET_DEMAND_FRACTION ** C.HEADLOSS_EXPONENT
    tol = max(profile.setup_uncertainty_ft, 1.0) + TRANSMITTER_NOISE_FT + friction
    ok = abs(offset) <= tol
    direction = "higher" if offset > 0 else "lower"
    return {"samples": len(gaps), "offset_ft": round(offset, 2), "tolerance_ft": round(tol, 2), "ok": ok,
            "text": (f"At low demand the pressure transmitter reads {abs(offset):.1f} ft {direction} than the typed elevations predict "
                     f"({len(gaps)} readings; allowed {tol:.1f} ft). Check the tank floor elevation, the transmitter's elevation and the level sensor's zero.") if not ok
            else f"The pressure transmitter agrees with the typed elevations to within {abs(offset):.1f} ft ({len(gaps)} quiet readings)."}


def setup_checks(profile: SiteProfile, samples: Iterable[tuple[float, float, Optional[float]]]) -> list[dict]:
    out: list[dict] = []
    if profile.setup_uncertainty_ft <= 0:
        out.append({"id": "allowance_zero", "level": "check",
                    "text": "The setup allowance is 0 ft, so the worst case trusts the typed elevations exactly. "
                            "Set setup_uncertainty_ft (2 ft is the default) unless the elevations were surveyed twice."})
    x = elevation_crosscheck(profile, samples)
    if x is not None:
        out.append({"id": "elevation_crosscheck", "level": "ok" if x["ok"] else "check", **x})
    elif profile.pressure_tap_elev_ft is None:
        out.append({"id": "no_tap_elevation", "level": "info",
                    "text": "No pressure_tap_elev_ft is set, so the typed elevations cannot be cross-checked against the transmitter."})
    return out
