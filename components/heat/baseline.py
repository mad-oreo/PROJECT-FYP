"""W6: personal baseline WBGT = median WBGT at the home location at the usual run time over
the past BASELINE_DAYS days (E-4). Computed once at plan start; recomputed only on an R2
re-plan or resume() (the caller decides when)."""
from __future__ import annotations

import statistics
from datetime import date, datetime, time, timedelta
from typing import Any, Optional

from . import config as default_config
from .models import Location, WeatherUnavailable
from .provider import WeatherProvider
from .wbgt import add_wbgt
from .window import hour_at


def baseline_wbgt(provider: WeatherProvider, home: Location, usual_run_time: time, plan_start: date,
                  cfg: Any = default_config) -> Optional[float]:
    """W6. The value for each day is the hour containing the usual run time (W5 convention).
    None if no weather is available (the caller then skips W7, see advice.advise)."""
    first = plan_start - timedelta(days=cfg.BASELINE_DAYS)
    last = plan_start - timedelta(days=1)
    try:
        series = add_wbgt(provider.series(home, first, last), cfg)
    except WeatherUnavailable:
        return None
    vals = []
    for k in range(cfg.BASELINE_DAYS):
        h = hour_at(series.hours, datetime.combine(first + timedelta(days=k), usual_run_time))
        if h is not None and h.wbgt_c is not None:
            vals.append(h.wbgt_c)
    return round(statistics.median(vals), 4) if vals else None
