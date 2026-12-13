"""Heat glue and heat_view for the phone (Today and Session detail). Stub provider: no network."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

import pytest

from components.component2 import generate_plan
from components.heat import config as H
from components.heat.levels import heat_level
from components.heat.location import make_location
from components.heat.models import HourlyWeather, WeatherSeries, WeatherUnavailable
from pacu import heat
from pacu.runner import Runner, current_week
from pacu.views import heat_view
from personas.loader import all_personas

PERSONAS = {m["id"]: i for m, i in all_personas()}
KL = make_location("Kuala Lumpur, Malaysia", 3.1, 101.7)


def hours_for(d: date, wbgt: float = 24.0) -> list[HourlyWeather]:
    return [HourlyWeather(datetime.combine(d, time(h)), 30.0, 70.0, 24.0, 1.0, 500.0, 1010.0,
                          wbgt_c=wbgt + (h - 12) * 0.2) for h in range(24)]


class StubProvider:
    """Fixed weather for every requested day; the WBGT already set, so add_wbgt keeps it."""

    def series(self, loc, start, end):
        hrs = []
        d = start
        while d <= end:
            hrs += hours_for(d)
            d += timedelta(days=1)
        return WeatherSeries(KL, hrs, "fixture")


class DownProvider:
    def series(self, loc, start, end):
        raise WeatherUnavailable("down")


def make_runner(home: bool = True):
    r = Runner("Heat Test")
    r.set_plan(generate_plan(PERSONAS["P03"]))
    if home:
        r.home_city, r.home_lat, r.home_lon = KL.city, KL.lat, KL.lon
        r.usual_run_time = "06:30"
    return r, r.update()


def test_hourly_wbgt_covers_allowed_hours():
    r, _ = make_runner()
    rows = heat.hourly_wbgt(r, StubProvider(), date(2026, 12, 8))
    assert len(rows) == H.ALLOWED_RUN_HOURS[1] - H.ALLOWED_RUN_HOURS[0] + 1
    assert rows[0]["hour"] == f"{H.ALLOWED_RUN_HOURS[0]:02d}:00"
    assert all(x["level"] == heat_level(x["wbgt"]) for x in rows)


def test_hourly_wbgt_empty_when_heat_off():
    r, _ = make_runner(home=False)
    assert heat.hourly_wbgt(r, StubProvider(), date(2026, 12, 8)) == []


def test_heat_view_off():
    r, res = make_runner(home=False)
    v = heat_view(r, res, StubProvider())
    assert v["on"] is False and v["sessions"] == [] and len(v["levels"]) == 5
    assert v["attribution"] == H.ATTRIBUTION
    assert v["levels"][0]["lower"] is None and v["levels"][-1]["upper"] is None


def test_heat_view_session_fields():
    r, res = make_runner()
    v = heat_view(r, res, StubProvider())
    assert v["on"] is True and v["city"] == KL.city and v["usual_run_time"] == "06:30"
    assert v["sessions"], "expected at least one run in the current week"
    s = v["sessions"][0]
    assert s["treadmill"] is False and s["advice"] is not None
    assert s["colour"] == H.LEVEL_COLOURS[s["advice"]["heat_level"]]
    assert s["level_label"] == H.LEVEL_LABELS[s["advice"]["heat_level"]]
    assert s["hours"] and s["date"] == s["advice"]["date"]
    assert all(":" in p for p in s["paces_adjusted"].values())


def test_heat_view_treadmill():
    r, res = make_runner()
    ref = heat_view(r, res, StubProvider())["sessions"][0]["ref"]
    v = heat_view(r, res, StubProvider(), frozenset({ref}))
    s = next(x for x in v["sessions"] if x["ref"] == ref)
    assert s["treadmill"] is True and s["advice"] is None and s["colour"] is None


def test_heat_view_hours_empty_when_unavailable():
    r, res = make_runner()
    v = heat_view(r, res, DownProvider())
    assert v["sessions"] and all(s["hours"] == [] for s in v["sessions"])


def test_clear_home_turns_heat_off():
    r, _ = make_runner()
    r.heat_baseline = {"key": "k", "wbgt": 24.0}
    assert r.heat_on
    heat.clear_home(r)
    assert not r.heat_on and r.home_city is None and r.heat_baseline is None


def test_baseline_not_cached_when_weather_down():
    r, res = make_runner()
    assert heat.ensure_baseline(r, res, DownProvider()) is None
    assert r.heat_baseline is None  # the next call tries again
    assert heat.ensure_baseline(r, res, StubProvider()) is not None
    assert r.heat_baseline["wbgt"] is not None
