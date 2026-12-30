"""JSON-ready views of a runner's state for the API (Mobile phase 1).

Views are JSON-ready (plain dicts, lists, strings and numbers; tuples become lists, dates ISO
strings), contain no rules and only reshape engine output. The wording of the notes is the
wording of the Streamlit prototype (``app/streamlit_app.py``) without the markdown.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional, Sequence

from components.component2 import config as c2config
from components.component2.models import Message, Week
from components.component2.serialize import week_to_dict
from components.component2.zones import fmt_pace, fmt_time
from components.component3 import config as c3config
from components.component3.logs import session_ref
from components.component3.models import DONE, AdjustmentRecord, SessionLog, UpdateResult
from components.component3.serialize import logs_from_list, record_to_dict
from components.heat import config as H
from components.heat.models import WeatherUnavailable
from src.pipeline import COURSE_ORDER, INJURY_ORDER

from . import config, heat
from .handoff import PB_DISTANCE_KM, out_of_range, pb_hms, predicted_times_s, typical_error_min
from .labels import ACTION_NAMES, WEEKDAYS, rule_label
from .runner import PRESET_NAMES, PRESETS, Runner, current_week, is_paused, preset_logs, slug

DIST_NAMES = {"5K": "5K", "10K": "10K", "HM": "Half marathon", "M": "Marathon"}  # DEFINITION: display names
_ORDER = ("5K", "10K", "HM", "M")

# Streamlit sidebar caption (app/streamlit_app.py, sidebar()).
NOTICE = "Synthetic, marathon-only training data: predictions demonstrate the method, not real-world accuracy."
RIEGEL_NOTE = ("The other distances use Riegel's exponent 1.06; for recreational runners this makes them "
               "slightly slow (conservative), see P-2.")


def _hms(minutes: float) -> str:
    return fmt_time(minutes * 60)


def meta_view() -> dict[str, Any]:
    """Static lists, limits and notices the forms need."""
    return {
        "genders": list(config.GENDERS),
        "courses": list(COURSE_ORDER),
        "injuries": list(INJURY_ORDER),
        "distances": [{"code": d, "name": DIST_NAMES[d]} for d in _ORDER],
        "pb_distances": list(PB_DISTANCE_KM),
        "weekdays": list(WEEKDAYS),
        "presets": [{"code": p, "name": PRESET_NAMES[p]} for p in PRESETS],
        "recovery_questions": list(config.RECOVERY_QUESTIONS),
        "recovery_scale": config.RECOVERY_SCALE,
        "recovery_range": list(config.RECOVERY_RANGE),
        "default_recovery_answer": config.DEFAULT_RECOVERY_ANSWER,
        "input_limits": {k: list(v) for k, v in config.INPUT_LIMITS.items()},
        "training_range": {k: list(v) for k, v in config.TRAINING_RANGE.items()},
        "notice": NOTICE,
        "attribution": H.ATTRIBUTION,
    }


def runner_view(r: Runner) -> dict[str, Any]:
    return {
        "name": r.name,
        "slug": slug(r.name),
        "today": r.today,
        "has_prediction": r.marathon_min is not None and r.profile is not None,
        "has_plan": r.plan_inputs is not None,
        "heat_on": r.heat_on,
        "home_city": r.home_city,
        "usual_run_time": r.usual_run_time,
    }


def prediction_view(r: Runner) -> dict[str, Any]:
    """The four predicted times and the notes the prediction page shows."""
    p = r.runner_profile
    if r.marathon_min is None or p is None:
        return {"available": False, "profile": None, "marathon_min": None, "times": [],
                "typical_error_min": None, "error_note": "", "conversion_note": None, "out_of_range": [],
                "pb_hms": None}
    times = predicted_times_s(r.marathon_min)
    rows = [{"distance": d, "name": DIST_NAMES[d], "time_s": times[d],
             "pace_s_per_km": times[d] / c2config.DISTANCE_KM[d]} for d in _ORDER]
    conversion_note = None
    if p.has_pb and not p.marathon_finisher:  # P-3: error not measured for a converted PB
        error = None
        error_note = (f"Typical error of the marathon prediction: not measured for a {DIST_NAMES[p.pb_distance]} "
                      f"best converted to a marathon. For reference, the mean absolute error on held-out test "
                      f"runners (synthetic data) is ±{typical_error_min(True):.0f} min with a marathon PB and "
                      f"±{typical_error_min(False):.0f} min with no PB. {RIEGEL_NOTE}")
        conversion_note = (f"Your {DIST_NAMES[p.pb_distance]} best of {_hms(p.pb_minutes)} went into "
                           f"the model as a {_hms(p.pb_marathon_min)} marathon (Riegel 1.06, P-3). Riegel 1.06 "
                           f"tends to make this marathon equivalent too fast for recreational runners, so your "
                           f"predicted times may be optimistic.")
    else:
        error = typical_error_min(p.has_pb)
        error_note = (f"Typical error of the marathon prediction: ±{error:.0f} min "
                      f"({'runners with a marathon PB' if p.has_pb else 'runners with no PB'}, mean absolute "
                      f"error on held-out test runners, synthetic data). {RIEGEL_NOTE}")
    return {
        "available": True,
        "profile": p.to_dict(),
        "marathon_min": r.marathon_min,
        "times": rows,
        "target_distance": r.plan_inputs.get("target_distance") if r.plan_inputs else None,
        "typical_error_min": error,
        "error_note": error_note,
        "conversion_note": conversion_note,
        "out_of_range": [f"{w}. The model has not seen values like this, so treat the prediction with extra care."
                         for w in out_of_range(p)],
        # Prefill of the PB hour/minute/second fields, as Streamlit page 1 (the PB at its own distance).
        "pb_hms": dict(zip("hms", pb_hms(p.pb_minutes))) if p.has_pb else None,
    }


# --- setup, plan, week, adjustments (Mobile phase 1, task 2) -------------------------------------

# Streamlit wording (page_setup, page_week, page_adjustments) without the markdown.
REPLACE_WARNING = ("You already have a plan with logged weeks. Building a new plan starts again from week 1 "
                   "and clears those logs.")
PAUSED_MESSAGE = ("Your plan is paused because you reported pain two weeks in a row (R1). "
                  "See a health professional. When you can run without pain, resume: PACU rebuilds the plan "
                  "from your recent training (R2).")
FINISHED_MESSAGE = "Race week is done. Congratulations! See 5 · Adjustments for the whole story."
PAUSED_NOTE_CODES = ("STILL_PAUSED", "REPLAN_FAILED")
MINUTES_NOTE = ("Adherence is measured in minutes (B-12). Component 3 changes only next week, always through "
                "Component 2, which re-checks every safety rule.")
NO_WEEKS_NOTE = "No weeks submitted yet."
NO_DAYS_NOTE = "No closed weeks in this plan yet."
DAYS_NOTE_OLD_VERSIONS = "No closed weeks in this plan version yet. See Weeks for earlier versions."
NEXT_DAY_WARNING = (f"Moving to the next day with no run saved for {c3config.BREAK_DAYS} days counts as a training "
                    "break: PACU will rebuild your plan from that day.")
REPLAN_NOTE = ("PACU rebuilt your plan on {date} after a training break "
               f"({c3config.BREAK_DAYS}+ days with no run saved).")
DAY_SAVED_NOTE = ("Runs you saved day by day are filled in below. Submitting here keeps their start times and "
                  "treadmill settings.")
EXTRAS_KEPT_NOTE = "Your {n} extra run{s} saved by day {verb} kept as well."


def _msgs(ms: list[Message]) -> list[dict[str, str]]:
    return [{"code": m.code, "message": m.message} for m in ms]


def _next_monday(d: date) -> date:
    return d + timedelta(days=(7 - d.weekday()) % 7 or 7)  # same as next_monday() in the Streamlit app


def setup_view(r: Runner, today: date) -> dict[str, Any]:
    """Pre-filled values of the plan setup form (page 2)."""
    p = r.runner_profile
    if r.marathon_min is None or p is None:
        raise ValueError("Do 1 · Prediction first.")
    hint = predicted_times_s(r.marathon_min)["M"] / c2config.DISTANCE_KM["M"] + config.EASY_PACE_HINT_OFFSET_S
    start = _next_monday(today)
    return {
        "easy_pace_hint": fmt_pace(hint)[:-3],
        "start_date": start.isoformat(),
        "race_date": (start + timedelta(weeks=config.DEFAULT_PLAN_WEEKS, days=-1)).isoformat(),
        "current_weekly_km": p.weekly_km,
        "has_logs": bool(r.logs),
        "replace_warning": REPLACE_WARNING if r.logs else None,
    }


def plan_view(r: Runner, res: UpdateResult) -> dict[str, Any]:
    """Facts, km series, weeks with their sessions, and paces (page 3)."""
    orig = r.original_plan()
    plan, state = res.plan, res.state
    cur = current_week(res)
    weeks = []
    for w in plan.weeks:
        d = week_to_dict(w)
        d["sessions"] = [{**sd, "ref": session_ref(w, s), "rule_labels": [rule_label(x) for x in s.rule_trace],
                          "main_pace": _main_pace(s)}
                         for sd, s in zip(d["sessions"], w.sessions)]
        d["c3_changes"] = [t for t in w.rule_trace if t.startswith("C3:")]
        d["c3_labels"] = [rule_label(t.split(":", 1)[1]) for t in d["c3_changes"]]
        d["is_current"] = cur is not None and w is cur
        weeks.append(d)
    pz = plan.context.paces
    paces = [("Z1 recovery", pz.z1), ("Z2 easy", pz.easy), ("Z3 tempo", pz.z3_tempo),
             ("Z4 threshold (10K pace)", pz.z4), ("Z5 intervals (5K pace)", pz.z5), ("Race pace", pz.race)]
    return {
        "facts": {
            "race_name": DIST_NAMES[plan.inputs.target_distance],
            "race_date": plan.inputs.race_date.isoformat(),
            "weeks": plan.N + plan.hold_weeks,
            "capacity": plan.capacity,
            "c_rule": plan.c_rule,
            "recovery_score": plan.recovery_score,
            "plan_version": state.plan_version,
            "plan_reason": state.plan_reason,
            "status": state.status,
        },
        "warnings": _msgs(plan.warnings),
        "advisories": _msgs(plan.advisories),
        "km_series": {
            "original": [{"start_date": w.start_date.isoformat(), "km": w.km} for w in orig.weeks],
            "current": [{"start_date": w.start_date.isoformat(), "km": w.km} for w in plan.weeks],
            "ran": [{"start_date": h.start_date.isoformat(), "km": h.actual_km} for h in state.history],
        },
        "weeks": weeks,
        "paces": [{"label": label, "pace": fmt_pace(v)} for label, v in paces],
    }


def _week_card(w: Week) -> dict[str, Any]:
    return {"label": w.label, "start_date": w.start_date.isoformat(), "end_date": w.end_date.isoformat(),
            "phase": w.pacu_phase, "type": w.week_type, "planned_km": w.km,
            "planned_min": sum(s.minutes for s in w.runs), "runs": len(w.runs)}


def _saved(l: Optional[SessionLog]) -> Optional[dict[str, Any]]:
    if l is None:
        return None
    return {"done": l.status == DONE, "minutes": l.minutes, "km": l.km, "rpe": l.rpe,
            "start_time": l.start_time.strftime("%H:%M") if l.start_time else None, "indoor": l.indoor,
            "weather": _weather(l)}


def week_view(r: Runner, res: UpdateResult) -> dict[str, Any]:
    """The week to log (page 4). Every key is always present; those that do not apply are None, [] or {}."""
    out: dict[str, Any] = {"status": "active", "today": r.today_date.isoformat(), "message": None, "notes": [],
                           "week": None, "next_today": None, "demo_clock_note": None, "new_plan_note": None,
                           "rest_week_note": None, "day_saved_note": None, "sessions": [], "presets": {}}
    w = current_week(res)
    if is_paused(res):
        out.update(status="paused", message=PAUSED_MESSAGE,
                   notes=_msgs([m for m in res.notes if m.code in PAUSED_NOTE_CODES]))
        if w is not None:
            out["week"] = _week_card(w)
            out["rest_week_note"] = (f"Still not running? Submit week {w.label} ({w.start_date:%d %b} - "
                                     f"{w.end_date:%d %b}) as a rest week. Nothing is logged; the plan stays paused.")
        return out
    if w is None:
        out.update(status="finished", message=FINISHED_MESSAGE)
        return out
    nxt = w.end_date + timedelta(days=1)
    out.update(week=_week_card(w), next_today=nxt.isoformat())
    if res.state.plan_version > 1 and res.state.plan_created_on == r.today_date:
        out["new_plan_note"] = (f"New plan (version {res.state.plan_version}) from today: {res.state.plan_reason}. "
                                "Component 2 rebuilt it from your recent weekly km.")
    if r.today_date < w.end_date:
        out["demo_clock_note"] = (f"Demo clock: {r.today_date:%a %d %b}. Submitting this week moves the clock to "
                                  f"{nxt:%a %d %b}.")
    saved = {l.planned_session_ref: l for l in logs_from_list(r.logs) if l.planned_session_ref}
    out["day_saved_note"] = _day_saved_note(w, logs_from_list(r.logs))
    out["sessions"] = [{"ref": session_ref(w, s), "date": s.date.isoformat(), "day": WEEKDAYS[s.weekday][:3],
                        "title": s.title, "zone": s.main_zone, "planned_min": s.minutes, "planned_km": s.km,
                        "rpe_range": _rpe_range(s.main_zone), "saved": _saved(saved.get(session_ref(w, s)))}
                       for s in sorted(w.runs, key=lambda s: s.date)]
    out["presets"] = {p: [{"ref": x.planned_session_ref, "done": x.status == DONE, "minutes": x.minutes,
                           "rpe": x.rpe, "km": x.km} for x in preset_logs(w, p)] for p in PRESETS}
    return out


def _day_saved_note(w: Week, logs: Sequence[SessionLog]) -> Optional[str]:
    """Week mode: what happens to the runs already saved by day when the week is submitted there."""
    in_week = [l for l in logs if w.start_date <= l.date <= w.end_date]
    n = sum(1 for l in in_week if l.planned_session_ref is None)
    parts = [DAY_SAVED_NOTE] if any(l.planned_session_ref for l in in_week) else []
    if n:
        parts.append(EXTRAS_KEPT_NOTE.format(n=n, s="" if n == 1 else "s", verb="is" if n == 1 else "are"))
    return " ".join(parts) or None


def record_view(rec: AdjustmentRecord) -> dict[str, Any]:
    """One processed week: Component 3 record plus the plain names the Streamlit page shows."""
    # The two captions of the Streamlit record card (show_record), built here so the phone does no arithmetic.
    compliance_text = None if rec.compliance is None else f"{rec.compliance * 100:.0f}% of plan"
    level_text = None
    if rec.next_level_km_before is not None and rec.next_level_km_after is not None:
        level_text = (f"was {rec.next_level_km_before:.1f} km "
                      f"({rec.next_level_km_after - rec.next_level_km_before:+.1f} km)")
    return {**record_to_dict(rec), "action_name": ACTION_NAMES.get(rec.action, rec.action),
            "rule_labels": [rule_label(x) for x in rec.rules_fired],
            "message": rec.user_message or "Week recorded.",
            "compliance_text": compliance_text, "next_level_change_text": level_text}


def _weather(l: SessionLog) -> Optional[dict[str, Any]]:
    w = l.weather
    if not w or w.get("unavailable") or w.get("level") is None:
        return None
    lv = int(w["level"])
    return {"level": lv, "label": H.LEVEL_LABELS.get(lv), "colour": H.LEVEL_COLOURS.get(lv),
            "wbgt_mean": w.get("wbgt_mean"), "source": w.get("source"), "replayed_from": w.get("replayed_from")}


def _pace_text(minutes: Optional[float], km: Optional[float]) -> Optional[str]:
    if not minutes or not km:
        return None
    return fmt_pace(minutes * 60.0 / km)


def _log_fields(l: Optional[SessionLog]) -> dict[str, Any]:
    if l is None:
        return {"status": "missing", "minutes": None, "km": None, "rpe": None, "pace_text": None, "weather": None}
    done = l.status == DONE
    return {"status": "done" if done else "skipped", "minutes": l.minutes if done else None,
            "km": l.km if done else None, "rpe": l.rpe if done else None,
            "pace_text": _pace_text(l.minutes, l.km) if done else None, "weather": _weather(l) if done else None}


def _rpe_range(zone: Optional[str]) -> Optional[list[int]]:
    return list(c2config.ZONE_RPE_RANGE[zone]) if zone in c2config.ZONE_RPE_RANGE else None


def _day_rows(w: Week, logs: Sequence[SessionLog]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    by_ref = {l.planned_session_ref: l for l in logs if l.planned_session_ref}
    rows = [{"ref": session_ref(w, s), "date": s.date.isoformat(), "dow": WEEKDAYS[s.weekday][:3],
             "title": s.title, "zone": s.main_zone, "planned_min": s.minutes, "planned_km": s.km,
             "rpe_range": _rpe_range(s.main_zone), **_log_fields(by_ref.get(session_ref(w, s)))}
            for s in sorted(w.runs, key=lambda s: s.date)]
    extras = [{"ref": None, "date": l.date.isoformat(), "dow": WEEKDAYS[l.date.weekday()][:3],
               "title": "Extra run", "zone": None, "planned_min": None, "planned_km": None,
               "rpe_range": None, **_log_fields(l)}
              for l in sorted(logs, key=lambda l: l.date)
              if l.planned_session_ref is None and l.status == DONE and w.start_date <= l.date <= w.end_date]
    return rows, extras


def adjustments_view(res: UpdateResult, logs: Sequence[SessionLog] = ()) -> dict[str, Any]:
    """What Component 3 did, week by week (page 5)."""
    per_week: dict[date, list[float]] = {}
    for x in res.records:  # summed per week start, like the Streamlit groupby
        pw = per_week.setdefault(x.week_start, [0.0, 0.0])
        pw[0] += x.planned_minutes
        pw[1] += x.actual_minutes
    weeks = {w.label: w for w in res.plan.weeks}
    days = []
    for rec in reversed(res.records):
        w = weeks.get(rec.week_label)
        if rec.plan_version != res.state.plan_version or w is None:
            continue  # records of older plan versions get no day rows
        rows, extras = _day_rows(w, logs)
        days.append({"week_label": rec.week_label, "start_date": w.start_date.isoformat(),
                     "end_date": w.end_date.isoformat(), "record": record_view(rec), "rows": rows,
                     "extras": extras})
    return {
        "records": [record_view(x) for x in reversed(res.records)],
        "minutes_series": [{"week_start": d.isoformat(), "planned": v[0], "ran": v[1]}
                           for d, v in sorted(per_week.items())],
        "minutes_note": MINUTES_NOTE,
        "empty_note": None if res.records else NO_WEEKS_NOTE,
        "replaced_versions": [{"version": v["version"], "reason": v["reason"],
                               "superseded_on": v["superseded_on"].isoformat()} for v in res.state.plan_versions],
        "notes": _msgs(res.notes),
        "days": days,
        "days_note": None if days else (DAYS_NOTE_OLD_VERSIONS if res.records else NO_DAYS_NOTE),
    }


# --- Today (daily-use task 2) --------------------------------------------------------------------

def _main_segment(s) -> Any:
    segs = [g for g in s.segments if g.kind not in ("warmup", "cooldown", "jog")]
    for g in segs:
        if g.zone == s.main_zone:
            return g
    return segs[0] if segs else (s.segments[0] if s.segments else None)


def _main_pace(s) -> Optional[str]:
    main = _main_segment(s)
    return fmt_pace(main.pace_s_per_km) if main is not None else None


def _session_detail(w: Week, s) -> dict[str, Any]:
    return {"ref": session_ref(w, s), "date": s.date.isoformat(), "dow": WEEKDAYS[s.weekday][:3],
            "title": s.title, "zone": s.main_zone, "minutes": s.minutes, "km": s.km,
            "target_rpe": s.target_rpe, "rpe_range": _rpe_range(s.main_zone),
            "main_pace": _main_pace(s),
            "segments": [{"kind": g.kind, "minutes": g.minutes, "km": g.km, "zone": g.zone,
                          "pace": fmt_pace(g.pace_s_per_km)} for g in s.segments]}


def _replan_note(res: UpdateResult) -> Optional[str]:
    """Set while no week of the current plan version is closed yet and that version came from an R2 re-plan
    (the newest record is the R2 record of the version before)."""
    last = res.records[-1] if res.records else None
    if last is None or "R2" not in last.rules_fired or res.state.plan_version != last.plan_version + 1:
        return None
    return REPLAN_NOTE.format(date=f"{res.state.plan_created_on:%a %d %b}")


def today_view(r: Runner, res: UpdateResult) -> dict[str, Any]:
    """The Today screen: today's run(s), the week strip, the next runs and the race countdown."""
    today = r.today_date
    plan = res.plan
    pz = plan.context.paces
    paces = [("Z1 recovery", pz.z1), ("Z2 easy", pz.easy), ("Z3 tempo", pz.z3_tempo),
             ("Z4 threshold (10K pace)", pz.z4), ("Z5 intervals (5K pace)", pz.z5), ("Race pace", pz.race)]
    target = plan.inputs.target_distance
    race_date = plan.inputs.race_date
    out: dict[str, Any] = {
        "status": "active", "message": None, "today": today.isoformat(), "week": None, "days": [],
        "today_sessions": [], "next_runs": [],
        "paces": [{"label": label, "pace": fmt_pace(v)} for label, v in paces],
        "race": {"name": DIST_NAMES[target], "date": race_date.isoformat(),
                 "days_left": (race_date - today).days,
                 "predicted_time": fmt_time(pz.race * c2config.DISTANCE_KM[target]),
                 "race_pace": fmt_pace(pz.race)},
        "heat_on": r.heat_on, "home_city": r.home_city,
        "next_day_warning": None, "replan_note": None, "close_label": None,
    }
    w = current_week(res)
    if is_paused(res):
        out.update(status="paused", message=PAUSED_MESSAGE)
    elif w is None:
        out.update(status="finished", message=FINISHED_MESSAGE)
        return out
    if w is None:
        return out
    logs = [l for l in logs_from_list(r.logs) if w.start_date <= l.date <= w.end_date]
    by_ref = {l.planned_session_ref: l for l in logs if l.planned_session_ref}
    card = _week_card(w)
    card["logged_min"] = sum(l.minutes or 0.0 for l in logs if l.status == DONE)
    out["week"] = card
    by_date = {s.date: s for s in w.runs}
    for i in range(7):
        d = w.start_date + timedelta(days=i)
        s = by_date.get(d)
        l = by_ref.get(session_ref(w, s)) if s is not None else None
        out["days"].append({
            "date": d.isoformat(), "dow": WEEKDAYS[d.weekday()][:3], "is_today": d == today,
            "session": None if s is None else {"ref": session_ref(w, s), "title": s.title, "zone": s.main_zone,
                                               "planned_min": s.minutes},
            "logged": None if l is None else {"done": l.status == DONE,
                                              "minutes": l.minutes if l.status == DONE else None}})
    if out["status"] == "active":
        out["next_day_warning"] = NEXT_DAY_WARNING if r.next_day_would_replan(res) else None
        out["replan_note"] = _replan_note(res)
        nxt = next((plan.weeks[k + 1] for k, x in enumerate(plan.weeks[:-1]) if x is w), None)
        out["close_label"] = f"Close week {w.label}, set week {nxt.label}" if nxt else f"Close week {w.label}"
        out["today_sessions"] = [_session_detail(w, s) for s in w.runs if s.date == today]
        upcoming = sorted(((x.date, x, wk) for wk in plan.weeks for x in wk.runs if x.date > today),
                          key=lambda t: t[0])[:2]
        out["next_runs"] = []
        for _, x, wk in upcoming:
            m = _main_segment(x)
            out["next_runs"].append({"ref": session_ref(wk, x), "date": x.date.isoformat(),
                                     "dow": WEEKDAYS[x.weekday][:3], "title": x.title, "zone": x.main_zone,
                                     "planned_min": x.minutes,
                                     "main_pace": fmt_pace(m.pace_s_per_km) if m is not None else None})
    return out


def _heat_levels() -> list[dict[str, Any]]:
    bounds = (None, *H.LEVEL_BOUNDS, None)
    return [{"level": n, "label": H.LEVEL_LABELS[n], "colour": H.LEVEL_COLOURS[n],
             "lower": bounds[n - 1], "upper": bounds[n]} for n in sorted(H.LEVEL_LABELS)]


def heat_view(r: Runner, res: UpdateResult, prov, indoor_refs: frozenset[str] = frozenset()) -> dict[str, Any]:
    """Heat card and hour strip for the current week's runs (Today and Session detail).
    Heat off: no sessions. Weather down: advice falls back to effort guidance (W2), hours are empty."""
    out: dict[str, Any] = {"on": r.heat_on, "city": r.home_city, "usual_run_time": r.usual_run_time,
                           "baseline_wbgt": None, "attribution": H.ATTRIBUTION,
                           "levels": _heat_levels(), "sessions": []}
    week = current_week(res)
    if not r.heat_on or week is None:
        return out
    advice = heat.week_advice(r, res, week, prov, indoor_refs)
    out["baseline_wbgt"] = (r.heat_baseline or {}).get("wbgt")
    for s in week.runs:
        ref = session_ref(week, s)
        if ref not in advice:
            continue
        adv = advice[ref]
        try:
            hours = heat.hourly_wbgt(r, prov, s.date) if adv is not None else []
        except WeatherUnavailable:
            hours = []
        lvl = adv.heat_level if adv is not None else None
        out["sessions"].append({
            "ref": ref, "date": s.date.isoformat(), "treadmill": adv is None,
            "advice": adv.to_dict() if adv is not None else None,
            "level_label": H.LEVEL_LABELS.get(lvl) if lvl else None,
            "colour": H.LEVEL_COLOURS.get(lvl) if lvl else None,
            "pace_original": fmt_pace(adv.pace_target_original) if adv and adv.pace_target_original else None,
            "pace_adjusted": fmt_pace(adv.pace_target_adjusted) if adv and adv.pace_target_adjusted else None,
            "paces_adjusted": {z: fmt_pace(p) for z, p in adv.paces_adjusted.items()} if adv else {},
            "best_start": f"{adv.best_start:%H:%M}" if adv and adv.best_start else None,
            "hours": hours})
    return out
