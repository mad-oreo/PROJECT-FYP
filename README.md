# PACU: Personalized Adaptive Coach for U

Final-year project (UiTM): *Adaptive Training Plan Recommendation and Race Time
Prediction for Distance Runners Using Machine Learning.*

| Component | What it does | Where |
|---|---|---|
| 1. Race time prediction | ML regression on a synthetic marathon dataset, with Riegel conversion to 5K/10K/HM | `notebooks/`, `src/pipeline.py` |
| 2. Training plan engine | Staged crisp IF-THEN rule engine: inputs to a dated, periodised plan | `components/component2/` |
| 3. Closed-loop adjustment | Weekly feedback controller: eases or progresses next week from logged training | `components/component3/` |

| Heat Engine | Weather-aware training advice (WBGT, Liljegren): heat levels, heat-adjusted paces, best time to run, safety swaps; advice only | `components/heat/` |
| Prototype app (Stage 4) | Streamlit app running all three components for one runner, with a demo clock | `app/`, `pacu/` |
| Mobile app (D12) | Expo (Android) app + FastAPI server over `pacu/`, same five steps; Streamlit is the fallback | `mobile/`, `api/` |

Project notes for contributors are in `CLAUDE.md` and `docs/`.

## Prototype app (Stage 4)

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Five steps in the sidebar: **1 Prediction** (Component 1: the model's 11 inputs, personal best at any distance (P-3) ->
marathon time, Riegel times for 5K/10K/HM, typical error, out-of-range warnings) ->
**2 Plan setup** (handoff rules P-1/P-2/P-3 -> Component 2) -> **3 Training plan** (weeks,
sessions, paces, rule traces; original vs current vs actual km) -> **4 This week** (log
each session and do the weekly check-in -> Component 3) -> **5 Adjustments** (what changed
and why, week by week).

- **Demo clock:** the runner's "today" starts on the plan's first day and moves one week
  each time a week is submitted, so a whole plan runs in a few minutes. Quick-fill
  buttons log a week as planned, with one session skipped, at 70%, or not at all.
- **State:** one JSON file per runner in `app_data/runners/` (git-ignored). Only what the
  runner entered is saved; Component 2 regenerates the original plan and Component 3
  replays every log from it (`components/component3/replay.py`, shared with the CLI).
- **No logic in the UI:** `pacu/handoff.py` (prediction and P-1/P-2 handoff, shared with
  `scripts/full_pipeline_demo.py`) and `pacu/runner.py` (runner state and weekly loop).
- Out of scope (D10): watch/Strava import, accounts, deployment, retraining, notifications.
- Since D12 the Streamlit app is the frozen fallback for the mobile app below: no new features.

## Mobile app (Android, D12)

The same five steps on a phone: an Expo (React Native, TypeScript) app in `mobile/` that talks to a
FastAPI server in `api/`. The server calls `pacu/` (so the real Component 1/2/3), and `pacu/views.py`
and `pacu/entries.py` shape the data as JSON. The app only fetches, shows and sends: it holds no rule
or number. It reads and writes the same runner files as Streamlit (`app_data/runners/`).

```bash
# 1. the server, from the project root (laptop); turn the hotspot on first, then bind to its address
python -m uvicorn api.main:app --host 192.168.137.1 --port 8000
#    (fallback if that address is not available: --host 0.0.0.0, which listens on every network)

# 2. the app, in a second terminal (first time: npm install)
cd mobile
npx expo start        # scan the QR with Expo Go on an Android phone
```

- Phone and laptop must be on the same network; for the demo use the laptop's Windows Mobile Hotspot.
  In the app open Settings (gear) → Developer settings and set the server address, by default `http://192.168.137.1:8000`
  (the hotspot gateway). Windows asks to allow Python (port 8000) and Node (port 8081) through the
  firewall the first time: allow them on private networks only (untick Public).
- Expo SDK 58 (`mobile/package.json`): the Expo Go app on the phone must support it.
- **No login and no authentication.** The server is for a local network only; do not expose it to the internet.
- Heat advice is optional during setup and can be changed in Settings. Screens are in `mobile/src/app/`.
- `cd mobile && npx tsc --noEmit` is the type check; the API is tested in `tests/test_api.py`.
- Step-by-step demo and fallback: `docs/mobile-demo-checklist.md`.

## Heat Engine (`components/heat/`, D11)

Weather-aware **advice** for planned outdoor sessions; it never edits the plan. Brief:
`..\Claude outputs\heat-engine-claude-code-prompt.md`; rules W1-W13, own-design items E-1 to E-11
in `ASSUMPTIONS.md`. WBGT uses the Liljegren method from `pywbgt` 3.0.7 (GPL-3.0; installs from a
wheel, pulls in metpy/pint/pvlib; the first import takes about 10 s). Licence note: GPL-3.0 would
apply to any distributed copy of the app; the prototype is only run locally.

```bash
python -m components.heat --lat 3.1 --lon 101.7 --date 2026-11-10 --fixture tests/fixtures/weather/kuala_lumpur_92d.json --pretty
python -m components.heat --lat 3.1 --lon 101.7 --date 2027-01-10 --mode replay --pretty   # needs the network
python scripts/heat_evaluation.py         # EV1-EV6 from fixtures -> reports/heat_evaluation.md/.csv
python scripts/record_weather_fixtures.py # re-records fixtures from Open-Meteo (do not re-run casually)
```

- **Modes** (`components/heat/config.py: WEATHER_MODE`): `live` (Open-Meteo forecast API for real
  dates), `replay` (app default: demo-clock dates outside the live window use real weather from the
  same month and day of the most recent past year, labelled "replayed weather from ..."), `fixture`
  (recorded JSON in `tests/fixtures/weather/`; tests never touch the network).
- **In the app:** set a home city and usual run time in *2 Plan setup*. *4 This week* then shows a heat
  chip, adjusted or effort target, a cooler start time and safety swaps per session, plus a treadmill
  switch; logged runs get the weather attached (W12), and Component 3's messages mention heat (W13).
- **Component 3:** `HEAT_ENABLED` (default `False`) turns on W13, which only edits notes and messages.
  New optional `SessionLog` fields (`start_time`, `indoor`, `lat`, `lon`, `weather`) are written only
  when set, so old log files load and replay identically.
- Weather data by Open-Meteo.com (CC BY 4.0).

## Component 2: rule-based training plan engine

Component 2 turns a runner's inputs into a week-by-week plan. It uses no ML, no fuzzy
logic and no randomness, so the same inputs always give the same plan. Every week and
every session lists the rule IDs that produced it (`rule_trace`). Every number lives in
`components/component2/config.py`, tagged with its rule ID and source. Own-design choices are
listed in [ASSUMPTIONS.md](ASSUMPTIONS.md).

### How to run

Use Python 3.11+ (the project uses the Anaconda Python 3.12 install). Component 2 needs
only the standard library; the tests need `pytest`. Run from the project root:

```bash
python -m pytest -q                                   # all tests
python scripts/persona_report.py                      # persona report -> reports/
python -m components.component2 --input reports/inputs/P03.json --pretty            # text table
python -m components.component2 --input my_runner.json --out plan.json               # JSON plan
python -m components.component2 --input my_runner.json --pretty --load-method segment
```

### Inputs (`PlanInputs`, JSON)

| Field | Type | Notes |
|---|---|---|
| `target_distance` | `"5K"`, `"10K"`, `"HM"`, `"M"` | |
| `predicted_times_s` | object with all four distances | from Component 1; seconds or `"h:mm:ss"` |
| `easy_pace_s_per_km` | number or `"m:ss"` | |
| `current_weekly_km` | number | |
| `recovery_answers` | `[q1, q2, q3]`, each 1-5 | sleep, muscle recovery, freshness (5 = best) |
| `injury_flag` | bool | pauses all hard sessions (A-9) |
| `race_date`, `start_date` | ISO date | `start_date` defaults to today |
| `long_run_weekday` | 0-6 (Mon = 0) or null | null = race weekday |
| `max_hr` | int or null | heart-rate ranges only if given |
| `override_entry_minimum` | bool | see V4 |

Example: any file in `reports/inputs/`.

### Outputs (`PlanResult`, JSON)

- **Plan:** `status` (`OK` or `BELOW_ENTRY_MINIMUM`), `warnings`, `notes`, `advisories`,
  `suggestions`, an echo of the inputs, `recovery_score`, `capacity` and the C rule that
  fired, `track`, `N`, `hold_weeks`, `phase_lengths`, `race` (reported separately),
  `summary`, `weeks`.
- **Week:** `label`, dates, `daniels_phase`, `pacu_phase`, `week_type`, `level_km`
  (planned) and `km` (actual), `easy_share`, `load`, `chronic_load`, `acwr`, `governor`
  (fired, factor), `rule_trace`, `notes`, `sessions`.
- **Session:** `date`, `slot` (LONG / HARD / EASY / RACE), `title` (e.g.
  `"6 × 400 m @ 5:42/km, 90 s jog"`), `main_zone`, `segments` (warm-up, reps, jogs,
  steady, cool-down), `reps`, `rep_length`, `km`, `minutes`, `target_rpe`, `load`,
  `hr_range`, `strides`, `run_walk_ok`, `rule_trace`, `notes`.

Dates are ISO strings and paces are `"m:ss/km"`. Values are rounded only at output:
km to 0.1, minutes to whole numbers.

### Rule families

| Family | What it decides | Module |
|---|---|---|
| Z | Five intensity zones: HR %, RPE, pace targets, load RPE | `zones.py` |
| C | Recovery score and capacity (Conservative / Standard / Progressive), rules C1-C4 by priority | `capacity.py` |
| P | Plan length (P1, P2), Daniels Fig. 10.2 phases (P3), recovery weeks (P4), easy-share targets (P5-P7) | `plan_calendar.py`, `phases.py` |
| V | Weekly volume: start level, 3-week holds and steps, peak cap, entry minimum | `volume.py` |
| L | Long-run length caps | `long_run.py` |
| T | Taper length and volume | `phases.py`, `taper.py` |
| S | Weekly layout, spacing, session content, main-set caps and sizing, easy runs, load | `sessions.py`, `load.py` |
| G | ACWR safety governor (ACWR ≤ 1.5), runs last for every week | `governor.py` |

`engine.py` runs them in the order of the build brief, section 5. `serialize.py` and
`__main__.py` handle JSON and the CLI.

### Functions for Component 3

```python
from components.component2 import govern_week, make_recovery_week, change_long_run_day, clear_injury_flag
from components.component2 import scale_week, cap_week_level, advance_progression, regovern_from, strip_hard_sessions
```

- `govern_week(week, previous_loads, config)`: G1-G3 on one week; Component 3's targets must pass through it.
- `make_recovery_week(plan, week_label)`: turn a future week into a recovery week, then re-govern the later weeks.
- `change_long_run_day(plan, new_weekday, from_week_label)`: re-lay the plan from that week onward.
- `clear_injury_flag(plan, from_week_label)`: bring hard sessions back from that week onward.
- `scale_week`, `cap_week_level`, `advance_progression`, `regovern_from`, `strip_hard_sessions`:
  the Component 3 additions (see ASSUMPTIONS.md, "Component 2 additions made for Component 3").

Each returns a new `PlanResult` (the original is not changed), except `govern_week`,
which changes the week in place.

### Tuning and evaluation

Edit `config.py`, re-run `python scripts/persona_report.py`, and compare
`reports/persona_report.md`. The report covers 14 personas, a comparison of the two load
methods, a comparison of the two G2 factor methods, and the P04/P05 cliff-edge
comparison. `tests/test_personas.py` checks every week of every persona against the
safety and structure rules.

## Component 3: weekly closed-loop controller

After each plan week, Component 3 compares what the runner logged with what was
planned and changes **only next week's target**. It never writes sessions: every
change goes through a Component 2 hook, which rebuilds the week and re-runs all of
Component 2's checks and the ACWR governor. Like Component 2 it is standard library
only and deterministic, and every processed week produces an `AdjustmentRecord`
listing the rule IDs that fired, in order. Every number lives in
`components/component3/config.py`, tagged `LIT:` (brief Section 11 sources only),
`OWN DESIGN (B-n)`, `DEFINITION` or `FROM COMPONENT 2`. Own-design choices are B-1 to
B-29 in [ASSUMPTIONS.md](ASSUMPTIONS.md).

### How to run

```bash
python -m pytest -q                                   # all tests (about 2 min)
python scripts/simulate.py                            # Chapter 4 simulation -> reports/
python -m components.component2 --input reports/inputs/P08.json --out plan.json
python -m components.component3 --plan plan.json --logs logs.json --checkins checkins.json --as-of 2027-01-10 --pretty
python -m components.component3 --plan plan.json --logs logs.json --checkins checkins.json --as-of 2027-02-15 --state result.json --resume --out result2.json
```

In Python:

```python
from components.component3 import run_weekly_update, resume, SessionLog, WeeklyCheckIn
res = run_weekly_update(plan, logs, checkins, as_of, state=None)   # -> UpdateResult
plan, state = res.plan, res.state                                  # pass both to the next call
```

The CLI replays every log from the original plan each time. This is deterministic, so
it equals updating week by week. `--state` (a previous result) supplies the dates
`resume()` was called on, and `--resume` calls it on `--as-of`.

### Inputs

- `SessionLog`: `date`, `planned_session_ref` (`"W<label>-<ISO date>"`, or null for an
  extra run), `status` (`done` / `skipped`), `minutes` and `rpe` (integer 1-10, required
  if done), `km` (optional; otherwise minutes / easy pace, B-4). A planned run with no
  done log counts as skipped. Logs before the plan's first week are ignored
  (`LOG_OUTSIDE_PLAN`).
- `WeeklyCheckIn`: `week_label`, `recovery_answers` (three 1-5 answers, as in Component
  2), `pain` (bool), `plan_version` (default 1; labels restart after a re-plan).

### Outputs

- `AdjustmentRecord` per processed week: planned vs actual load and minutes,
  compliance and error (minutes, B-12), actual ACWR, recovery score and band, pain,
  days since the last run, M5/M6, streak before/after, `rules_fired`, `action`
  (`NONE` / `SCALE` / `RECOVERY` / `CAP_LEVEL` / `STEP_FORWARD` / `REPLAN` / `PAUSE`),
  K1 `factor`, next week's level and load before/after, `next_load_counterfactual`
  (B-16), next week's pre-governor and planned ACWR, `governor_fired` / `factor`,
  notes, advisories and a one-sentence `user_message`.
- `UpdateResult`: the updated plan, the records, the `ControllerState`, `plan_versions`
  (superseded plans after an R2 re-plan or resume) and notes.

### Rule families

| Family | What it decides | Module |
|---|---|---|
| M | Measures: load (min × RPE), minutes, compliance and error, hard/easy effort, recovery band, days since the last run, actual ACWR | `measures.py` |
| R | Overrides, first match wins: R1 pain → recovery week (2 in a row → pause), R2 break ≥ 7 days → re-plan, R3 low recovery → recovery week | `overrides.py` |
| K | Controller: K1 eases next week (f = 1 + 0.5 e), K2 deadband, K3a/K3b above plan (note only), K4 caps next level when actual ACWR > 1.5 and the runner ran clearly more than planned (e > +0.10, B-28) | `controller.py` |
| U | U1: progression one week earlier after 3 on-plan weeks with high recovery, when this week and next week are normal weeks (B-29) | `progression.py` |
| N | Notes only: easy runs too hard, consider a new prediction | `notes.py` |
| F | Phase handling: race week never changed, taper keeps volume, hold weeks, already-recovery | `overrides.py`, `engine.py` |
| H | History: actual loads for ACWR; re-govern every future week | `history.py` |

`engine.py` runs them in the order of the Component 3 brief, Section 5.

When Component 3 re-governs a week against the runner's actual history, an over-cap week
loses its hard sessions before its volume (B-27, `INTENSITY_FIRST_GOVERNOR` in `config.py`);
Component 2's own plans are unaffected. Set it to `False` for Component 2's governor as designed.

### Controller modes

`CONTROLLER_MODE` in `config.py` (or `--mode`): `open_loop` (no adjustments: the
offline baseline), `catch_up` (Connor et al. (2022) proportional baseline at week
level: missed minutes added to next week, still governed), `adaptive` (default, all rules: the proposed controller; the brief calls this mode "pacu").
`scripts/simulate.py` runs all three on every persona with status OK × scenarios
SC1-SC8 (SC8 = 30 seeded noise runs) and writes `reports/c3_simulation.md`,
`reports/c3_simulation.csv`, `reports/c3_simulation_sc8_seeds.csv` and
`reports/c3_traces/`.
