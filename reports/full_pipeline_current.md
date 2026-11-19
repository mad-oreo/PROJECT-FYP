# Full pipeline demo: Component 1 -> 2 -> 3 (current)

Model: `models/model.joblib` (HistGradientBoostingRegressor). Synthetic, marathon-only data: the times demonstrate the pipeline, not real-world accuracy.

Demo inputs (not design rules): easy pace = predicted marathon pace + 60 s/km; recovery answers (4, 4, 3); no injury flag; plan 2026-12-07 to race 2027-04-11; current km = the runner's `weekly_km`. Cross-distance conversion: Riegel, exponent 1.06 (`src/riegel.py`; the conversion method is still an open decision).

## Has PB, fast (P25): runner R059153

- Inputs: age 62, Male, weekly_km 43.3, runs/week 3, long run 15.0 km, RHR 80, experience 26 months, PB 3:54:00, course Mixed, injury history No injury.
- Component 1: predicted marathon 4:26:40 (actual in the dataset 4:31:00, error -4.3 min).
- Riegel: 5K 27:48, 10K 57:58, HM 2:07:54, M 4:26:40.

### Component 2: M plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 58.0 / target 58 km, G2 fired 2x, max ACWR 1.48, plan easy share 86%. Warnings: none.

Component 3 (pacu mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 0 | 3 | 0 | 1.49 | 1.46 | 0/0/0 | 53 | 58.0 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.15 | 1.50 | 6/8/0 | 366 | 53.1 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.06 | 1.50 | 9/7/0 | 689 | 49.3 |
| SC8 | 18 | 5 | 3 | 3 | 0 | 0 | 1.68 | 1.50 | 4/0/0 | 98 | 58.0 |

Example week-by-week messages (SC2):

- Week 1: planned 317 min, done 317 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 317 min, done 317 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 317 min, done 243 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 224 min, done 172 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 5: planned 261 min, done 203 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 233 min, done 180 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

## Has PB, median (P50): runner R077876

- Inputs: age 32, Female, weekly_km 20.0, runs/week 3, long run 15.0 km, RHR 80, experience 15 months, PB 4:09:00, course Hilly, injury history No injury.
- Component 1: predicted marathon 4:51:25 (actual in the dataset 4:40:00, error +11.4 min).
- Riegel: 5K 30:23, 10K 1:03:21, HM 2:19:47, M 4:51:25.

### Component 2: M plan

Status **BELOW_ENTRY_MINIMUM**: TRY_5K; TRY_10K; TRY_HM; CHOOSE_LATER_RACE. Component 2 suggests HM, which is built below.

### Component 2: HM plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 39.2 / target 45 km, G2 fired 3x, max ACWR 1.50, plan easy share 87%. Warnings: none.

Component 3 (pacu mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 3 | 3 | 0 | 1.53 | 1.50 | 0/0/0 | 70 | 39.2 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.21 | 1.50 | 3/11/0 | 625 | 39.2 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.06 | 1.50 | 4/12/0 | 536 | 39.2 |
| SC8 | 18 | 4 | 2 | 4 | 0 | 0 | 1.74 | 1.50 | 3/0/0 | 77 | 39.2 |

Example week-by-week messages (SC2):

- Week 1: planned 158 min, done 158 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 158 min, done 158 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 158 min, done 121 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 112 min, done 86 min, rules K1, B-25 -> NONE. "You ran less than planned; next week was already reduced by the safety check, so it stays as it is."
- Week 5: planned 120 min, done 92 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 117 min, done 89 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

## Has PB, slow (P75): runner R023052

- Inputs: age 26, Female, weekly_km 20.0, runs/week 3, long run 15.0 km, RHR 68, experience 13 months, PB 4:51:00, course Mixed, injury history No injury.
- Component 1: predicted marathon 5:11:48 (actual in the dataset 5:08:00, error +3.8 min).
- Riegel: 5K 32:31, 10K 1:07:47, HM 2:29:33, M 5:11:48.

### Component 2: M plan

Status **BELOW_ENTRY_MINIMUM**: TRY_5K; TRY_10K; TRY_HM; CHOOSE_LATER_RACE. The demo follows Component 2's suggestion and builds a HM plan instead.

### Component 2: HM plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 39.2 / target 45 km, G2 fired 3x, max ACWR 1.50, plan easy share 87%. Warnings: none.

Component 3 (pacu mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 2 | 3 | 0 | 1.54 | 1.50 | 0/0/0 | 74 | 39.2 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.21 | 1.50 | 5/9/0 | 667 | 39.2 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.06 | 1.50 | 5/11/0 | 580 | 39.2 |
| SC8 | 18 | 5 | 3 | 4 | 0 | 0 | 1.77 | 1.50 | 4/0/0 | 88 | 39.2 |

Example week-by-week messages (SC2):

- Week 1: planned 168 min, done 168 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 168 min, done 168 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 168 min, done 129 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 119 min, done 91 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 5: planned 133 min, done 100 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 116 min, done 88 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

## First-timer, median: runner R068088

- Inputs: age 35, Male, weekly_km 46.8, runs/week 6, long run 23.3 km, RHR 75, experience 6 months, PB none, course Flat, injury history No injury.
- Component 1: predicted marathon 4:55:24 (actual in the dataset 4:44:00, error +11.4 min).
- Riegel: 5K 30:48, 10K 1:04:13, HM 2:21:41, M 4:55:24.

### Component 2: M plan

Status OK, capacity Standard (C4), N = 18 weeks, hold weeks 0, peak 58.0 / target 58 km, G2 fired 2x, max ACWR 1.49, plan easy share 87%. Warnings: none.

Component 3 (pacu mode):

| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | dir pass/tie/fail | RMSE vs plan | peak km |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SC1 | 18 | 0 | 0 | 2 | 3 | 0 | 1.53 | 1.50 | 0/0/0 | 33 | 58.0 |
| SC2 | 18 | 15 | 0 | 0 | 0 | 0 | 1.15 | 1.50 | 5/9/0 | 334 | 53.2 |
| SC4 | 18 | 17 | 0 | 0 | 0 | 0 | 1.08 | 1.50 | 6/10/0 | 678 | 53.2 |
| SC8 | 18 | 5 | 3 | 3 | 0 | 0 | 1.65 | 1.45 | 3/1/0 | 132 | 58.0 |

Example week-by-week messages (SC2):

- Week 1: planned 374 min, done 374 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 2: planned 374 min, done 374 min, rules K2 -> NONE. "Good week. Next week stays as planned."
- Week 3: planned 374 min, done 287 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 4: planned 265 min, done 203 min, rules K1, B-25 -> NONE. "You ran less than planned; next week was already reduced by the safety check, so it stays as it is."
- Week 5: planned 301 min, done 238 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."
- Week 6: planned 290 min, done 227 min, rules K1 -> SCALE. "You missed 1 session this week, so next week is a bit lighter."

