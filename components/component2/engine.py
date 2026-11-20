"""Section 5 pipeline and the Component 3 hooks (Section 7).

Pipeline: validate -> capacity (C) -> entry check (V4) -> N, hold weeks, dates
(P1, P2, P2b) -> phases (P3) and taper (T1) -> levels (V1-V3, P4, T2) -> for each
week: layout, long run, hard sessions, easy runs, P6, loads, governor -> summary.
"""
from __future__ import annotations

import copy
from typing import Any, Optional

from . import config as default_config
from .capacity import decide_capacity
from .governor import govern_week
from .load import baseline_load
from .models import (
    HARD, HOLD, LONG, NORMAL, RACE_WEEK, RECOVERY, TAPER, Message, PlanContext, PlanInputs, PlanResult, WeekSpec,
)
from .phases import phase_lengths, plan_phases, taper_length
from .plan_calendar import length_messages, plan_calendar
from .sessions import build_week
from .taper import taper_levels
from .volume import below_entry_minimum, entry_suggestions, peak_target_km, weekly_levels
from .zones import build_paces, fmt_pace, fmt_time, predicted_paces

INJURY_ADVISORY = ("Hard sessions are paused while you report an injury or illness. Please see a doctor "
                   "or physiotherapist. They will be added back when your weekly check-in is clear.")


# ---------------------------------------------------------------------------
# Step 1: validation
# ---------------------------------------------------------------------------


def validate(inputs: PlanInputs, cfg: Any) -> list[Message]:
    """Section 3 validation. Raises ValueError for invalid inputs; returns warnings."""
    if inputs.target_distance not in cfg.DISTANCES:
        raise ValueError(f"target_distance must be one of {cfg.DISTANCES}")
    missing = [d for d in cfg.DISTANCES if d not in inputs.predicted_times_s]
    if missing:
        raise ValueError(f"predicted_times_s is missing {missing}")
    if any(inputs.predicted_times_s[d] <= 0 for d in cfg.DISTANCES):
        raise ValueError("predicted times must be positive")
    if inputs.easy_pace_s_per_km <= 0:
        raise ValueError("easy_pace_s_per_km must be positive")
    if inputs.current_weekly_km < 0:
        raise ValueError("current_weekly_km must be >= 0")
    if len(inputs.recovery_answers) != cfg.RECOVERY_Q_COUNT or any(
        not isinstance(q, int) or not cfg.RECOVERY_Q_MIN <= q <= cfg.RECOVERY_Q_MAX for q in inputs.recovery_answers
    ):
        raise ValueError(f"recovery_answers must be three integers {cfg.RECOVERY_Q_MIN}-{cfg.RECOVERY_Q_MAX}")
    if not inputs.race_date > inputs.start_date:
        raise ValueError("race_date must be after start_date")
    if inputs.long_run_weekday is not None and inputs.long_run_weekday not in range(7):
        raise ValueError("long_run_weekday must be 0-6 (Mon=0) or None")
    if inputs.max_hr is not None and inputs.max_hr <= 0:
        raise ValueError("max_hr must be positive")
    warnings = []
    marathon_pace = predicted_paces(inputs.predicted_times_s, cfg)["M"]
    if inputs.easy_pace_s_per_km < marathon_pace:
        warnings.append(Message(
            "EASY_PACE_TOO_FAST",
            f"Easy pace {fmt_pace(inputs.easy_pace_s_per_km)} is faster than the predicted marathon pace "
            f"{fmt_pace(marathon_pace)}; easy runs may be too hard.",
        ))
    return warnings


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------


def generate_plan(inputs: PlanInputs, cfg: Any = default_config) -> PlanResult:
    """Run the full Component 2 pipeline (Section 5) and return a PlanResult."""
    warnings = validate(inputs, cfg)
    capacity, c_rule, score = decide_capacity(inputs.current_weekly_km, inputs.recovery_answers, cfg)
    distance = inputs.target_distance
    plan = PlanResult(status="OK", inputs=inputs, recovery_score=score, capacity=capacity, c_rule=c_rule,
                      track=cfg.TRACK_OF[distance], warnings=warnings)
    if inputs.injury_flag:
        plan.advisories.append(Message("INJURY_FLAG", INJURY_ADVISORY))  # OWN DESIGN (A-9)

    # V4 entry check. OWN DESIGN (A-11): no plan below the minimum unless overridden
    if below_entry_minimum(distance, inputs.current_weekly_km, cfg):
        if inputs.override_entry_minimum and inputs.current_weekly_km > 0:
            plan.warnings.append(Message(
                "BELOW_ENTRY_MINIMUM",
                f"{inputs.current_weekly_km:g} km/week is below the {cfg.ENTRY_MIN_KM[distance]:g} km/week entry "
                f"minimum for {distance}; plan generated because the override was set (V4, A-11).",
            ))
        else:
            plan.status = "BELOW_ENTRY_MINIMUM"
            plan.suggestions = entry_suggestions(distance, inputs.current_weekly_km, cfg)
            return plan

    # P1, P2, P2b
    cal = plan_calendar(inputs.start_date, inputs.race_date, cfg)
    plan.N, plan.hold_weeks = cal.n_weeks, cal.hold_weeks
    w, n = length_messages(distance, capacity, cal.n_weeks, cfg)
    plan.warnings += w
    plan.notes += n

    # P3, T1, V1-V3, P4, T2
    phases = plan_phases(cal.n_weeks, distance, cfg)
    plan.phase_lengths = phase_lengths(cal.n_weeks, cfg)
    levels, vnotes = weekly_levels(phases, inputs.current_weekly_km, capacity, distance, cfg)
    plan.notes += vnotes
    levels = taper_levels(levels, phases, cfg)

    # OWN DESIGN (A-43): default long-run day = race weekday
    lrw = inputs.long_run_weekday if inputs.long_run_weekday is not None else inputs.race_date.weekday()
    specs = [
        WeekSpec(label=f"H{j}", plan_index=None, start_date=s, end_date=e, daniels_phase=None, pacu_phase="hold",
                 week_type=HOLD, level_km=float(inputs.current_weekly_km), long_run_weekday=lrw,
                 hard_paused=inputs.injury_flag)
        for j, (s, e) in enumerate(cal.hold_dates, start=1)
    ]
    for ph, lvl, (s, e) in zip(phases, levels, cal.week_dates):
        specs.append(WeekSpec(label=str(ph.plan_index), plan_index=ph.plan_index, start_date=s, end_date=e,
                              daniels_phase=ph.daniels_phase, pacu_phase=ph.pacu_phase, week_type=ph.week_type,
                              level_km=lvl, long_run_weekday=lrw, hard_paused=inputs.injury_flag))

    plan.context = PlanContext(
        inputs=inputs, cfg=cfg, distance=distance, track=cfg.TRACK_OF[distance], capacity=capacity,
        paces=build_paces(inputs, cfg), n_weeks=cal.n_weeks, taper_len=taper_length(distance, cal.n_weeks, cfg),
        phase_lengths=plan.phase_lengths, peak_target_km=peak_target_km(distance, capacity, cfg),
    )
    plan.weeks = []
    for i, spec in enumerate(specs):
        week = build_week(spec, plan.context, plan.weeks, specs)
        govern_week(week, load_history(plan, i), cfg)  # G4: the governor runs last
        plan.weeks.append(week)

    p = plan.context.paces
    plan.race = {
        "date": inputs.race_date, "distance": distance, "km": cfg.DISTANCE_KM[distance],
        "predicted_time_s": inputs.predicted_times_s[distance],
        "predicted_time": fmt_time(inputs.predicted_times_s[distance]), "pace_s_per_km": p.race,
        "rule_trace": ["A-7", "A-4"],
    }
    plan.summary = summarize(plan)
    return plan


def load_history(plan: PlanResult, index: int) -> list[float]:
    """G6 + G1: 4 baseline loads, then the actual loads of weeks before ``index``."""
    ctx_cfg = plan.context.cfg
    base = baseline_load(plan.inputs.current_weekly_km, plan.inputs.easy_pace_s_per_km, ctx_cfg)
    return [base] * ctx_cfg.BASELINE_WEEKS + [w.load for w in plan.weeks[:index]]


# ---------------------------------------------------------------------------
# Summary (A-31 definitions)
# ---------------------------------------------------------------------------


def summarize(plan: PlanResult) -> dict[str, Any]:
    """Summary stats. OWN DESIGN (A-31) for the report definitions."""
    cfg = plan.context.cfg
    weeks = plan.weeks
    plan_weeks = [w for w in weeks if w.spec.plan_index is not None]
    non_taper = [w for w in weeks if w.week_type not in (TAPER, RACE_WEEK)]
    sessions = [s for w in weeks for s in w.sessions]
    peak_reached = max(w.km for w in non_taper)
    total_plan_km = sum(w.km for w in plan_weeks)
    total_plan_easy = sum(w.easy_km for w in plan_weeks)

    # Weekly increase in non-recovery build weeks, each vs. the previous non-recovery plan week.
    increases = []
    prev_nonrec: Optional[float] = None
    for w in plan_weeks:
        if w.week_type in (RECOVERY,):
            continue
        if w.pacu_phase == "build" and w.week_type not in (TAPER, RACE_WEEK) and prev_nonrec:
            increases.append(100.0 * (w.km - prev_nonrec) / prev_nonrec)
        prev_nonrec = w.km

    def count(code: str) -> int:
        return sum(1 for s in sessions if s.has_note(code))

    g2 = [w.label for w in weeks if w.governor["fired"]]
    return {
        "weeks_total": len(weeks),
        "plan_km": total_plan_km,
        "start_km": plan.inputs.current_weekly_km,
        "peak_target_km": plan.context.peak_target_km,
        "peak_level_km": max(w.level_km for w in non_taper),
        "peak_km_reached": peak_reached,
        "reached_peak_target": peak_reached >= plan.context.peak_target_km - cfg.REPORT_KM_TOLERANCE,
        "g2_fire_count": len(g2),
        "g2_weeks": g2,
        "max_acwr": max(w.acwr for w in weeks),
        "min_easy_share": min(w.easy_share for w in weeks),
        "plan_easy_share": total_plan_easy / total_plan_km if total_plan_km else 1.0,  # P7, plan weeks only
        "max_long_run_km": max((s.km for s in sessions if s.slot == LONG), default=0.0),
        "hard_sessions": sum(1 for s in sessions if s.slot == HARD),
        "easy_run_under_30_min": count("EASY_RUN_UNDER_30_MIN"),
        "hard_session_too_small": count("HARD_SESSION_TOO_SMALL"),
        "volume_too_low_for_hard": count("VOLUME_TOO_LOW_FOR_HARD"),
        "long_run_not_longest_weeks": sum(1 for w in weeks if w.has_note("LONG_RUN_NOT_LONGEST")),
        "avg_build_increase_pct": sum(increases) / len(increases) if increases else None,
        "build_increase_weeks": len(increases),
    }


# ---------------------------------------------------------------------------
# Component 3 hooks (Section 7). Each returns a new PlanResult.
# ---------------------------------------------------------------------------


def _copy_plan(plan: PlanResult) -> PlanResult:
    if plan.status != "OK" or plan.context is None:
        raise ValueError("Only a generated plan (status OK) can be adjusted.")
    cfg = plan.context.cfg
    return copy.deepcopy(plan, memo={id(cfg): cfg})  # config is shared, not copied


def _rebuild_from(plan: PlanResult, start: int, history: Optional[list[float]] = None,
                  intensity_first: bool = False) -> None:
    """Rebuild weeks from ``start`` onward from their specs and re-govern in order.

    history: loads of the weeks before ``start`` (oldest first). None = the plan's own
    planned loads after the G6 baseline (Component 2 alone). Component 3 passes its H1
    history (actual loads of completed weeks) through :func:`regovern_from`.
    """
    ctx = plan.context
    specs = [w.spec for w in plan.weeks]
    hist = None if history is None else _pad_history(plan, history)
    for i in range(start, len(plan.weeks)):
        week = build_week(specs[i], ctx, plan.weeks[:i], specs)
        govern_week(week, load_history(plan, i) if hist is None else hist, ctx.cfg, intensity_first)
        plan.weeks[i] = week
        if hist is not None:
            hist.append(week.load)
    plan.summary = summarize(plan)


def _pad_history(plan: PlanResult, history: list[float]) -> list[float]:
    """G6: pad a short history at the front with baseline loads so G1 has 4 weeks."""
    cfg = plan.context.cfg
    hist = list(history)
    missing = cfg.CHRONIC_WINDOW_WEEKS - len(hist)
    if missing > 0:
        base = baseline_load(plan.inputs.current_weekly_km, plan.inputs.easy_pace_s_per_km, cfg)
        hist = [base] * missing + hist
    return hist


LEVEL_NOTES = ("C3_SCALED", "C3_LEVEL_CAPPED", "C3_STEP_FORWARD")


def _clear_level_notes(spec: WeekSpec) -> None:
    """A new level change replaces the notes of earlier level changes on this week."""
    spec.c3_notes[:] = [m for m in spec.c3_notes if m.code not in LEVEL_NOTES]


def _tag(spec: WeekSpec, rule: str, note: Optional[Message] = None) -> None:
    """Record a Component 3 change on the spec so it survives every rebuild."""
    if rule not in spec.c3_rules:
        spec.c3_rules.append(rule)
    if note is not None:
        spec.c3_notes[:] = [m for m in spec.c3_notes if m.code != note.code] + [note]


def make_recovery_week(plan: PlanResult, week_label: str,
                       load_history: Optional[list[float]] = None,
        intensity_first: bool = False) -> PlanResult:
    """P4-style recovery week on demand (Component 3, weekly recovery score Low).

    OWN DESIGN (A-30): level = 80% of the previous week's planned level; later
    weeks keep their levels (G4) but are rebuilt and re-governed in order, so
    earlier G2 cuts can lift. Taper and race weeks are rejected.
    load_history (Component 3): loads of the weeks before ``week_label`` to govern
    against; None = the plan's own planned loads.
    """
    new = _copy_plan(plan)
    i = new.week_index(week_label)
    spec = new.weeks[i].spec
    if spec.week_type in (TAPER, RACE_WEEK):
        raise ValueError(f"Week {week_label} is a {spec.week_type} week; it is already reduced (A-30).")
    prev_level = new.weeks[i - 1].spec.level_km if i > 0 else float(new.inputs.current_weekly_km)
    spec.level_km = new.context.cfg.RECOVERY_WEEK_FRACTION * prev_level
    spec.week_type = RECOVERY
    _rebuild_from(new, i, load_history, intensity_first)
    new.notes.append(Message("RECOVERY_WEEK_INSERTED",
                             f"Week {week_label} converted to a recovery week (P4, A-30)."))
    return new


def change_long_run_day(plan: PlanResult, new_weekday: int, from_week_label: str) -> PlanResult:
    """S1 mid-plan change: re-lay weeks from ``from_week_label`` onward, keep volumes,
    re-govern. OWN DESIGN (A-26): S2 conflicts with the previous week are resolved
    in the first re-laid week."""
    if new_weekday not in range(7):
        raise ValueError("new_weekday must be 0-6 (Mon=0)")
    new = _copy_plan(plan)
    i = new.week_index(from_week_label)
    for w in new.weeks[i:]:
        w.spec.long_run_weekday = new_weekday
        w.spec.s2_transition = False
    new.weeks[i].spec.s2_transition = i > 0
    _rebuild_from(new, i)
    new.notes.append(Message("LONG_RUN_DAY_CHANGED",
                             f"Long-run day changed to weekday {new_weekday} from week {from_week_label} (S1)."))
    return new


def clear_injury_flag(plan: PlanResult, from_week_label: str) -> PlanResult:
    """A-9: hard sessions are rebuilt from ``from_week_label`` onward and re-governed in order."""
    new = _copy_plan(plan)
    i = new.week_index(from_week_label)
    for w in new.weeks[i:]:
        w.spec.hard_paused = False
    _rebuild_from(new, i)
    new.advisories = [a for a in new.advisories if a.code != "INJURY_FLAG"]
    new.notes.append(Message("INJURY_CLEARED", f"Hard sessions resume from week {from_week_label} (A-9)."))
    return new


# ---------------------------------------------------------------------------
# Component 3 additions (Component 3 brief, Section 7.2). Each returns a new
# PlanResult, rebuilds through the normal pipeline (S, P6, L rules) and re-governs
# in order, so every Component 2 rule still holds. Nothing here runs unless
# Component 3 calls it. The optional load_history (loads of the weeks before the
# changed week) lets Component 3 govern against its H1 actual loads in the same
# rebuild; None = the plan's own planned loads. intensity_first (default False) is
# the Component 3 option B-27: an over-cap week loses hard sessions before volume.
# ---------------------------------------------------------------------------


def _reject_race_week(plan: PlanResult, i: int, what: str) -> None:
    if plan.weeks[i].week_type == RACE_WEEK:
        raise ValueError(f"Week {plan.weeks[i].label} is race week; {what} does not apply (C3 F1).")


def scale_week(plan: PlanResult, week_label: str, factor: float, rule: str = "C3:K1",
               load_history: Optional[list[float]] = None,
        intensity_first: bool = False) -> PlanResult:
    """C3 K1 (and the catch_up baseline): week ``level_km`` x factor, then rebuild.

    Load is not linear in km (warm-up and cool-down are fixed), so the rebuilt load is
    close to, not exactly, factor x the old pre-governor load. The note records the
    target; the rebuilt load before the governor is ``week.governor["load_before"]``.
    V3: a factor > 1 never takes the level above the peak target (or above the
    current level if that is already higher, A-6), so every Component 2 rule still holds.
    """
    if factor <= 0:
        raise ValueError("factor must be > 0")
    new = _copy_plan(plan)
    i = new.week_index(week_label)
    _reject_race_week(new, i, "scale_week")
    week = new.weeks[i]
    spec = week.spec
    old_level = spec.level_km
    base = week.governor.get("load_before", week.load)  # pre-governor load of the current week
    new_level = old_level * factor
    capped = False
    if factor > 1.0:
        cap = max(new.context.peak_target_km, old_level)
        if new_level > cap:
            new_level, capped = cap, True
    spec.level_km = new_level
    eff = new_level / old_level if old_level > 0 else factor
    _clear_level_notes(spec)
    _tag(spec, rule, Message("C3_SCALED", f"Week level {old_level:.1f} -> {new_level:.1f} km (x{eff:.3f}) by "
                                          f"Component 3 ({rule}); target load before the governor about "
                                          f"{eff * base:.0f} (from {base:.0f})"
                                          + (f"; capped at the {new_level:.1f} km peak (V3)." if capped else ".")))
    if capped:
        _tag(spec, "V3")
    _rebuild_from(new, i, load_history, intensity_first)
    return new


def cap_week_level(plan: PlanResult, week_label: str, max_level_km: float,
                   load_history: Optional[list[float]] = None,
        intensity_first: bool = False) -> PlanResult:
    """C3 K4: week level = min(level, max_level_km), then rebuild."""
    new = _copy_plan(plan)
    i = new.week_index(week_label)
    _reject_race_week(new, i, "cap_week_level")
    spec = new.weeks[i].spec
    if max_level_km < spec.level_km:  # a cap at or above the level changes and records nothing
        spec.level_km = max_level_km
        _clear_level_notes(spec)
        _tag(spec, "C3:K4", Message("C3_LEVEL_CAPPED", f"Week level capped at {max_level_km:.1f} km because "
                                                       f"the actual ACWR was above the cap (Component 3 K4)."))
    _rebuild_from(new, i, load_history, intensity_first)
    return new


def advance_progression(plan: PlanResult, from_week_label: str,
                        load_history: Optional[list[float]] = None,
        intensity_first: bool = False) -> PlanResult:
    """C3 U1: move the remaining V2 level sequence one week earlier.

    The normal-week levels from ``from_week_label`` onward shift one place left (one
    repeated V2 level week is removed) and the last level repeats, so the V3 peak cap
    and the taper (A-8 reference = last normal week) are unchanged. P4 recovery weeks
    keep their dates; a recovery week whose previous week changed is re-set to
    RECOVERY_WEEK_FRACTION of it (P4, A-40). U1 never lowers a level (a later week may
    carry an earlier Component 3 cut), and records nothing if no level changes.
    """
    new = _copy_plan(plan)
    i = new.week_index(from_week_label)
    specs = [w.spec for w in new.weeks]
    if specs[i].week_type != NORMAL:
        raise ValueError(f"Week {from_week_label} is a {specs[i].week_type} week; U1 needs a normal week.")
    cfg = new.context.cfg
    normal = [j for j in range(i, len(specs)) if specs[j].week_type == NORMAL]
    levels = [specs[j].level_km for j in normal]
    changed: set[int] = set()
    for j, lvl in zip(normal, levels[1:] + levels[-1:]):
        if lvl > specs[j].level_km + cfg.FLOAT_EPS:
            specs[j].level_km = lvl
            changed.add(j)
            _clear_level_notes(specs[j])
            _tag(specs[j], "C3:U1")
    for j in range(max(i, 1), len(specs)):
        if specs[j].week_type == RECOVERY and (j - 1) in changed:
            specs[j].level_km = cfg.RECOVERY_WEEK_FRACTION * specs[j - 1].level_km
            _tag(specs[j], "C3:U1")
    if changed:
        _tag(specs[min(changed)], "C3:U1", Message("C3_STEP_FORWARD", "Volume progression moved one week "
                                                                      "earlier (Component 3 U1)."))
    _rebuild_from(new, i, load_history, intensity_first)
    return new


def regovern_from(plan: PlanResult, week_label: str, load_history: list[float],
                  intensity_first: bool = False) -> PlanResult:
    """C3 H2: rebuild and re-govern ``week_label`` and every later week in order.

    load_history: loads of the weeks before ``week_label``, oldest first (Component 3's
    H1 actual loads, padded with G6 baseline loads if fewer than 4). Each re-governed
    week's load is appended before the next week. Weeks are rebuilt from their specs
    first, so an earlier G2 cut can lift when the history allows it.
    """
    new = _copy_plan(plan)
    _rebuild_from(new, new.week_index(week_label), list(load_history), intensity_first)
    return new


def strip_hard_sessions(plan: PlanResult, week_label: str,
                        load_history: Optional[list[float]] = None,
        intensity_first: bool = False) -> PlanResult:
    """C3 B-5 (R1/R3 in taper weeks): every HARD session becomes an easy Z2 run with
    no strides, ``level_km`` is kept, easy km is re-split with S3 and P6/L re-checked.
    A week with no hard session is only re-governed (nothing is recorded)."""
    new = _copy_plan(plan)
    i = new.week_index(week_label)
    _reject_race_week(new, i, "strip_hard_sessions")
    if new.weeks[i].hard_sessions:
        spec = new.weeks[i].spec
        spec.hard_stripped = True
        _tag(spec, "C3:B-5")
    _rebuild_from(new, i, load_history, intensity_first)
    return new
