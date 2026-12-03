"""H1 and H2: the ACWR history and re-governing future weeks."""
from __future__ import annotations

from datetime import date
from typing import Any, Sequence

from components.component2 import PlanResult, regovern_from

from .logs import logs_in
from .measures import log_km, session_load
from .models import DONE, ControllerState, SessionLog


def h1_loads(state: ControllerState, cfg: Any) -> list[float]:
    """H1: actual weekly loads of every completed week, oldest first. Component 2's
    G6 baseline fills the front only while fewer than 4 weeks are logged."""
    loads = [e.actual_load for e in state.history]
    missing = cfg.CHRONIC_WINDOW_WEEKS - len(loads)
    return [state.baseline_load] * max(missing, 0) + loads


def refresh_partial_entries(state: ControllerState, logs: Sequence[SessionLog], as_of: date,
                            easy_pace_s_per_km: float) -> None:
    """A week cut short by a mid-week R2 is re-counted over all its days once it has ended."""
    for e in state.history:
        if e.partial and e.end_date < as_of:
            done = [x for x in logs_in(logs, e.start_date, e.end_date) if x.status == DONE]
            e.actual_load = sum(session_load(x) for x in done)
            e.actual_minutes = sum(x.minutes or 0.0 for x in done)
            e.actual_km = sum(log_km(x, easy_pace_s_per_km) for x in done)
            e.partial = False


def regovern(plan: PlanResult, next_label: str, state: ControllerState, cfg: Any) -> PlanResult:
    """H2 (B-20): re-govern ``next_label`` and every later week in order, with H1 actual
    loads for completed weeks, then each re-governed week's planned load.

    OWN DESIGN (B-11): this is how later weeks stay safe after a next-week-only change."""
    return regovern_from(plan, next_label, h1_loads(state, cfg), cfg.INTENSITY_FIRST_GOVERNOR)
