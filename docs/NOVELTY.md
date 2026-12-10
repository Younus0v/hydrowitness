# What is and is not new (audit item 40)

Prior work that overlaps, then what we claim. Sources were read for the first two; BATADAL is cited from the public record and was **not** re-read this session.

## Prior work
1. **Urbina, Giraldo, Cardenas, Tippenhauer, Valente, Faisal, Ruths, Candell, Sandberg, "Limiting the Impact of Stealthy Attacks on Industrial Control Systems", ACM CCS 2016** (read).
   Physics-based detection of false sensor readings or control signals, an attacker who knows the model and thresholds, a new metric (damage an undetected
   attack can do versus time between false alarms), tests on a water-treatment testbed and 200 GB of Modbus captures from a large US water facility.
   *Overlap:* the idea that physics plus statistics can detect spoofed readings, and thinking in terms of "how much damage can a stealthy attacker still do".
2. **SIGA Level-0 monitoring** (vendor documents, read): independent monitoring of raw electrical signals instead of network traffic. *Overlap:* an independent physical source.
3. **BATADAL (Taormina et al., 2018), the Battle of the Attack Detection Algorithms**: a water-distribution attack-detection benchmark on the simulated C-Town network. *Overlap:* the problem area (SCADA-based cyber-physical attack detection). We ran HydroWitness's SCADA-only consistency rules on all three official BATADAL datasets (`results/batadal.md`): 0 false alarms in 365 clean days, 6/7 dev (`S=0.622`) and 5/7 held-out test (`S=0.625`) alone, and 7/7 on both splits (`S=0.766` test) paired with standard threshold alarms. BATADAL has no physical Witness Nodes, which highlights why HydroWitness adds out-of-band pump sensing for coordinated multi-channel replays (such as BATADAL Attack 4).

## What we claim, and only this
* **We do not claim a new detection algorithm or a new theory.** The consistency rules use ordinary mass balance and signal logic.
* **A small-utility system design:** an independent per-pump witness (sound and vibration on the outside of the pump, not touching plant wiring) feeding a **trust state**
  (green, amber, red) built from rules that compare SCADA, operator entries and the witness, with a tamper-evident log. The combination for a small system, at hobby-hardware cost, is the contribution.
* **The Time-to-Trouble clock:** a worst-case and expected-case countdown to a tank running out that adapts when demand is above the configured peak, with its failure modes measured
  (V1: 0/200 unsafe inside its assumptions; with stress cases 8/40 unsafe with a stale reading, 3/40 with 5-minute tank readings and the adaptive bound).
  We are not aware of a published equivalent aimed at operators during a possible SCADA lie; we have not done a systematic literature search, so "not aware" is not "does not exist".
* **Evaluation honesty as a feature:** results are simulation only, with published limits (`docs/LIMITATIONS.md`).

## What would weaken the claim
A single paper or product that already combines an out-of-band per-pump sensor with a trust state for small water systems. A proper literature search (a librarian, Google Scholar, patent databases) is the human step that would confirm or kill the novelty boundary above.
