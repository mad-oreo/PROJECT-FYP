"""Heat Engine W13: heat-aware messages (only when HEAT_ENABLED).

Runs after a week is processed and edits only ``notes`` and ``user_message``: no change to
M, R, K, U or H, so rules_fired, action and loads stay identical (E-10). M5 still blocks U1
after hot hard sessions (conservative, E-10). Reads the ``weather`` dict that the Heat Engine
attached to each log (W12).
"""
from __future__ import annotations

from typing import Any, Sequence

from components.component2.models import Message, Week

from .measures import counted_logs, easy_too_hard, hard_rpe_failures
from .models import PAUSE, AdjustmentRecord, SessionLog

EASY_HOT = ("Your easy runs felt hard. It was hot, so slow down more or run at the cooler time.")
HARD_HOT = Message("HARD_RPE_HIGH_IN_HEAT", "A hard session felt harder than its target effort, and it was hot "
                                            "(Level 3 or above). Heat raises effort at the same pace (W13).")


def _hot(log: SessionLog, cfg: Any) -> bool:
    return bool(log.weather) and int(log.weather.get("level", 0) or 0) >= cfg.HEAT_MESSAGE_MIN_LEVEL


def apply_heat_messages(rec: AdjustmentRecord, week: Week, logs: Sequence[SessionLog], cfg: Any) -> None:
    """W13: mention heat when N1 fired on a hot run, and note a hot M5 failure."""
    if not cfg.HEAT_ENABLED or rec.action == PAUSE:
        return
    counted = counted_logs(week, logs)
    if "N1" in rec.rules_fired and any(_hot(log, cfg) for log, _ in easy_too_hard(counted, cfg)):
        rec.user_message = f"{rec.user_message} {EASY_HOT}".strip()
    if any(_hot(log, cfg) for log, _ in hard_rpe_failures(counted, cfg)):
        if not any(n.code == HARD_HOT.code for n in rec.notes):
            rec.notes.append(HARD_HOT)
