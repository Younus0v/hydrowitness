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

### Still open under audit item 43
- Independent code, OT threat-model, and FMEA review (4 additional water-cybersecurity researchers emailed Dec 10, 2026; follow-up scheduled Dec 15).
- Licensed small-system water operator field review (9 rural water association & university EFC contacts emailed Dec 10, 2026; follow-up scheduled Dec 15).
