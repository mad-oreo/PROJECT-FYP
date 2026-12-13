"""Daily logging and the day clock on Runner (daily-use task 1)."""
from __future__ import annotations

from datetime import timedelta

import pytest

from components.component2 import generate_plan
from components.component3.logs import session_ref
from components.component3.models import DONE, SKIPPED, SessionLog
from pacu.runner import (CLOSE_WEEK_FIRST, PAUSED_NO_LOG, Runner, current_week, is_paused,
                         preset_logs)
from personas.loader import all_personas

PERSONAS = {m["id"]: i for m, i in all_personas()}


def make_runner(pid: str = "P03") -> Runner:
    r = Runner("Test Runner")
    r.set_plan(generate_plan(PERSONAS[pid]))
    return r


def first_run(week):
    s = sorted(week.runs, key=lambda x: x.date)[0]
    return s, session_ref(week, s)


def advance_to(r, res, day):
    while r.today_date < day:
        res = r.next_day(res)
    return res


def done(s, ref, minutes):
    return SessionLog(s.date, ref, DONE, minutes=minutes, rpe=4, km=5.0)


def test_save_day_log_adds_and_replaces():
    r = make_runner()
    res = r.update()
    week = current_week(res)
    s, ref = first_run(week)
    res = advance_to(r, res, s.date)
    r.save_day_log(res, done(s, ref, 30.0))
    r.save_day_log(res, done(s, ref, 40.0))
    mine = [l for l in r.logs if l["planned_session_ref"] == ref]
    assert len(mine) == 1 and mine[0]["minutes"] == 40.0


def test_save_day_log_rejects_future_date():
    r = make_runner()
    res = r.update()
    week = current_week(res)
    s, ref = first_run(week)
    assert r.today_date == week.start_date
    later = [x for x in sorted(week.runs, key=lambda x: x.date) if x.date > r.today_date][0]
    with pytest.raises(ValueError):
        r.save_day_log(res, done(later, session_ref(week, later), 30.0))
    assert r.logs == []


def test_save_day_log_rejects_other_week():
    r = make_runner()
    res = r.update()
    week = current_week(res)
    s, _ = first_run(week)
    bad = SessionLog(week.end_date + timedelta(days=1), None, DONE, minutes=30.0, rpe=4, km=5.0)
    with pytest.raises(ValueError):
        r.save_day_log(res, bad)
    assert r.logs == []


def test_save_day_log_invalid_rpe_rolls_back():
    r = make_runner()
    res = r.update()
    week = current_week(res)
    s, ref = first_run(week)
    with pytest.raises(ValueError):
        r.save_day_log(res, SessionLog(s.date, ref, DONE, minutes=30.0, rpe=11, km=5.0))
    assert r.logs == []


def test_next_day_moves_one_day_and_stops_at_week_end():
    r = make_runner()
    res = r.update()
    week = current_week(res)
    start = r.today_date
    res = r.next_day(res)
    assert r.today_date == start + timedelta(days=1)
    while r.today_date < week.end_date:
        res = r.next_day(res)
    assert r.today_date == week.end_date
    before = r.today
    with pytest.raises(ValueError) as e:
        r.next_day(res)
    assert str(e.value) == CLOSE_WEEK_FIRST.format(label=week.label)
    assert r.today == before


def test_submit_week_replaces_day_logs():
    r = make_runner()
    res = r.update()
    week = current_week(res)
    runs = sorted(week.runs, key=lambda x: x.date)
    res = advance_to(r, res, runs[1].date)
    r.save_day_log(res, done(runs[1], session_ref(week, runs[1]), 25.0))
    r.save_day_log(res, done(runs[0], session_ref(week, runs[0]), 20.0))
    full = preset_logs(week, "as_planned")
    res = r.submit_week(res, week, full, (4, 4, 4), False)
    in_week = [l for l in r.logs if week.start_date.isoformat() <= l["date"] <= week.end_date.isoformat()]
    assert len(in_week) == len(full)
    assert sorted(l["planned_session_ref"] for l in in_week) == sorted(l.planned_session_ref for l in full)
    assert r.today_date == week.end_date + timedelta(days=1)


def pause(r):
    res = r.update()
    for pain in (False, False, True, True):
        week = current_week(res)
        if week is None or is_paused(res):
            break
        res = r.submit_week(res, week, preset_logs(week, "as_planned"), (3, 3, 3), pain)
    assert is_paused(res)
    return res


def test_day_log_refused_while_paused():
    r = make_runner()
    res = pause(r)
    s = sorted(r.original_plan().weeks[0].runs, key=lambda x: x.date)[0]
    with pytest.raises(ValueError) as e:
        r.save_day_log(res, SessionLog(s.date, None, DONE, minutes=30.0, rpe=4, km=5.0))
    assert str(e.value) == PAUSED_NO_LOG


def test_r2_break_reached_by_daily_clock():
    r = make_runner()
    res = r.update()
    for _ in range(12):
        week = current_week(res)
        if week is None or is_paused(res):
            break
        while r.today_date < week.end_date:
            res = r.next_day(res)
        res = r.submit_week(res, week, preset_logs(week, "skip_all"), (4, 4, 4), False)
        if any("R2" in rec.rules_fired for rec in res.records):
            break
    assert any("R2" in rec.rules_fired for rec in res.records)


# --- C1: closing a week that was logged day by day ---------------------------------------------

def logged_by_day():
    """Planned run with start time 18:00 on a treadmill, plus two extra runs, all saved by day."""
    from datetime import time
    r = make_runner()
    res = r.update()
    week = current_week(res)
    runs = sorted(week.runs, key=lambda x: x.date)
    res = advance_to(r, res, runs[1].date)
    s, ref = runs[0], session_ref(week, runs[0])
    res = r.save_day_log(res, SessionLog(s.date, ref, DONE, minutes=35.0, rpe=4, km=6.0,
                                         start_time=time(18, 0), indoor=True))
    free = [week.start_date + timedelta(days=i) for i in range(7)]
    free = [d for d in free if d <= r.today_date and d not in {x.date for x in week.runs}]
    for d in free[:1] + [runs[1].date]:
        res = r.save_day_log(res, SessionLog(d, None, DONE, minutes=20.0, rpe=3, km=3.0))
    assert len(r.logs) == 3
    return r, res, week, ref


def test_close_week_keeps_day_logs_and_moves_clock():
    r, res, week, ref = logged_by_day()
    before = [dict(l) for l in r.logs]
    new = r.close_week(res, (4, 4, 4), False)
    assert r.logs == before
    assert len(r.checkins) == 1 and r.checkins[0]["week_label"] == week.label
    assert r.today_date == week.end_date + timedelta(days=1)
    rec = [x for x in new.records if x.week_label == week.label and x.plan_version == res.state.plan_version]
    assert rec and rec[0].actual_minutes == 35.0 + 20.0 + 20.0


def test_submit_week_keeps_start_time_indoor_and_extras():
    r, res, week, ref = logged_by_day()
    r.submit_week(res, week, preset_logs(week, "as_planned"), (4, 4, 4), False)
    mine = [l for l in r.logs if l["planned_session_ref"] == ref]
    assert len(mine) == 1 and mine[0]["start_time"] == "18:00" and mine[0]["indoor"] is True
    extras = [l for l in r.logs if l["planned_session_ref"] is None]
    assert len(extras) == 2


def test_submit_week_with_an_extra_keeps_saved_extras():
    r, res, week, ref = logged_by_day()
    sent = SessionLog(week.start_date, None, DONE, minutes=15.0, rpe=3, km=2.0)
    r.submit_week(res, week, preset_logs(week, "as_planned") + [sent], (4, 4, 4), False)
    assert len([l for l in r.logs if l["planned_session_ref"] is None]) == 3


def test_close_week_refused_while_paused():
    r = make_runner()
    res = pause(r)
    before = (list(r.logs), list(r.checkins), r.today)
    with pytest.raises(ValueError) as e:
        r.close_week(res, (4, 4, 4), False)
    assert str(e.value) == PAUSED_NO_LOG
    assert (r.logs, r.checkins, r.today) == before
