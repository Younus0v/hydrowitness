# V1: Time-to-Trouble clock against EPANET hydraulics

310 randomized systems, seed 7. EPANET via WNTR, Hazen-Williams, 5-minute steps, 48-hour horizon.

## Methods, scope, and uncertainty handling

- **Hydraulic ground truth (WNTR/EPANET):** Each scenario generates a randomized single-tank, single-pressure-zone small water system (elevated tank, pump curve, two series mains, and a critical service junction) and runs a 48-hour demand-driven EPANET simulation via WNTR (Hazen-Williams headloss, 5-minute hydraulic/report steps) to find the true minutes until critical-point pressure first drops below 20 psi.
- **Scope boundary (single tank / single zone):** V1 models one storage tank serving one critical pressure zone (matching many rural utilities serving under 3,300 people). Multi-tank and multi-pressure-zone networks are not modelled by this clock (see `docs/LIMITATIONS.md` L24).
- **No calibrated digital twin assumed:** Small utilities rarely have calibrated EPANET models. HydroWitness computes an auditable static-head plus conservative friction-margin bound from tank geometry, elevations, and configured peak/diurnal demand — not a digital twin. Demand and operational uncertainty are bounded via (1) a two-number range (worst-case configured peak + adaptive observed-drawdown fitting vs. expected diurnal demand), (2) zero credited pump inflow in the worst case unless an independent witness confirms flow (0.8x rated flow when confirmed), and (3) a configurable `setup_uncertainty_ft` elevation allowance (`results/sensitivity.md`).
- **Scenario families:** `model_check` (pumps off, exact demand/margin — isolates structural error); `nominal_off` (pumps off, demand within configured peak); `nominal_pump` (confirmed pump inflow credited at 0.8x rated); `stress_margin` (configured headloss margin 30–70% too low); `stress_demand` (real demand 1.3–2.0x typical, exceeding configured peak — main break/fire flow); `stress_pump` (worn pump delivering less than rated). Stress families exist to measure where the clock stops being conservative.

## Results

Unsafe = the displayed worst case was later than the true time to 20 psi by more than one step (5 min), or the clock said "not falling" when it fell below 20 psi. Expected-case error is (displayed - true) / true: negative means the clock was more pessimistic than reality; positive means optimistic. Scored only where the true time is between 30 minutes and the 48-hour horizon.

| family | n | unsafe | worst late by (max) | median warning ahead of truth | expected: median error | median abs error | p90 abs error | optimistic by >10% |
|---|---|---|---|---|---|---|---|---|
| model_check | 30 | 0 (0.0%) | 0 min | 16.0 h | +0% | 0% | 1% | 0% |
| nominal_off | 100 | 0 (0.0%) | 0 min | 14.9 h | -0% | 8% | 25% | 26% |
| nominal_pump | 70 | 0 (0.0%) | 0 min | 38.1 h | - | - | - | - |
| stress_margin | 40 | 0 (0.0%) | 0 min | 13.2 h | +0% | 7% | 46% | 28% |
| stress_demand | 40 | 8 (20.0%) | 231 min | 3.6 h | +89% | 89% | 344% | 100% |
| stress_pump | 30 | 0 (0.0%) | 0 min | 36.9 h | - | - | - | - |

**stress_demand, with tank readings arriving every 5 minutes** (40 systems that had history): configured peak only, 12 unsafe; with the adaptive worst case (fits the tank's recent fall), 3 unsafe. Simulated plant, simulated readings.
