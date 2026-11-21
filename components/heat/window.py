"""W5 session window and the hour lookup used by W6, W9 and W12."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional, Sequence

from .models import HourlyWeather


def _by_hour(hours: Sequence[HourlyWeather]) -> dict[datetime, HourlyWeather]:
    return {h.time.replace(minute=0, second=0, microsecond=0): h for h in hours}


def hour_at(hours: Sequence[HourlyWeather], when: datetime) -> Optional[HourlyWeather]:
    """The hourly value covering ``when``: each value covers [hour, hour + 1) (W5)."""
    return _by_hour(hours).get(when.replace(minute=0, second=0, microsecond=0))


def window(hours: Sequence[HourlyWeather], start: datetime, minutes: float,
           attr: str = "wbgt_c") -> Optional[tuple[float, float]]:
    """W5: (time-weighted mean, highest hourly value) of ``attr`` over [start, start + minutes].
    Each hourly value covers [hour, hour + 1). None if any needed hour is missing. A window of
    0 minutes is the value of the hour containing ``start``."""
    idx = _by_hour(hours)
    end = start + timedelta(minutes=max(float(minutes), 0.0))
    t = start
    total = weighted = 0.0
    vals: list[float] = []
    while True:
        hour = t.replace(minute=0, second=0, microsecond=0)
        h = idx.get(hour)
        v = None if h is None else getattr(h, attr)
        if v is None:
            return None
        vals.append(v)
        nxt = hour + timedelta(hours=1)
        seg_end = min(nxt, end)
        w = (seg_end - t).total_seconds()
        total += w
        weighted += w * v
        if seg_end >= end:
            break
        t = seg_end
    mean = weighted / total if total > 0 else vals[0]
    return mean, max(vals)
