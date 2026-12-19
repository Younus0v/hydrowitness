"""Tests for live multi-station fleet scalability and commercial unit-economics validation."""
from __future__ import annotations

import json
from pathlib import Path

from tools import scalability_validation as sv

ROOT = Path(__file__).resolve().parent.parent


def test_saved_scalability_report_in_sync_and_slos_pass():
    assert sv.main(["--check"]) == 0
    saved = json.loads((ROOT / "results" / "scalability_validation.json").read_text(encoding="utf-8"))
    top = saved["fleet_benchmark"]["headline_1000_stations"]
    assert top["stations"] == 1000
    assert top["witness_nodes"] == 2000
    assert top["total_tick_ms"] < 5000.0
    assert top["false_alarms"] == 0
    assert top["attacks_caught"] == "50/50"
    assert top["pro_saas_compute_margin_pct"] > 99.0


def test_live_50_station_fleet_smoke():
    res = sv.benchmark_fleet_tier(50)
    assert res["stations"] == 50
    assert res["witness_nodes"] == 100
    assert res["hmac_messages_verified"] == 100
    assert res["attacks_caught_red"] == res["injected_attacks"] >= 2
    assert res["false_alarms"] == 0
    assert res["total_tick_ms"] < 5000.0
    assert res["ram_per_station_kb"] < 250.0


def test_volume_bom_curve_monotonic_and_healthy_margins():
    bom = sv.build_volume_bom_curve()
    tiers = bom["tiers"]
    # Conservative 100u -> Catalog 100u -> 500u -> 1000u -> 5000u strictly non-increasing COGS
    cogs = [t["loaded_cogs_usd"] for t in tiers]
    assert cogs == sorted(cogs, reverse=True)
    assert tiers[0]["gross_margin_at_299_pct"] >= 63.0
    # At 1,000+ units, even $199 RWA/grant price clears 65% gross margin
    tier_1k = next(t for t in tiers if t["units"] == 1000)
    assert tier_1k["gross_margin_at_199_rwa_grant_pct"] >= 65.0


def test_unit_economics_day1_payback_and_rwa_channel_leverage():
    ue = sv.build_unit_economics_and_channels()
    base = ue["cohorts"]["blended_base_3yr_0pct_churn"]
    churn = ue["cohorts"]["blended_3yr_10pct_churn_stress"]
    assert base["cac_payback_months"] == 0.0
    assert base["ltv_to_cac"] >= 6.0
    assert churn["ltv_to_cac"] >= 5.0
    direct = next(c for c in ue["channels"] if c["channel"].startswith("Direct"))
    rwa = next(c for c in ue["channels"] if c["channel"].startswith("State RWA"))
    assert rwa["estimated_cac_usd"] <= direct["estimated_cac_usd"] * 0.40
    assert rwa["day1_hw_surplus_usd"] > direct["day1_hw_surplus_usd"] > 0.0


def test_two_way_stress_matrix_and_severe_downside():
    sm = sv.build_two_way_stress_matrix()
    assert sm["summary"]["total_cells"] == 16
    assert sm["summary"]["y3_operating_profitable_cells"] == 16
    assert sm["summary"]["y3_cumulative_cash_positive_cells"] >= 12
    sev = sm["severe_combined_downside"]
    assert sev["first_site_contribution_usd"] > 0.0
    assert sev["y3_net_usd"] > 0.0
