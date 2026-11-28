"""JSON-ready views of a runner's state for the API (Mobile phase 1).

Views are JSON-ready (plain dicts, lists, strings and numbers; tuples become lists, dates ISO
strings), contain no rules and only reshape engine output. The wording of the notes is the
wording of the Streamlit prototype (``app/streamlit_app.py``) without the markdown.
"""
from __future__ import annotations

from typing import Any

from components.component2 import config as c2config
from components.component2.zones import fmt_time
from components.heat import config as H
from src.pipeline import COURSE_ORDER, INJURY_ORDER

from . import config
from .handoff import PB_DISTANCE_KM, out_of_range, predicted_times_s, typical_error_min
from .labels import WEEKDAYS
from .runner import PRESET_NAMES, PRESETS, Runner, slug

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
    }


def prediction_view(r: Runner) -> dict[str, Any]:
    """The four predicted times and the notes the prediction page shows."""
    p = r.runner_profile
    if r.marathon_min is None or p is None:
        return {"available": False, "profile": None, "marathon_min": None, "times": [],
                "typical_error_min": None, "error_note": "", "conversion_note": None, "out_of_range": []}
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
        "typical_error_min": error,
        "error_note": error_note,
        "conversion_note": conversion_note,
        "out_of_range": [f"{w}. The model has not seen values like this, so treat the prediction with extra care."
                         for w in out_of_range(p)],
    }
