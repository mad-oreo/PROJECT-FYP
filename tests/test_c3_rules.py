"""Component 3 unit tests (Component 3 brief, Section 12)."""
from __future__ import annotations

import copy
from dataclasses import replace
from datetime import timedelta

import pytest

from components.component2 import generate_plan, govern_week
from components.component2 import config as c2config
from components.component2.models import HOLD, NORMAL, RACE_WEEK, RECOVERY, TAPER
from components.component3 import config as C
from components.component3 import resume, run_weekly_update
from components.component3.controller import k_rules, k_target_level
from components.component3.logs import session_ref
from components.component3.measures import WeekMeasures, chronic, first_break_day, measure_week
from components.component3.models import DONE, PAUSED, SKIPPED, SessionLog, WeeklyCheckIn
from components.component3.progression import u1_eligible

from datetime import date

from helpers import make_inputs, riegel_times

PLAN = generate_plan(make_inputs())  # 10K, Standard, 16 weeks, weeks end on Sundays, no taper week
M_PLAN = generate_plan(make_inputs(target_distance="M", current_weekly_km=35, recovery_answers=(4, 4, 3),
                                   easy_pace_s_per_km=380, predicted_times_s=riegel_times(1560),
                                   race_date=date(2027, 4, 11)))  # marathon: 3 taper weeks


def perfect(week, frac=1.0, rpe=None, skip=()):
    """Done logs for every run of the week at planned minutes (x frac)."""
    out = []
    for s in week.runs:
        ref = session_ref(week, s)
        if s.date in skip:
            out.append(SessionLog(s.date, ref, SKIPPED))
            continue
        r = rpe if rpe is not None else int(C.ZONE_LOAD_RPE[s.main_zone])
        out.append(SessionLog(s.date, ref, DONE, minutes=s.minutes * frac, rpe=r, km=s.km * frac))
    return out


def ci(week, answers=(4, 4, 4), pain=False, version=1):
    return WeeklyCheckIn(week.label, answers, pain, version)


def fake_measures(**kw):
    base = dict(actual_load=0.0, actual_minutes=0.0, actual_km=0.0, planned_load=0.0, planned_minutes=100.0,
                compliance=1.0, error=0.0, hard_rpe_on_target=True, easy_too_hard_count=0, recovery_score=12,
                recovery_band="High", pain=False, checkin_missing=False, actual_acwr=1.0, missed_sessions=0,
                done_planned_sessions=0)
    base.update(kw)
    return WeekMeasures(**base)


def run(plan, logs, checkins, as_of, state=None, **ov):
    return run_weekly_update(plan, logs, checkins, as_of, state, C.with_overrides(**ov) if ov else C)


# --- M rules ---------------------------------------------------------------------

def test_m1_m4_extras_unlogged_and_race_excluded():
    w = PLAN.weeks[0]
    runs = w.runs
    logs = perfect(w, rpe=4)[1:]  # first run unlogged -> skipped (3.1)
    extra = SessionLog(w.start_date, None, DONE, minutes=30.0, rpe=3, km=None)  # extra run counts
    m = measure_week(w, logs + [extra], ci(w), [100.0] * 4, PLAN.inputs.easy_pace_s_per_km, C)
    planned_min = sum(s.minutes for s in runs)
    actual_min = sum(s.minutes for s in runs[1:]) + 30.0
    assert m.planned_minutes == pytest.approx(planned_min)
    assert m.actual_minutes == pytest.approx(actual_min)
    assert m.actual_load == pytest.approx(sum(s.minutes * 4 for s in runs[1:]) + 90.0)  # M1 = min x RPE
    assert m.compliance == pytest.approx(actual_min / planned_min)  # B-12: minutes, never load
    assert m.error == pytest.approx(m.compliance - 1)
    assert m.missed_sessions == 1
    assert m.actual_km == pytest.approx(sum(s.km for s in runs[1:]) + 30.0 / (400 / 60))  # B-4
    race_week = PLAN.weeks[-1]
    race = next(s for s in race_week.sessions if s.slot == "RACE")
    race_log = SessionLog(race.date, session_ref(race_week, race), DONE, minutes=45.0, rpe=9)
    m2 = measure_week(race_week, perfect(race_week) + [race_log], ci(race_week), [100.0] * 4, 400, C)
    m3 = measure_week(race_week, perfect(race_week), ci(race_week), [100.0] * 4, 400, C)
    assert m2.actual_load == pytest.approx(m3.actual_load)  # race excluded (A-4)


def test_m5_m6_effort_checks():
    w = next(x for x in PLAN.weeks if x.hard_sessions)
    hard = w.hard_sessions[0]
    logs = perfect(w, rpe=3)
    for i, x in enumerate(logs):
        if x.date == hard.date:
            logs[i] = replace(x, rpe=C.ZONE_RPE_RANGE[hard.main_zone][1] + 1)
    m = measure_week(w, logs, ci(w), [100.0] * 4, 400, C)
    assert m.hard_rpe_on_target is False
    easy_long = [s for s in w.runs if s.slot in ("EASY", "LONG")]
    logs2 = [replace(x, rpe=5) if x.date in {s.date for s in easy_long} else x for x in perfect(w, rpe=3)]
    m2 = measure_week(w, logs2, ci(w), [100.0] * 4, 400, C)
    assert m2.easy_too_hard_count == len(easy_long) and m2.hard_rpe_on_target
    no_hard = PLAN.weeks[0]
    assert not no_hard.hard_sessions
    assert measure_week(no_hard, [], ci(no_hard), [100.0] * 4, 400, C).hard_rpe_on_target  # B-2


# --- K rules -----------------------------------------------------------------------

def test_k1_worked_example():
    nxt, this = PLAN.weeks[2], PLAN.weeks[1]
    d = k_rules(fake_measures(error=-0.42), this, nxt, 2, C)
    assert d.rules == ["K1"] and d.factor == pytest.approx(0.79) and d.streak_after == 0
    assert 900 * d.factor == pytest.approx(711)


@pytest.mark.parametrize("e,rule", [(-0.10, "K2"), (-0.1001, "K1"), (0.10, "K2"), (0.20, "K3a"),
                                    (0.2001, "K3b"), (0.0, "K2")])
def test_deadband_edges(e, rule):
    d = k_rules(fake_measures(error=e), PLAN.weeks[1], PLAN.weeks[2], 1, C)
    assert d.rules == [rule]
    assert d.streak_after == (2 if rule in ("K2", "K3a") else 0)


def test_deadband_edges_computed_from_minutes():
    w = PLAN.weeks[0]
    for frac, rule in ((0.9, "K2"), (0.8999, "K1")):
        m = measure_week(w, perfect(w, frac=frac), ci(w), [w.load] * 4, 400, C)
        assert k_rules(m, w, PLAN.weeks[1], 0, C).rules == [rule]


def _step_pair():
    for a, b in zip(PLAN.weeks, PLAN.weeks[1:]):
        if b.week_type == NORMAL and b.level_km > a.level_km + 0.1:
            return a, b
    raise AssertionError("no V2 step in the test plan")


def test_k4_caps_next_level_runner_caused_only():
    this, nxt = _step_pair()
    d = k_rules(fake_measures(error=0.15, actual_acwr=1.87), this, nxt, 2, C)
    assert d.rules == ["K3a", "K4"] and d.streak_after == 0 and d.cap_level_km == this.level_km
    assert k_target_level(d, nxt) == ("K4", this.level_km)
    # B-28: no K4 unless the runner ran clearly over plan (e > DEADBAND): not for a perfect runner,
    # not for rounding noise in logged minutes, not inside the K2 band
    for e in (0.0, 1e-5, 0.08):
        assert "K4" not in k_rules(fake_measures(error=e, actual_acwr=1.87), this, nxt, 2, C).rules
    d2 = k_rules(fake_measures(error=-0.42, actual_acwr=1.87), this, nxt, 2, C)
    assert d2.rules == ["K1"]  # K1 and K4 never co-occur
    assert k_target_level(d2, nxt) == ("K1", pytest.approx(nxt.level_km * 0.79))


def test_k4_not_on_taper():
    taper = next(w for w in M_PLAN.weeks if w.week_type == TAPER)
    d = k_rules(fake_measures(error=0.15, actual_acwr=1.87), PLAN.weeks[0], taper, 2, C)
    assert "K4" not in d.rules  # F2


def test_k4_through_engine():
    """A runner far above plan: actual ACWR > 1.5 -> next level <= this week's level."""
    plan = PLAN
    w = plan.weeks[0]
    res = run(plan, perfect(w, frac=1.6, rpe=4), [ci(w)], w.end_date + timedelta(days=1))
    r = res.records[0]
    assert r.actual_acwr > 1.5 and "K4" in r.rules_fired and "K3b" in r.rules_fired
    assert res.plan.weeks[1].level_km <= w.level_km + 1e-9


# --- H rules ------------------------------------------------------------------------

def test_h1_h2_worked_check():
    assert chronic([880, 520, 700, 710], C) == pytest.approx(702.5)
    base = next(w for w in PLAN.weeks if w.pacu_phase == "base" and not w.hard_sessions)
    week = copy.deepcopy(base, memo={id(base.ctx): base.ctx})
    k = 1092 / week.load
    for s in week.sessions:
        for seg in s.segments:
            seg.km *= k
    govern_week(week, [880, 520, 700, 710], c2config)
    assert week.governor["fired"] and week.governor["load_before"] == pytest.approx(1092)
    assert 1092 / 702.5 == pytest.approx(1.554, abs=1e-3)
    assert week.load == pytest.approx(1053.75, abs=0.01)
    week2 = copy.deepcopy(base, memo={id(base.ctx): base.ctx})
    for s in week2.sessions:
        for seg in s.segments:
            seg.km *= k
    govern_week(week2, [880, 900, 900, 710], c2config)
    assert not week2.governor["fired"] and week2.acwr == pytest.approx(1.289, abs=1e-3)


def test_h1_uses_actual_loads():
    w0, w1 = PLAN.weeks[0], PLAN.weeks[1]
    logs = perfect(w0, frac=0.5, rpe=3) + perfect(w1, rpe=3)
    res = run(PLAN, logs, [ci(w0), ci(w1)], w1.end_date + timedelta(days=1))
    s = res.state
    assert [e.actual_load for e in s.history] == pytest.approx([res.records[0].actual_load,
                                                               res.records[1].actual_load])
    nxt = res.plan.weeks[2]
    expected = (2 * s.baseline_load + s.history[0].actual_load + s.history[1].actual_load) / 4
    assert nxt.chronic_load == pytest.approx(expected)  # H2: actual history governs next week


# --- R rules --------------------------------------------------------------------------

def test_r_priority_pain_beats_low_recovery():
    w = PLAN.weeks[1]
    logs = perfect(PLAN.weeks[0]) + perfect(w)
    res = run(PLAN, logs, [ci(PLAN.weeks[0]), ci(w, (2, 2, 2), pain=True)], w.end_date + timedelta(days=1))
    r = res.records[1]
    assert "R1" in r.rules_fired and "R3" not in r.rules_fired
    assert r.action == "RECOVERY" and res.plan.weeks[2].week_type == RECOVERY
    assert [a.code for a in r.advisories] == ["PAIN_SEE_PROFESSIONAL"]
    assert not any(k.startswith("K") for k in r.rules_fired)  # K and U do not run


def test_r3_low_recovery():
    w = PLAN.weeks[1]
    res = run(PLAN, perfect(PLAN.weeks[0]) + perfect(w), [ci(PLAN.weeks[0]), ci(w, (2, 2, 3))],
              w.end_date + timedelta(days=1))
    assert res.records[1].rules_fired[0] == "R3" and res.records[1].action == "RECOVERY"
    assert res.state.streak == 0


def _logs_until(n_weeks):
    logs, cis = [], []
    for w in PLAN.weeks[:n_weeks]:
        logs += perfect(w)
        cis.append(ci(w))
    return logs, cis


def test_r2_fires_on_day_7_not_day_6():
    logs, cis = _logs_until(5)
    last = max(x.date for x in logs)
    w6 = PLAN.weeks[5]
    assert last == PLAN.weeks[4].end_date  # long run on the last day of the week
    assert first_break_day([last + timedelta(days=k) for k in range(1, 7)], logs, PLAN.weeks[0].start_date, C) is None
    assert first_break_day([last + timedelta(days=7)], logs, PLAN.weeks[0].start_date, C) == last + timedelta(days=7)
    res6 = run(PLAN, logs, cis, w6.end_date)  # days checked up to Saturday = day 6
    assert not any("R2" in r.rules_fired for r in res6.records)
    res7 = run(PLAN, logs, cis, w6.end_date + timedelta(days=1))
    r = res7.records[-1]
    assert r.rules_fired == ["R2"] and r.action == "REPLAN" and r.days_since_last_run == 7
    assert any(n.code == "GOAL_MAY_BE_OPTIMISTIC" for n in r.notes)
    new = res7.plan
    assert new.inputs.start_date == w6.end_date + timedelta(days=1)  # B-3
    assert new.weeks[-1].end_date == PLAN.weeks[-1].end_date  # still ends on race day
    kms = [e.actual_km for e in res7.state.history[-4:]]
    assert kms[-1] == 0.0
    assert new.inputs.current_weekly_km == pytest.approx(sum(kms) / 4)  # 4-week mean (B-9)
    assert new.inputs.override_entry_minimum  # B-18
    assert res7.state.plan_version == 2 and len(res7.plan_versions) == 1
    assert res7.plan_versions[0]["reason"] == "original plan"
    assert all(w.acwr <= 1.5 + 1e-9 for w in new.weeks)


def test_r2_mid_week_in_current_week():
    """Trailing daily check: a break inside the current (unfinished) week."""
    logs, cis = _logs_until(5)
    w5, w6 = PLAN.weeks[4], PLAN.weeks[5]
    logs = [x for x in logs if x.date != w5.end_date]  # no long run on week 5's last day
    last = max(x.date for x in logs)
    d = last + timedelta(days=7)
    assert w6.start_date <= d < w6.end_date  # day 7 falls inside week 6
    res = run(PLAN, logs, cis, d + timedelta(days=1))
    r = res.records[-1]
    assert r.rules_fired == ["R2"] and r.week_label == w6.label
    assert res.state.history[-1].partial is True and res.state.last_processed_end == w6.end_date
    assert res.state.plan_version == 2
    later = run(res.plan, logs, cis, w6.end_date + timedelta(days=1), res.state)
    assert later.state.history[len(res.state.history) - 1].partial is False  # re-counted once week 6 ended


def test_pain_before_break():
    """B-26 (Naji, 21 Nov 2026): pain and a 7-day break in the same week -> R1 handles it, no
    re-plan; if the runner is still not running the next week (no pain), R2 re-plans then."""
    logs, cis = _logs_until(5)
    w6, w7 = PLAN.weeks[5], PLAN.weeks[6]
    res = run(PLAN, logs, cis + [ci(w6, pain=True)], w6.end_date + timedelta(days=1))
    r = res.records[-1]
    assert "R1" in r.rules_fired and "R2" not in r.rules_fired and r.action == "RECOVERY"
    assert [a.code for a in r.advisories] == ["PAIN_SEE_PROFESSIONAL"]
    assert any(n.code == "BREAK_WITH_PAIN" for n in r.notes) and res.state.plan_version == 1
    res2 = run(res.plan, logs, cis + [ci(w6, pain=True), ci(w7)], w7.end_date + timedelta(days=1), res.state)
    assert res2.records[-1].rules_fired[0] == "R2" and res2.records[-1].action == "REPLAN"


def test_pain_and_break_twice_pauses():
    """Pain + no running two weeks in a row -> the plan pauses (R1), it is not re-planned."""
    logs, cis = _logs_until(5)
    w6, w7 = PLAN.weeks[5], PLAN.weeks[6]
    allc = cis + [ci(w6, pain=True), ci(w7, pain=True)]
    res = run(PLAN, logs, allc, w7.end_date + timedelta(days=1))
    assert [x.action for x in res.records[-2:]] == ["RECOVERY", "PAUSE"]
    assert res.state.status == PAUSED and res.state.plan_version == 1


def test_failed_mid_week_resume_keeps_the_week_unprocessed():
    w0, w1 = PLAN.weeks[0], PLAN.weeks[1]
    res = run(PLAN, [], [ci(w0)], w0.end_date + timedelta(days=1))  # no running: R2 fails, paused (B-18)
    assert res.state.status == PAUSED
    n = len(res.state.history)
    r2 = resume(res.plan, [], [ci(w0)], w1.start_date + timedelta(days=3), res.state)
    assert r2.state.status == PAUSED and any(m.code == "STILL_PAUSED" for m in r2.notes)
    assert len(r2.state.history) == n
    r3 = run(r2.plan, [], [ci(w0)], w1.end_date + timedelta(days=1), r2.state)
    assert [x.week_label for x in r3.records] == [w1.label] and r3.records[0].action == "PAUSE"  # B-17


def test_n1_easy_runs_too_hard():
    w = PLAN.weeks[0]
    logs = [replace(x, rpe=5) for x in perfect(w)]  # every easy/long run at RPE 5
    res = run(PLAN, logs, [ci(w)], w.end_date + timedelta(days=1))
    r = res.records[0]
    assert "N1" in r.rules_fired and any(n.code == "EASY_RUNS_TOO_HARD" for n in r.notes)


def test_n2_consider_new_prediction():
    logs, cis, plan, state, recs = [], [], PLAN, None, []
    for w in PLAN.weeks[:4]:
        w = plan.week(w.label)
        logs += perfect(w, frac=0.6)
        cis.append(ci(w))
        res = run(plan, logs, cis, w.end_date + timedelta(days=1), state)
        plan, state = res.plan, res.state
        recs += res.records
    assert ["N2" in r.rules_fired for r in recs] == [False, False, False, True]  # waits for 4 weeks
    assert any(n.code == "CONSIDER_NEW_PREDICTION" for n in recs[-1].notes)
    res = run(PLAN, perfect(PLAN.weeks[0], frac=0.75), [ci(PLAN.weeks[0])], PLAN.weeks[0].end_date + timedelta(days=1))
    assert "N2" not in res.records[0].rules_fired  # 0.75 >= 0.70


def test_no_planned_minutes_skips_k_rules():
    plan = copy.deepcopy(PLAN, memo={id(PLAN.context.cfg): PLAN.context.cfg})
    w = plan.weeks[0]
    w.sessions = []  # a week with no planned run
    extra = [SessionLog(w.start_date + timedelta(days=k), None, DONE, minutes=30.0, rpe=3) for k in (1, 4)]
    res = run(plan, extra, [ci(w)], w.end_date + timedelta(days=1))
    r = res.records[0]
    assert r.compliance is None and any(n.code == "NO_PLANNED_LOAD" for n in r.notes)
    assert not any(k.startswith("K") for k in r.rules_fired) and r.streak_after == r.streak_before


def test_r2_with_no_running_fails_and_pauses():
    w = PLAN.weeks[0]
    res = run(PLAN, [], [ci(w)], w.end_date + timedelta(days=1))
    r = res.records[0]
    assert r.rules_fired == ["R2", "B-18"] and r.action == "PAUSE"
    assert res.state.status == PAUSED and any(n.code == "REPLAN_FAILED" for n in r.notes)


def test_r1_pause_after_two_pain_checkins_and_resume():
    w0, w1, w2 = PLAN.weeks[:3]
    logs = perfect(w0) + perfect(w1)
    cis = [ci(w0, pain=True), ci(w1, pain=True)]
    res = run(PLAN, logs, cis, w1.end_date + timedelta(days=1))
    assert res.records[0].action == "RECOVERY" and res.records[1].action == "PAUSE"
    assert res.state.status == PAUSED
    # B-17: a paused week -> PAUSE, rules ["R1"], no plan change, no R2 even with 7+ days off
    res2 = run(res.plan, logs, cis + [ci(w2)], w2.end_date + timedelta(days=1), res.state)
    r = res2.records[0]
    assert r.action == "PAUSE" and r.rules_fired == ["R1"] and r.days_since_last_run >= 7
    assert res2.plan is res.plan
    res3 = resume(res2.plan, logs, cis + [ci(w2)], w2.end_date + timedelta(days=1), res2.state)
    assert res3.state.status == "ACTIVE" and res3.state.plan_version == 2
    assert res3.plan.inputs.start_date == w2.end_date + timedelta(days=1)
    assert res3.plan.inputs.injury_flag is False  # latest check-in had no pain
    assert any(n.code == "RESUMED" for n in res3.notes)


def test_resume_needs_paused_plan():
    with pytest.raises(ValueError):
        resume(PLAN, [], [], PLAN.weeks[0].end_date, run(PLAN, [], [], PLAN.weeks[0].start_date).state)


# --- U1 ---------------------------------------------------------------------------------

def _types():
    return {t: next(w for w in M_PLAN.weeks if w.week_type == t) for t in (NORMAL, RECOVERY, TAPER, RACE_WEEK)}


def test_u1_needs_all_five_conditions():
    T = _types()
    this, nxt = M_PLAN.weeks[4], T[NORMAL]
    ok = fake_measures(recovery_band="High", hard_rpe_on_target=True)
    assert u1_eligible(3, ok, 6, None, this, nxt, C)
    assert not u1_eligible(2, ok, 6, None, this, nxt, C)  # streak
    assert not u1_eligible(3, replace(ok, recovery_band="Moderate"), 6, None, this, nxt, C)  # band
    assert not u1_eligible(3, replace(ok, hard_rpe_on_target=False), 6, None, this, nxt, C)  # M5
    assert not u1_eligible(3, ok, 6, 3, this, nxt, C)  # cooldown: 3 weeks since the last U1
    assert u1_eligible(3, ok, 7, 3, this, nxt, C)  # 4 weeks: allowed
    for t in (RECOVERY, TAPER, RACE_WEEK):
        assert not u1_eligible(3, ok, 6, None, this, T[t], C)
    hold = copy.copy(nxt)
    hold.spec = replace(nxt.spec, week_type=HOLD)
    assert not u1_eligible(3, ok, 6, None, this, hold, C)
    assert not u1_eligible(3, ok, 6, None, hold, nxt, C)  # F3
    assert not u1_eligible(3, ok, 6, None, T[RECOVERY], nxt, C)  # B-29: not straight after a recovery week


def test_u1_through_engine_steps_forward():
    plan = PLAN
    logs, cis, recs, state = [], [], [], None
    for w in plan.weeks[:8]:
        w = plan.week(w.label)
        logs += perfect(w, rpe=3)  # RPE 3 keeps M5 on target and easy runs easy
        cis.append(ci(w, (4, 4, 4)))
        res = run(plan, logs, cis, w.end_date + timedelta(days=1), state)
        plan, state = res.plan, res.state
        recs += res.records
    u1 = [r for r in recs if "U1" in r.rules_fired]
    assert u1, [r.rules_fired for r in recs]
    first = u1[0]
    assert first.streak_after == 0 and first.streak_before >= 2
    assert first.next_level_km_after >= first.next_level_km_before
    idx = [i for i, r in enumerate(recs) if "U1" in r.rules_fired]
    assert all(b - a >= 4 for a, b in zip(idx, idx[1:]))  # cooldown
    assert all(r.week_type == "normal" for r in u1)  # B-29


# --- F rules and B-1 ----------------------------------------------------------------------

def test_f1_no_change_to_race_week():
    taper = PLAN.weeks[-2]
    assert PLAN.weeks[-1].week_type == RACE_WEEK
    logs, cis = [], []
    for w in PLAN.weeks:
        logs += perfect(w, frac=0.7 if w is taper else 1.0)
        cis.append(ci(w))
    res = run(PLAN, logs, cis, PLAN.weeks[-1].end_date + timedelta(days=1))
    r_taper, r_race = res.records[-2], res.records[-1]
    assert "K1" in r_taper.rules_fired and "F1" in r_taper.rules_fired and r_taper.action == "NONE"
    assert r_taper.next_load_after == pytest.approx(r_taper.next_load_before)
    assert r_race.rules_fired == ["F1"] and r_race.next_week_label is None


def test_f4_r3_on_recovery_week():
    rec_i = next(i for i, w in enumerate(PLAN.weeks) if w.week_type == RECOVERY)
    logs, cis = [], []
    for w in PLAN.weeks[:rec_i]:
        logs += perfect(w)
        cis.append(ci(w, (2, 2, 2) if w is PLAN.weeks[rec_i - 1] else (4, 3, 3)))
    res = run(PLAN, logs, cis, PLAN.weeks[rec_i - 1].end_date + timedelta(days=1))
    r = res.records[-1]
    assert r.rules_fired[:2] == ["R3", "F4"] and r.action == "NONE"
    assert any(n.code == "ALREADY_RECOVERY" for n in r.notes)


def test_r3_on_taper_week_strips_hard_sessions():
    P = M_PLAN
    i = next(i for i, w in enumerate(P.weeks) if w.week_type == TAPER)
    assert P.weeks[i].hard_sessions
    logs, cis = [], []
    for w in P.weeks[:i]:
        logs += perfect(w)
        cis.append(ci(w, (2, 2, 2) if w is P.weeks[i - 1] else (4, 3, 3)))
    res = run(P, logs, cis, P.weeks[i - 1].end_date + timedelta(days=1))
    r = res.records[-1]
    assert r.rules_fired[:2] == ["R3", "F2"] and r.action == "RECOVERY"
    t = res.plan.weeks[i]
    assert t.hard_sessions == [] and t.level_km == pytest.approx(P.weeks[i].level_km)  # B-5


def test_b1_missing_checkin():
    logs, recs, plan, state = [], [], PLAN, None
    for w in PLAN.weeks[:6]:
        logs += perfect(w, rpe=3)
        res = run(plan, logs, [], w.end_date + timedelta(days=1), state)  # no check-ins at all
        plan, state = res.plan, res.state
        recs += res.records
    for r in recs:
        assert r.recovery_band == "Moderate" and r.recovery_score is None and not r.pain
        assert "R3" not in r.rules_fired and "U1" not in r.rules_fired
        assert any(n.code == "NO_CHECKIN" for n in r.notes)


def test_validation():
    w = PLAN.weeks[0]
    s = w.runs[0]
    bad = [SessionLog(s.date, None, DONE, minutes=30, rpe=11), SessionLog(s.date, None, DONE, minutes=0, rpe=3),
           SessionLog(s.date, None, "maybe"), SessionLog(s.date, None, DONE, minutes=30, rpe=3.5)]
    for b in bad:
        with pytest.raises(ValueError):
            run(PLAN, [b], [], w.end_date + timedelta(days=1))
    early = SessionLog(w.start_date - timedelta(days=3), None, DONE, minutes=30, rpe=3)
    res = run(PLAN, [early] + perfect(w), [ci(w)], w.end_date + timedelta(days=1))
    assert [n.code for n in res.notes] == ["LOG_OUTSIDE_PLAN"]



# --- audit 2026-11-27 additions (SPEC-10): F3 and B-23 on P09's hold weeks ------------------------

def _p09():
    from personas.loader import all_personas
    return generate_plan(next(i for m, i in all_personas() if m["id"] == "P09"))  # 6 hold weeks in front


P09 = _p09()


def _p09_week1(answers=(4, 4, 4), frac=1.0, rpe=None):
    w = P09.weeks[0]
    assert w.week_type == HOLD and P09.weeks[1].week_type == HOLD
    logs = perfect(w, frac=frac, rpe=rpe)
    res = run(P09, logs, [ci(w, answers)], w.end_date + timedelta(days=1))
    return res.records[-1]


def test_f3_recovery_on_a_hold_week():
    """F3 / B-14: R3 (low recovery) when next week is a hold week -> make_recovery_week, F3 traced."""
    r = _p09_week1(answers=(1, 1, 1))
    assert r.rules_fired[:2] == ["R3", "F3"] and r.action == "RECOVERY"
    assert r.next_level_km_after == pytest.approx(r.next_level_km_before * C.RECOVERY_WEEK_FRACTION)


def test_b23_k4_applies_when_next_week_is_hold():
    """B-23: a runner-caused ACWR spike caps next week even when next week is a hold week."""
    r = _p09_week1(frac=2.0, rpe=7)
    assert "K4" in r.rules_fired and r.error > C.DEADBAND and r.actual_acwr > C.ACWR_CAP
    assert r.next_level_km_after <= r.planned_level_km + C.FLOAT_EPS
