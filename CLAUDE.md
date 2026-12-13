# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

> Read this file first. It is the entry point for the project. The `docs/` folder
> holds the detail.

## What this project is

**Title:** *Adaptive Training Plan Recommendation and Race Time Prediction for
Distance Runners Using Machine Learning.* Project name: **PACU** ("Personalized
Adaptive Coach for U").

**Author:** Ahmad Naji bin Abdul Rahman (ID 2025140485). Undergraduate Final Year
Project (FYP), intelligent systems / AI degree. **Not** a Master's or PhD — keep
scope and ambition at degree level.

**One-line pitch:** a system that takes a runner's inputs, predicts their race time
for 5K / 10K / 21.1K / 42.2K, builds a training plan to reach that goal, and then
**adjusts the plan** as the runner logs (or skips) workouts. Consistent runners get
pushed harder; runners who miss sessions get an easier next week.

**Target users:** recreational and beginner runners.

### The three components (all built)

1. **Component 1 — Race time prediction** (`notebooks/`, `src/pipeline.py`).
   Supervised regression on `train.csv` (11 app-friendly inputs, personal best
   optional), saved as `models/model.joblib` (HistGradientBoosting). Converted across
   distances with Riegel 1.06 (`src/riegel.py`; decision D7, own-design P-2: the form is
   Riegel 1981, the 1.06 exponent is a convention, not Riegel's fitted value).
2. **Component 2 — Training plan generation** (`components/component2/`). A staged
   crisp IF-THEN rule engine: capacity rules C1–C4, Daniels periodisation, session
   synthesis, ACWR governor. No fuzzy logic (dropped Nov 2026, decision D9).
3. **Component 3 — Closed-loop plan adjustment** (`components/component3/`). A weekly
   controller that compares logged minutes with planned minutes and changes only next
   week, always through Component 2. Built Nov 2026 from the brief at
   `..\Claude outputs\component3-claude-code-prompt.md` (outside this repo; its
   Section 1.1 names every rule ID).

**Heat Engine** (`components/heat/`, decision D11, built Nov 2026 from the brief at
`..\Claude outputs\heat-engine-claude-code-prompt.md`). Weather-aware training advice (W1-W13):
Liljegren WBGT via `pywbgt`, heat levels, heat-adjusted paces, best start time, safety swaps.
Advice only, never edits the plan; W13 in Component 3 sits behind `HEAT_ENABLED` (default off).
Own-design items E-1 to E-11; its literature sources were read 21 Nov 2026 (`docs/04`), with two flags: the
0.019 upper bound of E-6 (Tan et al., 2022) and the W4 table's source URL.

**Stage 4 — prototype app** (`app/streamlit_app.py` on top of `pacu/`, decision D10,
started Nov 2026). One Streamlit app runs C1 → C2 → C3 for one runner with a demo clock.
`pacu/handoff.py` is the only C1 → C2 handoff (P-1, P-2, P-3), shared with
`scripts/full_pipeline_demo.py`; `pacu/runner.py` saves only what the runner entered and
replays Component 3 (`components/component3/replay.py`, shared with the CLI). Keep all
logic out of the UI. Plan and scope: `docs/05-thesis-progress.md`, Stage 4.

**Mobile app** (decision D12, 29 Nov 2026): `api/` (FastAPI routes) and `mobile/` (Expo, Android, routes in
`mobile/src/app/`) replace Streamlit as the UI; Streamlit stays as a frozen fallback. Both hold no logic:
only `pacu/views.py` and `pacu/entries.py` shape data for them. No auth, local network only. Demo steps:
`docs/mobile-demo-checklist.md`. Two layouts share the session and API calls: the classic Gresini retro one
(`mobile/src/app/(tabs)`, `src/theme.ts`, `src/ui.tsx`) and the "timing sheet" one at `/v2`
(`mobile/src/app/v2/`, `src/v2/`, 2 Dec 2026), switched from either Settings page. The app also builds for web
(`pacu-web` in `.claude/launch.json`, port 8082) for checking on the laptop; the API allows CORS only from
localhost:8081/8082.
**Daily-use redesign (D13, 7 Dec 2026), branch `mobile-daily-use`, not merged** (`mobile-app` at 59d60a3 stays the
9 Dec demo branch): four tabs Today / Plan / Log / Adapt, plus a read-only Predict tab (7 Dec 2026); first-open onboarding Predict, Set up, Heat (skippable), also
reached from Settings; Log saves runs one at a time (extra runs allowed) (Day mode, straight into the runner's logs) with the Week mode kept and
pre-filled, and the Sunday check-in closes the week; Session detail and Today show heat advice. New routes: `GET /today`,
`POST /day`, `POST /next-day`, `GET` and `PUT /heat`; `GET /adjustments` gains `days`. Daily logging is an input change
only (Component 3 still decides once a week); weather is Open-Meteo model data the runner cannot correct (a thesis
limitation). Spec: `docs/superpowers/specs/2026-12-07-mobile-daily-use-design.md`.

Full design: `docs/02-components-design.md`.

## Who you're working with (working style)

- **Chat tone:** plain, simple English. Get to the point. Direct.
- **Thesis tone:** formal academic English, APA 7, only when asked to write a
  section (literature review, methodology, etc.).
- **Methodology prose:** short and concise — two to three paragraphs per
  component, naming specific techniques and parameters directly. No padding.
- Naji **wants pushback.** Challenge weak assumptions and name scope/technical
  risk explicitly. He checks claims and finds errors independently — so don't
  bluff.
- When an ID like B-25 or N2 comes up in chat, say its name too (he asked for this).
- He uses interactive HTML calculators / flowcharts to explore designs, and wants
  **PNG/figure exports** for diagrams to drop into Word.
- Primary thesis document is **Word (.docx)**, Times New Roman, justified, APA 7
  references with hanging indents. Drafts live one folder up, not in this repo.

## Non-negotiable rules

1. **Never cite without verification.** Every claim must trace to a specific
   passage/section/figure/table in a real source file. A fabricated paper
   ("Romaniszyn et al.") once slipped into a Chapter 2 draft and was caught — this
   is the **"Romaniszyn rule."** If a source can't be located in the corpus or a
   real database, it does not get cited. See `docs/04-citations-and-sources.md`.
2. **Separate sourced material from Naji's own design.** Every number in
   `components/component2/config.py` is tagged `SOURCE:`, `OWN DESIGN (A-n)`,
   `SOURCE: TBC` or `DEFINITION`; in `components/component3/config.py` it is
   `LIT:` (only the brief's Section 11 sources), `OWN DESIGN (B-n)`, `DEFINITION` or
   `FROM COMPONENT 2` or `FROM HEAT ENGINE` (imported, never duplicated); in `components/heat/config.py` it is `LIT`
   (heat brief Section 11 only, location given), `OWN DESIGN (E-n)`, `DEFINITION` or `FROM COMPONENT n`. Own-design items are listed in
   `ASSUMPTIONS.md` (A-n for Component 2, P-n for the Component 1 → 2 handoff, B-n for
   Component 3) with code locations. The easing polarity and the K gain are Naji's
   contributions, never literature-derived. No number may be hard-coded outside config.
3. **Flag secondary citations.** If a claim is only reachable through another
   paper, cite it as secondary (APA 7) and say so.
4. **Name scope cuts out loud.** Cuts already made (DDPG-LSTM RL, VDOT,
   adaptive calendar placement, fuzzy logic) must not silently creep back in. See
   `docs/03-decisions-and-scope.md`.
5. **Be honest about the data.** `train.csv` is **synthetic and marathon-only**.
   Component 1 is a **methodological pipeline demonstration**, not a real-world
   accuracy claim; it has hit the dataset's noise floor (~11.1 min MAE,
   `results/feature_headroom.md`). Component 3's simulation uses scripted runners,
   not real logs.
6. **Change Component 2 only additively.** Component 2's output must stay
   byte-identical to `reports/plans/*.json` when Component 3 is not used
   (`tests/test_c3_api.py::test_persona_output_unchanged_without_c3`). New behaviour
   goes behind a parameter that defaults off (e.g. `intensity_first`).

## Commands

Use the Anaconda Python (`C:\Users\Ahmad Naji\anaconda3\python.exe`, 3.12, has
pytest, sklearn, xgboost); the `python` on PATH is a Windows Store 3.13 without
pytest. In Git Bash: `"/c/Users/Ahmad Naji/anaconda3/python.exe"`. Components 2 and 3
are standard library only. Run everything from the project root (`pytest.ini` sets
`pythonpath = .`).

```bash
python -m pytest -q                                           # all tests (644 as of 7 Dec 2026, about 1.5-2.5 min)
python -m pytest -q tests/test_c3_rules.py                    # one file
python -m pytest -q tests/test_c3_rules.py::test_pain_before_break   # one test
python -m pytest -q -k "k4 or u1"                             # by keyword
python scripts/persona_report.py      # Component 2 evidence -> reports/persona_report.md, plans/, inputs/
python scripts/simulate.py            # Component 3 evidence -> reports/c3_simulation.*, c3_traces/ (~3 min, all CPUs)
python scripts/full_pipeline_demo.py --tag current   # C1 -> C2 -> C3 on 4 test-set runners -> reports/full_pipeline_current.*
python scripts/tune_component1.py     # C1 retuning, CV-selected -> results/tuning_v2_*, models/model_tuned.joblib (long)
python scripts/feature_headroom.py    # C1 plateau check -> results/feature_headroom.*
PYTHONPATH=. python scripts/riegel_sensitivity.py   # Riegel 1.06/1.07/1.08 -> results/riegel_sensitivity.*
python -m components.component2 --input reports/inputs/P03.json --pretty
python -m components.component3 --plan plan.json --logs logs.json --checkins checkins.json --as-of 2027-01-10 --pretty
python -m streamlit run app/streamlit_app.py    # Stage 4 prototype (runner files in app_data/, git-ignored)
python -m uvicorn api.main:app --host 0.0.0.0 --port 8000   # mobile app server (D12), then in mobile/: npx expo start
cd mobile && npx tsc --noEmit                   # mobile type check
python scripts/heat_evaluation.py     # Heat Engine EV1-EV6 from fixtures -> reports/heat_evaluation.*
python -m components.heat --lat 3.1 --lon 101.7 --date 2026-11-10 --fixture tests/fixtures/weather/kuala_lumpur_92d.json --pretty
```

The scripts write no timestamps, so re-running unchanged code reproduces `reports/`
byte for byte; any diff is a real change. After changing Component 2 or 3, re-run the
tests, `simulate.py` and the demo, and commit the regenerated reports with the code.
The `c2-evaluator` agent (`.claude/agents/`) checks Component 2 in a copy — never let
an evaluator run report scripts inside the repo.

Shell gotchas: Bash heredocs containing apostrophes fail in this environment — write
helper scripts to a file and run them. Set `PYTHONIOENCODING=utf-8` when printing
notebook text or report output.

## Architecture (big picture)

**Data flow:** Component 1 predicts a marathon time → Riegel converts it to all four
distances → `PlanInputs` (plus easy pace, weekly km, recovery answers, dates) →
Component 2 `generate_plan` → `PlanResult` → Component 3 `run_weekly_update` each week
with the runner's `SessionLog`s and `WeeklyCheckIn`s → updated `PlanResult` +
`AdjustmentRecord`s. The only Component 1 → 2 handoff in code is
`scripts/full_pipeline_demo.py` (it applies handoff rule P-1).

**Component 2 (`components/component2/`).** `engine.generate_plan` runs the brief's
Section 5 pipeline: validate → capacity → calendar/phases → weekly levels → for each
week `sessions.build_week` (layout, long run, hard sessions, easy runs, P6) then
`governor.govern_week` (G1–G3, runs last). Key idea: a week is fully determined by its
`WeekSpec` (level, type, flags), so every change rebuilds from the spec and re-governs
in order (`_rebuild_from`). Component 3 changes therefore live on the spec
(`hard_stripped`, `c3_rules`, `c3_notes`) so they survive rebuilds. The Component 3
hooks (`scale_week`, `cap_week_level`, `advance_progression`, `regovern_from`,
`strip_hard_sessions`, `make_recovery_week`) each return a new plan and accept an
optional `load_history` (govern against actual loads) and `intensity_first`.
Every week and session carries a `rule_trace`.

**Component 3 (`components/component3/`).** `engine._process_week` follows the brief's
Section 5 order: daily R2 break check → M1–M9 measures → R1–R3 overrides (first match)
→ K1–K4 controller → U1 → N1–N2 notes → F phase rules → H2 re-govern → record.
Essentials that span files:
- Adherence is measured in **minutes** (B-12); session-RPE load is used only for the
  ACWR history. The history (H1) is the runner's **actual** weekly loads in
  `ControllerState.history`, padded with Component 2's baseline; every processed week
  re-governs all future weeks against it (B-20).
- Component 3 never writes sessions: every change goes through a Component 2 hook.
- Controller modes in `config.CONTROLLER_MODE`: `open_loop` (baseline), `catch_up`
  (Connor et al. baseline), `adaptive` (the proposed controller; the brief calls it
  "pacu"). Switches `K_GOVERNOR_GUARD` (B-25) and `INTENSITY_FIRST_GOVERNOR` (B-27) can
  turn off behaviours added during the build; git tag `before-e-prime` marks the
  state before B-27.
- R2 re-plans and `resume()` create a new plan version (labels restart, so check-ins
  carry `plan_version`); superseded plans are kept in `ControllerState.plan_versions`.
- `simulation.py` holds the SC1–SC8 log generator, the week-by-week loop and the
  metrics; `scripts/simulate.py` only aggregates and writes reports. The CLI is
  stateless: it replays all logs from the original plan.

**Component 1.** Cleaning rules in `notebooks/01_cleaning.ipynb` (also re-implemented
in `scripts/feature_headroom.py`), shared preprocessing in `src/pipeline.py`. Leakage
columns (`target_finish_time_minutes`, `goal_completion_rate`, `medal_outcome`) must
never be inputs (`docs/06-data-dictionary.md`). Select models on CV MAE only; the test
set is scored once (notebooks 02 and 03 select on CV MAE since 28 Nov 2026).

## Where things are

```
docs/            01 overview, 02 components design, 03 decisions & scope, 04 citations,
                 05 thesis progress, 06 data dictionary, 07 system concerns (examiner Q&A)
dataset/         train.csv, test.csv, clean*.csv (git-ignored; keep the name dataset/)
notebooks/       Component 1: 01 cleaning, 02 training, 03 extended models
src/             pipeline.py, riegel.py; src/component_* are old June prototypes (superseded, untouched)
components/      component2/, component3/, heat/ (Heat Engine)
app/, pacu/      Stage 4 Streamlit prototype and its integration layer (handoff, runner state, labels)
api/, mobile/    Mobile app (D12): FastAPI server over pacu/; Expo app (no logic; node_modules git-ignored)
personas/        P01-P14 Component 2 fixtures (P11 is BELOW_ENTRY_MINIMUM, so 13 are simulated)
tests/           pytest suite; tests/helpers.py has make_inputs() and riegel_times()
scripts/         report, simulation, demo and tuning scripts (above)
reports/         persona_report.md, c3_simulation.md, full_pipeline_current.md,
                 overnight_summary_2026-11-21.md (decisions log for the Component 3 build)
results/, figures/, models/   Component 1 outputs
ASSUMPTIONS.md   every own-design item (A-n, P-n, B-n) with code locations
README.md        how to run each component, inputs/outputs, rule families
```

## Current status

- **Active chapter:** Chapter 3 (Research Methodology); it must be brought in line
  with the as-built Component 3 (minutes-based adherence B-12, intensity before volume
  B-27, decisions B-26, B-28, B-29, P-1).
- **Chapters 1 & 2:** drafted. Chapter 2 follows the lecturer's structure — Domain
  (2.2), Technique (2.3), Related Works (2.4), 7–10 papers each.
- **Chapter 4:** not started; the evidence exists (`results/tuning_v2_report.md`,
  `results/feature_headroom.md`, `reports/persona_report.md`,
  `reports/c3_simulation.md`, `reports/full_pipeline_current.md`).

### Open items
1. Reconcile the 4-week ACWR window: Component 2 tags it OWN DESIGN (A-42), Component 3
   tags it LIT Smyth et al. (2022) (a secondary citation of Barros/Bowen).
2. Citation cleanup: verify Gabbett (2016) for the ACWR 1.5 figure against the primary
   paper; Connor, Beato & O'Neill (2022) is verified (team-sport context).
3. Thesis and citation fixes from the 27 Nov 2026 audit: listed in `docs/05-thesis-progress.md`
   (full findings in `reports/audit/audit-2026-11-27.md`). The system findings were fixed 28 Nov 2026.

Full task list and open questions: `docs/05-thesis-progress.md`.
