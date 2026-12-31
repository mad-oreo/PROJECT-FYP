"""W2: weather providers. The only module that makes network calls (urllib, with a timeout).

- LiveProvider: Open-Meteo forecast API for real dates in [today - 92 days, today + 7 days].
- ReplayProvider: live inside that window; any other date is mapped to the same month and day
  of the most recent past year that is at least ARCHIVE_LAG_DAYS old (Historical API), and
  labelled "replayed weather from <real date>" (brief Section 8; E-11 for the lag).
- FixtureProvider: recorded JSON only (tests and evaluation); never touches the network.

Every provider returns a WeatherSeries of local (Asia/Kuala_Lumpur) hours or raises
WeatherUnavailable. API responses are cached per rounded location and day (brief Section 2).
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Iterable, Optional, Protocol

from . import config as default_config
from .location import make_location
from .models import FIXTURE, LIVE, REPLAY, HourlyWeather, Location, WeatherSeries, WeatherUnavailable

Fetch = Callable[[str, dict[str, Any], float], dict[str, Any]]


def http_get_json(url: str, params: dict[str, Any], timeout: float) -> dict[str, Any]:
    """GET + JSON with a timeout. Any failure -> WeatherUnavailable (W2)."""
    full = f"{url}?{urllib.parse.urlencode(params)}"
    try:
        req = urllib.request.Request(full, headers={"User-Agent": "pacu-fyp-prototype"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception as e:  # network, HTTP, JSON: all mean "no weather" (W2)
        raise WeatherUnavailable(f"{url}: {e}") from e


class WeatherProvider(Protocol):
    def series(self, location: Location, start: date, end: date) -> WeatherSeries: ...


def days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=k) for k in range((end - start).days + 1)]


def parse_hourly(data: dict[str, Any]) -> list[HourlyWeather]:
    """Open-Meteo hourly block -> HourlyWeather list; hours with any missing value are dropped."""
    h = data["hourly"]
    out = []
    for i, t in enumerate(h["time"]):
        vals = [h[k][i] for k in ("temperature_2m", "relative_humidity_2m", "dew_point_2m", "wind_speed_10m",
                                  "shortwave_radiation", "surface_pressure")]
        if any(v is None for v in vals):
            continue
        wb = h.get("wet_bulb_temperature_2m", [None] * len(h["time"]))[i]
        out.append(HourlyWeather(datetime.fromisoformat(t), *[float(v) for v in vals],
                                 wet_bulb_c=None if wb is None else float(wb)))
    return out


def hours_to_jsonable(hours: Iterable[HourlyWeather]) -> list[dict[str, Any]]:
    return [{"time": h.time.isoformat(timespec="minutes"), "temp_c": h.temp_c, "rh_pct": h.rh_pct, "dew_c": h.dew_c,
             "wind_ms": h.wind_ms, "ghi_wm2": h.ghi_wm2, "pressure_hpa": h.pressure_hpa,
             "wet_bulb_c": h.wet_bulb_c} for h in hours]


def hours_from_jsonable(items: Iterable[dict[str, Any]]) -> list[HourlyWeather]:
    return [HourlyWeather(datetime.fromisoformat(x["time"]), x["temp_c"], x["rh_pct"], x["dew_c"], x["wind_ms"],
                          x["ghi_wm2"], x["pressure_hpa"], x.get("wet_bulb_c")) for x in items]


def request_params(location: Location, start: date, end: date, cfg: Any) -> dict[str, Any]:
    return {"latitude": location.lat, "longitude": location.lon, "hourly": ",".join(cfg.HOURLY_VARIABLES),
            "timezone": cfg.TIMEZONE, "wind_speed_unit": cfg.WIND_UNIT,
            "start_date": start.isoformat(), "end_date": end.isoformat()}


class _Cache:
    """One JSON file per (api, rounded location, day). Only complete past days are cached."""

    def __init__(self, cache_dir: Optional[Path]):
        self.dir = cache_dir

    def _path(self, api: str, loc: Location, d: date) -> Optional[Path]:
        return None if self.dir is None else self.dir / f"{api}_{loc.lat:.1f}_{loc.lon:.1f}_{d.isoformat()}.json"

    def get(self, api: str, loc: Location, d: date) -> Optional[list[HourlyWeather]]:
        p = self._path(api, loc, d)
        if p is None or not p.exists():
            return None
        return hours_from_jsonable(json.loads(p.read_text(encoding="utf-8")))

    def put(self, api: str, loc: Location, d: date, hours: list[HourlyWeather]) -> None:
        p = self._path(api, loc, d)
        if p is None:
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(hours_to_jsonable(hours)), encoding="utf-8")


class LiveProvider:
    """Open-Meteo forecast API for real dates (W2)."""

    def __init__(self, today: Optional[date] = None, cfg: Any = default_config, fetch: Fetch = http_get_json,
                 cache_dir: Optional[Path] = None, use_cache: bool = True):
        self.today = today or date.today()
        self.cfg, self.fetch = cfg, fetch
        self.cache = _Cache((cache_dir or cfg.CACHE_DIR) if use_cache else None)
        self._mem: dict[tuple[float, float, date], list[HourlyWeather]] = {}  # this provider's lifetime only

    def in_window(self, d: date) -> bool:
        return (self.today - timedelta(days=self.cfg.PAST_DAYS_MAX) <= d
                <= self.today + timedelta(days=self.cfg.FORECAST_DAYS - 1))

    def series(self, location: Location, start: date, end: date) -> WeatherSeries:
        wanted = days(start, end)
        if not all(self.in_window(d) for d in wanted):
            raise WeatherUnavailable(f"{start}..{end} is outside the live window around {self.today}")
        got: dict[date, list[HourlyWeather]] = {}
        missing = []
        for d in wanted:
            cached = self._mem.get((location.lat, location.lon, d))
            if cached is None and d < self.today:
                cached = self.cache.get("forecast", location, d)
            if cached is not None:
                got[d] = cached
            else:
                missing.append(d)
        if missing:
            data = self.fetch(self.cfg.FORECAST_URL, request_params(location, min(missing), max(missing), self.cfg),
                              self.cfg.HTTP_TIMEOUT_S)
            hours = parse_hourly(data)
            for d in missing:
                got[d] = [h for h in hours if h.time.date() == d]
                self._mem[(location.lat, location.lon, d)] = got[d]
                if d < self.today and len(got[d]) == 24:
                    self.cache.put("forecast", location, d, got[d])
        hours = [h for d in wanted for h in got[d]]
        if not hours:
            raise WeatherUnavailable("no hourly data returned")
        return WeatherSeries(location, hours, LIVE)


def map_replay_date(d: date, today: date, cfg: Any = default_config) -> date:
    """Brief Section 8: the same month and day in the most recent past year whose date is at
    least ARCHIVE_LAG_DAYS old (E-11). 29 February maps to 28 February."""
    latest = today - timedelta(days=cfg.ARCHIVE_LAG_DAYS)
    year = latest.year
    while True:
        day = d.day if not (d.month == 2 and d.day == 29) else 28
        cand = date(year, d.month, day)
        if cand <= latest:
            return cand
        year -= 1


class ReplayProvider:
    """Live inside the live window; replayed real past weather outside it (brief Section 8)."""

    def __init__(self, today: Optional[date] = None, cfg: Any = default_config, fetch: Fetch = http_get_json,
                 cache_dir: Optional[Path] = None, use_cache: bool = True):
        self.cfg, self.fetch = cfg, fetch
        self.live = LiveProvider(today, cfg, fetch, cache_dir, use_cache)
        self.cache = self.live.cache

    @property
    def today(self) -> date:
        return self.live.today

    def _archive_day(self, location: Location, real: date) -> list[HourlyWeather]:
        cached = self.cache.get("archive", location, real)
        if cached is not None:
            return cached
        data = self.fetch(self.cfg.ARCHIVE_URL, request_params(location, real, real, self.cfg), self.cfg.HTTP_TIMEOUT_S)
        hours = [h for h in parse_hourly(data) if h.time.date() == real]
        if len(hours) == 24:
            self.cache.put("archive", location, real, hours)
        return hours

    def series(self, location: Location, start: date, end: date) -> WeatherSeries:
        wanted = days(start, end)
        if all(self.live.in_window(d) for d in wanted):
            return self.live.series(location, start, end)
        hours: list[HourlyWeather] = []
        replayed: dict[str, str] = {}
        for d in wanted:
            if self.live.in_window(d):
                hours += self.live.series(location, d, d).hours
                continue
            real = map_replay_date(d, self.today, self.cfg)
            for h in _fill_wbgt(self._archive_day(location, real), location, self.cfg):
                hours.append(_relabel(h, d))
            replayed[d.isoformat()] = real.isoformat()
        if not hours:
            raise WeatherUnavailable("no replay data")
        return WeatherSeries(location, hours, REPLAY if replayed else LIVE, replayed)


def _relabel(h: HourlyWeather, d: date) -> HourlyWeather:
    """Move a real hour to a requested date. WBGT is carried over: it was computed on the real
    date, so the sun position matches the radiation that was actually measured."""
    return HourlyWeather(datetime.combine(d, h.time.time()), h.temp_c, h.rh_pct, h.dew_c, h.wind_ms, h.ghi_wm2,
                         h.pressure_hpa, h.wet_bulb_c, h.wbgt_c)


def _fill_wbgt(hours: list[HourlyWeather], location: Location, cfg: Any) -> list[HourlyWeather]:
    """W3 on the real-date hours before they are relabelled (replay and mapped fixtures)."""
    from .wbgt import wbgt_hours  # lazy: keeps the WBGT library out of plain imports

    todo = [h for h in hours if h.wbgt_c is None]
    for h, v in zip(todo, wbgt_hours(todo, location.lat, location.lon, cfg)):
        h.wbgt_c = v
    return hours


class FixtureProvider:
    """Recorded responses only (scripts/record_weather_fixtures.py). ``date_map`` maps a
    requested date to a fixture date (evaluation scenarios use fixed dates)."""

    def __init__(self, paths: Optional[Iterable[Path]] = None, date_map: Optional[dict[date, date]] = None,
                 cfg: Any = default_config):
        self.cfg = cfg
        paths = list(paths) if paths is not None else sorted(cfg.FIXTURE_DIR.glob("*.json"))
        self.fixtures: list[tuple[Location, list[HourlyWeather], dict[str, Any]]] = []
        for p in paths:
            raw = json.loads(Path(p).read_text(encoding="utf-8"))
            meta = raw["meta"]
            loc = make_location(meta["city"], meta["lat"], meta["lon"], cfg)
            self.fixtures.append((loc, parse_hourly(raw["response"]), meta))
        self.date_map = date_map or {}
        self._by_day: dict[tuple[float, float], dict[date, list[HourlyWeather]]] = {}
        for loc, hours, _ in self.fixtures:
            by_day: dict[date, list[HourlyWeather]] = {}
            for h in hours:
                by_day.setdefault(h.time.date(), []).append(h)
            self._by_day[(loc.lat, loc.lon)] = by_day
        self._wbgt_done: set[tuple[float, float]] = set()

    def with_date_map(self, date_map: dict[date, date]) -> "FixtureProvider":
        """Same loaded fixtures (and computed WBGT), different date mapping."""
        other = object.__new__(FixtureProvider)
        other.__dict__.update(self.__dict__)
        other.date_map = date_map
        return other

    def locations(self) -> list[Location]:
        return [loc for loc, _, _ in self.fixtures]

    def series(self, location: Location, start: date, end: date) -> WeatherSeries:
        key = (location.lat, location.lon)
        if key not in self._by_day:
            raise WeatherUnavailable(f"no fixture for {location}")
        by_day = self._by_day[key]
        if self.date_map and key not in self._wbgt_done:  # mapped dates: WBGT on the real dates, once
            _fill_wbgt([h for hs in by_day.values() for h in hs], location, self.cfg)
            self._wbgt_done.add(key)
        out: list[HourlyWeather] = []
        replayed: dict[str, str] = {}
        for d in days(start, end):
            real = self.date_map.get(d, d)
            if real not in by_day:
                raise WeatherUnavailable(f"fixture has no data for {real}")
            out += [_relabel(h, d) for h in by_day[real]] if real != d else by_day[real]
            if real != d:
                replayed[d.isoformat()] = real.isoformat()
        return WeatherSeries(location, out, FIXTURE, replayed)


def geocode(city: str, cfg: Any = default_config, fetch: Fetch = http_get_json) -> Location:
    """Brief 3.1: city name -> rounded Location (Open-Meteo geocoding). Raises WeatherUnavailable."""
    # Prefer local matches for bare names. A saved "City, Malaysia" or a Malaysian
    # shortcut must never fall back to a namesake in another country.
    name, sep, country = city.strip().rpartition(",")
    malaysia = country.strip().casefold() in ("malaysia", "my") and bool(sep)
    query = name.strip() if malaysia else city.strip()
    if not sep or malaysia:
        query = {"kl": "Kuala Lumpur", "jb": "Johor Bahru", "kk": "Kota Kinabalu",
                 "pj": "Petaling Jaya"}.get(query.casefold(), query)
    params = {"name": query, "count": 1, "language": "en", "format": "json"}
    if not sep or malaysia:
        params["countryCode"] = "MY"
    results = fetch(cfg.GEOCODING_URL, params, cfg.HTTP_TIMEOUT_S).get("results") or []
    if not results and not sep and query == city.strip():
        # Preserve the existing free-text search for places outside Malaysia.
        del params["countryCode"]
        results = fetch(cfg.GEOCODING_URL, params, cfg.HTTP_TIMEOUT_S).get("results") or []
    if not results:
        raise WeatherUnavailable(f"city not found: {city}")
    r = results[0]
    name = ", ".join(x for x in (r.get("name"), r.get("country")) if x)
    return make_location(name, r["latitude"], r["longitude"], cfg)


def make_provider(mode: Optional[str] = None, today: Optional[date] = None, cfg: Any = default_config,
                  **kw: Any) -> WeatherProvider:
    mode = mode or cfg.WEATHER_MODE
    if mode == "live":
        return LiveProvider(today, cfg, **kw)
    if mode == "replay":
        return ReplayProvider(today, cfg, **kw)
    if mode == "fixture":
        return FixtureProvider(cfg=cfg, **kw)
    raise ValueError(f"WEATHER_MODE must be one of {cfg.WEATHER_MODES}")
