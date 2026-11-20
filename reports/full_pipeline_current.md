# Full pipeline demo: Component 1 -> 2 -> 3 (current)

Model: `models/model.joblib` (HistGradientBoostingRegressor). Synthetic, marathon-only data: the times demonstrate the pipeline, not real-world accuracy.

Demo inputs (not design rules): easy pace = predicted marathon pace + 60 s/km; recovery answers (4, 4, 4) at plan creation and in every simulated weekly check-in (Component 3 `SIM_DEFAULT_CHECKIN`); no injury flag; plan 2026-12-07 to race 2027-04-11; current km = the runner's `weekly_km`. Cross-distance conversion: Riegel power law (Riegel, 1981), exponent 1.06 (`src/riegel.py`; P-2: conventional default, so the 5K/10K/HM times are on the slow, conservative side for recreational runners; Vickers & Vertosick, 2016). Handoff rule P-1: a runner with a marathon PB skips the entry minimum (the plan carries a BELOW_ENTRY_MINIMUM warning); first-timers keep the check.

Reading the Component 3 tables: *max actual ACWR* is the runner's logged load ratio. In SC1 (perfect runner) it can sit slightly above 1.5 because logged RPE is a whole number (B-15: 3/4 around a planned 3.5), so a week planned at exactly 1.5 can log a little higher; K4 then holds next week's level. *Max planned ACWR* (what the plan prescribes) never exceeds 1.5.

## Has PB, fast (P25): runner R059153

- Inputs: age 62, Male, weekly_km 43.3, runs/week 3, long run 15.0 km, RHR 80, experience 26 months, PB 3:54:00, course Mixed, injury history No injury.
- Component 1: predicted marathon 4:26:40 (actual in the dataset 4:31:00, error -4.3 min).
- Riegel: 5K 27:48, 10K 57:58, HM 2:07:54, M 4:26:40.

### Component 2: M plan

Status OK, capacity Progressive (C3), N = 18 weeks, hold weeks 0, peak 67.3 / target 75 km, G2 fired 2x, max ACWR 1.49, plan easy share 87%. Warnings: none.

Component 3 (adaptive mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 0 | 3 | 0 | 1.49 | 1.45 | 0/0/0 | 113 | 67.3 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.22 | 1.44 | 14/0/0 | 364 | 61.4 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.10 | 1.50 | 5/11/0 | 657 | 43.3 |
| SC8 | 18 | 9 | 1 | 1 | 0 | 0 | 2.49 | 1.43 | 8/0/0 | 175 | 67.3 |

Example week-by-week messages (SC2):

- Week 1: planned 317 min, done 317 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 317 min, done 317 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 317 min, done 261 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 231 min, done 191 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 5: planned 343 min, done 283 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 343 min, done 283 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

## Has PB, median (P50): runner R077876

- Inputs: age 32, Female, weekly_km 20.0, runs/week 3, long run 15.0 km, RHR 80, experience 15 months, PB 4:09:00, course Hilly, injury history No injury.
- Component 1: predicted marathon 4:51:25 (actual in the dataset 4:40:00, error +11.4 min).
- Riegel: 5K 30:23, 10K 1:03:21, HM 2:19:47, M 4:51:25.

### Component 2: M plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 39.2 / target 58 km, G2 fired 3x, max ACWR 1.50, plan easy share 86%. Warnings: BELOW_ENTRY_MINIMUM.

Component 3 (adaptive mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 0 | 3 | 0 | 1.51 | 1.49 | 0/0/0 | 89 | 39.2 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.21 | 1.50 | 6/8/0 | 333 | 31.3 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.06 | 1.50 | 4/12/0 | 492 | 21.6 |
| SC8 | 18 | 6 | 2 | 3 | 0 | 0 | 1.80 | 1.50 | 4/1/0 | 125 | 39.2 |

Example week-by-week messages (SC2):

- Week 1: planned 158 min, done 158 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 158 min, done 158 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 158 min, done 121 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 112 min, done 86 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 5: planned 184 min, done 141 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 184 min, done 141 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

### Component 2: HM plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 39.2 / target 45 km, G2 fired 3x, max ACWR 1.50, plan easy share 87%. Warnings: none.

Component 3 (adaptive mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 0 | 3 | 0 | 1.51 | 1.49 | 0/0/0 | 89 | 39.2 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.21 | 1.50 | 6/8/0 | 329 | 31.3 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.06 | 1.50 | 3/13/0 | 487 | 22.2 |
| SC8 | 18 | 6 | 2 | 3 | 0 | 0 | 1.80 | 1.50 | 4/1/0 | 123 | 39.2 |

Example week-by-week messages (SC2):

- Week 1: planned 158 min, done 158 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 158 min, done 158 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 158 min, done 121 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 112 min, done 86 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 5: planned 184 min, done 141 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 184 min, done 141 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

## Has PB, slow (P75): runner R023052

- Inputs: age 26, Female, weekly_km 20.0, runs/week 3, long run 15.0 km, RHR 68, experience 13 months, PB 4:51:00, course Mixed, injury history No injury.
- Component 1: predicted marathon 5:11:48 (actual in the dataset 5:08:00, error +3.8 min).
- Riegel: 5K 32:31, 10K 1:07:47, HM 2:29:33, M 5:11:48.

### Component 2: M plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 39.2 / target 58 km, G2 fired 3x, max ACWR 1.50, plan easy share 86%. Warnings: BELOW_ENTRY_MINIMUM.

Component 3 (adaptive mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 0 | 3 | 0 | 1.50 | 1.48 | 0/0/0 | 91 | 39.2 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.21 | 1.50 | 6/8/0 | 342 | 31.3 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.06 | 1.50 | 4/12/0 | 511 | 21.6 |
| SC8 | 18 | 7 | 2 | 3 | 0 | 0 | 1.80 | 1.50 | 5/1/0 | 125 | 39.2 |

Example week-by-week messages (SC2):

- Week 1: planned 168 min, done 168 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 168 min, done 168 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 168 min, done 129 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 119 min, done 91 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 5: planned 196 min, done 150 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 196 min, done 150 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

## First-timer, median: runner R068088

- Inputs: age 35, Male, weekly_km 46.8, runs/week 6, long run 23.3 km, RHR 75, experience 6 months, PB none, course Flat, injury history No injury.
- Component 1: predicted marathon 4:55:24 (actual in the dataset 4:44:00, error +11.4 min).
- Riegel: 5K 30:48, 10K 1:04:13, HM 2:21:41, M 4:55:24.

### Component 2: M plan

Status OK, capacity Progressive (C3), N = 18 weeks, hold weeks 0, peak 70.8 / target 75 km, G2 fired 2x, max ACWR 1.50, plan easy share 86%. Warnings: none.

Component 3 (adaptive mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 0 | 3 | 0 | 1.44 | 1.49 | 0/0/0 | 120 | 70.8 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.16 | 1.41 | 11/3/0 | 393 | 64.6 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.10 | 1.50 | 5/11/0 | 739 | 46.8 |
| SC8 | 18 | 8 | 1 | 1 | 0 | 0 | 2.49 | 1.41 | 8/0/0 | 214 | 70.8 |

Example week-by-week messages (SC2):

- Week 1: planned 374 min, done 374 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 374 min, done 374 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 374 min, done 309 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 273 min, done 226 min, rules K1, B-25 -> NONE. "You ran less than planned; next week was already reduced by the safety check, so it stays as it is."
- Week 5: planned 438 min, done 362 min, rules K1, B-25 -> NONE. "You ran less than planned; next week was already reduced by the safety check, so it stays as it is."
- Week 6: planned 438 min, done 362 min, rules K1, B-25 -> NONE. "You ran less than planned; next week was already reduced by the safety check, so it stays as it is."

