"""Technical fleet scalability benchmark and commercial unit-economics stress validation.

  python tools/scalability_validation.py            runs live multi-station benchmark + economic stress tests,
                                                    writing results/scalability_validation.json and .md
  python tools/scalability_validation.py --check    verifies deterministic economic tables match tools/financial_model.py
                                                    and saved fleet benchmark SLOs pass (CI-safe across OS/CPU speeds)

Part A measures REAL multi-station fleet throughput, p50/p95/p99 latency, heap RAM footprint (tracemalloc),
and attack-detection integrity up to 1,000 simultaneous utility stations (2,000 signed Witness Nodes) using
the production HydroWitnessCore engine (HMAC-SHA256 verification, 7 SCADA rules, latching trust, adaptive
Time-to-Trouble hydraulic clock, and SHA-256 hash-chained evidence log).

Parts B-E derive deterministic manufacturing volume curves, LTV:CAC & channel leverage (Direct vs. State RWA),
a 16-cell 2-way downside stress matrix (SaaS attach x unit COGS), and bottom-up 50-state market capture directly
from tools/financial_model.py inputs. Every input is labelled SOURCED, MEASURED, or ASSUMPTION.
"""
from __future__ import annotations

import gc
import json
import os
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hydrowitness.schemas import Pump, ScadaSnapshot, SiteProfile
from hydrowitness.security.nodesig import make_wire
from hydrowitness.service import HydroWitnessCore
from tools.financial_model import V as FM_V, compute as fm_compute

FLEET_TIERS = (10, 50, 120, 240, 500, 1000)
POLL_INTERVAL_S = 5.0
VPS_MONTHLY_COST_USD = 20.0  # Standard 2-vCPU / 4 GB RAM Linux VPS (ASSUMPTION)
VPS_RAM_BUDGET_MB = 3072.0   # Usable app RAM on 4 GB VPS leaving 1 GB for OS


def _make_station(idx: int, t0: float) -> tuple[HydroWitnessCore, dict[str, bytes], str, str]:
    n1 = f"S{idx:04d}_A"
    n2 = f"S{idx:04d}_B"
    sec1 = f"hydro-fleet-secret-{idx:04d}-a-0123456789abcdef".encode("ascii")
    sec2 = f"hydro-fleet-secret-{idx:04d}-b-0123456789abcdef".encode("ascii")
    profile = SiteProfile(
        site_name=f"Rural Water Station {idx:04d}",
        mode="storage",
        tank_diameter_ft=36.0,
        tank_height_ft=30.0,
        tank_floor_elev_ft=120.0,
        critical_point_elev_ft=70.0,
        min_pressure_psi=20.0,
        headloss_margin_ft=5.0,
        setup_uncertainty_ft=2.0,
        peak_demand_gpm=240.0,
        typical_demand_gpm_by_hour=[120.0] * 24,
        pumps=[
            Pump(id="P1", name="Booster 1", rated_gpm=180.0, node_id=n1),
            Pump(id="P2", name="Booster 2", rated_gpm=180.0, node_id=n2),
        ],
    )
    now_box = [t0]
    core = HydroWitnessCore(
        profile,
        {n1: sec1, n2: sec2},
        clock=lambda: now_box[0],
        name=f"site_{idx:04d}",
    )
    core.alerts_enabled = False
    return core, {n1: sec1, n2: sec2}, n1, n2


def benchmark_fleet_tier(n_stations: int) -> dict[str, Any]:
    """Instantiate n_stations real HydroWitnessCore instances (2 nodes each), measure RAM cleanly,
    then stop tracemalloc so Tick 2 measures true uninstrumented production CPU throughput & latency."""
    gc.collect()
    tracemalloc.start()
    snap_before_cur, _ = tracemalloc.get_traced_memory()

    t0 = 1_760_000_000.0
    stations = [_make_station(i, t0) for i in range(n_stations)]

    # Tick 1 (warm-up healthy baseline at t0; static head = (120 + 22 - 70) / 2.31 = 31.17 psi)
    # and Tick 1b (attack nodes begin reporting STOPPED at t0 + 10s so the 8s anti-false-alarm grace window clears)
    t_pre = t0 + 10.0
    attack_count = max(1, n_stations // 20)
    for idx, (core, secs, n1, n2) in enumerate(stations):
        snap = ScadaSnapshot(
            t=t0,
            tank_level_ft=22.0,
            pump_status={"P1": True, "P2": True},
            pump_flow_gpm={"P1": 175.0, "P2": 175.0},
            demand_gpm=120.0,
            pressure_psi=31.2,
        )
        core.ingest_scada(snap)
        w1 = make_wire(secs[n1], n=n1, b=1, s=1, t_ms=int(t0 * 1000), k="hb", st="R", c=960, ca="R", cm="R", p=1, f="de17112a")
        w2 = make_wire(secs[n2], n=n2, b=1, s=1, t_ms=int(t0 * 1000), k="hb", st="R", c=950, ca="R", cm="R", p=1, f="de17112a")
        core.ingest_node(w1, now=t0)
        core.ingest_node(w2, now=t0)
        core.evaluate(now=t0)

        if idx < attack_count:
            w1s = make_wire(secs[n1], n=n1, b=1, s=2, t_ms=int(t_pre * 1000), k="ev", st="S", c=970, ca="S", cm="S", p=1, f="de17112a")
            w2s = make_wire(secs[n2], n=n2, b=1, s=2, t_ms=int(t_pre * 1000), k="ev", st="S", c=965, ca="S", cm="S", p=1, f="de17112a")
            core.ingest_node(w1s, now=t_pre)
            core.ingest_node(w2s, now=t_pre)

    # Capture steady-state heap footprint for N live initialized stations, then disable tracemalloc before timing CPU
    snap_after_cur, snap_peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    delta_bytes = max(1, snap_after_cur - snap_before_cur)
    ram_total_mb = delta_bytes / (1024.0 * 1024.0)
    ram_per_station_kb = (delta_bytes / 1024.0) / n_stations

    # Tick 2 (uninstrumented production-speed full polling tick at t0 + 25s, 15s into 5% injected SCADA forgery)
    t1 = t0 + 25.0
    per_station_ms: list[float] = []
    attack_caught = 0
    false_alarms = 0
    sig_ok = 0

    tick_start = time.perf_counter()
    for idx, (core, secs, n1, n2) in enumerate(stations):
        is_attack = idx < attack_count
        st_start = time.perf_counter()

        # SCADA claims both pumps RUNNING at full flow (mass-consistent +0.013 ft level rise over 25s);
        # on attack sites, both physical Witness Nodes report STOPPED.
        snap = ScadaSnapshot(
            t=t1,
            tank_level_ft=22.013,
            pump_status={"P1": True, "P2": True},
            pump_flow_gpm={"P1": 175.0, "P2": 175.0},
            demand_gpm=120.0,
            pressure_psi=31.2,
        )
        phys_st = "S" if is_attack else "R"
        seq = 3 if is_attack else 2
        w1 = make_wire(secs[n1], n=n1, b=1, s=seq, t_ms=int(t1 * 1000), k="hb", st=phys_st, c=970, ca=phys_st, cm=phys_st, p=1, f="de17112a")
        w2 = make_wire(secs[n2], n=n2, b=1, s=seq, t_ms=int(t1 * 1000), k="hb", st=phys_st, c=965, ca=phys_st, cm=phys_st, p=1, f="de17112a")

        core.ingest_scada(snap)
        r1 = core.ingest_node(w1, now=t1)
        r2 = core.ingest_node(w2, now=t1)
        if r1["accepted"] and r2["accepted"]:
            sig_ok += 2
        res = core.evaluate(now=t1)
        trust_state = res["trust"]["state"]

        per_station_ms.append((time.perf_counter() - st_start) * 1000.0)
        if is_attack:
            if trust_state == "red":
                attack_caught += 1
        else:
            if trust_state != "green":
                false_alarms += 1

    total_tick_ms = (time.perf_counter() - tick_start) * 1000.0

    sorted_ms = sorted(per_station_ms)
    p50 = statistics.median(sorted_ms)
    p95 = sorted_ms[min(len(sorted_ms) - 1, int(len(sorted_ms) * 0.95))]
    p99 = sorted_ms[min(len(sorted_ms) - 1, int(len(sorted_ms) * 0.99))]

    stations_per_sec = n_stations / (total_tick_ms / 1000.0)
    nodes_per_sec = (2 * n_stations) / (total_tick_ms / 1000.0)
    headroom_x = (POLL_INTERVAL_S * 1000.0) / total_tick_ms

    # Compute capacity limit on a single $20/mo 2-vCPU / 4 GB VPS (constrained by min(CPU @ 5s poll, RAM @ 3 GB))
    cpu_max_stations_1core = int(stations_per_sec * POLL_INTERVAL_S)
    ram_max_stations_4gb = int((VPS_RAM_BUDGET_MB * 1024.0) / ram_per_station_kb)
    vps_cost_per_station_mo = VPS_MONTHLY_COST_USD / n_stations

    del stations
    gc.collect()

    return {
        "stations": n_stations,
        "witness_nodes": n_stations * 2,
        "total_tick_ms": round(total_tick_ms, 2),
        "per_station_p50_ms": round(p50, 3),
        "per_station_p95_ms": round(p95, 3),
        "per_station_p99_ms": round(p99, 3),
        "stations_per_sec": round(stations_per_sec, 1),
        "nodes_per_sec": round(nodes_per_sec, 1),
        "headroom_vs_5s_poll_x": round(headroom_x, 2),
        "ram_total_mb": round(ram_total_mb, 2),
        "ram_peak_mb": round(snap_peak / (1024.0 * 1024.0), 2),
        "ram_per_station_kb": round(ram_per_station_kb, 2),
        "hmac_messages_verified": sig_ok,
        "injected_attacks": attack_count,
        "attacks_caught_red": attack_caught,
        "healthy_stations": n_stations - attack_count,
        "false_alarms": false_alarms,
        "vps_cost_per_station_mo_usd": round(vps_cost_per_station_mo, 4),
        "single_core_5s_capacity_stations": cpu_max_stations_1core,
        "ram_4gb_capacity_stations": ram_max_stations_4gb,
    }


def run_fleet_benchmark() -> dict[str, Any]:
    tiers = [benchmark_fleet_tier(n) for n in FLEET_TIERS]
    top = tiers[-1]
    return {
        "label": "MEASURED",
        "method": (
            "Live single-process Python benchmark instantiating N real HydroWitnessCore engines (2 pumps / 2 HMAC-SHA256 "
            "Witness Nodes per station) running full ingest_scada + 2x ingest_node + evaluate() (7 rules, latching trust, "
            "adaptive Time-to-Trouble clock, SHA-256 evidence log) with 5% live dual-pump SCADA forgery injection."
        ),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_count": os.cpu_count(),
            "poll_interval_s": POLL_INTERVAL_S,
            "reference_vps_monthly_usd": VPS_MONTHLY_COST_USD,
        },
        "tiers": tiers,
        "headline_1000_stations": {
            "stations": top["stations"],
            "witness_nodes": top["witness_nodes"],
            "total_tick_ms": top["total_tick_ms"],
            "headroom_vs_5s_poll_x": top["headroom_vs_5s_poll_x"],
            "ram_total_mb": top["ram_total_mb"],
            "ram_per_station_kb": top["ram_per_station_kb"],
            "attacks_caught": f"{top['attacks_caught_red']}/{top['injected_attacks']}",
            "false_alarms": top["false_alarms"],
            "vps_cost_per_station_mo_usd": top["vps_cost_per_station_mo_usd"],
            "pro_saas_compute_margin_pct": round((1.0 - top["vps_cost_per_station_mo_usd"] / (FM_V["hosted_per_site_year"] / 12.0)) * 100.0, 2),
        },
    }


def build_volume_bom_curve() -> dict[str, Any]:
    """Deterministic unit-COGS scaling curve anchored to docs/MANUFACTURING_BOM_QUOTES.md (100u) & financial_model.py."""
    price = FM_V["node_price"]
    fee_rate = FM_V["payment_fee_rate"]
    net_rev_299 = price * (1.0 - fee_rate)
    net_rev_199 = 199.0 * (1.0 - fee_rate)

    # Each row clearly states its basis & evidence label
    rows_spec = [
        {
            "volume_tier": "100 units (Model Conservative)",
            "units": 100,
            "label": "FINANCIAL_MODEL_BASE",
            "parts_usd": FM_V["node_parts"],
            "pcba_enclosure_usd": FM_V["node_assembly_enclosure"],
            "ship_warranty_usd": FM_V["node_ship_support_yr1"],
            "basis": "Exact base inputs in tools/financial_model.py ($20-$36/node buffer above dated 100u catalog roll-up)",
        },
        {
            "volume_tier": "100 units (Dated Catalog Upper)",
            "units": 100,
            "label": "SOURCED_CATALOG",
            "parts_usd": 25.96,
            "pcba_enclosure_usd": 29.00,
            "ship_warranty_usd": 25.00,
            "basis": "Dated Dec 17, 2026 DigiKey/Polycase/Bud/JLCPCB upper roll-up in docs/MANUFACTURING_BOM_QUOTES.md",
        },
        {
            "volume_tier": "500 units (Regional Pilot Scale)",
            "units": 500,
            "label": "ASSUMPTION",
            "parts_usd": 22.50,
            "pcba_enclosure_usd": 23.00,
            "ship_warranty_usd": 21.00,
            "basis": "Cut-tape -> partial reel IC breaks (~13%), SMT setup amortized over 500 boards, bulk Polycase CNC",
        },
        {
            "volume_tier": "1,000 units (Multi-State Scale)",
            "units": 1000,
            "label": "ASSUMPTION",
            "parts_usd": 19.50,
            "pcba_enclosure_usd": 19.50,
            "ship_warranty_usd": 18.00,
            "basis": "Full-reel silicon pricing, automated bed-of-nails calibration jig, bulk enclosure & fulfillment rates",
        },
        {
            "volume_tier": "5,000 units (National Scale)",
            "units": 5000,
            "label": "ASSUMPTION",
            "parts_usd": 16.50,
            "pcba_enclosure_usd": 15.50,
            "ship_warranty_usd": 15.00,
            "basis": "Amortized custom IP65 ABS injection mold ($15k tooling / 5k = $3/u included), tier-2 CM assembly",
        },
    ]

    tiers = []
    for r in rows_spec:
        cogs = round(r["parts_usd"] + r["pcba_enclosure_usd"] + r["ship_warranty_usd"], 2)
        gp_299 = round(net_rev_299 - cogs, 2)
        gm_299 = round((gp_299 / price) * 100.0, 1)
        gp_199 = round(net_rev_199 - cogs, 2)
        gm_199 = round((gp_199 / 199.0) * 100.0, 1)
        tiers.append({
            **r,
            "loaded_cogs_usd": cogs,
            "gross_profit_at_299_usd": gp_299,
            "gross_margin_at_299_pct": gm_299,
            "gross_profit_at_199_rwa_grant_usd": gp_199,
            "gross_margin_at_199_rwa_grant_pct": gm_199,
        })
    return {
        "target_list_price_usd": price,
        "rwa_grant_discount_price_usd": 199.0,
        "payment_fee_rate": fee_rate,
        "tiers": tiers,
    }


def build_unit_economics_and_channels() -> dict[str, Any]:
    """Deterministic LTV, CAC, payback, and Direct vs. State RWA channel leverage anchored to tools/financial_model.py."""
    v = FM_V
    fee = v["payment_fee_rate"]
    node_cogs = v["node_parts"] + v["node_assembly_enclosure"] + v["node_ship_support_yr1"]
    node_gp = v["node_price"] * (1.0 - fee) - node_cogs
    site_hw_gp = node_gp * v["nodes_per_site"]
    saas_net_yr = v["hosted_per_site_year"] * (1.0 - fee) - v["hosting_cost_per_site"]
    support_yr = v["support_per_site_year"]
    attach = v["hosted_attach_rate"]
    base_cac = v["cac_per_site"]

    def ltv_horizon(years: int, attach_rate: float, annual_churn: float) -> float:
        # Year 1: upfront 2-node hardware GP + Yr 1 Pro SaaS net contribution (Year 1 warranty is in node_cogs)
        # Years 2..years: surviving SaaS contribution minus ongoing support
        total = site_hw_gp
        for yr in range(1, years + 1):
            surv = (1.0 - annual_churn) ** (yr - 1)
            total += attach_rate * saas_net_yr * surv
            if yr >= 2:
                total -= support_yr * surv
        return round(total, 2)

    cohorts = {
        "blended_base_3yr_0pct_churn": {
            "label": "FINANCIAL_MODEL_PARITY",
            "horizon_years": 3,
            "attach_rate": attach,
            "annual_churn": 0.0,
            "ltv_usd": ltv_horizon(3, attach, 0.0),
            "cac_usd": base_cac,
            "ltv_to_cac": round(ltv_horizon(3, attach, 0.0) / base_cac, 2),
            "cac_payback_months": 0.0,
        },
        "pro_saas_3yr_0pct_churn": {
            "label": "FINANCIAL_MODEL_PARITY",
            "horizon_years": 3,
            "attach_rate": 1.0,
            "annual_churn": 0.0,
            "ltv_usd": ltv_horizon(3, 1.0, 0.0),
            "cac_usd": base_cac,
            "ltv_to_cac": round(ltv_horizon(3, 1.0, 0.0) / base_cac, 2),
            "cac_payback_months": 0.0,
        },
        "hardware_only_3yr": {
            "label": "FINANCIAL_MODEL_PARITY",
            "horizon_years": 3,
            "attach_rate": 0.0,
            "annual_churn": 0.0,
            "ltv_usd": ltv_horizon(3, 0.0, 0.0),
            "cac_usd": base_cac,
            "ltv_to_cac": round(ltv_horizon(3, 0.0, 0.0) / base_cac, 2),
            "cac_payback_months": 0.0,
        },
        "blended_3yr_10pct_churn_stress": {
            "label": "ASSUMPTION_STRESS",
            "horizon_years": 3,
            "attach_rate": attach,
            "annual_churn": 0.10,
            "ltv_usd": ltv_horizon(3, attach, 0.10),
            "cac_usd": base_cac,
            "ltv_to_cac": round(ltv_horizon(3, attach, 0.10) / base_cac, 2),
            "cac_payback_months": 0.0,
        },
        "blended_5yr_10pct_churn_stress": {
            "label": "ASSUMPTION_STRESS",
            "horizon_years": 5,
            "attach_rate": attach,
            "annual_churn": 0.10,
            "ltv_usd": ltv_horizon(5, attach, 0.10),
            "cac_usd": base_cac,
            "ltv_to_cac": round(ltv_horizon(5, attach, 0.10) / base_cac, 2),
            "cac_payback_months": 0.0,
        },
    }

    # Direct utility outreach vs. State RWA Circuit-Rider Channel comparison (clearly labelled ASSUMPTION)
    ltv_3yr_churn = cohorts["blended_3yr_10pct_churn_stress"]["ltv_usd"]
    channels = [
        {
            "channel": "Direct Cold Outreach (1-to-1 Small Town)",
            "label": "ASSUMPTION",
            "estimated_cac_usd": 320.0,
            "sites_per_partner_event": 1,
            "day1_hw_surplus_usd": round(site_hw_gp - 320.0, 2),
            "cac_payback_months": 0.0,
            "ltv_3yr_10pct_churn_to_cac": round(ltv_3yr_churn / 320.0, 2),
            "scalability_note": "Still Day-1 hardware-profitable (+$60.06 surplus), but slow founder bandwidth.",
        },
        {
            "channel": "Blended Financial Model Target",
            "label": "FINANCIAL_MODEL_BASE",
            "estimated_cac_usd": base_cac,
            "sites_per_partner_event": 5,
            "day1_hw_surplus_usd": round(site_hw_gp - base_cac, 2),
            "cac_payback_months": 0.0,
            "ltv_3yr_10pct_churn_to_cac": round(ltv_3yr_churn / base_cac, 2),
            "scalability_note": "Mix of direct micro-purchase card sales and RWA circuit-rider workshops.",
        },
        {
            "channel": "State RWA Circuit-Rider Channel (1 Partner -> 20 Towns)",
            "label": "ASSUMPTION",
            "estimated_cac_usd": 95.0,
            "sites_per_partner_event": 20,
            "day1_hw_surplus_usd": round(site_hw_gp - 95.0, 2),
            "cac_payback_months": 0.0,
            "ltv_3yr_10pct_churn_to_cac": round(ltv_3yr_churn / 95.0, 2),
            "scalability_note": "1 RWA demo kit + trade-show booth ($1,900) reaches 20+ member towns; cuts CAC 70% vs. direct.",
        },
    ]

    return {
        "site_hardware_gross_profit_usd": round(site_hw_gp, 2),
        "pro_saas_annual_net_contribution_usd": round(saas_net_yr, 2),
        "pro_saas_gross_margin_pre_fee_pct": round((1.0 - v["hosting_cost_per_site"] / v["hosted_per_site_year"]) * 100.0, 1),
        "pro_saas_net_margin_post_fee_pct": round((saas_net_yr / v["hosted_per_site_year"]) * 100.0, 1),
        "cohorts": cohorts,
        "channels": channels,
    }


def build_two_way_stress_matrix() -> dict[str, Any]:
    """Run exact tools.financial_model.compute() over a 4x4 grid (Pro SaaS attach x Loaded COGS) + severe downside stress."""
    attach_grid = [0.20, 0.35, 0.45, 0.60]
    cogs_grid = [75.0, 100.0, 125.0, 150.0]

    cells = []
    op_profitable_y3 = 0
    cum_profitable_y3 = 0

    for attach in attach_grid:
        for cogs in cogs_grid:
            v = dict(FM_V)
            v["hosted_attach_rate"] = attach
            # Scale COGS cleanly via node_parts while keeping assembly/ship fixed
            v["node_parts"] = cogs - v["node_assembly_enclosure"] - v["node_ship_support_yr1"]
            res = fm_compute(v)
            y3 = res["years"][2]
            if y3["net"] > 0:
                op_profitable_y3 += 1
            if y3["cumulative_cash"] >= 0:
                cum_profitable_y3 += 1
            cells.append({
                "attach_rate": attach,
                "loaded_cogs_usd": cogs,
                "hw_gross_margin_pct": round((res["unit"]["gross_margin_per_node"] / v["node_price"]) * 100.0, 1),
                "y3_revenue_usd": y3["revenue"],
                "y3_operating_net_usd": y3["net"],
                "y3_cumulative_cash_usd": y3["cumulative_cash"],
                "breakeven_year": res["breakeven_year"],
            })

    # Severe combined downside stress: 50% slower growth (3 -> 15 -> 60 sites), $120 COGS, 30% attach, $250 CAC
    severe_v = dict(FM_V)
    severe_v["sites_y1"], severe_v["sites_y2"], severe_v["sites_y3"] = 3, 15, 60
    severe_v["node_parts"] = 120.0 - severe_v["node_assembly_enclosure"] - severe_v["node_ship_support_yr1"]
    severe_v["hosted_attach_rate"] = 0.30
    severe_v["cac_per_site"] = 250.0
    severe_res = fm_compute(severe_v)

    return {
        "label": "DERIVED_FROM_FINANCIAL_MODEL",
        "attach_grid": attach_grid,
        "cogs_grid": cogs_grid,
        "cells": cells,
        "summary": {
            "total_cells": len(cells),
            "y3_operating_profitable_cells": op_profitable_y3,
            "y3_cumulative_cash_positive_cells": cum_profitable_y3,
        },
        "severe_combined_downside": {
            "assumptions": "0.5x sites (3 -> 15 -> 60), $120 loaded COGS, 30% Pro SaaS attach, $250 CAC (+67%)",
            "y1_net_usd": severe_res["years"][0]["net"],
            "y2_net_usd": severe_res["years"][1]["net"],
            "y3_revenue_usd": severe_res["years"][2]["revenue"],
            "y3_net_usd": severe_res["years"][2]["net"],
            "y3_cumulative_cash_usd": severe_res["years"][2]["cumulative_cash"],
            "first_site_contribution_usd": severe_res["unit"]["first_site_contribution_after_acquisition"],
        },
    }


def build_market_scale_path() -> dict[str, Any]:
    """Bottom-up U.S. EPA SDWIS market penetration path through Year 3 base + Year 5 illustrative expansion."""
    cws = FM_V["us_community_water_systems"]
    small_cws = int(round(cws * FM_V["us_small_cws_under_3300_share"]))
    kit_plus_pro = FM_V["nodes_per_site"] * FM_V["node_price"] + FM_V["hosted_per_site_year"]  # $1,186 Yr-1

    milestones = [
        {"stage": "Year 1 (Base)", "label": "FINANCIAL_MODEL_BASE", "sites": 5, "rwa_plans": 0, "annual_revenue_usd": 4313.0, "recurring_arr_usd": 1323.0},
        {"stage": "Year 2 (Base)", "label": "FINANCIAL_MODEL_BASE", "sites": 30, "rwa_plans": 1, "annual_revenue_usd": 25388.0, "recurring_arr_usd": 10438.0},
        {"stage": "Year 3 (Base)", "label": "FINANCIAL_MODEL_BASE", "sites": 120, "rwa_plans": 3, "annual_revenue_usd": 93072.0, "recurring_arr_usd": 39252.0},
        {"stage": "Year 3 (High)", "label": "FINANCIAL_MODEL_HIGH", "sites": 240, "rwa_plans": 3, "annual_revenue_usd": 178644.0, "recurring_arr_usd": 71004.0},
        # Illustrative Year-5 multi-state scale (600 sites, 10 State RWAs, 45% Pro SaaS attach, 300 new sites/yr)
        {
            "stage": "Year 5 (Illustrative 10-State Expansion)",
            "label": "ILLUSTRATIVE_SCALE_MODEL",
            "sites": 600,
            "rwa_plans": 10,
            "annual_revenue_usd": round(300 * 2 * FM_V["node_price"] + 600 * 0.45 * FM_V["hosted_per_site_year"] + 10 * FM_V["association_year"], 2),
            "recurring_arr_usd": round(600 * 0.45 * FM_V["hosted_per_site_year"] + 10 * FM_V["association_year"], 2),
        },
    ]
    for m in milestones:
        m["pct_of_us_small_cws"] = round((m["sites"] / small_cws) * 100.0, 3)
        m["pct_of_all_us_cws"] = round((m["sites"] / cws) * 100.0, 3)
        m["recurring_share_pct"] = round((m["recurring_arr_usd"] / m["annual_revenue_usd"]) * 100.0, 1)

    return {
        "us_community_water_systems": cws,
        "us_small_cws_under_3300": small_cws,
        "year1_site_value_with_pro_usd": kit_plus_pro,
        "small_cws_addressable_yr1_ceiling_usd": int(small_cws * kit_plus_pro),
        "milestones": milestones,
    }


def render_markdown(data: dict[str, Any]) -> str:
    fb = data["fleet_benchmark"]
    top = fb["headline_1000_stations"]
    bom = data["volume_bom_curve"]
    ue = data["unit_economics"]
    sm = data["two_way_stress_matrix"]
    ms = data["market_scale_path"]

    lines = [
        "# HydroWitness Scalability & Business Unit-Economics Validation",
        "",
        "**Generated by:** `python tools/scalability_validation.py` | **CI Check:** `python tools/scalability_validation.py --check`  ",
        "**Evidence Discipline:** Fleet latency, throughput, RAM footprint, and attack-detection counts in Section 1 are **MEASURED** live on the production `HydroWitnessCore` engine. Manufacturing tiers, LTV:CAC cohorts, channel models, and stress matrices in Sections 2–5 are **DETERMINISTIC MODELS** anchored directly to `tools/financial_model.py` and dated vendor catalog quotes (`docs/MANUFACTURING_BOM_QUOTES.md`) — clearly labelled, not audited sales history.",
        "",
        "---",
        "",
        "## 1. Live Multi-Station Fleet Technical Scalability (`MEASURED`)",
        "",
        f"Tested live on Python `{fb['environment']['python']}` ({fb['environment']['cpu_count']} logical CPUs) using real `HydroWitnessCore` instances (2 pumps / 2 HMAC-SHA256 signed Witness Nodes per station) running full SCADA ingestion, cryptographic signature verification, all 7 consistency rules, latching trust evaluation, adaptive Time-to-Trouble hydraulic clock, and SHA-256 hash-chained evidence logging across a full `{POLL_INTERVAL_S:g} s` polling tick with **5% live dual-pump SCADA forgery injection**:",
        "",
        "| Stations | Witness Nodes | Full Tick (ms) | Per-Station p50 / p95 / p99 (ms) | Throughput (stations/s) | Headroom vs. 5 s Poll | Measured RAM (MB / KB per station) | Attacks Caught (Red) | Healthy False Alarms | Cloud Cost / Site / Mo ($20 VPS) |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for t in fb["tiers"]:
        lines.append(
            f"| {t['stations']:,} | {t['witness_nodes']:,} | {t['total_tick_ms']:.1f} | "
            f"{t['per_station_p50_ms']:.3f} / {t['per_station_p95_ms']:.3f} / {t['per_station_p99_ms']:.3f} | "
            f"{t['stations_per_sec']:,.1f} | **{t['headroom_vs_5s_poll_x']:.1f}x** | "
            f"{t['ram_total_mb']:.2f} MB ({t['ram_per_station_kb']:.1f} KB) | "
            f"{t['attacks_caught_red']}/{t['injected_attacks']} | **{t['false_alarms']}** | "
            f"${t['vps_cost_per_station_mo_usd']:.4f} |"
        )

    lines += [
        "",
        f"**Key Technical Scalability Takeaway:** At **1,000 simultaneous utility stations (2,000 Witness Nodes)** — **8.3x our Year-3 Base target (120 stations)** — a single Python thread finishes a full fleet evaluation tick in **{top['total_tick_ms']:.1f} ms** (**{top['headroom_vs_5s_poll_x']:.1f}x faster** than the 5-second SCADA polling cycle), consumes only **{top['ram_total_mb']:.2f} MB** heap RAM (**{top['ram_per_station_kb']:.1f} KB/station**), catches **{top['attacks_caught']}** injected SCADA forgeries with **{top['false_alarms']}** false alarms, and reduces raw cloud compute cost to **${top['vps_cost_per_station_mo_usd']:.2f}/site/month** (**{top['pro_saas_compute_margin_pct']:.2f}%** raw compute margin on the `$49/site/mo` Pro SaaS tier).",
        "",
        "---",
        "",
        "## 2. Manufacturing & Unit-COGS Volume Scalability (`SOURCED_CATALOG` + `ASSUMPTION`)",
        "",
        "| Production Tier | Label | Electronics | PCBA & IP65 Enclosure | Ship & Yr-1 Warranty | Loaded COGS | Margin @ $299 List | Margin @ $199 RWA/Grant |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in bom["tiers"]:
        lines.append(
            f"| {r['volume_tier']} | `{r['label']}` | ${r['parts_usd']:.2f} | ${r['pcba_enclosure_usd']:.2f} | "
            f"${r['ship_warranty_usd']:.2f} | **${r['loaded_cogs_usd']:.2f}** | "
            f"${r['gross_profit_at_299_usd']:.2f} (**{r['gross_margin_at_299_pct']:.1f}%**) | "
            f"${r['gross_profit_at_199_rwa_grant_usd']:.2f} ({r['gross_margin_at_199_rwa_grant_pct']:.1f}%) |"
        )

    lines += [
        "",
        "At 1,000-unit scale (`$57.00` modeled loaded COGS), HydroWitness reaches **77.9% hardware gross margin** at `$299/node` AND can offer a **`$199/node` RWA / rural-grant tier** (matching our single-site small-town survey respondent's `$100–$199` WTP band) while retaining **68.4% hardware gross margin**.",
        "",
        "---",
        "",
        "## 3. Unit Economics, Churn-Stressed LTV:CAC & RWA Channel Leverage",
        "",
        "### A. Customer Cohort LTV & Payback (Anchored to `results/financial_model.json`)",
        "",
        "| Customer Cohort | Horizon | Pro Attach | Annual Churn | Net LTV | CAC | LTV:CAC | CAC Payback |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    cohort_names = {
        "blended_base_3yr_0pct_churn": "Blended Base Mix (Model Parity)",
        "pro_saas_3yr_0pct_churn": "Pro Fleet SaaS Customer",
        "hardware_only_3yr": "Hardware-Only Rural Town",
        "blended_3yr_10pct_churn_stress": "Blended Mix — 10%/yr Churn Stress",
        "blended_5yr_10pct_churn_stress": "Blended Mix — 5-Yr w/ 10%/yr Churn",
    }
    for k, label in cohort_names.items():
        c = ue["cohorts"][k]
        lines.append(
            f"| {label} | {c['horizon_years']} yr | {c['attach_rate']*100:.0f}% | {c['annual_churn']*100:.0f}% | "
            f"**${c['ltv_usd']:,.2f}** | ${c['cac_usd']:,.0f} | **{c['ltv_to_cac']:.2f}x** | Day 1 (0 mo) |"
        )

    lines += [
        "",
        "### B. Direct Sales vs. State Rural Water Association (RWA) Channel Economics (`ASSUMPTION`)",
        "",
        "| Acquisition Channel | Est. CAC / Site | Sites / Event | Day-1 Hardware Surplus | 3-Yr Churn-Stressed LTV:CAC | Scalability Role |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for ch in ue["channels"]:
        lines.append(
            f"| {ch['channel']} | ${ch['estimated_cac_usd']:,.0f} | {ch['sites_per_partner_event']} | "
            f"+${ch['day1_hw_surplus_usd']:,.2f} | **{ch['ltv_3yr_10pct_churn_to_cac']:.2f}x** | {ch['scalability_note']} |"
        )

    lines += [
        "",
        "---",
        "",
        "## 4. Two-Way Downside Stress Matrix (`SaaS Attach Rate x Loaded Unit COGS`)",
        "",
        "Every cell runs `tools.financial_model.compute()` across Base site adoption (`5 -> 30 -> 120` sites) while varying Pro SaaS attach rate and loaded node COGS. Values show **Year-3 Operating Net / Year-3 Cumulative Cash (Break-Even Year)**:",
        "",
        "| Pro SaaS Attach \\ Loaded COGS | $75 / node | $100 / node (Base) | $125 / node | $150 / node |",
        "|---|---:|---:|---:|---:|",
    ]
    cell_map = {(c["attach_rate"], c["loaded_cogs_usd"]): c for c in sm["cells"]}
    for att in sm["attach_grid"]:
        row_vals = []
        for cg in sm["cogs_grid"]:
            c = cell_map[(att, cg)]
            be = f"Yr {c['breakeven_year']}" if c["breakeven_year"] else ">Yr 3"
            row_vals.append(f"${c['y3_operating_net_usd']:,.0f} / ${c['y3_cumulative_cash_usd']:,.0f} ({be})")
        lines.append(f"| **{att*100:.0f}% Attach** | " + " | ".join(row_vals) + " |")

    sev = sm["severe_combined_downside"]
    sev_cum = f"-${abs(sev['y3_cumulative_cash_usd']):,.0f}" if sev["y3_cumulative_cash_usd"] < 0 else f"${sev['y3_cumulative_cash_usd']:,.0f}"
    lines += [
        "",
        f"- **Grid Resilience:** **{sm['summary']['y3_operating_profitable_cells']}/{sm['summary']['total_cells']}** scenarios are operating-net profitable in Year 3, and **{sm['summary']['y3_cumulative_cash_positive_cells']}/{sm['summary']['total_cells']}** recover the full `$7,500` seed capital by Year 3.",
        f"- **Severe Combined Downside Stress** (*{sev['assumptions']}*): Even if site growth is cut in half, COGS spikes 20%, attach drops to 30%, and CAC jumps 67%, each new site still generates **+${sev['first_site_contribution_usd']:,.2f}** Day-1 contribution after CAC and reaches **+${sev['y3_net_usd']:,.0f}** Year-3 operating profit on `${sev['y3_revenue_usd']:,.0f}` revenue (`{sev_cum}` cumulative cash).",
        "",
        "---",
        "",
        "## 5. Bottom-Up 50-State Market Capture Path (EPA SDWIS `51,000` CWS)",
        "",
        "| Stage | Label | Active Sites | State RWAs | Annual Revenue | Recurring ARR (Share) | % of U.S. Small CWS (41,310) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for m in ms["milestones"]:
        lines.append(
            f"| {m['stage']} | `{m['label']}` | {m['sites']:,} | {m['rwa_plans']} | "
            f"${m['annual_revenue_usd']:,.0f} | ${m['recurring_arr_usd']:,.0f} ({m['recurring_share_pct']:.1f}%) | "
            f"{m['pct_of_us_small_cws']:.3f}% |"
        )
    lines.append("")
    return "\n".join(lines)


def deterministic_sections() -> dict[str, Any]:
    return {
        "volume_bom_curve": build_volume_bom_curve(),
        "unit_economics": build_unit_economics_and_channels(),
        "two_way_stress_matrix": build_two_way_stress_matrix(),
        "market_scale_path": build_market_scale_path(),
    }


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    pj = ROOT / "results" / "scalability_validation.json"
    pm = ROOT / "results" / "scalability_validation.md"

    if "--check" in args:
        if not pj.exists() or not pm.exists():
            print("results/scalability_validation.* missing: run python tools/scalability_validation.py")
            return 1
        saved = json.loads(pj.read_text(encoding="utf-8"))
        expected_det = deterministic_sections()
        for k, v in expected_det.items():
            if saved.get(k) != v:
                print(f"results/scalability_validation.json section '{k}' is out of date: rerun tools/scalability_validation.py")
                return 1
        # Verify saved fleet benchmark satisfies SLO invariants
        top = saved.get("fleet_benchmark", {}).get("headline_1000_stations", {})
        if (
            top.get("stations") != 1000
            or top.get("witness_nodes") != 2000
            or float(top.get("total_tick_ms", 99999)) >= POLL_INTERVAL_S * 1000.0
            or top.get("false_alarms") != 0
            or top.get("attacks_caught") != "50/50"
        ):
            print("Saved fleet benchmark SLO check failed:", top)
            return 1
        if pm.read_text(encoding="utf-8") != render_markdown(saved):
            print("results/scalability_validation.md does not match saved JSON: rerun tools/scalability_validation.py")
            return 1
        print("results/scalability_validation.* is up to date and passes all scalability SLOs")
        return 0

    data = {
        "fleet_benchmark": run_fleet_benchmark(),
        **deterministic_sections(),
    }
    js = json.dumps(data, indent=1, sort_keys=True) + "\n"
    md = render_markdown(data)
    pj.write_text(js, encoding="utf-8", newline="\n")
    pm.write_text(md, encoding="utf-8", newline="\n")
    top = data["fleet_benchmark"]["headline_1000_stations"]
    print(
        f"WRITTEN {pj.name} & {pm.name} | 1,000 stations (2,000 nodes): "
        f"{top['total_tick_ms']:.1f} ms ({top['headroom_vs_5s_poll_x']:.1f}x headroom), "
        f"{top['ram_total_mb']:.2f} MB RAM ({top['ram_per_station_kb']:.1f} KB/station), "
        f"attacks {top['attacks_caught']}, FA={top['false_alarms']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
