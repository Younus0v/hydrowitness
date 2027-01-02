# External Technical Reviews (audit item 43)

This log records written critiques from independent external practitioners and the exact changes made to HydroWitness in response. Reviewer names and affiliations stay anonymized until the reviewer gives explicit written permission to be named.

---

## Review 1 — Hydraulic Clock & WNTR Validation (Dec 11, 2026)

- **Reviewer:** Water Distribution Systems Analysis Subject Matter Expert (anonymous by reviewer preference)
- **Scope reviewed:** `results/v1_wntr_validation.md` and Time-to-Trouble hydraulic clock concept (not the full codebase)
- **Attribution / quoting permission:** Anonymous by reviewer request; approved label: *"Water Distribution Systems Analysis Subject Matter Expert"* (no institutional endorsement implied)
- **Overall assessment (paraphrased):** Noted that a Time-to-Trouble metric would be useful for water utilities and raised three focused hydraulic/methods questions below.

### Technical critiques raised & engineering actions taken

| # | Critique / Question Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Methods clarity:** `results/v1_wntr_validation.md` was hard to interpret without an up-front explanation of the experimental methods. | Added a structured **Methods, scope, and uncertainty handling** section to `hydrowitness/sim/wntr_validation.py` and regenerated `results/v1_wntr_validation.md` describing the randomized WNTR network generator, 6 scenario families, and pre-registered safety-failure definitions. |
| 2 | **Multi-tank / multi-zone networks:** Asked whether Time-to-Trouble can associate countdowns with different parts of a network containing multiple pumps and tanks. | Added explicit limitation **L24** in `docs/LIMITATIONS.md` (crediting this external review) documenting that V1 models a single storage tank feeding one critical pressure zone (with 1+ pumps into that tank), and that multi-tank / multi-zone systems require per-zone countdowns or EPANET zone partitioning in a future version. |
| 3 | **Demand & operational uncertainty vs. digital twin assumption:** Asked whether the analysis accounts for demand and operations uncertainty, or assumes the model is a true digital twin. | Documented explicitly in `results/v1_wntr_validation.md` (Methods) and `docs/LIMITATIONS.md` that HydroWitness intentionally does **not** assume a calibrated digital twin: it uses a simple static-head + conservative friction-margin bound with (a) a worst-case configured peak + adaptive drawdown rate vs. expected diurnal band, (b) zero credited pump inflow in the worst case unless independently witnessed, and (c) configurable `setup_uncertainty_ft` survey-error bounds (`results/sensitivity.md`). |

---

## Review 2 — OT/ICS Security Architecture, BATADAL Rigor & Physical Sensing (Dr. Ali Al-Sinayyid, Dec 12 & Dec 24, 2026)

- **Reviewer:** **Dr. Ali Al-Sinayyid** (West Virginia State University, WVSU Cybersecurity Innovation Center; Research Area: OT/ICS Cybersecurity & Critical Infrastructure)
- **Scope reviewed:** HydroWitness architecture, BATADAL evaluation (`results/batadal.md`), Time-to-Trouble clock, and clamp-on motor sensing premise
- **Attribution / quoting permission:** **Explicit written permission granted** on Dec 24, 2026 to list name, university affiliation, and research area with the required disclaimer below (no university or CIC logos; personal email kept private):
  > *"Dr. Ali Al-Sinayyid provided personal technical guidance to this student research project. His participation does not constitute an endorsement, sponsorship, approval, or representation of West Virginia State University or the WVSU Cybersecurity Innovation Center."*
- **Overall assessment (paraphrased):** Assessed the combination of independent physical monitoring, read-only operation, and hydraulic consequence prediction as promising for small resource-constrained water utilities, while identifying four technical rigor gaps below.

### Technical critiques raised & engineering actions taken

| # | Critique / Question Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Running motor ≠ guaranteed water flow or pressure:** Warned that motor vibration/acoustics do not prove expected flow or delivery pressure (e.g., closed valve, cavitation, mechanical disconnect), and recommended validating against independent flow and pressure sensors across speeds, hydraulic loads, and environments. | Added explicit limitation **L25** in `docs/LIMITATIONS.md` documenting this exact boundary between mechanical motor witnessing and hydraulic delivery, paired with our independent physical tank-drawdown pressure verification protocol (`docs/DRAWDOWN_TEST_PROTOCOL.md`, `tools/eval_drawdown.py`) and logged full flow/pressure-sensor cross-validation as an open field milestone. |
| 2 | **BATADAL reporting rigor & false-positive split independence:** Recommended reporting detection latency (TTD), precision, recall (TPR), false-alarm rate (FPR), and the original BATADAL performance score $S$, and confirming false-positive evaluation data is independent of calibration/development data. | Upgraded `tools/batadal_eval.py`, `results/batadal.json`, `results/batadal.md`, `tests/test_batadal.py`, and `technology.html` to compute and surface **Precision** (98.6% paired / 99.4% SCADA-only on held-out test), **Recall (TPR)** (51.8% / 42.8%), **FPR** (0.18% / 0.06%), **Median Detection Latency (TTD)** (8 h / 9 h vs. 20 h for plain alarms), original BATADAL $S$ (0.766 / 0.625), and an explicit **Strict data-split independence** section verifying zero test leakage across `dataset03` → `dataset04` → `test_heldout`. |
| 3 | **Time-to-Trouble uncertainty & SCADA-compromised independence:** Highlighted Time-to-Trouble as a standout component; recommended testing prediction error across demand/pump/hydraulic uncertainty and clearly explaining how the clock remains independent when SCADA is compromised. | Documented SCADA-compromised clock independence explicitly in `docs/LIMITATIONS.md` (L24) and `technology.html` (worst-case credits zero pump inflow unless independently witnessed by a physical node, anchoring on operator local gauge entry or last pre-compromise tank level), alongside our 310-network WNTR stress validation (`results/v1_wntr_validation.md`), adaptive drawdown fitting (`12/40 → 3/40` unsafe), and Monte Carlo elevation sensitivity (`results/sensitivity.md`). |
| 4 | **Operator communication emphasis:** Recommended foregrounding practical affordability, ease of installation, independent physical verification, and helping operators understand incident consequences. | Reflected directly across the website narrative (`index.html`, `how-it-works.html`, `technology.html`). |

---

## Review 3 — Licensed Municipal Water/Wastewater Operator ("LC") (Dec 13, 2026)

- **Reviewer:** Licensed Municipal Water/Wastewater Operator (Survey Response #2; operates a municipal wastewater plant plus a drinking-water booster site with 1 submerged well pump, 2 centrifugal booster pumps, and a 750,000 gal storage tank)
- **Scope reviewed:** HydroWitness concept, clamp-on pump verification, worst-case drawdown clock, and operational dashboard fit
- **Attribution / quoting permission:** **Explicit written permission granted** on Dec 13, 2026 to quote and cite publicly as *"Licensed Municipal Water/Wastewater Operator"* (or *"LC"*); personal email kept strictly private
- **Authorized verbatim assessment:**
  > *"I personally think a read-only external pump monitor plus a worst-case drawdown clock would be quite useful, especially given the product’s low estimated capital cost. It gives operators like me a second level of verification that doesn’t depend on SCADA and helps me decide whether I really need to drive in at 2 a.m. or whether I can wait for more confirmation and resolve the issue during the next scheduled shift. The biggest potential weaknesses I see are sensor calibration/installation and false alarms: clamp-on sensors can be finicky, and if the tool continuously gives false readings, operators will tune it out fast or turn it off altogether. I’d also want it to be very clear that it’s advisory only and never something we’d use to override SCADA or skip a required response. Overall, worth building, especially if it stays simple and low-maintenance."*

### Operational critiques & questions raised & actions taken

| # | Critique / Question Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Explicit advisory-only boundary:** Requested the interface make unmistakably clear that HydroWitness is advisory only and never overrides SCADA or skips a required response. | Added a persistent **`Advisory only · read-only monitor`** bar (`id="advisorybar"`) directly into the live dashboard (`hydrowitness/static/index.html`) and browser demo (`site/demo/app.html`), verified by `tests/test_maintenance_and_adapters.py`. |
| 2 | **Sensor calibration & false-alarm fatigue:** Warned that finicky clamp-on sensors or repeated false alarms will cause operators to tune out or turn off the tool. | Reinforced single-button 4-minute local calibration, dual-channel agreement gating (0/446 simulated healthy site-days), and isolated mechanical wear trends into user-adjustable non-cyber advisories (`hydrowitness/engine/maintenance.py`) that never alter Green/Amber/Red trust lights. |
| 3 | **Pump-type scope (submerged wells & chemical metering pumps):** Asked how clamp-on sensing applies to submerged well pumps and peristaltic/diaphragm chemical metering pumps. | Clarified V1 scope explicitly: V1 targets above-ground / dry-well centrifugal booster and transfer pumps; wellhead discharge-pipe mounting for submerged wells is a future physical test; chemical dosing pumps remain intentionally outside V1 scope (L8). |

---

## Review 4: Live Operator Console, Limitations Parity & Mobile UX (Dec 20, 2026)

- **Reviewer:** Independent Software Builder and Engineer (name and contact withheld pending explicit written permission)
- **Scope reviewed:** Public website (`hydrowitness.vercel.app`), `docs/LIMITATIONS.md`, and live browser operator console across power outage, closed valve, manual sight-glass entry, and mobile viewport flows
- **Attribution / quoting permission:** Pending written response (no endorsement implied)
- **Overall assessment (paraphrased):** Noted that watching a spoofed SCADA screen get caught in seconds is convincing, and identified five concrete operational, trust, and mobile usability gaps below.

### Technical & UX critiques raised and engineering actions taken

| # | Critique / Issue Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Power outage drill looked like an unexplained cyber lockout:** In `power_loss_lookalike`, both Witness Nodes reported backup power, yet the console went Red and started the Lockout Playbook without explaining why an outage still leaves the screen untrusted or prioritizing a power check first. | Added the `all_nodes_backup_power` flag in `hydrowitness/engine/trust.py`, a top-priority `check_mains_power` check in `hydrowitness/engine/next_check.py`, an explicit `"Likely power outage (screen untrusted)"` Red verdict explaining why a disagreeing screen remains untrusted until site power is confirmed, and an `"Outage check first"` callout at the top of the Lockout Playbook (`hydrowitness/static/index.html`). |
| 2 | **Homepage hardware claims conflicted with stale `docs/LIMITATIONS.md`:** `LIMITATIONS.md` (L1/L2) still stated every number was from simulation with no recorded real-pump test while the homepage reported EVT-01 hardware metrics without per-metric provenance tags. | Updated L1, L2, L3, L11, L14, L23, and L25 in `docs/LIMITATIONS.md` (preserving prior history per register policy) to separate completed EVT-01 bench hardware and physical drawdown tests from open industrial municipal trials, and added explicit provenance badges (`Bench hardware`, `Physical rig`, `Public benchmark`, `Simulated`) to every metric in the homepage `.stat-strip` (`tools/site_src/index.html`). |
| 3 | **Closed valve drill said "Nothing needs checking" after 2 customer calls:** With 2 distinct customer low-pressure calls, trust stayed Green (3-caller Amber threshold) and Next Check still reported nothing needed checking. | Added `customers_watch` info cards (`hydrowitness/engine/trust.py`) and the `customer_calls_watch` Next Check advisory (`hydrowitness/engine/next_check.py`, mirrored in `site/demo/shim.js`) so 2 repeated low-pressure calls prompt the operator to inspect isolation valves and check a downstream pressure gauge while keeping the 3-caller Amber threshold intact. |
| 4 | **Negative tank level accepted and permanently chained into the SHA-256 log:** Typing a negative sight-glass value pushed the evidence score to Red and stayed in the append-only audit chain permanently. | Enforced physical bounds (`0 <= tank_level_ft <= tank_height_ft`, `0 <= gauge_psi <= 300`) in `HydroWitnessCore.validate_manual_reading` (`hydrowitness/service.py`), HTTP `422` validation in `hydrowitness/api.py` and `site/demo/shim.js`, plus inline range hints and a two-step large-jump confirmation guard (`>= max(5 ft, 25% of tank height)` or `>= 25 psi`) in `hydrowitness/static/index.html` before writing to the SHA-256 chain. |
| 5 | **Phone layout buried manual entry inside a nested scroll box:** On narrow mobile viewports, the embedded demo iframe required deep scrolling and `#enter` sat near the bottom. | Added a prominent mobile-primary `"Open full-screen console"` CTA above the embedded frame on `tools/site_src/demo.html` (synced in `site/assets/demo.js`), and reordered the narrow-screen grid in `hydrowitness/static/index.html` so `#enter` sits directly beneath `#verdict` and `#nextcheck` on screens under 980 px while preserving the 2-column desktop console. |

---

## Review 5: Small-Utility Adoption & Operator Value Framing (Mike Holcomb, Dec 17 & Dec 22, 2026)

- **Reviewer:** **Mike Holcomb** (OT/ICS Cybersecurity Practitioner)
- **Scope reviewed:** HydroWitness architecture, website, and small-utility deployment premise
- **Attribution / quoting permission:** **Explicit written permission granted** on Dec 22, 2026 (*"Feel free to use the feedback as you see fit. Good luck! Mike"*; personal email kept private)
- **Authorized verbatim assessment:**
  > *"This looks like a great project and it's really exciting to see how you've pulled all of this together! On the surface it sounds like something water system operators could leverage. Honestly most might not see the need, so many times you have to spend more time on helping operators understand why they should deploy the project in their environment, why it's important, and how it helps them ensure safety and availability of pushing safe water to customers."*
- **Additional outreach support:** Offered to forward HydroWitness to water-sector practitioners and OT/ICS cybersecurity colleagues.

### Adoption critiques raised and product actions taken

| # | Critique / Guidance Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Most small operators will not deploy for rare cyberattacks alone:** Advised spending more effort helping operators see why HydroWitness matters every day for ensuring safe, available drinking water delivery. | Built and shipped `PumpEnergyAndCycleMonitor` (`hydrowitness/engine/maintenance.py`, wired into `hydrowitness/service.py`, dashboard, and `tools/analyze_pilot_log.py`) so the exact same zero-wiring sensor delivers everyday pump runtime, rapid short-cycling, bearing-wear, and dead-head wasted-electricity alerts (5 to 12 month DOE/EIA payback) completely isolated from cyber trust. |
| 2 | **Lead with safe water availability and operator outcomes, not security jargon:** Recommended foregrounding why the tool matters to keeping clean water flowing to customers. | Rewrote the homepage hero, Product & Pricing ROI section, and pilot outreach copy (`tools/site_src/index.html`, `how-it-works.html`, `contact.html`) to lead with everyday water availability, pump energy savings, and preventing below-20-psi contamination and dry fire hydrants. |

---

## Review 6: Shared-Skid Cross-Talk & Forged Closed-Valve Hydraulics (Dec 23, 2026)

- **Reviewer:** **Postdoctoral Water Resources Researcher** (approved attribution label granted Dec 23, 2026; personal name and university kept private by preference)
- **Scope reviewed:** Technical preprint (`HYDROWITNESS_TECHNICAL_PREPRINT.pdf`), physical two-unit hardware transfer results (`results/measurements.md`), and closed-valve / hydraulic delivery verification logic
- **Attribution / quoting permission:** **Explicit written permission granted** on Dec 23, 2026 to cite as *"Postdoctoral Water Resources Researcher"* (no institutional endorsement implied)
- **Overall assessment (paraphrased):** Assessed the obtained results as impressive with no major flaws outside one sharp physical-station caveat regarding shared-skid neighbor-pump cross-talk and mechanical spin vs. hydraulic delivery under simultaneous SCADA flow forgery.

### Technical critiques raised and engineering actions taken

| # | Critique / Question Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Shared-skid neighbor-pump cross-talk:** Pointed out that a model trained on Unit 1 and scoring Unit 2 Running can behave like a general noise-and-vibration detector, so in a real multi-pump room an adjacent running pump on the same skid or header could excite both accelerometer and microphone channels simultaneously, bypassing the dual-channel veto. | Documented this exact multi-pump shared-skid cross-talk mode explicitly in `docs/LIMITATIONS.md` (L25), updated our field calibration procedure so each node learns its `STOPPED` noise floor while the adjacent duty pump is running, and logged a dedicated two-pump adjacent-skid cross-talk test as a mandatory field-pilot verification item. |
| 2 | **Closed valve or lost prime combined with forged normal SCADA flow:** Noted that verifying motor rotation does not prove water delivery when SCADA flow is simultaneously forged normal, and that the hydraulic delivery cross-check reads SCADA's own flow signal. | Clarified this exact boundary explicitly in `docs/LIMITATIONS.md` (L25): motor witnessing catches spoofed pump run states, while forged closed-valve delivery loss relies on tank-level mass balance (Rule 1 when tank telemetry is intact) or downstream customer low-pressure reports (2-caller valve inspection advisory + 3-caller Amber), with an optional independent clamp-on pressure/flow witness scoped for v2. |

---

## Review 7: Unmanned Utility Alerting, MDR Escalation & Steel Pump-Room LAN/PoE (Jeff Spinney, CISO, Water Watch Center — Dec 23, 2026)

- **Reviewer:** **Jeff Spinney**, CISO, Water Watch Center (60-minute live interactive demo walkthrough)
- **Scope reviewed:** Live interactive console (`hydrowitness.vercel.app/demo.html`), device self-protection model, unattended station alerting, MDR/SOC integration, power and pump-room wireless range, and 30 to 90 day shadow pilot Letter of Intent
- **Attribution / quoting permission:** **Explicit written permission granted** on Dec 23, 2026 (*"you are welcome to log this in your review record, you can use my name and title (CISO, Water Watch Center)"*; personal email kept private; technical review, not an endorsement)
- **Overall assessment (paraphrased):** Engaged across a full 60-minute technical walkthrough, requested our 1-page shadow pilot Letter of Intent, and provided four concrete rural-utility field deployment constraints below.

### Field deployment critiques raised and engineering actions taken

| # | Critique / Field Constraint Raised | Concrete Action / Spec Update in HydroWitness |
|---|---|---|
| 1 | **No human watches a SCADA screen 24/7 at small utilities:** Stressed that rural operators are not sitting in a control room and must receive active remote alerts without staring at a dashboard. | Foregrounded our self-hosted private push alert pipeline (`hydrowitness/alerts.py` + persistent outbox retry queue) and automatic unacknowledged-RED escalation directly in our deployment spec and operator documentation. |
| 2 | **MDR provider and multi-person escalation integration:** Asked whether alerts connect into Managed Detection and Response (MDR) centers or escalate to additional responders if the primary operator misses an alert. | Highlighted our standard RFC 5424 Syslog / ArcSight CEF exporter (`hydrowitness/export.py`) and shipped an HMAC-SHA256-signed HTTPS JSON `WebhookSink` (`hydrowitness/alerts.py`, `HYDROWITNESS_WEBHOOK_URL` / `HYDROWITNESS_WEBHOOK_SECRET`, verified in `tests/test_alert_outbox.py`) for direct 24/7 MDR/SOC ingestion alongside multi-step unacknowledged-RED escalation. |
| 3 | **Steel/concrete pump-room RF shielding & standard Ethernet over Wi-Fi/USB:** Warned that *"large electric pumps and motors, steel, concrete"* prevent Wi-Fi from working, noted extending USB over distance turns into a special problem, and recommended **standard Ethernet** because *"Ethernet is pervasive."* | Elevated **standard wired Ethernet (W5500) + active 802.3af PoE** to the primary production DVT-01 architecture (`how-it-works.html#wired`, 8-page `wiring.pdf` commissioning manual), keeping EVT-01 Wi-Fi + onboard flash backfill + signed BLE walk-by beacon for bench testing only. |
| 4 | **Plugged-in / PoE power instead of batteries & NRWA distribution reality:** Advised **not** using batteries (*"no, not battery, plugged in"*) since utility facilities *"generally have UPS systems for equipment and backup generators,"* and emphasized that small utilities *"won't talk to technology companies without somebody like us"* (sponsored by water associations). | Designed wired power around regulated 5 V DC and UPS-backed 802.3af PoE (`wiring.pdf` sheet 7 UPS runtime test log), and focused go-to-market distribution on Rural Water Associations and Water Watch Center rather than cold direct emails. |
| 5 | **Device self-protection and tamper resistance:** Probed how the Witness Node itself is protected from physical spoofing, packet forgery, or network compromise. | Documented the 5-layer defense summary: zero PLC wiring/write path (zero blast radius), per-device HMAC-SHA256 + monotonic anti-replay + TLS/mTLS, dual-channel vibration+acoustic anti-spoof (0/616 fooled), mains-sense/heartbeat tamper & outage detection with flash backfill, and LAN-only isolation + planned DVT-01 secure boot / flash encryption. |

---

## Operator Field Survey Log (Anonymous Responses Received — 6 Verified)

*Note: Optional follow-up email addresses submitted on Question 11 are kept strictly private outside this repository. Unverified spam/test submissions are excluded.*

### Response 1 — Utility Superintendent / Manager (Dec 12, 2026)
- **Role & system size:** Superintendent or manager · Over 10,000 residents (`19 tanks and 27 pumps throughout the system`)
- **SCADA outage backup:** Calls someone on site, checks local gauge/sight glass, Other; under 15 min drive time at 2 a.m.; 0 untrusted SCADA incidents in last 12 months.
- **False-alarm tolerance:** **`2 to 3` false alarms per month** would make them stop looking at a new monitoring tool (reinforcing HydroWitness's latching Trust Engine and 0/446 simulated false-alarm bar).
- **Adoption blocker at large utility:** *"We already have redundant monitors of different types for every pump."* (Validates focusing on small underserved rural systems rather than large 27-pump municipal utilities.)
- **Price & procurement authority:** Max willingness to pay at an already-redundant 27-pump utility: `Under $100` per box. Purchasing authority: *"I approve it. Over $10,000 needs multiple quotes, over $50,000 needs council approval."*

### Response 2 — Municipal Drinking Water & Wastewater Operator (Dec 12, 2026)
- **Role & system size:** Operator · Over 10,000 residents (WW plant with 18+ centrifugal pumps & 1.5 MG basin; **DW site with 1 submerged well pump, 2 centrifugal booster pumps, and a 750,000 gal above-ground storage tank** — matching HydroWitness's canonical 1-tank + 2-booster-pump station layout).
- **SCADA outage backup & reliability:** Walks to the tank / checks local gauge or sight glass; **`30 to 60 min`** drive time at 2 a.m.; reported **`3 to 5` times in the last 12 months** when SCADA or a remote screen showed data they did not trust!
- **False-alarm tolerance:** `4 to 10` per month before ignoring a tool.
- **Adoption blocker:** *"I don't see any downside beside cost of possible accompanying instrumentation."*
- **Price & procurement authority:** Max willingness to pay: **`$350 to $600` per box, one time** (above our $299 commercial target price and above the ~$280 hardware-only break-even point in `results/financial_model.md`). Approval: *"Our WW superintendent usually gives the go-ahead on purchases. Only requisitions above $15,000 need council approval for our municipality."*
- **Follow-up opt-in:** Voluntarily opted in to receive one written follow-up question (contact kept strictly private).

### Response 3 — Water Utility Engineer / Consultant (Dec 12, 2026)
- **Role & system size:** Engineer or consultant · Over 10,000 residents (`150` tanks/pumps).
- **SCADA outage backup:** Calls someone on site / checks local gauge or sight glass; `15 to 30 min` drive time at 2 a.m.; 0 untrusted SCADA incidents in last 12 months.
- **Adoption blocker & price:** *"Ease of install and reliability"*; max willingness to pay `Under $100` per box at 150-asset scale; approval authority: `"Myself"`.

### Response 4 — Small-Town Water Utility Operator (Dec 12, 2026)
- **Role & system size:** Operator · `3,301 to 10,000` residents (`1` storage tank/pump at largest site — directly matching HydroWitness V1's single-tank hydraulic clock scope).
- **SCADA outage backup & reliability:** Walks to the tank; **`Over an hour`** to physically reach the site at 2 a.m.; reported **`3 to 5` times in the last 12 months** when SCADA or a remote screen showed data they did not trust (second independent active operator reporting 3–5 untrusted incidents/yr).
- **False-alarm tolerance:** **`2 to 3` false alarms per month** breaks trust (matching Response 1's strict false-alarm bar).
- **Price & procurement authority:** Max one-time willingness to pay: **`$100 to $199` per box** (confirming price sensitivity at single-site small towns and supporting RWA bulk / grant-subsidized discounts below the $299 commercial list price). Approval: `"Purchasing"`.

### Response 5 — Small-Rural Water Utility Operator (Dec 12, 2026)
- **Role & system size:** Operator · **`500 to 3,300` residents** (`11` storage tanks / `11` pumps) — EPA small-rural community water system tier.
- **SCADA outage backup & reliability:** Walks to the tank; **`30 to 60 min`** drive time at 2 a.m.; 0 untrusted SCADA incidents in last 12 months.
- **False-alarm tolerance:** **`0` false alarms per month** tolerance (reinforcing HydroWitness's strict zero-false-alarm latching design).
- **Adoption pushback & price:** Stated *"Nothing. They already exist."* and selected `I would not buy it` — an important negative market signal showing we must clearly differentiate read-only external verification from wired PLC/RTU monitors.
- **Procurement authority:** **`"$1000 limit with no quote, manager/oro approval"`** — directly corroborating our `$1,000` municipal micro-purchase threshold audit (`docs/PROCUREMENT_THRESHOLDS.md`) and confirming a `$299/node` starter unit sits well under rural ORO no-quote spending authority.

### Response 6 — Regional Municipal Water SCADA Integrator (Dec 12, 2026)
- **Role & system size:** Engineer / SCADA Integrator supporting **`3,301 to 10,000`-resident municipal water systems across South Carolina** (*"I'm an integrator, so most of the ones in South Carolina"*).
- **SCADA outage backup & reliability:** Relies on local gauge or sight glass when SCADA is blank; **`Over an hour`** to reach critical tanks/pumps at 2 a.m.; reported **`More than 5` times in the last 12 months** when SCADA or a remote screen showed untrusted data.
- **Adoption blocker & price:** Primary blocker: **`"Money"`**; max one-time willingness to pay: **`Over $600` per box** (more than 2× our proposed `$299/node` commercial price).
- **Procurement authority:** **`"Treatment superintendent can approve up to $10k before going to city council"`** — aligning directly with Responses 1 & 2 (`$10k–$15k` direct superintendent spending authority).
- **Follow-up opt-in:** Voluntarily opted in for written engineering follow-up (corporate email kept strictly private outside this repository).

### Community Practitioner Feedback — Water Operators & Industrial PLC Integrators (`r/WaterTreatment` & `r/PLC`, Dec 12, 2026)
- **Key engineering & market insights from active water/wastewater operators and municipal PLC integrators:**
  1. **Zero-PLC-code-modification reality (`r/PLC`):** Experienced rural-water integrators warned that roughly 85% of legacy rural stations (SLC500 / MicroLogix / undocumented 2000s code) will **not** modify PLC ladder logic to enable Modbus or OPC UA. Integrators shared a proven field technique: **passive serial eavesdropping (RS-485/Modbus RTU wiretap with TX physically disconnected)**, which requires zero spare PLC ports, zero PLC edits, and enforces physical read-only isolation—alongside historian CSV exports, existing Modbus TCP/OPC UA gateways, and **DNP3** (increasingly standard on Micro800/SCADAPack cellular municipal lift stations). **Actions taken:** Implemented and unit-tested `hydrowitness/adapters/modbus_rtu_passive.py` (stdlib CRC-16 passive FC 1–4 reader) and `hydrowitness/adapters/dnp3_readonly.py` (stdlib IEEE 1815 CRC-16 passive `dnp3_passive` outstation-response decoder that decodes Group 1/30 points and hard-ignores all WRITE/SELECT/OPERATE control codes with zero TX path).
  2. **Rural competitor benchmark (`123SCADA`):** Multiple integrators flagged **`123SCADA`** as a widely installed low-cost rural cellular RTU (simple and inexpensive, though criticized by integrators for 1990s cell-only hardware, no Ethernet, no float types, locked database tags, and paid configuration changes). Added to `docs/COMPETITORS.md` and `how-it-works.html`.
  3. **Strict LAN-only / IT-handoff boundary:** Controls engineers emphasized keeping OT monitoring strictly **LAN-only with zero direct internet exposure**, handing any external connectivity strictly to utility IT—validating HydroWitness's local-first, zero-cloud design (`docs/THREAT_MODEL.md`, L12).
  4. **PLC I/O exhaustion & rural wastewater lift-station gap (`r/WaterTreatment`):** Operators confirmed small towns frequently lack spare PLC I/O inputs and budget for PLC upgrades, and noted rural **wastewater lift stations** (pop. 250–2,000) often have minimal SCADA beyond basic alarm dialers and 2–3×/week manual checks.
  5. **User-adjustable bearing-wear vibration drift bands, hydraulic delivery check, passive walk-by BLE & dry-well mounting:** Operators recommended a **user-configurable vibration drift alarm band** (e.g., 5–10% shift over a 1-week runtime baseline) routed as a **non-urgent preventive-maintenance ticket** (kept strictly separate from Red cyber-lockout alerts), plus **battery/UPS backup during power outages** and a flow-switch / discharge-pressure check for mechanical disconnects (sheared coupling / stuck check valve). **Actions taken:** Built and wired `hydrowitness/engine/maintenance.py` (`VibrationDriftMonitor` with 5–25% per-pump user bands + post-rebuild baseline reset, plus automatic continuous `check_hydraulic_delivery` cross-checking inside `HydroWitnessCore.evaluate()` strictly isolated from cyber trust lights). In response to operator feedback that physical tap-to-read NFC is impractical in wet, messy pump rooms with full hands, implemented `firmware/witness_node/hw_beacon.h` and `hydrowitness/adapters/ble_walkby.py` (non-connectable, 26-byte HMAC-SHA256-authenticated passive BLE walk-by beacon for 20–30 ft hands-free status pull at $0 extra ESP32 hardware cost), and explicitly scoped V1 clamp-on mounting to **dry-well / above-grade booster, transfer, and wellhead motors**.
  6. **Architecture clarity fixes shipped immediately:** In direct response to operator critiques, we redesigned the site to a crisp technical-spec layout (`index.html`, `technology.html`) stating the separate read-only host topology, 1 kHz / 16 kHz DSP method, hydrostatic-head PSI calculation (clarifying vibration never measures PSI), and air-bound/closed-valve motor limit (L25) up front.

---

### Still open under audit item 43
- Full line-by-line independent code, OT threat-model, and FMEA audit (additional university water-cybersecurity & ICS researchers contacted across Waves 1–4; follow-ups scheduled Dec 15–17).
- Direct small-rural (`<3,300` population) water operator interviews and signed letters of support (active outreach to 76 delivered rural water association, circuit rider, RCAP, EFC, academic, and water-facility contacts in `docs/industry/OUTREACH_LOG.csv`).
