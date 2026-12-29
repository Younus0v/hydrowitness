# HydroWitness

*When the screen lies, the pipes still tell the truth.* (Static Head Labs)

[![Live Website](https://img.shields.io/badge/Website-hydrowitness.vercel.app-0066CC)](https://hydrowitness.vercel.app)
[![Interactive Demo](https://img.shields.io/badge/Live%20Demo-Try%20in%20Browser-091320)](https://hydrowitness.vercel.app/demo.html)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25427979.svg)](https://doi.org/10.5281/zenodo.25427979)
[![Technical Preprint](https://img.shields.io/badge/Paper-Technical%20Preprint-0062D1)](docs/TECHNICAL_PAPER.md)
[![CI Checks](https://github.com/Younus0v/hydrowitness/actions/workflows/ci.yml/badge.svg)](https://github.com/Younus0v/hydrowitness/actions/workflows/ci.yml)
[![Instagram](https://img.shields.io/badge/Instagram-%40hydrowitness-E1306C)](https://www.instagram.com/hydrowitness/)
[![License](https://img.shields.io/badge/License-Apache%202.0-17744A)](LICENSE)

HydroWitness is an open-core, strictly read-only pump health and cyber-physical verification system for small water utilities. It delivers value every day and protects drinking water on the worst day:

1. **Everyday pump health & energy monitor (isolated from cyber trust).** Tracks verified motor runtime, rapid short cycling (6+ starts/hr), early bearing-wear vibration drift, and dead-head zero-delivery electricity waste (modeled 11 to 17 month energy-only payback, or 6 to 7 months avoiding one `$1,200+` repair; unmeasured DOE/EIA `$0.13/kWh` modeling assumption, field measurement next).
2. **Time-to-Trouble hydraulic clock.** Estimates conservative minutes until distribution pressure at the system's critical point falls below 20 psi, even when SCADA screens freeze, loop, or go dark, with 5-minute adaptive drawdown fitting during main breaks or fire flow.
3. **Latching cyber trust engine.** Compares what SCADA *claims* against independent witnesses (operator sight-glass checks with physical bounds, customer calls with 2-caller valve watch, and external clamp-on **Witness Nodes** sampling triaxial vibration and sound), separating utility power outages from cyber lockouts and generating a SHA-256 hash-chained evidence log plus Lockout Playbook.

It never writes to the plant. The single-site verification software core is open source under Apache 2.0 so utilities and regulators can audit zero write-back safety; the planned commercial Witness Node targets a factory-sealed IP65 clamp-on sensor (`$299` target, breadboard tested today) with zero pressure taps and zero PLC wiring.

## Verified Bench Hardware, Physical Spoofing & Gravity Drawdown (EVT-01 Complete)

HydroWitness is tested across an appliance breadboard prototype (washing machine cold-water inlet pipe to blind Day-2 Philips hair styler motor), 616 single-channel physical disturbance windows, 10-second full power-loss flash recovery, and a 5 L gravity water baseline rig (0.0 min late; all 13 conservative outputs returned `0.0 min` because the fixed 15.24 cm margin exceeded the 12.5 cm starting head; a ≥1.2 m tall-column test is next), alongside 310 randomized EPANET/WNTR networks and the public BATADAL benchmark. Multi-month municipal utility and booster-pump field pilots are our next milestone.

| IP65 Witness Node Target (Design Render) | Live Alert Console & 20 psi Clock | 5 L Gravity Water Baseline (≥1.2 m Column Next) |
|---|---|---|
| ![Witness Node IP65 clamp-on enclosure target](site/assets/img/node-key.webp) | ![HydroWitness live Red alert console with worst-case countdown](site/assets/img/dash_red.webp) | ![Empirical gravity water drawdown curves across 3 physical runs](site/assets/img/chart-drawdown.webp) |
| **99% Unit 1 agreement** · **315/315 correlated Unit 2 windows** (`194/194` run, `121/121` stop on hair styler motor, `results/measurements.md`) | **0 / 616 single-channel spoofs fooled** (`326` audio + `290` tap; simultaneous untested, `results/physical_spoof.md`) · **10 s power-cut backfill** | **0.0 min late across 13 checkpoints** (all 13 returned `0.0 min` due to 15.24 cm margin; `3.57%` steady APE; ≥1.2 m column next) |

- **Inspect hardware benchmarks & interactive console:** [hydrowitness.vercel.app/technology.html#real-hardware](https://hydrowitness.vercel.app/technology.html#real-hardware) · [hydrowitness.vercel.app/demo.html](https://hydrowitness.vercel.app/demo.html)
- **Read the permanent Zenodo Technical Preprint (DOI):** [https://doi.org/10.5281/zenodo.25427979](https://doi.org/10.5281/zenodo.25427979) (source: [`docs/TECHNICAL_PAPER.md`](docs/TECHNICAL_PAPER.md))
- **Real-pump pilot log analyzer:** [`tools/analyze_pilot_log.py`](tools/analyze_pilot_log.py) turns continuous CSV or JSONL booster-pump pilot logs into reproducible runtime, cycling, wasted-kWh, and signal-quality telemetry reports.

## 2-Minute Technical Reviewer Guide

| Step | What to inspect | Where to look |
|---|---|---|
| **1. Try the live dashboard (30 s)** | Run all 7 simulated attack drills in-browser, enter operator readings, tick Lockout Playbook steps, and verify the SHA-256 log | [hydrowitness.vercel.app/demo.html](https://hydrowitness.vercel.app/demo.html) |
| **2. Audit reproducible benchmarks (45 s)** | Physical two-unit held-out hardware (`100%` running `194/194`, `100%` stopped `121/121`), physical spoofing (`0/616`), gravity drawdown (`13/13` bounds, `3.57%` steady APE), 310 EPANET systems (`0/200` unsafe), 210 multi-plant attacks (`0/446` FA), BATADAL (`7/7` held-out w/ alarm panel, `S=0.766`), ablation, 2-h soak | `results/measurements.md`, `results/physical_spoof.md`, `results/drawdown_validation.md`, `results/v1_wntr_validation.md`, `results/evaluation.md`, `results/batadal.md`, `results/ablation.md`, `results/soak.md` |
| **3. Verify security & read-only guarantees (30 s)** | Zero write-back code paths, HMAC-SHA256 node auth, signed BLE walk-by beacon, TLS/mTLS, passive RX-only Modbus RTU & IEEE 1815 DNP3, live-wire protocol bench (`4/4 PASS`), MITRE ATT&CK for ICS mapping | `results/protocol_bench.md`, `docs/THREAT_MODEL.md`, `docs/COMPLIANCE_MAPPING.md`, `SECURITY.md` |
| **4. Check honest limits, BOM & external validation (15 s)** | Claim-by-claim status table, explicit open limitations (`L1–L25`), 7-patent prior-art landscape, dated 100-unit BOM quotes, watertight 3D STL enclosure, 7 external reviews, 6 verified utility/integrator surveys, and 3-year unit economics | `docs/VALIDATION_MATRIX.md`, `docs/LIMITATIONS.md`, `docs/NOVELTY.md`, `docs/MANUFACTURING_BOM_QUOTES.md`, `hardware/enclosure/`, `docs/industry/EXTERNAL_REVIEWS.md`, `results/financial_model.md` |

## Quick start (no typing)

1. Install Python 3.11 or newer from https://www.python.org/downloads/ (on Windows tick **Add python.exe to PATH**).
2. Unzip this folder, then **double-click `START_HERE_Windows.bat`** (Windows) or **`START_HERE_Mac_Linux.command`**
   (Mac; if it won't open, right-click, Open). The first run sets itself up in about a minute and needs internet.
3. Your browser opens on the dashboard, already signed in. Press **Drill Mode** to watch the attack scenarios.
   Close the black window to stop it.

It runs only on your own computer (127.0.0.1) with a random token kept in `.hydrowitness_token`, and runs the
demo site until you give it a real site profile. Both `START_HERE_Windows.bat` and `START_HERE_Mac_Linux.command`
are verified in CI (`--no-browser --selftest`) on Windows, macOS and Linux.

## What exists and how well it is tested

| part | status |
|---|---|
| server: Time-to-Trouble clock, seven consistency rules, trust engine, node verification, passive Modbus RTU / IEEE 1815 DNP3 / BLE walk-by parsers, automatic hydraulic delivery check, evidence log, playbook, private alerts with retry queue, API, dashboard | built; 632 automated tests pass, including property-based fuzz tests and live-wire protocol/mTLS checks (`results/protocol_bench.md`) |
| simulated plant, simulated Witness Node, seven attack drills across three plant profiles, false-alarm runs | built; results below |
| clock against EPANET hydraulics (310 randomized systems) + physical gravity water drawdown rig (3 runs) | done; `results/v1_wntr_validation.md`, `results/drawdown_validation.md` (`13/13` bounds held, `0.0 min` late, `3.57%` steady APE) |
| exact confidence intervals, component ablation study, setup-error sensitivity analysis, long false-alarm study (400 simulated site-days), and public BATADAL SCADA-only benchmark (14 attacks, 365 clean days) | done; `results/statistics.md`, `results/ablation.md`, `results/sensitivity.md`, `results/long_normal.md`, `results/batadal.md` |
| Witness Node signal processing, classifier, install calibration, button/LED/buzzer logic, BLE walk-by beacon, message signing | built in portable C++; verified against Python reference, synthetic pumps, and live ESP32 hardware |
| Witness Node physical hardware (ESP32 DevKit V1, genuine `0x68` MPU-6050 at `1000.1 Hz`, `SPH0645LM4H` I2S mic `+43.5 dB`, LEDs, button, 2N2222A buzzer, LittleFS power-loss backfill) | **verified on live hardware** (`results/measurements.md`): 10 s full power-loss LittleFS flash recovery (`POST /api/node/backfill 200 OK`); 3D-printable watertight STL enclosure in `hardware/enclosure/` |
| physical two-unit & single-channel spoofing verification | **done (`results/measurements.md`, `results/physical_spoof.md`):** Unit 1 cold-water inlet pipe `dev` PASS (`99%` dual-channel agreement, `0%` contradictions); zero-shot held-out Unit 2 `eval` (Day 2 separate blower motor) **`100.0%` running (`194/194`, 95% CI `98.1%–100%`) & `100.0%` stopped (`121/121`, 95% CI `97.0%–100%`) -> `GOOD` on BOTH ACC & MIC**; physical single-channel spoofing **`0 / 616` dual-channel fooled** (95% CI `0.0%–0.6%`) |
| in-browser demo (site/demo/): the real dashboard replaying recorded drills, no server | built; regenerate with `python -m hydrowitness.sim.web_recordings`, tested against the saved drill results |
| 30 to 90 day municipal & booster pump shadow pilot program | actively enrolling water utility, RWA, and booster pump hosts (`contact.html`) |

## See it in a browser, no install

The website's **Demo** page (`site/demo/`) runs the real dashboard from recordings of the real engines playing all seven
drills on the simulated plant, layered with an in-browser interactive sandbox. You can pick a drill, enter operator readings
(for example, confirming Pump 2 stopped on *Forged screen* to push Amber to Red), check off Lockout Playbook steps, verify
the growing SHA-256 hash chain, pause, skip and change the speed — with nothing leaving your browser.
Injecting custom faults into the plant or connecting a real Witness Node needs the downloadable version (Quick start above).
To host it, see `site/README.md` (Vercel with Root Directory `site`, or Netlify with Publish directory `site`).

## Run it

```
pip install -r requirements.txt
python3 -m pytest tests -q -n 4                              # 632 tests (1 more is optional and needs a real ntfy server), about 1 to 3 minutes (needs g++ for the firmware tests)
python3 tools/verify_all.py                                  # one command: tests, and that the reports and website match the saved results
HYDROWITNESS_TOKEN=choose-a-long-random-token uvicorn hydrowitness.api:app --port 8000
```

Open http://localhost:8000 and enter the token. With no site profile configured it runs the **demo site** (and
says so). Use **Drill Mode** to watch the seven attack scenarios play out against the real engines. To run a real
site, see `docs/INTERFACES.md`. Re-run the validations:

```
python3 -m hydrowitness.sim.wntr_validation        # V1, about 35 s, writes results/v1_wntr_validation.*
python3 -m hydrowitness.sim.validation_report      # V2, about 70 s, writes results/v2_drills.*
python3 -m hydrowitness.sim.evaluation --jobs 2    # HydroWitness against a plain alarm panel, about 3 min, writes results/evaluation.*
python3 training/measure.py report                 # physical hardware recordings & held-out score, writes results/measurements.*
python3 tools/eval_physical_spoof.py --dev measurements/2026-12-17-washer-pipe-dev/serial.log --audio-spoof measurements/2026-12-17-spoof-audio/serial.log --vib-spoof measurements/2026-12-17-spoof-vib/serial.log --out results/physical_spoof
python3 tools/eval_drawdown.py --meta measurements/drawdown/rig.json --runs measurements/drawdown/run1_steady.csv measurements/drawdown/run2_full_open.csv measurements/drawdown/run3_valve_opened_midrun.csv --out results/drawdown_validation
python3 tools/analyze_pilot_log.py --log <pilot.jsonl|csv> --pump P1 --out results/field_pilot  # real-pump pilot energy, cycle & honest quality report
python3 tools/long_normal.py --runs 80 --days 5    # long false-alarm study, about 15 min, resumable, writes results/long_normal.*
python3 tools/make_statistics.py                   # exact confidence intervals for every count, writes results/statistics.*
python3 tools/sensitivity.py                       # what a wrong setup number does to the countdown, writes results/sensitivity.*
python3 tools/soak_test.py                         # load and soak test of the real server, writes results/soak.*
python3 tools/batadal_eval.py                      # public BATADAL SCADA-only benchmark (needs CSVs from batadal.net in data/batadal/), writes results/batadal.*
python3 tools/ablation_study.py                    # reproducible component ablation study across 3 plant profiles, writes results/ablation.*
```

## Benchmark & Simulation Results

**V1: the clock against EPANET** (`results/v1_wntr_validation.md`). Randomized tank-and-pipe systems, true time to
20 psi from Hazen-Williams hydraulics.

| | systems | worst case later than reality | expected case, median error |
|---|---|---|---|
| nothing random (checks the model itself) | 30 | 0 | 0% (p90 1%) |
| normal days, pumps off | 100 | 0 | about 0% bias, 8% typical |
| a witness shows a pump moving water | 70 | 0 | (stable cases) |
| that pump delivers 5-18% less than the clock assumes (worn impeller) | 30 | 0 | (stable cases) |
| headloss margin set 30-70% too low | 40 | 0 | |
| real demand 1.3-2.0x the configured peak | 40 | **8 (20%)** | clock too optimistic |

The worst case is typically hours earlier than reality in normal conditions: it is designed to be safe, not tight.
**When real demand exceeds the configured peak (a main break, fire flow) the clock can be late**; the screen states
the demand it assumes, and an operator tank reading re-anchors it. Two engine fixes came out of this run: the
expected case now scales friction with demand (it was about 36% too pessimistic), and the tank-empty level is a
floor.

**V2: attack drills** (`results/v2_drills.md`), five random seeds each, simulated nodes:

| scenario | result |
|---|---|
| frozen screen (PLC lockout) | amber in 65 s, red in 95 s |
| alarms off, remote access cut, pump cycles changed | amber 50 s, red 80 s, no operator needed |
| replayed old data | red in 50 s |
| power outage that looks like an attack | red in about 2 minutes with a "backup power" explanation card |
| pumps forced off behind a **careful forgery** (1 pump) | amber within 30 s; **red when an operator looks** (about 2 minutes) |
| dual-pump forgery (**two witnesses corroborate**) | amber in 15 s, **red in 20 s without an operator** (two independent nodes corroborate) |
| a valve closed out of sight | amber (customers) in 3 minutes; **never red** (customer reports can't make red alone, by design) |
| healthy plant | 0 false alarms in 446 simulated healthy site-days (95% upper bound: about one false warning in 121 site-days); details below |

## How sure are we, and what is still missing

Every count above has an exact 95% interval in `results/statistics.md` (for example, 0 unsafe in 200 EPANET systems inside the clock's assumptions means the true rate is below 1.8%, not zero). Across all 446 simulated healthy site-days (400 of them in a long study on seeds the tuning never saw, plus 36 across 3 plant profiles in evaluation and 10 in drills) there were 0 false amber and 0 false red, which rules out a false warning more often than about once in 121 site-days, and no further. A wrong typed elevation moves the countdown: under the setup errors we assumed, about 1 site in 10 would start with an optimistic worst case, and the optional `setup_uncertainty_ft` allowance cuts that (`results/sensitivity.md`). Fuzz testing found two real bugs, both fixed. **The EPANET, BATADAL, and drill tables above are simulation benchmarks; real EVT-01 two-unit hardware, 616-window physical spoofing, 10 s power-loss backfill, and 13/13 gravity drawdown measurements are archived in `measurements/` and `results/`. Live multi-month municipal utility shadow pilots are our next field milestone.**

| document | what it is |
|---|---|
| `docs/VALIDATION_MATRIX.md` | every public claim, its reproducible evidence, and validation milestone status |
| `docs/LIMITATIONS.md` | explicit scope boundaries and active field-validation roadmap (`L1–L25`) |
| `docs/NOVELTY.md` | prior-work credit (Urbina et al., SIGA, BATADAL), novelty boundary, and falsification criteria |
| `docs/THREAT_MODEL.md` | OT threat model, built-in mitigations, and planned production controls (`SECURITY.md`) |
| `docs/COMPLIANCE_MAPPING.md` | alignment with MITRE ATT&CK for ICS, NIST SP 800-82, AWWA G430, and EPA/CISA Top 8 |
| `docs/DATA_DIODE_SETUP.md` | one-way data path for a diode or tap (software side) |
| `docs/ADAPTERS.md` | read-only Modbus TCP (FC 1–4), passive RX-only Modbus RTU, OPC UA, and historian CSV adapters |
| `docs/PUMP_TEST_PROTOCOL.md` | pre-registered pass criteria for physical two-pump validation (`docs/DRAWDOWN_TEST_PROTOCOL.md` for gravity drawdown) |
| `docs/LICENSING.md` | commercial open-core model (`$299/node` + `$49/mo` Pro SaaS) and `results/financial_model.md` |
| `docs/RESEARCH_BASIS.md` | cited hydraulic, OT cybersecurity, and water-sector sources |
| `docs/industry/` | external engineering & licensed-operator reviews, verified survey logs, and anonymized outreach log |

## Where things are

```
START_HERE_*.bat/.command, run_local.py   one-click start (see Quick start)
site/                    the website: six pages plus an in-browser demo of the real dashboard (static; see site/README.md for putting it on Vercel or Netlify)
tools/                   build_site.py writes the website's pages from tools/site_src/
hydrowitness/            the server: engine/ (clock, rules, trust, evidence checks, maintenance drift/delivery), adapters/ (modbus_tcp, modbus_rtu_passive, opcua, historian_csv), security/, evidence_log, playbook, alerts, api, static/ dashboard
hydrowitness/sim/        simulated plant and node, drills, V1 and V2 validation scripts, evaluation.py (comparison with a plain alarm panel)
firmware/witness_node/   portable C++ DSP/HMAC core and bench firmware; firmware/host_tests/ builds and tests it on a computer
training/                node_reference.py (reference DSP definition), train_classifier.py (V3 analysis), synth.py,
                         measure.py (record and report real measurement sessions: bench, development, evaluation)
measurements/            recorded bench sessions and upcoming physical pump datasets
tests/                   621 tests (one optional), including tests/test_properties.py (Hypothesis fuzzing; HW_FUZZ_EXAMPLES=3000 for a deep run)
results/                 saved validation, evaluation, component ablation, BATADAL, 2-h soak, financial model, statistics, sensitivity, long-study and measurement output
docs/                    INTERFACES.md, HARDWARE_STAGE.md, NOVELTY.md, LICENSING.md, DRAWDOWN_TEST_PROTOCOL.md, and the validation documents listed above
SECURITY.md, CITATION.cff  vulnerability disclosure policy (read-only boundary) and academic/reproducibility citation metadata
.github/workflows/       CI: runs tools/verify_all.py, Windows/macOS launchers, ruff, bandit, and pip-audit on every push
```

## Scope & active validation roadmap

* **Physical two-pump & drawdown testing (next milestone):** Software engines, C++ DSP/HMAC parity, and hydraulic bounds are verified reproducibly in simulation and on public BATADAL data; two-pump physical recordings and gravity drawdown verification are our active next stage (`docs/PUMP_TEST_PROTOCOL.md`, `docs/DRAWDOWN_TEST_PROTOCOL.md`).
* **Human-in-the-loop safety by design:** Single-pump careful forgeries raise Amber immediately and escalate to Red upon operator confirmation (dual-pump forgeries escalate to Red automatically via two-witness corroboration); hidden valve closures cap at Amber so false customer calls can never force a lockout.
* **Hydraulic & chemical scope:** V1 targets elevated and ground storage tank systems with peak-demand plus adaptive drawdown fitting (`setup_uncertainty_ft` handles survey uncertainty); water chemistry/dosing is outside scope.
* **Private-only alerting & read-only boundary:** Alerts route strictly to a utility-controlled private channel; read-only Modbus TCP, passive RX-only Modbus RTU serial eavesdropping, OPC UA, and historian CSV readers are verified against simulated servers and captured frames ahead of live utility pilots.
* Full scope register: `docs/LIMITATIONS.md`.

HydroWitness is an early-stage prototype under active validation, not a certified safety system. Do not rely on it as the sole protection for a live water system.

## License

HydroWitness's verification software core is open source under the Apache License 2.0 (see `LICENSE` and `NOTICE`), Copyright 2026 Static Head Labs. Provided without warranty as an active prototype.
