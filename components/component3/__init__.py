"""PACU Component 3: weekly closed-loop feedback controller.

After each plan week, compares the runner's logged minutes with the planned minutes
(adherence, B-12) and changes only the next week's target, always through a
Component 2 hook so Component 2 rebuilds the week and re-runs its safety checks.

Public API:
- run_weekly_update(plan, logs, checkins, as_of, state=None, cfg=config) -> UpdateResult
- resume(plan, logs, checkins, as_of, state, cfg=config) -> UpdateResult   (R1 pause -> R2 re-plan)
- initial_state(plan) -> ControllerState
- replay(original, logs, checkins, as_of, resumed_on=()) -> UpdateResult   (stateless, from the original plan)
"""
from .engine import initial_state, resume, run_weekly_update
from .models import AdjustmentRecord, ControllerState, SessionLog, UpdateResult, WeeklyCheckIn
from .replay import replay

__all__ = [
    "run_weekly_update", "resume", "initial_state", "replay",
    "SessionLog", "WeeklyCheckIn", "ControllerState", "AdjustmentRecord", "UpdateResult",
]
