# What is and is not new (audit item 40)

Prior academic literature, commercial products, and published patent prior art that overlap with HydroWitness, followed by the exact novelty boundary we claim.

---

## 1. Academic & Commercial Prior Work

1. **Urbina, Giraldo, Cardenas, Tippenhauer, Valente, Faisal, Ruths, Candell, Sandberg, "Limiting the Impact of Stealthy Attacks on Industrial Control Systems", ACM CCS 2016** (read).
   Physics-based detection of false sensor readings or control signals, an attacker who knows the model and thresholds, a new metric (damage an undetected attack can do versus time between false alarms), tests on a water-treatment testbed and 200 GB of Modbus captures from a large US water facility.
   *Overlap:* the idea that physics plus statistics can detect spoofed readings, and thinking in terms of "how much damage can a stealthy attacker still do".
2. **SIGA Level-0 monitoring** (vendor documents & NIST/public filings, read): independent passive monitoring of raw electrical signals (I/O, voltage, current) inside PLC control cabinets instead of network traffic. *Overlap:* an independent physical source of truth. *Difference:* requires wired cabinet taps and industrial DAQ/PC hardware at enterprise budgets; HydroWitness clamps externally to the motor housing with zero cabinet wiring and adds a hydraulic Time-to-Trouble countdown.
3. **BATADAL (Taormina et al., 2018), the Battle of the Attack Detection Algorithms**: a water-distribution attack-detection benchmark on the simulated C-Town network. *Overlap:* SCADA-based cyber-physical attack detection. We ran HydroWitness's SCADA-only consistency rules on all three official BATADAL datasets (`results/batadal.md`): 0 false alarms in 365 clean days, 6/7 dev (`S=0.622`) and 5/7 held-out test (`S=0.625`) alone, and 7/7 on both splits (`S=0.766` test, 98.6% precision, 8 h median latency) paired with standard threshold alarms. BATADAL has no physical Witness Nodes, highlighting why HydroWitness adds out-of-band pump sensing for coordinated multi-channel replays (such as BATADAL Attack 4).
4. **Predictive Vibration / Wireless Telemetry & Budget Dialers (`docs/COMPETITORS.md`)**: Augury, Monnit, Sensaphone Sentinel Pro, RACO, 123SCADA, and enterprise OT network monitors (Dragos, Claroty, Nozomi). *Difference:* predictive vibration platforms monitor bearing wear rather than SCADA forgery; cellular dialers trust PLC/wired inputs; network monitors inspect packets rather than out-of-band pump physics.

---

## 2. Prior-Art Patent Landscape (Google Patents Search, Checked Dec 17, 2026)

*Disclaimer: This is an informal student engineering prior-art survey conducted on Google Patents to verify novelty boundaries and avoid overclaiming. It is **not** legal advice or a formal patent attorney freedom-to-operate (FTO) opinion.*

| Publication / Reference | Assignee / Source | Core Scope | Overlap & Concrete Difference vs. HydroWitness |
|---|---|---|---|
| **US9835594B2** / **US20250012762A1** | Augury Systems Ltd. | *Automatic mechanical systems diagnosis* — combined acoustic + vibration sensing for rotating-machinery health diagnostics | Overlaps in using vibration + acoustics on rotating machines. **Difference:** targets mechanical fault diagnosis / cloud predictive maintenance only; zero SCADA state cross-checking, zero latching cyber-trust state, zero hydraulic pressure countdown. |
| **US20200182684A1** | Augury Systems Ltd. | *Systems and methods for monitoring of mechanical and electrical machines* — multi-sensor (vibration, acoustic, ultrasonic, magnetic) modules on pumps/compressors | Overlaps in external multi-sensor pump mounting. **Difference:** commercial cloud predictive maintenance; does not verify forged/frozen SCADA screens or compute remaining safe water-distribution pressure time. |
| **US20240069539A1** | Augury Systems Ltd. | *Sensor-agnostic mechanical machine fault identification* — transfer-learning bearing-fault models | Predictive mechanical fault classification only; HydroWitness isolates non-cyber bearing-wear drift (`maintenance.py`) strictly outside its cyber-physical trust engine. |
| **US12309188B1** | Published US Patent | *Cybersecurity algorithms and tools for SCADA and industrial control systems* — SCADA anomaly detection and risk frameworks referencing water treatment CPS | Overlaps in SCADA anomaly detection for water systems. **Difference:** operates on SCADA/network analytics rather than an external zero-PLC-wiring clamp-on dual-channel physical witness paired with a zero-digital-twin drawdown clock. |
| **US11425163B2** | Published US Patent | *Control of cyber physical systems subject to cyber and physical attacks* — active control methods for water/gas CPS under intrusion | Overlaps in water distribution CPS security. **Difference:** modifies active control loops; HydroWitness is strictly **read-only and advisory-only** by construction (zero write-back path) to eliminate PLC liability for small utilities. |
| **US8341106B1** | Published US Patent | *System and method for identifying related events in a resource network monitoring system* — correlating SCADA water flow, pressure, and reservoir levels | Overlaps in multi-variable hydraulic event correlation. **Difference:** relies on internal SCADA/resource network telemetry; does not provide an independent external pump-side physical witness when SCADA itself is forged or frozen. |
| **US8595831B2** | Published US Patent | *Method and system for cyber security management of industrial control systems* — ICS security management for physical processes including water | Enterprise ICS management layer; requires IT/OT administration absent in `<=3,300`-resident rural towns. |
| **SIGA OT Solutions (Level-0 electrical filings)** | Siga Data Security / SIGA OT Solutions | Publicly disclosed US/PCT filings on passive Level-0 electrical signal anomaly detection tapped inside PLC/I/O cabinets | Closest conceptual prior art for out-of-band physical verification. **Difference:** wires into electrical I/O inside control cabinets with enterprise DAQ; HydroWitness clamps externally with zero cabinet access, enforces dual-channel (vibration + acoustic) anti-spoof consensus, and computes worst-case Time-to-Trouble without a calibrated digital twin. |

---

## 3. What We Claim — And Only This

* **We do not claim a new detection algorithm or a new theory.** The consistency rules use ordinary mass balance, hydrostatic head, and deterministic signal checks.
* **A small-utility cyber-physical system design:** an independent, strictly read-only per-pump witness (dual-channel vibration + sound mounted externally with zero PLC wiring) feeding a **latching Green/Amber/Red trust state** built from seven SCADA consistency rules, passive legacy protocol support (Modbus TCP/RTU, OPC UA, passive DNP3), passive BLE walk-by collection, and a SHA-256 hash-chained evidence log — engineered specifically to fit `<=3,300`-resident rural utilities under `$1,000` micro-purchase caps.
* **The adaptive Time-to-Trouble clock:** a worst-case and expected-case countdown to critical pressure loss (`20 psi`) requiring **no calibrated EPANET digital twin**, which adapts to extreme demand spikes via observed drawdown OLS fitting with measured failure modes (`results/v1_wntr_validation.md`: 0/200 unsafe inside assumptions; 12/40 → 3/40 unsafe under 1.3–2.0x demand stress with 5-minute readings).
* **Empirical honesty and reproducibility as a design principle:** every software claim reproduces with one command (`python3 tools/verify_all.py`), with published limitations (`docs/LIMITATIONS.md`) and clear separation between simulated, bench, and physical measurements (`results/measurements.md`).

---

## 4. What Would Weaken the Claim

A single published system or commercial product that already combines an external zero-PLC-wiring dual-channel pump witness, a latching SCADA-verification trust state, and a zero-digital-twin adaptive Time-to-Trouble pressure countdown packaged for small rural water utilities. Before commercial manufacturing scale-up, a licensed patent attorney should perform a formal Freedom-to-Operate (FTO) clearance review around Level-0 physical monitoring and vibration-acoustic sensor filings.
