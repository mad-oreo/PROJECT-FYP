# PACU Mobile App, Phase 1 (demo for 9 Dec 2026) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An Expo app on Naji's Android phone runs the full PACU loop (predict, plan, log a week, see the adjustment) against a FastAPI server on his laptop that wraps `pacu/`.

**Architecture:** Two new JSON-ready modules in `pacu/` (`views.py` builds every screen's data from the real engine, `entries.py` turns submitted logs into `SessionLog`s). A thin FastAPI app in `api/` only routes requests to `pacu`. The Expo app in `mobile/` only fetches, shows and sends; it computes nothing.

**Tech Stack:** Python 3.12 (Anaconda), FastAPI + uvicorn + httpx (TestClient), pydantic v2; Expo (latest SDK that Expo Go on Android supports), TypeScript, expo-router, AsyncStorage.

**Spec:** `docs/superpowers/specs/2026-11-29-mobile-app-design.md` (approved 29 Nov 2026). This plan covers spec section 10, phase 1 only (milestones 1–5). Phase 2 gets its own plan after 9 Dec.

## Global Constraints

- Python: `C:\Users\Ahmad Naji\anaconda3\python.exe` (Git Bash: `"/c/Users/Ahmad Naji/anaconda3/python.exe"`); run from the project root.
- No rule, threshold or calculation in `api/` or `mobile/`. Formatting seconds as `m:ss` in the app is allowed; anything else comes from the server.
- No number hard-coded outside a config file: new values go in `pacu/config.py` with a `DEFINITION` or `UI DEFAULT` tag.
- Components 1/2/3 and the Heat Engine are not edited. `tests/test_c3_api.py::test_persona_output_unchanged_without_c3` must pass and `reports/` must regenerate byte for byte.
- `app/streamlit_app.py` is not edited (frozen fallback for 9 Dec). Spec 7.1's "both UIs call the shared helper" is deferred: Streamlit keeps its inline code; only the new API uses `pacu/views.py`.
- Copy rules (spec section 4): the name is PACU; no "PaceForge", no "learns over time", no watch import, no "key sessions done"; adherence is shown in minutes.
- No logins, hosting, APK, notifications (D10 out-of-scope list kept).
- Android only. Default server address `http://192.168.137.1:8000` (the Windows Mobile Hotspot gateway), editable in Settings.
- Phase 1 has no heat screens. If a runner already has a home city (made in Streamlit), the server still attaches weather on submit exactly as Streamlit does, so results match.

## Review Focus

1. **Double-tap on "Submit this week"**: the second identical POST must be refused (its refs belong to the week already done) with a 400 and the runner file unchanged. Test in Task 3.
2. **Network drop or engine error mid-submit**: nothing half-saved; the runner file is byte-identical to before. Test in Task 3 (invalid log).
3. **Runner name collision** ("Aina" and "aina "): `POST /runners` returns 409, never overwrites. Test in Task 3.
4. **Runner files made by Streamlit or tests** (plan but no profile, or no plan yet): every GET returns 200 with empty fields or a 409 "do step N first", never a 500. Test in Task 3.
5. **New plan over logged weeks without confirming**: 409 and logs kept; with `replace_existing: true` the plan is rebuilt. Test in Task 3.

---

### Task 0: Commit the 28 Nov fixes and branch (needs Naji's OK)

35 files of audit fixes are uncommitted on `master`. They must not mix with mobile commits.

- [ ] **Step 1:** Run `python -m pytest -q`. Expected: all pass.
- [ ] **Step 2:** Run `python scripts/persona_report.py`, `python scripts/simulate.py`, `python scripts/full_pipeline_demo.py --tag current`, `python scripts/heat_evaluation.py`, then `git status --short reports/`. Expected: only the already-modified `reports/c3_simulation.md` (or nothing new). Any other diff: stop and tell Naji.
- [ ] **Step 3:** Ask Naji to approve the commit. Stage the modified tracked files plus `.claude/agents/pacu-*.md`, `.claude/commands/`, `.claude/docs/`, `.streamlit/`, `app/static/`, `app/theme.py`, `reports/audit/`. Do not stage `markdown files/`, `new articles/` or `~/`. Commit: `Audit fixes 28 Nov 2026 (system findings)`.
- [ ] **Step 4:** `git switch -c mobile-app`.

### Task 1: API dependencies and the meta, runner and prediction views

**Files:**
- Modify: `requirements.txt` (add pinned `fastapi`, `uvicorn`, `httpx` at the versions pip installs)
- Modify: `pacu/config.py` (add `INPUT_LIMITS`, `RECOVERY_RANGE`, `DEFAULT_SERVER_PORT`)
- Create: `pacu/views.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Produces:
  - `pacu.config.INPUT_LIMITS: dict[str, tuple[float, float]]`, UI DEFAULT, the Streamlit form bounds copied exactly: age (10, 99), bmi (12.0, 45.0), weekly_km (0.0, 250.0), runs_per_week (1, 14), long_run_km (0.0, 60.0), resting_hr (30, 120), experience_months (0, 600), max_hr (0, 230).
  - `pacu.config.RECOVERY_RANGE = (1, 5)`, DEFINITION (Component 2's scale).
  - Every view returns plain JSON types (tuples become lists, dates ISO strings).
  - `meta_view() -> dict` with keys `genders`, `courses` (`src.pipeline.COURSE_ORDER`), `injuries` (`INJURY_ORDER`), `distances` (list of `{"code","name"}` for 5K, 10K, HM, M with names "5K", "10K", "Half marathon", "Marathon"), `pb_distances`, `weekdays`, `presets` (list of `{"code","name"}` from `PRESETS`/`PRESET_NAMES`), `recovery_questions`, `recovery_scale`, `recovery_range`, `default_recovery_answer`, `input_limits`, `training_range`, `notice` (the Streamlit sidebar synthetic-data caption, verbatim), `attribution` (`components.heat.config.ATTRIBUTION`).
  - `runner_view(r: Runner) -> dict`: `name`, `slug`, `today` (ISO or None), `has_prediction`, `has_plan`, `heat_on`, `home_city`.
  - `prediction_view(r: Runner) -> dict`: `available: bool`, `profile` (dict or None), `marathon_min`, `times` (list in order 5K, 10K, HM, M of `{"distance","name","time_s","pace_s_per_km"}`), `typical_error_min` (float, or None for a converted non-marathon PB), `error_note: str`, `conversion_note: str | None`, `out_of_range: list[str]`.

- [ ] **Step 1:** `"/c/Users/Ahmad Naji/anaconda3/python.exe" -m pip install fastapi uvicorn httpx`, then pin the installed versions in `requirements.txt`.
- [ ] **Step 2: Write the failing tests** in `tests/test_views.py` (reuse `PROFILE` and a `make_runner()` like `tests/test_pacu.py`):

```python
def test_meta_has_everything_the_forms_need():
    m = meta_view()
    assert [d["code"] for d in m["distances"]] == ["5K", "10K", "HM", "M"]
    assert m["recovery_questions"] == list(config.RECOVERY_QUESTIONS)
    assert m["recovery_range"] == [1, 5] and m["input_limits"]["age"] == [10, 99]
    assert {p["code"] for p in m["presets"]} == set(PRESETS)
    json.dumps(m)  # JSON-ready

def test_prediction_view_matches_handoff():
    r = Runner("A"); r.profile, r.marathon_min = PROFILE.to_dict(), 250.0
    v = prediction_view(r)
    times = predicted_times_s(250.0)
    assert v["available"] and [t["time_s"] for t in v["times"]] == [times[d] for d in ("5K", "10K", "HM", "M")]
    assert v["typical_error_min"] == typical_error_min(True) and v["conversion_note"] is None

def test_prediction_view_converted_pb_has_no_error_figure():
    r = Runner("A"); r.profile = replace(PROFILE, pb_minutes=25.0, pb_distance="5K").to_dict(); r.marathon_min = 240.0
    v = prediction_view(r)
    assert v["typical_error_min"] is None and "P-3" in v["conversion_note"]

def test_views_handle_an_empty_runner():
    r = Runner("A")
    assert prediction_view(r)["available"] is False
    assert runner_view(r) == {"name": "A", "slug": "a", "today": None, "has_prediction": False,
                              "has_plan": False, "heat_on": False, "home_city": None}
```

- [ ] **Step 3:** Run `python -m pytest -q tests/test_views.py`. Expected: FAIL (`pacu.views` missing).
- [ ] **Step 4:** Implement the three views in `pacu/views.py`. The `error_note`, `conversion_note` and Riegel sentence copy the Streamlit captions in `page_prediction` word for word (minus markdown). `pace_s_per_km = time_s / components.component2.config.DISTANCE_KM[d]`. Module docstring: views are JSON-ready, contain no rules, and only reshape engine output.
- [ ] **Step 5:** Run `python -m pytest -q tests/test_views.py`. Expected: PASS.
- [ ] **Step 6:** Commit `pacu/views.py`, `pacu/config.py`, `requirements.txt`, `tests/test_views.py`: `Mobile phase 1: meta, runner and prediction views`.

### Task 2: Setup, plan, week and adjustment views, and log entries

**Files:**
- Modify: `pacu/views.py`
- Create: `pacu/entries.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Consumes: Task 1 views; `Runner.update()`, `current_week`, `is_paused`, `preset_logs`, `session_ref`, `week_to_dict`, `session_to_dict`, `record_to_dict`, `rule_label`, `ACTION_NAMES`.
- Produces:
  - `setup_view(r: Runner, today: date) -> dict`: `easy_pace_hint` (`m:ss`, = predicted marathon pace + `config.EASY_PACE_HINT_OFFSET_S`), `start_date` (next Monday after `today`, as `next_monday` in Streamlit), `race_date` (start + `DEFAULT_PLAN_WEEKS` weeks − 1 day), `current_weekly_km` (profile weekly km), `has_logs: bool`. Raises `ValueError("Do 1 · Prediction first.")` without a prediction.
  - `plan_view(r: Runner, res: UpdateResult) -> dict`: `facts` (`race_name`, `race_date`, `weeks` = `N + hold_weeks`, `capacity`, `c_rule`, `recovery_score`, `plan_version`, `plan_reason`, `status`), `warnings`, `advisories` (each `{"code","message"}`), `km_series` (`original`, `current`: `[{"start_date","km"}]`; `ran`: `[{"start_date","km"}]` from `state.history` `actual_km`), `weeks` (each = `week_to_dict(w)` plus `c3_changes` (trace entries starting `"C3:"`), `is_current: bool`, and on every session `ref` and `rule_labels`), `paces` (the six Streamlit pace rows, `m:ss/km`).
  - `week_view(r: Runner, res: UpdateResult) -> dict` with `status` one of `"active"`, `"paused"`, `"finished"`, and `today`. Active: `week` (`label`, `start_date`, `end_date`, `phase`, `type`, `planned_km`, `planned_min`, `runs`), `next_today` (end + 1 day), `new_plan_note` (Streamlit's "New plan (version n)" text or None), `sessions` (sorted by date: `ref`, `date`, `day`, `title`, `zone`, `planned_min`, `planned_km`), `presets` (`{code: [entry]}` from `preset_logs`, entry = `{"ref","done","minutes","rpe","km"}`). Paused: `message` (Streamlit's R1 text), `notes` (codes `STILL_PAUSED`, `REPLAN_FAILED` only), `week` for the rest-week submit (or None).
  - `record_view(rec: AdjustmentRecord) -> dict`: `record_to_dict(rec)` plus `action_name` and `rule_labels`.
  - `adjustments_view(res: UpdateResult) -> dict`: `records` (newest first, `record_view`), `minutes_series` (`[{"week_start","planned","ran"}]`, summed per week start like Streamlit's groupby), `replaced_versions` (`[{"version","reason","superseded_on"}]`), `notes`.
  - `pacu.entries.logs_from_entries(week: Week, entries: list[dict], extra: dict | None, paused: bool) -> list[SessionLog]`: each entry `{"ref","done","minutes","rpe","km"}`; the session date comes from the ref (`ref.split("-", 1)[1]`). Active weeks: every planned ref exactly once, otherwise `ValueError` naming the bad, missing or duplicated ref. Paused: `entries` must be empty. `extra` = `{"date","minutes","rpe","km"}` → a `DONE` log with ref None. Not-done entries → `SKIPPED`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_plan_view_matches_engine():
    r = make_runner(); res = r.update(); v = plan_view(r, res)
    assert [w["km"] for w in v["weeks"]] == [week_to_dict(w)["km"] for w in res.plan.weeks]
    assert [p["km"] for p in v["km_series"]["original"]] == [w.km for w in r.original_plan().weeks]
    assert sum(w["is_current"] for w in v["weeks"]) == 1
    json.dumps(v)

def test_week_view_presets_equal_preset_logs():
    r = make_runner(); res = r.update(); v = week_view(r, res); w = current_week(res)
    assert v["status"] == "active" and [s["ref"] for s in v["sessions"]] == [session_ref(w, s) for s in sorted(w.runs, key=lambda s: s.date)]
    assert sum(e["minutes"] or 0 for e in v["presets"]["seventy_percent"]) == pytest.approx(
        sum(x.minutes or 0 for x in preset_logs(w, "seventy_percent")))

def test_entries_round_trip_preset_and_reject_bad_refs():
    r = make_runner(); w = current_week(r.update())
    entries = week_view(r, r.update())["presets"]["skip_one"]
    assert logs_from_entries(w, entries, None, paused=False) == preset_logs(w, "skip_one")
    with pytest.raises(ValueError): logs_from_entries(w, entries[1:], None, paused=False)          # missing
    with pytest.raises(ValueError): logs_from_entries(w, entries + entries[:1], None, paused=False)  # duplicate
    with pytest.raises(ValueError): logs_from_entries(w, [{**entries[0], "ref": "W99-2030-01-01"}] + entries[1:], None, paused=False)

def test_paused_and_finished_week_views():
    r = make_runner(); res = r.update()
    for pain in (False, False, True, True):
        w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "as_planned"), (3, 3, 3), pain)
    v = week_view(r, res)
    assert v["status"] == "paused" and "R1" in v["message"]

def test_adjustments_view_newest_first():
    r = make_runner(); res = r.update()
    for _ in range(2):
        w = current_week(res); res = r.submit_week(res, w, preset_logs(w, "skip_one"), (4, 4, 4), False)
    v = adjustments_view(res)
    assert [x["week_label"] for x in v["records"]] == [x.week_label for x in reversed(res.records)]
    assert any("K1" in x["rules_fired"] for x in v["records"])
```

- [ ] **Step 2:** Run `python -m pytest -q tests/test_views.py`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement the views and `pacu/entries.py`. Copy user-facing text from the matching Streamlit page verbatim.
- [ ] **Step 4:** Run `python -m pytest -q tests/test_views.py tests/test_pacu.py`. Expected: PASS. If `logs_from_entries` and `preset_logs` differ only in float rounding, compare per field with `pytest.approx` and say so in the commit.
- [ ] **Step 5:** Commit: `Mobile phase 1: plan, week and adjustment views, log entries`.

### Task 3: FastAPI server

**Files:**
- Create: `api/__init__.py`, `api/main.py`, `api/schemas.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Tasks 1–2; `Runner`, `slug`, `list_runners`, `load_model`, `predict_marathon_min`, `pb_minutes_from_hms`, `build_plan_inputs`, `generate_plan`, `parse_duration` (`components.component2.serialize`), `pacu.heat.attach` / `pacu.heat.provider`.
- Produces: `create_app(data_dir: Path | None = None) -> FastAPI` and `app = create_app()` in `api/main.py`. Routes:

| Method, path | Body (`api/schemas.py`) | 200 response | Errors |
|---|---|---|---|
| GET `/health` | | `{"ok": true, "name": "PACU"}` | |
| GET `/meta` | | `meta_view()` | |
| GET `/runners` | | `[{"name","slug"}]` | |
| POST `/runners` | `{name}` | `runner_view` | 400 blank, 409 slug exists |
| GET `/runners/{slug}` | | `runner_view` | 404 |
| GET/POST `/runners/{slug}/prediction` | `ProfileIn`: the 10 profile fields, `pb_distance: str \| None` (None = no PB), `pb_h`, `pb_m`, `pb_s` (default 0) | `prediction_view` | 400 engine `ValueError` |
| GET `/runners/{slug}/setup` | | `setup_view(r, date.today())` | 409 no prediction |
| POST `/runners/{slug}/plan` | `PlanIn`: `target_distance`, `easy_pace` (str `m:ss`), `start_date`, `race_date`, `current_weekly_km`, `long_run_weekday: int \| None`, `max_hr: int \| None`, `injured`, `recovery_answers` (3 ints in `RECOVERY_RANGE`), `replace_existing` (default false) | `{"built", "status", "weeks", "capacity", "c_rule", "warnings", "advisories", "suggestions"}`; a refusal (`status != "OK"`) returns 200 with `built: false` and saves nothing | 400 bad input, 409 no prediction, 409 logs exist and not `replace_existing` |
| GET `/runners/{slug}/plan` | | `plan_view` | 409 no plan |
| GET `/runners/{slug}/week` | | `week_view` | 409 no plan |
| POST `/runners/{slug}/week` | `WeekIn`: `entries`, `extra_run` (optional), `recovery_answers`, `pain` | `{"submitted": [record_view for records of (old plan_version, week label)], "week": week_view}` | 400 bad entries or engine `ValueError` (file unchanged), 409 finished |
| POST `/runners/{slug}/resume` | | `week_view` | 409 not paused |
| GET `/runners/{slug}/adjustments` | | `adjustments_view` | 409 no plan |

Engine `ValueError` → 400 `{"detail": str(e)}`. The model is loaded once (cached). On submit, call `pacu.heat.attach` when `r.heat_on`, as Streamlit does. Save the runner only after the engine call succeeds.

- [ ] **Step 1: Write the failing tests** (`client = TestClient(create_app(data_dir=tmp_path))`; persona runners saved with `Runner.save(tmp_path)` as in `test_pacu.make_runner`):

```python
def test_predict_then_plan_flow(client):
    assert client.post("/runners", json={"name": "Aina"}).status_code == 200
    p = client.post("/runners/aina/prediction", json=PROFILE_IN).json()
    assert p["available"] and len(p["times"]) == 4
    s = client.get("/runners/aina/setup").json()
    body = {**PLAN_IN, "easy_pace": s["easy_pace_hint"], "start_date": "2027-01-04", "race_date": "2027-04-25"}
    assert client.post("/runners/aina/plan", json=body).json()["built"] is True
    assert client.get("/runners/aina/week").json()["status"] == "active"

def test_loop_matches_pacu_directly(client, tmp_path):
    """Same loop as test_pacu.test_weekly_loop_runs_to_race_day_and_matches_replay, over HTTP."""
    make_runner().save(tmp_path); n = 0
    while (wk := client.get("/runners/test-runner/week").json())["status"] == "active":
        entries = wk["presets"]["skip_one" if 3 <= n < 6 else "as_planned"]
        assert client.post("/runners/test-runner/week", json={"entries": entries, "recovery_answers": [4, 4, 4], "pain": False}).status_code == 200
        n += 1
    fired = [x["rules_fired"] for x in reversed(client.get("/runners/test-runner/adjustments").json()["records"])]
    assert sum("K1" in f for f in fired) == 3 and any("U1" in f for f in fired)
    direct = Runner.load(tmp_path / "test-runner.json").update()
    assert fired == [x.rules_fired for x in direct.records]

def test_pain_path_pause_and_resume(client, tmp_path): ...
    # 4 weeks as_planned with pain False, False, True, True -> week status "paused";
    # POST /resume -> status "active" and plan_version 2 in GET /plan facts

def test_double_submit_is_refused(client, tmp_path):
    make_runner().save(tmp_path)
    body = {"entries": client.get("/runners/test-runner/week").json()["presets"]["as_planned"], "recovery_answers": [4, 4, 4], "pain": False}
    assert client.post("/runners/test-runner/week", json=body).status_code == 200
    before = (tmp_path / "test-runner.json").read_bytes()
    assert client.post("/runners/test-runner/week", json=body).status_code == 400
    assert (tmp_path / "test-runner.json").read_bytes() == before

def test_invalid_log_leaves_file_unchanged(client, tmp_path):
    # entry done with rpe None -> 400, detail mentions RPE, file bytes unchanged

def test_name_collision(client):
    client.post("/runners", json={"name": "Aina"})
    assert client.post("/runners", json={"name": "aina "}).status_code == 409

def test_runner_without_profile_or_plan(client, tmp_path):
    make_runner().save(tmp_path)                       # plan, no profile
    assert client.get("/runners/test-runner/prediction").json()["available"] is False
    assert client.get("/runners/test-runner/plan").status_code == 200
    client.post("/runners", json={"name": "Empty"})
    for path in ("plan", "week", "adjustments", "setup"):
        assert client.get(f"/runners/empty/{path}").status_code == 409
    assert client.get("/runners/nobody").status_code == 404

def test_replan_over_logs_needs_confirmation(client): ...
    # after one submitted week, POST /plan without replace_existing -> 409 and logs kept;
    # with replace_existing true -> built, and GET /week shows week 1 again

def test_plan_refusal_saves_nothing(client): ...
    # a first-timer with tiny weekly km (below entry minimum) -> built False, status not "OK",
    # GET /plan still 409

def test_bad_pace_is_400(client): ...   # easy_pace "abc" -> 400
```

`PROFILE_IN` and `PLAN_IN` are module constants built from `tests/test_pacu.PROFILE` and Streamlit's defaults (recovery 4, 4, 4; `long_run_weekday` None).

- [ ] **Step 2:** Run `python -m pytest -q tests/test_api.py`. Expected: FAIL (`api` missing).
- [ ] **Step 3:** Implement `api/schemas.py` (pydantic models; bounds from `pacu.config`) and `api/main.py`. Routes only parse, call `pacu`, save and return; no logic.
- [ ] **Step 4:** Run `python -m pytest -q tests/test_api.py`. Expected: PASS. If the K1/U1 counts differ, the API is calling the engine differently from `pacu`: fix the API, never the test.
- [ ] **Step 5:** Run the full suite `python -m pytest -q`. Expected: all pass, including `test_persona_output_unchanged_without_c3`.
- [ ] **Step 6:** Start it by hand: `"/c/Users/Ahmad Naji/anaconda3/python.exe" -m uvicorn api.main:app --host 0.0.0.0 --port 8000` in the background, then `curl -s localhost:8000/health`. Expected: `{"ok":true,"name":"PACU"}`. Stop it.
- [ ] **Step 7:** Commit: `Mobile phase 1: FastAPI server over pacu`.

### Task 4: Expo app skeleton, Settings and the API client

**Files:**
- Create: `mobile/` via `npx create-expo-app@latest mobile` (default template: TypeScript, expo-router tabs); delete the template's demo screens and components
- Create: `mobile/src/types.ts`, `mobile/src/api.ts`, `mobile/src/format.ts`, `mobile/src/session.tsx`, `mobile/src/ui.tsx`, `mobile/app/settings.tsx`
- Modify: `mobile/app/_layout.tsx`, `mobile/app/(tabs)/_layout.tsx`, `.gitignore` (`mobile/node_modules/`, `mobile/.expo/`)

**Interfaces:**
- Consumes: Task 3 routes.
- Produces:
  - `types.ts`: TypeScript types mirroring every view in Tasks 1–2 (`Meta`, `RunnerSummary`, `Prediction`, `SetupDefaults`, `PlanView`, `WeekView`, `Entry`, `RecordView`, `Adjustments`), hand-written, field names exactly as the server sends them.
  - `api.ts`: `class ApiError extends Error { status: number }` and one async function per route: `health()`, `getMeta()`, `listRunners()`, `createRunner(name)`, `getPrediction(slug)`, `postPrediction(slug, body)`, `getSetup(slug)`, `postPlan(slug, body)`, `getPlan(slug)`, `getWeek(slug)`, `postWeek(slug, body)`, `resume(slug)`, `getAdjustments(slug)`. Base URL read from the session. Non-2xx → `ApiError` with the server's `detail`. Network failure → `ApiError` status 0.
  - `format.ts`: `fmtTime(seconds): string` (`h:mm:ss`), `fmtPace(secondsPerKm): string` (`m:ss/km`), `fmtDate(iso): string` (`Mon 12 Jan`). Display only.
  - `session.tsx`: `SessionProvider` and `useSession() -> { serverUrl, setServerUrl, slug, setSlug, meta, refreshKey, bump() }`. The server URL and slug persist in AsyncStorage; the default URL is `http://192.168.137.1:8000`. `bump()` makes every tab refetch after a submit.
  - `ui.tsx`: `Screen` (scroll container with a header showing runner name and demo-clock date), `Card`, `Field` (labelled numeric or text input), `Choice` (segmented buttons over `{code,name}[]`), `Scale` (buttons from `meta.recovery_range`), `PrimaryButton` (disabled while a request is in flight), `Notice` (info, warning, error), `ServerDown` (message "Can't reach the PACU server at <url>" + Retry + "Open settings").
- Tabs: Predict, Setup, Plan, Week, Adapt (five steps); Settings opens from a header icon.

- [ ] **Step 1:** Scaffold with `npx create-expo-app@latest mobile`, then `cd mobile && npx expo install @react-native-async-storage/async-storage`. Check that the SDK in `mobile/package.json` matches the one Expo Go on Naji's Android phone shows. If they differ, recreate with `--template default@sdk-<n>`.
- [ ] **Step 2:** Write the files above. Settings screen: server URL field + "Test connection" (calls `health()`, shows OK or the error), runner list (tap to pick), new runner name + Create.
- [ ] **Step 3:** `cd mobile && npx tsc --noEmit`. Expected: no errors.
- [ ] **Step 4 (manual, with Naji):** laptop hotspot on; phone joined; Windows firewall allows Python on port 8000 and Node on port 8081 (Naji clicks Allow himself). Run the server, then `cd mobile && npx expo start`, scan the QR with Expo Go. Expected: Settings → Test connection says OK; creating a runner shows it in the list.
- [ ] **Step 5:** Commit `mobile/` (without node_modules) and `.gitignore`: `Mobile phase 1: Expo skeleton, settings, API client`.

### Task 5: Predict and Setup tabs

**Files:**
- Create: `mobile/app/(tabs)/index.tsx` (Predict), `mobile/app/(tabs)/setup.tsx`

**Interfaces:**
- Consumes: `getPrediction`, `postPrediction`, `getSetup`, `postPlan`, `useSession`, `ui.tsx`.

- [ ] **Step 1: Predict.** Form fields as Streamlit page 1: age, sex (`meta.genders`), BMI, weekly km, runs per week, longest recent run, resting HR, experience months, course, injury history, PB distance (None + `meta.pb_distances`), PB h/min/s (shown only when a PB distance is picked). Pre-fill from the saved profile. Submit → result cards: marathon large, then 5K/10K/HM, each with time and pace; then `error_note`, `conversion_note`, one warning per `out_of_range`, and `meta.notice` in small text. A server 400 shows its `detail` above the button.
- [ ] **Step 2: Setup.** Shows "Do Predict first" on 409. Fields: target race (`Choice` over distances, default Marathon), easy pace text (pre-filled `easy_pace_hint`), start and race date as `YYYY-MM-DD` text (pre-filled), current weekly km, long-run day (`Same weekday as the race` + weekdays → null or index), max HR (blank = null), "I am injured or in pain right now", three recovery `Scale`s. When `has_logs`, a "Replace my current plan" switch must be on before Build works. Response: `built` → success line with weeks and capacity, then warnings/advisories, then `bump()`; not built → status plus warnings and suggestions.
- [ ] **Step 3:** `npx tsc --noEmit`. Expected: no errors.
- [ ] **Step 4 (manual on phone):** predict with Streamlit's defaults, build a plan. Expected: same marathon time as Streamlit for the same inputs (check one runner in both apps).
- [ ] **Step 5:** Commit: `Mobile phase 1: Predict and Setup tabs`.

### Task 6: Plan and Adapt tabs

**Files:**
- Create: `mobile/app/(tabs)/plan.tsx`, `mobile/app/(tabs)/adapt.tsx`

**Interfaces:**
- Consumes: `getPlan`, `getAdjustments`.

- [ ] **Step 1: Plan.** Fact cards (race, weeks, capacity + rule, plan version + reason, status), warnings/advisories, then one row per week: label, dates, phase, type, km, ACWR, a "changed by Component 3" marker when `c3_changes` is non-empty, highlighted when `is_current`. Tapping a week expands its sessions: day, title, zone, km, minutes, target RPE, HR range, `rule_labels`, and the week's notes. A collapsible "Paces" card. Phase 1 shows the original/current km as two numbers per week row (the chart is phase 2).
- [ ] **Step 2: Adapt.** "No weeks submitted yet" when empty. Otherwise the notes, the replaced-plan versions, then one card per record (newest first): "Week X: <action_name>", the record's `user_message`, planned vs ran minutes with compliance %, ACWR, next week's level before → after (with the difference), `rule_labels`, advisories and notes. Footer text: adherence is measured in minutes (B-12); Component 3 changes only next week, through Component 2.
- [ ] **Step 3:** `npx tsc --noEmit`. Expected: no errors.
- [ ] **Step 4:** Commit: `Mobile phase 1: Plan and Adapt tabs`.

### Task 7: Week tab (log, check-in, pause and resume)

**Files:**
- Create: `mobile/app/(tabs)/week.tsx`

**Interfaces:**
- Consumes: `getWeek`, `postWeek`, `resume`, `meta.presets`.

- [ ] **Step 1: Active week.** Week card (label, dates, phase, type, planned km, planned minutes, runs), the demo-clock line ("Submitting moves the clock to <next_today>"), `new_plan_note` if any. Quick-fill `Choice`: "Enter it myself" + `meta.presets`; picking one loads `presets[code]` into the rows; "Enter it myself" loads `as_planned` with every `done` false. One row per session: day, title, planned min/km, Done switch, minutes, RPE, km (editable when Done). An optional "Extra run" section (date in the week, minutes, RPE, km). Check-in: three recovery `Scale`s (default `meta.default_recovery_answer`) and "I had pain while running this week". Submit → POST; on 200 show the `submitted` record(s) at the top (same card as Adapt), `bump()`, reload the week; on 400 show `detail` and keep the form as entered.
- [ ] **Step 2: Paused.** Show `message` and `notes`, an "I can run again: resume today" button (`resume`), and the rest-week form (three `Scale`s, "I still have pain" on by default, "Submit a rest week" → POST with `entries: []`).
- [ ] **Step 3: Finished.** "Race week is done. Congratulations! See Adapt for the whole story."
- [ ] **Step 4:** `npx tsc --noEmit`. Expected: no errors.
- [ ] **Step 5:** Commit: `Mobile phase 1: Week tab`.

### Task 8: Run-through on the phone, docs, rehearsal checklist (by 7 Dec)

**Files:**
- Modify: `docs/03-decisions-and-scope.md` (add D12), `README.md` (a "Mobile app" section), `CLAUDE.md` (commands + one Stage 4 line), `docs/05-thesis-progress.md` (Stage 4: mobile phase 1 done, phase 2 list)
- Create: `docs/mobile-demo-checklist.md`

- [ ] **Step 1: Run-through on the Android phone over the laptop hotspot** (Naji holds the phone). New runner → predict → build a 16-week plan → submit 3 weeks "as planned", 3 weeks "skip one" (Adapt shows K1 easing), then "as planned" until Adapt shows U1 → new runner, 2 normal weeks then pain twice (paused) → resume (plan version 2). Expected: every screen loads, no red error, numbers match Streamlit for the same runner file. Fix anything found and re-run the step.
- [ ] **Step 2:** Write `docs/mobile-demo-checklist.md`: hotspot on, firewall allowed, start server, `npx expo start`, Expo Go QR, Settings address, the demo script from Step 1, and the fallback (`python -m streamlit run app/streamlit_app.py` on the laptop).
- [ ] **Step 3:** Add D12 to `docs/03` (Expo app + FastAPI on the laptop; replaces D10's UI choice; D10's out-of-scope list kept; Streamlit kept as fallback). README: how to start the server and the app. CLAUDE.md: add the two commands and a line under Stage 4 that `api/` + `mobile/` exist and hold no logic.
- [ ] **Step 4:** `python -m pytest -q`, then re-run the four report scripts and `git status --short reports/`. Expected: all tests pass, no report diff.
- [ ] **Step 5:** Commit: `Mobile phase 1: D12, docs and demo checklist`.
- [ ] **Step 6 (8 Dec):** Naji rehearses the checklist end to end. No code changes that day.
