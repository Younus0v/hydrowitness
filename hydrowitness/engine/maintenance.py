"""Preventive maintenance and hydraulic-delivery diagnostics (strictly non-cyber advisories).

Two practitioner-requested safeguards kept explicitly separate from the cyber Trust Engine:

1. ``VibrationDriftMonitor`` — learns each pump's running RMS vibration baseline over a
   configurable runtime window (default 1 week) and raises a non-urgent preventive-maintenance
   ticket when sustained running vibration exceeds a user-adjustable percentage band
   (default 8%, configurable 5%-25%). Operators can reset the baseline after pump rebuilds
   or piping work. Never modifies Green/Amber/Red cyber trust state.

2. ``check_hydraulic_delivery`` — flags a non-cyber mechanical/hydraulic disconnect advisory
   (closed discharge valve, sheared coupling, stuck check valve, air-bound pump) when a
   Witness Node confirms a motor is mechanically spinning while an independent flow switch
   or discharge-pressure delta reports zero water delivery.
"""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field
from typing import Literal, Optional

MIN_DRIFT_BAND_PCT = 5.0
MAX_DRIFT_BAND_PCT = 25.0
DEFAULT_DRIFT_BAND_PCT = 8.0
DEFAULT_BASELINE_RUNTIME_S = 7.0 * 86400.0  # 1 week of running observations
DEFAULT_MAX_STARTS_PER_HOUR = 6
DEFAULT_PUMP_RATED_KW = 11.2               # typical 15 HP small-utility booster motor
DEFAULT_TARIFF_USD_PER_KWH = 0.14
DEFAULT_WASTED_ADVISORY_S = 300.0          # 5 min of dead-head / zero-delivery spin


@dataclass
class MaintenanceAdvisory:
    """Strictly non-urgent preventive-maintenance ticket; never alters cyber trust state."""

    pump_id: str
    kind: Literal["vibration_drift", "hydraulic_delivery_mismatch", "short_cycling", "energy_waste"]
    severity: Literal["maintenance_advisory", "hydraulic_check"]
    affects_cyber_trust: Literal[False] = False
    drift_pct: Optional[float] = None
    baseline_rms_g: Optional[float] = None
    current_rms_g: Optional[float] = None
    threshold_pct: Optional[float] = None
    summary: str = ""
    recommended_action: str = ""
    t: float = 0.0

    def as_dict(self) -> dict:
        return {
            "pump_id": self.pump_id,
            "kind": self.kind,
            "severity": self.severity,
            "affects_cyber_trust": False,
            "drift_pct": self.drift_pct,
            "baseline_rms_g": self.baseline_rms_g,
            "current_rms_g": self.current_rms_g,
            "threshold_pct": self.threshold_pct,
            "summary": self.summary,
            "recommended_action": self.recommended_action,
            "t": self.t,
        }


@dataclass
class _PumpBaselineState:
    threshold_pct: float
    samples: list[float] = field(default_factory=list)
    first_t: Optional[float] = None
    last_t: Optional[float] = None
    accumulated_runtime_s: float = 0.0
    baseline_rms_g: Optional[float] = None
    consecutive_above: int = 0
    reset_reason: str = ""


class VibrationDriftMonitor:
    """Tracks per-pump running vibration drift for bearing/alignment preventive maintenance.

    Operators can adjust the drift alarm band per pump (5% to 25%, default 8%) to account
    for pump age, piping wear, fluid changes, or seasonal operation, and reset the baseline
    after a motor rebuild or bearing replacement.
    """

    def __init__(
        self,
        *,
        default_threshold_pct: float = DEFAULT_DRIFT_BAND_PCT,
        baseline_runtime_s: float = DEFAULT_BASELINE_RUNTIME_S,
        min_baseline_samples: int = 20,
        consecutive_required: int = 3,
        max_sample_gap_s: float = 600.0,
    ):
        self.default_threshold_pct = self._validate_band(default_threshold_pct)
        if baseline_runtime_s < 0:
            raise ValueError("baseline_runtime_s must be non-negative")
        if min_baseline_samples < 3:
            raise ValueError("min_baseline_samples must be at least 3")
        if consecutive_required < 1:
            raise ValueError("consecutive_required must be at least 1")
        if max_sample_gap_s <= 0:
            raise ValueError("max_sample_gap_s must be positive")
        self.baseline_runtime_s = float(baseline_runtime_s)
        self.min_baseline_samples = int(min_baseline_samples)
        self.consecutive_required = int(consecutive_required)
        self.max_sample_gap_s = float(max_sample_gap_s)
        self._pumps: dict[str, _PumpBaselineState] = {}

    @staticmethod
    def _validate_band(pct: float) -> float:
        val = float(pct)
        if not (MIN_DRIFT_BAND_PCT <= val <= MAX_DRIFT_BAND_PCT):
            raise ValueError(
                f"drift threshold must be between {MIN_DRIFT_BAND_PCT:.0f}% and {MAX_DRIFT_BAND_PCT:.0f}%, got {val}"
            )
        return val

    def _state(self, pump_id: str) -> _PumpBaselineState:
        st = self._pumps.get(pump_id)
        if st is None:
            st = _PumpBaselineState(threshold_pct=self.default_threshold_pct)
            self._pumps[pump_id] = st
        return st

    def set_threshold(self, pump_id: str, threshold_pct: float) -> float:
        """Set a custom vibration-drift band (5%-25%) for *pump_id*."""
        st = self._state(pump_id)
        st.threshold_pct = self._validate_band(threshold_pct)
        return st.threshold_pct

    def get_threshold(self, pump_id: str) -> float:
        return self._state(pump_id).threshold_pct

    def baseline_rms(self, pump_id: str) -> Optional[float]:
        return self._state(pump_id).baseline_rms_g

    def reset_baseline(self, pump_id: str, *, reason: str = "pump rebuild") -> None:
        """Clear learned baseline for *pump_id* after mechanical maintenance or rebuild."""
        st = self._state(pump_id)
        st.samples.clear()
        st.first_t = None
        st.last_t = None
        st.accumulated_runtime_s = 0.0
        st.baseline_rms_g = None
        st.consecutive_above = 0
        st.reset_reason = reason

    def observe(
        self,
        pump_id: str,
        rms_g: float,
        t: float,
        *,
        running: bool = True,
    ) -> Optional[MaintenanceAdvisory]:
        """Record a running RMS vibration reading (in g) and return an advisory if drift persists."""
        if not running or rms_g <= 0.0:
            st = self._pumps.get(pump_id)
            if st is not None:
                st.last_t = None
            return None
        st = self._state(pump_id)

        # Phase 1: accumulate validated running exposure (rejecting long gaps) rather than calendar wall time.
        if st.baseline_rms_g is None:
            if st.first_t is None:
                st.first_t = t
            elif st.last_t is not None and 0.0 < t - st.last_t <= self.max_sample_gap_s:
                st.accumulated_runtime_s += t - st.last_t
            st.last_t = t
            if len(st.samples) < 2000:
                st.samples.append(float(rms_g))
            if len(st.samples) >= self.min_baseline_samples and st.accumulated_runtime_s >= self.baseline_runtime_s:
                st.baseline_rms_g = statistics.median(st.samples)
            return None

        # Phase 2: compare sustained running RMS against locked baseline.
        drift_pct = ((float(rms_g) - st.baseline_rms_g) / st.baseline_rms_g) * 100.0
        if drift_pct >= st.threshold_pct:
            st.consecutive_above += 1
            if st.consecutive_above >= self.consecutive_required:
                return MaintenanceAdvisory(
                    pump_id=pump_id,
                    kind="vibration_drift",
                    severity="maintenance_advisory",
                    affects_cyber_trust=False,
                    drift_pct=round(drift_pct, 2),
                    baseline_rms_g=round(st.baseline_rms_g, 4),
                    current_rms_g=round(float(rms_g), 4),
                    threshold_pct=st.threshold_pct,
                    summary=(
                        f"{pump_id} running vibration drifted +{drift_pct:.1f}% above baseline "
                        f"({rms_g:.3f} g vs {st.baseline_rms_g:.3f} g; user band +{st.threshold_pct:.1f}%)."
                    ),
                    recommended_action=(
                        "Log a preventive maintenance check for bearings, shaft alignment, or cavitation. "
                        "This is a mechanical trend ticket, not a cyber lockout."
                    ),
                    t=t,
                )
        else:
            st.consecutive_above = 0
        return None


def check_hydraulic_delivery(
    pump_id: str,
    *,
    motor_running: bool,
    t: float = 0.0,
    flow_switch_ok: Optional[bool] = None,
    discharge_delta_psi: Optional[float] = None,
    min_expected_delta_psi: float = 5.0,
    tank_falling: bool = False,
) -> Optional[MaintenanceAdvisory]:
    """Cross-check mechanical motor spin against an independent flow switch or discharge head rise.

    Addresses the mechanical-vs-hydraulic boundary (L25): a spinning motor does not guarantee
    water delivery if a coupling shears, a check valve sticks shut, a discharge valve is closed,
    or the pump is air-bound. Returns a non-cyber hydraulic check advisory when independent
    delivery proof disagrees with mechanical spin; never alters cyber trust state alone.
    """
    if not motor_running:
        return None

    reasons: list[str] = []
    if flow_switch_ok is False:
        reasons.append("independent flow switch indicates zero flow")
    if discharge_delta_psi is not None and discharge_delta_psi < min_expected_delta_psi:
        reasons.append(
            f"discharge pressure rise is {discharge_delta_psi:.1f} psi "
            f"(below {min_expected_delta_psi:.1f} psi minimum)"
        )
    if not reasons:
        return None

    tank_note = " while storage tank level is falling" if tank_falling else ""
    return MaintenanceAdvisory(
        pump_id=pump_id,
        kind="hydraulic_delivery_mismatch",
        severity="hydraulic_check",
        affects_cyber_trust=False,
        summary=(
            f"{pump_id} motor is spinning mechanically, but "
            + " and ".join(reasons)
            + tank_note
            + "."
        ),
        recommended_action=(
            "Inspect discharge/check valves, pump prime (air-bound), and shaft coupling. "
            "Do not credit pump inflow in the drawdown clock until water delivery is confirmed."
        ),
        t=t,
    )


@dataclass
class _PumpEnergyState:
    last_running: Optional[bool] = None
    last_t: Optional[float] = None
    total_runtime_s: float = 0.0
    wasted_runtime_s: float = 0.0
    active_wasted_s: float = 0.0
    start_times: list[float] = field(default_factory=list)


class PumpEnergyAndCycleMonitor:
    """Tracks everyday pump runtime, short-cycling motor stress, and dead-head energy waste.

    Strictly non-cyber: gives small utilities everyday operational savings (catching motor
    short-cycling and zero-delivery wasted electricity) without ever altering cyber trust.
    """

    def __init__(
        self,
        *,
        rated_kw: float = DEFAULT_PUMP_RATED_KW,
        tariff_usd_per_kwh: float = DEFAULT_TARIFF_USD_PER_KWH,
        max_starts_per_hour: int = DEFAULT_MAX_STARTS_PER_HOUR,
        wasted_advisory_s: float = DEFAULT_WASTED_ADVISORY_S,
    ):
        self.rated_kw = max(0.1, float(rated_kw))
        self.tariff_usd_per_kwh = max(0.01, float(tariff_usd_per_kwh))
        self.max_starts_per_hour = max(2, int(max_starts_per_hour))
        self.wasted_advisory_s = max(30.0, float(wasted_advisory_s))
        self._pumps: dict[str, _PumpEnergyState] = {}

    def _state(self, pump_id: str) -> _PumpEnergyState:
        st = self._pumps.get(pump_id)
        if st is None:
            st = _PumpEnergyState()
            self._pumps[pump_id] = st
        return st

    def observe(
        self,
        pump_id: str,
        *,
        running: bool,
        t: float,
        delivering_water: bool = True,
    ) -> list[MaintenanceAdvisory]:
        """Record verified physical motor state and return any non-cyber health/energy advisories."""
        st = self._state(pump_id)
        now = float(t)
        if st.last_t is not None and now > st.last_t:
            dt = min(now - st.last_t, 300.0)
            if st.last_running and running:
                st.total_runtime_s += dt
                if not delivering_water:
                    st.wasted_runtime_s += dt
                    st.active_wasted_s += dt
                else:
                    st.active_wasted_s = 0.0
            else:
                st.active_wasted_s = 0.0
        elif not running or delivering_water:
            st.active_wasted_s = 0.0
        if st.last_running is False and running:
            st.start_times.append(now)
        st.start_times = [ts for ts in st.start_times if now - ts <= 3600.0]
        st.last_running = running
        st.last_t = now

        advisories: list[MaintenanceAdvisory] = []
        if len(st.start_times) >= self.max_starts_per_hour:
            advisories.append(
                MaintenanceAdvisory(
                    pump_id=pump_id,
                    kind="short_cycling",
                    severity="maintenance_advisory",
                    affects_cyber_trust=False,
                    summary=(
                        f"{pump_id} started {len(st.start_times)} times in the last hour "
                        f"(limit {self.max_starts_per_hour}/hr), risking motor overheating and peak demand fees."
                    ),
                    recommended_action=(
                        "Check tank level float/pressure switch deadband and pressure tank air charge "
                        "to stop rapid pump short-cycling."
                    ),
                    t=now,
                )
            )
        if st.active_wasted_s >= self.wasted_advisory_s:
            wasted_kwh = (st.active_wasted_s / 3600.0) * self.rated_kw
            wasted_usd = wasted_kwh * self.tariff_usd_per_kwh
            advisories.append(
                MaintenanceAdvisory(
                    pump_id=pump_id,
                    kind="energy_waste",
                    severity="maintenance_advisory",
                    affects_cyber_trust=False,
                    summary=(
                        f"{pump_id} ran {st.active_wasted_s / 60.0:.1f} min without normal water delivery "
                        f"(est. {wasted_kwh:.2f} kWh / ${wasted_usd:.2f} wasted at {self.rated_kw:.1f} kW)."
                    ),
                    recommended_action=(
                        "Check for a partially closed discharge valve, worn impeller, or air lock to cut "
                        "wasted pump electricity and prevent motor damage."
                    ),
                    t=now,
                )
            )
        return advisories

    def summary(self, now: float) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for pid, st in sorted(self._pumps.items()):
            starts = sum(1 for ts in st.start_times if now - ts <= 3600.0)
            est_kwh = (st.total_runtime_s / 3600.0) * self.rated_kw
            wasted_kwh = (st.wasted_runtime_s / 3600.0) * self.rated_kw
            wasted_usd = wasted_kwh * self.tariff_usd_per_kwh
            watch = starts >= self.max_starts_per_hour or st.active_wasted_s >= self.wasted_advisory_s
            out[pid] = {
                "runtime_min": round(st.total_runtime_s / 60.0, 1),
                "starts_last_hour": starts,
                "estimated_kwh": round(est_kwh, 2),
                "wasted_kwh": round(wasted_kwh, 2),
                "wasted_usd": round(wasted_usd, 2),
                "rated_kw": self.rated_kw,
                "tariff_usd_per_kwh": self.tariff_usd_per_kwh,
                "status": "watch" if watch else "normal",
            }
        return out
