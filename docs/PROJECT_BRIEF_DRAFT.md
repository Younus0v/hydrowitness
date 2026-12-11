# HydroWitness — Conrad Challenge Innovation Brief (Draft)

*Category: Cyber-Technology & Security | Team: Static Head Labs | Target word count: ~2,150 words (Conrad Challenge cap: 3,000 words).*
*Every metric below is verified directly against committed results in `github.com/Younus0v/hydrowitness`. Items marked `[TEAM]` or `[HARDWARE DEC 20–27]` must be filled in before submission on Jan 5, 2027. Never claim any unrecorded test as complete.*

---

## 1. Elevator Pitch

**When the screen lies, the pipes still tell the truth.** HydroWitness is a read-only cyber-physical "second opinion" for small water utilities serving under 3,300 people — the 81%–84% of US community water systems that lack dedicated cybersecurity staff or federal risk-assessment mandates. A low-cost, clamp-on **Witness Node** (ESP32 + accelerometer + I2S microphone) listens to each pump's vibration and sound from outside the housing, completely air-gapped from the plant's PLC and SCADA network. A local read-only server cross-checks what SCADA claims, what the pump physically does, and what the operator observes, displaying a plain-language **Green / Amber / Red trust light** alongside a **Time-to-Trouble hydraulic clock** estimating minutes until critical-point water pressure drops below 20 psi. Because HydroWitness never sends commands back to plant equipment, it cannot introduce new control-loop risk, while giving a lone rural operator minutes-to-hours of warning when a cyberattack or PLC fault freezes, replays, or forges the control screen.

---

## 2. Team

Static Head Labs is a two-student team competing in the Cyber-Technology & Security category:

- **`[TEAM: Younus Full Name]` (Team Lead & Software/Cybersecurity Architecture — `[School, Jeddah]`):** `[TEAM: 2–3 sentences on personal motivation, leading the Python trust/hydraulic engine, security architecture, BATADAL & EPANET validation, CI pipeline, and website.]`
- **`[TEAM: Arnat Full Name]` (Hardware Engineering & Business Validation — `[School, City/Country]`):** `[TEAM: 2–3 sentences on building and testing the Witness Node hardware, sourcing components, real-pump validation, and operator/business research.]`
- **Adult Coach:** `[TEAM: Coach Full Name, role/affiliation.]`

`[TEAM: 2 sentences on how you formed, why rural water cybersecurity matters to both of you, and how you split software/security vs. hardware/field validation.]`

---

## 3. The Problem

Small community water systems are critical infrastructure running with razor-thin resources. Across more than **148,000 U.S. public water systems** — including roughly **51,000 community water systems** serving **~328 million Americans** year-round (EPA SDWIS) — over 92% serve 10,000 or fewer people and **81%–84% (~41,000–43,000 utilities, protecting tens of millions of residents)** serve 3,300 or fewer, falling below America's Water Infrastructure Act (AWIA) Section 2013 requirements for formal Risk and Resilience Assessments. One pump-station monitor protects an entire town. In May 2024, the EPA reported that over 70% of water systems inspected since September 2023 violated basic Safe Drinking Water Act security requirements.

Recent hydraulic and PLC-level cyberattacks demonstrate that small utilities are actively targeted:
- **Aliquippa, Pennsylvania (Nov 2023):** Threat actors disabled a Unitronics PLC at a water booster pump station, forcing the utility offline into manual operations.
- **Muleshoe, Texas (Jan 2024):** A cyber intrusion caused a municipal storage tank to overflow.
- **Two small Colorado utilities (Aug 2026):** Attackers disabled remote access and alarms and altered pumping cycles at utilities serving fewer than 200 residents each.

In these small plants, one or two operators rely on a single SCADA HMI and basic high/low threshold alarms. Those alarms **believe whatever the screen says**. If an attacker compromises a PLC or HMI to freeze readings, replay yesterday's telemetry, or forge a "pump running" indicator while pumps are secretly turned off (MITRE ATT&CK for ICS: *Manipulation of View* T0832, *Reporting Message* T1692.002, *Alarm Suppression* T0878), threshold alarms stay silent until customers lose pressure or a tank overflows. Worse, once operators realize SCADA cannot be trusted, they have no reliable way to estimate how long the elevated tank can maintain safe positive pressure (>20 psi to prevent backflow contamination) while they switch to manual control.

*(Scope boundary stated clearly up front: HydroWitness monitors pumps, tank levels, and hydraulic consistency. It does **not** monitor water chemistry or chemical dosing such as the 2021 Oldsmar, FL sodium hydroxide incident.)*

---

## 4. The Innovation

HydroWitness solves the "lying screen" problem through **physical-layer cross-verification combined with conservative hydraulic time-to-trouble estimation**, engineered specifically for small utilities with zero IT staff:

1. **Out-of-Band Physical Witness Node:** Clamped mechanically to the outside of a pump housing with a hose clamp (zero electrical taps into motor starters, PLCs, or plant Ethernet), the ESP32 node samples 3-axis vibration (genuine MPU6050 at 1 kHz) and acoustic spectra (GY-SPH0645LM4H I2S microphone at 16 kHz). Both channels extract 15 lightweight spectral/mains-hum features and classify `RUNNING` vs. `STOPPED` locally after a one-button on-device calibration. A report is counted at full weight only when **both** vibration and sound agree, preventing single-channel acoustic or shaker spoofing.
2. **Defense-in-Depth Telemetry & Cryptography:** Every node message is authenticated with per-device **HMAC-SHA256**, monotonic boot and sequence counters, strict clock-skew rejection, and signed challenge-nonce timestamping immune to unauthenticated NTP spoofing. Transport supports **TLS/mTLS** with a full key-rotation and revocation lifecycle (`tools/node_keys.py`, `docs/TLS_AND_KEYS.md`), and a 128-slot local ring buffer preserves signed events during network outages for authenticated backfill (`POST /api/node/backfill`). On the server, role-based access control (`viewer`, `operator`, `admin`), brute-force lockout, rate limiting, and a **SHA-256 hash-chained evidence log** with automatic external anchoring (`anchor_sink`) and Syslog/CEF incident export resist log tampering.
3. **Read-Only Multi-Source Trust Engine & Seven Consistency Rules:** SCADA values enter strictly one-way (read-only Modbus TCP, OPC UA, historian CSV adapters, or optional one-way UDP/serial receiver for hardware data diodes). Seven deterministic rules check tank mass balance, pump-flow-tank agreement, static head vs. pressure, physical rate plausibility, command-response, learned quiet-time freezing, and exact multi-tag and partial-channel replay. Disagreements from SCADA rules, physical Witness Nodes, customer low-pressure calls, and operator gauge checks are weighted into a **Green / Amber / Red** state. Red **latches** permanently until a verified operator acknowledges and a clean period passes.
4. **Adaptive Time-to-Trouble Hydraulic Clock:** Using tank geometry, elevation head, friction margin, and a safe 2 ft default survey-uncertainty allowance (`setup_uncertainty_ft`), HydroWitness computes both **expected-case** and **worst-case** minutes until the critical customer falls below 20 psi — crediting zero inflow until a physical witness confirms water is moving, and dynamically tightening worst-case bounds if observed drawdown exceeds configured peak demand.
5. **Lockout Playbook & Private Alerting:** When trust turns Amber or Red, the dashboard switches to a plain-language Lockout Playbook telling the operator the single highest-value physical check to perform next, while queueing alerts to a private, token-protected `ntfy` channel with outage backoff and unacknowledged-RED escalation.

**What is novel:** We do not claim a new anomaly-detection algorithm. Our contribution is an integrated, open, sub-$200-target cyber-physical verification system tailored to small water utilities — uniting a non-intrusive dual-channel pump witness, latching operator trust state, tamper-evident incident logging, and an adaptive Time-to-Trouble countdown in one read-only package (`docs/NOVELTY.md`).

---

## 5. Impact and Benefits

- **Public Health & Safe Pressure Protection:** Keeping distribution pressure above 20 psi prevents back-siphonage and bacterial intrusion into drinking water mains. Even when SCADA is completely dark or compromised, the Time-to-Trouble clock tells a rural operator whether they have 40 minutes or 11 hours to start a backup pump, haul a generator, or issue a boil-water notice.
- **Zero Control-Loop Risk:** Read-only architecture by construction — HydroWitness holds no write credentials, exposes no actuation code, and supports hardware unidirectional transport (`docs/DATA_DIODE_SETUP.md`), eliminating the risk that a security add-on could itself disrupt water delivery.
- **Actionable Cybersecurity for Underserved Utilities:** Aligns with NIST CSF 2.0, MITRE ATT&CK for ICS (covering 10 key view-manipulation, reporting-forgery, and alarm-suppression techniques in `docs/COMPLIANCE_MAPPING.md`), and complements EPA/CISA Top 8 Cyber Actions by closing the gap those hygiene steps leave open: verifying whether operational screens are telling the truth.

---

## 6. Development Progress & Honest Validation

All software, firmware, validation scripts, and exact 95% confidence intervals are public and reproducible via `python3 tools/verify_all.py` (**599 automated tests** across Python, EPANET, Hypothesis property fuzzing, and portable C++ firmware, plus automated `ruff`, `bandit`, and `pip-audit` scans on every push in GitHub Actions CI across Linux, Windows, and macOS).

### Verified Software, Benchmark, and Live-Service Results
1. **Hydraulic Clock vs. EPANET (Validation V1):** Tested across **310 randomized tank-and-pipe systems** using WNTR/EPANET Hazen-Williams hydraulics (`results/v1_wntr_validation.md`). Inside stated assumptions, worst-case predictions were unsafe in **0 of 200 systems** (95% CI: 0.0%–1.8%). Under extreme demand stress (1.3×–2.0× configured peak), static worst-case failed in 8 of 40 cases; adding adaptive drawdown tracking cut unsafe stress cases from 12 to **3 of 40** (95% CI: 1.6%–20.4%) with 5-minute tank readings.
2. **Attack Detection vs. Plain Alarm Panel (`results/evaluation.md`):** Across **210 simulated no-operator attack runs** (7 scenarios — including dual-pump two-witness corroboration reaching Red in 20 s without an operator — across 3 distinct small-utility plant profiles: elevated tower, rapid-cycling small tank, and ground storage + booster station), HydroWitness warned in **210 of 210 runs** (95% CI: 98.3%–100%), compared to **60 of 210** (28.6%) for a plain threshold alarm panel and **120 of 210** (57.1%) with a generous flat-line rule. Across **446 simulated healthy site-days**, HydroWitness raised **0 false amber and 0 false red alarms** (95% upper bound: <1 per 121 site-days), and all **4,320 of 4,320** scored attack countdown checkpoints held without promising more time than truth.
3. **External Public Benchmark — BATADAL (`results/batadal.md`):** Evaluated HydroWitness's SCADA-only consistency rules on all three official BATADAL C-Town CSVs (Taormina et al., 2018; 15,027 hourly records, 14 attacks, SHA-256 checksums recorded, calibrated strictly on normal `dataset03`, held-out `test` untouched). Result: **0 false alarms across 365 clean days**; HydroWitness rules alone caught **6 of 7** dev attacks (`S = 0.622`, 1 FP / 3,685 h) and **5 of 7** held-out test attacks (`S = 0.625`, 1 FP / 1,682 h); paired with standard tank/pressure threshold alarms (as deployed), it caught **7 of 7** on both splits (**`S = 0.816` dev, `S = 0.766` held-out test**, cutting concealed replay detection delay by 20–82 hours). Importantly, BATADAL uncovered a real blind spot in Rule 7 (partial-channel tank-level replays evading joint-tuple checks), which we fixed and guarded with regression tests — and the 3 SCADA-only misses (coordinated noisy multi-channel replay in Attack 4 and truthful unauthorized pump starts in Attacks 10–11) independently demonstrate why physical Witness Nodes matter.
4. **Live Private Alerting Verification (`results/ntfy_live.md`):** Verified end-to-end against a real private `ntfy v2.38.4` server (`--auth-default-access=deny-all`): unauthenticated (`403`) and wrong-token (`401`) rejections, verbatim AMBER/RED cache readback, unacknowledged-RED escalation, and a real process stop/restart outage with automatic delayed retry (`tests/test_ntfy_delivery.py` passed 7/7 with 0 skips).
5. **Bug Discovery Through Testing:** Automated Hypothesis fuzzing found and fixed two real crashes (`OverflowError` on extreme levels; HTTP 500 on malformed UTF-8); the long false-alarm study caught and fixed a small-tank pump-stop false-amber bug; synthetic physical-spoofing tests (`results/spoof_eval.md`) confirmed 0% false-green under single-channel speaker or shaker attacks.

### Current Hardware Status & Open Limits (Stated Transparently)
- **Witness Node Firmware:** Compiles for ESP32 (core 3.3.12), passes 49 host C++ tests bit-for-bit against the Python DSP reference, and booted on a real ESP32 board (4 bench sessions in `measurements/`).
- **Pending Hardware Milestone (`[HARDWARE DEC 20–27]`):** No recorded real-pump dataset exists yet. Genuine MPU6050 (`WHO_AM_I = 0x68`) and GY-SPH0645LM4H microphone parts are being assembled to complete Stage 7–9 bench logs, real acoustic verification, full on-device calibration, hardware TLS verification, and 2-pump evaluation under our pre-registered pass protocol (`docs/PUMP_TEST_PROTOCOL.md`). `[HARDWARE DEC 20–27: Replace this line with measured 2-pump held-out accuracy, calibration verdict, and live V4 drill timing once recorded.]`
- Every remaining limitation is logged openly in `docs/LIMITATIONS.md` and `docs/VALIDATION_MATRIX.md`.

---

## 7. Market Analysis

- **Target Segment:** More than **148,000 U.S. public water systems** serve ~90% of Americans, including roughly **51,000 community water systems** serving **~328 million residents** year-round (EPA SDWIS). Of those community systems, **~81%–84% (~41,000–43,000 utilities)** serve ≤3,300 people — protecting tens of millions of rural and small-town residents — and fall outside mandatory federal AWIA cybersecurity assessments. Each deployed monitor protects an entire pump-fed community, and larger multi-station systems can deploy one box per pump station. Our initial beachhead is small systems using pumped elevated or ground storage tanks (1–3 pumps per station), where a single SCADA compromise can drain storage unnoticed. *(We intentionally do not quote unsupported top-down TAM figures because the exact fraction with pumped storage and buyer willingness-to-pay require operator validation.)*
- **Municipal Purchasing Reality (`docs/PROCUREMENT_THRESHOLDS.md`):** We audited five real US municipal and water-district purchasing policies (Voluntown CT, Clinton NY, San Lorenzo Valley Water District CA, Town of Georgia VT, and Town of Bedford NY). Across all five, micro-purchase / purchaser-discretion limits range from **$1,000 to $5,000** (and up to $10,000 routine purchases), meaning a $199 single-node trial — or a $597 three-pump station — sits cleanly below formal competitive-bidding thresholds.
- **Customer Discovery & External Engineering Review Status:** Outreach sent Dec 10–11, 2026 to 14 small-water rural associations, RCAP technical-assistance specialists, university Environmental Finance Centers, and OT security practitioners (with live anonymous 10-question Google Form), plus 16 university and water-research contacts (28 of 30 delivered, 2 bounced). On Dec 11, 2026, a Water Distribution Systems Analysis Subject Matter Expert (anonymous by request; no institutional endorsement) provided a written technical critique of our Time-to-Trouble validation (`docs/industry/EXTERNAL_REVIEWS.md`), leading directly to our expanded Methods documentation (`results/v1_wntr_validation.md`) and explicit single-tank/single-zone scope boundary (`docs/LIMITATIONS.md` L24). `[TEAM: Update with operator survey response counts, rural water association replies, WNTR User Community listing status, and letters of support collected before Jan 5 submission.]`

---

## 8. Competitive Landscape

Small utilities today face an unserved gap between enterprise OT platforms and blind alarm dialers (`docs/COMPETITORS.md`):

| Solution Class | Examples | What They Do | Gap for Small Utilities |
|---|---|---|---|
| **Enterprise OT Network Monitors** | Dragos (Community Defense Program), Claroty (CTD/xDome), Nozomi Guardian | Passive deep-packet inspection, asset inventory, vulnerability tracking | Quote-based enterprise pricing or utility-supplied server hardware + SPAN/tap setup and IT staff; watch network traffic, not physical pump truth |
| **Level-0 Physical Monitors** | SIGA SigaGuard | Monitors raw electrical PLC-to-sensor signals | Enterprise quote-based pricing; requires wiring inside live control cabinets + industrial DAQ |
| **Hardware Data Diodes** | Waterfall Security | Hardware-enforced unidirectional gateway | Enterprise cost; transports data safely but performs no detection or hydraulic countdown |
| **Cellular Alarm Dialers** | Sensaphone Sentinel Pro ($1,616.95 + $299.40/yr), RACO | Calls/texts when wired inputs cross limits | High upfront cost + annual fee; no SCADA cross-check, no replay detection, no Time-to-Trouble clock |
| **Cheap CTs / Vibration Pucks** | Split-core current switches (~$15–$40) | Detect motor current or vibration | Raw binary signal only — no cryptographic signing, consistency rules, trust engine, or hydraulic clock |
| **Free Federal Guidance** | EPA/CISA Top 8 Actions, CISA Vulnerability Scanning | Hygiene guidance & internet-facing scans | Essential baseline, but does not verify whether internal SCADA screens are lying |

**HydroWitness's Position:** Complements EPA/CISA basics at ~1/8th the upfront cost of a Sensaphone dialer, installs externally in minutes without opening a control cabinet, and adds the Time-to-Trouble countdown and tamper-evident trust layer missing from standalone sensors.

---

## 9. Business Model

HydroWitness uses an **open-core commercial model** (`docs/LICENSING.md`):
1. **Free Open-Source Core (Apache 2.0):** Server software, dashboard, consistency rules, hydraulic clock, and firmware remain open so small utilities and state regulators can audit every line of security code and self-host at zero software cost.
2. **Pre-Built, Calibrated Witness Node Hardware ($199/node target — untested):** Most rural water operators do not solder ESP32s or drill IP65 enclosures. Utilities buy ready-to-clamp, factory-tested, pre-provisioned Witness Nodes.
3. **Optional Recurring Services (planned, unbuilt, untested):**
   - **Hosted Relay & Alerting ($360/site/yr target):** Managed private `ntfy` alerting, encrypted external log-anchor storage, and remote firmware security updates for utilities without an on-site IT admin.
   - **Rural Water Association Fleet Plan ($2,500/yr target):** Bulk node discount, circuit-rider training kits, and multi-utility drill templates distributed through state NRWA affiliates.

---

## 10. Financials & Next Steps

Our reproducible 3-year financial model (`tools/financial_model.py`, `results/financial_model.md`) labels every input explicitly as `SOURCED`, `ASSUMPTION`, or `NEEDS BUYER INPUT`:
- **Startup Capital Needed:** **$9,500** (`$1,500` prototypes & test pumps + `$5,000` FCC/UL pre-certified module testing lab quote + `$3,000` provisional patent filing & entity setup).
- **Target Unit Economics (`docs/UNIT_ECONOMICS.md`):** Loaded target COGS of **$100/node** (`$40` parts at ~100 units + `$35` PCB assembly & IP65/NEMA 4X enclosure + `$25` shipping & Year-1 support), leaving **$93.03 gross margin/node** at $199 after 3% payment fees. `[HARDWARE DEC 20–27: Plug in real RadioMart.kz prototype receipts and supplier quotes here.]`
- **Honest 3-Year Base-Case Projection (5 → 25 → 100 sites, 2 nodes/site, 25% hosting attach, 0 → 1 → 3 associations):** Year 1 revenue `$2,440` (net `-$3,458`), Year 2 `$12,710` (net `-$3,346`), Year 3 `$46,350` (net `+$710`, cumulative cash `-$15,595`).
- **Key Financial Insight:** At $199/node with $150 CAC and $9,500 startup capital, one-time hardware alone does **not** reach cumulative break-even in Year 3 (breaking even on hardware alone requires ~$280/node, or higher recurring hosting/association attach). Testing willingness-to-pay between `$199` and `$349` is directly embedded in our operator survey (`docs/industry/SURVEY.md` Question 9).

### Next Critical Milestones
1. **Dec 20–27, 2026 (Hardware Gate):** Complete genuine MPU6050 (`0x68`) + GY-SPH0645LM4H bench tests, real-pump 2-pump dataset (`training/measure.py report`), on-device calibration, hardware TLS verification, and live attack-detection video.
2. **Dec 2026 – Jan 2027 (Validation & IP):** Collect operator survey responses, rural water association feedback, and external technical review; finalize decision on filing our drafted provisional patent (`docs/PROVISIONAL_PATENT_DRAFT.md`).
3. **Q1–Q2 2027 (Shadow-Mode Pilot & v2 Hardware):** Run a 30-day read-only shadow-mode pilot with a partner small utility, measure real plant false-alarm rate and tank drawdown accuracy, and fabricate the custom IP65 v2 PCB (`docs/HARDWARE_V2_SPEC.md`) with hardware mains-sense backup power.

---

## Appendix: 3–5 Minute Innovation Video Outline (Shot List)

*Total target length: ~3:45 (strictly within 3–5 minutes). Show ONLY real footage and verified numbers.*

1. **0:00–0:30 — Hook & Problem (Younus):** Lead with Aliquippa, Muleshoe, and Colorado small-utility attacks + EPA's >70% compliance gap. Core line: *"Small water plants run on one SCADA screen — and when that screen lies, threshold alarms stay silent."*
2. **0:30–1:15 — How HydroWitness Works (Younus + diagram/dashboard):** Show the read-only architecture: clamp-on Witness Node outside the pump (never touching control wiring) → 7 consistency rules + latching Green/Amber/Red Trust Engine + Time-to-Trouble clock + tamper-evident log.
3. **1:15–2:30 — Live Physical Hardware Demo (Arnat + Younus):** Show the genuine MPU6050 + GY-SPH0645LM4H Witness Node clamped onto a real water pump. Pump running → SCADA agrees → **Green**. Then inject a forged "pump running" SCADA status while shutting the pump off → Witness Node hears/feels pump stop → signed HTTPS alert hits live dashboard → **Amber/Red** + Time-to-Trouble countdown + Lockout Playbook + private `ntfy` alert!
4. **2:30–3:15 — Evidence & Honest Limits (Younus):** Show verified results on screen: 310 EPANET systems (0/200 unsafe), 120/120 vs 40/120 alarm panel, public **BATADAL** benchmark (0 FP in 365 clean days, 7/7 held-out `S=0.766` paired with alarms, Rule-7 fix), real-pump held-out score, and state open limits cleanly (chemistry out of scope; utility pilot next).
5. **3:15–3:45 — Commercial Path & Close (Both):** Show the $199 micro-purchase fit across 5 real US town policies, open-core business model, and close with the tagline: *"HydroWitness — when the screen lies, the pipes still tell the truth."*
