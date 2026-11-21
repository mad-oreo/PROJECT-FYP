# Heat Engine evaluation (EV1-EV6)

Fixtures only: Kuala Lumpur (3.1, 101.7), 21 Aug - 20 Nov 2026, and Cameron Highlands (4.5, 101.4), 22 Oct - 20 Nov 2026, recorded from the Open-Meteo Historical API (`scripts/record_weather_fixtures.py`). WBGT: Liljegren method via pywbgt 3.0.7. Numbers only; no coefficient is chosen here. Weather data by Open-Meteo.com.

## EV1 Threshold verification (W4)

| WBGT | level | label |
|---|---|---|
| 20.99 | 1 | Almost safe |
| 21.00 | 2 | Caution |
| 24.99 | 2 | Caution |
| 25.00 | 3 | Warning |
| 27.99 | 3 | Warning |
| 28.00 | 4 | Severe warning |
| 30.99 | 4 | Severe warning |
| 31.00 | 5 | Danger |

All levels as specified: yes.

## EV2 WBGT check

The library's own published Liljegren test case (kwodzicki/pywbgt, `tests/test_liljegren.py`, reference values for metpy 1.6.3), run through our wrapper with the test's settings (UTC, 1-min averaging, 2 m wind, minimum speed 0.13 m/s).

| case | our WBGT (C) | library reference (C) | difference |
|---|---|---|---|
| 1 | 27.2186 | 27.2186 | 0.0000 |
| 2 | 33.5847 | 33.5847 | 0.0000 |

Reproduced within 0.001 C: yes.

## EV3 Hour-of-day profile, Kuala Lumpur, 92 days

Median WBGT and % of hours at each level, per clock hour (each hourly value covers [hour, hour+1)).

| hour | median WBGT | % L1 | % L2 | % L3 | % L4 | % L5 |
|---|---|---|---|---|---|---|
| 05:00 | 24.3 | 0 | 91 | 9 | 0 | 0 |
| 06:00 | 24.2 | 0 | 97 | 3 | 0 | 0 |
| 07:00 | 24.1 | 0 | 96 | 4 | 0 | 0 |
| 08:00 | 25.5 | 0 | 23 | 77 | 0 | 0 |
| 09:00 | 27.9 | 0 | 2 | 52 | 46 | 0 |
| 10:00 | 30.2 | 0 | 0 | 11 | 78 | 11 |
| 11:00 | 31.7 | 0 | 0 | 4 | 30 | 65 |
| 12:00 | 32.3 | 0 | 0 | 2 | 22 | 76 |
| 13:00 | 32.2 | 0 | 0 | 0 | 18 | 82 |
| 14:00 | 31.7 | 0 | 0 | 1 | 27 | 72 |
| 15:00 | 31.4 | 0 | 0 | 0 | 40 | 60 |
| 16:00 | 30.5 | 0 | 0 | 3 | 63 | 34 |
| 17:00 | 29.5 | 0 | 0 | 17 | 79 | 3 |
| 18:00 | 28.2 | 0 | 0 | 45 | 55 | 0 |
| 19:00 | 26.5 | 0 | 4 | 90 | 5 | 0 |
| 20:00 | 26.2 | 0 | 5 | 95 | 0 | 0 |
| 21:00 | 26.0 | 0 | 13 | 87 | 0 | 0 |

## EV4 Scenario runs (first 2 plan weeks per persona)

Counts of sessions where each rule fired. Per-session detail (levels, adjusted paces, best times, swaps) is in `reports/heat_evaluation.csv`.

| usual run time | persona | location | sessions | W7 applied | pace slowed (> 0.5 s/km) | W8 effort mode | W9 better time | W10 safety swap |
|---|---|---|---|---|---|---|---|---|
| 06:30 | P01 | Kuala Lumpur | 6 | 6 | 4 | 0 | 0 | 0 |
| 06:30 | P01 | Cameron Highlands | 6 | 6 | 0 | 0 | 0 | 0 |
| 06:30 | P02 | Kuala Lumpur | 6 | 6 | 4 | 0 | 0 | 0 |
| 06:30 | P02 | Cameron Highlands | 6 | 6 | 0 | 0 | 0 | 0 |
| 06:30 | P03 | Kuala Lumpur | 8 | 8 | 4 | 0 | 0 | 0 |
| 06:30 | P03 | Cameron Highlands | 8 | 8 | 0 | 0 | 0 | 0 |
| 06:30 | P04 | Kuala Lumpur | 6 | 6 | 3 | 0 | 0 | 0 |
| 06:30 | P04 | Cameron Highlands | 6 | 6 | 0 | 0 | 0 | 0 |
| 06:30 | P05 | Kuala Lumpur | 8 | 8 | 3 | 0 | 0 | 0 |
| 06:30 | P05 | Cameron Highlands | 8 | 8 | 0 | 0 | 0 | 0 |
| 06:30 | P06 | Kuala Lumpur | 10 | 10 | 5 | 0 | 0 | 0 |
| 06:30 | P06 | Cameron Highlands | 10 | 10 | 0 | 0 | 0 | 0 |
| 06:30 | P07 | Kuala Lumpur | 6 | 6 | 4 | 0 | 0 | 0 |
| 06:30 | P07 | Cameron Highlands | 6 | 6 | 0 | 0 | 0 | 0 |
| 06:30 | P08 | Kuala Lumpur | 8 | 8 | 4 | 0 | 0 | 0 |
| 06:30 | P08 | Cameron Highlands | 8 | 8 | 0 | 0 | 0 | 0 |
| 06:30 | P09 | Kuala Lumpur | 10 | 10 | 5 | 0 | 0 | 0 |
| 06:30 | P09 | Cameron Highlands | 10 | 10 | 0 | 0 | 0 | 0 |
| 06:30 | P10 | Kuala Lumpur | 8 | 8 | 3 | 0 | 0 | 0 |
| 06:30 | P10 | Cameron Highlands | 8 | 8 | 0 | 0 | 0 | 0 |
| 06:30 | P12 | Kuala Lumpur | 6 | 6 | 4 | 0 | 0 | 0 |
| 06:30 | P12 | Cameron Highlands | 6 | 6 | 0 | 0 | 0 | 0 |
| 06:30 | P13 | Kuala Lumpur | 8 | 8 | 6 | 0 | 0 | 0 |
| 06:30 | P13 | Cameron Highlands | 8 | 8 | 0 | 0 | 0 | 0 |
| 06:30 | P14 | Kuala Lumpur | 10 | 10 | 5 | 0 | 0 | 0 |
| 06:30 | P14 | Cameron Highlands | 10 | 10 | 0 | 0 | 0 | 0 |
| 17:30 | P01 | Kuala Lumpur | 6 | 1 | 0 | 5 | 6 | 5 |
| 17:30 | P01 | Cameron Highlands | 6 | 6 | 0 | 0 | 6 | 0 |
| 17:30 | P02 | Kuala Lumpur | 6 | 1 | 0 | 5 | 6 | 5 |
| 17:30 | P02 | Cameron Highlands | 6 | 6 | 0 | 0 | 6 | 0 |
| 17:30 | P03 | Kuala Lumpur | 8 | 2 | 0 | 6 | 8 | 6 |
| 17:30 | P03 | Cameron Highlands | 8 | 8 | 0 | 0 | 8 | 0 |
| 17:30 | P04 | Kuala Lumpur | 6 | 1 | 0 | 5 | 6 | 5 |
| 17:30 | P04 | Cameron Highlands | 6 | 6 | 0 | 0 | 6 | 0 |
| 17:30 | P05 | Kuala Lumpur | 8 | 2 | 0 | 6 | 8 | 6 |
| 17:30 | P05 | Cameron Highlands | 8 | 8 | 0 | 0 | 8 | 0 |
| 17:30 | P06 | Kuala Lumpur | 10 | 3 | 0 | 7 | 10 | 7 |
| 17:30 | P06 | Cameron Highlands | 10 | 10 | 0 | 0 | 10 | 0 |
| 17:30 | P07 | Kuala Lumpur | 6 | 1 | 0 | 5 | 6 | 5 |
| 17:30 | P07 | Cameron Highlands | 6 | 6 | 0 | 0 | 6 | 0 |
| 17:30 | P08 | Kuala Lumpur | 8 | 2 | 0 | 6 | 8 | 6 |
| 17:30 | P08 | Cameron Highlands | 8 | 8 | 0 | 0 | 8 | 0 |
| 17:30 | P09 | Kuala Lumpur | 10 | 3 | 0 | 7 | 10 | 7 |
| 17:30 | P09 | Cameron Highlands | 10 | 10 | 0 | 0 | 10 | 0 |
| 17:30 | P10 | Kuala Lumpur | 8 | 2 | 0 | 6 | 8 | 6 |
| 17:30 | P10 | Cameron Highlands | 8 | 8 | 0 | 0 | 8 | 0 |
| 17:30 | P12 | Kuala Lumpur | 6 | 1 | 0 | 5 | 6 | 5 |
| 17:30 | P12 | Cameron Highlands | 6 | 6 | 0 | 0 | 6 | 0 |
| 17:30 | P13 | Kuala Lumpur | 8 | 2 | 0 | 6 | 8 | 6 |
| 17:30 | P13 | Cameron Highlands | 8 | 8 | 0 | 0 | 8 | 0 |
| 17:30 | P14 | Kuala Lumpur | 10 | 3 | 0 | 7 | 10 | 7 |
| 17:30 | P14 | Cameron Highlands | 10 | 10 | 0 | 0 | 10 | 0 |

Totals: 400 sessions; W7 applied 324 (pace slowed 54), W8 76, W9 200, W10 76.

Readable example, P03, usual run time 06:30:

| location | date | session | WBGT mean / max | level | target | better time | swaps |
|---|---|---|---|---|---|---|---|
| Kuala Lumpur | 2026-11-03 | Easy 7.0 km @ 6:40/km + 6 strides | 23.68 / 23.71 | 2 | 6:40/km -> 6:40/km | - | - |
| Kuala Lumpur | 2026-11-05 | Easy 7.0 km @ 6:40/km | 23.69 / 23.75 | 2 | 6:40/km -> 6:40/km | - | - |
| Kuala Lumpur | 2026-11-06 | Easy 7.0 km @ 6:40/km + 6 strides | 24.18 / 24.31 | 2 | 6:40/km -> 6:41/km | - | - |
| Kuala Lumpur | 2026-11-08 | Long run 9.0 km @ 6:40/km | 24.0 / 24.05 | 2 | 6:40/km -> 6:41/km | - | - |
| Kuala Lumpur | 2026-11-10 | Easy 7.0 km @ 6:40/km + 6 strides | 23.71 / 23.75 | 2 | 6:40/km -> 6:40/km | - | - |
| Kuala Lumpur | 2026-11-12 | Easy 7.0 km @ 6:40/km | 24.69 / 24.72 | 2 | 6:40/km -> 6:43/km | - | - |
| Kuala Lumpur | 2026-11-13 | Easy 7.0 km @ 6:40/km + 6 strides | 24.52 / 24.56 | 2 | 6:40/km -> 6:43/km | - | - |
| Kuala Lumpur | 2026-11-15 | Long run 9.0 km @ 6:40/km | 23.64 / 23.64 | 2 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-03 | Easy 7.0 km @ 6:40/km + 6 strides | 14.78 / 14.83 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-05 | Easy 7.0 km @ 6:40/km | 15.39 / 15.44 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-06 | Easy 7.0 km @ 6:40/km + 6 strides | 15.0 / 15.01 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-08 | Long run 9.0 km @ 6:40/km | 14.53 / 14.54 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-10 | Easy 7.0 km @ 6:40/km + 6 strides | 14.37 / 14.4 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-12 | Easy 7.0 km @ 6:40/km | 15.59 / 15.7 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-13 | Easy 7.0 km @ 6:40/km + 6 strides | 15.27 / 15.34 | 1 | 6:40/km -> 6:40/km | - | - |
| Cameron Highlands | 2026-11-15 | Long run 9.0 km @ 6:40/km | 15.76 / 15.81 | 1 | 6:40/km -> 6:40/km | - | - |

Readable example, P03, usual run time 17:30:

| location | date | session | WBGT mean / max | level | target | better time | swaps |
|---|---|---|---|---|---|---|---|
| Kuala Lumpur | 2026-11-03 | Easy 7.0 km @ 6:40/km + 6 strides | 29.48 / 29.76 | 4 | effort RPE 3-4 | 07:00 | Move to 07:00 (Level 2); Run on a treadmill |
| Kuala Lumpur | 2026-11-05 | Easy 7.0 km @ 6:40/km | 27.12 / 27.71 | 3 | 6:40/km -> 6:40/km | 07:00 | - |
| Kuala Lumpur | 2026-11-06 | Easy 7.0 km @ 6:40/km + 6 strides | 27.79 / 28.4 | 4 | effort RPE 3-4 | 07:00 | Move to 07:00 (Level 2); Run on a treadmill |
| Kuala Lumpur | 2026-11-08 | Long run 9.0 km @ 6:40/km | 28.23 / 30.02 | 4 | effort RPE 3-4 | 06:00 | Move to 06:00 (Level 2); Run on a treadmill |
| Kuala Lumpur | 2026-11-10 | Easy 7.0 km @ 6:40/km + 6 strides | 28.59 / 29.27 | 4 | effort RPE 3-4 | 07:00 | Move to 07:00 (Level 2); Run on a treadmill |
| Kuala Lumpur | 2026-11-12 | Easy 7.0 km @ 6:40/km | 28.73 / 29.25 | 4 | effort RPE 3-4 | 07:00 | Move to 07:00 (Level 2); Run on a treadmill |
| Kuala Lumpur | 2026-11-13 | Easy 7.0 km @ 6:40/km + 6 strides | 28.97 / 29.56 | 4 | effort RPE 3-4 | 07:00 | Move to 07:00 (Level 2); Run on a treadmill |
| Kuala Lumpur | 2026-11-15 | Long run 9.0 km @ 6:40/km | 26.59 / 27.13 | 3 | 6:40/km -> 6:40/km | 06:00 | - |
| Cameron Highlands | 2026-11-03 | Easy 7.0 km @ 6:40/km + 6 strides | 21.22 / 21.74 | 2 | 6:40/km -> 6:40/km | 07:00 | - |
| Cameron Highlands | 2026-11-05 | Easy 7.0 km @ 6:40/km | 20.8 / 21.5 | 2 | 6:40/km -> 6:40/km | 07:00 | - |
| Cameron Highlands | 2026-11-06 | Easy 7.0 km @ 6:40/km + 6 strides | 22.21 / 22.8 | 2 | 6:40/km -> 6:40/km | 07:00 | - |
| Cameron Highlands | 2026-11-08 | Long run 9.0 km @ 6:40/km | 19.47 / 20.79 | 1 | 6:40/km -> 6:40/km | 06:00 | - |
| Cameron Highlands | 2026-11-10 | Easy 7.0 km @ 6:40/km + 6 strides | 20.51 / 20.86 | 1 | 6:40/km -> 6:40/km | 05:00 | - |
| Cameron Highlands | 2026-11-12 | Easy 7.0 km @ 6:40/km | 21.31 / 21.96 | 2 | 6:40/km -> 6:40/km | 07:00 | - |
| Cameron Highlands | 2026-11-13 | Easy 7.0 km @ 6:40/km + 6 strides | 20.88 / 21.55 | 2 | 6:40/km -> 6:40/km | 07:00 | - |
| Cameron Highlands | 2026-11-15 | Long run 9.0 km @ 6:40/km | 19.89 / 21.19 | 2 | 6:40/km -> 6:40/km | 07:00 | - |

## EV5 Sensitivity of HEAT_PACE_COEF

Adjusted pace at delta WBGT = 1, 2, 4, 6 C (in that order) for each coefficient.

| persona | pace | base | coef 0.003 | coef 0.006 | coef 0.01 | coef 0.019 |
|---|---|---|---|---|---|---|
| P01 | easy | 8:30/km | 8:32/km / 8:33/km / 8:36/km / 8:39/km | 8:33/km / 8:36/km / 8:42/km / 8:48/km | 8:35/km / 8:40/km / 8:50/km / 9:01/km | 8:40/km / 8:49/km / 9:09/km / 9:28/km |
| P01 | threshold (Z4) | 7:30/km | 7:32/km / 7:33/km / 7:36/km / 7:38/km | 7:33/km / 7:36/km / 7:41/km / 7:47/km | 7:35/km / 7:39/km / 7:48/km / 7:57/km | 7:39/km / 7:47/km / 8:05/km / 8:22/km |
| P02 | easy | 7:15/km | 7:16/km / 7:18/km / 7:20/km / 7:23/km | 7:18/km / 7:20/km / 7:25/km / 7:31/km | 7:19/km / 7:24/km / 7:32/km / 7:41/km | 7:23/km / 7:32/km / 7:48/km / 8:05/km |
| P02 | threshold (Z4) | 6:28/km | 6:29/km / 6:30/km / 6:32/km / 6:35/km | 6:30/km / 6:32/km / 6:37/km / 6:42/km | 6:32/km / 6:36/km / 6:43/km / 6:51/km | 6:35/km / 6:43/km / 6:57/km / 7:12/km |
| P03 | easy | 6:40/km | 6:41/km / 6:42/km / 6:45/km / 6:47/km | 6:42/km / 6:45/km / 6:50/km / 6:54/km | 6:44/km / 6:48/km / 6:56/km / 7:04/km | 6:48/km / 6:55/km / 7:10/km / 7:26/km |
| P03 | threshold (Z4) | 5:44/km | 5:45/km / 5:46/km / 5:48/km / 5:50/km | 5:46/km / 5:48/km / 5:52/km / 5:56/km | 5:47/km / 5:51/km / 5:58/km / 6:05/km | 5:51/km / 5:57/km / 6:10/km / 6:23/km |
| P04 | easy | 7:00/km | 7:01/km / 7:03/km / 7:05/km / 7:08/km | 7:03/km / 7:05/km / 7:10/km / 7:15/km | 7:04/km / 7:08/km / 7:17/km / 7:25/km | 7:08/km / 7:16/km / 7:32/km / 7:48/km |
| P04 | threshold (Z4) | 6:03/km | 6:04/km / 6:05/km / 6:07/km / 6:09/km | 6:05/km / 6:07/km / 6:11/km / 6:16/km | 6:06/km / 6:10/km / 6:17/km / 6:25/km | 6:10/km / 6:17/km / 6:30/km / 6:44/km |
| P05 | easy | 7:00/km | 7:01/km / 7:03/km / 7:05/km / 7:08/km | 7:03/km / 7:05/km / 7:10/km / 7:15/km | 7:04/km / 7:08/km / 7:17/km / 7:25/km | 7:08/km / 7:16/km / 7:32/km / 7:48/km |
| P05 | threshold (Z4) | 6:03/km | 6:04/km / 6:05/km / 6:07/km / 6:09/km | 6:05/km / 6:07/km / 6:11/km / 6:16/km | 6:06/km / 6:10/km / 6:17/km / 6:25/km | 6:10/km / 6:17/km / 6:30/km / 6:44/km |
| P06 | easy | 5:50/km | 5:51/km / 5:52/km / 5:54/km / 5:56/km | 5:52/km / 5:54/km / 5:58/km / 6:03/km | 5:54/km / 5:57/km / 6:04/km / 6:11/km | 5:57/km / 6:03/km / 6:17/km / 6:30/km |
| P06 | threshold (Z4) | 4:48/km | 4:49/km / 4:49/km / 4:51/km / 4:53/km | 4:49/km / 4:51/km / 4:55/km / 4:58/km | 4:51/km / 4:53/km / 4:59/km / 5:05/km | 4:53/km / 4:59/km / 5:10/km / 5:21/km |
| P07 | easy | 7:00/km | 7:01/km / 7:03/km / 7:05/km / 7:08/km | 7:03/km / 7:05/km / 7:10/km / 7:15/km | 7:04/km / 7:08/km / 7:17/km / 7:25/km | 7:08/km / 7:16/km / 7:32/km / 7:48/km |
| P07 | threshold (Z4) | 6:03/km | 6:04/km / 6:05/km / 6:07/km / 6:09/km | 6:05/km / 6:07/km / 6:11/km / 6:16/km | 6:06/km / 6:10/km / 6:17/km / 6:25/km | 6:10/km / 6:17/km / 6:30/km / 6:44/km |
| P08 | easy | 6:20/km | 6:21/km / 6:22/km / 6:25/km / 6:27/km | 6:22/km / 6:25/km / 6:29/km / 6:34/km | 6:24/km / 6:28/km / 6:35/km / 6:43/km | 6:27/km / 6:34/km / 6:49/km / 7:03/km |
| P08 | threshold (Z4) | 5:25/km | 5:26/km / 5:27/km / 5:29/km / 5:31/km | 5:27/km / 5:29/km / 5:33/km / 5:37/km | 5:29/km / 5:32/km / 5:38/km / 5:45/km | 5:31/km / 5:38/km / 5:50/km / 6:02/km |
| P09 | easy | 5:30/km | 5:31/km / 5:32/km / 5:34/km / 5:36/km | 5:32/km / 5:34/km / 5:38/km / 5:42/km | 5:33/km / 5:37/km / 5:43/km / 5:50/km | 5:36/km / 5:43/km / 5:55/km / 6:08/km |
| P09 | threshold (Z4) | 4:29/km | 4:30/km / 4:31/km / 4:32/km / 4:34/km | 4:31/km / 4:32/km / 4:35/km / 4:39/km | 4:32/km / 4:34/km / 4:40/km / 4:45/km | 4:34/km / 4:39/km / 4:49/km / 5:00/km |
| P10 | easy | 6:30/km | 6:31/km / 6:32/km / 6:35/km / 6:37/km | 6:32/km / 6:35/km / 6:39/km / 6:44/km | 6:34/km / 6:38/km / 6:46/km / 6:53/km | 6:37/km / 6:45/km / 7:00/km / 7:14/km |
| P10 | threshold (Z4) | 5:38/km | 5:39/km / 5:40/km / 5:42/km / 5:44/km | 5:40/km / 5:42/km / 5:46/km / 5:50/km | 5:41/km / 5:45/km / 5:51/km / 5:58/km | 5:44/km / 5:51/km / 6:03/km / 6:16/km |
| P12 | easy | 7:30/km | 7:31/km / 7:33/km / 7:35/km / 7:38/km | 7:33/km / 7:35/km / 7:41/km / 7:46/km | 7:34/km / 7:39/km / 7:48/km / 7:57/km | 7:39/km / 7:47/km / 8:04/km / 8:21/km |
| P12 | threshold (Z4) | 6:40/km | 6:42/km / 6:43/km / 6:45/km / 6:48/km | 6:43/km / 6:45/km / 6:50/km / 6:55/km | 6:44/km / 6:48/km / 6:56/km / 7:04/km | 6:48/km / 6:56/km / 7:11/km / 7:26/km |
| P13 | easy | 6:40/km | 6:41/km / 6:42/km / 6:45/km / 6:47/km | 6:42/km / 6:45/km / 6:50/km / 6:54/km | 6:44/km / 6:48/km / 6:56/km / 7:04/km | 6:48/km / 6:55/km / 7:10/km / 7:26/km |
| P13 | threshold (Z4) | 5:44/km | 5:45/km / 5:46/km / 5:48/km / 5:50/km | 5:46/km / 5:48/km / 5:52/km / 5:56/km | 5:47/km / 5:51/km / 5:58/km / 6:05/km | 5:51/km / 5:57/km / 6:10/km / 6:23/km |
| P14 | easy | 5:20/km | 5:21/km / 5:22/km / 5:24/km / 5:26/km | 5:22/km / 5:24/km / 5:28/km / 5:32/km | 5:23/km / 5:26/km / 5:33/km / 5:39/km | 5:26/km / 5:32/km / 5:44/km / 5:56/km |
| P14 | threshold (Z4) | 4:16/km | 4:17/km / 4:18/km / 4:20/km / 4:21/km | 4:18/km / 4:20/km / 4:23/km / 4:26/km | 4:19/km / 4:22/km / 4:27/km / 4:32/km | 4:21/km / 4:26/km / 4:36/km / 4:46/km |

On the KL fixture: delta WBGT = 60-min W5 mean from the usual run time minus that day's 30-day baseline (negative deltas count as 0, E-5), over the last 62 fixture days; resulting slow-down at the median / 90th-percentile delta.

| usual run time | median delta | 90th pct delta | max delta | coef 0.003 | coef 0.006 | coef 0.01 | coef 0.019 |
|---|---|---|---|---|---|---|---|
| 06:30 | 0.00 | 0.43 | 0.93 | +0.0% / +0.1% | +0.0% / +0.3% | +0.0% / +0.4% | +0.0% / +0.8% |
| 17:30 | 0.00 | 0.21 | 0.85 | +0.0% / +0.1% | +0.0% / +0.1% | +0.0% / +0.2% | +0.0% / +0.4% |

## EV6 Non-regression

- Heat off: Component 2 reports (`reports/plans`, `reports/persona_report.md`) and the Component 3 simulation (`reports/c3_simulation.*`) regenerate byte-identical (checked when this code was committed; `git status` shows no report change).
- Heat on, weather attached to SC1-SC8 logs: 104 runs (every persona x scenario, seed 0), 1544 weekly records; records that differ outside `notes` / `user_message`: 0; records whose notes or message changed: 0. (The simulated logs use each zone's target RPE, so they never trigger N1 or an M5 failure and W13 has nothing to change; W13 itself is exercised in `tests/test_heat.py`.)

## Limitations

- WBGT is estimated from model weather, not measured on site (Racinais et al., 2023).
- Grid weather, not microclimate.
- The coefficients come from marathon races and from Twb / sWBGT / WBGT, but are applied here to training sessions using WBGT.
- The ability effect is contested, so one slope is used for everyone.
- No real-runner validation.
