"""M1-M9: what the runner did in a completed week, compared with the plan."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional, Sequence

from components.component2.models import EASY, HARD, LONG, RACE, Week

from .logs import last_run_on_or_before, match_week
from .models import SessionLog, WeeklyCheckIn


@dataclass
class WeekMeasures:
    actual_load: float  # M2 (ACWR history only, B-12)
    actual_minutes: float  # M2
    actual_km: float  # M2 with B-4
    planned_load: float  # M3
    planned_minutes: float  # M3
    compliance: Optional[float]  # M4, minutes (B-12); None when planned minutes = 0
    error: Optional[float]  # M4
    hard_rpe_on_target: bool  # M5
    easy_too_hard_count: int  # M6
    recovery_score: Optional[int]  # M7; None = no check-in (B-1)
    recovery_band: str  # M7
    pain: bool
    checkin_missing: bool
    actual_acwr: Optional[float]  # M9
    missed_sessions: int
    done_planned_sessions: int


def session_load(log: SessionLog) -> float:
    """M1: minutes x RPE; skipped or unlogged = 0."""
    if log.minutes is None or log.rpe is None:
        return 0.0
    return log.minutes * log.rpe


def log_km(log: SessionLog, easy_pace_s_per_km: float) -> float:
    """B-4: logged km, or minutes / easy pace (min/km) when km is not logged."""
    if log.km is not None:
        return log.km
    return (log.minutes or 0.0) / (easy_pace_s_per_km / 60.0)


def recovery_band(score: Optional[int], cfg: Any) -> str:
    """M7: Component 2's bands. B-1: a missing check-in counts as Moderate."""
    if score is None:
        return "Moderate"
    if score <= cfg.RECOVERY_LOW_MAX:
        return "Low"
    if score >= cfg.RECOVERY_HIGH_MIN:
        return "High"
    return "Moderate"


def planned_minutes(week: Week) -> float:
    """M3: sum of the week's session minutes, race excluded (A-4)."""
    return sum(s.minutes for s in week.runs)


def chronic(history_loads: Sequence[float], cfg: Any) -> Optional[float]:
    """Mean of the last 4 loads (G1 / M9). None when it is 0."""
    window = list(history_loads)[-cfg.CHRONIC_WINDOW_WEEKS:]
    if len(window) < cfg.CHRONIC_WINDOW_WEEKS:
        raise ValueError("H1 history must be padded to 4 weeks")
    c = sum(window) / len(window)
    return c if c > 0 else None


def counted_logs(week: Week, logs: Sequence[SessionLog], until: Optional[date] = None) -> list:
    """M2: the done logs of a week (planned or extra), race excluded, as (log, session or None)."""
    wl = match_week(week, logs, until)
    return [(log, s) for log, s in wl.done if s is None or s.slot != RACE]


def hard_rpe_failures(counted: Sequence, cfg: Any) -> list:
    """M5: done HARD sessions logged above their zone's RPE range (the logs that fail M5)."""
    return [(log, s) for log, s in counted
            if s is not None and s.slot == HARD and s.main_zone in cfg.ZONE_RPE_RANGE
            and log.rpe > cfg.ZONE_RPE_RANGE[s.main_zone][1]]


def easy_too_hard(counted: Sequence, cfg: Any) -> list:
    """M6: done easy/long runs logged at RPE >= EASY_RPE_FLAG (the runs N1 counts)."""
    return [(log, s) for log, s in counted
            if s is not None and s.slot in (EASY, LONG) and log.rpe >= cfg.EASY_RPE_FLAG]


def measure_week(week: Week, logs: Sequence[SessionLog], checkin: Optional[WeeklyCheckIn],
                 history_loads: Sequence[float], easy_pace_s_per_km: float, cfg: Any,
                 until: Optional[date] = None) -> WeekMeasures:
    """M1-M7 and M9 for one week. ``history_loads``: H1 loads before this week (padded).

    ``until``: count only logs up to this day (an R2 that fires mid-week).
    """
    wl = match_week(week, logs, until)
    counted = counted_logs(week, logs, until)  # M2: race excluded
    actual_load = sum(session_load(log) for log, _ in counted)
    actual_minutes = sum(log.minutes or 0.0 for log, _ in counted)
    actual_km = sum(log_km(log, easy_pace_s_per_km) for log, _ in counted)
    p_load, p_min = week.load, planned_minutes(week)
    compliance = actual_minutes / p_min if p_min > 0 else None
    error = compliance - 1.0 if compliance is not None else None

    # M5 (B-2: a week with no planned HARD session passes)
    hard_ok = not hard_rpe_failures(counted, cfg)
    # M6
    easy_hard = len(easy_too_hard(counted, cfg))
    # M7 (B-1)
    if checkin is None:
        score, pain, missing = None, False, True
    else:
        score, pain, missing = sum(checkin.recovery_answers), bool(checkin.pain), False
    c = chronic(history_loads, cfg)
    acwr = actual_load / c if c else None  # M9
    return WeekMeasures(
        actual_load=actual_load, actual_minutes=actual_minutes, actual_km=actual_km,
        planned_load=p_load, planned_minutes=p_min, compliance=compliance, error=error,
        hard_rpe_on_target=hard_ok, easy_too_hard_count=easy_hard,
        recovery_score=score, recovery_band=recovery_band(score, cfg), pain=pain, checkin_missing=missing,
        actual_acwr=acwr, missed_sessions=len(wl.missed),
        done_planned_sessions=sum(1 for _, s in counted if s is not None),
    )


def days_since_last_run(day: date, logs: Sequence[SessionLog], anchor: date) -> int:
    """M8 on ``day``: days since the last completed run, or since ``anchor`` if later.

    ``anchor`` is the day before the plan starts, or the R2 re-plan / resume day (B-19).
    """
    last = last_run_on_or_before(logs, day)
    ref = anchor if last is None or last < anchor else last
    return (day - ref).days


def first_break_day(days: Sequence[date], logs: Sequence[SessionLog], anchor: date, cfg: Any) -> Optional[date]:
    """R2 daily check: the first day on which M8 >= BREAK_DAYS, or None."""
    for d in days:
        if days_since_last_run(d, logs, anchor) >= cfg.BREAK_DAYS:
            return d
    return None


def day_range(start: date, end: date) -> list[date]:
    return [start + timedelta(days=k) for k in range((end - start).days + 1)]
