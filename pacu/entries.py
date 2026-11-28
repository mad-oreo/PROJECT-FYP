"""Turn the week form's entries into Component 3 session logs (Mobile phase 1).

No rules here: this only reshapes what the runner entered into ``SessionLog`` objects and checks that
the entries match the week's planned sessions. Whether a log is valid (minutes, RPE, date inside the
week) is decided by Component 3's ``validate_log`` when the week is submitted, as in the Streamlit app.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from components.component2.models import Week
from components.component3.logs import session_ref
from components.component3.models import DONE, SKIPPED, SessionLog


def logs_from_entries(week: Week, entries: list[dict[str, Any]], extra: Optional[dict[str, Any]],
                      paused: bool) -> list[SessionLog]:
    """Build the logs of one week.

    ``entries``: one ``{"ref", "done", "minutes", "rpe", "km"}`` per planned session. ``extra``: an
    unplanned run ``{"date", "minutes", "rpe", "km"}``. A paused week takes no entries (a rest week).
    Raises ValueError naming the bad, missing or duplicated ref.
    """
    if paused:
        if entries or extra:
            raise ValueError("The plan is paused: submit a rest week without session entries.")
        return []
    planned = [session_ref(week, s) for s in sorted(week.runs, key=lambda s: s.date)]
    seen: set[str] = set()
    logs: list[SessionLog] = []
    for e in entries:
        ref = e.get("ref")
        if ref not in planned:
            raise ValueError(f"Unknown session ref {ref!r} for week {week.label}")
        if ref in seen:
            raise ValueError(f"Session {ref} appears more than once (duplicate ref)")
        seen.add(ref)
        done = e.get("done")
        if not isinstance(done, bool):
            raise ValueError(f"Session {ref}: 'done' must be true or false")
        day = date.fromisoformat(ref.split("-", 1)[1])
        if not done:
            logs.append(SessionLog(day, ref, SKIPPED))
            continue
        try:
            logs.append(SessionLog(day, ref, DONE, minutes=float(e.get("minutes") or 0),
                                   rpe=None if e.get("rpe") is None else int(e["rpe"]),
                                   km=float(e.get("km") or 0)))
        except (TypeError, ValueError):
            raise ValueError(f"Session {ref}: minutes, RPE and km must be numbers") from None
    missing = [ref for ref in planned if ref not in seen]
    if missing:
        raise ValueError(f"Missing entries for {', '.join(missing)}")
    if extra:
        try:
            logs.append(SessionLog(date.fromisoformat(extra["date"]), None, DONE, minutes=float(extra["minutes"]),
                                   rpe=int(extra["rpe"]), km=float(extra["km"])))
        except (KeyError, TypeError, ValueError):
            raise ValueError("Extra run needs a date (YYYY-MM-DD), minutes, RPE and km") from None
    return logs
