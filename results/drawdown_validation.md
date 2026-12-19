# Empirical Storage Tank Drawdown Validation

- **Rig:** 5 L Cylindrical Water Bottle Gravity Drawdown Rig (0.7 cm x 16 cm straw outlet) (diameter 0.443 ft / 13.5 cm, threshold 0.114 psi)
- **Worst-case bound held:** **13 / 13** checkpoints (95% Clopper-Pearson CI: 75.3%–100.0%)

| Run | Crossing (s) | Checkpoints | Worst-Case Bound Held | Max Late (min) | Expected Median APE |
|---|---:|---:|---:|---:|---:|
| run1_steady | 288.67 | 6 | 6/6 | 0.0 | 3.57% |
| run2_full_open | 82.5 | 3 | 3/3 | 0.0 | 231.6% |
| run3_valve_opened_midrun | 115.0 | 4 | 4/4 | 0.0 | 152.3% |
