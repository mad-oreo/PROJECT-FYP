# Riegel exponent sensitivity

PACU converts times with Riegel's power law, T2 = T1 x (D2 / D1)^b, with b = 1.06 (`src/riegel.py`; D7, P-2). This table shows what changes at b = 1.07 (the value Vickers & Vertosick, 2016, used for recreational runners) and b = 1.08 (Riegel, 1981, world-class runners). It measures the size of the exponent choice only: the data has no times at 5K, 10K or HM, so which exponent is right for these runners cannot be tested here.

## A. Marathon prediction -> shorter distances (Component 1 pipeline)

### How much slower 1.06 is, by distance (same for every runner)

| Distance | vs 1.07 | vs 1.08 |
|---|---|---|
| 5K | +2.2% | +4.4% |
| 10K | +1.5% | +2.9% |
| HM | +0.7% | +1.4% |

Positive = the 1.06 time is slower. Riegel multiplies by a fixed factor, so the model's own percentage error (MAPE 3.92%, `results/tuning_v2_report.md`) carries over unchanged and the exponent effect comes on top.

### Demo runners (predicted marathon from `reports/full_pipeline_current.json`)

The JSON rounds the predicted marathon to 0.1 min, so times can differ by a second or two from `reports/full_pipeline_current.md`.

Pace change = (1.06 time - other time) / distance: how much slower per km the paces built from that distance are at 1.06.

| Runner | Predicted M | Distance | b = 1.06 | b = 1.07 | b = 1.08 | Pace change vs 1.07 | vs 1.08 |
|---|---|---|---|---|---|---|---|
| R059153 (Has PB, fast (P25)) | 4:26:42 | 5K | 27:48 | 27:13 | 26:39 | +7 s/km | +14 s/km |
| R059153 (Has PB, fast (P25)) | 4:26:42 | 10K | 57:59 | 57:09 | 56:20 | +5 s/km | +10 s/km |
| R059153 (Has PB, fast (P25)) | 4:26:42 | HM | 2:07:55 | 2:07:02 | 2:06:09 | +3 s/km | +5 s/km |
| R077876 (Has PB, median (P50)) | 4:51:24 | 5K | 30:23 | 29:44 | 29:07 | +8 s/km | +15 s/km |
| R077876 (Has PB, median (P50)) | 4:51:24 | 10K | 1:03:21 | 1:02:26 | 1:01:33 | +5 s/km | +11 s/km |
| R077876 (Has PB, median (P50)) | 4:51:24 | HM | 2:19:46 | 2:18:48 | 2:17:50 | +3 s/km | +5 s/km |
| R023052 (Has PB, slow (P75)) | 5:11:48 | 5K | 32:31 | 31:49 | 31:09 | +8 s/km | +16 s/km |
| R023052 (Has PB, slow (P75)) | 5:11:48 | 10K | 1:07:47 | 1:06:49 | 1:05:51 | +6 s/km | +12 s/km |
| R023052 (Has PB, slow (P75)) | 5:11:48 | HM | 2:29:33 | 2:28:31 | 2:27:29 | +3 s/km | +6 s/km |
| R068088 (First-timer, median) | 4:55:24 | 5K | 30:48 | 30:09 | 29:31 | +8 s/km | +15 s/km |
| R068088 (First-timer, median) | 4:55:24 | 10K | 1:04:13 | 1:03:18 | 1:02:24 | +6 s/km | +11 s/km |
| R068088 (First-timer, median) | 4:55:24 | HM | 2:21:41 | 2:20:42 | 2:19:44 | +3 s/km | +6 s/km |

## B. Shorter-race personal best -> marathon equivalent (P-3)

Illustrative personal bests. Here 1.06 gives the **faster** marathon, the direction Vickers & Vertosick (2016, Abstract; Table 4) found too fast for recreational runners.

| PB | b = 1.06 | b = 1.07 | b = 1.08 | 1.06 faster than 1.08 by |
|---|---|---|---|---|
| 5K 25:00 | 3:59:47 | 4:04:57 | 4:10:14 | 10.4 min |
| 5K 30:00 | 4:47:44 | 4:53:56 | 5:00:16 | 12.5 min |
| 5K 35:00 | 5:35:41 | 5:42:56 | 5:50:19 | 14.6 min |
| 10K 50:00 | 3:50:01 | 3:53:21 | 3:56:44 | 6.7 min |
| 10K 1:00:00 | 4:36:01 | 4:40:01 | 4:44:05 | 8.1 min |
| HM 2:00:00 | 4:10:12 | 4:11:56 | 4:13:41 | 3.5 min |
| HM 2:15:00 | 4:41:28 | 4:43:25 | 4:45:24 | 3.9 min |

## Reading

- The exponent matters most where the distance gap is largest: about 4% at 5K, under 1.5% at HM. At 5K that is as large as the model's own error.
- Direction A (the pipeline): 1.06 gives slower short-race times, so Z4/Z5 paces are conservative. Direction B (a 5K/10K PB as input): 1.06 gives a faster marathon equivalent, so the model input leans optimistic.
- 1.06 is kept (D7). This table is the evidence for how much that choice moves the numbers; it is not a test of which exponent is correct.
