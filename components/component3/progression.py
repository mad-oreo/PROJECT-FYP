"""U1 ("tougher"): progression eligibility, never extra load (B-10)."""
from __future__ import annotations

from typing import Any, Optional

from components.component2.models import NORMAL, Week

from .measures import WeekMeasures


def u1_eligible(streak_after: int, m: WeekMeasures, week_index: int, last_u1_index: Optional[int],
                this_week: Week, nxt: Optional[Week], cfg: Any) -> bool:
    """U1 fires only when all five conditions hold (4.4):
    streak >= U1_STREAK; this week's recovery band is High; M5 on target; at least
    U1_COOLDOWN_WEEKS processed weeks since the last U1; next week is a normal week
    (not hold, recovery, taper or race). B-29 (Naji, 21 Nov 2026): the week just finished
    must be a normal week too, so U1 never fires straight after a recovery (or hold) week.
    """
    if nxt is None or nxt.week_type != NORMAL or this_week.week_type != NORMAL:
        return False
    if streak_after < cfg.U1_STREAK:
        return False
    if m.recovery_band != "High" or not m.hard_rpe_on_target:
        return False
    if last_u1_index is not None and week_index - last_u1_index < cfg.U1_COOLDOWN_WEEKS:
        return False
    return True
