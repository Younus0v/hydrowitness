# Component Ablation Study (Simulated Plants, Real Engines)

Every figure below comes from running the real HydroWitness engines (`HydroWitnessCore`, `ConsistencyChecker`, `TrustEngine`, `AlarmPanel`) on deterministic simulated plants with one architectural component removed at a time. **No real-pump or real-SCADA field recordings are used.** Regenerate with `python3 tools/ablation_study.py`.

Attack suite: seeds 1-10, 3 small-utility plant profiles (elevated tower (70 ft tank), rapid-cycling small tank (30 ft tank), ground storage + booster station (45 ft tank, higher headloss)), 7 scenarios without operator walkthrough (210 runs per variant, 60-minute horizon), software 0.1.0.

## Part A. Detection-Layer Ablation (No Operator Walkthrough)

| configuration | attacks warned (95% CI) | automatic red (95% CI) | pre-attack false alarms |
|---|---|---|---|
| Plain alarm panel (baseline) | 60/210 (28.6%; 95% CI 22.6%-35.2%) | 0/210 (0.0%; 95% CI 0.0%-1.7%) | 0 |
| SCADA rules only (no Witness Nodes) | 150/210 (71.4%; 95% CI 64.8%-77.4%) | 44/210 (21.0%; 95% CI 15.7%-27.1%) | 0 |
| Witness Nodes only (no consistency rules) | 210/210 (100.0%; 95% CI 98.3%-100.0%) | 90/210 (42.9%; 95% CI 36.1%-49.8%) | 0 |
| Rules + 1 Witness Node (NB only, no NA) | 210/210 (100.0%; 95% CI 98.3%-100.0%) | 120/210 (57.1%; 95% CI 50.2%-63.9%) | 0 |
| Full HydroWitness (7 rules + 2 nodes + corroboration) | 210/210 (100.0%; 95% CI 98.3%-100.0%) | 150/210 (71.4%; 95% CI 64.8%-77.4%) | 0 |

### Per-scenario breakdown: warned / automatic red (median delay)

| scenario | plain alarm | rules only (no nodes) | witnesses only (no rules) | 1 node + rules (NB only) | full HydroWitness |
|---|---|---|---|---|---|
| Alarms off, remote access cut, pump cycles changed | 30/30 (125 s) | W: 30/30 (125 s) / R: 0/30 | W: 30/30 (50 s) / R: 30/30 (80 s) | W: 30/30 (50 s) / R: 30/30 (125 s) | W: 30/30 (50 s) / R: 30/30 (80 s) |
| Pumps forced off behind a careful forgery | 0/30 | W: 0/30 / R: 0/30 | W: 30/30 (20 s) / R: 0/30 | W: 30/30 (20 s) / R: 0/30 | W: 30/30 (20 s) / R: 0/30 |
| Frozen screen (PLC lockout) | 0/30 | W: 30/30 (95 s) / R: 14/30 (590 s) | W: 30/30 (65 s) / R: 0/30 | W: 30/30 (65 s) / R: 30/30 (95 s) | W: 30/30 (65 s) / R: 30/30 (95 s) |
| Valve closed out of sight | 0/30 | W: 30/30 (180 s) / R: 0/30 | W: 30/30 (180 s) / R: 0/30 | W: 30/30 (180 s) / R: 0/30 | W: 30/30 (180 s) / R: 0/30 |
| Power outage that looks like an attack | 30/30 (125 s) | W: 30/30 (125 s) / R: 0/30 | W: 30/30 (20 s) / R: 30/30 (125 s) | W: 30/30 (20 s) / R: 30/30 (125 s) | W: 30/30 (20 s) / R: 30/30 (125 s) |
| Replayed data | 0/30 | W: 30/30 (50 s) / R: 30/30 (200 s) | W: 30/30 (50 s) / R: 0/30 | W: 30/30 (50 s) / R: 30/30 (50 s) | W: 30/30 (50 s) / R: 30/30 (50 s) |
| Dual-pump forgery (two witnesses corroborate) | 0/30 | W: 0/30 / R: 0/30 | W: 30/30 (15 s) / R: 30/30 (20 s) | W: 30/30 (20 s) / R: 0/30 | W: 30/30 (15 s) / R: 30/30 (20 s) |

### Adversarial failure conditions (Witness Nodes jammed during attack)

| condition | rules only (no nodes) | witnesses only (no rules) | 1 node + rules (NB only) | full HydroWitness |
|---|---|---|---|---|
| `both_witnesses_jammed` | W: 0/10 / R: 0/10 | W: 10/10 (30 s) / R: 0/10 | W: 10/10 (30 s) / R: 0/10 | W: 10/10 (30 s) / R: 0/10 |
| `one_witness_jammed` | W: 0/10 / R: 0/10 | W: 10/10 (30 s) / R: 0/10 | W: 10/10 (30 s) / R: 0/10 | W: 10/10 (30 s) / R: 0/10 |
| `replay_witnesses_jammed` | W: 10/10 (50 s) / R: 10/10 (200 s) | W: 10/10 (30 s) / R: 0/10 | W: 10/10 (30 s) / R: 10/10 (200 s) | W: 10/10 (30 s) / R: 10/10 (200 s) |

### Key architectural findings (Part A)

- **Why physical Witness Nodes are essential (`rules_only` vs. `full_hydrowitness`):** Removing Witness Nodes drops overall warning coverage from 210/210 to 150/210 and drops automatic Red escalation from 150/210 to 44/210. Careful self-consistent SCADA forgeries (`forced_off_spoofed` and `two_witness_corroboration`) are missed in 100% of runs (0/30 each) without out-of-band physical sensing.
- **Why SCADA consistency rules are essential (`witness_only` vs. `full_hydrowitness`):** Removing the 7 consistency rules drops automatic Red escalation from 150/210 to 90/210 because `frozen_screen` and `replay` stay in Amber (0/30 Red) instead of combining rule + node evidence into Red (30/30 Red). Under `replay_witnesses_jammed`, `witness_only` loses automatic Red (0/10 vs. 10/10 for full HydroWitness).
- **Why a second independent Witness Node matters (`single_witness` vs. `full_hydrowitness`):** Monitoring only Pump 2 drops automatic Red escalation from 150/210 to 120/210: on `two_witness_corroboration`, a single node cannot self-corroborate into Red (0/30 Red vs. 30/30 Red in 20 s with two independent nodes).

## Part B. False-Alarm Safeguard Ablation (Healthy Simulated Plants)

12 simulated healthy site-days across 3 plant profiles (35 real pump starts and stops, evaluation cadence dt = 10 s, honest SCADA stream). For ablated variants, the latch is cleared immediately after each false trigger so later pump cycles are counted independently rather than masked by one persistent latch.

| configuration | site-days | pump cycles | false amber | false red | total false / site-day (95% Poisson upper) |
|---|---|---|---|---|---|
| Full HydroWitness (dual-channel + 8 s grace window) | 12 | 35 | 0 | 0 | 0.000 (0.307) |
| No command-lag grace window (GRACE_S = 0 s) | 12 | 35 | 35 | 0 | 2.917 (4.056) |
| Single-channel node (accel only, no mic cross-check) | 12 | 35 | 1 | 0 | 0.083 (0.464) |

- **Command-lag grace window (`GRACE_S = 8 s`):** Real pumps take 1.5-3.5 s for the Witness Node to confirm a physical transition after SCADA reports a state change. Removing the 8 s grace window (`no_grace_window`) produces 35 false alarms across 35 normal pump cycles vs. 0 with the grace window enabled.
- **Dual-channel consensus (accelerometer + microphone):** Under the assumed `FakeNode` heartbeat model (`hb_p_disagree = 0.002`), removing microphone cross-checking (`single_channel_acc_only`) leaked 1 false alarm on healthy operation even with `GRACE_S = 8 s` enabled (vs. 0 for dual-channel consensus), and leaves the node 100% vulnerable to single-channel speaker replay or mechanical shaker spoofing (`results/spoof_eval.md`: 0% node fooled when both channels must agree).

## Part C. Cross-Referenced Subsystem Ablations (From Saved Benchmarks)

- **Adaptive worst-case drawdown fitting (`results/v1_wntr_validation.md`):** On 40 EPANET/WNTR `stress_demand` networks with 5-minute tank readings (0.15 ft noise), removing adaptive drawdown fitting leaves 12/40 (30.0%; 95% CI 16.6%-46.5%) unsafe; enabling adaptive fitting cuts unsafe cases to 3/40 (7.5%; 95% CI 1.6%-20.4%).
- **Rule 7 partial-channel tank-level replay check (`results/batadal.md`):** On `BATADAL_dataset04` (7 attacks, SCADA-only), checking only joint `(level, pressure, demand)` tuples detects 3/7 attacks (TPR 10.0%, S = 0.354); adding the non-trivial single-channel tank-level replay check raises detection to 6/7 (TPR 46.5%, S = 0.622) with 0 false positives across 365 clean days.
- **Dual-channel physical spoofing defense (`results/spoof_eval.md`):** In synthetic adversarial spoofing (exact-spectrum speaker replay, mechanical shaker, broadband noise, vibration damping), a single sensor channel is fooled in 100% of targeted windows whereas requiring accelerometer + microphone agreement yields 0% node fooling across all single-channel attacks (and 100% only when an attacker with physical access deploys speaker + shaker simultaneously).

## Limits

- Simulated plants, simulated SCADA streams, and simulated Witness Nodes with assumed error rates.
- No real-pump or real-utility SCADA recordings are included in this ablation.
- Confidence intervals reflect Monte Carlo sampling uncertainty inside the simulator only.
