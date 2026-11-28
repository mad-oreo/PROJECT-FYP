"""JSON-ready views (Mobile phase 1): meta, runner and prediction."""
from __future__ import annotations

import json
from dataclasses import replace

from components.heat import config as H
from pacu import config
from pacu.handoff import RunnerProfile, predicted_times_s, typical_error_min
from pacu.runner import PRESETS, Runner
from pacu.views import meta_view, prediction_view, runner_view

PROFILE = RunnerProfile(age=35, bmi=22.5, gender="Male", weekly_km=40.0, runs_per_week=4, long_run_km=18.0,
                        resting_hr=60, experience_months=36, course="Flat", injury_history="No injury",
                        pb_minutes=250.0)


def make_runner(profile: RunnerProfile = PROFILE, marathon_min: float = 250.0) -> Runner:
    r = Runner("A")
    r.profile, r.marathon_min = profile.to_dict(), marathon_min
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


def test_views_handle_an_empty_runner():
    r = Runner("A")
    assert prediction_view(r)["available"] is False
    assert runner_view(r) == {"name": "A", "slug": "a", "today": None, "has_prediction": False,
                              "has_plan": False, "heat_on": False, "home_city": None}
