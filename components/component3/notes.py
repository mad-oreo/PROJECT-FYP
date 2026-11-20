"""N1, N2 (notes that never change load) and the plain-English user message."""
from __future__ import annotations

from typing import Any, Optional, Sequence

from components.component2.models import Message

from .measures import WeekMeasures
from .models import (
    CAP_LEVEL, NONE, PAUSE, RECOVERY_ACTION, REPLAN, SCALE, STEP_FORWARD, HistoryEntry,
)


def n1(m: WeekMeasures, cfg: Any) -> Optional[Message]:
    """N1: at least EASY_RPE_FLAG_COUNT easy/long runs at RPE >= EASY_RPE_FLAG."""
    if m.easy_too_hard_count >= cfg.EASY_RPE_FLAG_COUNT:
        return Message("EASY_RUNS_TOO_HARD", "Your easy runs felt moderate or hard. Slow them down.")
    return None


def n2(history: Sequence[HistoryEntry], cfg: Any) -> Optional[Message]:
    """N2: rolling compliance over the last N2_WINDOW weeks (sum actual minutes / sum
    planned minutes) < N2_THRESHOLD. Waits for a full window (Naji, 21 Nov 2026): no N2
    before N2_WINDOW weeks are logged. Weeks before a re-plan count."""
    if len(history) < cfg.N2_WINDOW:
        return None
    window = list(history)[-cfg.N2_WINDOW:]
    planned = sum(e.planned_minutes for e in window)
    if planned <= 0:
        return None
    rolling = sum(e.actual_minutes for e in window) / planned
    if rolling < cfg.N2_THRESHOLD - cfg.FLOAT_EPS:
        return Message("CONSIDER_NEW_PREDICTION",
                       f"You have done {rolling:.0%} of your planned time over the last {len(window)} weeks. "
                       f"Consider a new race-time prediction (N2).")
    return None


def user_message(action: str, rules: Sequence[str], m: Optional[WeekMeasures]) -> str:
    """One plain-English sentence for the app (Section 6)."""
    r = set(rules)
    if action == PAUSE:
        if "B-18" in r:
            return "There is no recent running to build a new plan from, so your plan is paused."
        if "R1" in r and m is not None and m.pain:
            return ("You reported pain two weeks in a row, so your plan is paused. Please see a doctor or "
                    "physiotherapist before you resume.")
        return "Your plan is paused. Resume it when you are ready to run again."
    if action == REPLAN:
        return "You had a break of a week or more, so your plan has been rebuilt from your recent training."
    if action == RECOVERY_ACTION:
        if "R1" in r:
            return "You reported pain, so next week is easier. Please see a doctor or physiotherapist."
        return "Your recovery answers were low, so next week is easier."
    if action == SCALE:
        if "CATCHUP" in r:
            return "Next week's time has been adjusted to make up the difference from this week."
        if m is not None and m.missed_sessions:
            n = m.missed_sessions
            return f"You missed {n} session{'s' if n != 1 else ''} this week, so next week is a bit lighter."
        return "You ran less than planned this week, so next week is a bit lighter."
    if action == CAP_LEVEL:
        return "Your training load jumped this week, so next week will not go up."
    if action == STEP_FORWARD:
        return "Great consistency. Your plan moves up a step one week earlier."
    if "R2" in r and "F1" in r:
        return "You had a break just before your race. Keep your runs easy and short."
    if "R1" in r:
        return "You reported pain. Please see a doctor or physiotherapist before you run hard."
    if "K3b" in r:
        return "You did much more than planned. Next week stays as planned; too much too soon raises injury risk."
    if "K3a" in r:
        return "You did a bit more than planned. Next week stays as planned."
    if "K1" in r and "F1" in r:
        return "You ran less than planned, but next week is race week, so it stays as planned."
    if "K1" in r:
        return "You ran less than planned; next week was already reduced by the safety check, so it stays as it is."
    if "K2" in r:
        return "Good week. Next week stays as planned."
    if "PAUSED" in r:
        return "Your plan is paused."
    return "Week recorded."
