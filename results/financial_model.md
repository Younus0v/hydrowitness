# Financial model (audit item 45)

**This is arithmetic on labelled assumptions, not a forecast and not audited.** There is no pilot, customer or receipt behind it. Every input below is SOURCED, an ASSUMPTION, or NEEDS BUYER INPUT. The older internal figures (a $38.28M market, 625% ROI, 23.3-day payback) are **not used** anywhere because nothing supports them. Regenerate with `python tools/financial_model.py`.

## Inputs

| Input | Value | Label | Note |
|---|---|---|---|
| node_price | 199.0 | NEEDS BUYER INPUT | price per Witness Node; never tested with a buyer |
| hosted_per_site_year | 360.0 | NEEDS BUYER INPUT | optional hosted service per site per year; the service is not built (docs/LICENSING.md) |
| association_year | 2500.0 | NEEDS BUYER INPUT | association plan per year; not built |
| node_parts | 40.0 | ASSUMPTION | parts delivered at about 100 units; catalogue guess, no receipts |
| node_assembly_enclosure | 35.0 | ASSUMPTION | PCB assembly and a sealed enclosure per node; supplier quote needed |
| node_ship_support_yr1 | 25.0 | ASSUMPTION | shipping and first-year support per node |
| payment_fee_rate | 0.03 | ASSUMPTION | card/payment processing share of revenue |
| nodes_per_site | 2.0 | ASSUMPTION | one node per pump; small stations have 1 to 3 pumps |
| sites_y1 | 5 | ASSUMPTION | no pilot exists |
| sites_y2 | 25 | ASSUMPTION |  |
| sites_y3 | 100 | ASSUMPTION |  |
| hosted_attach_rate | 0.25 | ASSUMPTION | share of sites that pay for hosting |
| associations_y1_y2_y3 | [0, 1, 3] | ASSUMPTION | association plans in force |
| cac_per_site | 150.0 | ASSUMPTION | outreach cost per site won (mailings, demos, travel) |
| hosting_cost_per_site | 60.0 | ASSUMPTION | server, storage, alerts per hosted site per year |
| support_per_site_year | 60.0 | ASSUMPTION | staff time per site per year after the first |
| startup_prototypes | 1500.0 | ASSUMPTION | boards, pumps for tests, tools |
| startup_compliance | 5000.0 | NEEDS BUYER INPUT | radio/safety compliance testing; a lab quote is needed |
| startup_legal_ip | 3000.0 | NEEDS BUYER INPUT | attorney quote needed for a provisional patent and company set-up |
| overhead_per_year | [4000.0, 8000.0, 15000.0] | ASSUMPTION | software accounts, insurance, website; founders unpaid |
| us_community_water_systems | 51000 | SOURCED | EPA SDWIS / CRS (checked Dec 2026): ~51,000 US community water systems (>92% serve <=10,000; ~81-84% serve <=3,300, exempt from AWIA Section 2013) |
| us_small_cws_under_3300_share | 0.81 | SOURCED | conservative lower bound of EPA SDWIS / CRS ~81-84% share serving <=3,300; share with pumped storage is unmeasured |

## Startup capital: $9,500

## Base case, three years

| Year | Sites | Nodes sold | Revenue | Goods | Fees | Hosting | Support | Acquisition | Overhead | Net | Cumulative cash |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5 | 10 | $2,440 | $1,000 | $73 | $75 | $0 | $750 | $4,000 | $-3,458 | $-12,958 |
| 2 | 25 | 40 | $12,710 | $4,000 | $381 | $375 | $300 | $3,000 | $8,000 | $-3,346 | $-16,304 |
| 3 | 100 | 150 | $46,350 | $15,000 | $1,390 | $1,500 | $1,500 | $11,250 | $15,000 | $710 | $-15,595 |

Per node after parts, assembly/enclosure, shipping and fees: **$93.03**. One new site (2 nodes) after acquiring it: **$36.06**; sites needed to recover the startup capital: **263.4**. Cumulative cash turns positive in year: **None**.

## Scenarios (site counts scaled; everything else the same)

| Scenario | Y3 sites | Y3 revenue | Y3 net | Cumulative cash end of Y3 | Break-even year |
|---|---|---|---|---|---|
| low | 30 | $18,956 | $-5,243 | $-23,426 | None |
| base | 100 | $46,350 | $710 | $-15,595 | None |
| high | 200 | $85,200 | $9,144 | $-4,390 | None |
| price_129 | 100 | $35,850 | $-9,476 | $-29,175 | None |

## Reading the result

With these inputs a one-time $199 node does **not** repay the startup capital within three years in any of the scenarios above (the break-even year column says None). Holding everything else fixed, the node price that would just recover the startup capital by the end of year 3 is about **$280** (ASSUMPTION-driven; it moves with every input). The business as written is a low-margin hardware sale; it only becomes attractive with recurring revenue (hosting, association plans, or support contracts) or a higher price a buyer will really pay. That is a finding to test with buyers (item 47), not a number to quote.

## What would make this real

* A supplier quote and receipts for the node (parts, PCB assembly, enclosure): replaces `node_parts` and `node_assembly_enclosure` (item 46).
* Buyer feedback on $199 and on hosting (item 47): active operator survey tracked in `docs/industry/EXTERNAL_REVIEWS.md`. Until small-rural (<3,300) responses are collected, prices remain ASSUMPTIONS in effect.
* A lab quote for radio compliance and an attorney quote for IP: replaces the two NEEDS BUYER INPUT startup lines.
* Market size: the only sourced number is the count of community water systems. How many have pumped storage, and how many would pay, is unknown.
* Funding: none assumed; founders unpaid. If you take a grant or loan, add it as cash in; this model has none.
