"""FastAPI server over pacu (Mobile phase 1, task 3): routes parse, call pacu, save and return."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from components.component2 import generate_plan
from pacu import heat
from pacu.runner import Runner
from personas.loader import all_personas
from api.main import create_app

PERSONAS = {m["id"]: i for m, i in all_personas()}

PROFILE_IN = {"age": 35, "bmi": 22.5, "gender": "Male", "weekly_km": 40.0, "runs_per_week": 4,
              "long_run_km": 18.0, "resting_hr": 60, "experience_months": 36, "course": "Flat",
              "injury_history": "No injury", "pb_distance": "M", "pb_h": 4, "pb_m": 10, "pb_s": 0}
PLAN_IN = {"target_distance": "M", "easy_pace": "6:30", "start_date": "2027-01-04", "race_date": "2027-04-25",
           "current_weekly_km": 40.0, "long_run_weekday": None, "max_hr": None, "injured": False,
           "recovery_answers": [4, 4, 4], "replace_existing": False}
CHECK_IN = {"recovery_answers": [4, 4, 4], "pain": False}


def make_runner(pid: str = "P03") -> Runner:
    r = Runner("Test Runner")  # plan, no profile (as the pacu tests build it)
    r.set_plan(generate_plan(PERSONAS[pid]))
    return r


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(data_dir=tmp_path))


def planned_client_runner(client, name="Aina"):
    """A runner built only through the API: prediction, then plan."""
    assert client.post("/runners", json={"name": name}).status_code == 200
    slug = name.lower()
    assert client.post(f"/runners/{slug}/prediction", json=PROFILE_IN).status_code == 200
    s = client.get(f"/runners/{slug}/setup").json()
    body = {**PLAN_IN, "easy_pace": s["easy_pace_hint"]}
    assert client.post(f"/runners/{slug}/plan", json=body).json()["built"] is True
    return slug


def week_body(client, slug, preset="as_planned", **over):
    wk = client.get(f"/runners/{slug}/week").json()
    return {"entries": wk["presets"][preset], **CHECK_IN, **over}


# --- basics ---------------------------------------------------------------------------------

def test_health_and_meta(client):
    assert client.get("/health").json() == {"ok": True, "name": "PACU"}
    m = client.get("/meta").json()
    assert m["genders"] and [d["code"] for d in m["distances"]] == ["5K", "10K", "HM", "M"]
    assert m["input_limits"]["weight_kg"] == [25.0, 250.0]
    assert m["input_limits"]["height_cm"] == [100.0, 250.0]


def test_cors_only_for_the_local_web_build(client):
    """The Expo web build on this PC (8081/8082) may call the API; any other origin gets no CORS header."""
    pre = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "Content-Type"}
    ok = client.options("/runners", headers={"Origin": "http://localhost:8082", **pre})
    assert ok.status_code == 200 and ok.headers["access-control-allow-origin"] == "http://localhost:8082"
    assert client.get("/health", headers={"Origin": "http://127.0.0.1:8081"}).headers["access-control-allow-origin"] == "http://127.0.0.1:8081"
    other = client.get("/health", headers={"Origin": "http://example.com"})
    assert other.status_code == 200 and "access-control-allow-origin" not in other.headers


def test_predict_then_plan_flow(client):
    assert client.post("/runners", json={"name": "Aina"}).status_code == 200
    p = client.post("/runners/aina/prediction", json=PROFILE_IN).json()
    assert p["available"] and len(p["times"]) == 4
    assert p["target_distance"] is None
    assert client.get("/runners/aina/prediction").json()["marathon_min"] == p["marathon_min"]
    s = client.get("/runners/aina/setup").json()
    body = {**PLAN_IN, "easy_pace": s["easy_pace_hint"], "start_date": "2027-01-04", "race_date": "2027-04-25"}
    built = client.post("/runners/aina/plan", json=body).json()
    assert built["built"] is True and built["status"] == "OK" and built["weeks"] > 0
    assert set(built) == {"built", "status", "weeks", "capacity", "c_rule", "warnings", "advisories", "suggestions"}
    assert client.get("/runners/aina/week").json()["status"] == "active"
    plan = client.get("/runners/aina/plan").json()
    assert client.get("/runners/aina/prediction").json()["target_distance"] == PLAN_IN["target_distance"]
    assert plan["facts"]["weeks"] == built["weeks"] and plan["facts"]["plan_version"] == 1
    assert client.get("/runners/aina").json()["has_plan"] is True
    assert [x["slug"] for x in client.get("/runners").json()] == ["aina"]


def test_bib_follows_a_non_marathon_plan(client):
    name = "/runners/aina"
    assert client.post("/runners", json={"name": "Aina"}).status_code == 200
    original = client.post(f"{name}/prediction", json=PROFILE_IN).json()
    plan = client.post(f"{name}/plan", json={**PLAN_IN, "target_distance": "HM"})
    assert plan.json()["built"]
    result = client.get(f"{name}/prediction").json()
    assert result["target_distance"] == "HM"
    assert result["times"] == original["times"]


def test_list_and_create_runner(client):
    assert client.get("/runners").json() == []
    r = client.post("/runners", json={"name": "  Aina Binti  "})
    assert r.status_code == 200 and r.json()["name"] == "Aina Binti" and r.json()["slug"] == "aina-binti"
    assert client.get("/runners").json() == [{"name": "Aina Binti", "slug": "aina-binti"}]
    assert client.post("/runners", json={"name": "   "}).status_code == 400
    assert client.post("/runners", json={}).status_code == 400


def test_name_collision(client):
    client.post("/runners", json={"name": "Aina"})
    assert client.post("/runners", json={"name": "aina "}).status_code == 409


def test_unknown_and_malformed_runner_is_404(client):
    assert client.get("/runners/nobody").status_code == 404
    for path in ("prediction", "setup", "plan", "week", "adjustments"):
        assert client.get(f"/runners/nobody/{path}").status_code == 404
    assert client.post("/runners/nobody/week", json={"entries": [], **CHECK_IN}).status_code == 404
    assert client.post("/runners/nobody/resume").status_code == 404
    assert client.get("/runners/Not-Normal").status_code == 404  # only a normalised slug is a runner


# --- the weekly loop ---------------------------------------------------------------------------

def test_loop_matches_pacu_directly(client, tmp_path):
    """Same loop as test_pacu.test_weekly_loop_runs_to_race_day_and_matches_replay, over HTTP."""
    make_runner().save(tmp_path)
    n = 0
    while (wk := client.get("/runners/test-runner/week").json())["status"] == "active":
        entries = wk["presets"]["skip_one" if 3 <= n < 6 else "as_planned"]
        resp = client.post("/runners/test-runner/week", json={"entries": entries, "recovery_answers": [4, 4, 4],
                                                              "pain": False})
        assert resp.status_code == 200
        sub = resp.json()["submitted"]
        assert len(sub) == 1 and sub[0]["week_label"] == wk["week"]["label"]
        n += 1
    assert wk["status"] == "finished"
    fired = [x["rules_fired"] for x in reversed(client.get("/runners/test-runner/adjustments").json()["records"])]
    assert len(fired) == n
    assert sum("K1" in f for f in fired) == 3 and any("U1" in f for f in fired)
    direct = Runner.load(tmp_path / "test-runner.json").update()
    assert fired == [x.rules_fired for x in direct.records]
    assert client.post("/runners/test-runner/week", json={"entries": [], **CHECK_IN}).status_code == 409


def test_pain_path_pause_and_resume(client, tmp_path):
    make_runner().save(tmp_path)
    for pain in (False, False, True, True):
        body = week_body(client, "test-runner", recovery_answers=[3, 3, 3], pain=pain)
        resp = client.post("/runners/test-runner/week", json=body)
        assert resp.status_code == 200
    wk = client.get("/runners/test-runner/week").json()
    assert wk["status"] == "paused" and wk["message"]
    assert resp.json()["week"]["status"] == "paused"
    assert resp.json()["submitted"][0]["action"] == "PAUSE"
    # a paused plan takes a rest week without entries, and refuses entries
    assert client.post("/runners/test-runner/week", json={"entries": wk["presets"].get("as_planned", [
        {"ref": "W1-2027-01-01", "done": False}]), **CHECK_IN}).status_code == 400
    res = client.post("/runners/test-runner/resume")
    assert res.status_code == 200 and res.json()["status"] == "active"
    assert client.get("/runners/test-runner/plan").json()["facts"]["plan_version"] == 2
    assert client.get("/runners/test-runner/adjustments").json()["replaced_versions"][0]["version"] == 1
    assert client.post("/runners/test-runner/resume").status_code == 409  # no longer paused


def test_submit_week_after_resume(client, tmp_path):
    """Version 2 restarts its labels at 1 (refs at W1), so a week submitted after resume must still work, and only once."""
    make_runner().save(tmp_path)
    for pain in (False, False, True, True):
        client.post("/runners/test-runner/week", json=week_body(client, "test-runner", pain=pain))
    assert client.post("/runners/test-runner/resume").status_code == 200
    wk = client.get("/runners/test-runner/week").json()
    assert wk["status"] == "active" and wk["week"]["label"] == "1"
    body = {"entries": wk["presets"]["as_planned"], **CHECK_IN}
    first = client.post("/runners/test-runner/week", json=body)
    assert first.status_code == 200
    sub = first.json()["submitted"]
    assert len(sub) == 1 and sub[0]["week_label"] == "1" and sub[0]["plan_version"] == 2
    before = (tmp_path / "test-runner.json").read_bytes()
    second = client.post("/runners/test-runner/week", json=body)
    assert second.status_code == 400 and "Unknown session ref" in second.json()["detail"]
    assert (tmp_path / "test-runner.json").read_bytes() == before


def test_rest_week_while_paused(client, tmp_path):
    make_runner().save(tmp_path)
    for pain in (False, False, True, True):
        client.post("/runners/test-runner/week", json=week_body(client, "test-runner", pain=pain))
    assert client.get("/runners/test-runner/week").json()["status"] == "paused"
    resp = client.post("/runners/test-runner/week", json={"entries": [], "recovery_answers": [3, 3, 3], "pain": True})
    assert resp.status_code == 200 and resp.json()["week"]["status"] == "paused"


def test_resume_when_not_paused_is_409(client, tmp_path):
    make_runner().save(tmp_path)
    before = (tmp_path / "test-runner.json").read_bytes()
    assert client.post("/runners/test-runner/resume").status_code == 409
    assert (tmp_path / "test-runner.json").read_bytes() == before


def test_double_submit_is_refused(client, tmp_path):
    make_runner().save(tmp_path)
    body = {"entries": client.get("/runners/test-runner/week").json()["presets"]["as_planned"],
            "recovery_answers": [4, 4, 4], "pain": False}
    assert client.post("/runners/test-runner/week", json=body).status_code == 200
    before = (tmp_path / "test-runner.json").read_bytes()
    second = client.post("/runners/test-runner/week", json=body)
    assert second.status_code == 400 and "Unknown session ref" in second.json()["detail"]
    assert (tmp_path / "test-runner.json").read_bytes() == before


def test_invalid_log_leaves_file_unchanged(client, tmp_path):
    make_runner().save(tmp_path)
    before = (tmp_path / "test-runner.json").read_bytes()
    body = week_body(client, "test-runner")
    body["entries"][0] = {**body["entries"][0], "done": True, "minutes": 30.0, "rpe": None, "km": 5.0}
    resp = client.post("/runners/test-runner/week", json=body)
    assert resp.status_code == 400 and "RPE" in resp.json()["detail"]
    assert (tmp_path / "test-runner.json").read_bytes() == before
    body["entries"][0]["rpe"] = 11  # out of range: Component 3 refuses it, not the API
    assert client.post("/runners/test-runner/week", json=body).status_code == 400
    assert (tmp_path / "test-runner.json").read_bytes() == before


@pytest.mark.parametrize("mutate", [
    lambda b: b["entries"].pop(),                                   # missing entry
    lambda b: b["entries"].append(dict(b["entries"][0])),           # duplicate ref
    lambda b: b["entries"][0].update(ref="W99-2030-01-01"),         # unknown ref
    lambda b: b["entries"][0].update(done="yes"),                   # not a bool
    lambda b: b.update(recovery_answers=[4, 4]),                    # wrong number of answers
    lambda b: b.update(recovery_answers=[4, 4, 9]),                 # outside RECOVERY_RANGE
    lambda b: b.update(extra_run={"date": "not-a-date", "minutes": 20, "rpe": 3, "km": 3}),
    lambda b: b.update(extra_run={"date": "2020-01-01", "minutes": 20, "rpe": 3, "km": 3}),  # outside the week
])
def test_bad_week_bodies_are_400_and_change_nothing(client, tmp_path, mutate):
    make_runner().save(tmp_path)
    before = (tmp_path / "test-runner.json").read_bytes()
    body = week_body(client, "test-runner")
    mutate(body)
    resp = client.post("/runners/test-runner/week", json=body)
    assert resp.status_code == 400 and isinstance(resp.json()["detail"], str)
    assert (tmp_path / "test-runner.json").read_bytes() == before


def test_extra_run_is_logged(client, tmp_path):
    make_runner().save(tmp_path)
    wk = client.get("/runners/test-runner/week").json()
    body = {"entries": wk["presets"]["as_planned"], **CHECK_IN,
            "extra_run": {"date": wk["week"]["start_date"], "minutes": 25.0, "rpe": 3, "km": 4.0}}
    resp = client.post("/runners/test-runner/week", json=body)
    assert resp.status_code == 200
    saved = Runner.load(tmp_path / "test-runner.json")
    assert any(x["planned_session_ref"] is None and x["minutes"] == 25.0 for x in saved.logs)


def test_heat_attach_called_when_heat_on(client, tmp_path, monkeypatch):
    r = make_runner()
    r.home_city, r.home_lat, r.home_lon, r.usual_run_time = "Kuala Lumpur, Malaysia", 3.1, 101.7, "06:30"
    r.save(tmp_path)
    calls = []
    monkeypatch.setattr(heat, "provider", lambda *a, **k: "PROVIDER")
    monkeypatch.setattr(heat, "attach", lambda runner, logs, prov: calls.append((runner.name, len(logs), prov)) or logs)
    assert client.post("/runners/test-runner/week", json=week_body(client, "test-runner")).status_code == 200
    assert len(calls) == 1 and calls[0][0] == "Test Runner" and calls[0][2] == "PROVIDER"
    plain = make_runner()
    plain.name = "Plain"
    plain.save(tmp_path)
    calls.clear()
    client.post("/runners/plain/week", json=week_body(client, "plain"))
    assert calls == []


# --- runners that lack a step --------------------------------------------------------------

def test_runner_without_profile_or_plan(client, tmp_path):
    make_runner().save(tmp_path)  # plan, no profile
    assert client.get("/runners/test-runner/prediction").json()["available"] is False
    assert client.get("/runners/test-runner/plan").status_code == 200
    assert client.get("/runners/test-runner/week").status_code == 200
    assert client.get("/runners/test-runner/adjustments").status_code == 200
    assert client.get("/runners/test-runner/setup").status_code == 409
    assert client.get("/runners/test-runner").json()["has_prediction"] is False
    client.post("/runners", json={"name": "Empty"})
    assert client.get("/runners/empty/prediction").json()["available"] is False
    for path in ("plan", "week", "adjustments", "setup"):
        assert client.get(f"/runners/empty/{path}").status_code == 409
    assert client.post("/runners/empty/week", json={"entries": [], **CHECK_IN}).status_code == 409
    assert client.post("/runners/empty/resume").status_code == 409
    assert client.post("/runners/empty/plan", json=PLAN_IN).status_code == 409  # no prediction yet
    assert client.get("/runners/nobody").status_code == 404


# --- prediction input ----------------------------------------------------------------------

def test_prediction_without_pb_and_with_shorter_pb(client):
    client.post("/runners", json={"name": "Aina"})
    none = client.post("/runners/aina/prediction", json={**PROFILE_IN, "pb_distance": None})
    assert none.status_code == 200 and none.json()["profile"]["pb_minutes"] is None
    five_k = client.post("/runners/aina/prediction", json={**PROFILE_IN, "pb_distance": "5K", "pb_h": 0,
                                                           "pb_m": 25, "pb_s": 30})
    assert five_k.status_code == 200 and five_k.json()["conversion_note"]
    assert five_k.json()["profile"]["pb_distance"] == "5K"


def test_bad_prediction_input_is_400_and_saves_nothing(client, tmp_path):
    client.post("/runners", json={"name": "Aina"})
    before = (tmp_path / "aina.json").read_bytes()
    bad = [{**PROFILE_IN, "gender": "Robot"}, {**PROFILE_IN, "course": "Moon"},
           {**PROFILE_IN, "pb_m": 75}, {**PROFILE_IN, "pb_distance": "15K"},
           {**PROFILE_IN, "pb_h": 0, "pb_m": 0, "pb_s": 0},             # a PB of 0:00:00
           {**PROFILE_IN, "age": 5}, {**PROFILE_IN, "bmi": 99.0},      # outside INPUT_LIMITS
           {**PROFILE_IN, "age": "old"}, {k: v for k, v in PROFILE_IN.items() if k != "age"}]
    for b in bad:
        resp = client.post("/runners/aina/prediction", json=b)
        assert resp.status_code == 400, b
        assert isinstance(resp.json()["detail"], str)
    assert (tmp_path / "aina.json").read_bytes() == before


def test_prediction_from_weight_and_height(client, tmp_path):
    client.post("/runners", json={"name": "Aina"})
    base = {k: v for k, v in PROFILE_IN.items() if k != "bmi"}
    resp = client.post("/runners/aina/prediction", json={**base, "weight_kg": 70.0, "height_cm": 175.0})
    assert resp.status_code == 200
    body = resp.json()
    assert body["available"] is True
    assert body["profile"]["bmi"] == 22.9
    assert body["profile"]["weight_kg"] == 70.0
    assert body["profile"]["height_cm"] == 175.0
    saved = Runner.load(tmp_path / "aina.json")
    assert saved.profile["bmi"] == 22.9 and saved.profile["weight_kg"] == 70.0 and saved.profile["height_cm"] == 175.0
    got = client.get("/runners/aina/prediction").json()
    assert got["profile"]["bmi"] == 22.9 and got["profile"]["weight_kg"] == 70.0
    # weight + height takes precedence over a simultaneous bmi value
    override = client.post("/runners/aina/prediction", json={**PROFILE_IN, "weight_kg": 60.0, "height_cm": 160.0})
    assert override.status_code == 200 and override.json()["profile"]["bmi"] == 23.4


def test_bad_weight_height_prediction_is_400_and_saves_nothing(client, tmp_path):
    client.post("/runners", json={"name": "Aina"})
    before = (tmp_path / "aina.json").read_bytes()
    base = {k: v for k, v in PROFILE_IN.items() if k != "bmi"}
    bad = [
        base,                                            # neither bmi nor weight/height
        {**base, "weight_kg": 70.0},                     # height missing
        {**base, "height_cm": 175.0},                    # weight missing
        {**base, "weight_kg": 70.0, "height_cm": 1.75},  # metres instead of cm (< 100)
        {**base, "weight_kg": 25.0, "height_cm": 250.0}, # calculated BMI 4.0 < 12.0
        {**base, "weight_kg": 250.0, "height_cm": 100.0},# calculated BMI 250.0 > 45.0
    ]
    for b in bad:
        resp = client.post("/runners/aina/prediction", json=b)
        assert resp.status_code == 400, b
        assert isinstance(resp.json()["detail"], str)
    assert (tmp_path / "aina.json").read_bytes() == before


# --- plan build -------------------------------------------------------------------------------

def test_bad_pace_is_400(client):
    client.post("/runners", json={"name": "Aina"})
    client.post("/runners/aina/prediction", json=PROFILE_IN)
    for pace in ("abc", "", "0:00"):
        assert client.post("/runners/aina/plan", json={**PLAN_IN, "easy_pace": pace}).status_code == 400
    assert client.get("/runners/aina/plan").status_code == 409


@pytest.mark.parametrize("over", [
    {"target_distance": "15K"}, {"long_run_weekday": 9}, {"race_date": "2027-01-01"},
    {"current_weekly_km": -1.0}, {"recovery_answers": [0, 4, 4]}, {"start_date": "soon"},
])
def test_bad_plan_input_is_400_and_saves_nothing(client, tmp_path, over):
    client.post("/runners", json={"name": "Aina"})
    client.post("/runners/aina/prediction", json=PROFILE_IN)
    before = (tmp_path / "aina.json").read_bytes()
    assert client.post("/runners/aina/plan", json={**PLAN_IN, **over}).status_code == 400
    assert (tmp_path / "aina.json").read_bytes() == before


def test_plan_refusal_saves_nothing(client, tmp_path):
    client.post("/runners", json={"name": "Aina"})
    client.post("/runners/aina/prediction", json={**PROFILE_IN, "pb_distance": None})  # first-timer: entry minimum
    before = (tmp_path / "aina.json").read_bytes()
    resp = client.post("/runners/aina/plan", json={**PLAN_IN, "current_weekly_km": 10.0})
    assert resp.status_code == 200
    body = resp.json()
    assert body["built"] is False and body["status"] == "BELOW_ENTRY_MINIMUM" and body["suggestions"]
    assert client.get("/runners/aina/plan").status_code == 409
    assert (tmp_path / "aina.json").read_bytes() == before


def test_replan_over_logs_needs_confirmation(client, tmp_path):
    slug = planned_client_runner(client)
    first = client.get(f"/runners/{slug}/week").json()["week"]
    assert client.post(f"/runners/{slug}/week", json=week_body(client, slug)).status_code == 200
    assert client.get(f"/runners/{slug}/setup").json()["replace_warning"]
    before = (tmp_path / f"{slug}.json").read_bytes()
    body = {**PLAN_IN, "easy_pace": "6:30"}
    resp = client.post(f"/runners/{slug}/plan", json=body)
    assert resp.status_code == 409
    assert (tmp_path / f"{slug}.json").read_bytes() == before
    assert len(client.get(f"/runners/{slug}/adjustments").json()["records"]) == 1  # logs kept
    ok = client.post(f"/runners/{slug}/plan", json={**body, "replace_existing": True})
    assert ok.status_code == 200 and ok.json()["built"] is True
    assert client.get(f"/runners/{slug}/week").json()["week"]["label"] == first["label"]  # week 1 again
    assert client.get(f"/runners/{slug}/adjustments").json()["records"] == []


# --- fix round 1: input hardening ---------------------------------------------------------------

def _raw_post(client, path, body: str):
    return client.post(path, content=body, headers={"Content-Type": "application/json"})


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_numbers_in_a_week_are_400_and_change_nothing(client, tmp_path, literal):
    make_runner().save(tmp_path)
    before = (tmp_path / "test-runner.json").read_bytes()
    wk = client.get("/runners/test-runner/week").json()
    entries = wk["presets"]["as_planned"]
    import json
    base = {"entries": entries, **CHECK_IN}
    for field in ("km", "minutes"):
        body = json.dumps({**base, "entries": [{**entries[0], field: "@@"}, *entries[1:]]}).replace('"@@"', literal)
        assert _raw_post(client, "/runners/test-runner/week", body).status_code == 400, field
    for field in ("km", "minutes"):
        extra = {"date": wk["week"]["start_date"], "minutes": 20.0, "rpe": 3, "km": 3.0, field: "@@"}
        body = json.dumps({**base, "extra_run": extra}).replace('"@@"', literal)
        assert _raw_post(client, "/runners/test-runner/week", body).status_code == 400, field
    assert (tmp_path / "test-runner.json").read_bytes() == before
    assert b"NaN" not in before and b"Infinity" not in before


@pytest.mark.parametrize("literal", ["NaN", "Infinity"])
def test_non_finite_numbers_in_prediction_and_plan_are_400(client, tmp_path, literal):
    import json
    client.post("/runners", json={"name": "Aina"})
    client.post("/runners/aina/prediction", json=PROFILE_IN)
    before = (tmp_path / "aina.json").read_bytes()
    for field in ("bmi", "weight_kg", "height_cm", "weekly_km", "long_run_km"):
        body = json.dumps({**PROFILE_IN, field: "@@"}).replace('"@@"', literal)
        assert _raw_post(client, "/runners/aina/prediction", body).status_code == 400, field
    body = json.dumps({**PLAN_IN, "current_weekly_km": "@@"}).replace('"@@"', literal)
    assert _raw_post(client, "/runners/aina/plan", body).status_code == 400
    assert (tmp_path / "aina.json").read_bytes() == before


@pytest.mark.parametrize("pace", ["inf", "-inf", "nan", "1e999", "5:inf", "1e308:99"])
def test_non_finite_easy_pace_is_400_not_500(client, tmp_path, pace):
    client.post("/runners", json={"name": "Aina"})
    client.post("/runners/aina/prediction", json=PROFILE_IN)
    before = (tmp_path / "aina.json").read_bytes()
    resp = client.post("/runners/aina/plan", json={**PLAN_IN, "easy_pace": pace})
    assert resp.status_code == 400 and isinstance(resp.json()["detail"], str)
    assert (tmp_path / "aina.json").read_bytes() == before


def test_overflow_in_the_engine_is_400(client, tmp_path, monkeypatch):
    import api.main as main
    client.post("/runners", json={"name": "Aina"})
    client.post("/runners/aina/prediction", json=PROFILE_IN)

    def boom(_):
        raise OverflowError("too large")
    monkeypatch.setattr(main, "generate_plan", boom)
    assert client.post("/runners/aina/plan", json=PLAN_IN).status_code == 400


# --- fix round 1: corrupt runner files ----------------------------------------------------------

def test_corrupt_file_does_not_break_the_runner_list(client, tmp_path):
    client.post("/runners", json={"name": "Aina"})
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "odd.json").write_text("[1, 2]", encoding="utf-8")  # valid JSON, not a runner
    resp = client.get("/runners")
    assert resp.status_code == 200 and resp.json() == [{"name": "Aina", "slug": "aina"}]


def test_corrupt_runner_file_gives_an_explicit_error(client, tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "odd.json").write_text("[1, 2]", encoding="utf-8")
    for slug in ("bad", "odd"):
        for method, path in (("get", f"/runners/{slug}"), ("get", f"/runners/{slug}/week"),
                             ("post", f"/runners/{slug}/resume")):
            resp = getattr(client, method)(path)
            assert resp.status_code == 500, path
            assert f"{slug}.json" in resp.json()["detail"] and "unreadable" in resp.json()["detail"]
    assert (tmp_path / "bad.json").read_text(encoding="utf-8") == "{not json"  # never rewritten
    assert client.post("/runners", json={"name": "Bad"}).status_code == 409  # does not overwrite it


def test_a_bug_is_not_reported_as_bad_input(client, tmp_path, monkeypatch):
    import api.main as main
    make_runner().save(tmp_path)

    def bug(*a, **k):
        raise ValueError("internal")
    monkeypatch.setattr(main, "week_view", bug)
    # outside the engine calls a ValueError is a server fault: the test client re-raises it as a 500
    quiet = TestClient(main.create_app(data_dir=tmp_path), raise_server_exceptions=False)
    assert quiet.get("/runners/test-runner/week").status_code == 500


# --- daily use: today, day, next-day, heat, adjustments ------------------------------------

from datetime import date as _date, datetime as _dt, time as _time, timedelta as _td  # noqa: E402

from components.component3.logs import session_ref  # noqa: E402
from components.heat.location import make_location as _make_location  # noqa: E402
from components.heat.models import HourlyWeather, Location, WeatherSeries, WeatherUnavailable  # noqa: E402
from pacu.runner import current_week  # noqa: E402

_KL = _make_location("Kuala Lumpur, Malaysia", 3.1, 101.7)


class _StubProvider:
    def series(self, loc, start, end):
        hrs, d = [], start
        while d <= end:
            hrs += [HourlyWeather(_dt.combine(d, _time(h)), 30.0, 70.0, 24.0, 1.0, 500.0, 1010.0,
                                  wbgt_c=24.0 + (h - 12) * 0.2) for h in range(24)]
            d += _td(days=1)
        return WeatherSeries(_KL, hrs, "fixture")


def _stub_heat(monkeypatch):
    monkeypatch.setattr(heat, "provider", lambda *a, **k: _StubProvider())
    monkeypatch.setattr("pacu.heat.geocode", lambda city: Location("Kuala Lumpur, Malaysia", 3.1, 101.7))


def _first(r):
    res = r.update()
    week = current_week(res)
    s = sorted(week.runs, key=lambda x: x.date)[0]
    return res, week, s, session_ref(week, s)


def _at_first_run(tmp_path):
    """Runner file saved with the clock on the first planned run; returns (ref, date)."""
    r = make_runner()
    res, week, s, ref = _first(r)
    while r.today_date < s.date:
        res = r.next_day(res)
    r.save(tmp_path)
    return ref, s.date


def _day(ref, d, **over):
    return {"ref": ref, "date": None, "done": True, "minutes": 30.0, "km": 5.0, "rpe": 4, **over}


def test_today_route(client, tmp_path):
    make_runner().save(tmp_path)
    j = client.get("/runners/test-runner/today").json()
    assert j["status"] == "active" and "today_sessions" in j and "days" in j


def test_day_route_saves_and_replaces(client, tmp_path):
    ref, d = _at_first_run(tmp_path)
    r1 = client.post("/runners/test-runner/day", json=_day(ref, d, minutes=30.0))
    assert r1.status_code == 200 and "today_sessions" in r1.json()
    assert client.post("/runners/test-runner/day", json=_day(ref, d, minutes=40.0)).status_code == 200
    mine = [l for l in Runner.load(tmp_path / "test-runner.json").logs if l["planned_session_ref"] == ref]
    assert len(mine) == 1 and mine[0]["minutes"] == 40.0
    sk = client.post("/runners/test-runner/day", json={"ref": ref, "done": False})
    assert sk.status_code == 200


def test_day_route_future_date_400_file_unchanged(client, tmp_path):
    make_runner().save(tmp_path)  # clock at week start; extra run dated later is in the future
    p = tmp_path / "test-runner.json"
    before = p.read_bytes()
    r = Runner.load(p)
    future = (r.today_date + _td(days=2)).isoformat()
    resp = client.post("/runners/test-runner/day", json={"ref": None, "date": future, "done": True,
                                                          "minutes": 30.0, "km": 5.0, "rpe": 4})
    assert resp.status_code == 400
    bad_ref = client.post("/runners/test-runner/day", json={"ref": "W9-2030-01-01", "done": False})
    assert bad_ref.status_code == 400 and "W9-2030-01-01" in bad_ref.json()["detail"]
    assert p.read_bytes() == before


def test_next_day_409_at_week_end_file_unchanged(client, tmp_path):
    r = make_runner()
    res = r.update()
    week = current_week(res)
    while r.today_date < week.end_date:
        res = r.next_day(res)
    r.save(tmp_path)
    p = tmp_path / "test-runner.json"
    before = p.read_bytes()
    resp = client.post("/runners/test-runner/next-day")
    assert resp.status_code == 409 and "check-in" in resp.json()["detail"]
    assert p.read_bytes() == before
    make_runner().save(tmp_path)
    assert client.post("/runners/test-runner/next-day").status_code == 200


def test_heat_put_then_get(client, tmp_path, monkeypatch):
    _stub_heat(monkeypatch)
    make_runner().save(tmp_path)
    put = client.put("/runners/test-runner/heat", json={"city": "Kuala Lumpur", "usual_run_time": "07:00"})
    assert put.status_code == 200
    saved = Runner.load(tmp_path / "test-runner.json")
    assert saved.heat_on and saved.usual_run_time == "07:00"
    assert put.json()["usual_run_time"] == "07:00"  # the phone prefills the heat form from it
    j = client.get("/runners/test-runner/heat").json()
    assert j["on"] is True and j["city"] == "Kuala Lumpur, Malaysia" and "levels" in j
    assert Runner.load(tmp_path / "test-runner.json").heat_baseline is not None  # saved after the GET


def test_heat_put_null_turns_off(client, tmp_path, monkeypatch):
    _stub_heat(monkeypatch)
    make_runner().save(tmp_path)
    client.put("/runners/test-runner/heat", json={"city": "Kuala Lumpur"})
    assert client.put("/runners/test-runner/heat", json={"city": None}).status_code == 200
    assert not Runner.load(tmp_path / "test-runner.json").heat_on
    client.put("/runners/test-runner/heat", json={"city": "Kuala Lumpur"})
    assert client.put("/runners/test-runner/heat", json={"city": "  "}).status_code == 200
    assert not Runner.load(tmp_path / "test-runner.json").heat_on
    assert client.put("/runners/test-runner/heat", json={"city": None, "usual_run_time": "7am"}).status_code == 400


def test_heat_put_unknown_city_503_file_unchanged(client, tmp_path, monkeypatch):
    def down(city):
        raise WeatherUnavailable("no such city")
    monkeypatch.setattr("pacu.heat.geocode", down)
    make_runner().save(tmp_path)
    p = tmp_path / "test-runner.json"
    before = p.read_bytes()
    assert client.put("/runners/test-runner/heat", json={"city": "Nowhere"}).status_code == 503
    assert p.read_bytes() == before


def test_heat_get_off_is_200(client, tmp_path):
    make_runner().save(tmp_path)
    j = client.get("/runners/test-runner/heat").json()
    assert j["on"] is False and j["sessions"] == []


def test_adjustments_has_days(client, tmp_path):
    ref, d = _at_first_run(tmp_path)
    assert client.get("/runners/test-runner/adjustments").json()["days"] == []
    assert client.post("/runners/test-runner/day", json=_day(ref, d, minutes=33.0)).status_code == 200
    assert client.get("/runners/test-runner/adjustments").json()["days"] == []  # rows only for closed weeks
    assert client.post("/runners/test-runner/close-week", json=CHECK_IN).status_code == 200
    j = client.get("/runners/test-runner/adjustments").json()
    row = next(x for x in j["days"][0]["rows"] if x["ref"] == ref)
    assert row["status"] == "done" and row["minutes"] == 33.0


def test_day_entry_rejects_unplanned_ref():
    from pacu.entries import log_from_day_entry
    _, week, s, ref = _first(make_runner())
    with pytest.raises(ValueError, match="W9-2030-01-01"):
        log_from_day_entry(week, {"ref": "W9-2030-01-01", "done": False})
    with pytest.raises(ValueError, match="start_time"):
        log_from_day_entry(week, {"ref": ref, "done": True, "minutes": 30, "start_time": "6am"})
    assert log_from_day_entry(week, {"ref": ref, "done": True, "minutes": 30, "rpe": 4, "start_time": "06:30"}).start_time


def test_cors_allows_put(client):
    r = client.options("/runners/x/heat", headers={"Origin": "http://localhost:8082",
                                                   "Access-Control-Request-Method": "PUT"})
    assert "PUT" in r.headers["access-control-allow-methods"]


@pytest.mark.parametrize("bad", ["6:30", "06:30:15", "7am", "25:00"])
def test_heat_put_loose_time_is_400_file_unchanged(client, tmp_path, monkeypatch, bad):
    _stub_heat(monkeypatch)
    make_runner().save(tmp_path)
    p = tmp_path / "test-runner.json"
    before = p.read_bytes()
    assert client.put("/runners/test-runner/heat", json={"city": "Kuala Lumpur", "usual_run_time": bad}).status_code == 400
    assert p.read_bytes() == before


def test_day_start_time_loose_is_400(client, tmp_path):
    ref, d = _at_first_run(tmp_path)
    assert client.post("/runners/test-runner/day", json=_day(ref, d, start_time="6:30")).status_code == 400


# --- C1: close the week from Day mode ------------------------------------------------------------

def _logged_by_day_file(client, tmp_path):
    """Through the API: a planned run at 18:00 on a treadmill and two extra runs, saved by day."""
    r = make_runner()
    res, week, _, _ = _first(r)
    runs = sorted(week.runs, key=lambda x: x.date)
    while r.today_date < runs[1].date:
        res = r.next_day(res)
    r.save(tmp_path)
    ref = session_ref(week, runs[0])
    assert client.post("/runners/test-runner/day", json=_day(ref, runs[0].date, start_time="18:00",
                                                             indoor=True)).status_code == 200
    for d in (week.start_date, runs[1].date):
        extra = {"ref": None, "date": d.isoformat(), "done": True, "minutes": 20.0, "km": 3.0, "rpe": 3}
        assert client.post("/runners/test-runner/day", json=extra).status_code == 200
    return week, ref


def test_close_week_route_keeps_logs(client, tmp_path):
    week, ref = _logged_by_day_file(client, tmp_path)
    p = tmp_path / "test-runner.json"
    logs = Runner.load(p).logs
    resp = client.post("/runners/test-runner/close-week", json=CHECK_IN)
    assert resp.status_code == 200
    j = resp.json()
    assert set(j) == {"submitted", "week"} and j["submitted"][0]["week_label"] == week.label
    saved = Runner.load(p)
    assert saved.logs == logs and len(saved.checkins) == 1
    assert saved.today_date == week.end_date + _td(days=1)


def test_week_submit_keeps_day_details(client, tmp_path):
    week, ref = _logged_by_day_file(client, tmp_path)
    assert client.post("/runners/test-runner/week", json=week_body(client, "test-runner")).status_code == 200
    logs = Runner.load(tmp_path / "test-runner.json").logs
    mine = [l for l in logs if l["planned_session_ref"] == ref]
    assert len(mine) == 1 and mine[0]["start_time"] == "18:00" and mine[0]["indoor"] is True
    assert len([l for l in logs if l["planned_session_ref"] is None]) == 2


def test_close_week_while_paused_refused_file_unchanged(client, tmp_path):
    r = make_runner()
    res = r.update()
    for pain in (False, False, True, True):
        w = current_week(res)
        res = r.submit_week(res, w, [], (3, 3, 3), pain)
    r.save(tmp_path)
    p = tmp_path / "test-runner.json"
    assert client.get("/runners/test-runner/week").json()["status"] == "paused"
    before = p.read_bytes()
    resp = client.post("/runners/test-runner/close-week", json=CHECK_IN)
    assert resp.status_code == 400 and "paused" in resp.json()["detail"]
    assert p.read_bytes() == before


# --- M1 and I3: weather only after the request is valid; no None baseline saved ---------------------

class _CountingProvider(_StubProvider):
    calls = 0

    def series(self, loc, start, end):
        type(self).calls += 1
        return super().series(loc, start, end)


class _DownProvider:
    def series(self, loc, start, end):
        raise WeatherUnavailable("down")


def _heat_runner(tmp_path):
    r = make_runner()
    r.home_city, r.home_lat, r.home_lon, r.usual_run_time = _KL.city, _KL.lat, _KL.lon, "06:30"
    r.save(tmp_path)
    return r


def test_invalid_day_request_fetches_no_weather(client, tmp_path, monkeypatch):
    _CountingProvider.calls = 0
    monkeypatch.setattr(heat, "provider", lambda *a, **k: _CountingProvider())
    r = _heat_runner(tmp_path)
    future = (r.today_date + _td(days=2)).isoformat()
    resp = client.post("/runners/test-runner/day", json={"ref": None, "date": future, "done": True,
                                                          "minutes": 30.0, "km": 5.0, "rpe": 4})
    assert resp.status_code == 400 and _CountingProvider.calls == 0
    bad_rpe = client.post("/runners/test-runner/day", json={"ref": None, "date": r.today, "done": True,
                                                             "minutes": 30.0, "km": 5.0, "rpe": 11})
    assert bad_rpe.status_code == 400 and _CountingProvider.calls == 0


def test_heat_refresh_uses_new_forecast_for_selected_city(client, tmp_path, monkeypatch):
    _heat_runner(tmp_path)
    kuching = Location("Kuching, Malaysia", 1.6, 110.3)
    monkeypatch.setattr(heat, "geocode", lambda city: kuching)

    class Forecast(_StubProvider):
        def __init__(self, wbgt):
            self.wbgt = wbgt

        def series(self, loc, start, end):
            assert loc == kuching
            series = super().series(loc, start, end)
            for hour in series.hours:
                hour.wbgt_c = self.wbgt
            return series

    forecasts = iter([Forecast(24.0), Forecast(27.0)])
    monkeypatch.setattr(heat, "provider", lambda: next(forecasts))
    url = "/runners/test-runner/heat"
    assert client.put(url, json={"city": "Kuching"}).status_code == 200
    for wbgt in (24.0, 27.0):
        view = client.get(url).json()
        assert view["city"] == kuching.city
        assert view["sessions"][0]["advice"]["wbgt_mean"] == wbgt
        assert view["sessions"][0]["hours"][0]["wbgt"] == wbgt


def test_heat_get_weather_down_is_200_and_saves_no_baseline(client, tmp_path, monkeypatch):
    monkeypatch.setattr(heat, "provider", lambda *a, **k: _DownProvider())
    _heat_runner(tmp_path)
    p = tmp_path / "test-runner.json"
    before = p.read_bytes()
    resp = client.get("/runners/test-runner/heat")
    assert resp.status_code == 200 and resp.json()["on"] is True
    assert all(s["level_label"] is None and s["advice"]["user_message"] for s in resp.json()["sessions"])
    assert p.read_bytes() == before


def test_close_week_twice_is_refused_by_week_start(client, tmp_path):
    """A repeated close (a lost reply, then a second tap) must not close the next week as well."""
    week, _ = _logged_by_day_file(client, tmp_path)
    body = {**CHECK_IN, "week_start": week.start_date.isoformat()}
    assert client.post("/runners/test-runner/close-week", json=body).status_code == 200
    p = tmp_path / "test-runner.json"
    before = p.read_bytes()
    again = client.post("/runners/test-runner/close-week", json=body)
    assert again.status_code == 409 and p.read_bytes() == before


# --- web hosting hooks (env data dir, optional Basic Auth, static SPA) ----------------------------

def test_data_dir_env_var(tmp_path, monkeypatch):
    monkeypatch.setenv("PACU_DATA_DIR", str(tmp_path))
    c = TestClient(create_app())
    assert c.post("/runners", json={"name": "Env Runner"}).status_code == 200
    assert (tmp_path / "env-runner.json").is_file()


def test_web_password_basic_auth(tmp_path):
    c = TestClient(create_app(data_dir=tmp_path, web_password="secret"))
    assert c.get("/health").status_code == 200
    unauth = c.get("/meta")
    assert unauth.status_code == 401 and unauth.headers["www-authenticate"] == 'Basic realm="PACU"'
    assert c.get("/meta", auth=("pacu", "wrong")).status_code == 401
    assert c.get("/meta", auth=("pacu", "secret")).status_code == 200
    assert c.get("/meta", auth=("", "secret")).status_code == 200


def test_static_web_and_spa_fallback(tmp_path):
    web = tmp_path / "web"
    (web / "_expo").mkdir(parents=True)
    (web / "index.html").write_text("<html>PACU</html>", encoding="utf-8")
    (web / "_expo" / "app.js").write_text("console.log(1);", encoding="utf-8")
    c = TestClient(create_app(data_dir=tmp_path / "data", web_dir=web))
    for path in ("/", "/plan", "/session/W1-2027-01-05"):
        r = c.get(path)
        assert r.status_code == 200 and r.text == "<html>PACU</html>"
        assert r.headers["cache-control"] == "no-cache"
    js = c.get("/_expo/app.js")
    assert js.status_code == 200 and js.text == "console.log(1);"
    assert c.get("/_expo/missing.js").status_code == 404
    assert c.get("/runners/nobody/unknown").status_code == 404
    assert c.get("/health").json() == {"ok": True, "name": "PACU"}
