"""Pressure-transient detector (a possible sign of a valve closing or a pump tripping).

Closing a valve or tripping a pump quickly makes the water hammer: pressure jumps by many psi within seconds and then
rings down. A slow drift does not look like this. The detector looks for a fast excursion in a pressure series.

What this is and is not:
* It only produces an information card. It never changes the trust light, so it cannot add a false alarm to the validated
  false-alarm numbers.
* It is exercised on synthetic transients in the tests. The simulated plant does not model water hammer (a closed valve there
  is a cut in demand), so the detector has NOT been validated against hydraulic transients or a real system.
* It needs a pressure series sampled at least every 5 seconds, and the series has to be one an attacker cannot forge.
  A forged SCADA screen can hide a transient, so the useful source is an independent logger or the operator's own gauge.
"""
from __future__ import annotations

from typing import Optional

MIN_SAMPLES = 6
WINDOW_S = 120.0
MAX_SAMPLE_GAP_S = 6.0
JUMP_PSI = 8.0              # a fast change of at least this many psi ...
JUMP_FRACTION = 0.15        # ... and of at least this share of the typical pressure
JUMP_WITHIN_S = 15.0        # ... inside this many seconds


def detect_transient(series: list[tuple[float, float]], now: float) -> Optional[dict]:
    """series: (time, psi), oldest first. Returns a description of the largest fast excursion in the last two minutes, or None."""
    pts = [(t, v) for t, v in series if 0 <= now - t <= WINDOW_S]
    if len(pts) < MIN_SAMPLES:
        return None
    if max(b[0] - a[0] for a, b in zip(pts, pts[1:])) > MAX_SAMPLE_GAP_S * 3:
        return None                                    # sampled too slowly to see a transient
    base = sorted(v for _, v in pts)[len(pts) // 2]
    need = max(JUMP_PSI, JUMP_FRACTION * abs(base))
    best = None
    for i, (t0, v0) in enumerate(pts):
        for t1, v1 in pts[i + 1:]:
            if t1 - t0 > JUMP_WITHIN_S:
                break
            d = v1 - v0
            if abs(d) >= need and (best is None or abs(d) > abs(best["change_psi"])):
                best = {"t": t1, "change_psi": round(d, 1), "within_s": round(t1 - t0, 1), "typical_psi": round(base, 1)}
    if best is None:
        return None
    best["text"] = (f"Pressure changed by {best['change_psi']:+.1f} psi within {best['within_s']:.0f} s (typical {best['typical_psi']:.0f} psi). "
                    "A change this fast can follow a valve closing or a pump tripping. It is not proof of either.")
    return best
