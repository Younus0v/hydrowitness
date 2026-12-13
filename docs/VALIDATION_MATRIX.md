# Validation matrix: every claim, its evidence, and how far the evidence goes

Read this before quoting any number from the website, the brief or the video. If a claim you want to make is not here, or its status is not green, do not make it.

**Status words**

* **Supported in simulation**: a result exists that anyone can re-run (`python3 tools/verify_all.py --full`), on a simulated plant and simulated Witness Nodes. It does not show the same on a real plant.
* **Shown by tests**: automated tests check that the software does what the claim says.
* **Measured on the bench**: seen on real hardware on a desk, with no pump.
* **Reported, not recorded**: someone on the team says it happened; no data exists. We make no numeric claim from it.
* **Not tested**: nothing exists yet.

Intervals are exact 95% intervals from `results/statistics.md`. They cover sampling luck inside the simulation only.

## A. The countdown (Time-to-Trouble clock)

| # | claim | evidence | status | what it does not show |
|---|---|---|---|---|
| A1 | The worst-case countdown is not later than the true time, under the clock's stated assumptions | V1 against EPANET: 0 unsafe of 200 randomized systems inside the assumptions (95% interval 0.0% to 1.8%). `results/v1_wntr_validation.md`, `results/statistics.md` §1; externally reviewed Dec 11, 2026 (`docs/industry/EXTERNAL_REVIEWS.md`) | Supported in simulation | EPANET is itself a model. Single-tank/single-zone scope only (L24). Real tanks, valves and pipes have things we did not model |
| A2 | It can be late when real demand is far above the configured peak | 8 of 40 stressed systems (20%; 95% interval 9.1% to 35.6%) | Supported in simulation; **a stated limit, shown on screen**. With a tank reading every 5 minutes the adaptive worst case cuts unsafe cases from 12 to 3 of 40 (simulated readings; the 3 had under 5 minutes of history or a fall inside the noise) | How often real demand exceeds the peak at a real site; real tank-level noise |
| A3 | Across all simulated runs, the worst case was never later than the simulated truth | 0 of 4,320 scored checkpoints; 0 of 408 runs (95% interval 0.0% to 0.9%). Checkpoints in one run are correlated, so quote the run-level figure | Supported in simulation | Same as A1 |
| A4 | The expected-case countdown is close to the truth on normal days | V1: about 0% bias, 8% typical error with pumps off | Supported in simulation | Real demand patterns |
| A5 | Absurd or missing inputs never produce a nonsense estimate | Property tests: the estimate is always finite, never negative and never inverted; more water never means less time; higher demand never means more; an older reading never lengthens the worst case; a non-finite level is not a reading. Fuzzing found and fixed an OverflowError | Shown by tests | Inputs outside the test strategies |
| A6 | A wrong elevation or friction margin typed at setup shifts the countdown, and we know by how much | `results/sensitivity.md`: about 96 minutes per foot in the demo case; with the setup errors we assumed, about 10% of sites start with an optimistic worst case (95% interval 9.1% to 10.9%); a 2 ft allowance gives 3.5%, 4 ft gives 1.0% | Supported in simulation | **The error sizes are our assumptions, not measurements of how accurate real surveys are** |
| A7 | A real tank drawdown matches the countdown | Nothing | **Not tested** | Everything about real tanks |

## B. Detecting a lying screen

| # | claim | evidence | status | what it does not show |
|---|---|---|---|---|
| B1 | HydroWitness raises a warning on all seven simulated attack scenarios when no operator walks to the pump | 210 of 210 runs across 3 small-utility plant profiles (95% interval 98.3% to 100%). `results/statistics.md` §2 | Supported in simulation | Scripted attacks across 3 simulated plant profiles (10 seeds each); attacks we did not write are only tested in BATADAL (B8) |
| B2 | A plain alarm panel misses most of them | Panel: 60 of 210 (28.6%). With a flat-line rule: 120 of 210 (57.1%) | Supported in simulation | A real alarm panel may be set up differently; we gave it generous settings |
| B3 | A careful forgery of every SCADA value is caught as amber with one node, and red automatically when two independent witnesses corroborate or an operator looks | Single-pump forgery: 30 of 30 warned, 0 of 30 red without an operator (30/30 red with operator). Dual-pump forgery (two witnesses corroborate): 30 of 30 warned, 30 of 30 red without an operator (median 20 s) | Supported in simulation | Real node noise (the nodes' error rates are our assumptions) |
| B4 | A hidden valve closure is noticed by customers' reports, as amber only | 30 of 30 amber; never red, by design | Supported in simulation; **a stated limit** | |
| B5 | A jammed Witness Node does not make HydroWitness quietly green | 10 of 10 warned in each jamming condition | Supported in simulation | |
| B6 | Healthy plants do not produce false amber or red | **0 false amber, 0 false red in 446 simulated healthy site-days** (400 in a long study on seeds 1000 to 1079, plus 36 across 3 plant profiles in evaluation and 10 in drills). 95% upper bound 0.0083 per site-day combined (about one per 121 site-days) | Supported in simulation | **A real plant has noise, drift and equipment this simulation lacks.** A clean simulated run says the software does not invent trouble in our noise model. It cannot say a real plant would stay quiet |
| B7 | The seven consistency rules fire on what they should and stay quiet otherwise | Dedicated tests per rule; drills; property test that silent SCADA is never green | Shown by tests | |
| B8 | Detection works on public benchmark data (BATADAL, SCADA-only) | `results/batadal.md` (Taormina et al., 2018; 3 official CSVs with SHA-256 recorded): HydroWitness rules alone caught 6 of 7 dev attacks (S=0.622, 1 FP / 3,685 h) and 5 of 7 held-out test attacks (S=0.625, 1 FP / 1,682 h), with 0 FP across 365 clean days (`dataset03`); paired with a plain SCADA threshold panel, 7 of 7 on both splits (S=0.816 dev, S=0.766 test). Found and fixed a partial-channel tank-level replay blind spot in Rule 7 | Supported in simulation (external benchmark) | BATADAL is SCADA-only (no Witness Nodes, operator readings, command log, or demand meters) and is itself a simulation (C-Town); missed coordinated noisy multi-channel replay (Attack 4) and truthful unauthorized pump starts (Attacks 10–11) without threshold alarms |
| B9 | Every architectural layer (Witness Nodes, 7 consistency rules, 2nd node corroboration, 8 s grace window, dual-channel consensus) contributes non-redundant protection | `results/ablation.md` (210 no-operator runs + 30 jamming runs + 12 healthy site-days): removing Witness Nodes drops warnings 210/210 -> 150/210 and auto-Red 150/210 -> 44/210; removing rules drops auto-Red to 90/210 (and 0/10 jammed replay); removing 2nd node drops auto-Red to 120/210; removing 8 s grace triggers 35/35 false alarms on normal pump cycles vs. 0; removing dual-channel consensus leaks 1 healthy false alarm vs. 0 | Supported in simulation | Simulated plants and assumed `FakeNode` error rates; real-pump ablation requires recorded multi-pump datasets |

## C. The Witness Node

| # | claim | evidence | status | what it does not show |
|---|---|---|---|---|
| C1 | The node's signal processing matches a Python reference and recognises synthetic pumps | Portable C++ core and host tests against `training/node_reference.py` and synthetic pump signals; V3 gate (held-out time periods, worst fold 90% or better) | Shown by tests | Synthetic signals say nothing about how a real pump sounds |
| C2 | The firmware boots on a real ESP32 and the sensors answer | Four bench sessions in `measurements/` (boot, accelerometer probe, calibration start); accelerometer sampled at about 999 Hz with 0 overflows and 0 bus errors in the later sessions; button, LEDs and buzzer worked | Measured on the bench | No pump. No microphone with a sound source. Wi-Fi to the server not tested |
| C3 | **The node tells a running pump from a stopped one on a real pump** | A team member reports a trial on a pump owner's pump that worked and that the owner thanked them. **No data was kept.** | **Reported, not recorded.** The website says "reported, unrecorded" and gives no figure | Everything. This is the most important open item. `docs/PUMP_TEST_PROTOCOL.md` is the plan |
| C4 | A node message cannot be forged or replayed | HMAC-SHA256 per device, boot count and sequence, 60 s skew limit; tests of each | Shown by tests | A node secret can be read from a board in hand (no flash encryption): `docs/THREAT_MODEL.md` |
| C5 | Failures of the node are understood | Internal 22-row hardware FMEA (`docs/THREAT_MODEL.md`). Seen so far: clone accelerometer, FIFO overflow, calibration memory, all fixed | Measured on the bench (failures); our own judgement (ratings, not reviewed) | Field failures |

## D. The software as a product

| # | claim | evidence | status | what it does not show |
|---|---|---|---|---|
| D1 | The server does not crash on malformed or hostile input | Property-based fuzzing of 9 routes plus raw junk bodies: 150 examples per test by default, 2,500 in a deep run. Two real bugs found and fixed | Shown by tests | A determined attacker with more time and a better fuzzer |
| D2 | It stays responsive and leak-free over multi-hour load | `results/soak.md`: real server run for **2.0 continuous hours** (2,400 s each at 1x, 10x, 20x realistic rates on 12-CPU Windows 11): 56,457 HTTP `200 OK` responses, 0 HTTP 4xx/5xx errors, 5 transient keep-alive connection resets (0.0089%, 0 on Witness Nodes at 1x and 20x); 95th-percentile dashboard latency 9.5 ms (1x), 27.2 ms (10x), 80.4 ms (20x); flat server memory (61 MB start, 46 MB end, 77 MB peak — no leak); evidence log grew 10 kB and verified intact | Measured on one computer (2 h soak) | Tested on a 12-CPU Windows PC, not a low-power plant SBC/Raspberry Pi; real plant network jitter not tested |
| D3 | The evidence log is tamper-evident | Hash chain; tests that an edit, deletion or reordering breaks it and says where; verified after the soak run | Shown by tests | Replacing the whole log with no earlier head hash is not detected; anchoring is the utility's job |
| D4 | No known-vulnerable dependency; no high-severity static-analysis finding | `ruff check .`, `bandit -q -r hydrowitness -ll`, and `pip-audit -r requirements.txt` run automatically on every push in `.github/workflows/ci.yml` | Shown by tests (CI) | New vulnerabilities published between pushes; logic bugs static scanners do not catch |
| D5 | The website's numbers cannot drift from the saved results | `tools/build_site.py --check` and `tests/test_site.py` rebuild the pages from `results/*.json` | Shown by tests | |
| D6 | Alerts go only to a private channel, queue during outages, and escalate when unacknowledged | Verified live on 2026-12-10 against real `ntfy version 2.38.4` in `deny-all` private mode (`results/ntfy_live.md`): auth enforced (`403`/`401`), `tests/test_ntfy_delivery.py` passed 7/7 (0 skipped), AMBER/RED delivered and read back, real process stop/restart outage queued and delivered with delayed marker, RED escalation verified | Shown by tests (live private ntfy server) | Push delivery over public TLS to a phone app on a real cellular network |
| D7 | The one-click starters work on Windows, Mac and Linux | Verified on every push in `.github/workflows/ci.yml` (`windows-latest` runs `START_HERE_Windows.bat --no-browser --selftest`; `macos-latest` runs `START_HERE_Mac_Linux.command --no-browser --selftest`) | Shown by tests (CI) | Manual double-click on a fresh non-developer utility PC with corporate antivirus |
| D8 | It works with a real SCADA system | Read-only Modbus TCP, passive RX-only Modbus RTU serial eavesdropping, OPC UA, and historian CSV readers pass tests against simulated servers and captured frames (reads only, by construction). No real PLC, RS-485 bus, or SCADA product tested. DNP3 not built | **Not tested on a real system** | `docs/LIMITATIONS.md` L3; `docs/ADAPTERS.md` |

## E. The need and the market

| # | claim | evidence | status | what it does not show |
|---|---|---|---|---|
| E1 | Cyberattacks on small water systems are real | Aliquippa (Nov 2023), Muleshoe (Jan 2024), Colorado (Aug 2026), Oldsmar (2021); EPA's May 2024 alert: over 70% of systems inspected since Sept 2023 in violation of basic requirements. `docs/RESEARCH_BASIS.md` | Sourced | That HydroWitness would have helped in any of them |
| E2 | Smallest systems have no legal push to assess cyber risk | AWIA §2013 applies above 3,300 people | Sourced | |
| E3 | Operators and practitioners see operational value | Three independent external written reviews (`docs/industry/EXTERNAL_REVIEWS.md`: anonymous Water Distribution Systems Analysis SME, university cybersecurity center director, and authorized review from Licensed Municipal Water/Wastewater Operator "LC"), 6 verified utility & regional SCADA integrator survey responses (3 reporting 3 to >5 untrusted SCADA incidents/yr, 30 min to >1 hr 2 a.m. drives, $1k ORO to $10k–$15k superintendent approval, WTP up to >$600/box), plus municipal PLC integrator reviews and 75+ logged outreach touches (`docs/industry/OUTREACH_LOG.csv`) | **Partly tested** (external reviews + 6 verified surveys logged; signed utility letters and live pilot deployments still **Not tested**) | Small non-random sample; no paid utility pilot or signed letter of support yet |
| E4 | A utility will pilot it | None has signed a pilot agreement yet | **Not tested** | |
| E5 | Prices and market size | Open 3-year model (`results/financial_model.md`) with labelled `SOURCED` / `ASSUMPTION` / `NEEDS BUYER INPUT` inputs; municipal micro-purchase audit (`docs/PROCUREMENT_THRESHOLDS.md`); early survey WTP signals ($100–$199 small town, $350–$600 municipal, >$600 integrator) | **Not tested** (no paid sales). Say "proposed target", never "result" | Actual paid conversion rate and board-house manufacturing quotes |

## How to use this table in the Innovation Brief and the video

1. Lead with C3 honestly: say what was done and that no data was kept, or do the recorded test first.
2. Put B6 and A1 next to their intervals and their limits, never as "0" alone.
3. Show A2, B4 and the limitations register on purpose. A project that states its own weak points is believed more on its strong ones.
4. Do not claim anything marked Not tested. If a judge asks, the answer is "not yet, and here is the plan."
