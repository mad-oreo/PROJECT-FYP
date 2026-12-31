"""W5, W7-W10: heat advice for one planned outdoor session. Advice only: the plan is never
edited (E-9). Pipeline (brief Section 5): W5 at the planned time -> W7 or W8 -> W9 -> W10."""
from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Optional

from components.component2.models import HARD, Message, Session
from components.component2.zones import fmt_pace

from . import config as default_config
from .levels import heat_level, level_label
from .models import LIVE, REPLAY, HeatAdvice, Location, WeatherSeries
from .window import window

EFFORT_NOTE = Message("HEAT_USE_EFFORT", "Too hot for pace targets: run by effort (RPE) instead (W8).")
DANGER = Message("HEAT_DANGER", "Dangerous heat at the planned time: do not run outside then (W10).")
UNAVAILABLE = Message("WEATHER_UNAVAILABLE", "Weather unavailable, so run by effort today")  # W2, E-2
NO_BASELINE = Message("BASELINE_UNAVAILABLE", "No baseline WBGT yet, so paces are not heat-adjusted (W6).")


def adjusted_pace(pace_s_per_km: float, wbgt_mean: float, baseline: float,
                  coef: Optional[float] = None, cfg: Any = default_config) -> float:
    """W7: pace x (1 + coef x max(0, WBGT_mean - baseline)). Never faster (E-5)."""
    c = cfg.HEAT_PACE_COEF if coef is None else coef
    return pace_s_per_km * (1.0 + c * max(0.0, wbgt_mean - baseline))


def session_paces(s: Session) -> tuple[Optional[float], dict[str, float]]:
    """(main target pace, zone -> pace for every paced zone in the session)."""
    zones: dict[str, float] = {}
    for seg in s.segments:
        if seg.zone is not None and seg.zone not in zones:
            zones[seg.zone] = seg.pace_s_per_km
    if s.main_set is not None:
        main = s.main_set.pace_s_per_km
    elif s.main_zone in zones:
        main = zones[s.main_zone]
    else:
        main = s.segments[0].pace_s_per_km if s.segments else None
    return main, zones


def best_start(series: WeatherSeries, d: date, minutes: float, planned: time,
               cfg: Any = default_config) -> Optional[tuple[time, float, int]]:
    """W9: the start on the hour within ALLOWED_RUN_HOURS with the lowest window mean; ties
    -> closest to the planned time. Returns (start, mean, level) or None (no data)."""
    planned_min = planned.hour * 60 + planned.minute
    best = None
    lo, hi = cfg.ALLOWED_RUN_HOURS
    for hour in range(lo, hi + 1):
        w = window(series.day(d), datetime.combine(d, time(hour)), minutes)
        if w is None:
            continue
        key = (round(w[0], 6), abs(hour * 60 - planned_min))
        if best is None or key < best[0]:
            best = (key, time(hour), w[0], heat_level(w[1], cfg))
    return None if best is None else (best[1], best[2], best[3])


def advise(session: Session, session_ref: str, series: Optional[WeatherSeries], baseline: Optional[float],
           location: Location, planned_start: time, indoor: bool = False,
           cfg: Any = default_config) -> Optional[HeatAdvice]:
    """Heat advice for one planned session. None for a treadmill/indoor session (W11)."""
    if indoor:
        return None  # W11: no heat advice indoors
    main_pace, zones = session_paces(session)
    rpe = cfg.ZONE_RPE_RANGE.get(session.main_zone) if session.main_zone else None
    adv = HeatAdvice(session_ref=session_ref, date=session.date, planned_start=planned_start,
                     location_city=location.city, weather_source=None if series is None else series.source,
                     baseline_wbgt=baseline, pace_target_original=main_pace, rpe_range=rpe,
                     hr_range=session.hr_range)
    if series is not None:
        adv.replayed_from = series.replayed_from.get(session.date.isoformat())
        # A week can straddle the forecast boundary. Only the mapped days are replays.
        if series.source == REPLAY and not adv.replayed_from:
            adv.weather_source = LIVE
    w = None if series is None else window(series.day(session.date), datetime.combine(session.date, planned_start),
                                            session.minutes)
    if w is None:  # W2 failure -> effort guidance (E-2), no exception
        adv.rules_fired.append("W2")
        adv.advisories.append(UNAVAILABLE)
        adv.effort_mode = True
        adv.user_message = UNAVAILABLE.message + (f" (RPE {rpe[0]}-{rpe[1]})." if rpe else ".")
        return adv

    # W5 (E-3: pace from the mean, level from the highest hour)
    adv.wbgt_mean, adv.wbgt_max = round(w[0], 2), round(w[1], 2)
    adv.heat_level = heat_level(w[1], cfg)
    adv.heat_label = level_label(adv.heat_level, cfg)
    adv.rules_fired.append("W5")

    # W7 or W8
    if adv.heat_level <= cfg.PACE_ADJUST_MAX_LEVEL:
        if baseline is None:
            adv.notes.append(NO_BASELINE)
            adv.pace_target_adjusted = main_pace
            adv.paces_adjusted = dict(zones)
        else:
            adv.rules_fired.append("W7")
            adv.pace_target_adjusted = (None if main_pace is None
                                        else adjusted_pace(main_pace, w[0], baseline, cfg=cfg))
            adv.paces_adjusted = {z: adjusted_pace(p, w[0], baseline, cfg=cfg) for z, p in zones.items()}
    if adv.heat_level >= cfg.EFFORT_MODE_MIN_LEVEL:
        adv.rules_fired.append("W8")
        adv.effort_mode = True
        adv.pace_target_adjusted = None
        adv.paces_adjusted = {}
        adv.notes.append(EFFORT_NOTE)

    # W9
    bs = best_start(series, session.date, session.minutes, planned_start, cfg)
    if bs is not None and w[0] - bs[1] >= cfg.BEST_TIME_MIN_GAIN:
        adv.rules_fired.append("W9")
        adv.best_start, adv.best_wbgt_mean, adv.best_level = bs[0], round(bs[1], 2), bs[2]

    # W10 (suggestions only; swaps keep the planned minutes, E-9)
    if adv.heat_level >= cfg.SAFETY_SWAP_MIN_LEVEL:
        adv.rules_fired.append("W10")
        if adv.best_start is not None and adv.best_level is not None and adv.best_level <= cfg.SWAP_MOVE_MAX_LEVEL:
            adv.swap_options.append(f"Move to {adv.best_start:%H:%M} (Level {adv.best_level})")
        adv.swap_options.append("Run on a treadmill")
        if adv.heat_level >= cfg.DANGER_LEVEL:
            adv.swap_options.append("Rest today")
            adv.advisories.append(DANGER)
        elif session.slot == HARD:
            adv.swap_options.append(f"Easy run of the same {session.minutes:.0f} minutes (Z2, no strides)")
    adv.user_message = _message(adv, session)
    return adv


def _message(adv: HeatAdvice, session: Session) -> str:
    lvl = f"Level {adv.heat_level}, {adv.heat_label}"
    if adv.heat_level is not None and adv.heat_level >= default_config.DANGER_LEVEL:
        return (f"Danger ({lvl}): don't run outside at {adv.planned_start:%H:%M}. Options: "
                + "; ".join(adv.swap_options) + ".")
    if adv.effort_mode:
        rpe = f"RPE {adv.rpe_range[0]}-{adv.rpe_range[1]}" if adv.rpe_range else "easy effort"
        return f"Very hot ({lvl}). Run by effort ({rpe}), no pace target. Options: " + "; ".join(adv.swap_options) + "."
    msg = f"{lvl}. "
    if adv.pace_target_adjusted is not None and adv.pace_target_original is not None:
        if adv.pace_target_adjusted > adv.pace_target_original + default_config.PACE_CHANGE_DISPLAY_MIN_S:
            msg += (f"Slow down to {fmt_pace(adv.pace_target_adjusted)} "
                    f"(normally {fmt_pace(adv.pace_target_original)}).")
        else:
            msg += f"Run at your normal pace, {fmt_pace(adv.pace_target_original)}."
    if adv.best_start is not None:
        msg += f" Cooler at {adv.best_start:%H:%M} (Level {adv.best_level})."
    return msg.strip()
