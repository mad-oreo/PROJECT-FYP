"""Request bodies of the PACU API. Bounds come from ``pacu.config`` (INPUT_LIMITS, RECOVERY_RANGE).

These models only reject malformed input; every rule and every value check beyond a form bound is
decided by pacu and Components 1-3 (their ValueError becomes a 400 in ``api.main``).
"""
from __future__ import annotations

import math
from datetime import date, time
from typing import Annotated, Optional

from pydantic import BaseModel, Field, StrictBool, field_validator

from components.component2.serialize import parse_duration
from components.heat import config as H
from pacu import config


def _limits(name: str) -> dict[str, float]:
    lo, hi = config.INPUT_LIMITS[name]
    return {"ge": lo, "le": hi}


def _float_limits(name: str) -> dict[str, float]:
    return {**_limits(name), "allow_inf_nan": False}  # NaN and inf are never a measurement


Finite = Annotated[float, Field(allow_inf_nan=False)]  # a format bound, not a rule
Answer = Annotated[int, Field(ge=config.RECOVERY_RANGE[0], le=config.RECOVERY_RANGE[1])]
N_QUESTIONS = len(config.RECOVERY_QUESTIONS)
RecoveryAnswers = Annotated[list[Answer], Field(min_length=N_QUESTIONS, max_length=N_QUESTIONS)]


def _default_answers() -> list[int]:
    return [config.DEFAULT_RECOVERY_ANSWER] * N_QUESTIONS


class RunnerIn(BaseModel):
    name: str


class ProfileIn(BaseModel):
    """The ten profile fields (weight/height or BMI) plus the personal best (``pb_distance`` None = no personal best)."""

    age: Annotated[int, Field(**_limits("age"))]
    bmi: Optional[Annotated[float, Field(**_float_limits("bmi"))]] = None
    weight_kg: Optional[Annotated[float, Field(**_float_limits("weight_kg"))]] = None
    height_cm: Optional[Annotated[float, Field(**_float_limits("height_cm"))]] = None
    gender: str
    weekly_km: Annotated[float, Field(**_float_limits("weekly_km"))]
    runs_per_week: Annotated[int, Field(**_limits("runs_per_week"))]
    long_run_km: Annotated[float, Field(**_float_limits("long_run_km"))]
    resting_hr: Annotated[int, Field(**_limits("resting_hr"))]
    experience_months: Annotated[int, Field(**_limits("experience_months"))]
    course: str
    injury_history: str
    pb_distance: Optional[str] = None
    pb_h: int = 0
    pb_m: int = 0
    pb_s: int = 0


class PlanIn(BaseModel):
    target_distance: str
    easy_pace: str  # "m:ss" per km
    start_date: date
    race_date: date
    current_weekly_km: Annotated[float, Field(**_float_limits("weekly_km"))]
    long_run_weekday: Optional[int] = None  # Mon = 0; None = the race weekday (A-43)
    @field_validator("easy_pace")
    @classmethod
    def _pace_is_finite(cls, v: str) -> str:
        """Only a readable, finite pace goes on to Component 2 (parse_duration accepts 'inf' and 'nan')."""
        try:
            ok = math.isfinite(parse_duration(v))
        except ValueError:
            ok = False
        if not ok:
            raise ValueError("easy_pace must be a pace like 6:30 (minutes:seconds per km)")
        return v

    max_hr: Optional[Annotated[int, Field(**_limits("max_hr"))]] = None  # 0 or None = unknown
    injured: bool = False
    recovery_answers: RecoveryAnswers = Field(default_factory=_default_answers)
    replace_existing: bool = False


class EntryIn(BaseModel):
    """One planned session of the week: done or skipped, and what was run."""

    ref: str
    done: StrictBool
    minutes: Optional[Finite] = None
    rpe: Optional[int] = None
    km: Optional[Finite] = None


class ExtraRunIn(BaseModel):
    """A run that was not in the plan (date as YYYY-MM-DD)."""

    date: str
    minutes: Finite
    rpe: int
    km: Finite


class WeekIn(BaseModel):
    entries: list[EntryIn] = Field(default_factory=list)  # empty for a rest week while paused
    extra_run: Optional[ExtraRunIn] = None
    recovery_answers: RecoveryAnswers = Field(default_factory=_default_answers)
    pain: bool = False


class CheckInIn(BaseModel):
    """The Sunday check-in alone (POST /close-week): the runs were saved day by day. ``week_start`` (optional)
    names the week the phone showed, so a repeated request cannot close the next week too."""

    recovery_answers: RecoveryAnswers = Field(default_factory=_default_answers)
    pain: bool = False
    week_start: Optional[date] = None


def _hhmm(v: Optional[str]) -> Optional[str]:
    """A clock time as HH:MM (a format bound only)."""
    if v is None:
        return v
    try:
        if len(v) != 5:  # strict HH:MM: "6:30" and "06:30:15" are refused
            raise ValueError
        time.fromisoformat(v)
    except ValueError:
        raise ValueError("must be a time like 06:30 (HH:MM)") from None
    return v


class DayIn(BaseModel):
    """One run saved on the day. ``ref`` None = an extra run (needs ``date``, YYYY-MM-DD)."""

    ref: Optional[str] = None
    date: Optional[str] = None
    done: StrictBool
    minutes: Optional[Finite] = None
    km: Optional[Finite] = None
    rpe: Optional[int] = None
    start_time: Optional[str] = None
    indoor: bool = False

    @field_validator("start_time")
    @classmethod
    def _start_time(cls, v: Optional[str]) -> Optional[str]:
        return _hhmm(v)


class HeatIn(BaseModel):
    """Home city for the Heat Engine; ``city`` None or blank turns it off."""

    city: Optional[str] = None
    usual_run_time: str = H.USUAL_RUN_TIME_DEFAULT

    @field_validator("usual_run_time")
    @classmethod
    def _run_time(cls, v: str) -> str:
        return _hhmm(v) or v
