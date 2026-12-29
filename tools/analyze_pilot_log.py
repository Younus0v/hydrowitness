"""Analyze continuous real-pump field pilot logs and generate an honest public report.

Reads either:
  1. HydroWitness server EvidenceLog JSONL (`node_state` / `digest` / `pump_health_advisory` / `trust_state`), OR
  2. Witness Node CSV logs (`t,state,confidence,acc_state,mic_state,rms_g,flow_gpm,mains_ok,i2c_errs,mic_errs`).

Computes honest, unedited metrics for 7-to-30+ day real-pump pilots (building boosters,
farm irrigation pumps, or municipal stations):
  - Monitored span (hours/days), verified runtime hours, total starts, peak starts/hour
  - Short-cycling events (>= threshold starts/hr) and dead-head / zero-delivery energy waste (kWh, USD/yr)
  - Running vibration drift % (first 10% vs final 10% baseline)
  - Honest unflattering metrics: UNKNOWN rate, offline dropouts, sensor/bus errors, and unexpected alerts

Usage:
    python tools/analyze_pilot_log.py --log measurements/pilot/evidence.jsonl --pump P1 --rated-kw 11.2 --tariff 0.13 --out results/field_pilot
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from pathlib import Path
from typing import Any, Optional

from hydrowitness.engine.maintenance import (
    DEFAULT_MAX_STARTS_PER_HOUR,
    DEFAULT_PUMP_RATED_KW,
    PumpEnergyAndCycleMonitor,
)


def _parse_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_bool(val: Any) -> Optional[bool]:
    if isinstance(val, bool):
        return val
    if val is None or val == "":
        return None
    s = str(val).strip().lower()
    if s in ("1", "true", "yes", "ok"):
        return True
    if s in ("0", "false", "no"):
        return False
    return None


def load_pilot_rows(path: Path, pump_id: str = "P1", node_id: Optional[str] = None) -> list[dict[str, Any]]:
    """Load normalized chronological observations from a JSONL evidence log or CSV file."""
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    rows: list[dict[str, Any]] = []
    if path.suffix.lower() in (".jsonl", ".ndjson"):
        last_flow: Optional[float] = None
        for line in text:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            rtype = rec.get("type")
            ts = _parse_float(rec.get("ts"))
            content = rec.get("content") or {}
            if ts is None:
                continue
            if rtype == "digest":
                flows = content.get("pump_flow_gpm") or {}
                if pump_id in flows:
                    last_flow = _parse_float(flows[pump_id])
            elif rtype in ("node_state", "node_backfill_event"):
                src = str(rec.get("source", ""))
                if node_id and src != f"node:{node_id}":
                    continue
                rows.append({
                    "t": ts,
                    "state": str(content.get("state") or "UNKNOWN").upper(),
                    "confidence": _parse_float(content.get("confidence")) or 0.0,
                    "acc_state": str(content.get("acc") or "UNKNOWN").upper(),
                    "mic_state": str(content.get("mic") or "UNKNOWN").upper(),
                    "rms_g": _parse_float(content.get("rms_g")),
                    "flow_gpm": last_flow,
                    "mains_ok": _parse_bool(content.get("mains_ok")),
                    "i2c_errs": int(_parse_float(content.get("i2c_errs")) or 0),
                    "mic_errs": int(_parse_float(content.get("mic_errs")) or 0),
                    "trust_event": None,
                })
            elif rtype == "trust_state":
                rows.append({
                    "t": ts,
                    "state": None,
                    "trust_event": f"{content.get('from')}->{content.get('to')}",
                })
    else:
        reader = csv.DictReader(text)
        for r in reader:
            ts = _parse_float(r.get("t") or r.get("ts") or r.get("timestamp"))
            if ts is None:
                continue
            rows.append({
                "t": ts,
                "state": str(r.get("state") or "UNKNOWN").upper(),
                "confidence": _parse_float(r.get("confidence")) or 0.0,
                "acc_state": str(r.get("acc_state") or r.get("acc") or "UNKNOWN").upper(),
                "mic_state": str(r.get("mic_state") or r.get("mic") or "UNKNOWN").upper(),
                "rms_g": _parse_float(r.get("rms_g")),
                "flow_gpm": _parse_float(r.get("flow_gpm")),
                "mains_ok": _parse_bool(r.get("mains_ok")),
                "i2c_errs": int(_parse_float(r.get("i2c_errs")) or 0),
                "mic_errs": int(_parse_float(r.get("mic_errs")) or 0),
                "trust_event": r.get("trust_event") or None,
            })
    rows.sort(key=lambda x: x["t"])
    return rows


def analyze_pilot(
    rows: list[dict[str, Any]],
    *,
    pump_id: str = "P1",
    facility_name: str = "Unnamed pilot site",
    pump_description: str = "Booster pump",
    rated_kw: float = DEFAULT_PUMP_RATED_KW,
    tariff_usd_per_kwh: float = 0.13,
    min_delivery_gpm: float = 5.0,
    max_starts_per_hour: int = DEFAULT_MAX_STARTS_PER_HOUR,
    dropout_gap_s: float = 300.0,
    operator_quote: str = "",
    operator_attribution: str = "",
) -> dict[str, Any]:
    """Compute honest field-pilot metrics, real catches, energy waste, and unflattering quality stats."""
    obs = [r for r in rows if r.get("state") is not None]
    trust_events = [r for r in rows if r.get("trust_event")]
    if not obs:
        raise ValueError("No sensor observations found in pilot log")

    t_start = obs[0]["t"]
    t_end = obs[-1]["t"]
    span_s = max(0.0, t_end - t_start)
    span_h = span_s / 3600.0
    span_days = span_h / 24.0

    mon = PumpEnergyAndCycleMonitor(
        rated_kw=rated_kw,
        tariff_usd_per_kwh=tariff_usd_per_kwh,
        max_starts_per_hour=max_starts_per_hour,
        wasted_advisory_s=300.0,
    )

    state_counts = {"RUNNING": 0, "STOPPED": 0, "UNKNOWN": 0, "OTHER": 0}
    total_starts = 0
    peak_starts_hr = 0
    short_cycle_events: list[dict[str, Any]] = []
    energy_waste_events: list[dict[str, Any]] = []
    power_loss_events = 0
    dropouts = 0
    longest_dropout_s = 0.0
    running_rms: list[float] = []
    max_i2c_errs = 0
    max_mic_errs = 0
    prev_t: Optional[float] = None
    prev_running: Optional[bool] = None
    prev_mains: Optional[bool] = None

    for r in obs:
        t = r["t"]
        st = r["state"]
        if st in state_counts:
            state_counts[st] += 1
        else:
            state_counts["OTHER"] += 1

        if prev_t is not None and (t - prev_t) > dropout_gap_s:
            dropouts += 1
            longest_dropout_s = max(longest_dropout_s, t - prev_t)
        prev_t = t

        max_i2c_errs = max(max_i2c_errs, int(r.get("i2c_errs") or 0))
        max_mic_errs = max(max_mic_errs, int(r.get("mic_errs") or 0))
        if r.get("mains_ok") is False and prev_mains is not False:
            power_loss_events += 1
        if r.get("mains_ok") is not None:
            prev_mains = r["mains_ok"]

        if st in ("RUNNING", "STOPPED"):
            running = st == "RUNNING"
            if prev_running is False and running:
                total_starts += 1
            prev_running = running
            if running and r.get("rms_g") is not None and r["rms_g"] > 0:
                running_rms.append(float(r["rms_g"]))
            flow = r.get("flow_gpm")
            delivering = True if (not running or flow is None) else (float(flow) >= min_delivery_gpm)
            advs = mon.observe(pump_id, running=running, t=t, delivering_water=delivering)
            cur_sum = mon.summary(t).get(pump_id, {})
            peak_starts_hr = max(peak_starts_hr, int(cur_sum.get("starts_last_hour", 0)))
            for a in advs:
                if a.kind == "short_cycling" and (not short_cycle_events or t - short_cycle_events[-1]["t"] >= 1800.0):
                    short_cycle_events.append({"t": t, "summary": a.summary})
                elif a.kind == "energy_waste" and (not energy_waste_events or t - energy_waste_events[-1]["t"] >= 1800.0):
                    energy_waste_events.append({"t": t, "summary": a.summary})

    summary = mon.summary(t_end).get(pump_id, {
        "runtime_min": 0.0, "starts_last_hour": 0, "estimated_kwh": 0.0,
        "wasted_kwh": 0.0, "wasted_usd": 0.0, "status": "normal",
    })
    drift_pct: Optional[float] = None
    if len(running_rms) >= 10:
        n_edge = max(3, len(running_rms) // 10)
        base_med = statistics.median(running_rms[:n_edge])
        end_med = statistics.median(running_rms[-n_edge:])
        if base_med > 0:
            drift_pct = round(((end_med - base_med) / base_med) * 100.0, 2)

    annualized_wasted_usd = round((summary["wasted_usd"] / span_days) * 365.0, 2) if span_days > 0 else 0.0
    unknown_pct = round(100.0 * state_counts["UNKNOWN"] / len(obs), 2)

    return {
        "facility_name": facility_name,
        "pump_id": pump_id,
        "pump_description": pump_description,
        "observations": len(obs),
        "monitored_hours": round(span_h, 2),
        "monitored_days": round(span_days, 2),
        "state_counts": state_counts,
        "unknown_rate_pct": unknown_pct,
        "runtime_hours": round(summary["runtime_min"] / 60.0, 2),
        "total_motor_starts": total_starts,
        "peak_starts_per_hour": peak_starts_hr,
        "estimated_total_kwh": summary["estimated_kwh"],
        "wasted_kwh": summary["wasted_kwh"],
        "wasted_usd": summary["wasted_usd"],
        "annualized_wasted_usd": annualized_wasted_usd,
        "rated_kw": rated_kw,
        "tariff_usd_per_kwh": tariff_usd_per_kwh,
        "vibration_drift_pct": drift_pct,
        "short_cycle_events": short_cycle_events,
        "energy_waste_events": energy_waste_events,
        "power_loss_events": power_loss_events,
        "trust_transitions": [r["trust_event"] for r in trust_events],
        "communication_dropouts": dropouts,
        "longest_dropout_min": round(longest_dropout_s / 60.0, 1),
        "max_i2c_errors": max_i2c_errs,
        "max_mic_errors": max_mic_errs,
        "operator_quote": operator_quote,
        "operator_attribution": operator_attribution,
    }


def render_markdown(res: dict[str, Any]) -> str:
    drift_txt = "n/a (fewer than 10 running RMS samples)" if res["vibration_drift_pct"] is None else f"{res['vibration_drift_pct']:+.2f}%"
    lines = [
        f"# Real Pump Field Pilot Report: {res['facility_name']} ({res['pump_id']})",
        "",
        f"- **Pump:** {res['pump_description']} (assumed {res['rated_kw']:.1f} kW, ${res['tariff_usd_per_kwh']:.2f}/kWh)",
        f"- **Continuous monitored span:** **{res['monitored_days']:.2f} days** ({res['monitored_hours']:.2f} hours, {res['observations']:,} observations)",
        f"- **Verified motor runtime:** **{res['runtime_hours']:.2f} hours** ({res['estimated_total_kwh']:.2f} kWh est.)",
        f"- **Motor cycling:** {res['total_motor_starts']} starts total (peak **{res['peak_starts_per_hour']} starts/hr**)",
        f"- **Estimated dead-head / low-delivery energy waste (rated kW x observed runtime):** **{res['wasted_kwh']:.2f} kWh** (${res['wasted_usd']:.2f} estimated over log; **${res['annualized_wasted_usd']:.2f}/yr** annualized)",
        f"- **Running vibration drift (start vs end):** {drift_txt}",
        "",
        "## Real Events Captured",
        f"- Short-cycling alerts: **{len(res['short_cycle_events'])}**",
        f"- Energy-waste alerts: **{len(res['energy_waste_events'])}**",
        f"- Mains power-loss events: **{res['power_loss_events']}**",
        f"- Trust state transitions: {len(res['trust_transitions'])}",
        "",
        "## Honest Data Quality & Unflattering Metrics",
        f"- UNKNOWN / vetoed windows: **{res['state_counts']['UNKNOWN']}** ({res['unknown_rate_pct']:.2f}% of observations)",
        f"- Communication dropouts (>5 min gap): **{res['communication_dropouts']}** (longest gap {res['longest_dropout_min']:.1f} min)",
        f"- Sensor bus errors: I2C = **{res['max_i2c_errors']}**, Mic = **{res['max_mic_errors']}**",
    ]
    if res["operator_quote"]:
        lines += [
            "",
            "## Named Operator Feedback",
            f"> \"{res['operator_quote']}\"",
            f"> Attribution: {res['operator_attribution'] or 'Facility Operator'}",
        ]
    return "\n".join(lines) + "\n"


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze real-pump pilot logs into honest JSON + Markdown reports.")
    ap.add_argument("--log", type=Path, required=True, help="Path to CSV or JSONL evidence log")
    ap.add_argument("--pump", default="P1", help="Pump ID (default P1)")
    ap.add_argument("--node", default=None, help="Optional Witness Node ID filter for JSONL logs")
    ap.add_argument("--facility", default="Unnamed pilot site", help="Facility or utility name")
    ap.add_argument("--desc", default="Centrifugal booster pump", help="Pump description")
    ap.add_argument("--rated-kw", type=float, default=DEFAULT_PUMP_RATED_KW, help="Rated motor kW (default 11.2 = 15 HP)")
    ap.add_argument("--tariff", type=float, default=0.13, help="Electricity tariff USD/kWh (default 0.13 EIA avg)")
    ap.add_argument("--min-gpm", type=float, default=5.0, help="Minimum flow GPM considered normal delivery")
    ap.add_argument("--quote", default="", help="Optional verbatim operator quote")
    ap.add_argument("--attribution", default="", help="Optional named operator attribution")
    ap.add_argument("--out", type=Path, default=None, help="Output path stem (writes .json and .md)")
    args = ap.parse_args(argv)

    rows = load_pilot_rows(args.log, pump_id=args.pump, node_id=args.node)
    res = analyze_pilot(
        rows,
        pump_id=args.pump,
        facility_name=args.facility,
        pump_description=args.desc,
        rated_kw=args.rated_kw,
        tariff_usd_per_kwh=args.tariff,
        min_delivery_gpm=args.min_gpm,
        operator_quote=args.quote,
        operator_attribution=args.attribution,
    )
    md = render_markdown(res)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.with_suffix(".json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        args.out.with_suffix(".md").write_text(md, encoding="utf-8")
        print(f"Wrote {args.out.with_suffix('.json')} and {args.out.with_suffix('.md')}")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
