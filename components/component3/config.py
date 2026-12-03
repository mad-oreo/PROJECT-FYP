"""PACU Component 3 configuration: every number the weekly controller uses.

Each constant names its rule ID and its source:
- ``LIT: <source>``: literature-based, using only the sources in the Component 3
  brief, Section 11 (Connor et al., 2022; Zhou & Zhou, 2025; Smyth et al., 2022;
  Feely et al., 2023; Campos et al., 2022).
- ``OWN DESIGN (B-n)``: Naji's own design; see ASSUMPTIONS.md, Component 3 section.
- ``DEFINITION``: a scale, unit or numerical tolerance, not a training rule.
- ``FROM COMPONENT 2``: imported from components/component2/config.py, never
  duplicated. Its source tag lives there.
- ``FROM HEAT ENGINE``: imported from components/heat/config.py the same way.

To run with different values (controller modes, tuning) use :func:`with_overrides`,
e.g. ``with_overrides(CONTROLLER_MODE="catch_up")``.
"""
from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Any

from components.component2 import config as c2
from components.heat import config as _heat

# ---------------------------------------------------------------------------
# Imported from Component 2 (never duplicated)
# ---------------------------------------------------------------------------
# K4 / success criterion: ACWR cap 1.5. FROM COMPONENT 2 (G2).
# LIT: Zhou & Zhou (2025): ACWR > 1.5 used as their high-risk threshold.
ACWR_CAP = c2.ACWR_CAP
# M9, H1: ACWR = this week / mean of the previous 4 weeks. FROM COMPONENT 2 (G1).
# LIT: Smyth et al. (2022): ACR = current week / 4-week rolling average, which Smyth attribute
# to Barros et al. (2017) and Bowen et al. (2019) (cite as secondary) and compute on distance, not
# session-RPE. Supports the 4-week window only. Component 2 tags the same window OWN DESIGN (A-42);
# the two tags should be reconciled (decision for Naji).
CHRONIC_WINDOW_WEEKS = c2.CHRONIC_WINDOW_WEEKS
# M7: recovery bands Low 3-7, Moderate 8-11, High 12-15. FROM COMPONENT 2 (A-34).
RECOVERY_LOW_MAX = c2.RECOVERY_LOW_MAX
RECOVERY_HIGH_MIN = c2.RECOVERY_HIGH_MIN
RECOVERY_Q_COUNT = c2.RECOVERY_Q_COUNT
RECOVERY_Q_MIN = c2.RECOVERY_Q_MIN
RECOVERY_Q_MAX = c2.RECOVERY_Q_MAX
# R1/R3 recovery weeks use Component 2's P4 factor (0.80). FROM COMPONENT 2 (A-40).
RECOVERY_WEEK_FRACTION = c2.RECOVERY_WEEK_FRACTION
# M5: upper end of each zone's RPE range (Z3 -> 6, Z4 -> 8, Z5 -> 10). FROM COMPONENT 2 (Z rules).
ZONE_RPE_RANGE = c2.ZONE_RPE_RANGE
# B-15 simulation: each zone's load RPE (midpoint, e.g. Z2 = 3.5). FROM COMPONENT 2 (A-33).
ZONE_LOAD_RPE = c2.ZONE_LOAD_RPE
DAYS_PER_WEEK = c2.DAYS_PER_WEEK  # FROM COMPONENT 2. DEFINITION
FLOAT_EPS = c2.FLOAT_EPS  # FROM COMPONENT 2. DEFINITION (float tolerance on every threshold)

# ---------------------------------------------------------------------------
# Inputs (Section 3)
# ---------------------------------------------------------------------------
# RPE is an integer 1-10 (CR10 scale, matches the thesis). DEFINITION
RPE_MIN = 1
RPE_MAX = 10

# ---------------------------------------------------------------------------
# Controller mode (Section 8)
# ---------------------------------------------------------------------------
# "open_loop": no adjustments (offline baseline). "catch_up": proportional baseline,
# missed minutes added to next week. LIT: Connor et al. (2022), adapted to week
# level, OWN DESIGN (B-6). "adaptive": all Section 4 rules, the proposed
# controller (default; called "pacu" in the Component 3 brief, Section 8).
CONTROLLER_MODE = "adaptive"
CONTROLLER_MODES = ("open_loop", "catch_up", "adaptive")
# catch_up floor: a target of 0 min is built as this tiny factor, because
# Component 2 cannot build a 0 km week. DEFINITION (numerical stand-in for 0)
CATCHUP_FLOOR_FACTOR = 1e-3

# ---------------------------------------------------------------------------
# M and N rules
# ---------------------------------------------------------------------------
# M6 / N1: an easy or long run logged at RPE >= 5 counts as "too hard".
# LIT: Campos et al. (2022): RPE 5-6 = moderate intensity.
EASY_RPE_FLAG = 5
# N1: at least 2 such runs in a week -> note. OWN DESIGN (B-8)
EASY_RPE_FLAG_COUNT = 2
# N2: rolling compliance over the last 4 weeks < 0.70 -> suggest a new prediction. OWN DESIGN (B-8)
N2_WINDOW = 4
N2_THRESHOLD = 0.70

# ---------------------------------------------------------------------------
# R rules
# ---------------------------------------------------------------------------
# R2: a break of >= 7 days with no run. LIT: Feely et al. (2023): disruption =
# >= 7 days without training. Only the trigger; the re-plan action is OWN DESIGN (B-9).
BREAK_DAYS = 7
# R1: pain in 2 check-ins in a row -> plan paused. OWN DESIGN (B-8)
PAIN_PAUSE_CONSECUTIVE = 2

# ---------------------------------------------------------------------------
# K rules (closed-loop structure: LIT: Connor et al. (2022); easing polarity OWN DESIGN (B-10))
# ---------------------------------------------------------------------------
KP = 0.5  # K1 gain. OWN DESIGN (B-8)
# K1/K4 guard: if the eased next week ends up with a HIGHER post-governor load than the
# same week without the change (governed load is not monotonic in the week level: a
# workout switch plus the A-25 cutoff can convert one version to easy), keep the
# unchanged week. OWN DESIGN (B-25). False = report the raw behaviour.
K_GOVERNOR_GUARD = True
# Governor option used whenever Component 3 re-governs against actual history: an
# over-cap week loses its hard sessions (made easy, volume kept) before volume is
# scaled. Stops the plan collapsing when a runner keeps under-delivering. Component
# 2's own plans are not affected. OWN DESIGN (B-27). False = Component 2's governor as designed.
INTENSITY_FIRST_GOVERNOR = True
# Heat Engine W13 (heat-aware messages): off by default, so Component 3 output is unchanged.
# When on, it edits only notes and user_message, never M, R, K, U or H (E-10).
# DEFINITION (Heat Engine brief, Section 0 rule 4).
HEAT_ENABLED = False
HEAT_MESSAGE_MIN_LEVEL = _heat.HEAT_MSG_MIN_LEVEL  # W13 "hot" = level >= 3. FROM HEAT ENGINE
COORD_DECIMALS = _heat.COORD_DECIMALS  # SessionLog lat/lon are saved rounded (E-1). FROM HEAT ENGINE
DEADBAND = 0.10  # K1/K2 boundary on e. OWN DESIGN (B-8)
OVERDO_STREAK_MAX = 0.20  # K3a/K3b boundary on e. OWN DESIGN (B-8)

# ---------------------------------------------------------------------------
# U rule
# ---------------------------------------------------------------------------
U1_STREAK = 3  # weeks in a row on plan (K2/K3a). OWN DESIGN (B-8)
U1_COOLDOWN_WEEKS = 4  # weeks between two U1 steps. OWN DESIGN (B-8)

# ---------------------------------------------------------------------------
# Simulation (Section 9). Scenario definitions are evaluation design, not
# training rules. OWN DESIGN (B-22) unless tagged LIT.
# ---------------------------------------------------------------------------
# SC8 noise: Gaussian, mean 0, SD = 50% of the planned session.
# LIT: Connor et al. (2022): noise SD = 50% of the optimal session load.
SC8_NOISE_SD = 0.5
# SC8: 30 seeded runs per persona. LIT: Connor et al. (2022): thirty simulations.
SC8_RUNS = 30
# SC8: noisy minutes below 1.0 -> logged as skipped. OWN DESIGN (B-13)
SC8_MIN_DONE_MINUTES = 1.0
SIM_DEFAULT_CHECKIN = (4, 4, 4)  # OWN DESIGN (B-22)
SC2_FROM_WEEK = 3  # OWN DESIGN (B-22)
SC3_WEEK = 6  # OWN DESIGN (B-22)
SC4_FRACTION = 0.70  # OWN DESIGN (B-22)
SC5_FRACTION = 1.30  # OWN DESIGN (B-22)
SC5_EXTRA_MIN = 30.0  # OWN DESIGN (B-22)
SC5_EXTRA_RPE = 3  # OWN DESIGN (B-22)
SC6_WEEK = 5  # OWN DESIGN (B-22)
SC6_ANSWERS = (2, 2, 2)  # OWN DESIGN (B-22)
SC7_PAIN_WEEKS = (7, 8)  # OWN DESIGN (B-22)
SC7_REST_WEEK = 9  # OWN DESIGN (B-17)
SC7_RESUME_WEEK = 10  # OWN DESIGN (B-17)
# Direction check / success criterion 1 tolerance on loads. DEFINITION
LOAD_TOLERANCE = 1e-6


def with_overrides(**overrides: Any) -> SimpleNamespace:
    """A copy of this config with some constants replaced. Unknown names raise."""
    module = sys.modules[__name__]
    values = {k: v for k, v in vars(module).items() if k.isupper()}
    for key, value in overrides.items():
        if key not in values:
            raise AttributeError(f"Unknown config constant: {key}")
        values[key] = value
    if values["CONTROLLER_MODE"] not in values["CONTROLLER_MODES"]:
        raise ValueError(f"CONTROLLER_MODE must be one of {values['CONTROLLER_MODES']}")
    return SimpleNamespace(**values)
