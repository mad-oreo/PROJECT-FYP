"""Section 5 pipeline: run_weekly_update() and resume().

For each completed, unprocessed week, in order:
1. daily R2 check over the week's days (re-plan and stop if it fires);
2. M1-M9; 3. R1 -> R3 (first match); 4. K1-K3, then K4 (only if no R rule);
5. U1; 6. N1, N2; 7. F rules shape the chosen action; 8. H2 re-govern;
9. AdjustmentRecord. After the last completed week, the daily R2 check runs up to
``as_of`` (a break inside the current week).

Component 3 never writes sessions: every change goes through a Component 2 hook,
which rebuilds the week and re-runs Component 2's checks and governor.
"""
from __future__ import annotations

import copy
from datetime import date, timedelta
from typing import Any, Optional, Sequence

from components.component2 import PlanResult, advance_progression, cap_week_level, scale_week
from components.component2.load import baseline_load
from components.component2.models import NORMAL, RACE_WEEK, Message, Week
from components.component2.serialize import plan_to_dict

from . import config as default_config
from .controller import catch_up_factor, k_rules, k_target_level
from .history import h1_loads, refresh_partial_entries, regovern
from .logs import split_outside_plan, validate_log
from .measures import WeekMeasures, day_range, days_since_last_run, first_break_day, measure_week
from .models import (
    ACTIVE, CAP_LEVEL, NONE, PAUSE, PAUSED, REPLAN, SCALE, STEP_FORWARD, AdjustmentRecord, ControllerState,
    HistoryEntry, SessionLog, UpdateResult, WeeklyCheckIn,
)
from .heat_notes import apply_heat_messages
from .notes import n1, n2, user_message
from .overrides import PAIN_ADVISORY, apply_recovery, replan
from .progression import u1_eligible


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def initial_state(plan: PlanResult, cfg: Any = default_config) -> ControllerState:
    """State for a plan that has not been adjusted yet."""
    first = plan.weeks[0].start_date
    return ControllerState(
        plan_version=1, plan_created_on=first, plan_start=first,
        baseline_load=baseline_load(plan.inputs.current_weekly_km, plan.inputs.easy_pace_s_per_km,
                                    plan.context.cfg),
        original_recovery_answers=tuple(plan.inputs.recovery_answers),
    )


def _anchor(state: ControllerState) -> date:
    """M8 counts from the day before the plan, or from the last re-plan / resume (B-19)."""
    start = state.plan_start - timedelta(days=1)
    return state.m8_reset if state.m8_reset is not None and state.m8_reset > start else start


def _next_unprocessed(plan: PlanResult, state: ControllerState) -> Optional[Week]:
    for w in plan.weeks:
        if state.last_processed_end is None or w.end_date > state.last_processed_end:
            return w
    return None


def _week_after(plan: PlanResult, week: Week) -> Optional[Week]:
    i = plan.week_index(week.label)
    return plan.weeks[i + 1] if i + 1 < len(plan.weeks) else None


def _find_checkin(checkins: Sequence[WeeklyCheckIn], version: int, label: str) -> Optional[WeeklyCheckIn]:
    found = None
    for c in checkins:
        if c.week_label == label and c.plan_version == version:
            found = c
    return found


def _validate_checkin(c: WeeklyCheckIn, cfg: Any) -> None:
    a = c.recovery_answers
    if len(a) != cfg.RECOVERY_Q_COUNT or any(
            not isinstance(q, int) or not cfg.RECOVERY_Q_MIN <= q <= cfg.RECOVERY_Q_MAX for q in a):
        raise ValueError(f"Check-in {c.week_label}: recovery_answers must be three integers 1-5")


def _record(w: Week, m: WeekMeasures, state: ControllerState, m8: int) -> AdjustmentRecord:
    return AdjustmentRecord(
        week_label=w.label, plan_version=state.plan_version, week_start=w.start_date, week_end=w.end_date,
        week_type=w.week_type, planned_level_km=w.level_km, planned_km=w.km, planned_load=m.planned_load,
        planned_minutes=m.planned_minutes, actual_load=m.actual_load, actual_minutes=m.actual_minutes,
        actual_km=m.actual_km, compliance=m.compliance, error=m.error, actual_acwr=m.actual_acwr,
        recovery_score=m.recovery_score, recovery_band=m.recovery_band, pain=m.pain, days_since_last_run=m8,
        hard_rpe_on_target=m.hard_rpe_on_target, easy_too_hard_count=m.easy_too_hard_count,
        missed_sessions=m.missed_sessions, streak_before=state.streak, streak_after=state.streak,
    )


def _add_history(state: ControllerState, w: Week, m: WeekMeasures, partial: bool = False) -> None:
    state.history.append(HistoryEntry(
        plan_version=state.plan_version, week_label=w.label, start_date=w.start_date, end_date=w.end_date,
        actual_load=m.actual_load, actual_minutes=m.actual_minutes, actual_km=m.actual_km,
        planned_load=m.planned_load, planned_minutes=m.planned_minutes, partial=partial,
    ))
    state.processed_weeks.append(f"v{state.plan_version}:{w.label}")
    state.last_processed_end = w.end_date


def _fill_next(rec: AdjustmentRecord, before: Optional[Week], after: Optional[Week]) -> None:
    """next-week fields: before = as planned before this update, after = final (post-governor)."""
    if after is None:
        return
    rec.next_week_label = after.label
    if before is not None:
        rec.next_level_km_before, rec.next_load_before = before.level_km, before.load
    rec.next_level_km_after, rec.next_load_after = after.level_km, after.load
    rec.governor_fired = bool(after.governor["fired"])
    rec.governor_factor = after.governor["factor"]
    if after.chronic_load > 0:
        rec.next_pre_governor_acwr = after.governor.get("load_before", after.load) / after.chronic_load
    rec.next_planned_acwr = after.acwr


def _archive(state: ControllerState, plan: PlanResult, superseded_on: date) -> None:
    state.plan_versions.append({
        "version": state.plan_version, "created_on": state.plan_created_on, "superseded_on": superseded_on,
        "reason": state.plan_reason, "plan_json": plan_to_dict(plan),
    })


# ---------------------------------------------------------------------------
# public API
# ---------------------------------------------------------------------------


def run_weekly_update(plan: PlanResult, logs: Sequence[SessionLog], checkins: Sequence[WeeklyCheckIn],
                      as_of: date, state: Optional[ControllerState] = None,
                      cfg: Any = default_config) -> UpdateResult:
    """Process every plan week with end_date < as_of not processed yet, in order (3.3).

    ``logs`` and ``checkins``: everything reported so far (earlier weeks may be included).
    The input plan and state are not modified.
    """
    if plan.status != "OK" or plan.context is None:
        raise ValueError("Component 3 needs a generated Component 2 plan (status OK).")
    state = initial_state(plan, cfg) if state is None else copy.deepcopy(state)
    for log in logs:
        validate_log(log, cfg)
    for c in checkins:
        _validate_checkin(c, cfg)
    logs, ignored = split_outside_plan(logs, state.plan_start)
    notes: list[Message] = []
    if ignored:
        notes.append(Message("LOG_OUTSIDE_PLAN", f"{ignored} log(s) dated before the plan's first week "
                                                 f"were ignored (3.3)."))
    refresh_partial_entries(state, logs, as_of, plan.inputs.easy_pace_s_per_km)
    records: list[AdjustmentRecord] = []
    while True:
        w = _next_unprocessed(plan, state)
        if w is None or w.end_date >= as_of:
            break
        plan, rec = _process_week(plan, w, logs, checkins, as_of, state, cfg)
        apply_heat_messages(rec, w, logs, cfg)  # Heat Engine W13: notes/message only, off by default
        records.append(rec)
    # trailing daily R2 check: a break inside the current week
    if cfg.CONTROLLER_MODE == "adaptive" and state.status == ACTIVE:
        w = _next_unprocessed(plan, state)
        if w is not None and w.week_type != RACE_WEEK and w.start_date < as_of:
            d = first_break_day(day_range(w.start_date, as_of - timedelta(days=1)), logs, _anchor(state), cfg)
            if d is not None:
                plan, rec = _r2(plan, w, d, logs, checkins, as_of, state, cfg)
                records.append(rec)
    return UpdateResult(plan=plan, records=records, state=state, plan_versions=list(state.plan_versions),
                        notes=notes)


def resume(plan: PlanResult, logs: Sequence[SessionLog], checkins: Sequence[WeeklyCheckIn], as_of: date,
           state: ControllerState, cfg: Any = default_config) -> UpdateResult:
    """R1: end a PAUSED plan by running the R2 re-plan, starting on ``as_of`` (B-3, B-17).

    Completed weeks are processed first (as paused weeks). A week in progress is
    recorded as partial history. If the re-plan fails the plan stays paused.
    """
    if state.status != PAUSED:
        raise ValueError("resume() needs a PAUSED plan (R1).")
    res = run_weekly_update(plan, logs, checkins, as_of, state, cfg)
    plan, state = res.plan, res.state
    logs_k, _ = split_outside_plan(logs, state.plan_start)
    w = _next_unprocessed(plan, state)
    day = as_of - timedelta(days=1)
    saved = (len(state.history), len(state.processed_weeks), state.last_processed_end)
    if w is not None and w.start_date <= day:  # the week in progress
        m = measure_week(w, logs_k, None, h1_loads(state, cfg), plan.inputs.easy_pace_s_per_km, cfg, until=day)
        _add_history(state, w, m, partial=w.end_date >= as_of)
    rp = replan(plan, state, as_of, cfg)
    notes = list(res.notes) + rp.notes
    if rp.plan is None:
        # roll back the partial week: it stays unprocessed and gets its PAUSE record when it ends (B-17)
        del state.history[saved[0]:]
        del state.processed_weeks[saved[1]:]
        state.last_processed_end = saved[2]
        notes.append(Message("STILL_PAUSED", "The plan stays paused (R1)."))
        return UpdateResult(plan, res.records, state, list(state.plan_versions), notes)
    _archive(state, plan, day)
    state.plan_version += 1
    state.plan_created_on, state.plan_reason = as_of, "resume after R1 pause (R2 re-plan)"
    state.status, state.consecutive_pain = ACTIVE, 0
    state.streak, state.last_u1_index, state.m8_reset = 0, None, day
    notes.append(Message("RESUMED", f"Plan resumed with a new plan from {as_of.isoformat()} "
                                    f"({rp.km:.1f} km/week, R1 -> R2 re-plan)."))
    return UpdateResult(rp.plan, res.records, state, list(state.plan_versions), notes)


# ---------------------------------------------------------------------------
# one week
# ---------------------------------------------------------------------------


def _r2(plan: PlanResult, w: Week, d: date, logs: Sequence[SessionLog], checkins: Sequence[WeeklyCheckIn],
        as_of: date, state: ControllerState, cfg: Any) -> tuple[PlanResult, AdjustmentRecord]:
    """R2: a break of BREAK_DAYS or more on day ``d`` of week ``w``. Re-plan and stop
    processing this week (no K, U or N rules)."""
    checkin = _find_checkin(checkins, state.plan_version, w.label) if w.end_date < as_of else None
    if checkin is not None:
        state.last_checkin = checkin
    until = min(as_of - timedelta(days=1), w.end_date)
    m = measure_week(w, logs, checkin, h1_loads(state, cfg), plan.inputs.easy_pace_s_per_km, cfg, until=until)
    rec = _record(w, m, state, days_since_last_run(d, logs, _anchor(state)))
    _add_history(state, w, m, partial=w.end_date >= as_of)
    rec.rules_fired.append("R2")
    rec.notes.append(Message("GOAL_MAY_BE_OPTIMISTIC", f"No run for {cfg.BREAK_DAYS} days or more "
                                                       f"(break detected on {d.isoformat()}). Your goal may now "
                                                       f"be optimistic (R2)."))
    if checkin is not None:  # B-26: a break never hides a pain report
        state.consecutive_pain = state.consecutive_pain + 1 if checkin.pain else 0
        if checkin.pain:
            rec.advisories.append(PAIN_ADVISORY)
            rec.notes.append(Message("PAIN_WITH_BREAK", "Pain was reported in the week of the break: the "
                                                        "re-plan pauses hard sessions (injury flag) and the pain "
                                                        "advisory is kept (B-26)."))
    state.streak, state.last_u1_index, state.m8_reset = 0, None, d
    rec.streak_after = 0
    nxt_before = _week_after(plan, w)
    rp = replan(plan, state, d + timedelta(days=1), cfg)
    rec.notes += rp.notes
    if rp.plan is None:
        rec.rules_fired.append(rp.failure_rule or "B-19")
        if rp.pause:
            state.status = PAUSED
            rec.action = PAUSE
        if nxt_before is not None and state.status == ACTIVE:
            plan = regovern(plan, nxt_before.label, state, cfg)
            _fill_next(rec, nxt_before, plan.week(nxt_before.label))
        rec.user_message = user_message(rec.action, rec.rules_fired, m)
        return plan, rec
    _archive(state, plan, d)
    state.plan_version += 1
    state.plan_created_on, state.plan_reason = d + timedelta(days=1), "R2 re-plan"
    rec.action = REPLAN
    _fill_next(rec, nxt_before, rp.plan.weeks[0])
    rec.user_message = user_message(rec.action, rec.rules_fired, m)
    return rp.plan, rec


def _process_week(plan: PlanResult, w: Week, logs: Sequence[SessionLog], checkins: Sequence[WeeklyCheckIn],
                  as_of: date, state: ControllerState, cfg: Any) -> tuple[PlanResult, AdjustmentRecord]:
    mode = cfg.CONTROLLER_MODE
    # 1. daily R2 check (adaptive only, not while paused). F1: in race week only a note.
    # B-26 (Naji, 21 Nov 2026): pain first. If this week's check-in reports pain, R1 handles
    # the week (brief 4.2 priority) and R2 waits: if there is still no run next week, it fires then.
    r2_day = None
    pain_first = False
    if mode == "adaptive" and state.status == ACTIVE:
        r2_day = first_break_day(day_range(w.start_date, w.end_date), logs, _anchor(state), cfg)
        this_checkin = _find_checkin(checkins, state.plan_version, w.label)
        if r2_day is not None and w.week_type != RACE_WEEK and this_checkin is not None and this_checkin.pain:
            pain_first, r2_day = True, None
        if r2_day is not None and w.week_type != RACE_WEEK:
            return _r2(plan, w, r2_day, logs, checkins, as_of, state, cfg)

    # 2. M1-M9
    checkin = _find_checkin(checkins, state.plan_version, w.label)
    m = measure_week(w, logs, checkin, h1_loads(state, cfg), plan.inputs.easy_pace_s_per_km, cfg)
    rec = _record(w, m, state, days_since_last_run(w.end_date, logs, _anchor(state)))
    _add_history(state, w, m)
    week_index = state.weeks_processed - 1
    if checkin is not None:
        state.last_checkin = checkin
    nxt = _week_after(plan, w)

    if mode == "open_loop":  # Section 8: no adjustments ever
        _fill_next(rec, nxt, nxt)
        rec.user_message = "Week recorded."
        return plan, rec
    if mode == "catch_up":
        return _catch_up(plan, w, nxt, m, rec, state, cfg)

    # adaptive
    if state.status == PAUSED:  # B-17
        rec.rules_fired.append("R1")
        rec.action = PAUSE
        rec.notes.append(Message("PLAN_PAUSED", "The plan is paused (R1); no adjustments until resume()."))
        state.consecutive_pain = state.consecutive_pain + 1 if m.pain else 0
        _fill_next(rec, nxt, nxt)
        rec.user_message = user_message(PAUSE, rec.rules_fired, m)
        return plan, rec

    rules, rec_notes, advisories = rec.rules_fired, rec.notes, rec.advisories
    if m.checkin_missing:
        rec_notes.append(Message("NO_CHECKIN", "No check-in this week: recovery treated as Moderate, no pain (B-1)."))
    if pain_first:  # B-26
        rec_notes.append(Message("BREAK_WITH_PAIN", f"No run for {cfg.BREAK_DAYS} days or more and pain reported: the pain rule "
                                                    "applies first (R1). If you are still not running next week, "
                                                    "the plan is rebuilt (R2)."))
    if r2_day is not None:  # race week (F1)
        rules += ["R2", "F1"]
        rec_notes.append(Message("BREAK_BEFORE_RACE", f"You had a break of {cfg.BREAK_DAYS} days or more just before the race. "
                                                      "Keep runs easy and short (R2, F1)."))
    state.consecutive_pain = state.consecutive_pain + 1 if m.pain else 0
    is_race = w.week_type == RACE_WEEK or nxt is None
    hist_plan = plan  # plan before any change (next_*_before)
    if nxt is not None and not is_race:
        # OWN DESIGN (B-11): K changes touch next week only; later weeks are protected by this
        # re-govern (H2), not by carrying the change forward.
        plan = regovern(plan, nxt.label, state, cfg)  # H2 (B-20), also the B-16 counterfactual
    cf_plan = plan

    # 3. R rules (first match)
    r_fired = None
    if m.pain:
        r_fired = "R1"
        rules.append("R1")
        advisories.append(PAIN_ADVISORY)
        if is_race:
            rules.append("F1")  # advisory only
        elif state.consecutive_pain >= cfg.PAIN_PAUSE_CONSECUTIVE:
            state.status = PAUSED
            rec.action = PAUSE
            rec_notes.append(Message("PLAN_PAUSED", f"Pain reported in {state.consecutive_pain} check-ins in a "
                                                    f"row: the plan is paused until resume() (R1)."))
        else:
            plan, rec.action, extra, ns = apply_recovery(plan, nxt, "R1", state, cfg)
            rules += extra
            rec_notes += ns
    elif m.recovery_band == "Low":
        r_fired = "R3"
        rules.append("R3")
        if is_race:
            rules.append("F1")
        else:
            plan, rec.action, extra, ns = apply_recovery(plan, nxt, "R3", state, cfg)
            rules += extra
            rec_notes += ns
    if r_fired:
        state.streak = 0

    # 4. K rules, 5. U1
    elif m.error is None:
        rec_notes.append(Message("NO_PLANNED_LOAD", "No planned minutes this week; K rules skipped (M4)."))
    elif is_race:
        rules.append("F1")  # race week: no K or U changes, nothing after the race
    else:
        kd = k_rules(m, w, nxt, state.streak, cfg)
        rules += kd.rules
        rec_notes += kd.notes
        state.streak = kd.streak_after
        which, level = k_target_level(kd, nxt)
        if which is not None and nxt.week_type == RACE_WEEK:  # F1 (B-21): race week is never changed
            rules.append("F1")
            rec_notes.append(Message("RACE_WEEK_UNCHANGED", "Next week is race week; it is not changed (F1)."))
        elif which == "K1":
            plan = scale_week(cf_plan, nxt.label, kd.factor, load_history=h1_loads(state, cfg),
                intensity_first=cfg.INTENSITY_FIRST_GOVERNOR)
            rec.action, rec.factor = SCALE, kd.factor
        elif which == "K4":
            plan = cap_week_level(cf_plan, nxt.label, level, load_history=h1_loads(state, cfg),
                intensity_first=cfg.INTENSITY_FIRST_GOVERNOR)
            rec.action = CAP_LEVEL
            if kd.factor is not None:
                rec.factor = kd.factor
        if which is not None and rec.action in (SCALE, CAP_LEVEL):
            cf_load = cf_plan.week(nxt.label).load
            rec.next_load_counterfactual = cf_load  # B-16
            if cfg.K_GOVERNOR_GUARD and plan.week(nxt.label).load > cf_load + cfg.LOAD_TOLERANCE:  # B-25
                rules.append("B-25")
                rec_notes.append(Message("K_GOVERNOR_GUARD", "After the governor, the eased week would have been "
                                                             "harder than the unchanged week, so the unchanged week "
                                                             "is kept (B-25)."))
                plan, rec.action = cf_plan, NONE
        if u1_eligible(state.streak, m, week_index, state.last_u1_index, w, nxt, cfg):
            rules.append("U1")
            new = advance_progression(plan, nxt.label, load_history=h1_loads(state, cfg),
                intensity_first=cfg.INTENSITY_FIRST_GOVERNOR)
            changed = any(abs(a.level_km - b.level_km) > cfg.FLOAT_EPS for a, b in zip(plan.weeks, new.weeks))
            if changed:
                plan, rec.action = new, STEP_FORWARD
            else:
                rec_notes.append(Message("U1_NO_EFFECT", "No volume step is left before the taper (the "
                                                         "remaining levels are all equal); U1 changes nothing."))
            state.streak, state.last_u1_index = 0, week_index

    # 6. N rules
    for note in (n1(m, cfg), n2(state.history, cfg)):
        if note is not None:
            rules.append("N1" if note.code == "EASY_RUNS_TOO_HARD" else "N2")
            rec_notes.append(note)
    if not rules:
        rules.append("NONE")  # cannot happen in adaptive mode; kept so rules_fired is never empty
    rec.streak_after = state.streak
    _fill_next(rec, hist_plan.week(nxt.label) if nxt is not None else None,
               plan.week(nxt.label) if nxt is not None else None)
    rec.user_message = user_message(rec.action, rules, m)
    return plan, rec


def _catch_up(plan: PlanResult, w: Week, nxt: Optional[Week], m: WeekMeasures, rec: AdjustmentRecord,
              state: ControllerState, cfg: Any) -> tuple[PlanResult, AdjustmentRecord]:
    """Section 8 catch_up: missed minutes added to next week (B-6, B-12). No R, U or N
    rules. Goes through the Component 2 governor; the pre-governor ACWR is recorded."""
    before = nxt
    if nxt is None or nxt.week_type == RACE_WEEK or m.error is None:
        if nxt is not None:
            plan = regovern(plan, nxt.label, state, cfg)
        _fill_next(rec, before, plan.week(nxt.label) if nxt is not None else None)
        rec.user_message = "Week recorded."
        return plan, rec
    plan = regovern(plan, nxt.label, state, cfg)  # H2 (B-20)
    from .measures import planned_minutes
    f, floor = catch_up_factor(m, planned_minutes(plan.week(nxt.label)), cfg)
    rec.rules_fired.append("CATCHUP")
    if floor:
        rec.notes.append(Message("CATCHUP_FLOOR", "Catch-up target below 0 min; floored (Section 8)."))
    if abs(f - 1.0) > cfg.FLOAT_EPS:
        plan = scale_week(plan, nxt.label, f, rule="C3:CATCHUP", load_history=h1_loads(state, cfg),
                intensity_first=cfg.INTENSITY_FIRST_GOVERNOR)
        rec.action, rec.factor = SCALE, f
    _fill_next(rec, before, plan.week(nxt.label))
    rec.user_message = user_message(rec.action, rec.rules_fired, m)
    return plan, rec
