"""R1-R3 overrides and the R2 re-plan, with the F rules that shape them."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Optional

from components.component2 import generate_plan, make_recovery_week, strip_hard_sessions
from components.component2.models import HOLD, RACE_WEEK, RECOVERY, TAPER, Message, PlanResult, Week

from .history import h1_loads, regovern
from .models import NONE, RECOVERY_ACTION, ControllerState

PAIN_ADVISORY = Message("PAIN_SEE_PROFESSIONAL",
                        "You reported pain or an injury that changes how you run. Please see a doctor or "
                        "physiotherapist before training hard again (R1).")
PASS_THROUGH = ("BELOW_ENTRY_MINIMUM", "PLAN_SHORTER_THAN_MINIMUM")


def apply_recovery(plan: PlanResult, nxt: Week, rule: str, state: ControllerState,
                   cfg: Any) -> tuple[PlanResult, str, list[str], list[Message]]:
    """R1 / R3 action on next week, shaped by the F rules.

    Returns (plan, action, extra rule IDs, notes).
    F1: race week is never changed. F2 / B-5: a taper week loses its hard sessions
    but keeps its volume (strip_hard_sessions). F4: R3 on a week that is already a
    recovery week changes nothing. F3: hold weeks go through make_recovery_week,
    which accepts them (checked: it only rejects taper and race weeks).
    """
    hist = h1_loads(state, cfg)
    if nxt.week_type == RACE_WEEK:  # F1 (B-21)
        return plan, NONE, ["F1"], [Message("RACE_WEEK_UNCHANGED",
                                            "Next week is race week; Component 3 does not change it (F1).")]
    if nxt.week_type == TAPER:  # F2, B-5
        return strip_hard_sessions(plan, nxt.label, load_history=hist, intensity_first=cfg.INTENSITY_FIRST_GOVERNOR), RECOVERY_ACTION, ["F2"], [
            Message("TAPER_HARD_SESSIONS_REMOVED", "Next week is a taper week: its hard sessions are made easy "
                                                   "and its taper volume is kept (F2, B-5).")]
    if rule == "R3" and nxt.week_type == RECOVERY:  # F4
        return plan, NONE, ["F4"], [Message("ALREADY_RECOVERY", "Next week is already a recovery week (F4).")]
    # OWN DESIGN (B-14): no hold-week fallback needed; make_recovery_week accepts hold weeks (F3)
    extra = ["F3"] if nxt.week_type == HOLD else []
    return make_recovery_week(plan, nxt.label, load_history=hist, intensity_first=cfg.INTENSITY_FIRST_GOVERNOR), RECOVERY_ACTION, extra, []


@dataclass
class ReplanResult:
    plan: Optional[PlanResult]  # None = re-plan failed, keep the old plan
    km: float
    notes: list[Message] = field(default_factory=list)
    pause: bool = False  # B-18: mean km 0 -> pause
    failure_rule: Optional[str] = None


def replan_km(state: ControllerState, cfg: Any) -> float:
    """R2: mean actual km over the last 4 completed weeks (B-4 for unlogged km).
    B-19: fewer than 4 completed weeks -> the mean of those there are."""
    recent = state.history[-cfg.CHRONIC_WINDOW_WEEKS:]
    return sum(e.actual_km for e in recent) / len(recent) if recent else 0.0


def replan(plan: PlanResult, state: ControllerState, start: date, cfg: Any) -> ReplanResult:
    """R2 re-plan steps (4.2). Called by R2 and by resume().

    New PlanInputs: same distance, race date, predicted times, easy pace, max_hr and
    long-run weekday; start = ``start`` (B-3: the next day; Component 2 A-7 anchors the
    weeks on race day, so the new weeks stay on the same grid); km = mean actual km of
    the last 4 completed weeks (B-4, B-9); recovery answers and injury flag = the latest
    check-in (or the original answers). B-18: override_entry_minimum=True so a plan is
    always made, with BELOW_ENTRY_MINIMUM passed through as a warning.
    """
    km = replan_km(state, cfg)
    if km <= 0:  # B-18
        return ReplanResult(None, km, [Message("REPLAN_FAILED", "No running logged in the last 4 weeks, so "
                                                                "no new plan can be built. The plan is paused (B-18).")],
                            pause=True, failure_rule="B-18")
    ci = state.last_checkin
    inputs = replace(
        plan.inputs, start_date=start, current_weekly_km=km,
        recovery_answers=tuple(ci.recovery_answers) if ci else tuple(state.original_recovery_answers),
        injury_flag=bool(ci.pain) if ci else False, override_entry_minimum=True,
    )
    try:
        new = generate_plan(inputs, plan.context.cfg)
    except ValueError as exc:  # B-19: e.g. fewer than 2 whole weeks left (Component 2 A-28)
        return ReplanResult(None, km, [
            Message("REPLAN_FAILED", f"A new plan could not be built ({exc}); the current plan is kept (B-19)."),
            Message("BREAK_BEFORE_RACE", "You had a break close to race day. Keep runs easy and short."),
        ], failure_rule="B-19")
    if new.status != "OK":  # cannot happen with the override and km > 0; kept as a guard
        return ReplanResult(None, km, [Message("REPLAN_FAILED", f"Component 2 status {new.status}.")],
                            failure_rule="B-18")
    new = regovern(new, new.weeks[0].label, state, cfg)  # H2 with H1 history
    notes = [Message(m.code, m.message) for m in new.warnings if m.code in PASS_THROUGH]
    return ReplanResult(new, km, notes)
