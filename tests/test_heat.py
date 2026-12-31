"""Heat Engine (W1-W13) tests, brief Section 12. Never touch the network: fixtures only."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import date, datetime, time, timedelta

import pytest

from components.component2 import generate_plan
from components.component2.models import EASY, HARD, LONG
from components.component3 import config as c3config
from components.component3.logs import session_ref
from components.component3.models import DONE, SKIPPED, SessionLog, WeeklyCheckIn
from components.component3.replay import replay
from components.component3.serialize import logs_from_list, logs_to_list, record_to_dict
from components.component3.simulation import SCENARIOS, simulate
from components.heat import config as H
from components.heat.advice import adjusted_pace, advise, best_start
from components.heat.attach import TIME_ASSUMED, attach_weather, snapshot_for
from components.heat.baseline import baseline_wbgt
from components.heat.levels import heat_level
from components.heat.location import make_location, resolve, round_coord
from components.heat.models import HourlyWeather, Location, WeatherSeries, WeatherUnavailable
from components.heat.provider import FixtureProvider, geocode, map_replay_date
from personas.loader import all_personas

PERSONAS = {m["id"]: i for m, i in all_personas()}
KL = make_location("Kuala Lumpur, Malaysia", 3.1, 101.7)
FIXTURES = FixtureProvider()


def hours_for(d: date, wbgt_by_hour: dict[int, float], default: float = 24.0) -> list[HourlyWeather]:
    """A synthetic day with given WBGT per hour (no weather physics needed)."""
    return [HourlyWeather(datetime.combine(d, time(h)), 30.0, 70.0, 24.0, 1.0, 500.0, 1010.0,
                          wbgt_c=wbgt_by_hour.get(h, default)) for h in range(24)]


def series_for(d: date, wbgt_by_hour: dict[int, float], default: float = 24.0) -> WeatherSeries:
    return WeatherSeries(KL, hours_for(d, wbgt_by_hour, default), "fixture")


@pytest.fixture(scope="module")
def plan():
    return generate_plan(PERSONAS["P03"])


def first(plan, slot):
    for w in plan.weeks:
        for s in w.sessions:
            if s.slot == slot:
                return w, s
    raise AssertionError(slot)


# --- W4 levels (EV1) ----------------------------------------------------------------------

@pytest.mark.parametrize("wbgt,level", [(20.99, 1), (21.0, 2), (24.99, 2), (25.0, 3), (27.99, 3), (28.0, 4),
                                        (30.99, 4), (31.0, 5)])
def test_w4_level_edges(wbgt, level):
    assert heat_level(wbgt) == level


# --- W1 location --------------------------------------------------------------------------

def test_w1_log_location_beats_home_and_rounds():
    assert round_coord(3.1478) == 3.1 and round_coord(101.6869) == 101.7
    assert resolve(KL) == KL
    loc = resolve(KL, 4.4712, 101.3801)
    assert (loc.lat, loc.lon) == (4.5, 101.4)
    assert make_location("x", 3.14159, 101.71234) == Location("x", 3.1, 101.7)


@pytest.mark.parametrize("city,expected", [
    ("George Town", "George Town"), ("George Town, Malaysia", "George Town"),
    ("kl", "Kuala Lumpur"), ("JB", "Johor Bahru"), ("KK", "Kota Kinabalu"),
    ("PJ", "Petaling Jaya"), ("Kuching, MY", "Kuching"),
])
def test_geocode_malaysian_cities(city, expected):
    def lookup(url, params, timeout):
        assert params["countryCode"] == "MY" and params["name"] == expected
        return {"results": [{"name": expected, "country": "Malaysia", "latitude": 5.411, "longitude": 100.335}]}

    assert geocode(city, fetch=lookup) == Location(f"{expected}, Malaysia", 5.4, 100.3)


def test_geocode_explicit_malaysia_never_uses_foreign_namesake():
    def lookup(url, params, timeout):
        assert params["countryCode"] == "MY"
        return {}

    with pytest.raises(WeatherUnavailable):
        geocode("Unknown, Malaysia", fetch=lookup)


def test_geocode_free_text_preserves_global_lookup():
    def lookup(url, params, timeout):
        if "countryCode" in params:
            return {}
        return {"results": [{"name": "Singapore", "country": "Singapore", "latitude": 1.3, "longitude": 103.8}]}

    assert geocode("Singapore", fetch=lookup).lat == 1.3


def test_mixed_week_labels_replay_per_run(plan):
    w, s = first(plan, EASY)
    series = series_for(s.date, {})
    series.source = "replay"
    series.replayed_from[(s.date + timedelta(days=1)).isoformat()] = "2025-01-01"
    adv = advise(s, session_ref(w, s), series, 24.0, KL, time(6, 30))
    assert adv.weather_source == "live" and adv.replayed_from is None
    series.replayed_from[s.date.isoformat()] = "2024-12-31"
    adv = advise(s, session_ref(w, s), series, 24.0, KL, time(6, 30))
    assert adv.weather_source == "replay" and adv.replayed_from == "2024-12-31"


# --- W5 window ---------------------------------------------------------------------------

def test_w5_worked_example():
    from components.heat.window import window
    d = date(2027, 1, 10)
    mean, top = window(hours_for(d, {6: 26.0, 7: 28.4}), datetime.combine(d, time(6, 30)), 60)
    assert mean == pytest.approx(27.2) and top == pytest.approx(28.4) and heat_level(top) == 4


# --- W7 pace -------------------------------------------------------------------------------

def test_w7_worked_example():
    assert adjusted_pace(420.0, 28.0, 25.0, 0.010) == pytest.approx(432.6)  # 7:00 -> 7:12.6/km
    assert adjusted_pace(420.0, 24.0, 25.0, 0.010) == pytest.approx(420.0)  # cooler: no faster target (E-5)


# --- W7/W8/W9/W10 through advise ----------------------------------------------------------------

def test_w7_applied_to_every_pace_at_level_3(plan):
    w, s = first(plan, EASY)
    adv = advise(s, session_ref(w, s), series_for(s.date, {}, default=26.0), 24.0, KL, time(6, 30))
    assert adv.heat_level == 3 and "W7" in adv.rules_fired and not adv.effort_mode
    assert adv.pace_target_adjusted == pytest.approx(adv.pace_target_original * 1.02)
    assert adv.paces_adjusted and all(v > 0 for v in adv.paces_adjusted.values())


def test_w8_effort_mode_at_level_4(plan):
    w, s = first(plan, EASY)
    adv = advise(s, session_ref(w, s), series_for(s.date, {}, default=29.0), 24.0, KL, time(6, 30))
    assert adv.heat_level == 4 and adv.effort_mode and adv.pace_target_adjusted is None
    assert adv.rpe_range == c3config.ZONE_RPE_RANGE[s.main_zone]
    assert any(n.code == "HEAT_USE_EFFORT" for n in adv.notes)


def test_w9_picks_coolest_window_and_hides_small_gains():
    d = date(2027, 1, 10)
    vals = {h: 30.0 for h in range(24)}
    vals.update({5: 25.0, 19: 25.0})  # tie: 05:00 is closer to 06:30 than 19:00
    s = series_for(d, vals)
    start, mean, level = best_start(s, d, 30, time(6, 30))
    assert start == time(5) and mean == pytest.approx(25.0) and level == 3


def test_w9_small_gain_hidden(plan):
    w, s = first(plan, EASY)
    vals = {h: 26.0 for h in range(24)} | {5: 25.5}
    adv = advise(s, session_ref(w, s), series_for(s.date, vals), 24.0, KL, time(6, 30))
    assert adv.best_start is None and "W9" not in adv.rules_fired


def test_w10_order_at_level_4_hard_session_keeps_minutes(plan):
    w, s = first(plan, HARD)
    vals = {h: 29.0 for h in range(24)} | {h: 24.0 for h in range(18, 22)}  # cooler evening, level 2
    adv = advise(s, session_ref(w, s), series_for(s.date, vals), 24.0, KL, time(6, 30))
    assert adv.heat_level == 4 and "W10" in adv.rules_fired
    assert adv.swap_options[0].startswith("Move to 18:00")
    assert adv.swap_options[1] == "Run on a treadmill"
    assert adv.swap_options[2] == f"Easy run of the same {s.minutes:.0f} minutes (Z2, no strides)"
    assert not any(a.code == "HEAT_DANGER" for a in adv.advisories)


def test_w10_level_5_danger(plan):
    w, s = first(plan, EASY)
    adv = advise(s, session_ref(w, s), series_for(s.date, {}, default=32.0), 24.0, KL, time(6, 30))
    assert adv.heat_level == 5 and adv.swap_options == ["Run on a treadmill", "Rest today"]
    assert any(a.code == "HEAT_DANGER" for a in adv.advisories)


def test_w11_treadmill_no_advice_no_snapshot(plan):
    w, s = first(plan, EASY)
    assert advise(s, session_ref(w, s), series_for(s.date, {}), 24.0, KL, time(6, 30), indoor=True) is None
    log = SessionLog(date(2026, 11, 10), None, DONE, minutes=40.0, rpe=3, km=6.0, indoor=True)
    assert snapshot_for(log, KL, FIXTURES, time(6, 30)) == (None, [])


def test_w2_failure_gives_effort_guidance(plan):
    w, s = first(plan, EASY)
    adv = advise(s, session_ref(w, s), None, 24.0, KL, time(6, 30))
    assert adv.effort_mode and adv.advisories[0].code == "WEATHER_UNAVAILABLE"
    assert adv.user_message.startswith("Weather unavailable, so run by effort today")


# --- W12 attach (real fixture WBGT via the library) --------------------------------------------

def test_w12_attach_missing_start_time_and_indoor():
    logs = [SessionLog(date(2026, 11, 10), None, DONE, minutes=45.0, rpe=3, km=6.0),
            SessionLog(date(2026, 11, 10), None, DONE, minutes=45.0, rpe=3, km=6.0, start_time=time(13)),
            SessionLog(date(2026, 11, 11), None, DONE, minutes=45.0, rpe=3, km=6.0, indoor=True),
            SessionLog(date(2026, 11, 12), None, SKIPPED)]
    out = attach_weather(logs, KL, FIXTURES, time(6, 30))
    assert out[0].weather["notes"] == [TIME_ASSUMED] and out[0].weather["start_time"] == "06:30"
    assert out[1].weather["start_time"] == "13:00" and out[1].weather["level"] >= out[0].weather["level"]
    assert out[2].weather is None and out[3].weather is None
    assert [(x.minutes, x.rpe) for x in out] == [(x.minutes, x.rpe) for x in logs]  # never changes compliance


def test_w12_unavailable_outside_fixture():
    log = SessionLog(date(2020, 1, 1), None, DONE, minutes=30.0, rpe=3, km=5.0)
    snap, notes = snapshot_for(log, KL, FIXTURES, time(6, 30))
    assert snap is None and "WEATHER_UNAVAILABLE" in notes


def test_w6_baseline_from_fixture():
    b = baseline_wbgt(FIXTURES, KL, time(6, 30), date(2026, 11, 2))
    assert b is not None and 20.0 < b < 28.0
    assert baseline_wbgt(FIXTURES, KL, time(6, 30), date(2020, 1, 1)) is None


def test_replay_date_mapping():
    today = date(2026, 11, 21)
    assert map_replay_date(date(2027, 1, 10), today) == date(2026, 1, 10)
    assert map_replay_date(date(2026, 12, 7), today) == date(2025, 12, 7)
    assert map_replay_date(date(2028, 2, 29), today) == date(2026, 2, 28)


def test_fixture_provider_raises_outside_data():
    with pytest.raises(WeatherUnavailable):
        FIXTURES.series(KL, date(2020, 1, 1), date(2020, 1, 1))


# --- SessionLog compatibility ------------------------------------------------------------------

def test_old_log_json_loads_and_serializes_unchanged():
    old = [{"date": "2026-12-08", "planned_session_ref": "W1-2026-12-08", "status": "done", "minutes": 40.0,
            "rpe": 3, "km": 6.0}]
    logs = logs_from_list(old)
    assert logs[0].weather is None and logs[0].start_time is None and not logs[0].indoor
    assert logs_to_list(logs) == old
    new = replace(logs[0], start_time=time(6, 30), indoor=False, lat=3.1, lon=101.7, weather={"level": 3})
    back = logs_from_list(logs_to_list([new]))[0]
    assert back == new


# --- W13 and EV6 -------------------------------------------------------------------------------

def _hot_week_logs(plan, level: int, easy_rpe: int = 6):
    w = plan.weeks[0]
    logs = []
    for s in sorted(w.runs, key=lambda s: s.date):
        rpe = easy_rpe if s.slot in (EASY, LONG) else 7
        logs.append(SessionLog(s.date, session_ref(w, s), DONE, minutes=s.minutes, rpe=rpe, km=s.km,
                               weather={"level": level, "wbgt_mean": 26.0}))
    return w, logs


@pytest.mark.parametrize("level,mentions", [(2, False), (3, True)])
def test_w13_heat_message_only_when_hot(plan, level, mentions):
    w, logs = _hot_week_logs(plan, level)
    ci = [WeeklyCheckIn(w.label, (4, 4, 4))]
    as_of = w.end_date + timedelta(days=1)
    off = replay(plan, logs, ci, as_of)
    on = replay(plan, logs, ci, as_of, cfg=c3config.with_overrides(HEAT_ENABLED=True))
    r_off, r_on = off.records[0], on.records[0]
    assert "N1" in r_on.rules_fired
    assert ("It was hot" in r_on.user_message) is mentions
    assert ("It was hot" in r_off.user_message) is False
    strip = lambda r: {k: v for k, v in record_to_dict(r).items() if k not in ("notes", "user_message")}
    assert strip(r_on) == strip(r_off)  # rules_fired, action, loads unchanged (E-10)


def _cyclic_map(dates, fixture_start=date(2026, 8, 21), n=92):
    return {d: fixture_start + timedelta(days=(d - min(dates)).days % n) for d in dates}


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_ev6_heat_on_changes_only_notes_and_messages(scenario):
    """EV6 part 2: SC1-SC8 logs with weather attached, heat on -> AdjustmentRecords identical
    except notes / user_message. (Part 1, heat off -> byte-identical reports, is the report
    regeneration check.)"""
    inputs = PERSONAS["P08"]
    original = generate_plan(inputs)
    run = simulate("P08", inputs, scenario, "adaptive", 0, original=original)
    resumed = [r.week_start for r in run.records if r.plan_version == 2][:1]
    as_of = run.records[-1].week_end + timedelta(days=1)
    dmap = _cyclic_map(sorted({l.date for l in run.logs}))
    hot = attach_weather(run.logs, KL, FIXTURES.with_date_map(dmap), time(6, 30))
    assert sum(1 for l in hot if l.weather and "level" in l.weather) > 0
    base = replay(original, run.logs, run.checkins, as_of, resumed)
    on = replay(original, hot, run.checkins, as_of, resumed, cfg=c3config.with_overrides(HEAT_ENABLED=True))
    strip = lambda r: {k: v for k, v in record_to_dict(r).items() if k not in ("notes", "user_message")}
    assert [strip(r) for r in on.records] == [strip(r) for r in base.records]
    assert [record_to_dict(r) for r in base.records] == [record_to_dict(r) for r in run.records]


def test_advice_is_deterministic(plan):
    w, s = first(plan, EASY)
    ser = FIXTURES.series(KL, date(2026, 11, 10), date(2026, 11, 10))
    from components.heat.wbgt import add_wbgt
    add_wbgt(ser)
    d = date(2026, 11, 10)
    s2 = replace(s, date=d)
    a = advise(s2, "ref", ser, 24.0, KL, time(6, 30)).to_dict()
    b = advise(s2, "ref", ser, 24.0, KL, time(6, 30)).to_dict()
    assert json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


# --- audit 2026-11-27 additions (SPEC-02, SPEC-06, SPEC-10) --------------------------------------

def test_e1_saved_state_has_only_rounded_coordinates(tmp_path):
    """Heat brief 12, W1 / E-1: no raw coordinates in saved runner state or saved logs."""
    from pacu.runner import Runner

    r = Runner(name="Raw Coords", home_city="Kuala Lumpur, Malaysia", home_lat=3.14159, home_lon=101.71234)
    log = SessionLog(date(2026, 11, 10), None, DONE, minutes=40.0, rpe=3, km=6.0, lat=4.47123, lon=101.38019)
    r.logs = logs_to_list([log])
    path = r.save(tmp_path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert (saved["home_lat"], saved["home_lon"]) == (3.1, 101.7)
    assert (saved["logs"][0]["lat"], saved["logs"][0]["lon"]) == (4.5, 101.4)
    back = Runner.load(path)
    assert (back.home_lat, back.home_lon) == (3.1, 101.7)


def test_w13_hot_hard_session_gets_note(plan):
    """W13, M5 path: a hard session above its RPE range in the heat adds HARD_RPE_HIGH_IN_HEAT
    (heat on only), and nothing else in the record changes (E-10)."""
    logs, cis, current = [], [], plan
    for k in range(len(plan.weeks)):
        w = current.weeks[k]  # log each week as Component 3 currently prescribes it
        hard_week = bool(w.hard_sessions)
        for s in sorted(w.runs, key=lambda s: s.date):
            hot_hard = hard_week and s.slot == HARD
            rpe = (min(c3config.RPE_MAX, c3config.ZONE_RPE_RANGE[s.main_zone][1] + 1) if hot_hard
                   else int(c3config.ZONE_LOAD_RPE[s.main_zone]))
            logs.append(SessionLog(s.date, session_ref(w, s), DONE, minutes=s.minutes, rpe=rpe, km=s.km,
                                   weather={"level": 4, "wbgt_mean": 29.0} if hot_hard else None))
        cis.append(WeeklyCheckIn(w.label, (4, 4, 4)))
        as_of = w.end_date + timedelta(days=1)
        if hard_week:
            break
        current = replay(plan, logs, cis, as_of).plan
    off = replay(plan, logs, cis, as_of).records[-1]
    on = replay(plan, logs, cis, as_of, cfg=c3config.with_overrides(HEAT_ENABLED=True)).records[-1]
    assert not off.hard_rpe_on_target  # M5 failed
    assert any(n.code == "HARD_RPE_HIGH_IN_HEAT" for n in on.notes)
    assert not any(n.code == "HARD_RPE_HIGH_IN_HEAT" for n in off.notes)
    strip = lambda r: {k: v for k, v in record_to_dict(r).items() if k not in ("notes", "user_message")}
    assert strip(on) == strip(off)


def test_w8_effort_mode_keeps_hr_range_when_max_hr_known():
    """W8: effort mode still shows the session's heart-rate range when max HR is known."""
    p = generate_plan(replace(PERSONAS["P03"], max_hr=190))
    w, s = first(p, EASY)
    assert s.hr_range is not None
    adv = advise(s, session_ref(w, s), series_for(s.date, {}, default=29.0), 24.0, KL, time(6, 30))
    assert adv.effort_mode and adv.hr_range == s.hr_range


@pytest.mark.parametrize("scenario", ("SC1", "SC4", "SC7"))
def test_ev6_part1_c3_output_unchanged_with_heat_off(scenario):
    """EV6 part 1: with HEAT_ENABLED off (the default), Component 3 still reproduces the
    committed simulation traces exactly. Re-run scripts/simulate.py after changing Component 3."""
    from pathlib import Path

    trace = Path(__file__).resolve().parents[1] / "reports" / "c3_traces" / f"P08_{scenario}_adaptive.json"
    committed = json.loads(trace.read_text(encoding="utf-8"))["records"]
    assert c3config.HEAT_ENABLED is False
    run = simulate("P08", PERSONAS["P08"], scenario, "adaptive", 0)
    assert json.loads(json.dumps([record_to_dict(r) for r in run.records])) == committed
