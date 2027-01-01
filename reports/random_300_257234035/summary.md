# PACU simulation · 300 synthetic runners

All 300 plans were generated without warnings. Each mode processed 4,281 weeks. The table counts next-week prescriptions above PACU's workload cap relative to simulated training history, excluding pauses and replans. Both modes stayed within the cap when measured against their own planned histories.

| Target | Runners | Median predicted time | Weeks per mode | Fixed over cap | Adaptive over cap |
|---|---:|---:|---:|---:|---:|
| 5K | 75 | 0:28:23 | 726 | 41 | 0 |
| 10K | 75 | 0:58:12 | 889 | 64 | 0 |
| HM | 75 | 2:08:22 | 1153 | 84 | 0 |
| M | 75 | 4:26:08 | 1513 | 101 | 0 |

The fixed plan exceeded the cap 290 times across 153 runners. Adaptive plans had zero exceedances and prescribed an average of 96.4% of the original final four weeks' distance, weighting each runner equally.

## How the batch was generated

Seed 257234035. Profiles were sampled without replacement from the synthetic test data and perturbed within model ranges. Filters checked experience against age, long runs against weekly volume and remaining distance per session. Ages ranged from 19 to 65 and weekly volume from 27.8 to 83.9 km. 51 had no recorded marathon best. No current injuries were simulated. These filters favor established runners.

PACU predicted marathon time and converted shorter distances with Riegel. Easy pace was set 40–85 seconds per km slower than predicted marathon pace. Initial recovery varied. Each runner used one SC8 random session disturbance seed shared across modes. These are simulated training outcomes and predicted times. They cannot establish race accuracy or injury prevention.

## Files

- runners.csv contains inputs, predictions in seconds, original plan details and adaptive metrics.
- comparisons.csv contains one row per runner per mode.
- weekly.csv contains adaptive update loads and rules.

Reproduce from the project root using the project Anaconda environment with `python scripts/random_cohort.py 257234035` after moving the existing output folder. Omit the seed for a fresh batch.
