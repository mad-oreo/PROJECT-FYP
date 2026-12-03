"""W11-W12: attach a WeatherSnapshot to logged sessions. Weather never changes compliance."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, time
from typing import Any, Optional, Sequence

from components.component3.models import DONE, SessionLog

from . import config as default_config
from .levels import heat_level
from .location import resolve
from .models import Location, WeatherSnapshot, WeatherUnavailable
from .provider import WeatherProvider
from .wbgt import add_wbgt
from .window import window

TIME_ASSUMED = "WEATHER_TIME_ASSUMED"
UNAVAILABLE = "WEATHER_UNAVAILABLE"


def snapshot_for(log: SessionLog, home: Location, provider: WeatherProvider, usual_run_time: time,
                 cfg: Any = default_config) -> tuple[Optional[WeatherSnapshot], list[str]]:
    """W12 for one log: (snapshot or None, notes). Indoor or not done -> (None, []) (W11)."""
    if log.status != DONE or log.indoor or not log.minutes:
        return None, []
    notes: list[str] = []
    start = log.start_time
    if start is None:
        start, notes = usual_run_time, [TIME_ASSUMED]
    loc = resolve(home, log.lat, log.lon, cfg)  # W1
    try:
        series = add_wbgt(provider.series(loc, log.date, log.date), cfg)
    except WeatherUnavailable:
        return None, notes + [UNAVAILABLE]
    t0 = datetime.combine(log.date, start)
    w = window(series.hours, t0, log.minutes)
    temp = window(series.hours, t0, log.minutes, "temp_c")
    rh = window(series.hours, t0, log.minutes, "rh_pct")
    if w is None or temp is None or rh is None:
        return None, notes + [UNAVAILABLE]
    snap = WeatherSnapshot(wbgt_mean=round(w[0], 2), level=heat_level(w[1], cfg), temp_c=round(temp[0], 1),
                           rh_pct=round(rh[0], 0), source=series.source,
                           start_time=start.isoformat(timespec="minutes"), minutes=float(log.minutes),
                           city=loc.city, replayed_from=series.replayed_from.get(log.date.isoformat()),
                           notes=list(notes))
    return snap, notes


def attach_weather(logs: Sequence[SessionLog], home: Location, provider: WeatherProvider, usual_run_time: time,
                   cfg: Any = default_config) -> list[SessionLog]:
    """W12 for many logs: new SessionLog objects with ``weather`` filled (dict) where possible.
    Only the weather field changes, so minutes, RPE and therefore compliance are untouched."""
    out = []
    for log in logs:
        snap, notes = snapshot_for(log, home, provider, usual_run_time, cfg)
        if snap is not None:
            out.append(replace(log, weather=snap.to_dict()))
        elif notes and log.status == DONE and not log.indoor:
            out.append(replace(log, weather={"unavailable": True, "notes": notes}))
        else:
            out.append(log)
    return out
