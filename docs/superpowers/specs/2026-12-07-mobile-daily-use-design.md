# PACU mobile app: daily-use screens, daily logging and heat (design)

Date: 7 Dec 2026. Status: **draft for Naji's approval.** Builds on D12
(`2026-11-29-mobile-app-design.md`). Proposed decision ID: **D13**.
Screens: design canvas "PACU mobile — new screens draft" (https://claude.ai/artifact/RUQ6uXyauL3YAPBpcgPbkg),
files in `docs/mockups/2026-12-06-app-redesign/project/`. Naji approved the screens on 7 Dec 2026.

**When:** Phase 2 (10 Dec 2026 to the exhibition on 3 Jan 2027). Nothing here is built before the
9 Dec report presentation; 8 Dec stays a no-code rehearsal day (docs/05).

## 1. Intent and why

Phase 1 copied the five Stage 4 steps (Predict, Set up, Plan, Week, Adapt) as five tabs. That
suits a new runner, but a runner who already has a plan opens the app to see today's run, and
the steps get in the way. Naji's points (6 Dec 2026):

- Predict and Set up are onboarding: run them on first open and from Settings, not as tabs.
- Existing runners need a dashboard for the session of the day.
- The Plan tab is crammed and wordy; it needs charts, and the paces need to stand out.
- Runners should log daily, with a weekly option kept.
- Adapt needs a day-by-day view next to the weekly one.
- The Heat Engine is missing from the phone (it was Phase 2 in docs/05; Streamlit still has it).

## 2. Goals

1. Tabs become **Today / Plan / Log / Adapt**. Predict and Set up move to a first-open onboarding
   flow (Predict → Set up → Heat, the last one skippable) and to Settings ("Redo prediction",
   "Rebuild plan").
2. **Today**: today's run with its main pace in large type, the session's steps as a zone-coloured
   bar, a one-line heat summary, "Log today's run", the week's minutes and days, the five paces,
   the next runs, race countdown and predicted time.
3. **Session detail**: each step with plan pace and heat-adjusted pace, the heat level and WBGT,
   WBGT by hour with the cooler start time (W9), the options (W10 at L4+), treadmill (W11), level
   legend, "advice only" line and the Open-Meteo attribution.
4. **Plan**: weekly-km bar chart (current plan, what was run, weeks eased by PACU, phases), the
   chosen week's sessions as cards, a paces table with zone colours.
5. **Log**: Day mode (default) saves one run at a time; Week mode is the Phase 1 week form, pre-filled
   with the runs already saved. The Sunday check-in (three recovery questions, pain) closes the week.
6. **Adapt**: Days view (per-session planned vs run minutes, RPE against the session's target, pace,
   saved weather, then the week's record) and Weeks view (planned vs run minutes chart, record cards).
7. **Heat in the app**: home city and usual start time in Settings and onboarding; advice on Today
   and Session detail; weather saved with each run (W12) as today in Streamlit.
8. Gresini retro look only (`src/theme.ts`, `src/ui.tsx`).

## 3. Non-goals (scope cuts, named)

- **No daily plan adaptation.** Component 3 still decides once per week and changes only next week.
  Daily logging is an input change only. Chapter 3 must say this.
- **No weather correction by the runner (decided 7 Dec 2026).** Saved weather is Open-Meteo model
  data for a grid cell, not a measurement at the runner's spot. A forecast that missed rain makes the
  advice over-cautious for that day; it never changes adherence or the plan (W12 changes only the
  weather field; W13 adds a note only). The runner's RPE is the record of how the run felt.
  Thesis wording: state this as a limitation.
- The `/v2` timing-sheet layout is frozen (kept, not extended). Streamlit stays the frozen fallback.
- Everything D12 already lists as out of scope (accounts, hosting, APK, watch import, offline).

## 4. Anti-goals

- Any rule, threshold or calculation in the phone. Display arithmetic (an average pace, a percentage)
  lives in `pacu/views.py`, like `compliance_text` today.
- Any change to Component 2 output (CLAUDE.md rule 6) or to a Component 3 / Heat Engine rule.
- Day-level labels that look like rules but are not ("short", "too hard"). The mockup's SHORT/HARD
  tags are dropped; the Days view shows numbers and the target range from the plan, and the rule
  labels only where a rule fired for that week.
- Claiming the plan "adapts every day".

## 5. Constraints

- `pacu/views.py` and `pacu/entries.py` stay the only places that shape data for the phone.
- Heat level colours and labels come from the server (`components/heat/config.py`), not the phone.
- The demo clock has no time of day. Days move one at a time; a week cannot be passed without its
  check-in (see 7.2).
- Weather default stays `replay` (demo dates get real past weather, labelled "replayed from <date>").

## 6. Approaches considered: where a daily log lives

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | Each saved run goes straight into the runner's `logs`, replacing an earlier save for the same session. The week closes when the check-in is sent. | One store; the existing replay sees every run, so the R2 break check (no run for 7 days) works off real dates. Runs stay editable until the week closes because the replay is stateless. |
| B | Saved runs kept as drafts in a separate list and pushed into `logs` at week close. | Two stores to keep in step, and the R2 check would not see drafts, so a runner who logs daily could still trigger a "break" mid-week. |
| C | Drafts kept on the phone (AsyncStorage). | Puts state on the phone (against D12), lost on reinstall, invisible to the server. |

Why A: the engine already replays all logs up to the clock date, and Component 3 processes a week
only when the clock passes its end (`engine.run_weekly_update`), so mid-week logs are inert except
for the R2 check, which is the brief's intended daily behaviour.

## 7. Design

### 7.1 Runner (`pacu/runner.py`)

- `save_day_log(res, log)`: `validate_log`; the date must be inside the current week and not after
  the clock; a run with the same planned session ref replaces the earlier one. An extra (unplanned)
  run is always added; to change or drop one, the runner uses Week mode, which rewrites the week. Runs `update()`, rolls back
  on `ValueError`, as `submit_week` does. With heat on, W12 `heat.attach` runs at save.
- `next_day()`: clock + 1 day. Refused (ValueError → 409) when the next day would be past the current
  week's end and that week has no check-in yet: "Send the Sunday check-in to close week N first."
- `submit_week(...)`: before adding the week's logs, remove any saved logs dated inside that week,
  so day mode and week mode cannot double a run. Everything else unchanged.
- Note for testing and Chapter 4: with the clock moving one day at a time, R2 can now fire inside a
  week (7 days with no run). Same rule, reached earlier than with the weekly clock.

### 7.2 API (`api/main.py`, `api/schemas.py`)

| Route | Does |
|---|---|
| `GET /runners/{slug}/today` | `today_view`: today's session(s) with segments and paces, week progress (planned and logged minutes per day), the five paces, next two runs, race date, days left, predicted time, heat summary for today's run if heat is on. |
| `POST /runners/{slug}/day` | Save or replace one run (`DayIn`: ref or extra, done, minutes, km, rpe, start_time, indoor). Returns `today_view`. |
| `POST /runners/{slug}/next-day` | Demo clock + 1 day (409 as in 7.1). |
| `GET /runners/{slug}/heat?indoor=ref,...` | `heat_view`: per run of the current week inside the 7-day window, `HeatAdvice.to_dict()` plus level label and colour, plus WBGT for each allowed start hour of that day (W9 hours 05:00 to 21:00) for the hour chart. 503 on `WeatherUnavailable`. (As built, 7 Dec 2026: falls back to W2 effort advice, 200; only PUT /heat gives 503.) |
| `PUT /runners/{slug}/heat` | `{city, usual_run_time}` → `heat.set_home`; `{city: null}` turns heat off. 503 if the city cannot be found. |
| `POST /runners/{slug}/week` | Unchanged contract; now replaces that week's saved runs (7.1). (As built, 7 Dec 2026: planned runs keep the start time and treadmill flag saved by day; extra runs saved by day are kept.) |
| `POST /runners/{slug}/close-week` | (Added 7 Dec 2026, final review.) The check-in alone; the runs saved by day stay as they are and an unlogged planned run counts as missed. Same reply as `POST /week`. Refused while paused. Optional `week_start` makes a repeated request a 409 instead of closing the next week. |
| `GET /runners/{slug}/adjustments` | Adds `days`: per processed week, per planned session: planned minutes and km, target RPE, status, run minutes, km, RPE, average pace text, saved weather (level, WBGT mean, source, replayed_from); extra runs; the week's record. |
| `GET /runners/{slug}/plan` | Adds per week `eased` (Component 3 changed it) for the chart dot; `km_series.ran` already exists. |

The treadmill switch on Session detail is a display toggle sent as `indoor=`; the treadmill box in
the day log sets `SessionLog.indoor` (W11, W12).

### 7.3 Phone (`mobile/src/app/`)

- `(tabs)/_layout.tsx`: four tabs, Today (`index`), Plan, Log, Adapt, with icons instead of step numbers.
- `(tabs)/index.tsx` becomes Today; `plan.tsx` rewritten (chart, session cards, paces);
  `log.tsx` new (Day / Week switch; Week reuses the current `week.tsx` form); `adapt.tsx` gains
  Days / Weeks; `session/[ref].tsx` new.
- `onboarding/predict.tsx`, `onboarding/setup.tsx` (the current Predict and Set up screens, moved),
  `onboarding/heat.tsx` (new, skippable). The root layout sends a runner without a prediction or plan
  into onboarding; Settings links to the same screens.
- `settings.tsx`: heat card, "Log tab opens on" (phone preference only, AsyncStorage), Redo
  prediction, Rebuild plan (with the existing replace warning), demo clock "Next day", theme, server.
- New UI pieces in `src/ui.tsx`: KmChart, MinutesChart (plain Views, no chart library), PaceTiles,
  StepBar, HeatChip, HourStrip.

## 8. Testing

- pytest: `today_view`, `heat_view`, day-level adjustments rows; `save_day_log` replace and rollback;
  `next_day` guard; `submit_week` does not double runs saved by day; an R2 break reached by daily
  clock moves; heat routes with the fixture provider; Component 2 byte-identical test still passes.
- Report scripts re-run with no diff in `reports/` (no component code changes).
- `npx tsc --noEmit`; web build (`pacu-web`, port 8082) checked in the browser; then the phone.

## 9. Thesis knock-ons

- Chapter 3: interface section (tabs, onboarding, daily logging as input-only), heat in the app,
  weather as model data (limitation). New screenshots replace the Phase 1 ones.
- `docs/03-decisions-and-scope.md`: add D13 (this design) once approved.

## 10. Left to the builder

Exact copy, component split, loading and error states (same patterns as Phase 1), chart sizing.
