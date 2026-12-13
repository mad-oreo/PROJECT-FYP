"""Plain names for rule IDs shown in the prototype (same names as the legend in
``scripts/simulate.py`` / ``reports/c3_simulation.md``)."""
from __future__ import annotations

RULE_NAMES = {
    "R1": "Pain (easier week; twice in a row = pause)",
    "R2": "Training break of 7+ days (plan rebuilt)",
    "R3": "Low recovery (easier week)",
    "K1": "Ease next week (ran under plan)",
    "K2": "On plan (no change)",
    "K3a": "Slightly above plan (note only)",
    "K3b": "Too much too soon (note only)",
    "K4": "Load-spike cap (your load ratio went over 1.5)",
    "U1": "Step forward (progression one week earlier)",
    "N1": "Easy runs too hard (note)",
    "N2": "Consider a new prediction (note)",
    "F1": "Race-week protection",
    "B-19": "Break detected mid-week",
    "B-25": "Governor guard (easing would have made the week heavier)",
    "B-5": "Taper recovery (hard sessions made easy, taper volume kept)",
    "B-27": "Intensity before volume (hard sessions made easy to keep the load safe)",
    "CATCHUP": "Catch-up baseline (missed minutes added back)",
}

ACTION_NAMES = {
    "NONE": "No change",
    "SCALE": "Next week scaled",
    "RECOVERY": "Next week made a recovery week",
    "CAP_LEVEL": "Next week capped at this week's level",
    "STEP_FORWARD": "Progression stepped forward",
    "REPLAN": "Plan rebuilt",
    "PAUSE": "Plan paused",
}

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def rule_label(rule_id: str) -> str:
    return f"{rule_id}: {RULE_NAMES[rule_id]}" if rule_id in RULE_NAMES else rule_id
