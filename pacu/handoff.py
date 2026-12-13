"""Component 1 prediction and the Component 1 -> Component 2 handoff.

Shared by the Stage 4 prototype and ``scripts/full_pipeline_demo.py``, so the two always
hand over the same way:
- P-2: the predicted marathon time is converted to 5K/10K/HM with Riegel's power law,
  exponent 1.06 (``src/riegel.py``);
- P-1: a runner with a marathon personal best skips Component 2's entry minimum
  (the plan then carries a BELOW_ENTRY_MINIMUM warning); first-timers keep the check;
- P-3: a personal best from a 5K, 10K or half marathon is converted to a marathon
  equivalent with the same Riegel 1.06 before it goes into the model (the model was trained
  on marathon personal bests only). It does not count as a marathon finish for P-1.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any, Optional

from components.component2 import PlanInputs
from src.pipeline import COURSE_ORDER, INJURY_ORDER, feature_list
from src.riegel import DISTANCES_KM, all_distances, riegel

from . import config

RIEGEL_KEY = {"5K": "5K", "10K": "10K", "21K": "HM", "42K": "M"}  # src/riegel.py names -> Component 2 names
PB_DISTANCE_KM = {RIEGEL_KEY[k]: km for k, km in DISTANCES_KM.items()}  # "5K", "10K", "HM", "M"


@dataclass
class RunnerProfile:
    """The 11 Component 1 inputs (``src/pipeline.feature_list()``) in app-friendly names."""

    age: int
    bmi: float
    gender: str
    weekly_km: float
    runs_per_week: int
    long_run_km: float
    resting_hr: int
    experience_months: int
    course: str
    injury_history: str
    pb_minutes: Optional[float] = None  # personal best at pb_distance (minutes); None = no PB
    pb_distance: str = "M"  # "5K", "10K", "HM" or "M"; older saved runners have no field = marathon
    weight_kg: Optional[float] = None  # optional: saved when entered via weight + height
    height_cm: Optional[float] = None  # optional: saved when entered via weight + height

    @property
    def has_pb(self) -> bool:
        return self.pb_minutes is not None and not (isinstance(self.pb_minutes, float) and math.isnan(self.pb_minutes))

    @property
    def marathon_finisher(self) -> bool:
        """P-1 applies only to a marathon personal best (P-3)."""
        return self.has_pb and self.pb_distance == "M"

    @property
    def pb_marathon_min(self) -> Optional[float]:
        """P-3: the model input, the personal best as a marathon time (Riegel 1.06)."""
        if not self.has_pb:
            return None
        return riegel(self.pb_minutes, PB_DISTANCE_KM[self.pb_distance], PB_DISTANCE_KM["M"])

    def features(self) -> dict[str, Any]:
        """One model row, keyed by the training column names."""
        row = {
            "age": self.age, "bmi": self.bmi, "weekly_km": self.weekly_km, "runs_per_week": self.runs_per_week,
            "long_run_distance_km": self.long_run_km, "resting_heart_rate_bpm": self.resting_hr,
            "running_experience_months": self.experience_months,
            "personal_best_minutes": self.pb_marathon_min if self.has_pb else float("nan"),
            "gender": self.gender, "course_difficulty": self.course, "injury_severity": self.injury_history,
        }
        return {c: row[c] for c in feature_list()}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "RunnerProfile":
        return cls(**d)


def validate_profile(p: RunnerProfile) -> None:
    """Hard errors only (values the model cannot take). Raises ValueError."""
    if p.gender not in config.GENDERS:
        raise ValueError(f"gender must be one of {config.GENDERS}")
    if p.course not in COURSE_ORDER:
        raise ValueError(f"course must be one of {COURSE_ORDER}")
    if p.injury_history not in INJURY_ORDER:
        raise ValueError(f"injury history must be one of {INJURY_ORDER}")
    for name in ("age", "bmi", "weekly_km", "runs_per_week", "long_run_km", "resting_hr", "experience_months"):
        if not getattr(p, name) > 0:
            raise ValueError(f"{name} must be > 0")
    if p.weight_kg is not None and not p.weight_kg > 0:
        raise ValueError("weight_kg must be > 0")
    if p.height_cm is not None and not p.height_cm > 0:
        raise ValueError("height_cm must be > 0")
    if p.pb_distance not in PB_DISTANCE_KM:
        raise ValueError(f"personal best distance must be one of {tuple(PB_DISTANCE_KM)}")
    if p.has_pb and not p.pb_minutes > 0:
        raise ValueError("personal best must be > 0 minutes")


def pb_minutes_from_hms(hours: int, minutes: int, seconds: int) -> float:
    """Personal best in minutes from separate hour, minute and second fields. Raises ValueError."""
    if min(hours, minutes, seconds) < 0 or minutes >= 60 or seconds >= 60:
        raise ValueError("personal best: minutes and seconds must be 0-59, hours 0 or more")
    return hours * 60 + minutes + seconds / 60


def pb_hms(minutes: float) -> tuple[int, int, int]:
    """The inverse of pb_minutes_from_hms (rounded to the second)."""
    h, rem = divmod(int(round(minutes * 60)), 3600)
    m, s = divmod(rem, 60)
    return h, m, s


def bmi_from_weight_height(weight_kg: float, height_cm: float) -> float:
    """Compute BMI (kg/m²) rounded to 1 decimal place from weight (kg) and height (cm)."""
    if not (math.isfinite(weight_kg) and math.isfinite(height_cm) and weight_kg > 0 and height_cm > 0):
        raise ValueError("weight_kg and height_cm must be finite and > 0")
    return round(weight_kg / ((height_cm / 100.0) ** 2), 1)  # DEFINITION: standard BMI kg/m²


def resolve_bmi(bmi: Optional[float], weight_kg: Optional[float], height_cm: Optional[float]) -> float:
    """Resolve BMI from weight/height (takes precedence) or direct BMI, checking INPUT_LIMITS['bmi']."""
    if (weight_kg is None) != (height_cm is None):
        raise ValueError("Provide both weight (kg) and height (cm).")
    if weight_kg is not None and height_cm is not None:
        computed = bmi_from_weight_height(weight_kg, height_cm)
        lo, hi = config.INPUT_LIMITS["bmi"]
        if not lo <= computed <= hi:
            raise ValueError(f"Calculated BMI ({computed:g} kg/m²) must be between {lo:g} and {hi:g}.")
        return computed
    if bmi is not None:
        return float(bmi)
    raise ValueError("Provide weight and height, or BMI.")


def out_of_range(p: RunnerProfile) -> list[str]:
    """Inputs outside the training data range (the model extrapolates there)."""
    out = []
    for col, value in p.features().items():
        if col not in config.TRAINING_RANGE or value is None or (isinstance(value, float) and math.isnan(value)):
            continue
        lo, hi = config.TRAINING_RANGE[col]
        if not lo <= value <= hi:
            out.append(f"{col} = {value:g} is outside the training data ({lo:g}-{hi:g})")
    return out


def load_model(path: Path | str = config.MODEL_PATH) -> Any:
    import joblib  # imported here so Components 2/3 users never need scikit-learn

    return joblib.load(path)


def predict_marathon_min(model: Any, profile: RunnerProfile) -> float:
    """Component 1: predicted marathon finish time in minutes."""
    import pandas as pd

    validate_profile(profile)
    return float(model.predict(pd.DataFrame([profile.features()]))[0])


def predicted_times_s(marathon_min: float) -> dict[str, float]:
    """P-2: Riegel conversion of the marathon prediction to all four distances (seconds)."""
    return {RIEGEL_KEY[k]: v * 60.0 for k, v in all_distances(marathon_min).items()}


def typical_error_min(has_pb: bool) -> float:
    return config.TYPICAL_ERROR_MIN["has_pb" if has_pb else "first_timer"]


def build_plan_inputs(*, has_pb: bool, times_s: dict[str, float], target_distance: str,
                      easy_pace_s_per_km: float, current_weekly_km: float,
                      recovery_answers: tuple[int, int, int], injury_flag: bool, race_date: date,
                      start_date: date, long_run_weekday: Optional[int] = None,
                      max_hr: Optional[int] = None) -> PlanInputs:
    """Component 2 inputs from a Component 1 prediction. P-1: marathon finishers (has_pb =
    a marathon personal best, ``RunnerProfile.marathon_finisher``) skip the entry minimum."""
    return PlanInputs(target_distance=target_distance, predicted_times_s=dict(times_s),
                      easy_pace_s_per_km=float(easy_pace_s_per_km), current_weekly_km=float(current_weekly_km),
                      recovery_answers=tuple(int(a) for a in recovery_answers), injury_flag=bool(injury_flag),
                      race_date=race_date, start_date=start_date, long_run_weekday=long_run_weekday,
                      max_hr=max_hr, override_entry_minimum=bool(has_pb))
