# Component 1 plateau check: extra inputs

Same cleaning (notebook 01), model and settings (notebook 02 app model, HistGradientBoosting); 5-fold CV on train, test scored once per input set. Leakage and race-day columns never used. Synthetic, marathon-only data: this locates the dataset's ceiling, not real-world accuracy.

| Inputs | n | CV MAE | Test MAE | Has PB | First-timer |
|---|---|---|---|---|---|
| Current 11 inputs (app model) | 11 | 11.13 | 11.12 | 10.32 | 16.34 |
| + VO2max | 12 | 11.12 | 11.11 | 10.31 | 16.36 |
| + VO2max, previous marathons | 13 | 11.12 | 11.13 | 10.32 | 16.37 |
| + fitness + 12 training-habit columns | 25 | 11.05 | 11.05 | 10.24 | 16.35 |
| + every non-leaking column | 32 | 10.98 | 10.97 | 10.14 | 16.34 |

Adding every non-leaking column (21 more inputs) lowers CV MAE by 0.15 min. Together with the tuning results (`results/tuning_v2_report.md`: seven model families between 11.10 and 11.46, a full-budget search matching a 20% one), this shows the model has reached the noise floor of this synthetic dataset. VO2max adds no information once personal best and running experience are known.
