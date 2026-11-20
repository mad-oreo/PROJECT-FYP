"""Stateless replay: run every log from the original plan up to ``as_of``.

Component 3 is deterministic, so replaying all logs from the original plan gives the same
result as updating week by week. Used by the CLI (``__main__``) and the Stage 4 prototype
(``pacu.runner``), so both keep only the original plan inputs, the logs, the check-ins and
the dates ``resume()`` was called on.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Iterable, Sequence

from components.component2.models import PlanResult

from . import config as default_config
from .engine import resume, run_weekly_update
from .models import PAUSED, SessionLog, UpdateResult, WeeklyCheckIn


def replay(original: PlanResult, logs: Sequence[SessionLog], checkins: Sequence[WeeklyCheckIn], as_of: date,
           resumed_on: Iterable[date] = (), cfg: Any = default_config) -> UpdateResult:
    """Replay from the original plan to ``as_of``; ``resumed_on`` = the days resume() was
    called on a PAUSED plan (later days are ignored). Records and notes of every step are
    returned in order."""
    plan, state, records, notes = original, None, [], []
    for d in sorted(set(resumed_on)):
        if d > as_of:
            continue
        res = run_weekly_update(plan, logs, checkins, d, state, cfg)
        plan, state = res.plan, res.state
        records += res.records
        notes += res.notes
        if state.status == PAUSED:
            res = resume(plan, logs, checkins, d, state, cfg)
            plan, state = res.plan, res.state
            records += res.records
            notes += res.notes
    res = run_weekly_update(plan, logs, checkins, as_of, state, cfg)
    res.records = records + res.records
    res.notes = notes + res.notes
    return res
