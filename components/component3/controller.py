"""K1-K4: the weekly controller, and the catch_up baseline (Section 8).

Closed-loop weekly structure: LIT: Connor et al. (2022). Easing polarity (missed
minutes are never added back) and "no extra load for overperformance": OWN DESIGN (B-10).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from components.component2.models import TAPER, Message, Week

from .config import FLOAT_EPS
from .measures import WeekMeasures


@dataclass
class KDecision:
    rules: list[str] = field(default_factory=list)
    notes: list[Message] = field(default_factory=list)
    streak_after: int = 0
    factor: Optional[float] = None  # K1
    cap_level_km: Optional[float] = None  # K4


def k_rules(m: WeekMeasures, this_week: Week, nxt: Week, streak: int, cfg: Any) -> KDecision:
    """K1-K3 on the minutes error e (B-12), then K4 on the actual ACWR.

    K1  e < -DEADBAND            f = 1 + KP x e, streak -> 0
    K2  -DEADBAND <= e <= +DEADBAND  no change, streak + 1
    K3a +DEADBAND < e <= +OVERDO_STREAK_MAX  note ABOVE_PLAN, streak + 1
    K3b e > +OVERDO_STREAK_MAX   note TOO_MUCH_TOO_SOON, streak -> 0
    K4  actual ACWR > cap AND e > +DEADBAND (runner-caused, B-28)
                                 next level <= this week's level, streak -> 0
        (F2: not on a taper week)
    """
    eps = cfg.FLOAT_EPS
    e = m.error
    assert e is not None
    d = KDecision(streak_after=streak)
    if e < -cfg.DEADBAND - eps:
        d.rules.append("K1")
        d.factor = 1.0 + cfg.KP * e  # e >= -1, so f >= 0.5 (natural floor)
        d.streak_after = 0
    elif e <= cfg.DEADBAND + eps:
        d.rules.append("K2")
        d.streak_after = streak + 1
    elif e <= cfg.OVERDO_STREAK_MAX + eps:
        d.rules.append("K3a")
        d.notes.append(Message("ABOVE_PLAN", "You ran a bit more than planned. Next week is not increased (K3a)."))
        d.streak_after = streak + 1
    else:
        d.rules.append("K3b")
        d.notes.append(Message("TOO_MUCH_TOO_SOON", "You ran much more than planned. Doing too much too soon "
                                                    "raises injury risk; next week is not increased (K3b)."))
        d.streak_after = 0
    # K4 only for runner-caused spikes (B-28, Naji 21 Nov 2026): the runner ran clearly more
    # minutes than planned (e above the K2 "on plan" band, i.e. K3a or K3b). A spike the plan
    # itself prescribed was already checked by the governor, whole-number RPE noise sits in load,
    # not minutes, and the band also absorbs rounded logged minutes (a perfect week read back
    # from JSON has e of about +1e-5). So K4 fires only with K3a/K3b, never with K1 or K2.
    # OWN DESIGN (B-23): K4 also applies when next week is a hold week; only F2 (taper) excludes it.
    if (m.actual_acwr is not None and m.actual_acwr > cfg.ACWR_CAP + eps and e > cfg.DEADBAND + eps
            and nxt.week_type != TAPER):
        d.rules.append("K4")
        d.cap_level_km = this_week.level_km
        d.notes.append(Message("RUNNER_EXCEEDED_ACWR",
                               f"Your actual training load ratio was {m.actual_acwr:.2f} (above "
                               f"{cfg.ACWR_CAP}); next week will not go above this week's level (K4)."))
        d.streak_after = 0
    return d


def k_target_level(d: KDecision, nxt: Week) -> tuple[Optional[str], Optional[float]]:
    """Which change to apply: "K1" (scale), "K4" (cap) or None. If both apply, the one
    giving the lower next-week level wins (4.3).

    Since B-28, K1 (e < -DEADBAND) and K4 (e > +DEADBAND) cannot fire in the same week, so the
    "both apply" case is unreachable; the min() is kept as a guard in case B-28 is changed."""
    options = []
    if d.factor is not None:
        options.append(("K1", nxt.level_km * d.factor))
    if d.cap_level_km is not None and d.cap_level_km < nxt.level_km - FLOAT_EPS:
        options.append(("K4", d.cap_level_km))
    if not options:
        return None, None
    return min(options, key=lambda x: x[1])


def catch_up_factor(m: WeekMeasures, next_planned_minutes: float, cfg: Any) -> tuple[float, bool]:
    """catch_up mode (B-6, B-12): next target minutes = planned next + (planned - actual),
    floor 0. LIT: Connor et al. (2022) proportional baseline, adapted to week level.
    Returns (factor, hit_floor)."""
    target = next_planned_minutes + (m.planned_minutes - m.actual_minutes)
    if target <= 0:
        return cfg.CATCHUP_FLOOR_FACTOR, True
    return target / next_planned_minutes, False
