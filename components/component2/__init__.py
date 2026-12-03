"""PACU Component 2: staged crisp IF-THEN training plan engine.

Public API:
- generate_plan(inputs, cfg=config) -> PlanResult          (Section 5 pipeline)
- govern_week(week, previous_loads, config) -> Week         (G1-G3, Component 3 hook, G5)
- make_recovery_week(plan, week_label) -> PlanResult        (Component 3 hook, A-30)
- change_long_run_day(plan, new_weekday, from_week_label)   (Component 3 hook, A-26)
- clear_injury_flag(plan, from_week_label) -> PlanResult    (Component 3 hook, A-9)
Component 3 additions (Component 3 brief, Section 7.2):
- scale_week(plan, week_label, factor) -> PlanResult        (C3 K1)
- cap_week_level(plan, week_label, max_level_km)            (C3 K4)
- advance_progression(plan, from_week_label)                (C3 U1)
- regovern_from(plan, week_label, load_history)             (C3 H2)
- strip_hard_sessions(plan, week_label)                     (C3 B-5)
"""
from .engine import (
    advance_progression, cap_week_level, change_long_run_day, clear_injury_flag, generate_plan, make_recovery_week,
    regovern_from, scale_week, strip_hard_sessions,
)
from .governor import govern_week
from .models import PlanInputs, PlanResult, Session, Week

__all__ = [
    "PlanInputs", "PlanResult", "Session", "Week",
    "generate_plan", "govern_week", "make_recovery_week", "change_long_run_day", "clear_injury_flag",
    "scale_week", "cap_week_level", "advance_progression", "regovern_from", "strip_hard_sessions",
]
