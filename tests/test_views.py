"""JSON-ready views (Mobile phase 1): meta, runner, prediction, setup, plan, week, adjustments, log entries."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, timedelta

import pytest

from components.component2 import generate_plan
from components.component2.serialize import week_to_dict
from components.component2.zones import fmt_pace
from components.component3.logs import session_ref
from components.heat import config as H
from pacu import config
from pacu.entries import logs_from_entries
from pacu.handoff import RunnerProfile, pb_hms, predicted_times_s, typical_error_min
from pacu.labels import ACTION_NAMES
from pacu.runner import PRESETS, Runner, current_week, preset_logs
from pacu.views import _session_detail
from pacu.views import (adjustments_view, meta_view, plan_view, prediction_view, record_view, runner_view,
                        setup_view, week_view)
from personas.loader import all_personas

PROFILE = RunnerProfile(age=35, bmi=22.5, gender="Male", weekly_km=40.0, runs_per_week=4, long_run_km=18.0,
                        resting_hr=60, experience_months=36, course="Flat", injury_history="No injury",
                        pb_minutes=250.0)
PERSONAS = {m["id"]: i for m, i in all_personas()}


def make_runner(profile: RunnerProfile = PROFILE, marathon_min: float = 250.0) -> Runner:
    r = Runner("A")
    r.profile, r.marathon_min = profile.to_dict(), marathon_min
    return r


def planned_runner(pid: str = "P03") -> Runner:
    """A runner with a prediction and a Component 2 plan (a persona), the demo clock on its first day."""
    r = make_runner()
    r.set_plan(generate_plan(PERSONAS[pid]))
    return r


def test_meta_has_everything_the_forms_need():
    m = meta_view()
    assert [d["code"] for d in m["distances"]] == ["5K", "10K", "HM", "M"]
    assert [d["name"] for d in m["distances"]] == ["5K", "10K", "Half marathon", "Marathon"]
    assert m["recovery_questions"] == list(config.RECOVERY_QUESTIONS)
    assert m["recovery_range"] == [1, 5] and m["input_limits"]["age"] == [10, 99]
    assert {p["code"] for p in m["presets"]} == set(PRESETS)
    assert m["attribution"] == H.ATTRIBUTION
    assert m["notice"].startswith("Synthetic, marathon-only training data")
    json.dumps(m)  # JSON-ready


def test_prediction_view_matches_handoff():
    r = Runner("A")
    r.profile, r.marathon_min = PROFILE.to_dict(), 250.0
    v = prediction_view(r)
    times = predicted_times_s(250.0)
    assert v["available"] and [t["time_s"] for t in v["times"]] == [times[d] for d in ("5K", "10K", "HM", "M")]
    assert v["typical_error_min"] == typical_error_min(True) and v["conversion_note"] is None
    assert v["times"][0]["pace_s_per_km"] == times["5K"] / 5.0
    json.dumps(v)


def test_prediction_view_converted_pb_has_no_error_figure():
    r = Runner("A")
    r.profile = replace(PROFILE, pb_minutes=25.0, pb_distance="5K").to_dict()
    r.marathon_min = 240.0
    v = prediction_view(r)
    assert v["typical_error_min"] is None and "P-3" in v["conversion_note"]


def test_prediction_view_pb_hms_is_the_handoff_split():
    """The PB h/min/s prefill comes from pb_hms (as Streamlit page 1 does), for a marathon PB and a converted PB."""
    for prof in (PROFILE, replace(PROFILE, pb_minutes=25.0 + 7 / 60, pb_distance="5K")):
        r = Runner("A")
        r.profile, r.marathon_min = prof.to_dict(), 250.0
        v = prediction_view(r)
        h, m, s = pb_hms(prof.pb_minutes)
        assert v["pb_hms"] == {"h": h, "m": m, "s": s}
        json.dumps(v)
    assert prediction_view(make_runner())["pb_hms"] == {"h": 4, "m": 10, "s": 0}  # 250.0 min


def test_prediction_view_pb_hms_is_none_without_a_pb_or_prediction():
    no_pb = Runner("A")
    no_pb.profile, no_pb.marathon_min = replace(PROFILE, pb_minutes=None, pb_distance="M").to_dict(), 250.0
    v = prediction_view(no_pb)
    assert v["available"] and v["pb_hms"] is None
    json.dumps(v)
    empty = prediction_view(Runner("A"))
    assert empty["available"] is False and "pb_hms" in empty and empty["pb_hms"] is None
    json.dumps(empty)


def test_views_handle_an_empty_runner():
    r = Runner("A")
    assert prediction_view(r)["available"] is False
    assert runner_view(r) == {"name": "A", "slug": "a", "today": None, "has_prediction": False,
                              "has_plan": False, "heat_on": False, "home_city": None, "usual_run_time": None}


# --- setup ----------------------------------------------------------------------------------

def test_setup_view_defaults():
    r = make_runner()
    v = setup_view(r, date(2026, 11, 29))  # a Sunday
    assert v["start_date"] == "2026-11-30"
    assert v["race_date"] == (date(2026, 11, 30) + timedelta(weeks=config.DEFAULT_PLAN_WEEKS, days=-1)).isoformat()
    hint = predicted_times_s(250.0)["M"] / 42.195 + config.EASY_PACE_HINT_OFFSET_S
    assert v["easy_pace_hint"] == fmt_pace(hint)[:-3]
    assert v["current_weekly_km"] == PROFILE.weekly_km and v["has_logs"] is False
    assert setup_view(r, date(2026, 11, 30))["start_date"] == "2026-12-07"  # a Monday goes to the next one
    json.dumps(v)


def test_setup_view_needs_a_prediction():
    with pytest.raises(ValueError, match="Do 1 · Prediction first."):
        setup_view(Runner("A"), date(2026, 11, 29))


def test_setup_view_warns_when_logs_exist():
    r = planned_runner(); res = r.update(); w = current_week(res)
    r.submit_week(res, w, preset_logs(w, "as_planned"), (4, 4, 4), False)
    v = setup_view(r, date(2026, 11, 29))
    assert v["has_logs"] is True and v["replace_warning"].startswith("You already have a plan with logged weeks.")
    assert setup_view(make_runner(), date(2026, 11, 29))["replace_warning"] is None


# --- plan -----------------------------------------------------------------------------------

def test_plan_view_matches_engine():
    r = planned_runner(); res = r.update(); v = plan_view(r, res)
    assert [w["km"] for w in v["weeks"]] == [week_to_dict(w)["km"] for w in res.plan.weeks]
    assert [p["km"] for p in v["km_series"]["original"]] == [w.km for w in r.original_plan().weeks]
    assert [p["km"] for p in v["km_series"]["current"]] == [w.km for w in res.plan.weeks]
    assert v["km_series"]["ran"] == []
    assert sum(w["is_current"] for w in v["weeks"]) == 1
    f = v["facts"]
    assert f["weeks"] == res.plan.N + res.plan.hold_weeks and f["plan_version"] == 1 and f["status"] == res.state.status == "ACTIVE"
    assert f["capacity"] == res.plan.capacity and f["race_date"] == res.plan.inputs.race_date.isoformat()
    assert [p["label"] for p in v["paces"]] == ["Z1 recovery", "Z2 easy", "Z3 tempo", "Z4 threshold (10K pace)",
                                                "Z5 intervals (5K pace)", "Race pace"]
    assert all(p["pace"].endswith("/km") for p in v["paces"])
    first = v["weeks"][0]
    s = first["sessions"][0]
    assert s["ref"].startswith(f"W{first['label']}-") and isinstance(s["rule_labels"], list)
    json.dumps(v)


def test_plan_view_shows_what_was_run_and_c3_changes():
    r = planned_runner(); res = r.update()
    for _ in range(2):
        w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    v = plan_view(r, res)
    assert [p["km"] for p in v["km_series"]["ran"]] == [h.actual_km for h in res.state.history]
    assert any(w["c3_changes"] and all(c.startswith("C3:") for c in w["c3_changes"]) for w in v["weeks"])
    json.dumps(v)


def test_plan_view_sessions_carry_main_pace():
    r = planned_runner(); res = r.update(); v = plan_view(r, res)
    for pw, w in zip(v["weeks"], res.plan.weeks):
        for sd, s in zip(pw["sessions"], w.sessions):
            assert sd["main_pace"] == _session_detail(w, s)["main_pace"]
    assert any(sd["main_pace"] for pw in v["weeks"] for sd in pw["sessions"])


def test_plan_view_labels_c3_changes():
    r = planned_runner(); res = r.update()
    for _ in range(2):
        w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    changed = [w for w in plan_view(r, res)["weeks"] if w["c3_changes"]]
    assert changed
    for w in changed:
        assert len(w["c3_labels"]) == len(w["c3_changes"])
    assert any(w["c3_labels"][0].startswith("K1: ") for w in changed)


# --- week -----------------------------------------------------------------------------------

def test_week_view_presets_equal_preset_logs():
    r = planned_runner(); res = r.update(); v = week_view(r, res); w = current_week(res)
    assert v["status"] == "active" and [s["ref"] for s in v["sessions"]] == [
        session_ref(w, s) for s in sorted(w.runs, key=lambda s: s.date)]
    assert sum(e["minutes"] or 0 for e in v["presets"]["seventy_percent"]) == pytest.approx(
        sum(x.minutes or 0 for x in preset_logs(w, "seventy_percent")))
    assert set(v["presets"]) == set(PRESETS)
    assert v["week"]["label"] == w.label and v["week"]["runs"] == len(w.runs)
    assert v["week"]["planned_min"] == sum(s.minutes for s in w.runs)
    assert v["next_today"] == (w.end_date + timedelta(days=1)).isoformat() and v["new_plan_note"] is None
    json.dumps(v)


def test_entries_round_trip_preset_and_reject_bad_refs():
    r = planned_runner(); w = current_week(r.update())
    entries = week_view(r, r.update())["presets"]["skip_one"]
    assert logs_from_entries(w, entries, None, paused=False) == preset_logs(w, "skip_one")
    with pytest.raises(ValueError, match="Missing"):
        logs_from_entries(w, entries[1:], None, paused=False)
    with pytest.raises(ValueError, match="duplicate"):
        logs_from_entries(w, entries + entries[:1], None, paused=False)
    with pytest.raises(ValueError, match="W99-2030-01-01"):
        logs_from_entries(w, [{**entries[0], "ref": "W99-2030-01-01"}] + entries[1:], None, paused=False)


@pytest.mark.parametrize("preset", PRESETS)
def test_every_preset_round_trips(preset):
    r = planned_runner(); res = r.update(); w = current_week(res)
    entries = week_view(r, res)["presets"][preset]
    assert logs_from_entries(w, entries, None, paused=False) == preset_logs(w, preset)


def test_entries_extra_run_and_not_done():
    r = planned_runner(); w = current_week(r.update())
    entries = week_view(r, r.update())["presets"]["as_planned"]
    skipped = [{**entries[0], "done": False}] + entries[1:]
    extra = {"date": w.start_date.isoformat(), "minutes": 30, "rpe": 3, "km": 5}
    logs = logs_from_entries(w, skipped, extra, paused=False)
    assert logs[0].status == "skipped" and logs[0].minutes is None
    assert logs[-1].planned_session_ref is None and logs[-1].status == "done" and logs[-1].date == w.start_date
    assert (logs[-1].minutes, logs[-1].rpe, logs[-1].km) == (30.0, 3, 5.0)


def test_entries_malformed_input_is_a_value_error():
    r = planned_runner(); w = current_week(r.update())
    entries = week_view(r, r.update())["presets"]["as_planned"]
    with pytest.raises(ValueError, match="done"):
        logs_from_entries(w, [{"ref": entries[0]["ref"]}] + entries[1:], None, paused=False)
    with pytest.raises(ValueError):
        logs_from_entries(w, [{**entries[0], "minutes": "abc"}] + entries[1:], None, paused=False)
    with pytest.raises(ValueError):
        logs_from_entries(w, entries, {"date": w.start_date.isoformat()}, paused=False)


def test_entries_paused_week_takes_no_entries():
    r = planned_runner(); w = current_week(r.update())
    entries = week_view(r, r.update())["presets"]["as_planned"]
    assert logs_from_entries(w, [], None, paused=True) == []
    with pytest.raises(ValueError, match="paused"):
        logs_from_entries(w, entries, None, paused=True)


def _paused(r: Runner):
    res = r.update()
    for pain in (False, False, True, True):
        w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "as_planned"), (3, 3, 3), pain)
    return res


def test_paused_and_finished_week_views():
    r = planned_runner(); res = _paused(r)
    v = week_view(r, res)
    assert v["status"] == "paused" and "R1" in v["message"]
    assert {n["code"] for n in v["notes"]} <= {"STILL_PAUSED", "REPLAN_FAILED"}
    w = current_week(res)
    assert v["week"]["label"] == w.label and v["sessions"] == [] and v["presets"] == {}
    res = r.resume_now()
    v = week_view(r, res)
    assert v["status"] == "active" and v["new_plan_note"].startswith("New plan (version 2) from today: ")
    assert v["new_plan_note"].endswith("Component 2 rebuilt it from your recent weekly km.")
    assert plan_view(r, res)["facts"]["plan_version"] == 2
    a = adjustments_view(res)
    assert [x["version"] for x in a["replaced_versions"]] == [1] and a["replaced_versions"][0]["superseded_on"]
    json.dumps([v, a])


def test_finished_week_view_and_minutes_series():
    r = planned_runner(); res = r.update()
    while (w := current_week(res)) is not None:
        res = r.submit_week(res, w, preset_logs(w, "seventy_percent"), (4, 4, 4), False)
    v = week_view(r, res)
    assert v["status"] == "finished" and v["week"] is None
    assert v["message"].startswith("Race week is done. Congratulations!")
    a = adjustments_view(res)
    assert [m["week_start"] for m in a["minutes_series"]] == sorted({x.week_start.isoformat() for x in res.records})
    assert sum(m["ran"] for m in a["minutes_series"]) == pytest.approx(sum(x.actual_minutes for x in res.records))
    assert sum(m["planned"] for m in a["minutes_series"]) == pytest.approx(sum(x.planned_minutes for x in res.records))
    json.dumps([v, a])


# --- adjustments ----------------------------------------------------------------------------

def test_adjustments_view_newest_first():
    r = planned_runner(); res = r.update()
    for _ in range(2):
        w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    v = adjustments_view(res)
    assert [x["week_label"] for x in v["records"]] == [x.week_label for x in reversed(res.records)]
    assert any("K1" in x["rules_fired"] for x in v["records"])
    json.dumps(v)


def test_record_view_adds_names():
    r = planned_runner(); res = r.update()
    w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    rec = res.records[0]
    v = record_view(rec)
    assert v["action_name"] == ACTION_NAMES[rec.action] and v["week_label"] == rec.week_label
    assert v["rule_labels"][0].startswith(rec.rules_fired[0])
    assert isinstance(v["notes"], list) and isinstance(v["advisories"], list)
    assert adjustments_view(res)["records"][0] == v
    json.dumps(v)


def test_adjustments_view_with_no_weeks():
    r = planned_runner(); v = adjustments_view(r.update())
    assert v["records"] == [] and v["minutes_series"] == [] and v["empty_note"] == "No weeks submitted yet."


def test_record_view_compliance_and_level_change_text():
    """Streamlit's captions (show_record), built on the server so the phone does no arithmetic."""
    r = planned_runner(); res = r.update()
    w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    rec = res.records[0]
    assert rec.compliance is not None and rec.next_level_km_before is not None and rec.next_level_km_after is not None
    v = record_view(rec)
    pct = f"{rec.compliance * 100:.0f}"
    delta = rec.next_level_km_after - rec.next_level_km_before
    assert v["compliance_text"] == f"{pct}% of plan"
    assert v["next_level_change_text"] == f"was {rec.next_level_km_before:.1f} km ({delta:+.1f} km)"
    assert adjustments_view(res)["records"][0] == v
    json.dumps(v)
    # a known case, computed by hand: 0.7668 of plan, level 40.0 -> 35.3 is -4.7 km
    k = replace(rec, compliance=0.7668, next_level_km_before=40.0, next_level_km_after=35.3)
    kv = record_view(k)
    assert kv["compliance_text"] == "77% of plan" and kv["next_level_km_before"] == 40.0
    assert kv["next_level_change_text"] == "was 40.0 km (-4.7 km)"
    up = record_view(replace(rec, next_level_km_before=30.0, next_level_km_after=31.5))
    assert up["next_level_change_text"] == "was 30.0 km (+1.5 km)"


def test_record_view_texts_are_none_without_the_numbers():
    r = planned_runner(); res = r.update()
    w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "as_planned"), (4, 4, 4), False)
    rec = res.records[0]
    for kw in ({"compliance": None}, {"next_level_km_before": None}, {"next_level_km_after": None}):
        v = record_view(replace(rec, **kw))
        json.dumps(v)
        if "compliance" in kw:
            assert v["compliance_text"] is None and v["next_level_change_text"] is not None
        else:
            assert v["next_level_change_text"] is None and v["compliance_text"] is not None


# --- daily use: Today, saved prefill, Adapt day rows (task 2) --------------------------------------

from components.component2 import config as c2config  # noqa: E402
from components.component2.zones import fmt_time  # noqa: E402
from components.component3.models import DONE, SKIPPED, SessionLog  # noqa: E402
from pacu.runner import PAUSED_NO_LOG  # noqa: E402,F401
from pacu.views import FINISHED_MESSAGE, PAUSED_MESSAGE, today_view  # noqa: E402

TODAY_KEYS = {"status", "message", "today", "week", "days", "today_sessions", "next_runs", "paces", "race",
              "heat_on", "home_city", "next_day_warning", "replan_note", "close_label"}


def _advance_to(r, res, day):
    while r.today_date < day:
        res = r.next_day(res)
    return res


def _hard_or_first(w):
    runs = sorted(w.runs, key=lambda s: s.date)
    return next((s for s in runs if s.slot == "HARD"), runs[0])


def test_today_view_keys_and_week():
    r = planned_runner(); res = r.update()
    v = today_view(r, res)
    assert set(v) == TODAY_KEYS and v["status"] == "active" and v["message"] is None
    assert len(v["days"]) == 7 and sum(d["is_today"] for d in v["days"]) == 1
    assert [d["dow"] for d in v["days"]] == ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    assert v["race"]["days_left"] == (res.plan.inputs.race_date - r.today_date).days
    assert v["race"]["predicted_time"] == fmt_time(
        res.plan.context.paces.race * c2config.DISTANCE_KM[res.plan.inputs.target_distance])
    assert v["week"]["logged_min"] == 0 and v["paces"] == plan_view(r, res)["paces"]
    assert len(v["next_runs"]) <= 2 and all(n["date"] > v["today"] for n in v["next_runs"])
    json.dumps(v)


def test_today_view_session_detail_segments():
    r = planned_runner(); res = r.update()
    w = current_week(res); s = _hard_or_first(w)
    res = _advance_to(r, res, s.date)
    v = today_view(r, res)
    d = v["today_sessions"][0]
    assert d["ref"] == session_ref(w, s)
    assert abs(sum(g["minutes"] for g in d["segments"]) - d["minutes"]) <= 1
    assert d["rpe_range"] == list(c2config.ZONE_RPE_RANGE[d["zone"]])
    assert d["main_pace"] and {"kind", "minutes", "km", "zone", "pace"} <= set(d["segments"][0])


def test_today_view_logged_minutes_after_day_log():
    r = planned_runner(); res = r.update()
    w = current_week(res); s = sorted(w.runs, key=lambda x: x.date)[0]
    res = _advance_to(r, res, s.date)
    res = r.save_day_log(res, SessionLog(s.date, session_ref(w, s), DONE, minutes=30.0, rpe=4, km=5.0))
    v = today_view(r, res)
    assert v["week"]["logged_min"] == 30
    day = next(d for d in v["days"] if d["date"] == s.date.isoformat())
    assert day["logged"] == {"done": True, "minutes": 30}


def test_today_view_paused():
    r = planned_runner(); res = r.update()
    for pain in (False, False, True, True):
        w = current_week(res)
        res = r.submit_week(res, w, preset_logs(w, "as_planned"), (3, 3, 3), pain)
    v = today_view(r, res)
    assert v["status"] == "paused" and v["message"] == PAUSED_MESSAGE and v["today_sessions"] == []


def test_week_view_saved_prefill():
    r = planned_runner(); res = r.update()
    w = current_week(res); s = sorted(w.runs, key=lambda x: x.date)[0]
    res = _advance_to(r, res, s.date)
    res = r.save_day_log(res, SessionLog(s.date, session_ref(w, s), DONE, minutes=30.0, rpe=4, km=5.0))
    sess = week_view(r, res)["sessions"]
    assert sess[0]["saved"] == {"done": True, "minutes": 30.0, "km": 5.0, "rpe": 4, "start_time": None,
                                "indoor": False, "weather": None}
    assert all(x["saved"] is None for x in sess[1:])


def test_week_view_rpe_range_and_saved_weather():
    r = planned_runner(); res = r.update()
    w = current_week(res); s = sorted(w.runs, key=lambda x: x.date)[0]
    res = _advance_to(r, res, s.date)
    res = r.save_day_log(res, SessionLog(s.date, session_ref(w, s), DONE, minutes=30.0, rpe=4, km=5.0))
    for x in week_view(r, res)["sessions"]:
        assert x["rpe_range"] == list(c2config.ZONE_RPE_RANGE[x["zone"]])
    r.logs[0]["weather"] = {"level": 2, "wbgt_mean": 27.5, "source": "open-meteo", "replayed_from": "2026-11-02"}
    v = week_view(r, res)
    assert v["sessions"][0]["saved"]["weather"] == {
        "level": 2, "label": H.LEVEL_LABELS[2], "colour": H.LEVEL_COLOURS[2], "wbgt_mean": 27.5,
        "source": "open-meteo", "replayed_from": "2026-11-02"}
    json.dumps(v)


def test_adjustments_days_rows():
    r = planned_runner(); res = r.update()
    w = current_week(res)
    logs = preset_logs(w, "skip_one")
    res = r.submit_week(res, w, logs, (4, 4, 4), False)
    v = adjustments_view(res, logs)
    d = v["days"][0]
    assert d["record"]["week_label"] == "1" and d["week_label"] == "1"
    statuses = [x["status"] for x in d["rows"]]
    assert statuses.count("skipped") == 1 and set(statuses) == {"skipped", "done"}
    for row in d["rows"]:
        if row["status"] == "done":
            assert row["pace_text"] == fmt_pace(row["minutes"] * 60 / row["km"])
        else:
            assert row["pace_text"] is None
    assert d["extras"] == [] and d["rows"][0]["rpe_range"] == list(c2config.ZONE_RPE_RANGE[d["rows"][0]["zone"]])
    json.dumps(v)


def test_adjustments_days_extras_and_weather():
    r = planned_runner(); res = r.update()
    w = current_week(res)
    logs = preset_logs(w, "as_planned")
    free = next(d for d in (w.start_date + timedelta(days=i) for i in range(7))
                if d not in {s.date for s in w.runs})
    wx = {"level": 3, "wbgt_mean": 29.1, "source": "open-meteo", "replayed_from": None}
    logs[0].weather = wx
    logs.append(SessionLog(free, None, DONE, minutes=20.0, rpe=3, km=0.0))
    res = r.submit_week(res, w, logs, (4, 4, 4), False)
    d = adjustments_view(res, logs)["days"][0]
    assert d["rows"][0]["weather"] == {"level": 3, "label": H.LEVEL_LABELS[3], "colour": H.LEVEL_COLOURS[3],
                                       "wbgt_mean": 29.1, "source": "open-meteo", "replayed_from": None}
    assert len(d["extras"]) == 1 and d["extras"][0]["title"] == "Extra run" and d["extras"][0]["ref"] is None
    assert d["extras"][0]["pace_text"] is None
    logs[0].weather = {"unavailable": True}
    assert adjustments_view(res, logs)["days"][0]["rows"][0]["weather"] is None


def test_adjustments_view_default_logs_unchanged():
    r = planned_runner(); res = r.update()
    w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "as_planned"), (4, 4, 4), False)
    v = adjustments_view(res)
    assert {"records", "minutes_series", "minutes_note", "empty_note", "replaced_versions", "notes", "days"} <= set(v)
    assert all(x["status"] == "missing" for x in v["days"][0]["rows"])


# --- I1: "Next day" that starts a training break (R2) ---------------------------------------------

from components.component3 import config as c3config  # noqa: E402
from pacu.views import DAYS_NOTE_OLD_VERSIONS, NEXT_DAY_WARNING, NO_DAYS_NOTE  # noqa: E402


def _closed_after_one_run():
    """One run on the first planned day, the week closed: two more days without a run start R2."""
    r = planned_runner(); res = r.update()
    w = current_week(res); s = sorted(w.runs, key=lambda x: x.date)[0]
    res = _advance_to(r, res, s.date)
    res = r.save_day_log(res, SessionLog(s.date, session_ref(w, s), DONE, minutes=30.0, rpe=4, km=5.0))
    return r, r.close_week(res, (4, 4, 4), False)


def test_next_day_warning_only_when_the_next_day_replans():
    r, res = _closed_after_one_run()
    v = today_view(r, res)
    assert v["next_day_warning"] is None and v["replan_note"] is None
    res = r.next_day(res)
    saved = json.dumps(r.to_dict())
    v = today_view(r, res)
    assert v["next_day_warning"] == NEXT_DAY_WARNING and f"{c3config.BREAK_DAYS} days" in NEXT_DAY_WARNING
    assert json.dumps(r.to_dict()) == saved  # the dry run never touches the runner
    version = res.state.plan_version
    res = r.next_day(res)
    assert res.state.plan_version == version + 1 and res.state.plan_reason == "R2 re-plan"
    v = today_view(r, res)
    assert v["replan_note"] == (f"PACU rebuilt your plan on {res.state.plan_created_on:%a %d %b} after a training "
                                f"break ({c3config.BREAK_DAYS}+ days with no run saved).")
    a = adjustments_view(res, logs_from_list_(r))
    assert a["days"] == [] and a["records"] and a["days_note"] == DAYS_NOTE_OLD_VERSIONS


def logs_from_list_(r):
    from components.component3.serialize import logs_from_list
    return logs_from_list(r.logs)


def test_days_note():
    r = planned_runner(); res = r.update()
    assert adjustments_view(res)["days_note"] == NO_DAYS_NOTE
    w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "as_planned"), (4, 4, 4), False)
    assert adjustments_view(res)["days_note"] is None


def test_close_week_label_and_day_saved_note():
    r = planned_runner(); res = r.update()
    w = current_week(res)
    nxt = res.plan.weeks[res.plan.weeks.index(w) + 1]
    assert today_view(r, res)["close_label"] == f"Close week {w.label}, set week {nxt.label}"
    assert week_view(r, res)["day_saved_note"] is None
    s = sorted(w.runs, key=lambda x: x.date)[0]
    res = _advance_to(r, res, s.date)
    res = r.save_day_log(res, SessionLog(s.date, session_ref(w, s), DONE, minutes=30.0, rpe=4, km=5.0))
    res = r.save_day_log(res, SessionLog(s.date, None, DONE, minutes=10.0, rpe=3, km=1.0))
    note = week_view(r, res)["day_saved_note"]
    assert note and "1 extra run" in note


# --- I4: plain names for every Component 3 tag in a rule trace -------------------------------------

def test_every_c3_tag_has_a_plain_name():
    import re
    from pathlib import Path
    from pacu.labels import RULE_NAMES
    tags = set()
    for folder in ("components/component2", "components/component3"):
        for f in Path(folder).glob("*.py"):
            tags |= set(re.findall(r"[\"']C3:([A-Za-z0-9-]+)[\"']", f.read_text(encoding="utf-8")))
    assert {"K1", "K4", "U1", "B-5", "B-27", "CATCHUP"} <= tags
    assert tags <= set(RULE_NAMES), tags - set(RULE_NAMES)
