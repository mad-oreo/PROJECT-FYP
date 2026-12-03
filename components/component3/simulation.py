"""Section 9: scenario log generator (SC1-SC8), the week-by-week simulation loop and
its metrics. Used by scripts/simulate.py and the tests.

The runner logs each week against the plan *as it stands that week* (after earlier
Component 3 changes), then the controller runs with as_of = the day after the week.
Randomness only in SC8, always from a fixed seed.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Optional

from components.component2 import PlanInputs, PlanResult, generate_plan
from components.component2.models import LONG, RACE_WEEK, Week

from . import config as c3config
from .engine import _next_unprocessed, initial_state, resume, run_weekly_update
from .logs import session_ref, validate_log
from .models import DONE, PAUSED, SKIPPED, AdjustmentRecord, ControllerState, SessionLog, WeeklyCheckIn

SCENARIOS = ("SC1", "SC2", "SC3", "SC4", "SC5", "SC6", "SC7", "SC8")
SCENARIO_NAMES = {
    "SC1": "Perfect", "SC2": "Misses 1 session a week", "SC3": "Misses a whole week", "SC4": "Steady 70%",
    "SC5": "Overdoer", "SC6": "Low recovery spike", "SC7": "Pain", "SC8": "Random disturbance",
}


class RpeCounter:
    """B-15: logged RPE = the zone's load RPE rounded alternately down and up, with one
    counter across all completed sessions and zones, in date order."""

    def __init__(self) -> None:
        self.i = 0

    def next(self, zone: str, cfg: Any) -> int:
        r = cfg.ZONE_LOAD_RPE[zone]
        v = math.floor(r) if self.i % 2 == 0 else math.ceil(r)
        self.i += 1
        return int(min(max(v, cfg.RPE_MIN), cfg.RPE_MAX))


def week_number(week: Week, origin: date) -> int:
    """Calendar week number counted from the original plan's first week (B-22), so the
    scenario weeks keep their meaning after an R2 re-plan."""
    return (week.start_date - origin).days // 7 + 1


def generate_week(scenario: str, week: Week, n: int, easy_pace_s_per_km: float, counter: RpeCounter,
                  rng: Optional[random.Random], version: int,
                  cfg: Any = c3config) -> tuple[list[SessionLog], WeeklyCheckIn]:
    """Logs and the check-in for one week of a scenario (Section 9 table)."""
    runs = sorted(week.runs, key=lambda s: s.date)
    first_non_long = next((s for s in runs if s.slot != LONG), None)
    logs: list[SessionLog] = []
    for s in runs:
        ref = session_ref(week, s)
        frac, skip = 1.0, False
        if scenario == "SC2" and n >= cfg.SC2_FROM_WEEK and s is first_non_long:
            skip = True
        elif scenario == "SC3" and n == cfg.SC3_WEEK:
            skip = True
        elif scenario == "SC4":
            frac = cfg.SC4_FRACTION
        elif scenario == "SC5":
            frac = cfg.SC5_FRACTION
        elif scenario == "SC7" and n == cfg.SC7_REST_WEEK:
            continue  # rest week: nothing logged (B-17)
        elif scenario == "SC8":
            assert rng is not None
            frac = 1.0 + rng.gauss(0.0, cfg.SC8_NOISE_SD)  # LIT: Connor et al. (2022)
            if s.minutes * frac < cfg.SC8_MIN_DONE_MINUTES:  # B-13
                skip = True
        if skip:
            logs.append(SessionLog(s.date, ref, SKIPPED))
            continue
        logs.append(SessionLog(s.date, ref, DONE, minutes=s.minutes * frac,
                               rpe=counter.next(s.main_zone, cfg), km=s.km * frac))
    if scenario == "SC5":  # one extra 30 min easy run on the first day with no session
        used = {s.date for s in week.sessions}
        free = [week.start_date + timedelta(days=k) for k in range(cfg.DAYS_PER_WEEK)]
        free = [d for d in free if d not in used]
        if free:
            logs.append(SessionLog(free[0], None, DONE, minutes=cfg.SC5_EXTRA_MIN, rpe=cfg.SC5_EXTRA_RPE,
                                   km=cfg.SC5_EXTRA_MIN * 60.0 / easy_pace_s_per_km))
    answers, pain = tuple(cfg.SIM_DEFAULT_CHECKIN), False
    if scenario == "SC6" and n == cfg.SC6_WEEK:
        answers = tuple(cfg.SC6_ANSWERS)
    if scenario == "SC7" and n in cfg.SC7_PAIN_WEEKS:
        pain = True
    for log in logs:  # the generator only produces logs that pass Section 3 validation
        validate_log(log, cfg)
    return logs, WeeklyCheckIn(week.label, answers, pain, plan_version=version)


@dataclass
class SimRun:
    persona: str
    scenario: str
    mode: str
    seed: int
    original: PlanResult
    plan: PlanResult
    state: ControllerState
    records: list[AdjustmentRecord]
    logs: list[SessionLog]
    checkins: list[WeeklyCheckIn]
    resume_notes: list[str] = field(default_factory=list)


def simulate(persona: str, inputs: PlanInputs, scenario: str, mode: str, seed: int = 0,
             original: Optional[PlanResult] = None, **overrides: Any) -> SimRun:
    """Run one persona x scenario x mode (x seed) week by week to race day."""
    cfg = c3config.with_overrides(CONTROLLER_MODE=mode, **overrides)
    original = original if original is not None else generate_plan(inputs)
    plan, state = original, initial_state(original, cfg)
    origin = original.weeks[0].start_date
    easy = inputs.easy_pace_s_per_km
    counter = RpeCounter()
    rng = random.Random(seed) if scenario == "SC8" else None
    logs: list[SessionLog] = []
    checkins: list[WeeklyCheckIn] = []
    records: list[AdjustmentRecord] = []
    resume_notes: list[str] = []
    tried_resume: set[int] = set()
    for _ in range(200):  # guard
        w = _next_unprocessed(plan, state)
        if w is None:
            break
        n = week_number(w, origin)
        if (scenario == "SC7" and state.status == PAUSED and n >= cfg.SC7_RESUME_WEEK
                and n not in tried_resume):
            tried_resume.add(n)  # B-17: resume on the first day of week 10
            res = resume(plan, logs, checkins, w.start_date, state, cfg)
            plan, state = res.plan, res.state
            records += res.records
            resume_notes += [m.code for m in res.notes]
            continue
        wl, ci = generate_week(scenario, w, n, easy, counter, rng, state.plan_version, cfg)
        logs += wl
        checkins.append(ci)
        res = run_weekly_update(plan, logs, checkins, w.end_date + timedelta(days=1), state, cfg)
        plan, state = res.plan, res.state
        records += res.records
    else:
        raise RuntimeError("simulation did not reach race day")
    return SimRun(persona, scenario, mode, seed, original, plan, state, records, logs, checkins, resume_notes)


# ---------------------------------------------------------------------------
# Metrics (Section 9)
# ---------------------------------------------------------------------------

RULES_COUNTED = ("R1", "R2", "R3", "K1", "K3b", "K4", "U1", "N1", "N2")


def direction_check(records: list[AdjustmentRecord], cfg: Any = c3config) -> dict[str, int]:
    """B-16: in every week where K1 changed next week, next week's post-governor load is
    lower than the same week built without the K1/K4 level change (same history and
    governor). Weeks with e < -DEADBAND where K1 could not act are counted as excluded."""
    out = {"pass": 0, "tie": 0, "fail": 0, "excluded": 0}
    for r in records:
        if r.error is None or r.error >= -cfg.DEADBAND - cfg.FLOAT_EPS:
            continue
        if "K1" in r.rules_fired and r.next_load_counterfactual is not None:
            diff = r.next_load_counterfactual - r.next_load_after
            if diff > cfg.LOAD_TOLERANCE:
                out["pass"] += 1
            elif diff >= -cfg.LOAD_TOLERANCE:
                out["tie"] += 1
            else:
                out["fail"] += 1
        else:
            out["excluded"] += 1
    return out


def as_run_loads(run: SimRun) -> list[tuple[date, float, float]]:
    """(week end, planned load as given to the runner, planned level km), in date order."""
    return sorted((r.week_end, r.planned_load, r.planned_km) for r in run.records)


def metrics(run: SimRun, cfg: Any = c3config) -> dict[str, Any]:
    recs = run.records
    acwr_actual = [r.actual_acwr for r in recs if r.actual_acwr is not None]
    planned_acwr = [w.acwr for w in run.plan.weeks] + [r.next_planned_acwr for r in recs
                                                       if r.next_planned_acwr is not None]
    if run.mode == "open_loop":
        planned_acwr = [w.acwr for w in run.original.weeks]
    pre_gov = [r.next_pre_governor_acwr for r in recs if r.next_pre_governor_acwr is not None]
    if run.mode == "open_loop":
        pre_gov = [w.governor["load_before"] / w.chronic_load for w in run.original.weeks]
    orig = {w.end_date: w.load for w in run.original.weeks}
    given = as_run_loads(run)
    sq = [(load - orig[end]) ** 2 for end, load, _ in given if end in orig]
    rmse = math.sqrt(sum(sq) / len(sq)) if sq else 0.0
    loads = [load for _, load, _ in given]
    pdv = sum(abs(b - a) for a, b in zip(loads, loads[1:])) / (len(loads) - 1) if len(loads) > 1 else 0.0
    counts = {k: sum(1 for r in recs if k in r.rules_fired) for k in RULES_COUNTED}
    u1 = [r for r in recs if "U1" in r.rules_fired]
    replans = [r for r in recs if r.action == "REPLAN"]
    warn_codes = ("BELOW_ENTRY_MINIMUM", "PLAN_SHORTER_THAN_MINIMUM")
    replan_warn = sum(1 for r in recs if "R2" in r.rules_fired for n in r.notes if n.code in warn_codes)
    replan_warn += sum(1 for c in run.resume_notes if c in warn_codes)
    d = direction_check(recs, cfg) if run.mode == "adaptive" else {"pass": 0, "tie": 0, "fail": 0, "excluded": 0}
    # prescribed next-week load against the runner's ACTUAL history (H1), for every mode, so open_loop's
    # exposure is comparable with the controllers' (its own planned ACWR uses planned history)
    hist = [run.state.baseline_load] * cfg.CHRONIC_WINDOW_WEEKS
    vs_actual = []
    for r in sorted(recs, key=lambda x: x.week_end):
        hist.append(r.actual_load)
        chronic = sum(hist[-cfg.CHRONIC_WINDOW_WEEKS:]) / cfg.CHRONIC_WINDOW_WEEKS
        if r.next_load_after is not None and chronic > 0 and r.action not in ("REPLAN", "PAUSE"):
            vs_actual.append(r.next_load_after / chronic)
    # plan collapse: km given in the last 4 weeks before race day vs the original plan
    orig_km = {w.end_date: w.km for w in run.original.weeks}
    last4 = [(end, km) for end, _, km in given if end in orig_km][-4:]
    end_ratio = (sum(km for _, km in last4) / sum(orig_km[e] for e, _ in last4)) if last4 else None
    short_easy = sum(1 for w in run.plan.weeks for s in w.sessions
                     if s.has_note("EASY_RUN_UNDER_30_MIN"))
    paused_week = [r for r in recs if any(n.code == "PLAN_PAUSED" and "until resume" in n.message for n in r.notes)]
    u1_steps = [r for r in u1 if r.action == "STEP_FORWARD"]
    u1_next_up = [r for r in u1_steps if (r.next_level_km_after or 0) > (r.next_level_km_before or 0) + cfg.LOAD_TOLERANCE]
    return {
        "max_actual_acwr": max(acwr_actual) if acwr_actual else None,
        "max_planned_acwr": max(planned_acwr) if planned_acwr else None,
        "pre_gov_over_cap": sum(1 for a in pre_gov if a > cfg.ACWR_CAP + cfg.FLOAT_EPS),
        "planned_acwr_over_cap": sum(1 for a in planned_acwr if a > cfg.ACWR_CAP + cfg.FLOAT_EPS),
        "dir_pass": d["pass"], "dir_tie": d["tie"], "dir_fail": d["fail"], "dir_excluded": d["excluded"],
        "rmse": rmse, "pdv": pdv,
        **{f"n_{k}": v for k, v in counts.items()},
        "n_K_guard": sum(1 for r in recs if "B-25" in r.rules_fired),
        "n_U1_step": len(u1_steps),
        "n_U1_next_raised": len(u1_next_up),
        "n_U1_governor_cut": sum(1 for r in u1_next_up if r.governor_fired),
        "n_R1_pain": counts["R1"] - len(paused_week),
        "max_prescribed_acwr_vs_actual": max(vs_actual) if vs_actual else None,
        "prescribed_vs_actual_over_cap": sum(1 for a in vs_actual if a > cfg.ACWR_CAP + cfg.LOAD_TOLERANCE),
        "end_km_ratio": end_ratio,
        "short_easy_runs_final_plan": short_easy,
        "n_replan": len(replans) + sum(1 for c in run.resume_notes if c == "RESUMED"),
        "n_replan_warning": replan_warn,
        "n_replan_failed": sum(1 for r in recs for n in r.notes if n.code == "REPLAN_FAILED")
        + sum(1 for c in run.resume_notes if c == "REPLAN_FAILED"),
        "n_pause_weeks": sum(1 for r in recs if r.action == "PAUSE"),
        "peak_km_given": max((km for end, _, km in given if end in orig_km), default=0.0),
        "peak_target_km": run.original.context.peak_target_km,
        "weeks_with_running": sum(1 for r in recs if r.week_type != RACE_WEEK and r.actual_minutes > 0),
        "weeks_processed": len(recs),
        "plan_versions": run.state.plan_version,
    }
