"""W3: WBGT per hour with the Liljegren method, from the installed library (pywbgt 3.0.7,
K. R. Wodzicki, GPL-3.0; https://github.com/kwodzicki/pywbgt). No WBGT physics is written
here and no simplified (temperature + humidity) WBGT is ever used (brief W3).

Library arguments (from its own docstrings):
- datetime: local hour stamps with gmt = UTC_OFFSET_H, so the library converts to UTC;
- avg = RADIATION_AVG_MIN (60 min): Open-Meteo radiation is the mean of the preceding hour,
  so the library centres the solar geometry in that hour;
- zspeed = 10 m: the library converts 10 m wind to 2 m itself (its own stability class and
  minimum-speed defaults);
- urban flag left at the library default (rural).
"""
from __future__ import annotations

from typing import Any, Optional, Sequence

from . import config as default_config
from .models import HourlyWeather, WeatherSeries


def wbgt_hours(hours: Sequence[HourlyWeather], lat: float, lon: float, cfg: Any = default_config,
               gmt: Optional[float] = None, avg_min: Optional[float] = None, zspeed_m: Optional[float] = None,
               min_speed_ms: Optional[float] = None) -> list[float]:
    """Liljegren WBGT (deg C) for each hour, in order. The keyword overrides exist only so EV2
    can reproduce the library's published test case; the app always uses the config values."""
    if not hours:
        return []
    import numpy
    import pandas
    from metpy.units import units
    from pywbgt.liljegren import wetbulb_globe

    n = len(hours)
    extra = {} if min_speed_ms is None else {"min_speed": units.Quantity(min_speed_ms, "m/s")}
    res = wetbulb_globe(
        pandas.DatetimeIndex([h.time for h in hours]).values,
        numpy.full(n, lat, dtype=float), numpy.full(n, lon, dtype=float),
        units.Quantity(numpy.array([h.ghi_wm2 for h in hours], dtype=float), "watt/meter**2"),
        units.Quantity(numpy.array([h.pressure_hpa for h in hours], dtype=float), "hPa"),
        units.Quantity(numpy.array([h.temp_c for h in hours], dtype=float), "degree_Celsius"),
        units.Quantity(numpy.array([h.dew_c for h in hours], dtype=float), "degree_Celsius"),
        units.Quantity(numpy.array([h.wind_ms for h in hours], dtype=float), "m/s"),
        gmt=float(cfg.UTC_OFFSET_H if gmt is None else gmt),  # scalars, as in the library's own test
        avg=float(cfg.RADIATION_AVG_MIN if avg_min is None else avg_min),
        zspeed=units.Quantity(cfg.WIND_HEIGHT_M if zspeed_m is None else zspeed_m, "meter"),
        **extra,
    )
    return [round(float(v), 4) for v in numpy.asarray(res["Twbg"].to("degree_Celsius").magnitude, dtype=float)]


def add_wbgt(series: WeatherSeries, cfg: Any = default_config) -> WeatherSeries:
    """Fill HourlyWeather.wbgt_c for every hour of the series (in place) and return it."""
    todo = [h for h in series.hours if h.wbgt_c is None]
    for h, v in zip(todo, wbgt_hours(todo, series.location.lat, series.location.lon, cfg)):
        h.wbgt_c = v
    return series
