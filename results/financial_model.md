# Financial model (audit item 45)

**This is arithmetic on labelled assumptions, not a forecast and not audited.** There is no pilot, customer or receipt behind it. Every input below is SOURCED, an ASSUMPTION, or NEEDS BUYER INPUT. The older internal figures (a $38.28M market, 625% ROI, 23.3-day payback) are **not used** anywhere because nothing supports them. Regenerate with `python tools/financial_model.py`.

## Inputs

| Input | Value | Label | Note |
|---|---|---|---|
| node_price | 299.0 | NEEDS BUYER INPUT | factory-sealed IP65 Witness Node target price; sits below the $350-$600 one-time willingness-to-pay band reported by a surveyed municipal DW/WW operator |
| hosted_per_site_year | 588.0 | NEEDS BUYER INPUT | HydroWitness Pro Fleet & Compliance SaaS ($49/site/mo: multi-station dashboard, encrypted log anchoring, managed private alerting, bearing-wear vibration trend analytics; planned closed-source tier) |
| association_year | 2500.0 | NEEDS BUYER INPUT | state rural water association fleet plan per year (demo kits, training drills, bulk hardware pricing; planned) |
| node_parts | 40.0 | ASSUMPTION | electronic components & power parts delivered at ~100-unit pilot volume; catalogue estimate pending final supplier receipts |
| node_assembly_enclosure | 35.0 | ASSUMPTION | custom PCB assembly, secure element, and IP65/NEMA 4X clamp-on enclosure per node; board-house quote needed |
| node_ship_support_yr1 | 25.0 | ASSUMPTION | shipping, provisioning, and first-year hardware warranty support per node |
| payment_fee_rate | 0.03 | ASSUMPTION | card/payment processing share of revenue |
| nodes_per_site | 2.0 | ASSUMPTION | one node per pump; typical small/booster stations have 1 to 3 pumps |
| sites_y1 | 5 | ASSUMPTION | initial shadow-to-paid pilot conversions; no paid customer yet |
| sites_y2 | 30 | ASSUMPTION | state association & circuit-rider channel rollout |
| sites_y3 | 120 | ASSUMPTION | 0.24% of ~51,000 US community water systems |
| hosted_attach_rate | 0.45 | ASSUMPTION | share of sites subscribing to Pro Fleet & Bearing-Wear SaaS |
| associations_y1_y2_y3 | [0, 1, 3] | ASSUMPTION | state rural water association fleet plans in force |
| cac_per_site | 150.0 | ASSUMPTION | channel outreach cost per site won (association demos, mailings, travel) |
| hosting_cost_per_site | 60.0 | ASSUMPTION | managed relay, encrypted anchor storage, and alerting infra per Pro site per year |
| support_per_site_year | 60.0 | ASSUMPTION | ongoing support per site per year after year 1 |
| startup_prototypes | 1500.0 | ASSUMPTION | custom PCB spins, IP65 enclosures, pump bench tests, and tooling |
| startup_compliance | 5000.0 | NEEDS BUYER INPUT | FCC Part 15 / UL safety compliance testing; test-lab quote needed |
| startup_legal_ip | 1000.0 | NEEDS BUYER INPUT | LLC formation, open-core licensing, and trademark/copyright registration |
| overhead_per_year | [4000.0, 8000.0, 15000.0] | ASSUMPTION | infrastructure, insurance, website, and conference travel; founders unpaid |
| us_community_water_systems | 51000 | SOURCED | EPA SDWIS / CRS (checked Dec 2026): ~51,000 US community water systems serving ~328 million people (>148,000 total US public water systems; ~81-84% of CWS serve <=3,300) |
| us_small_cws_under_3300_share | 0.81 | SOURCED | conservative lower bound of EPA SDWIS / CRS ~81-84% share serving <=3,300; share with pumped storage is unmeasured |

## Startup capital: $7,500

## Base case, three years

| Year | Sites | Nodes sold | Revenue | Goods | Fees | Hosting | Support | Acquisition | Overhead | Net | Cumulative cash |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5 | 10 | $4,313 | $1,000 | $129 | $135 | $0 | $750 | $4,000 | $-1,701 | $-9,201 |
| 2 | 30 | 50 | $25,388 | $5,000 | $762 | $810 | $300 | $3,750 | $8,000 | $6,766 | $-2,435 |
| 3 | 120 | 180 | $93,072 | $18,000 | $2,792 | $3,240 | $1,800 | $13,500 | $15,000 | $38,740 | $36,305 |

Per node after parts, assembly/enclosure, shipping and fees: **$190.03**. One new site (2 nodes) after acquiring it: **$230.06**; sites needed to recover the startup capital: **32.6**. Cumulative cash turns positive in year: **3**.

## Scenarios (site counts scaled; everything else the same)

| Scenario | Y3 sites | Y3 revenue | Y3 net | Cumulative cash end of Y3 | Break-even year |
|---|---|---|---|---|---|
| low | 36 | $33,172 | $6,214 | $-6,384 | None |
| base | 120 | $93,072 | $38,740 | $36,305 | 3 |
| high | 240 | $178,644 | $85,205 | $97,410 | 2 |
| price_129 | 120 | $62,472 | $9,058 | $-3,271 | None |

## Reading the result

Under base assumptions, a factory-sealed **$299** Witness Node paired with 45% attach on HydroWitness Pro Fleet & Compliance SaaS ($588/site/yr) turns operating-net positive in Year 2 and reaches cumulative break-even in **Year 3** (ending Year 3 at **$36,305** cumulative cash). Holding all other inputs fixed, cumulative Year-3 break-even starts at **$144/node** (downside sensitivity `price_129` shows why sub-$150 pricing cannot sustain hardware support and compliance overhead).

## What validates this model

* Supplier receipts and board-house quotes: replace `node_parts` and `node_assembly_enclosure` once pilot units are assembled.
* Broader buyer willingness-to-pay validation: our initial municipal DW/WW operator survey response reported $350-$600/box willingness to pay (`docs/industry/EXTERNAL_REVIEWS.md`); broader small-rural (<3,300) buyer testing remains active.
* Compliance lab quote: replaces the $5,000 FCC/UL NEEDS BUYER INPUT line.
* Market size: EPA SDWIS confirms ~51,000 US community water systems serving ~328 million people (>148,000 total public water systems). Exact share with pumped storage and purchase conversion remain open to field testing.
* Funding: no grant or external equity assumed; founders unpaid. Non-dilutive USDA/EPA rural cybersecurity grants would accelerate break-even further.
