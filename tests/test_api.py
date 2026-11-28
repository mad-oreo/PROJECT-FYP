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


def test_predict_then_plan_flow(client):
    assert client.post("/runners", json={"name": "Aina"}).status_code == 200
    p = client.post("/runners/aina/prediction", json=PROFILE_IN).json()
    assert p["available"] and len(p["times"]) == 4
    assert client.get("/runners/aina/prediction").json()["marathon_min"] == p["marathon_min"]
    s = client.get("/runners/aina/setup").json()
    body = {**PLAN_IN, "easy_pace": s["easy_pace_hint"], "start_date": "2027-01-04", "race_date": "2027-04-25"}
    built = client.post("/runners/aina/plan", json=body).json()
    assert built["built"] is True and built["status"] == "OK" and built["weeks"] > 0
    assert set(built) == {"built", "status", "weeks", "capacity", "c_rule", "warnings", "advisories", "suggestions"}
    assert client.get("/runners/aina/week").json()["status"] == "active"
    plan = client.get("/runners/aina/plan").json()
    assert plan["facts"]["weeks"] == built["weeks"] and plan["facts"]["plan_version"] == 1
    assert client.get("/runners/aina").json()["has_plan"] is True
    assert [x["slug"] for x in client.get("/runners").json()] == ["aina"]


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
