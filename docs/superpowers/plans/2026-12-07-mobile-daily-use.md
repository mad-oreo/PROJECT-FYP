# Mobile daily-use screens, daily logging and heat: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the Phase 1 five-step phone app into a daily-use app (Today / Plan / Log / Adapt, onboarding for Predict and Set up), add daily logging, a day-level Adapt view and the Heat Engine, without changing any component rule.

**Architecture:** New runner methods (`pacu/runner.py`) and views (`pacu/views.py`, `pacu/heat.py`) shape engine output; thin FastAPI routes expose them; the Expo app (Gresini look, `mobile/src/theme.ts`, `mobile/src/ui.tsx`) only displays and collects. Daily logs go straight into the runner's `logs` (spec section 6, approach A).

**Tech Stack:** Python 3.12 (Anaconda), FastAPI, pytest; Expo SDK 58, React Native 0.88, expo-router, TypeScript.

**Spec:** `docs/superpowers/specs/2026-12-07-mobile-daily-use-design.md`. Visual reference: the mockups in `docs/mockups/2026-12-06-app-redesign/project/*.dc.html` (open them as HTML; numbers in them are sample data).

## Global Constraints

- Python: `"/c/Users/Ahmad Naji/anaconda3/python.exe" -m pytest -q ...` from the project root (Git Bash). Not the PATH python.
- No rule, threshold or calculation in `mobile/`. Display arithmetic (average pace, percentages, text) is done in `pacu/views.py`.
- Never change Component 1/2/3 or Heat Engine code (`components/`, `src/`). `tests/test_c3_api.py::test_persona_output_unchanged_without_c3` must pass.
- No number hard-coded outside a config: heat level labels/colours/bounds come from `components/heat/config.py` (`LEVEL_LABELS`, `LEVEL_COLOURS`, `LEVEL_BOUNDS`, `ALLOWED_RUN_HOURS`, `ATTRIBUTION`), RPE ranges from `components/component2/config.py` `ZONE_RPE_RANGE`.
- A failed request leaves the runner file byte-identical (save only after the engine call succeeds; runner methods roll back on `ValueError`).
- Gresini look only. Do not edit `mobile/src/app/v2/` or `mobile/src/v2/` except to keep them compiling. Do not edit `app/streamlit_app.py`.
- Red (`palette.red`/`cta`) is for the main action and selected state only, never a warning (theme.ts rule 1).
- Weather is model data only: no "weather was different" input anywhere (spec section 3).
- No SHORT/HARD style day tags; the Days view shows numbers, the target RPE range, and rule labels only from the week's record.
- Copy: plain English, short. Never say the plan adapts daily.
- Commit after each task on branch `mobile-daily-use`, message ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Bash heredocs with apostrophes fail here: write the commit message to a file and use `git commit -F`.

## Review Focus

1. A run dated after the demo clock, or outside the current week → 400, runner file unchanged (Task 1, Task 4).
2. The same session saved twice by day, then the week submitted in Week mode → one log per session, minutes counted once (Task 1).
3. "Next day" on the last day of a week without the check-in → 409 with the close-the-week message, clock unchanged (Task 1, Task 4).
4. Heat on but weather unavailable → `/today` still loads (it never fetches weather), `/heat` returns 503, the phone shows a notice and the rest of the screen works (Task 3, Task 4, Task 7).
5. Paused plan (R1) → saving a day run is refused with the paused message; `/today` returns `status: "paused"` with the message (Task 1, Task 2).

---

### Task 1: Runner day logging and the day clock

**Files:**
- Modify: `pacu/runner.py` (class `Runner`)
- Test: `tests/test_daily_log.py` (new)

**Interfaces:**
- Produces:
  - `Runner.save_day_log(self, res: UpdateResult, log: SessionLog) -> UpdateResult`
  - `Runner.next_day(self, res: UpdateResult) -> UpdateResult`
  - `Runner.submit_week(...)` unchanged signature; now drops saved logs dated inside that week before adding.
  - `CLOSE_WEEK_FIRST = "Send the Sunday check-in to close week {label} first."` (module constant, formatted with the week label)
  - `PAUSED_NO_LOG = "The plan is paused: there is nothing to log until you resume."`

- [ ] **Step 1: Write the failing tests** in `tests/test_daily_log.py`, building the runner like `tests/test_api.py::make_runner` (P03 plan, clock = first day):
  - `test_save_day_log_adds_and_replaces`: save the first run of week 1 done 30 min, then again 40 min → exactly one log with that ref, minutes 40.
  - `test_save_day_log_rejects_future_date`: a log dated after `r.today_date` → `ValueError`; `r.logs` unchanged.
  - `test_save_day_log_rejects_other_week`: a log dated in week 2 while week 1 is current → `ValueError`.
  - `test_save_day_log_invalid_rpe_rolls_back`: rpe 11 → `ValueError`, `r.logs == []`.
  - `test_next_day_moves_one_day_and_stops_at_week_end`: call `next_day` until `today == week.end_date`; one more call raises `ValueError` whose text equals `CLOSE_WEEK_FIRST.format(label=week.label)`; `r.today` unchanged after the failed call.
  - `test_submit_week_replaces_day_logs`: save two runs by day, then `submit_week` with a full week of entries → the week's logs equal the submitted ones only (no duplicates), and `r.today == week.end_date + 1 day`.
  - `test_day_log_refused_while_paused`: drive the runner into R1 pause (two weeks with `pain=True`, as `tests/test_api.py` does for the pause path) → `save_day_log` raises `ValueError(PAUSED_NO_LOG)`.
  - `test_r2_break_reached_by_daily_clock`: no logs, call `next_day` across the week and submit the empty week each Sunday with all sessions skipped until an R2 record appears; assert a record with `"R2"` in `rules_fired` exists. (Same rule, reached by day moves; spec 7.1.)

- [ ] **Step 2: Run** `"/c/Users/Ahmad Naji/anaconda3/python.exe" -m pytest -q tests/test_daily_log.py` → FAIL (methods missing).

- [ ] **Step 3: Implement** in `pacu/runner.py`:
  - `save_day_log`: `week = current_week(res)`; if `is_paused(res)` → `ValueError(PAUSED_NO_LOG)`; if `week is None` → `ValueError("No week left to log.")`; `validate_log(log, c3config)`; require `week.start_date <= log.date <= min(week.end_date, self.today_date)` else `ValueError(f"Log date {log.date} is outside week {week.label} or after today")`; remove existing entries in `self.logs` with the same non-None `planned_session_ref`; append `logs_to_list([log])`; `return self.update()`; on `ValueError` restore the old `self.logs` and re-raise (same pattern as `submit_week`).
  - `next_day`: `w = current_week(res)`; `new = self.today_date + 1 day`; if `w is not None and new > w.end_date` → `ValueError(CLOSE_WEEK_FIRST.format(label=w.label))`; set `self.today`; return `self.update()` (roll back on `ValueError`).
  - `submit_week`: before `self.logs += ...`, keep only stored logs whose date is outside `[week.start_date, week.end_date]`.

- [ ] **Step 4: Run** the new file, then `tests/test_pacu.py tests/test_api.py` → all PASS.

- [ ] **Step 5: Commit** `pacu/runner.py tests/test_daily_log.py` — "Daily log: save_day_log, next_day, week submit replaces day logs".

### Task 2: Views for Today, saved runs and the Adapt day rows

**Files:**
- Modify: `pacu/views.py`
- Test: `tests/test_views.py`

**Interfaces:**
- Consumes: Task 1 runner methods (tests only).
- Produces:
  - `today_view(r: Runner, res: UpdateResult) -> dict` with keys exactly: `status` ("active" | "paused" | "finished"), `message` (str | None, reuse `PAUSED_MESSAGE` / `FINISHED_MESSAGE`), `today` (ISO), `week` (`_week_card(w)` plus `logged_min: float`) or None, `days` (7 items Mon–Sun of the current week: `{date, dow (3 letters), is_today, session: {ref, title, zone, planned_min} | None, logged: {done: bool, minutes: float | None} | None}`), `today_sessions` (list of `_session_detail(w, s)`), `next_runs` (up to 2 runs after today across the plan: `{ref, date, dow, title, zone, planned_min, main_pace}`), `paces` (same list as `plan_view["paces"]`), `race` (`{name, date, days_left: int, predicted_time: str, race_pace: str}`; predicted time = `plan.context.paces.race * c2config.DISTANCE_KM[target]` formatted with `fmt_time`), `heat_on` (bool), `home_city`.
  - `_session_detail(w: Week, s) -> dict`: `{ref, date, dow, title, zone, minutes, km, target_rpe, rpe_range: [lo, hi] (from ZONE_RPE_RANGE[s.main_zone]), main_pace (fmt_pace of the main segment's pace), segments: [{kind, minutes, km, zone, pace}]}`.
  - `week_view(...)` sessions gain `saved: {done, minutes, km, rpe, start_time, indoor} | None` (the stored log for that ref).
  - `adjustments_view(res: UpdateResult, logs: Sequence[SessionLog] = ()) -> dict` gains key `days`: list, newest week first, one item per record of the current plan version: `{week_label, start_date, end_date, record: record_view(rec), rows: [...], extras: [...]}`; a row: `{ref, date, dow, title, zone, planned_min, planned_km, rpe_range, status ("done"|"skipped"|"missing"), minutes, km, rpe, pace_text ("m:ss/km" from minutes/km, None if km is 0 or missing), weather: {level, label, colour, wbgt_mean, source, replayed_from} | None}`; an extra: the same fields from the log with `title "Extra run"`, `ref None`. Records of older plan versions get no `days` entry.

- [ ] **Step 1: Write failing tests** in `tests/test_views.py`:
  - `test_today_view_keys_and_week`: P03 runner on its first day → `set(v) == {...the keys above...}`, `len(v["days"]) == 7`, exactly one `is_today`, `v["race"]["days_left"] == (race_date - today).days`.
  - `test_today_view_session_detail_segments`: on a day with a hard session, `today_sessions[0]["segments"]` sums to the session minutes (±1) and `rpe_range == list(ZONE_RPE_RANGE[zone])`.
  - `test_today_view_logged_minutes_after_day_log`: after `save_day_log` of 30 min, `week.logged_min == 30` and that day's `logged == {"done": True, "minutes": 30}`.
  - `test_today_view_paused`: paused runner → `status == "paused"`, `message == PAUSED_MESSAGE`.
  - `test_week_view_saved_prefill`: after a day log, the matching session has `saved["minutes"] == 30`; others `None`.
  - `test_adjustments_days_rows`: submit one week with one session skipped → `days[0]["rows"]` has one `"skipped"` row, the others `"done"` with `pace_text` matching `fmt_pace(minutes*60/km)`; `days[0]["record"]["week_label"] == "1"`.
  - `test_adjustments_view_default_logs_unchanged`: `adjustments_view(res)` without logs still has the old keys and `days` rows with status `"missing"` (keeps Streamlit and old callers working).

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** the views. Weather fields come from the log's `weather` dict (W12 snapshot keys `level`, `wbgt_mean`, `source`, `replayed_from`); label and colour from `H.LEVEL_LABELS` / `H.LEVEL_COLOURS`; `None` when the log has no weather or `{"unavailable": True}`.
- [ ] **Step 4: Run** `tests/test_views.py tests/test_api.py` → PASS.
- [ ] **Step 5: Commit** — "Views: today_view, saved prefill, Adapt day rows".

### Task 3: Heat glue and heat view

**Files:**
- Modify: `pacu/heat.py`, `pacu/views.py`
- Test: `tests/test_heat_views.py` (new; never touches the network)

**Interfaces:**
- Produces:
  - `heat.clear_home(runner: Runner) -> None` (home city, lat, lon, baseline → None).
  - `heat.hourly_wbgt(runner: Runner, prov: WeatherProvider, day: date) -> list[dict]`: one `{hour: "HH:00", wbgt: float, level: int}` per hour in `H.ALLOWED_RUN_HOURS` (inclusive), from `add_wbgt(prov.series(loc, day, day))`; `[]` when heat is off; lets `WeatherUnavailable` propagate.
  - `views.heat_view(r: Runner, res: UpdateResult, prov, indoor_refs: frozenset[str] = frozenset()) -> dict` with keys: `on`, `city`, `usual_run_time`, `baseline_wbgt`, `attribution` (`H.ATTRIBUTION`), `levels` (5 items `{level, label, colour, lower, upper}` from `LEVEL_BOUNDS`, `None` for open ends), `sessions` (per entry of `heat.week_advice(...)` for the current week: `{ref, date, treadmill: bool, advice: HeatAdvice.to_dict() | None, level_label, colour, pace_original, pace_adjusted, paces_adjusted: {zone: "m:ss"}, best_start, hours: hourly_wbgt(...) or [] if unavailable}`). Heat off → `{"on": False, ...}` with empty `sessions` and `levels` still filled.

- [ ] **Step 1: Write failing tests** with a stub provider class whose `series(loc, start, end)` returns a fixed `WeatherSeries` (copy the `hours_for`/`series_for` helpers from `tests/test_heat.py`), runner with `home_lat/home_lon` set directly (no geocode):
  - `test_hourly_wbgt_covers_allowed_hours`: length `== ALLOWED_RUN_HOURS[1] - ALLOWED_RUN_HOURS[0] + 1`, levels match `heat_level(wbgt)`.
  - `test_heat_view_off`: no home → `on is False`, `sessions == []`, `len(levels) == 5`.
  - `test_heat_view_session_fields`: heat on, clock on a run day → that ref present, `colour == H.LEVEL_COLOURS[advice["heat_level"]]`, `hours` non-empty.
  - `test_heat_view_treadmill`: ref in `indoor_refs` → `treadmill is True`, `advice is None`.
  - `test_heat_view_hours_empty_when_unavailable`: provider whose `series` raises `WeatherUnavailable` → view still returns (advice falls back per W2) and every `hours == []`.
  - `test_clear_home_turns_heat_off`.
- [ ] **Step 2: Run** → FAIL.  **Step 3: Implement.**  **Step 4: Run** new file + `tests/test_heat.py` → PASS.
- [ ] **Step 5: Commit** — "Heat: hourly WBGT, clear_home, heat_view".

### Task 4: API routes

**Files:**
- Modify: `api/main.py`, `api/schemas.py`, `pacu/entries.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: Tasks 1–3.
- Produces (routes, all JSON):
  - `GET /runners/{slug}/today` → `today_view`.
  - `POST /runners/{slug}/day` body `DayIn {ref: Optional[str], date: Optional[str], done: StrictBool, minutes: Optional[Finite], km: Optional[Finite], rpe: Optional[int], start_time: Optional[str] ("HH:MM"), indoor: bool = False}` → `today_view`. `ref` None means an extra run and needs `date`. Built by `entries.log_from_day_entry(week: Week, e: dict) -> SessionLog` (date from the ref as `logs_from_entries` does; extra uses `date`; `start_time` parsed with `time.fromisoformat`; `ValueError` naming the bad field). With `r.heat_on`, run `heat.attach(r, [log], store.heat_provider())` before `save_day_log`. `ValueError` → 400.
  - `POST /runners/{slug}/next-day` → `today_view`; `ValueError` → **409**.
  - `GET /runners/{slug}/heat?indoor=ref1,ref2` → `heat_view`; save the runner only if `r.heat_baseline` changed.
  - `PUT /runners/{slug}/heat` body `HeatIn {city: Optional[str], usual_run_time: str = "06:30"}` (validate `HH:MM`) → `runner_view`; `city` None or blank → `heat.clear_home`; else `heat.set_home` (its `WeatherUnavailable` → the existing 503 handler, file unchanged).
  - `GET /runners/{slug}/adjustments` → `adjustments_view(res, logs_from_list(r.logs))`.
  - CORS `allow_methods` gains `"PUT"`.
- [ ] **Step 1: Write failing tests** (monkeypatch `heat.provider` with the Task 3 stub and `pacu.heat.geocode` with a function returning `Location("Kuala Lumpur", 3.1, 101.7)`; check the `Location` constructor in `components/heat/models.py`):
  - `test_today_route`, `test_day_route_saves_and_replaces`, `test_day_route_future_date_400_file_unchanged` (compare file bytes before/after), `test_next_day_409_at_week_end_file_unchanged`, `test_heat_put_then_get`, `test_heat_put_null_turns_off`, `test_heat_put_unknown_city_503_file_unchanged` (geocode raises `WeatherUnavailable`), `test_heat_get_off_is_200`, `test_adjustments_has_days`, `test_cors_allows_put`.
- [ ] **Step 2–4:** run → FAIL, implement, run `tests/test_api.py tests/test_daily_log.py tests/test_views.py tests/test_heat_views.py` → PASS.
- [ ] **Step 5: Commit** — "API: today, day, next-day, heat routes".

### Task 5: Phone types, API client and display pieces

**Files:**
- Modify: `mobile/src/types.ts`, `mobile/src/api.ts`
- Create: `mobile/src/charts.tsx`, `mobile/src/heat.tsx`

**Interfaces:**
- Consumes: Task 4 JSON shapes (copy key names exactly).
- Produces:
  - Types `TodayView`, `SessionDetail`, `DayCell`, `NextRun`, `RaceInfo`, `DayBody`, `HeatView`, `HeatSession`, `HeatLevel`, `HourWbgt`, `HeatBody`, `AdjustDay`, `AdjustRow`; `WeekView` sessions gain `saved`; `Adjustments` gains `days: AdjustDay[]`.
  - `api.ts`: `getToday(slug)`, `postDay(slug, body: DayBody)`, `nextDay(slug)`, `getHeat(slug, indoor: string[] = [])`, `putHeat(slug, body: HeatBody)`; `request` must accept `"PUT"`.
  - `charts.tsx`: `KmChart({weeks, ran, currentIndex})`, `MinutesChart({series})` (planned vs ran pairs), `StepBar({segments})` (zone-coloured bar via `zoneColors`), `PaceTiles({paces, highlightZone})`. Plain `View`s, no chart library, each with an `accessibilityLabel` summarising the data.
  - `heat.tsx`: `HeatChip({level, label, colour})` (colour square + text in ink, never colour alone), `HourStrip({hours, best})`, `HeatLegend({levels})`. Colours always from the API.
- [ ] **Step 1:** implement; **Step 2:** `cd mobile && npx tsc --noEmit` → exit 0. **Step 3: Commit** — "Mobile: types, API client, charts and heat pieces".

### Task 6: Navigation, onboarding and Settings

**Files:**
- Modify: `mobile/src/app/(tabs)/_layout.tsx`, `mobile/src/app/_layout.tsx`, `mobile/src/app/settings.tsx`
- Move: `mobile/src/app/(tabs)/index.tsx` → `mobile/src/app/onboarding/predict.tsx`; `(tabs)/setup.tsx` → `onboarding/setup.tsx`; `(tabs)/week.tsx` form → `mobile/src/WeekForm.tsx` (component, used by Task 9)
- Create: `mobile/src/app/onboarding/heat.tsx`, `mobile/src/app/onboarding/_layout.tsx`, placeholder `(tabs)/index.tsx` (Today, filled in Task 7), `(tabs)/log.tsx` (Task 9)

**Interfaces:**
- Produces: routes `/` (Today), `/plan`, `/log`, `/adapt`, `/session/[ref]` (Task 7), `/onboarding/predict`, `/onboarding/setup`, `/onboarding/heat`, `/settings`. Phone preference `pacu.logMode` in AsyncStorage (`"day"` default | `"week"`), read/written through a `useLogMode()` hook in `mobile/src/session.tsx`.
- Tabs: Today, Plan, Log, Adapt with small icons (see `docs/mockups/.../Main.dc.html` nav) instead of step numbers.
- Onboarding: Today redirects a runner with no prediction to `/onboarding/predict`, with no plan to `/onboarding/setup`; after a successful plan build, Setup goes to `/onboarding/heat`; Heat has Save and "Skip for now", both end at `/`.
- Settings (match `Settings.dc.html`): heat card (city, usual start time, Save → `putHeat`; switch off → `putHeat({city: null})`; 503 text shown as a notice), "Log tab opens on" Day/Week, "Redo prediction" → `/onboarding/predict`, "Rebuild plan" → `/onboarding/setup` with the existing replace warning, demo clock line with "Next day" (`nextDay`; a 409 message shown as a notice), the existing runner/server/theme/layout controls kept.
- [ ] **Step 1:** implement; **Step 2:** `npx tsc --noEmit` → 0; the v2 layout still compiles. **Step 3: Commit** — "Mobile: four tabs, onboarding flow, settings with heat and log mode".

### Task 7: Today and Session detail

**Files:**
- Modify: `mobile/src/app/(tabs)/index.tsx`
- Create: `mobile/src/app/session/[ref].tsx`

Match `Main.dc.html` and `Session.dc.html`. Today loads `getToday`; if `heat_on`, also `getHeat` (its failure shows a small notice in the heat row only). Main pace = `today_sessions[0].main_pace` in display type; `StepBar`; heat row (chip, adjusted main pace, best start) links to `/session/[ref]`; "Log today's run" (main button) → `/log`; week card (logged/planned minutes, 7 day cells); `PaceTiles` with today's zone highlighted; next runs with heat chips where `/heat` has them; race card. Rest day: a "Rest day" card instead of the session. Paused/finished: the message and (paused) the existing Resume action.
Session detail: steps table (plan pace vs heat pace from `paces_adjusted`, falling back to plan pace when heat is off), heat card (`HeatChip`, WBGT mean/max, baseline sentence from `advice.user_message`, `HourStrip`, best start, `swap_options` as buttons only when present, treadmill toggle → refetch with `indoor`), `HeatLegend`, "Advice only" line and attribution.
- [ ] `npx tsc --noEmit` → 0; **Commit** — "Mobile: Today dashboard and session detail with heat".

### Task 8: Plan

**Files:** Modify `mobile/src/app/(tabs)/plan.tsx`. Match `Plan.dc.html`: `KmChart` (current km, ran km from `km_series.ran`, dot on weeks with `c3_changes`, phase band from `pacu_phase`, current week red); tap a bar to pick the week; the week's sessions as `SessionCard`s with pace and `ZonePill`; one-line note when the week was changed (first `c3_changes` label); paces table (`plan.paces`) with zone colours. Remove the long rule-trace text from the main view (keep it behind a "Details" toggle per session).
- [ ] `npx tsc --noEmit` → 0; **Commit** — "Mobile: visual plan and paces".

### Task 9: Log (Day / Week)

**Files:** Modify `mobile/src/app/(tabs)/log.tsx`, `mobile/src/WeekForm.tsx`. Match `LogDay.dc.html` and `LogWeek.dc.html`. Opens on `useLogMode()`. Day: day strip from `today.days` (tap a past/today run day of this week to edit it), planned card, Yes/No, minutes, km, start time, RPE 1–10 with the target range marked, treadmill, the heat line after saving (from the returned log's weather via `today`/`week`), "Save <weekday>'s run" → `postDay`, "+ Add a run that wasn't in the plan" (date picker limited to this week up to today). Week: `WeekForm` pre-filled from `week.sessions[].saved`, check-in (questions from `meta`), pain, "Close week N, set week N+1" → existing `postWeek`; shows the submitted record card as now. Paused: the existing rest-week flow.
- [ ] `npx tsc --noEmit` → 0; **Commit** — "Mobile: daily and weekly logging".

### Task 10: Adapt (Days / Weeks)

**Files:** Modify `mobile/src/app/(tabs)/adapt.tsx`. Match `AdaptDays.dc.html` and `AdaptWeeks.dc.html` minus the SHORT/HARD tags. Days: week picker over `adjustments.days`, per row planned vs run minute bar, `RPE x · aim lo-hi`, km and `pace_text`, `HeatChip` from row weather (with "replayed from" when set), extras, then the week's record card (action name, km change text, message, rule label pills). Weeks: `MinutesChart` from `minutes_series`, the existing record cards (newest first), the minutes note.
- [ ] `npx tsc --noEmit` → 0; **Commit** — "Mobile: Adapt day and week views".

### Task 11: Docs and full verification

**Files:** `docs/03-decisions-and-scope.md` (add D13: this design, approved 7 Dec 2026, weather model-only, daily log input-only), `docs/05-thesis-progress.md` (Phase 2 items done/updated), `docs/mobile-demo-checklist.md` (new screens, Next day, heat), `CLAUDE.md` (mobile paragraph: four tabs, onboarding, daily log, heat routes; test count).
- [ ] Full suite: `"/c/Users/Ahmad Naji/anaconda3/python.exe" -m pytest -q` → all pass (note the count).
- [ ] Report scripts unchanged: run `scripts/persona_report.py`, `scripts/full_pipeline_demo.py --tag current`, `scripts/heat_evaluation.py`; `git status --short reports/` empty. (`simulate.py` too if time allows, ~3 min.)
- [ ] `cd mobile && npx tsc --noEmit` → 0.
- [ ] **Commit** — "Docs: D13 daily-use app, checklist and status".
