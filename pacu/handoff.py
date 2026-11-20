"""Component 1 prediction and the Component 1 -> Component 2 handoff.

Shared by the Stage 4 prototype and ``scripts/full_pipeline_demo.py``, so the two always
hand over the same way:
- P-2: the predicted marathon time is converted to 5K/10K/HM with Riegel's power law,
  exponent 1.06 (``src/riegel.py``);
- P-1: a runner with a marathon personal best skips Component 2's entry minimum
  (the plan then carries a BELOW_ENTRY_MINIMUM warning); first-timers keep the check.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any, Optional

from components.component2 import PlanInputs
from src.pipeline import COURSE_ORDER, INJURY_ORDER, feature_list
from src.riegel import all_distances

from . import config

RIEGEL_KEY = {"5K": "5K", "10K": "10K", "21K": "HM", "42K": "M"}  # src/riegel.py names -> Component 2 names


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
    pb_minutes: Optional[float] = None  # marathon personal best; None = first-timer

    @property
    def has_pb(self) -> bool:
        return self.pb_minutes is not None and not (isinstance(self.pb_minutes, float) and math.isnan(self.pb_minutes))

    def features(self) -> dict[str, Any]:
        """One model row, keyed by the training column names."""
        row = {
            "age": self.age, "bmi": self.bmi, "weekly_km": self.weekly_km, "runs_per_week": self.runs_per_week,
            "long_run_distance_km": self.long_run_km, "resting_heart_rate_bpm": self.resting_hr,
            "running_experience_months": self.experience_months,
            "personal_best_minutes": self.pb_minutes if self.has_pb else float("nan"),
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
    if p.has_pb and not p.pb_minutes > 0:
        raise ValueError("personal best must be > 0 minutes")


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
    """Component 2 inputs from a Component 1 prediction. P-1: marathon finishers (has_pb)
    skip the entry minimum."""
    return PlanInputs(target_distance=target_distance, predicted_times_s=dict(times_s),
                      easy_pace_s_per_km=float(easy_pace_s_per_km), current_weekly_km=float(current_weekly_km),
                      recovery_answers=tuple(int(a) for a in recovery_answers), injury_flag=bool(injury_flag),
                      race_date=race_date, start_date=start_date, long_run_weekday=long_run_weekday,
                      max_hr=max_hr, override_entry_minimum=bool(has_pb))
