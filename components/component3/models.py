"""Data model for PACU Component 3 (Section 3 inputs, Section 6 outputs).

Units: minutes, km, load units (minutes x RPE, session-RPE as Component 2 S6),
dates as ``datetime.date``. Rounding happens only in serialize.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, time
from typing import Any, Optional

from components.component2.models import Message, PlanResult

DONE, SKIPPED = "done", "skipped"
ACTIVE, PAUSED = "ACTIVE", "PAUSED"

# AdjustmentRecord.action values (Section 6)
NONE, SCALE, RECOVERY_ACTION, CAP_LEVEL, STEP_FORWARD, REPLAN, PAUSE = (
    "NONE", "SCALE", "RECOVERY", "CAP_LEVEL", "STEP_FORWARD", "REPLAN", "PAUSE")


@dataclass
class SessionLog:
    """One run the runner reports (3.1). ``planned_session_ref`` None = an extra run."""

    date: date
    planned_session_ref: Optional[str]
    status: str  # "done" | "skipped"
    minutes: Optional[float] = None
    rpe: Optional[int] = None
    km: Optional[float] = None
    # Heat Engine fields (brief 3.2), all optional so old logs load unchanged. Component 3 never
    # reads them except in W13 (heat-aware messages, only when HEAT_ENABLED).
    start_time: Optional[time] = None
    indoor: bool = False  # treadmill / indoor run (W11)
    lat: Optional[float] = None  # rounded workout location (E-1)
    lon: Optional[float] = None
    weather: Optional[dict[str, Any]] = None  # WeatherSnapshot as a dict (W12); see components/heat/models.py


@dataclass
class WeeklyCheckIn:
    """One check-in per plan week (3.2).

    ``plan_version`` (default 1): week labels restart after an R2 re-plan, so a
    check-in names the plan version it belongs to. OWN DESIGN (B-24).
    """

    week_label: str
    recovery_answers: tuple[int, int, int]
    pain: bool = False
    plan_version: int = 1


@dataclass
class HistoryEntry:
    """H1: one completed (or, after a mid-week R2, partly completed) week."""

    plan_version: int
    week_label: str
    start_date: date
    end_date: date
    actual_load: float
    actual_minutes: float
    actual_km: float
    planned_load: float
    planned_minutes: float
    partial: bool = False  # R2 fired mid-week; refreshed once the week has ended


@dataclass
class ControllerState:
    """Carried from one weekly update to the next (3.3)."""

    streak: int = 0
    last_u1_index: Optional[int] = None  # processed-week index of the last U1 (cooldown)
    consecutive_pain: int = 0
    processed_weeks: list[str] = field(default_factory=list)  # "v<version>:<label>"
    status: str = ACTIVE
    # needed to carry the rules across calls and re-plans
    plan_version: int = 1
    plan_created_on: Optional[date] = None
    plan_reason: str = "original plan"
    plan_start: Optional[date] = None  # first day of the original plan (LOG_OUTSIDE_PLAN)
    last_processed_end: Optional[date] = None
    baseline_load: float = 0.0  # Component 2 G6 baseline of the original plan (H1 padding)
    original_recovery_answers: tuple[int, int, int] = (3, 3, 3)
    last_checkin: Optional[WeeklyCheckIn] = None
    m8_reset: Optional[date] = None  # B-19: M8 counts from here after a re-plan or resume
    history: list[HistoryEntry] = field(default_factory=list)
    plan_versions: list[dict[str, Any]] = field(default_factory=list)  # superseded versions

    @property
    def weeks_processed(self) -> int:
        return len(self.processed_weeks)


@dataclass
class AdjustmentRecord:
    """One per processed week (Section 6)."""

    week_label: str
    plan_version: int
    week_start: date
    week_end: date
    week_type: str
    planned_level_km: float
    planned_km: float  # post-governor km actually given (A-31 definition)
    planned_load: float
    planned_minutes: float
    actual_load: float
    actual_minutes: float
    actual_km: float
    compliance: Optional[float]
    error: Optional[float]
    actual_acwr: Optional[float]
    recovery_score: Optional[int]
    recovery_band: str
    pain: bool
    days_since_last_run: int
    hard_rpe_on_target: bool
    easy_too_hard_count: int
    missed_sessions: int
    streak_before: int
    streak_after: int
    rules_fired: list[str] = field(default_factory=list)
    action: str = NONE
    factor: Optional[float] = None
    next_week_label: Optional[str] = None
    next_level_km_before: Optional[float] = None
    next_level_km_after: Optional[float] = None
    next_load_before: Optional[float] = None
    next_load_after: Optional[float] = None
    next_load_counterfactual: Optional[float] = None
    next_pre_governor_acwr: Optional[float] = None
    next_planned_acwr: Optional[float] = None
    governor_fired: Optional[bool] = None
    governor_factor: Optional[float] = None
    notes: list[Message] = field(default_factory=list)
    advisories: list[Message] = field(default_factory=list)
    user_message: str = ""


@dataclass
class UpdateResult:
    """Output of run_weekly_update / resume (Section 6)."""

    plan: PlanResult
    records: list[AdjustmentRecord]
    state: ControllerState
    plan_versions: list[dict[str, Any]]
    notes: list[Message] = field(default_factory=list)  # not tied to a week (LOG_OUTSIDE_PLAN, resume)
