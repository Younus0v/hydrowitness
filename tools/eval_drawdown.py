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

from hydrowitness.engine.time_to_trouble import LevelReading, compute_clock, observed_demand_gpm
from hydrowitness.schemas import PSI_TO_FT, SiteProfile

CM_PER_FT = 30.48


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


def _profile_from_meta(meta: dict) -> SiteProfile:
    diam_ft = float(meta["tank_diameter_ft"])
    area_sqft = math.pi * (diam_ft / 2.0) ** 2
    typ = float(meta["typical_demand_gpm"])
    return SiteProfile(
        site_id=meta.get("site_id", "bench_drawdown_rig"),
        name=meta.get("name", "Physical Drawdown Bench Rig"),
        mode="storage",
        tank_area_sqft=area_sqft,
        tank_height_ft=float(meta["tank_height_ft"]),
        tank_floor_elev_ft=float(meta["tank_floor_elev_ft"]),
        critical_point_elev_ft=float(meta["critical_point_elev_ft"]),
        min_pressure_psi=float(meta["min_pressure_psi"]),
        headloss_margin_ft=float(meta.get("headloss_margin_ft", 0.05)),
        peak_demand_gpm=float(meta["peak_demand_gpm"]),
        typical_demand_gpm_by_hour=[typ] * 24,
        setup_uncertainty_ft=float(meta.get("setup_uncertainty_ft", 0.0)),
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
    summary = {
        "schema": 1,
        "rig_meta": meta,
        "total_checkpoints": sum(r["checkpoints_scored"] for r in runs_out),
        "total_worst_bound_held": sum(r["worst_bound_held"] for r in runs_out),
        "total_worst_late": sum(r["worst_late"] for r in runs_out),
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
            f"- **Rig:** {prof.name} (diameter {meta['tank_diameter_ft']} ft, threshold {prof.min_pressure_psi} psi)",
            f"- **Worst-case bound held:** **{summary['total_worst_bound_held']} / {summary['total_checkpoints']}** checkpoints",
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
