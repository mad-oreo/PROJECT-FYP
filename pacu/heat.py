"""Heat Engine glue for the Stage 4 app (brief 7.2). Logic lives in components/heat; this
module only picks the provider, keeps the W6 baseline per plan version and calls the rules."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional

from components.component2.models import Week
from components.component3.logs import session_ref
from components.component3.models import SessionLog, UpdateResult
from components.heat import config as H
from components.heat.advice import advise
from components.heat.attach import attach_weather
from components.heat.baseline import baseline_wbgt
from components.heat.levels import heat_level
from components.heat.location import make_location
from components.heat.models import HeatAdvice, Location, WeatherUnavailable
from components.heat.provider import WeatherProvider, geocode, make_provider
from components.heat.wbgt import add_wbgt

from .runner import Runner


def set_home(runner: Runner, city: str, usual_run_time: time) -> Location:
    """Brief 3.1: geocode the city (Open-Meteo) and store only the name and rounded coordinates
    (E-1). Raises WeatherUnavailable if the city cannot be found or the network is down."""
    loc = geocode(city)
    runner.home_city, runner.home_lat, runner.home_lon = loc.city, loc.lat, loc.lon
    runner.usual_run_time = usual_run_time.strftime("%H:%M")
    runner.heat_baseline = None
    return loc


def home(runner: Runner) -> Optional[Location]:
    if not runner.heat_on:
        return None
    return make_location(runner.home_city or "home", runner.home_lat, runner.home_lon)


def run_time(runner: Runner) -> time:
    return time.fromisoformat(runner.usual_run_time or H.USUAL_RUN_TIME_DEFAULT)


def provider(mode: Optional[str] = None) -> WeatherProvider:
    """One provider per request. Reuse hourly results within the view, never across refreshes."""
    today = datetime.now(timezone(timedelta(hours=H.UTC_OFFSET_H))).date()
    return make_provider(mode or H.WEATHER_MODE, today=today)


def ensure_baseline(runner: Runner, res: UpdateResult, prov: WeatherProvider) -> Optional[float]:
    """W6: compute once per plan version (plan start, R2 re-plan or resume) and keep it. A baseline that
    cannot be computed (weather down) is not kept."""
    loc = home(runner)
    if loc is None or not res.plan.weeks:
        return None
    start = res.state.plan_created_on or res.plan.weeks[0].start_date
    key = f"v{res.state.plan_version}:{start.isoformat()}:{run_time(runner):%H:%M}:{loc.lat},{loc.lon}"
    if runner.heat_baseline and runner.heat_baseline.get("key") == key:
        return runner.heat_baseline.get("wbgt")
    b = baseline_wbgt(prov, loc, run_time(runner), start)
    if b is not None:  # no weather: keep it unset so the next call tries again
        runner.heat_baseline = {"key": key, "wbgt": b}
    return b


def week_advice(runner: Runner, res: UpdateResult, week: Week, prov: WeatherProvider,
                indoor_refs: frozenset[str] = frozenset()) -> dict[str, Optional[HeatAdvice]]:
    """W5, W7-W11 for the week's runs inside the forecast window from the demo clock (brief 4.2).
    Sessions outside the window get no entry; treadmill sessions map to None (W11)."""
    loc = home(runner)
    if loc is None:
        return {}
    today = runner.today_date
    last = today + timedelta(days=H.FORECAST_DAYS - 1)
    runs = [s for s in week.runs if today <= s.date <= last]
    if not runs:
        return {}
    base = ensure_baseline(runner, res, prov)
    try:
        series = add_wbgt(prov.series(loc, min(s.date for s in runs), max(s.date for s in runs)))
    except WeatherUnavailable:
        series = None  # W2: advise() falls back to effort guidance (E-2)
    out: dict[str, Optional[HeatAdvice]] = {}
    for s in runs:
        ref = session_ref(week, s)
        out[ref] = advise(s, ref, series, base, loc, run_time(runner), indoor=ref in indoor_refs)
    return out


def attach(runner: Runner, logs: list[SessionLog], prov: WeatherProvider) -> list[SessionLog]:
    """W12 before a week is submitted. Without a home location, logs are returned unchanged."""
    loc = home(runner)
    return logs if loc is None else attach_weather(logs, loc, prov, run_time(runner))


def describe(adv: Optional[HeatAdvice]) -> dict[str, Any]:
    """A flat row for the UI table."""
    if adv is None:
        return {"Heat": "Treadmill", "WBGT": "", "Target": "no heat advice (W11)", "Cooler time": "", "Options": ""}
    lvl = f"L{adv.heat_level} {adv.heat_label}" if adv.heat_level else "unknown"
    from components.component2.zones import fmt_pace
    if adv.effort_mode:
        target = f"by effort, RPE {adv.rpe_range[0]}-{adv.rpe_range[1]}" if adv.rpe_range else "by effort"
    elif adv.pace_target_adjusted is not None:
        target = fmt_pace(adv.pace_target_adjusted)
    else:
        target = "-"
    src = adv.weather_source or "none"
    if adv.replayed_from:
        src = f"replayed from {adv.replayed_from}"
    return {"Heat": lvl, "WBGT": f"{adv.wbgt_mean:.1f} (max {adv.wbgt_max:.1f})" if adv.wbgt_mean is not None else "-",
            "Target": target, "Cooler time": f"{adv.best_start:%H:%M} (L{adv.best_level})" if adv.best_start else "",
            "Options": "; ".join(adv.swap_options), "Weather": src}


def clear_home(runner: Runner) -> None:
    """Turn the Heat Engine off for this runner: forget the home location and the W6 baseline."""
    runner.home_city = runner.home_lat = runner.home_lon = None
    runner.heat_baseline = None


def hourly_wbgt(runner: Runner, prov: WeatherProvider, day: date) -> list[dict[str, Any]]:
    """WBGT and level for each allowed start hour (W9 range) on one day, for the hour strip.
    [] when heat is off; WeatherUnavailable propagates."""
    loc = home(runner)
    if loc is None:
        return []
    series = add_wbgt(prov.series(loc, day, day))
    lo, hi = H.ALLOWED_RUN_HOURS
    return [{"hour": f"{h.time:%H:00}", "wbgt": round(h.wbgt_c, 1), "level": heat_level(h.wbgt_c)}
            for h in series.hours if h.wbgt_c is not None and h.time.date() == day and lo <= h.time.hour <= hi]
