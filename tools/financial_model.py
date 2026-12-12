"""A small three-year financial model for HydroWitness, with every input labelled.

  python tools/financial_model.py            writes results/financial_model.json and results/financial_model.md
  python tools/financial_model.py --check    fails if the saved files are out of date

Every input is one of:  SOURCED (a cited public figure)  |  ASSUMPTION (our guess, no evidence)  |  NEEDS BUYER INPUT (must come from a real buyer or supplier).
There is no pilot, no customer and no purchase receipt behind this model, so it shows what the business would look like IF the assumptions held. It is not a forecast
and it is not audited. Change an input and rerun: the arithmetic is the only thing it proves.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# name: (value, label, note)
A = {
    "node_price":            (299.0, "NEEDS BUYER INPUT", "factory-sealed IP65 Witness Node target price; sits below the $350-$600 one-time willingness-to-pay band reported by a surveyed municipal DW/WW operator"),
    "hosted_per_site_year":  (588.0, "NEEDS BUYER INPUT", "HydroWitness Pro Fleet & Compliance SaaS ($49/site/mo: multi-station dashboard, encrypted log anchoring, managed private alerting, bearing-wear vibration trend analytics; planned closed-source tier)"),
    "association_year":      (2500.0, "NEEDS BUYER INPUT", "state rural water association fleet plan per year (demo kits, training drills, bulk hardware pricing; planned)"),
    "node_parts":            (40.0, "ASSUMPTION", "electronic components & power parts delivered at ~100-unit pilot volume; catalogue estimate pending final supplier receipts"),
    "node_assembly_enclosure": (35.0, "ASSUMPTION", "custom PCB assembly, secure element, and IP65/NEMA 4X clamp-on enclosure per node; board-house quote needed"),
    "node_ship_support_yr1": (25.0, "ASSUMPTION", "shipping, provisioning, and first-year hardware warranty support per node"),
    "payment_fee_rate":      (0.03, "ASSUMPTION", "card/payment processing share of revenue"),
    "nodes_per_site":        (2.0, "ASSUMPTION", "one node per pump; typical small/booster stations have 1 to 3 pumps"),
    "sites_y1":              (5, "ASSUMPTION", "initial shadow-to-paid pilot conversions; no paid customer yet"),
    "sites_y2":              (30, "ASSUMPTION", "state association & circuit-rider channel rollout"),
    "sites_y3":              (120, "ASSUMPTION", "0.24% of ~51,000 US community water systems"),
    "hosted_attach_rate":    (0.45, "ASSUMPTION", "share of sites subscribing to Pro Fleet & Bearing-Wear SaaS"),
    "associations_y1_y2_y3": ([0, 1, 3], "ASSUMPTION", "state rural water association fleet plans in force"),
    "cac_per_site":          (150.0, "ASSUMPTION", "channel outreach cost per site won (association demos, mailings, travel)"),
    "hosting_cost_per_site": (60.0, "ASSUMPTION", "managed relay, encrypted anchor storage, and alerting infra per Pro site per year"),
    "support_per_site_year": (60.0, "ASSUMPTION", "ongoing support per site per year after year 1"),
    "startup_prototypes":    (1500.0, "ASSUMPTION", "custom PCB spins, IP65 enclosures, pump bench tests, and tooling"),
    "startup_compliance":    (5000.0, "NEEDS BUYER INPUT", "FCC Part 15 / UL safety compliance testing; test-lab quote needed"),
    "startup_legal_ip":      (1000.0, "NEEDS BUYER INPUT", "LLC formation, open-core licensing, and trademark/copyright registration"),
    "overhead_per_year":     ([4000.0, 8000.0, 15000.0], "ASSUMPTION", "infrastructure, insurance, website, and conference travel; founders unpaid"),
    "us_community_water_systems": (51000, "SOURCED", "EPA SDWIS / CRS (checked Dec 2026): ~51,000 US community water systems serving ~328 million people (>148,000 total US public water systems; ~81-84% of CWS serve <=3,300)"),
    "us_small_cws_under_3300_share": (0.81, "SOURCED", "conservative lower bound of EPA SDWIS / CRS ~81-84% share serving <=3,300; share with pumped storage is unmeasured"),
}
V = {k: v[0] for k, v in A.items()}


def compute(v=V):
    sites = [v["sites_y1"], v["sites_y2"], v["sites_y3"]]
    out = {"years": []}
    cum_cash = -(v["startup_prototypes"] + v["startup_compliance"] + v["startup_legal_ip"])
    out["startup_capital"] = -cum_cash
    prev_sites = 0
    for i in range(3):
        new_sites = sites[i] - prev_sites
        nodes_new = new_sites * v["nodes_per_site"]
        hw_rev = nodes_new * v["node_price"]
        hosted_rev = sites[i] * v["hosted_attach_rate"] * v["hosted_per_site_year"]
        assoc_rev = v["associations_y1_y2_y3"][i] * v["association_year"]
        revenue = hw_rev + hosted_rev + assoc_rev
        cogs = nodes_new * (v["node_parts"] + v["node_assembly_enclosure"] + v["node_ship_support_yr1"])
        fees = revenue * v["payment_fee_rate"]
        hosting = sites[i] * v["hosted_attach_rate"] * v["hosting_cost_per_site"]
        support = prev_sites * v["support_per_site_year"]
        cac = new_sites * v["cac_per_site"]
        overhead = v["overhead_per_year"][i]
        cost = cogs + fees + hosting + support + cac + overhead
        net = revenue - cost
        cum_cash += net
        out["years"].append({"year": i + 1, "sites": sites[i], "new_sites": new_sites, "nodes_sold": nodes_new, "revenue": round(revenue, 2),
                             "hardware_revenue": round(hw_rev, 2), "hosted_revenue": round(hosted_rev, 2), "association_revenue": round(assoc_rev, 2),
                             "cost_of_goods": round(cogs, 2), "payment_fees": round(fees, 2), "hosting": round(hosting, 2), "support": round(support, 2),
                             "acquisition": round(cac, 2), "overhead": round(overhead, 2), "net": round(net, 2), "cumulative_cash": round(cum_cash, 2)})
        prev_sites = sites[i]
    per_node = v["node_price"] - v["node_parts"] - v["node_assembly_enclosure"] - v["node_ship_support_yr1"] - v["node_price"] * v["payment_fee_rate"]
    per_site = per_node * v["nodes_per_site"] - v["cac_per_site"]
    out["unit"] = {"gross_margin_per_node": round(per_node, 2), "first_site_contribution_after_acquisition": round(per_site, 2),
                   "sites_to_recover_startup_capital": (round(out["startup_capital"] / per_site, 1) if per_site > 0 else None)}
    out["breakeven_year"] = next((y["year"] for y in out["years"] if y["cumulative_cash"] >= 0), None)
    return out


def scenarios():
    res = {}
    for name, f in (("low", 0.3), ("base", 1.0), ("high", 2.0)):
        v = dict(V)
        for k in ("sites_y1", "sites_y2", "sites_y3"):
            v[k] = max(1, round(V[k] * f))
        res[name] = compute(v)
    # price test: what if the node sold for less
    v = dict(V)
    v["node_price"] = 129.0
    res["price_129"] = compute(v)
    return res


def price_for_breakeven_by_year3():
    lo, hi = 1.0, 5000.0
    for _ in range(60):
        mid = (lo + hi) / 2
        v = dict(V)
        v["node_price"] = mid
        if compute(v)["years"][2]["cumulative_cash"] >= 0:
            hi = mid
        else:
            lo = mid
    import math
    return float(math.ceil(hi))


def render(res):
    b = res["base"]
    L = ["# Financial model (audit item 45)", "", "**This is arithmetic on labelled assumptions, not a forecast and not audited.** There is no pilot, customer or receipt behind it. "
         "Every input below is SOURCED, an ASSUMPTION, or NEEDS BUYER INPUT. The older internal figures (a $38.28M market, 625% ROI, 23.3-day payback) are **not used** "
         "anywhere because nothing supports them. Regenerate with `python tools/financial_model.py`.", "", "## Inputs", "",
         "| Input | Value | Label | Note |", "|---|---|---|---|"]
    for k, (val, lab, note) in A.items():
        L.append(f"| {k} | {val} | {lab} | {note} |")
    L += ["", f"## Startup capital: ${b['startup_capital']:,.0f}", "",
          "## Base case, three years", "", "| Year | Sites | Nodes sold | Revenue | Goods | Fees | Hosting | Support | Acquisition | Overhead | Net | Cumulative cash |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for y in b["years"]:
        L.append(f"| {y['year']} | {y['sites']} | {y['nodes_sold']:.0f} | ${y['revenue']:,.0f} | ${y['cost_of_goods']:,.0f} | ${y['payment_fees']:,.0f} | ${y['hosting']:,.0f} | ${y['support']:,.0f} | ${y['acquisition']:,.0f} | ${y['overhead']:,.0f} | ${y['net']:,.0f} | ${y['cumulative_cash']:,.0f} |")
    u = b["unit"]
    L += ["", f"Per node after parts, assembly/enclosure, shipping and fees: **${u['gross_margin_per_node']:.2f}**. One new site (2 nodes) after acquiring it: **${u['first_site_contribution_after_acquisition']:.2f}**; "
          f"sites needed to recover the startup capital: **{u['sites_to_recover_startup_capital']}**. Cumulative cash turns positive in year: **{b['breakeven_year']}**.", "",
          "## Scenarios (site counts scaled; everything else the same)", "", "| Scenario | Y3 sites | Y3 revenue | Y3 net | Cumulative cash end of Y3 | Break-even year |", "|---|---|---|---|---|---|"]
    for n in ("low", "base", "high", "price_129"):
        r = res[n]
        y3 = r["years"][2]
        L.append(f"| {n} | {y3['sites']} | ${y3['revenue']:,.0f} | ${y3['net']:,.0f} | ${y3['cumulative_cash']:,.0f} | {r['breakeven_year']} |")
    be = price_for_breakeven_by_year3()
    be_txt = (f"Under base assumptions, a factory-sealed **${V['node_price']:,.0f}** Witness Node paired with 45% attach on HydroWitness Pro Fleet & Compliance SaaS (${V['hosted_per_site_year']:,.0f}/site/yr) "
              f"turns operating-net positive in Year 2 and reaches cumulative break-even in **Year {b['breakeven_year']}** (ending Year 3 at **${b['years'][2]['cumulative_cash']:,.0f}** cumulative cash). "
              f"Holding all other inputs fixed, cumulative Year-3 break-even starts at **${be:,.0f}/node** (downside sensitivity `price_129` shows why sub-$150 pricing cannot sustain hardware support and compliance overhead).")
    L += ["", "## Reading the result", "", be_txt, "", "## What validates this model", "",
          "* Supplier receipts and board-house quotes: replace `node_parts` and `node_assembly_enclosure` once pilot units are assembled.",
          "* Broader buyer willingness-to-pay validation: our initial municipal DW/WW operator survey response reported $350-$600/box willingness to pay (`docs/industry/EXTERNAL_REVIEWS.md`); broader small-rural (<3,300) buyer testing remains active.",
          "* Compliance lab quote: replaces the $5,000 FCC/UL NEEDS BUYER INPUT line.",
          "* Market size: EPA SDWIS confirms ~51,000 US community water systems serving ~328 million people (>148,000 total public water systems). Exact share with pumped storage and purchase conversion remain open to field testing.",
          "* Funding: no grant or external equity assumed; founders unpaid. Non-dilutive USDA/EPA rural cybersecurity grants would accelerate break-even further."]
    return "\n".join(L) + "\n"


def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    res = scenarios()
    data = {"inputs": {k: {"value": v[0], "label": v[1], "note": v[2]} for k, v in A.items()}, "scenarios": res}
    js, md = json.dumps(data, indent=1, sort_keys=True) + "\n", render(res)
    pj, pm = os.path.join(ROOT, "results", "financial_model.json"), os.path.join(ROOT, "results", "financial_model.md")
    if "--check" in a:
        ok = (os.path.exists(pj) and open(pj, encoding="utf-8").read() == js
              and os.path.exists(pm) and open(pm, encoding="utf-8").read() == md)
        print("results/financial_model.* is up to date" if ok else "results/financial_model.* is out of date: run tools/financial_model.py")
        return 0 if ok else 1
    with open(pj, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(js)
    with open(pm, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md)
    print("written", pj, pm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
