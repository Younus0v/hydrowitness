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

## Review 2 — OT/ICS Security Architecture, BATADAL Rigor & Physical Sensing (Dec 12, 2026)

- **Reviewer:** Assistant Professor & Director of a university cybersecurity innovation center (name and institution withheld pending explicit written permission)
- **Scope reviewed:** HydroWitness architecture, BATADAL evaluation (`results/batadal.md`), Time-to-Trouble clock, and clamp-on motor sensing premise
- **Attribution / quoting permission:** Pending written response (no endorsement implied)
- **Overall assessment (paraphrased):** Assessed the combination of independent physical monitoring, read-only operation, and hydraulic consequence prediction as promising for small resource-constrained water utilities, while identifying four technical rigor gaps below.

### Technical critiques raised & engineering actions taken

| # | Critique / Question Raised | Concrete Change Made in HydroWitness |
|---|---|---|
| 1 | **Running motor ≠ guaranteed water flow or pressure:** Warned that motor vibration/acoustics do not prove expected flow or delivery pressure (e.g., closed valve, cavitation, mechanical disconnect), and recommended validating against independent flow and pressure sensors across speeds, hydraulic loads, and environments. | Added explicit limitation **L25** in `docs/LIMITATIONS.md` documenting this exact boundary between mechanical motor witnessing and hydraulic delivery, paired with our independent physical tank-drawdown pressure verification protocol (`docs/DRAWDOWN_TEST_PROTOCOL.md`, `tools/eval_drawdown.py`) and logged full flow/pressure-sensor cross-validation as an open field milestone. |
| 2 | **BATADAL reporting rigor & false-positive split independence:** Recommended reporting detection latency (TTD), precision, recall (TPR), false-alarm rate (FPR), and the original BATADAL performance score $S$, and confirming false-positive evaluation data is independent of calibration/development data. | Upgraded `tools/batadal_eval.py`, `results/batadal.json`, `results/batadal.md`, `tests/test_batadal.py`, and `technology.html` to compute and surface **Precision** (98.6% paired / 99.4% SCADA-only on held-out test), **Recall (TPR)** (51.8% / 42.8%), **FPR** (0.18% / 0.06%), **Median Detection Latency (TTD)** (8 h / 9 h vs. 20 h for plain alarms), original BATADAL $S$ (0.766 / 0.625), and an explicit **Strict data-split independence** section verifying zero test leakage across `dataset03` → `dataset04` → `test_heldout`. |
| 3 | **Time-to-Trouble uncertainty & SCADA-compromised independence:** Highlighted Time-to-Trouble as a standout component; recommended testing prediction error across demand/pump/hydraulic uncertainty and clearly explaining how the clock remains independent when SCADA is compromised. | Documented SCADA-compromised clock independence explicitly in `docs/LIMITATIONS.md` (L24) and `technology.html` (worst-case credits zero pump inflow unless independently witnessed by a physical node, anchoring on operator local gauge entry or last pre-compromise tank level), alongside our 310-network WNTR stress validation (`results/v1_wntr_validation.md`), adaptive drawdown fitting (`12/40 → 3/40` unsafe), and Monte Carlo elevation sensitivity (`results/sensitivity.md`). |
| 4 | **Operator communication emphasis:** Recommended foregrounding practical affordability, ease of installation, independent physical verification, and helping operators understand incident consequences. | Reflected directly across the website narrative (`index.html`, `how-it-works.html`, `technology.html`). |

---

## Operator Field Survey Log (Anonymous Responses Received)

### Response 1 — Utility Superintendent / Manager (Dec 12, 2026)
- **Role & system size:** Superintendent or manager · Over 10,000 residents (`19 tanks and 27 pumps throughout the system`)
- **SCADA outage backup:** Calls someone on site, checks local gauge/sight glass, Other; under 15 min drive time at 2 a.m.; 0 untrusted SCADA incidents in last 12 months.
- **False-alarm tolerance:** **`2 to 3` false alarms per month** would make them stop looking at a new monitoring tool (strongly reinforcing HydroWitness's latching Trust Engine and 0/446 simulated false-alarm design bar).
- **Adoption blocker at large utility:** *"We already have redundant monitors of different types for every pump."* (Empirically validates why HydroWitness targets **small underserved rural systems under 3,300 residents**, which lack per-pump redundancy, rather than large 27-pump municipal utilities.)
- **Price & procurement authority:** Max willingness to pay at an already-redundant 27-pump utility: `Under $100` per box. Purchasing authority: *"I approve it. Over $10,000 needs multiple quotes, over $50,000 needs council approval."*

### Community Practitioner Feedback — Water Treatment Operators (`r/WaterTreatment`, Dec 12, 2026)
- **Key observations from multiple active municipal and rural water/wastewater operators:**
  1. **PLC I/O exhaustion & rural wastewater lift-station gap:** Operators confirmed larger plants wire contacts, current, flow, pressure, and tank level into PLCs—and frequently run out of spare PLC I/O inputs—while small towns often lack the budget for PLC upgrades. One operator with experience at three rural plants (pop. 250–2,000) specifically noted that rural **wastewater pump stations** often have almost no SCADA beyond basic PLC alarm dialers and manual checks 2–3 times per week.
  2. **User-adjustable bearing-wear vibration drift bands:** Multiple operators emphasized that trending baseline vibration over time to spot early bearing wear would add strong day-to-day maintenance value. One mechanic/operator specifically recommended a **user-configurable drift alarm band** (e.g., starting around a 5–10% increase over a 1-week runtime baseline) so each plant can tune for piping wear, rebuilds, and fluid changes.
  3. **Power outages, local rounds readout & architecture clarity:** Operators emphasized frequent power outages and maxed-out electrical panels (reinforcing battery/UPS backup + mains-sense circuitry), suggested local rounds readout (such as NFC tap to a rounds tablet/phone when SCADA/historian inputs are unavailable), and asked directly how vibration relates to PSI, why an external host defeats PLC/HMI spoofing better than a PLC-wired sensor, and how air-bound/dry-running pumps behave. In direct response, we rewrote the homepage (`index.html`) and `technology.html` to state the separate-host topology, 1 kHz / 16 kHz DSP method, static-head PSI calculation, and air-bound motor boundary (L25) up front.

---

### Still open under audit item 43
- Full line-by-line independent code, OT threat-model, and FMEA audit (additional university water-cybersecurity & ICS researchers contacted across Waves 1–4; follow-ups scheduled Dec 15–17).
- Direct small-rural (`<3,300` population) water operator interviews and signed letters of support (active outreach to 60 delivered rural water association, circuit rider, RCAP, EFC, academic, and water-facility contacts in `docs/industry/OUTREACH_LOG.csv`).
