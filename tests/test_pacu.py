"""Stage 4 prototype (D10): handoff, runner state, the weekly loop and the app itself."""
from __future__ import annotations

import math
from dataclasses import replace
from datetime import date

import pytest

from components.component2 import generate_plan
from components.component3.models import DONE, PAUSED, SKIPPED, SessionLog
from components.component3.replay import replay
from components.component3.serialize import checkins_from_list, logs_from_list
from pacu import config
from pacu.handoff import (RunnerProfile, bmi_from_weight_height, build_plan_inputs, load_model, out_of_range,
                          pb_hms, pb_minutes_from_hms, predict_marathon_min, predicted_times_s, resolve_bmi,
                          typical_error_min, validate_profile)
from pacu.runner import Runner, current_week, is_paused, preset_logs
from personas.loader import all_personas
from src.riegel import all_distances

PERSONAS = {m["id"]: i for m, i in all_personas()}
PROFILE = RunnerProfile(age=35, bmi=22.5, gender="Male", weekly_km=40.0, runs_per_week=4, long_run_km=18.0,
                        resting_hr=60, experience_months=36, course="Flat", injury_history="No injury",
                        pb_minutes=250.0)


# --- handoff (P-1, P-2) -------------------------------------------------------------------

def test_predicted_times_are_riegel_106():
    t = predicted_times_s(240.0)
    assert list(t) == ["5K", "10K", "HM", "M"]
    assert t["M"] == pytest.approx(240 * 60)
    assert t["5K"] == pytest.approx(all_distances(240.0)["5K"] * 60)
    assert t["HM"] / t["M"] == pytest.approx((21.0975 / 42.195) ** 1.06)


def test_p1_marathon_finishers_skip_entry_minimum():
    common = dict(times_s=predicted_times_s(300.0), target_distance="M", easy_pace_s_per_km=480.0,
                  current_weekly_km=20.0, recovery_answers=(4, 4, 4), injury_flag=False,
                  race_date=date(2027, 4, 11), start_date=date(2026, 12, 7))
    with_pb = generate_plan(build_plan_inputs(has_pb=True, **common))
    first = generate_plan(build_plan_inputs(has_pb=False, **common))
    assert with_pb.status == "OK" and any(m.code == "BELOW_ENTRY_MINIMUM" for m in with_pb.warnings)
    assert first.status == "BELOW_ENTRY_MINIMUM"


def test_profile_features_and_ranges():
    f = PROFILE.features()
    assert list(f) == ["age", "bmi", "weekly_km", "runs_per_week", "long_run_distance_km",
                       "resting_heart_rate_bpm", "running_experience_months", "personal_best_minutes",
                       "gender", "course_difficulty", "injury_severity"]
    assert out_of_range(PROFILE) == []
    low = replace(PROFILE, weekly_km=10.0, pb_minutes=None)
    assert math.isnan(low.features()["personal_best_minutes"]) and not low.has_pb
    assert [w.split(" ")[0] for w in out_of_range(low)] == ["weekly_km"]
    assert typical_error_min(True) == config.TYPICAL_ERROR_MIN["has_pb"]


def test_p3_pb_from_shorter_race_is_marathon_equivalent():
    five_k = replace(PROFILE, pb_minutes=25.0, pb_distance="5K")
    assert five_k.has_pb and not five_k.marathon_finisher and PROFILE.marathon_finisher
    assert five_k.features()["personal_best_minutes"] == pytest.approx(25.0 * (42.195 / 5.0) ** 1.06)
    assert PROFILE.features()["personal_best_minutes"] == 250.0  # a marathon PB goes in unchanged
    half = replace(PROFILE, pb_minutes=120.0, pb_distance="HM")
    assert half.pb_marathon_min == pytest.approx(120.0 * 2 ** 1.06)
    old = {k: v for k, v in PROFILE.to_dict().items() if k != "pb_distance"}  # runner saved before P-3
    assert RunnerProfile.from_dict(old).pb_distance == "M"
    with pytest.raises(ValueError):
        predict_marathon_min(None, replace(PROFILE, pb_distance="15K"))


def test_pb_hms_fields():
    assert pb_minutes_from_hms(0, 27, 45) == pytest.approx(27.75)
    assert pb_minutes_from_hms(4, 30, 0) == 270.0
    for bad in ((0, 60, 0), (0, 0, 60), (-1, 0, 0)):
        with pytest.raises(ValueError):
            pb_minutes_from_hms(*bad)
    for hms in ((0, 27, 45), (1, 55, 30), (4, 30, 0)):
        assert pb_hms(pb_minutes_from_hms(*hms)) == hms
    with pytest.raises(ValueError):  # a distance with 0:00:00 is not a personal best
        predict_marathon_min(None, replace(PROFILE, pb_minutes=pb_minutes_from_hms(0, 0, 0), pb_distance="5K"))


def test_prediction_with_saved_model():
    m = load_model()
    with_pb = predict_marathon_min(m, PROFILE)
    first = predict_marathon_min(m, replace(PROFILE, pb_minutes=None))
    assert 120 < with_pb < 420 and 120 < first < 420
    with pytest.raises(ValueError):
        predict_marathon_min(m, replace(PROFILE, gender="Unknown"))


def test_bmi_from_weight_height():
    assert bmi_from_weight_height(70.0, 175.0) == 22.9
    assert bmi_from_weight_height(60.0, 160.0) == 23.4
    for w, h in ((0.0, 175.0), (-70.0, 175.0), (70.0, 0.0), (float("nan"), 175.0), (70.0, float("inf"))):
        with pytest.raises(ValueError):
            bmi_from_weight_height(w, h)


def test_resolve_bmi():
    assert resolve_bmi(None, 70.0, 175.0) == 22.9
    assert resolve_bmi(30.0, 70.0, 175.0) == 22.9  # weight + height takes precedence
    assert resolve_bmi(22.5, None, None) == 22.5
    with pytest.raises(ValueError, match="both"):
        resolve_bmi(None, 70.0, None)
    with pytest.raises(ValueError, match="both"):
        resolve_bmi(None, None, 175.0)
    with pytest.raises(ValueError, match="weight and height, or BMI"):
        resolve_bmi(None, None, None)
    with pytest.raises(ValueError, match="between"):
        resolve_bmi(None, 25.0, 250.0)  # BMI = 4.0 < 12.0
    with pytest.raises(ValueError, match="between"):
        resolve_bmi(None, 250.0, 100.0)  # BMI = 250.0 > 45.0


def test_profile_weight_height_backwards_compatibility():
    legacy = RunnerProfile.from_dict(PROFILE.to_dict())
    assert legacy.weight_kg is None and legacy.height_cm is None
    with_wh = replace(PROFILE, weight_kg=70.0, height_cm=175.0)
    roundtrip = RunnerProfile.from_dict(with_wh.to_dict())
    assert roundtrip.weight_kg == 70.0 and roundtrip.height_cm == 175.0
    assert list(roundtrip.features()) == list(PROFILE.features())
    for bad in (replace(PROFILE, weight_kg=0.0), replace(PROFILE, height_cm=-10.0)):
        with pytest.raises(ValueError):
            validate_profile(bad)


# --- runner state and the weekly loop -------------------------------------------------------

def make_runner(pid="P03") -> Runner:
    r = Runner("Test Runner")
    r.set_plan(generate_plan(PERSONAS[pid]))
    return r


def test_save_load_roundtrip(tmp_path):
    r = make_runner()
    res = r.update()
    w = current_week(res)
    r.submit_week(res, w, preset_logs(w, "as_planned"), (4, 4, 4), False)
    path = r.save(tmp_path)
    assert path.name == "test-runner.json"
    back = Runner.load(path)
    assert back.to_dict() == r.to_dict()
    assert [x.rules_fired for x in back.update().records] == [x.rules_fired for x in r.update().records]


def test_weekly_loop_runs_to_race_day_and_matches_replay():
    """The app loop (submit week by week) = one replay of all logs (Component 3 is
    deterministic); skipping a session eases next week (K1), consistency steps forward (U1)."""
    r = make_runner()
    res, n = r.update(), 0
    while (w := current_week(res)) is not None:
        res = r.submit_week(res, w, preset_logs(w, "skip_one" if 3 <= n < 6 else "as_planned"), (4, 4, 4), False)
        n += 1
    fired = [x.rules_fired for x in res.records]
    assert len(res.records) == n == len(r.original_plan().weeks)
    assert sum("K1" in f for f in fired) == 3 and any("U1" in f for f in fired)
    again = replay(r.original_plan(), logs_from_list(r.logs), checkins_from_list(r.checkins), r.today_date)
    assert [x.rules_fired for x in again.records] == fired


def test_pain_twice_pauses_then_resume_replans():
    """Two weeks of training, then pain two weeks in a row -> R1 pause; resume -> R2 re-plan.
    (A runner who never ran stays paused: the re-plan has 0 km to start from, B-18.)"""
    r = make_runner()
    res = r.update()
    for pain in (False, False, True, True):
        w = current_week(res)
        res = r.submit_week(res, w, preset_logs(w, "as_planned"), (3, 3, 3), pain)
    assert is_paused(res) and res.state.status == PAUSED and res.records[-1].action == "PAUSE"
    res = r.resume_now()
    assert not is_paused(res) and res.state.plan_version == 2 and r.resumed_on == [r.today]
    w = current_week(res)
    assert w is not None and w.start_date >= r.today_date


def test_invalid_log_is_rejected_and_nothing_saved():
    r = make_runner()
    res = r.update()
    w = current_week(res)
    s = w.runs[0]
    bad = [SessionLog(s.date, None, DONE, minutes=30.0, rpe=None, km=5.0)]  # no RPE
    before = r.to_dict()
    with pytest.raises(ValueError):
        r.submit_week(res, w, bad, (4, 4, 4), False)
    assert r.to_dict() == before


def test_presets():
    w = current_week(make_runner().update())
    assert all(x.status == SKIPPED for x in preset_logs(w, "skip_all"))
    skip_one = preset_logs(w, "skip_one")
    assert sum(x.status == SKIPPED for x in skip_one) == 1
    full, seventy = preset_logs(w, "as_planned"), preset_logs(w, "seventy_percent")
    assert sum(x.minutes for x in seventy) == pytest.approx(0.7 * sum(x.minutes for x in full), abs=0.5)


# --- the Streamlit app (headless) -----------------------------------------------------------

def test_app_runs_every_page(tmp_path, monkeypatch):
    st_testing = pytest.importorskip("streamlit.testing.v1")
    r = make_runner()
    r.profile, r.marathon_min = PROFILE.to_dict(), 250.0
    res = r.update()
    w = current_week(res)
    r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    r.save(tmp_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    import pacu.runner as runner_mod

    monkeypatch.setattr(runner_mod.config, "DATA_DIR", tmp_path)
    at = st_testing.AppTest.from_file(str(config.ROOT / "app" / "streamlit_app.py"), default_timeout=60)
    at.session_state["runner"] = Runner.load(tmp_path / "test-runner.json")
    for page in ("1 · Prediction", "2 · Plan setup", "3 · Training plan", "4 · This week", "5 · Adjustments"):
        at.session_state["page"] = page
        at.run()
        assert not at.exception, (page, at.exception)

    # paused plan (R1): the week page shows the resume button and the rest-week form
    p = make_runner()
    res = p.update()
    for pain in (False, False, True, True):
        w = current_week(res)
        res = p.submit_week(res, w, preset_logs(w, "as_planned"), (3, 3, 3), pain)
    at.session_state["runner"] = p
    at.session_state["page"] = "4 · This week"
    at.run()
    assert not at.exception
    labels = [b.label for b in at.button]
    assert "I can run again: resume today" in labels and "Submit a rest week" in labels


# --- Heat Engine in the app (fixtures, no network) ---------------------------------------------

def test_heat_glue_advice_baseline_and_attach():
    from datetime import time, timedelta

    from components.heat.provider import FixtureProvider
    from pacu import heat

    r = make_runner()  # P03 plan starts 2026-12-07
    r.home_city, r.home_lat, r.home_lon, r.usual_run_time = "Kuala Lumpur, Malaysia", 3.1, 101.7, "06:30"
    start = date(2026, 10, 20)
    prov = FixtureProvider().with_date_map({start + timedelta(days=k): start + timedelta(days=k - 35)
                                            for k in range(80)})  # plan dates -> fixture dates
    res = r.update()
    w = current_week(res)
    adv = heat.week_advice(r, res, w, prov)
    assert adv and all(a is not None and a.heat_level for a in adv.values())
    assert r.heat_baseline["wbgt"] is not None and r.heat_baseline["key"].startswith("v1:2026-12-07")
    ref = next(iter(adv))
    assert heat.week_advice(r, res, w, prov, frozenset({ref}))[ref] is None  # treadmill (W11)
    logs = heat.attach(r, preset_logs(w, "as_planned"), prov)
    assert all(x.weather and x.weather["level"] >= 1 for x in logs)
    res2 = r.submit_week(res, w, logs, (4, 4, 4), False)
    assert r.heat_on and res2.records[-1].rules_fired == ["K2"]
    assert all("weather" in x for x in r.logs)  # saved with the runner (rounded location only)
