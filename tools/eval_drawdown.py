"""Evaluate HydroWitness's real Time-to-Trouble clock against physical storage tank drawdown logs.

Usage:
    python tools/eval_drawdown.py --self-check
    python tools/eval_drawdown.py --meta rig.json --runs run1.csv run2.csv --out results/drawdown_validation

Reads raw measured CSVs (`time_s,level_ft,pressure_psi` or metric `time_s,level_cm,head_cm`), runs the
production `hydrowitness.engine.time_to_trouble.compute_clock` engine at every pre-threshold checkpoint,
and compares worst-case and expected-case predictions directly against observed time-to-threshold.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hydrowitness import stats
from hydrowitness.engine.time_to_trouble import LevelReading, compute_clock, observed_demand_gpm
from hydrowitness.schemas import PSI_TO_FT, SiteProfile

CM_PER_FT = 30.48
L_PER_GAL = 3.785411784


def _load_run_csv(path: Path) -> list[dict[str, float]]:
    rows: list[dict[str, float]] = []
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        for raw in reader:
            t_s = float(raw["time_s"])
            if "level_ft" in raw and raw["level_ft"] != "":
                lvl_ft = float(raw["level_ft"])
            else:
                lvl_ft = float(raw["level_cm"]) / CM_PER_FT
            if "pressure_psi" in raw and raw["pressure_psi"] != "":
                psi = float(raw["pressure_psi"])
            else:
                psi = (float(raw["head_cm"]) / CM_PER_FT) / PSI_TO_FT
            rows.append({"time_s": t_s, "level_ft": lvl_ft, "pressure_psi": psi})
    rows.sort(key=lambda r: r["time_s"])
    return rows


def _crossing_time_s(rows: list[dict[str, float]], min_psi: float) -> float | None:
    """Linearly interpolate first time pressure_psi <= min_psi."""
    for i, r in enumerate(rows):
        if r["pressure_psi"] <= min_psi:
            if i == 0:
                return r["time_s"]
            prev = rows[i - 1]
            dp = prev["pressure_psi"] - r["pressure_psi"]
            if dp <= 1e-12:
                return r["time_s"]
            frac = (prev["pressure_psi"] - min_psi) / dp
            return prev["time_s"] + frac * (r["time_s"] - prev["time_s"])
    return None


def evaluate_run(profile: SiteProfile, rows: list[dict[str, float]], name: str) -> dict:
    cross_s = _crossing_time_s(rows, profile.min_pressure_psi)
    checkpoints = []
    samples: list[tuple[float, float]] = []
    worst_held = 0
    worst_late = 0
    max_late_min = 0.0
    exp_abs_pct_errs: list[float] = []

    for r in rows:
        t_s = r["time_s"]
        lvl = r["level_ft"]
        samples.append((t_s, lvl))
        if cross_s is None or t_s >= cross_s:
            continue
        true_min = (cross_s - t_s) / 60.0
        obs_gpm = observed_demand_gpm(profile, samples, t_s, credited_gpm=0.0)
        res = compute_clock(
            profile,
            now=t_s,
            level=LevelReading(value_ft=lvl, t=t_s, source="operator"),
            credits=[],
            observed_demand=obs_gpm,
        )
        w_min = res.worst_min
        e_min = res.expected_min
        held = (w_min is not None) and (w_min <= true_min + 1e-6)
        if w_min is not None:
            if held:
                worst_held += 1
            else:
                worst_late += 1
                max_late_min = max(max_late_min, w_min - true_min)
        if e_min is not None and true_min > 0.25:
            exp_abs_pct_errs.append(abs(e_min - true_min) / true_min * 100.0)
        checkpoints.append({
            "time_s": round(t_s, 2),
            "level_ft": round(lvl, 4),
            "pressure_psi": round(r["pressure_psi"], 4),
            "true_min": round(true_min, 3),
            "worst_min": None if w_min is None else round(w_min, 3),
            "expected_min": None if e_min is None else round(e_min, 3),
            "observed_demand_gpm": None if obs_gpm is None else round(obs_gpm, 4),
            "worst_bound_held": held,
        })

    exp_abs_pct_errs.sort()
    mape = exp_abs_pct_errs[len(exp_abs_pct_errs) // 2] if exp_abs_pct_errs else None
    return {
        "name": name,
        "crossing_time_s": None if cross_s is None else round(cross_s, 2),
        "checkpoints_scored": worst_held + worst_late,
        "worst_bound_held": worst_held,
        "worst_late": worst_late,
        "max_late_min": round(max_late_min, 3),
        "expected_median_ape_pct": None if mape is None else round(mape, 2),
        "checkpoints": checkpoints,
    }


def _ft(meta: dict, ft_key: str, cm_key: str, default: float | None = None) -> float:
    if ft_key in meta and meta[ft_key] is not None:
        return float(meta[ft_key])
    if cm_key in meta and meta[cm_key] is not None:
        return float(meta[cm_key]) / CM_PER_FT
    if default is not None:
        return float(default)
    raise ValueError(f"rig metadata requires {ft_key!r} or {cm_key!r}")


def _gpm(meta: dict, gpm_key: str, lpm_key: str) -> float:
    if gpm_key in meta and meta[gpm_key] is not None:
        return float(meta[gpm_key])
    if lpm_key in meta and meta[lpm_key] is not None:
        return float(meta[lpm_key]) / L_PER_GAL
    raise ValueError(f"rig metadata requires {gpm_key!r} or {lpm_key!r}")


def _profile_from_meta(meta: dict) -> SiteProfile:
    diam_ft = _ft(meta, "tank_diameter_ft", "tank_diameter_cm")
    area_sqft = math.pi * (diam_ft / 2.0) ** 2
    typ = _gpm(meta, "typical_demand_gpm", "typical_demand_lpm")
    peak = _gpm(meta, "peak_demand_gpm", "peak_demand_lpm")
    if "min_pressure_psi" in meta and meta["min_pressure_psi"] is not None:
        min_psi = float(meta["min_pressure_psi"])
    elif "min_head_cm" in meta and meta["min_head_cm"] is not None:
        min_psi = (float(meta["min_head_cm"]) / CM_PER_FT) / PSI_TO_FT
    else:
        raise ValueError("rig metadata requires 'min_pressure_psi' or 'min_head_cm'")
    return SiteProfile(
        site_name=str(meta.get("site_name") or meta.get("name") or "Physical Drawdown Bench Rig"),
        mode="storage",
        tank_diameter_ft=diam_ft,
        tank_area_sqft=area_sqft,
        tank_height_ft=_ft(meta, "tank_height_ft", "tank_height_cm"),
        tank_floor_elev_ft=_ft(meta, "tank_floor_elev_ft", "tank_floor_elev_cm", default=0.0),
        critical_point_elev_ft=_ft(meta, "critical_point_elev_ft", "critical_point_elev_cm", default=0.0),
        min_pressure_psi=min_psi,
        headloss_margin_ft=_ft(meta, "headloss_margin_ft", "headloss_margin_cm", default=0.05),
        peak_demand_gpm=peak,
        typical_demand_gpm_by_hour=[typ] * 24,
        setup_uncertainty_ft=_ft(meta, "setup_uncertainty_ft", "setup_uncertainty_cm", default=0.0),
    )


def _self_check() -> int:
    """Verify harness math against an exact synthetic gravity-tank drawdown (does NOT write results/)."""
    meta = {
        "tank_diameter_ft": 2.0,
        "tank_height_ft": 3.0,
        "tank_floor_elev_ft": 3.0,
        "critical_point_elev_ft": 0.0,
        "min_pressure_psi": 1.5,
        "headloss_margin_ft": 0.10,
        "peak_demand_gpm": 2.5,
        "typical_demand_gpm": 2.0,
        "setup_uncertainty_ft": 0.0,
    }
    prof = _profile_from_meta(meta)
    gpf = prof.tank_area_sqft * 7.48051948
    # Synthetic steady 2.0 gpm draw from 2.8 ft down past 0.46 ft every 30 s
    rows = []
    lvl = 2.8
    for step in range(90):
        t_s = step * 30.0
        # Piezometer head = tank_floor + lvl - headloss (scaled to 2.0/2.5)
        hl = 0.10 * (2.0 / 2.5) ** 1.852
        psi = (prof.tank_floor_elev_ft + lvl - hl) / PSI_TO_FT
        rows.append({"time_s": t_s, "level_ft": lvl, "pressure_psi": psi})
        lvl = max(0.0, lvl - (2.0 * 0.5) / gpf)
    res = evaluate_run(prof, rows, "synthetic_self_check")
    assert res["checkpoints_scored"] >= 10, res
    assert res["worst_late"] == 0, res
    print(f"drawdown self-check OK: {res['worst_bound_held']}/{res['checkpoints_scored']} bounds held, "
          f"expected median APE={res['expected_median_ape_pct']}%")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Evaluate HydroWitness Time-to-Trouble clock on real tank drawdown CSVs.")
    ap.add_argument("--self-check", action="store_true", help="Run synthetic verification without writing results/")
    ap.add_argument("--meta", type=Path, help="Path to rig geometry JSON")
    ap.add_argument("--runs", type=Path, nargs="*", default=[], help="Measured CSV drawdown files")
    ap.add_argument("--out", type=Path, help="Output base path (writes <out>.json and <out>.md)")
    args = ap.parse_args(argv)
    if args.self_check:
        return _self_check()
    if not args.meta or not args.runs:
        ap.error("Provide --meta and at least one --runs CSV (or use --self-check).")
    meta = json.loads(args.meta.read_text(encoding="utf-8"))
    prof = _profile_from_meta(meta)
    runs_out = [evaluate_run(prof, _load_run_csv(p), p.stem) for p in args.runs]
    total_cp = sum(r["checkpoints_scored"] for r in runs_out)
    total_held = sum(r["worst_bound_held"] for r in runs_out)
    total_late = sum(r["worst_late"] for r in runs_out)
    ci_lo, ci_hi = stats.clopper_pearson(total_held, total_cp) if total_cp else (0.0, 1.0)
    summary = {
        "schema": 1,
        "rig_meta": meta,
        "rig_name": prof.site_name,
        "tank_diameter_ft": round(prof.tank_diameter_ft or 0.0, 4),
        "min_pressure_psi": round(prof.min_pressure_psi, 4),
        "total_checkpoints": total_cp,
        "total_worst_bound_held": total_held,
        "total_worst_late": total_late,
        "worst_bound_held_ci95": [round(ci_lo, 4), round(ci_hi, 4)],
        "runs": runs_out,
    }
    if args.out:
        jpath = args.out.with_suffix(".json")
        mpath = args.out.with_suffix(".md")
        jpath.parent.mkdir(parents=True, exist_ok=True)
        jpath.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        lines = [
            "# Empirical Storage Tank Drawdown Validation",
            "",
            f"- **Rig:** {prof.site_name} (diameter {prof.tank_diameter_ft:.3f} ft / {prof.tank_diameter_ft * CM_PER_FT:.1f} cm, threshold {prof.min_pressure_psi:.3f} psi)",
            f"- **Worst-case bound held:** **{total_held} / {total_cp}** checkpoints (95% Clopper-Pearson CI: {ci_lo:.1%}–{ci_hi:.1%})",
            "",
            "| Run | Crossing (s) | Checkpoints | Worst-Case Bound Held | Max Late (min) | Expected Median APE |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for r in runs_out:
            ape = "n/a" if r["expected_median_ape_pct"] is None else f"{r['expected_median_ape_pct']}%"
            lines.append(
                f"| {r['name']} | {r['crossing_time_s']} | {r['checkpoints_scored']} | "
                f"{r['worst_bound_held']}/{r['checkpoints_scored']} | {r['max_late_min']} | {ape} |"
            )
        mpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"Wrote {jpath} and {mpath}")
    else:
        print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
