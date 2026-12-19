# HydroWitness: Out-of-Band Dual-Channel Cyber-Physical Verification and Adaptive Hydraulic Time-to-Trouble for Small Drinking-Water Utilities

**Authors:** Younus Abdulkadir (Al-Etehaad International School, Jeddah, Saudi Arabia) and Arnat Dauletuly (Nazarbayev Intellectual School, Karaganda, Kazakhstan)  
**Faculty Advisor / Supervision:** Kaiyrzhan Karibayev (NIS Karaganda, Kazakhstan)  
**Affiliation:** Static Head Labs  
**Repository & Reproducible Artifacts (Apache-2.0 Core):** `https://github.com/Younus0v/hydrowitness`  
**Live Interactive Sandbox:** `https://hydrowitness.vercel.app/demo.html`  
**Date:** December 19, 2026 (Technical Preprint v1.0)

---

## Abstract

Small community drinking-water utilities serving 3,300 or fewer residents comprise over 81% of U.S. community water systems yet operate without dedicated cybersecurity staff, federal AWIA Section 2013 assessment mandates, or calibrated hydraulic digital twins. When cyber adversaries freeze, replay, or forge a utility's single Supervisory Control and Data Acquisition (SCADA) screen while shutting off booster pumps, conventional threshold alarm panels remain silent until distribution pressure collapses below safe 20 psi limits. We present **HydroWitness**, an open-core, strictly read-only cyber-physical verification and hydraulic resilience architecture built for small storage-tank water systems. HydroWitness pairs an external clamp-on **Witness Node** (ESP32, 1 kHz 3-axis accelerometer, 16 kHz I2S MEMS microphone, zero PLC wiring) with seven deterministic SCADA consistency rules, a freshness-weighted latching Green/Amber/Red trust engine, an append-only SHA-256 hash-chained evidence log, and an adaptive **Time-to-Trouble** hydraulic clock. Across 310 randomized EPANET/WNTR networks, worst-case clock predictions produced 0/200 unsafe failures inside assumptions (95% CI 0.0%–1.8%), while adaptive ordinary-least-squares (OLS) drawdown fitting reduced extreme demand-stress failures by 75% (from 12/40 to 3/40). Across 210 multi-plant no-operator attack runs, HydroWitness warned in 210/210 (100%) versus 60/210 (28.6%) for a threshold alarm panel, with 0 false warnings over 446 simulated healthy site-days. On the public BATADAL C-Town benchmark (SCADA rules only, strict split separation), HydroWitness achieved 0 false positives across 365 clean days and caught 7/7 unseen held-out attacks paired with threshold alarms (S = 0.766, 98.6% precision, 8 h median latency). On physical hardware, a Witness Node trained strictly on Unit 1 (cold-water inlet pipe) achieved **100.0% zero-shot held-out accuracy** on Unit 2 (194/194 running, 95% CI 98.1%–100.0%; 121/121 stopped, 95% CI 97.0%–100.0% on both accelerometer and microphone), **0/616** single-channel physical spoofs fooled (95% CI 0.0%–0.6%), verified 10-second full power-loss LittleFS flash backfill, and **13/13** worst-case hydraulic bounds held (0.0 min late; 3.57% steady median APE) on a 5 L physical gravity drawdown rig.

---

## 1. Introduction & Threat Model

Drinking water for approximately 328 million U.S. residents flows through more than 148,000 public water systems, including roughly 51,000 community water systems (CWS) [1]. Over 81% of CWS serve 3,300 or fewer residents and are staffed by one or two licensed operators overseeing legacy programmable logic controllers (PLCs) and a single SCADA display. In May 2024, the U.S. Environmental Protection Agency reported that more than 70% of inspected drinking-water systems failed baseline Safe Drinking Water Act cybersecurity standards [2]. Recent operational-technology (OT) incidents—including booster-station PLC manipulation in Aliquippa, Pennsylvania (Nov 2023) [3], a storage-tank overflow linked to cyber intrusion in Muleshoe, Texas (Jan 2024) [4], and alarm/remote-access disruption with altered pump cycling at two Colorado utilities (Aug 2026) [5]—demonstrate active targeting of physical water distribution assets.

Our threat model focuses on **manipulation-of-view and reporting-forgery attacks** (MITRE ATT&CK for ICS T0832, T1692.002, T0878, T0829, T0830 [6]): an adversary compromises the SCADA host, historian, RTU, or PLC telemetry path to freeze displays, replay prior recordings, or forge "pump running" indications while stopping pumps. Two operational questions arise immediately at 2:00 a.m.: (1) *Can the control screen still be trusted?* and (2) *How many minutes remain before the highest or farthest customer loses safe 20 psi pressure (risking back-siphonage contamination and lost fire flow)?*

**Explicit Scope Boundary:** HydroWitness monitors pump/hydraulic integrity on storage-tank systems. Water-chemistry dosing attacks (such as Oldsmar, Florida, 2021 [7]) are outside our sensing modality and stated explicitly as out of scope (`docs/LIMITATIONS.md`).

---

## 2. System Architecture & Strictly Read-Only Design

HydroWitness is strictly **read-only by construction**: no code path in the Python server, protocol adapters, web UI, or ESP32 firmware can issue control writes, coils, setpoints, or actuator commands to plant equipment.

### 2.1 Out-of-Band Physical Witness Node
An ESP32 DevKit V1 samples 3-axis vibration via a genuine MPU-6050 (`WHO_AM_I = 0x68`, 1 kHz, 100 kHz I2C powered from 5 V `VIN` into its onboard 3.3 V LDO regulator to isolate Wi-Fi radio transients) and acoustic pressure via an I2S MEMS microphone (`SPH0645LM4H`, 16 kHz, left slot). Every 0.512 s epoch, portable on-device C++ DSP (`firmware/witness_node/hw_core.h`, parity-verified against Python to `10^-5 dB` across 49 C++ unit tests) extracts 15 log-bandpower and mains-harmonic features per channel. A single-button, 4-minute local calibration fits per-channel regularized linear discriminants stored in flash NVS; raw audio never leaves the board.

- **Dual-Channel Consensus Veto:** Full witness weight (`2.0`) applies only when **both** accelerometer and microphone independently classify `RUNNING` or `STOPPED`. Single-channel disagreement immediately vetoes the epoch to `UNKNOWN`, defeating audio-replay and mechanical-tapping single-channel spoofs.
- **Cryptographic Telemetry & Offline Resilience:** Reports carry per-device **HMAC-SHA256**, monotonic `(boot, seq)` anti-replay counters, 60 s clock-skew enforcement, signed challenge-nonce timing (immune to NTP spoofing), optional **TLS 1.2+ mTLS**, and a 128-slot LittleFS offline ring buffer that drains via `POST /api/node/backfill` after power or network outages.
- **Passive BLE Walk-By Beacon & Open Enclosure:** To support operators with gloved or dirty hands, `firmware/witness_node/hw_beacon.h` broadcasts a 26-byte non-connectable BLE manufacturer advertisement authenticated by a 64-bit truncated HMAC-SHA256 (`hydrowitness/adapters/ble_walkby.py`). Parametric OpenSCAD and watertight STL enclosure files (`witness_node_base.stl` 692 tris / 51.29 cm^3; `witness_node_lid.stl` 672 tris / 38.22 cm^3) are verified in CI.

### 2.2 Strictly Read-Only Protocol Readers & Seven Consistency Rules
HydroWitness ingests SCADA telemetry through strictly read-only adapters (`hydrowitness/adapters/`):
1. **Modbus TCP (`modbus_tcp.py`):** Implements Function Codes 1–4 only and refuses any write FC before transmitting a byte.
2. **Passive RX-Only Modbus RTU (`modbus_rtu_passive.py`):** Built for legacy rural PLCs without ladder-logic edits; validates CRC-16 on an RX-only RS-485 tap (TX physically disconnected) and drops all write FCs (5/6/15/16).
3. **Passive IEEE 1815 DNP3 (`dnp3_readonly.py`):** Spec-verified DNP3 CRC-16 frame parser decoding Group 1 Binary and Group 30 Analog points while hard-refusing all `WRITE`, `SELECT`, `OPERATE`, and `DIRECT_OPERATE` control codes.
4. **OPC UA (`opcua_adapter.py`), Historian CSV, and Unidirectional Diode.**

Telemetry feeds seven deterministic rules (`hydrowitness/engine/consistency.py`): (R1) tank mass balance, (R2) pump-flow-tank agreement, (R3) static-head level-pressure coupling, (R4) physically plausible fill/drain rates, (R5) command-response lag (with an 8 s grace window preventing startup false alarms), (R6) adaptive `QuietTimeLearner` frozen-reading detection, and (R7) exact k-gram joint and single-channel replay detection. Freshness-weighted disagreements compute `S = sum(w_i * f_i * c_i)` driving a latching **Green (<1.0) / Amber (>=1.0) / Red (>=3.0)** light beneath a persistent **Advisory only · read-only monitor** notice. An operator physical reading (`3.0`) or two corroborating Witness Nodes (`2.0 + 2.0`) reach Red automatically; customer calls (`0.5` each, >=3 distinct addresses, capped at `1.5`) can never force Red alone.

### 2.3 Isolated Preventive Maintenance & Hydraulic Delivery Cross-Check
Because motor vibration confirms mechanical rotation rather than guaranteed hydraulic delivery (e.g., sheared impeller or closed discharge valve), `hydrowitness/engine/maintenance.py` and `HydroWitnessCore._auto_hydraulic_delivery_check()` track user-adjustable 5%–25% running vibration drift and automatically raise a non-cyber `hydraulic_delivery_mismatch` advisory whenever a physically verified `RUNNING` pump (`confidence >= 0.70`, `>= 25 s`) reports `< 10%` rated flow while SCADA is `green`. Every maintenance advisory carries `affects_cyber_trust: false` and cannot alter cyber trust states.

---

## 3. Adaptive Time-to-Trouble Hydraulic Clock

Small utilities rarely possess calibrated EPANET models. HydroWitness computes the minimum safe tank water level needed to sustain pressure `P_min` (default `20 psi`) at the critical node elevation `z_crit` above tank floor `z_floor`:

```text
L_min = max(0,  z_crit + 2.31 * P_min + h_f - z_floor)
```

where `2.31 ft/psi` converts static pressure to freshwater head and `h_f` is distribution friction headloss. For a cylindrical tank of cross-sectional area `A`, remaining time at net outflow rate `Q_net` is:

```text
t_rem = (A * max(0, L_eff - L_min)) / Q_net
```

- **Worst-Case Mode:** Credits zero pump inflow unless an independent Witness Node or operator confirms running, deducts reading-age uncertainty and a configurable elevation survey allowance (`2 ft` default), and conservatively assumes peak demand `Q_peak`.
- **Adaptive Drawdown Fitting:** Under extreme demand spikes exceeding `Q_peak` (e.g., fire flow or main break), when >=5 minutes of falling tank readings arrive, the clock fits observed drawdown via ordinary least squares, estimates true outflow `Q_obs > Q_peak`, and scales Hazen-Williams friction headloss proportionally by `(Q_obs / Q_peak)^1.852`.

---

## 4. Reproducible Validation Results

All software, simulation, benchmark, and physical hardware scripts reproduce deterministically from the public repository (`python3 tools/verify_all.py`, 632 automated tests passing on CI, `ruff`/`bandit`/`pip-audit` clean).

### 4.1 Summary Validation Matrix

| Pillar | Scale / Dataset | Verified Result (Exact 95% CI) | Artifact |
|---|---|---|---|
| **V1 Hydraulic Clock vs. EPANET/WNTR** | 310 randomized 48-h networks [8, 9] | **0 / 200 unsafe** inside assumptions (0.0%–1.8%); adaptive OLS cuts 5-min extreme demand stress unsafe from **12/40 to 3/40** (1.6%–20.4%) | `results/v1_wntr_validation.md` |
| **V2 Multi-Plant Attacks & Ablation** | 210 no-operator runs (7 scenarios x 3 plants) | HydroWitness **210/210** warned (98.3%–100.0%) vs. plain panel **60/210** (28.6%) & flat-line **120/210** (57.1%); **0/446** healthy site-day false alarms (Poisson 95% UB 0.0083/day); `GRACE_S=0` causes 35 false alarms vs. 0 | `results/evaluation.md`, `results/ablation.md`, `results/statistics.md` |
| **BATADAL External Benchmark** | C-Town [10] (15,027 h, 14 attacks, SCADA-only) | **0 FP in 365 clean days**; fixing Rule 7 partial replay lifted dev detection **3/7 -> 6/7**; paired w/ threshold alarms: **7/7 dev (S=0.816)** & **7/7 held-out test (S=0.766, 98.6% prec, 51.8% rec, 8 h med TTD vs. 20 h panel, 0.18% FPR)** | `results/batadal.md` |
| **Setup-Error Sensitivity** | 4,000 Monte Carlo draws | Typical survey-error optimistic rate: **10.0%** (0 ft) -> **3.5%** (2 ft default) -> **1.0%** (4 ft) | `results/sensitivity.md` |
| **Live Protocols, mTLS, ntfy & 2-h Soak** | Real Modbus TCP, `asyncua` OPC UA, RTU, TLS 1.2+, `ntfy v2.38.4`, 2.0 h @ 1x/10x/20x | **4/4 live-wire protocol/mTLS checks PASS** (70 Modbus TCP packets, **0 write FCs**); **5/5 live `ntfy` PASS**; **56,457 HTTP 200, 0 errors**, flat RAM (61 -> 46 MB), intact SHA-256 chain | `results/protocol_bench.md`, `results/ntfy_live.md`, `results/soak.md` |
| **Two-Unit Physical Witness Node** | Unit 1 cold-water inlet pipe (`dev`) -> Unit 2 Day-2 blower motor (`eval`) | **Unit 2 zero-shot held-out:** ACC **194/194 running (100.0%, 98.1%–100.0%)** & **121/121 stopped (100.0%, 97.0%–100.0%)**; MIC **194/194 running (100.0%)** & **121/121 stopped (100.0%)** (`GOOD`, 999.7–1000.1 Hz, 0 I2C/mic errors); **10 s power-loss LittleFS backfill PASS** (`200 OK`) | `results/measurements.md` |
| **Physical Single-Channel Spoofing** | Calibrated ESP32 while unit physically OFF (60 s audio replay + 60 s pipe tapping) | **0 / 616 dual-channel fooled** (95% CI **0.0%–0.6%**), **0 live false `RUNNING`** (`326/326` audio-only & `290/290` vib-only vetoed `UNKNOWN`) | `results/physical_spoof.md` |
| **Physical Gravity Water Drawdown** | 5 L cylindrical tank rig (`D=13.5 cm`, `H=22.5 cm`, `0.7x16 cm` outlet, 3 runs) | **13 / 13 worst-case bounds held** (`0.0 min` max late, 95% CI **75.3%–100.0%**); **3.57%** Expected Median APE on steady drain (`0.37 L/min`), plus wide-open Torricelli decay (`1.25 L/min`, 3/3) and mid-run valve surge (4/4) | `results/drawdown_validation.md` |

### 4.2 Physical Hardware Discovery & Iteration Log
Real bench debugging revealed two hardware failure modes invisible in simulation: (1) an initial clone MPU-6050 (`WHO_AM_I = 0x72`) overran its FIFO at 3,177 Hz, resolved via boot-time auto-rate probing; and (2) powering a genuine `0x68` GY-521 module off the ESP32's shared 3.3 V rail caused Wi-Fi transmit bursts at 2.5 s post-boot to brown out the I2C bus. Isolating one wire at a time verified clean I2S microphone acquisition (`-70.8` to `-27.3 dBFS`, `+43.5 dB` dynamic range) and showed that moving the IMU breakout's `VCC` to 5 V `VIN` (feeding its onboard 3.3 V LDO) at 100 kHz locked sampling at 999.7–1000.1 Hz with zero I2C errors across 740+ continuous epochs.

### 4.3 Physical Gravity Drawdown Findings
Evaluating the unaltered production `compute_clock()` engine directly against raw metric measurements on a 5 L cylindrical gravity rig (`min_head = 8.0 cm`, `0.114 psi` scaled threshold) confirmed both core hydraulic properties:
- **Steady drain (`run1_steady.csv`, `0.37 L/min`):** Expected-case countdown tracked the true crossing (`288.67 s`) to **3.57% median APE**, while worst-case bounds held **6/6**.
- **Wide-open Torricelli surge (`run2_full_open.csv`, `1.25 L/min`, 3.4x typical flow) & mid-run valve opening (`run3_valve_opened_midrun.csv`):** Expected-case predictions assuming typical demand became 152%–232% optimistic when flow surged unexpectedly, whereas HydroWitness's worst-case bound held **3/3** and **4/4** checkpoints (`0.0 min` late)—empirically demonstrating why worst-case conservative bounds are mandatory during unannounced demand shifts.

---

## 5. Industry Validation, Prior Art & Open Limitations

- **External Reviews & Surveys (`docs/industry/EXTERNAL_REVIEWS.md`):** Three independent written reviews—a Water Distribution Systems Analysis SME, an independent OT cybersecurity reviewer, and a Licensed Municipal Water/Wastewater Operator ("LC")—plus six verified U.S. utility and regional SCADA integrator surveys confirmed 3 to >5 untrusted SCADA events/year, 30–60+ minute 2:00 a.m. response drives, `$1,000` rural micro-purchase caps, `$10,000–$15,000` superintendent authority, and willingness to pay up to `>$600/node` (validating our `$299/node` open-core commercial target, supported by dated 100-unit vendor BOM quotes of `$63.53–$79.96` in `docs/MANUFACTURING_BOM_QUOTES.md`).
- **Prior Art & Patent Landscape (`docs/NOVELTY.md`):** We explicitly credit Urbina et al. (ACM CCS 2016) [11], SIGA Level-0 electrical monitoring, and BATADAL [10], and mapped 7 published US patents (Augury predictive-vibration filings and water/SCADA cyber-physical filings) confirming our distinct open-core niche (external clamp-on zero-PLC-wiring dual-channel witness + latching SCADA trust + zero-digital-twin Time-to-Trouble clock for small utilities).
- **Open Limitations (`docs/LIMITATIONS.md`):** (1) Physical hardware validation used residential/bench motors and a 5 L gravity tank rather than a multi-month municipal pump station; (2) live protocol adapters were verified against local standards-compliant servers/frames rather than a live municipal utility PLC; (3) Time-to-Trouble v1 models single-tank/single-zone gravity storage systems; (4) correlated consecutive 0.512 s windows make true multi-day uncertainty wider than independent Clopper-Pearson intervals; (5) chemical dosing and coordinated dual-channel physical spoofing remain outside v1 guarantees.

---

## 6. Reproducibility & References

```bash
pip install -r requirements.txt
python3 tools/verify_all.py
python3 training/measure.py report
python3 tools/eval_physical_spoof.py --dev measurements/2026-12-17-washer-pipe-dev/serial.log \
    --audio-spoof measurements/2026-12-17-spoof-audio/serial.log \
    --vib-spoof measurements/2026-12-17-spoof-vib/serial.log --out results/physical_spoof
python3 tools/eval_drawdown.py --meta measurements/drawdown/rig.json \
    --runs measurements/drawdown/run1_steady.csv measurements/drawdown/run2_full_open.csv \
    measurements/drawdown/run3_valve_opened_midrun.csv --out results/drawdown_validation
```

1. U.S. Environmental Protection Agency (EPA). (2024). *Information about Public Water Systems*.
2. U.S. EPA / Nextgov. (2024, May). *Enforcement Alert: Drinking Water Systems Cybersecurity* (>70% inspection failure rate).
3. WaterWorld. (2023, Nov). *Aliquippa, Pennsylvania suffers cyberattack on booster station PLC*.
4. GovTech. (2024). *Overflowing water tank in Muleshoe, Texas linked to cyber attack*.
5. SecurityWeek. (2026, Sept). *Colorado water utilities hit by cyberattacks targeting OT systems*.
6. MITRE Corporation. (2026). *MITRE ATT&CK for Industrial Control Systems (ICS)*.
7. WaterWorld. (2021). *Hacker altered chemicals in Oldsmar, Florida water supply* (cited explicitly as out of scope).
8. Rossman, L. A. (2000). *EPANET 2 Users Manual* (EPA/600/R-00/057).
9. Klise, K. A., et al. (2017). *Water Network Tool for Resilience (WNTR) User Manual* (Sandia / U.S. EPA).
10. Taormina, R., Galelli, S., Tippenhauer, N. O., Salomons, E., & Ostfeld, A. (2018). *Battle of the Attack Detection Algorithms (BATADAL)*. Journal of Water Resources Planning and Management, 144(5).
11. Urbina, D. I., et al. (2016). *Limiting the Impact of Stealthy Attacks on Industrial Control Systems*. ACM CCS 2016.
12. National Institute of Standards and Technology (NIST). (2023). *SP 800-82 Rev. 3: Guide to OT Security*.
