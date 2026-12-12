# Competitive matrix (audit item 39)

Every row says where the fact came from. **"Quote needed" means the vendor publishes no price; no number is guessed.** Facts were read from the
vendor pages named in the last column on Dec 8 2026 unless marked. HydroWitness's own numbers are targets, not measurements: the node cost and the $199
price have not been tested with a buyer (see `docs/FINANCIAL_MODEL.md`).

## OT-security products (what a utility can buy or get free)

| Product | What it watches | Where it sits | Price | Aimed at | Deployment effort | Source |
|---|---|---|---|---|---|---|
| **SIGA SigaGuard** (Level 0) | Raw electrical signals between PLC and sensors/actuators; ML anomaly detection | Taps in the control loop plus an industrial computer and a DAQ | Not published; **quote needed** | Critical-infrastructure operators, SOCs and MSSPs | Not stated; needs hardware in the control cabinet | sigasec.com SigaGuard application brief |
| **Dragos Platform via Community Defense Program** | Network traffic and assets; threat detection, vulnerability management | Passive network sensors | Software free for eligible utilities (water, electric, gas under $100M revenue, US/Canada); **you must buy or already own the hardware, price not published** | Small utilities | Needs in-house skills to install; Dragos gives setup guidance | dragos.com/community/community-defense-program |
| **Nozomi Guardian** | Passive network traffic; asset visibility, vulnerabilities, behaviour baselines | Mirrored ports or taps; appliance, VM, embedded or container | Not published; **quote needed** | High-risk industrial sites; water is one of many sectors | Not stated | nozominetworks.com/platform/guardian |
| **Waterfall unidirectional gateways** | Nothing: it enforces one-way data flow | Between plant and outside network | Not published (review site: "no pricing plans listed"); **quote needed** | Industrial and critical-infrastructure sites | Hardware install, not stated | trustradius.com Waterfall page |
| **Claroty (CTD / xDome)** | Passive OT/ICS network monitoring, asset discovery, vulnerability management, and secure remote access across Modbus/DNP3/industrial protocols | SPAN ports/network taps (on-prem CTD appliances) or cloud-managed xDome / Edge sensors | Not published; **quote needed** (custom enterprise / site-appliance or asset-based licensing) | Industrial enterprises and water/wastewater utilities (especially multi-site plants) | Network scoping, SPAN/tap integration, or Edge deployment | claroty.com water & wastewater / CTD / xDome product pages (checked Dec 10 2026) |
| **Augury Machine Health** | Continuous tri-axial vibration, magnetic, and ultrasound sensing with cloud AI for mechanical fault / predictive maintenance | Magnetic/epoxied sensor pucks on motor housings + cellular/Wi-Fi gateway | Not published; **quote needed** (enterprise SaaS / per-asset subscription) | Large industrial plants and large utilities managing rotating equipment fleets | Fast mechanical mount; cloud gateway onboarding | augury.com Machine Health product pages (checked Dec 11 2026) |
| **CISA free vulnerability scanning for water utilities** | Internet-facing systems (scope not stated on the page we could read) | CISA's side | Free | Water utilities | Sign-up | cisa.gov water scanning fact sheet |
| **EPA / CISA / FBI Top Cyber Actions** | Guidance, no product | | Free | All water systems | Staff time | epa.gov top8factsheet.pdf |

## Alarm dialers and pump monitors (what small systems already buy)

| Product | What it does | Price | Source |
|---|---|---|---|
| **Sensaphone** (monitor + dialer) | Watches inputs (power, level, temperature, run signals) and phones or texts when a limit is crossed | $1,616.95 once + $299.40/yr service (as read earlier; recheck before quoting) | vendor listing, earlier session |
| **RACO** alarm dialer | Same class | Verified only at one retailer (Core & Main), Oct 2026; recheck | retailer listing |
| **123SCADA** (low-cost cellular RTU) | Simple remote cellular monitoring and alarming widely deployed in rural water/wastewater; integrators note cell-only legacy hardware (no Ethernet, locked tag structure, no float support, paid config changes) and no SCADA cross-check | Reported by operators/integrators at a few hundred dollars/year (**quote needed**, not independently verified on vendor sheet) | Water/PLC integrator field feedback (`r/PLC`, Dec 12 2026) |
| Split-core current switches, vibration pucks | Show a motor draws current or vibrates | Roughly $15 to $40 per sensor (**unverified**, from earlier notes) | not re-checked |

## Where HydroWitness differs, and where it does not

* **Different question.** The network products ask "is someone attacking my network?" HydroWitness asks "is what SCADA says the pumps are doing true?"
  by using a second source that never touches the plant network. Network monitors would not see a forged status that looks like normal traffic.
* **Not new in itself.** Level-0 monitoring of the physical signal exists (SIGA). HydroWitness's difference is cost and size (a clamp-on node plus a laptop-class server),
  and the Time-to-Trouble clock. We have **not** measured detection against SIGA or any vendor, so we make no "better detection" claim.
* **Overlap with cheap sensors.** A split-core CT or vibration puck can already prove a motor is drawing current. HydroWitness's added value is the
  consistency rules, the trust state and the clock built on top. Whether the sound/vibration classifier adds anything beyond a CT is **unproven** (it has no real-pump data yet).
* **Different from industrial predictive maintenance (e.g., Augury).** Industrial vibration platforms like Augury monitor bearing wear, imbalance, and mechanical health via cloud subscriptions. They do not compare pump acoustics/vibration against SCADA telemetry to catch cyber-forged screens, and they do not run a hydraulic Time-to-Trouble drawdown model.
* **Not a substitute.** It does not do asset inventory, vulnerability management or network threat detection. Use it alongside the free CISA and EPA basics, not instead.

## Quantified comparison (only what we can support)

| Dimension | HydroWitness (target) | Network OT monitor | Level-0 signal monitor | Alarm dialer |
|---|---|---|---|---|
| Hardware cost to a small utility | Node parts about $19 to $40 (**unverified**, no receipts) plus any computer; target price $199/node (**untested**) | Quote needed; hardware you supply (Dragos program) | Quote needed | $1,616.95 + $299.40/yr (Sensaphone) |
| Needs a cabinet or network tap | No: clamps on the outside of the pump | Yes (mirror port or tap) | Yes (signal taps) | Wiring to inputs |
| Detects forged SCADA status | Yes in simulation (210/210 attack runs across 3 plant profiles, panel baseline 60/210) | Not its purpose | Likely yes (**not tested by us**) | No |
| Tested on real plants | **No** | Vendor claims, not checked | Vendor claims, not checked | Yes (mature products) |
