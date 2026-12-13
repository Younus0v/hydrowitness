# Physical Storage Tank Drawdown Validation Protocol (Closes Limitation #16)

**Status:** Protocol pre-registered; **0 physical tank drawdown runs recorded yet** (scheduled during hardware validation).

## Purpose

Check HydroWitness's **Time-to-Trouble hydraulic clock** (`hydrowitness/engine/time_to_trouble.py::compute_clock`) directly against real physical water draining from a storage tank, comparing both the worst-case bound and expected-case estimate against the observed elapsed time until downstream pressure crosses the target threshold.

## Equipment Required (~$3–$10 Bench Setup, or Real Elevated Tank)

1. **Cylindrical water tank / barrel / 20–200 L bucket** with known internal diameter $D$ (measured with a ruler/tape to $\pm 0.5\text{ cm}$).
2. **Gravity outlet valve or siphon hose** at the bottom feeding a discharge point at elevation $z_{\text{crit}}$ below the tank floor.
3. **Pressure measurement at the outlet / critical point** (choose either):
   - **Option A (Zero-calibration hydrostatic piezometer, ~$2):** Clear vinyl tube teed off the outlet line held vertically next to a tape measure — hydrostatic pressure is directly $P\ (\text{psi}) = h_{\text{piez}}\ (\text{ft}) / 2.31$.
   - **Option B (Mechanical gauge, ~$8):** Low-range analog pressure gauge (`0–15 psi` or `0–30 psi`) mounted on the discharge tee.
4. **Stopwatch + vertical level scale** taped to the tank wall (or sight glass / ruler).

## Test Procedure (3 Runs, ~20 Minutes Total)

1. **Measure geometry once before filling** and save in a JSON metadata file (either US `*_ft`/`*_gpm`/`min_pressure_psi` or metric `*_cm`/`*_lpm`/`min_head_cm` keys are accepted natively by `tools/eval_drawdown.py`):
   - `tank_diameter_ft` (or `tank_diameter_cm`)
   - `tank_height_ft` (or `tank_height_cm`)
   - `tank_floor_elev_ft` (or `tank_floor_elev_cm` — height of tank bottom above discharge datum)
   - `critical_point_elev_ft` (or `critical_point_elev_cm` — `0.0` if datum is the discharge tee)
   - `min_pressure_psi` (or `min_head_cm` — e.g. `0.50 psi` $\approx 35.2\text{ cm}$ head for a bench tower, or `20.0 psi` on a full-scale elevated tank)
   - `typical_demand_gpm` / `peak_demand_gpm` (or `typical_demand_lpm` / `peak_demand_lpm`)
2. **Calibrate demand rate:** Fill the tank, open the outlet valve to a steady operating position, and measure the outflow rate with a pitcher and stopwatch (`typical_demand_gpm`). Measure full-open valve outflow as `peak_demand_gpm`. Measure initial headloss margin at full-open flow (`headloss_margin_ft = static_head_ft - piezometer_head_ft`).
3. **Execute 3 drawdown runs (record every 30 s until threshold is crossed):**
   - **Run 1 (Nominal steady draw):** Outlet at typical operating setting (`~60–80%` of peak).
   - **Run 2 (High / peak draw):** Outlet fully open (`~100%` of peak).
   - **Run 3 (Stress draw — valve opened wider mid-run):** Tests adaptive observed-drawdown fitting (`observed_demand_gpm`) when real draw exceeds configured peak.
4. Save each run as a raw CSV with header:
   ```csv
   time_s,level_ft,pressure_psi
   ```
   (Metric columns `time_s,level_cm,head_cm` are also accepted by `tools/eval_drawdown.py`.)

## Scoring & Pre-Registered Pass Criteria

Run:
```bash
python tools/eval_drawdown.py --meta <rig_meta.json> --runs <run1.csv> <run2.csv> <run3.csv> --out results/drawdown_validation
```

* **Safety bound (Nominal & Peak runs):** HydroWitness `worst_min` must be **$\le$ observed true minutes-to-threshold** on **100%** of checkpoints prior to threshold crossing (zero late worst-case predictions inside configured peak demand).
* **Expected-case accuracy:** Median absolute percentage error (MAPE) of `expected_min` vs. observed drawdown time reported transparently alongside raw data and setup-error sensitivity.
* **Honesty rule:** Never adjust geometry or headloss parameters post-hoc to force a pass; if a bound misses, log the exact cause (e.g., friction/orifice variation) and keep the unedited CSV in `measurements/drawdown/`.
