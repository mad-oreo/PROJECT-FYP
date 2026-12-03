"""Section 3: log validation, session references and matching logs to a week."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Iterable, Optional

from components.component2.models import RACE, Session, Week

from .models import DONE, SKIPPED, SessionLog


def session_ref(week: Week, session: Session) -> str:
    """Reference of a Component 2 session, e.g. ``"W6-2027-01-13"`` (3.1)."""
    return f"W{week.label}-{session.date.isoformat()}"


def validate_log(log: SessionLog, cfg: Any) -> None:
    """3.3 validation: status, RPE in 1..10, minutes > 0 when done. Raises ValueError."""
    if log.status not in (DONE, SKIPPED):
        raise ValueError(f"Log {log.date}: status must be 'done' or 'skipped', got {log.status!r}")
    if log.status == DONE:
        if log.minutes is None or not log.minutes > 0:
            raise ValueError(f"Log {log.date}: minutes must be > 0 when status is done")
        if not isinstance(log.rpe, int) or isinstance(log.rpe, bool) or not cfg.RPE_MIN <= log.rpe <= cfg.RPE_MAX:
            raise ValueError(f"Log {log.date}: RPE must be an integer {cfg.RPE_MIN}-{cfg.RPE_MAX}")
    if log.km is not None and log.km < 0:
        raise ValueError(f"Log {log.date}: km must be >= 0")


def split_outside_plan(logs: Iterable[SessionLog], plan_start: date) -> tuple[list[SessionLog], int]:
    """3.3: logs dated before the plan's first week are ignored (note LOG_OUTSIDE_PLAN)."""
    kept, ignored = [], 0
    for log in logs:
        if log.date < plan_start:
            ignored += 1
        else:
            kept.append(log)
    return kept, ignored


@dataclass
class WeekLogs:
    """Logs of one week, matched to the planned sessions."""

    done: list[tuple[SessionLog, Optional[Session]]]  # (log, planned session or None for extras)
    missed: list[Session]  # planned runs with no done log (skipped or unlogged, 3.1)


def logs_in(logs: Iterable[SessionLog], start: date, end: date) -> list[SessionLog]:
    return sorted((x for x in logs if start <= x.date <= end), key=lambda x: x.date)


def match_week(week: Week, logs: Iterable[SessionLog], until: Optional[date] = None) -> WeekLogs:
    """Match the week's logs (dated start..end, or start..until) to its planned sessions.

    A log whose ref is not one of this week's sessions counts as an extra run (3.1).
    A planned run with no "done" log by the end of the week counts as skipped (3.1).
    Logs matched to the race session are kept with it so M2 can exclude them (A-4).
    """
    end = week.end_date if until is None else min(until, week.end_date)
    by_ref = {session_ref(week, s): s for s in week.sessions}
    done: list[tuple[SessionLog, Optional[Session]]] = []
    done_refs: set[str] = set()
    for log in logs_in(logs, week.start_date, end):
        if log.status != DONE:
            continue
        s = by_ref.get(log.planned_session_ref) if log.planned_session_ref else None
        done.append((log, s))
        if s is not None:
            done_refs.add(log.planned_session_ref)
    missed = [s for s in week.sessions
              if s.slot != RACE and s.date <= end and session_ref(week, s) not in done_refs]
    return WeekLogs(done=done, missed=missed)


def last_run_on_or_before(logs: Iterable[SessionLog], day: date) -> Optional[date]:
    """Date of the last completed run on or before ``day`` (M8)."""
    best: Optional[date] = None
    for log in logs:
        if log.status == DONE and log.date <= day and (best is None or log.date > best):
            best = log.date
    return best
