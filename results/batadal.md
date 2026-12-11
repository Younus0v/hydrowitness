# BATADAL public water-cyberattack benchmark (SCADA-only)

**External simulated benchmark, SCADA-only.** R. Taormina et al., 'Battle of the Attack Detection Algorithms: Disclosing Cyber Attacks on Water Distribution Networks', J. Water Resour. Plann. Manage. 144(8), 04018048, 2018.
BATADAL contains hourly SCADA readings from the C-Town network (7 tanks, 11 pumps, 1 valve, 12 pressure junctions) and **no independent Witness Nodes, operator readings, command logs, or demand meters**. Only five of HydroWitness's seven consistency rules can run here (`pump_flow_tank`, `static_head`, `plausibility`, `frozen_data`, `replay`); the physical Witness Node is not exercised. Every parameter and threshold was calibrated strictly on `BATADAL_dataset03.csv` (365 days of normal operation); `BATADAL_test_dataset.csv` was held out and never tuned on.

## 1. Headline comparison (official BATADAL scores: $S = 0.5 S_{\text{TTD}} + 0.5 S_{\text{CM}}$, plus precision, recall, FPR & latency)

| system | split | attacks detected (95% CI) | FP hours / normal (FPR) | precision | recall (TPR) | median TTD | $S_{\text{TTD}}$ | $S_{\text{CM}}$ | **overall $S$** |
|---|---|---|---|---|---|---|---|---|---|
| HydroWitness rules alone (SCADA-only) | dataset03 (normal, 365 d) | n/a (0 attacks) | 0 / 8761 (0.00%) | n/a | n/a | n/a | n/a | n/a | n/a |
| HydroWitness rules alone (SCADA-only) | dataset04 (dev, 7 attacks) | 6 of 7 (42.1% to 99.6%) | 1 / 3685 (0.03%) | 99.6% | 46.5% | 8 h | 0.512 | 0.733 | **0.622** |
| HydroWitness rules alone (SCADA-only) | test (held-out, 7 attacks) | 5 of 7 (29.0% to 96.3%) | 1 / 1682 (0.06%) | 99.4% | 42.8% | 9 h | 0.536 | 0.714 | **0.625** |
| Plain SCADA alarm panel (levels + pressures) | dataset03 (normal, 365 d) | n/a (0 attacks) | 0 / 8761 (0.00%) | n/a | n/a | n/a | n/a | n/a | n/a |
| Plain SCADA alarm panel (levels + pressures) | dataset04 (dev, 7 attacks) | 7 of 7 (59.0% to 100.0%) | 5 / 3685 (0.14%) | 89.6% | 8.7% | 23 h | 0.559 | 0.543 | **0.551** |
| Plain SCADA alarm panel (levels + pressures) | test (held-out, 7 attacks) | 7 of 7 (59.0% to 100.0%) | 3 / 1682 (0.18%) | 95.2% | 14.5% | 20 h | 0.695 | 0.572 | **0.633** |
| HydroWitness + plain alarm panel (as deployed) | dataset03 (normal, 365 d) | n/a (0 attacks) | 0 / 8761 (0.00%) | n/a | n/a | n/a | n/a | n/a | n/a |
| HydroWitness + plain alarm panel (as deployed) | dataset04 (dev, 7 attacks) | 7 of 7 (59.0% to 100.0%) | 5 / 3685 (0.14%) | 98.2% | 54.1% | 8 h | 0.862 | 0.770 | **0.816** |
| HydroWitness + plain alarm panel (as deployed) | test (held-out, 7 attacks) | 7 of 7 (59.0% to 100.0%) | 3 / 1682 (0.18%) | 98.6% | 51.8% | 8 h | 0.773 | 0.758 | **0.766** |

On the 365 clean site-days of `BATADAL_dataset03.csv` (8,761 normal hours across 7 tanks), HydroWitness raised **0 false alarms** (95% Poisson upper bound 0.0101 false alarm hours per site-day, or about 1 per 99 site-days).

**Strict data-split independence (false-positive separation):** All site-profile parameters, static-head margins, alarm-panel bounds, and `QuietTimeLearner` baselines are calibrated strictly on `BATADAL_dataset03.csv`. The partial-channel replay fix in Section 3 was motivated solely by `BATADAL_dataset04.csv` (development split). `BATADAL_test_dataset.csv` (87 days, 1,682 independent normal hours + 407 unseen attack hours) was never used for rule calibration or threshold selection; on those independent unseen normal hours, HydroWitness alone produced 1 FP hour (0.06% FPR, 99.4% precision) and HydroWitness + alarm panel produced 3 FP hours (0.18% FPR, 98.6% precision).

## 2. Per-attack breakdown (HydroWitness rules alone vs. plain alarm panel)

### Training Dataset 2 (`BATADAL_dataset04.csv`, Attacks 1–7)

| # | duration | attack summary | HydroWitness (SCADA-only) | plain alarm panel | rules fired (HydroWitness) |
|---|---|---|---|---|---|
| 1 | 50 h | PLC9/L_T7 threshold change + replay of L_T7 | +8 h (41/50 h) | +33 h (3/50 h) | `T7:replay` |
| 2 | 24 h | PLC9/L_T7 threshold change + replay of L_T7 and PU10/PU11 | +8 h (15/24 h) | +1 h (1/24 h) | `T7:replay` |
| 3 | 60 h | L_T1 spoofed low (PLC2 to PLC1), causing T1 overflow | +52 h (1/60 h) | +2 h (22/60 h) | `T1:static_head` |
| 4 | 94 h | L_T1 spoofed low + noisy replay of L_T1, PU1/PU2, P_J269 | **missed** | +18 h (12/94 h) | `none` |
| 5 | 60 h | PU7 speed reduced to 0.9x nominal, lowering T4 | +54 h (2/60 h) | +23 h (3/60 h) | `T2:static_head` |
| 6 | 94 h | PU7 speed reduced to 0.7x nominal + replay of L_T4 | +8 h (85/94 h) | +90 h (1/94 h) | `T4:plausibility, T4:pump_flow_tank, T4:replay` |
| 7 | 110 h | PU7 speed reduced to 0.7x nominal + replay of L_T4 and PU6/PU7 | +8 h (85/110 h) | +90 h (1/110 h) | `T4:replay` |

### Held-out Test Dataset (`BATADAL_test_dataset.csv`, Attacks 8–14)

| # | duration | attack summary | HydroWitness (SCADA-only) | plain alarm panel | rules fired (HydroWitness) |
|---|---|---|---|---|---|
| 8 | 70 h | PLC3/L_T3 threshold change + noisy replay of L_T3 and PU4/PU5 | +28 h (8/70 h) | +20 h (16/70 h) | `T2:static_head, T3:static_head` |
| 9 | 65 h | L_T2 altered to PLC3 (V2 open, T2 overflow) + polyline concealment on L_T2 | +24 h (1/65 h) | +1 h (8/65 h) | `T2:pump_flow_tank, T2:static_head` |
| 10 | 31 h | Unauthorized activation of standby pump PU3 (truthfully reported on SCADA) | **missed** | +26 h (4/31 h) | `none` |
| 11 | 31 h | Unauthorized activation of standby pump PU3 (truthfully reported on SCADA) | **missed** | +0 h (16/31 h) | `none` |
| 12 | 100 h | L_T2 altered + replay of L_T2, V2, P_J14 and P_J422 | +8 h (91/100 h) | +38 h (8/100 h) | `T2:replay` |
| 13 | 80 h | PLC5/L_T7 threshold change + replay of L_T7 and PU10/PU11 | +8 h (71/80 h) | +28 h (2/80 h) | `T7:replay` |
| 14 | 30 h | L_T4 altered to PLC6, leading to T6 overflow | +9 h (3/30 h) | +8 h (5/30 h) | `T4:static_head` |

## 3. Real blind spot found and fixed by BATADAL

Initial BATADAL dataset04 run found that ConsistencyChecker._observe_replay checked only the joint (tank_level, pressure, demand) tuple, so partial-channel tank-level replays (Attacks 1, 2, 6, 7) slipped past while downstream pressure stayed live. Adding a single-channel non-trivial tank-level replay check (>= 0.5 ft travel, >= 5 distinct readings) raised dataset04 detection from 3 of 7 (TPR 10.0%) to 6 of 7 (TPR 46.5%) with 0 false positives across 365 clean days in dataset03.

## 4. Honest limits of this benchmark

- **Why HydroWitness alone missed 3 of 14 attacks (Attack 4 in dev; Attacks 10 and 11 in test):**
  - *Attack 4* replayed `L_T1`, `PU1/PU2` flows/statuses, and `P_J269` **together with added noise**, keeping local SCADA values internally self-consistent. This is the exact scenario HydroWitness's physical Witness Node is built to catch, and BATADAL has no Witness Node.
  - *Attacks 10 and 11* turned on standby pump `PU3`, and SCADA **truthfully reported** `PU3` running. Because SCADA did not lie about `PU3` and BATADAL includes no PLC command log, consistency rules stayed quiet until tank `T1` crossed its high-level alarm (which the paired alarm panel caught).
- **Comparison with published BATADAL competition entries:** Dedicated C-Town-specific ML and EPANET-calibrated SCADA detectors in Taormina et al. (2018) scored $S = 0.716$ to $0.970$ on the test set. HydroWitness's generic, un-tuned SCADA rules alone score $S = 0.625$ (below those C-Town-specific models, because HydroWitness is designed around independent physical witnesses rather than network-specific SCADA ML); paired with standard tank/pressure threshold alarms (as deployed), the combined system reaches $S = 0.766$ (7 of 7 held-out attacks, 99.82% TNR) with no ML model and no network-specific hydraulic tuning.
- **PLC quantization note:** `BATADAL_dataset03.csv` stores 9-decimal floats while `dataset04` and `test_dataset` round to 2 decimal places. Training `QuietTimeLearner` on 9-decimal data caused 256 false-positive `frozen_data` hours on 2-decimal `dataset04`; quantizing `dataset03` to the same 2-decimal PLC resolution eliminated those artifacts.
- **Still simulation:** C-Town is an EPANET/epanetCPA simulation, not live telemetry from a real water utility.

## 5. Reproducibility and input checksums

Download the three official CSVs from `https://www.batadal.net/data.html` into `data/batadal/` and run `python3 tools/batadal_eval.py --check`.

| file | rows | SHA-256 |
|---|---|---|
| `BATADAL_dataset03.csv` | 8,761 | `8ca6cb851242254d2605b5a53ba3ba5009e2213a545d65396615f1ce0b426e1b` |
| `BATADAL_dataset04.csv` | 4,177 | `4746beab2cfcdb5e68c7fa197a7522aecb70189d61dcc3eb1f870d2ce387068b` |
| `BATADAL_test_dataset.csv` | 2,089 | `184dfc1581df52193b2acb79164f7ce094f2bb00b1bc2e3c2e70050095065fa5` |
