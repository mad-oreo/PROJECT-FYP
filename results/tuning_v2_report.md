# Component 1 retuning (v2)

Same data, 11 inputs and preprocessing as notebook 02. Every choice made on 5-fold CV MAE (train set only); the test set scores the chosen model once. Synthetic, marathon-only data: scores describe this dataset only, not real runners.

## CV MAE of every candidate (train set, minutes; lower is better)

| Candidate | Stage | CV MAE |
|---|---|---|
| Blend (NNLS weights): 0.36 x XGBoost (squared), fine search + 0.29 x XGBoost (squared) + 0.25 x XGBoost (absolute error) + 0.10 x HGB (squared) | 3 blend (nested CV) | 11.095 |
| Blend (equal weights, top 5) | 3 blend | 11.096 |
| XGBoost (squared), fine search | 2 fine search | 11.100 |
| XGBoost (squared) | 1 wide search | 11.101 |
| XGBoost (absolute error) | 1 wide search | 11.106 |
| HGB (squared) | 1 wide search | 11.128 |
| Current model (notebook 02, HGB) | reference | 11.133 |
| HGB (absolute error) | 1 wide search | 11.150 |
| Random forest | 1 wide search | 11.241 |
| Extra trees | 1 wide search | 11.320 |
| Neural network | 1 wide search | 11.460 |
| Linear regression | reference | 12.358 |

**Chosen on CV:** XGBoost (squared), fine search. Saved as `models/model_tuned.joblib` (`models/model.joblib` from notebook 02 is unchanged).

**Is the gain over the current model real?** Paired comparison on the train set, 3 x 5-fold repeated CV (15 folds, both models refitted on each fold): mean MAE gain 0.034 min (SD 0.010, SE 0.003); the chosen model was better on 15 of 15 folds. For scale: 0.05 min = 3 seconds on a 4-5 hour marathon.

## Test set (scored once; the current model and linear regression for comparison)

| Model | Group | n | MAE | RMSE | MAPE (%) | R2 |
|---|---|---|---|---|---|---|
| XGBoost (squared), fine search (CHOSEN on CV) | All | 19380 | 11.10 | 14.17 | 3.92 | 0.823 |
| XGBoost (squared), fine search (CHOSEN on CV) | Has PB | 16809 | 10.30 | 12.92 | 3.63 | 0.852 |
| XGBoost (squared), fine search (CHOSEN on CV) | First-timer | 2571 | 16.38 | 20.55 | 5.82 | 0.639 |
| Current model (notebook 02, HGB) | All | 19380 | 11.12 | 14.20 | 3.93 | 0.822 |
| Current model (notebook 02, HGB) | Has PB | 16809 | 10.32 | 12.96 | 3.64 | 0.851 |
| Current model (notebook 02, HGB) | First-timer | 2571 | 16.34 | 20.52 | 5.80 | 0.640 |
| Linear regression | All | 19380 | 12.40 | 16.17 | 4.42 | 0.770 |
| Linear regression | Has PB | 16809 | 11.07 | 13.95 | 3.93 | 0.828 |
| Linear regression | First-timer | 2571 | 21.11 | 26.42 | 7.59 | 0.403 |
| Mean predictor | All | 19380 | 27.37 | 33.68 | 9.87 | -0.000 |

Best settings per search are in the `Params` column of `results/tuning_v2_cv.csv`; every configuration tried is in `results/tuning_v2_search_*.csv`; the run log is `results/tuning_v2_log.txt`.
