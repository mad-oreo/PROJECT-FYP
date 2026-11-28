# PACU mobile app — design

Date: 29 Nov 2026. Status: **approved by Naji, 29 Nov 2026 (v2: dates and Android added).** Proposed decision ID: **D12**
(replaces the UI choice in D10, keeps the rest of D10's out-of-scope list).

## 1. Intent and why

Replace the Stage 4 Streamlit screens with a real mobile app that a runner uses on their
phone: predict race times, build a plan, log each week, see how the plan adapted.

Why (confirmed by Naji, 29 Nov 2026): the proposal's Objective iii promises a "mobile
application prototype", and the audit (RPT-13) flagged the Streamlit web app as not meeting
it. A phone app meets the objective as written and gives the lecturer and examiner a real
phone demo. The original HTML mockups (`..\Predict Input.dc.html` etc.) were already
phone-shaped, so this also brings the build in line with the Chapter 3 target interface.

Dates: **report presentation 9 Dec 2026**, where the lecturer and examiner want to see the
app demo. Further improvement is allowed until the **exhibition on 3 Jan 2027**. Target
phone: **Android**, running Expo Go.

## 2. Goals

1. An Expo (React Native, TypeScript) app with the same five steps as Stage 4: Prediction,
   Plan setup, Training plan, This week, Adjustments, plus a runner picker and the demo clock.
2. A thin FastAPI server that wraps `pacu/` so the phone gets every number from the real
   Component 1/2/3 and Heat Engine code.
3. The app shows exactly what Streamlit and the CLI would show for the same runner state
   (same prediction, same plan, same adjustments).
4. The Stage 4 "done when" list, on the phone: one runner through every screen, the demo
   clock shows K1 easing, U1 step-forward and the R1 pain path, an end-to-end test passes,
   Component 2 output stays byte-identical, phone screenshots for Chapters 3 and 4.

## 3. Non-goals (still out of scope, from D10)

User accounts or logins, cloud hosting or deployment, an installable APK/IPA build, watch or
Strava import, push notifications, retraining on user data, offline mode, an iOS/Android
store listing.

## 4. Anti-goals (would make this a failure even if it works)

- **Any rule, threshold or calculation in the app.** The app only displays and collects.
  If the app and the CLI could disagree on a number, the design has failed.
- Any change to Component 1/2/3 or Heat Engine behaviour. CLAUDE.md rule 6 holds:
  `tests/test_c3_api.py::test_persona_output_unchanged_without_c3` must still pass and
  `reports/` must regenerate byte for byte.
- Numbers hard-coded in the app (ranges, questions, defaults, typical error). They come
  from the server, which reads `pacu/config.py` and the component configs.
- Reintroducing the mockup claims already fixed in Stage 4 (docs/05): "PaceForge", easy-HR
  slider inputs, "learns over time", adjusting after each run, "key sessions done", watch import.

## 5. Constraints

- Engine stays Python (scikit-learn model in `models/model.joblib`), so the phone calls a
  server. Server runs on Naji's laptop with the Anaconda Python.
- Laptop has Node 24 and npm; no Flutter, Java or Android SDK. Expo Go (free, from the app
  store) runs the app on the phone with no native build tools.
- Phone and laptop must be on the same network. For the viva: laptop hotspot (university
  Wi-Fi often blocks device-to-device traffic). Windows will ask Naji to allow Python
  through the firewall the first time; he does that himself.
- Runner data stays as one JSON file per runner in `app_data/runners/` (git-ignored), via
  `pacu.runner.Runner`. Heat home location is stored as city plus 1-decimal coordinates (E-1).
- No authentication, so the server is for a local network only. Say so in the README.
- Timebox: a demo-ready version by **7 Dec 2026** (two days of buffer before 9 Dec), the
  rest by 3 Jan 2027. See section 10.
- Android only. iOS is not tested.

## 6. Approaches considered

| | What | Trade-off | Picked? |
|---|---|---|---|
| A | Make Streamlit phone-friendly, open it in the phone browser | 1–2 days; but it is still a website, so RPT-13 is only half answered | No |
| **B** | **Expo app on the phone + FastAPI server on the laptop** | 2–3 weeks; meets Objective iii; new language (TypeScript) Naji must be able to defend | **Yes (Naji, 29 Nov 2026)** |
| C | B plus cloud hosting, logins, a database, an APK | 5–8 weeks; real users' health data would need UiTM ethics approval; competes with the thesis | No, future work |

Flutter was not considered further: it needs the Android SDK and Dart, both new, for no gain
over Expo here.

## 7. Design

### 7.1 Layout in the repo

```
api/          FastAPI server: routes only, calls pacu/ (new)
mobile/       Expo app, TypeScript (new; node_modules git-ignored)
pacu/         unchanged in behaviour; gains any helper the API needs that is now inline in Streamlit
app/          Streamlit app, kept as a frozen fallback (not deleted, no new features)
tests/test_api.py   API tests (new)
```

Rule for the API: if Streamlit computes something inline that the API also needs (for
example the original-vs-current km table or a label), move it into `pacu/` first with a
test, and have both UIs call it. Never copy it into `api/` or `mobile/`.

### 7.2 API (JSON over HTTP, port 8000)

| Endpoint | Does | Calls |
|---|---|---|
| `GET /meta` | genders, distances, training ranges, recovery questions and scale, presets, UI defaults, typical error, weather attribution, the synthetic-data notice | `pacu.config`, `pacu.labels`, `PRESET_NAMES` |
| `GET /runners`, `POST /runners` | list, create (`{name}`) | `list_runners`, `Runner.save` |
| `GET /runners/{slug}` | the runner's saved state plus demo-clock date | `Runner.load` |
| `POST /runners/{slug}/prediction` | the 11 inputs + target distance → marathon time, four Riegel times, typical error, out-of-range warnings; saves the profile | `pacu.handoff` (P-2, P-3) |
| `POST /runners/{slug}/plan` | plan setup fields → plan status (OK or the refusal reason) | `build_plan_inputs` (P-1) → `generate_plan`, `Runner.set_plan` |
| `GET /runners/{slug}/plan` | current plan after replay: weeks, phases, sessions, zones, paces, warnings, rule traces with labels, original vs current km, current week, paused flag | `Runner.update`, `rule_label` |
| `GET /runners/{slug}/week` | this week's sessions to log, plus heat advice if a home is set | `current_week`, `pacu.heat` |
| `POST /runners/{slug}/week` | logs (or a preset) + 3 recovery answers + pain → new result; 422 with the message on an invalid log, nothing saved | `Runner.submit_week`, `preset_logs` |
| `POST /runners/{slug}/resume` | R1 pause → resume today (R2 re-plan) | `Runner.resume_now` |
| `GET /runners/{slug}/adjustments` | week-by-week records: what changed and why | `record_to_dict`, `rule_label` |
| `PUT /runners/{slug}/home` | city + usual run time → heat on; 503 if geocoding fails | `pacu.heat.set_home` |

Plans and results are serialised with the existing `components/component3/serialize.py`
where it fits, so the JSON matches the CLI.

### 7.3 Screens

Same steps and fields as the Stage 4 table in `docs/05-thesis-progress.md`. Navigation is a
bottom tab bar with the five steps. A header shows the runner name and the demo-clock date.
A settings screen holds the server address (laptop IP), the runner picker and the heat home.

Look: follow the phone mockups' visual style (dark cards, large numbers, the weekly-volume
bar), with the Stage 4 fixes from section 4 applied and the name PACU. The banner on
Adjustments uses Component 3's own record text, not mockup copy.

```
┌───────────────────────────┐
│ Aina · Mon 12 Jan 2027    │
│                           │
│ Week 5 of 16 · Build      │
│ ┌───────────────────────┐ │
│ │ Tue  Easy 40 min  ✓ ✗ │ │
│ │ Thu  Tempo 35 min ✓ ✗ │ │
│ │ Sun  Long 90 min  ✓ ✗ │ │
│ └───────────────────────┘ │
│ Sleep ●●●●○ Muscles ●●●○○ │
│ Pain this week?  [ No ]   │
│   [ Submit this week ]    │
│ Predict Setup Plan Week Adj│
└───────────────────────────┘
```

### 7.4 Demo clock

Unchanged from Stage 4: the runner's "today" moves one week per submitted week. Presets
(full, 70%, skip one, skip all) stay, so a viva can run a whole plan in minutes.

### 7.5 Errors

Server unreachable: one clear screen ("Can't reach the PACU server at <address>") with a
retry. Validation errors from the engine are shown as the engine's own message. No silent
fallbacks or cached numbers.

## 8. Testing

- `tests/test_api.py` with FastAPI's TestClient: the full loop (create, predict, plan, submit
  weeks with presets, K1 easing, U1 step-forward, R1 pain path, resume) and a check that API
  output equals what `pacu` returns directly for the same runner.
- The existing suite still passes, including `test_persona_output_unchanged_without_c3`, and
  `reports/` regenerates byte for byte.
- `mobile/`: TypeScript type check passes. No UI test framework (cost over benefit at this size).
- A manual on-phone run-through checklist, ending with the Chapter 3/4 screenshots.

## 9. Thesis and docs knock-on

- `docs/03`: add D12; note D10's UI choice is replaced and its out-of-scope list kept.
- Chapter 3: a client-server architecture figure (phone → FastAPI → `pacu` → C1/C2/C3/Heat).
  Objective iii keeps "mobile application prototype"; RPT-13 closes. RPT-34: replace
  Figure 3.3 with phone screenshots.
- README and CLAUDE.md: how to start the server and the app.
- `requirements.txt`: add pinned `fastapi` and `uvicorn`.

## 10. Milestones

**Phase 1: demo-ready for 9 Dec 2026 (done by 7 Dec).** Everything the lecturer and examiner
need to see the loop work on the phone.

1. API + `tests/test_api.py` passing (by 1 Dec).
2. Expo scaffold, settings (server address, runner picker), Prediction, Plan setup (by 3 Dec).
3. Training plan, This week (with presets), Adjustments, demo clock, R1 pause and resume
   (by 5 Dec). Plain, readable styling; the mockup look waits for phase 2.
4. Full run-through on the Android phone over the laptop hotspot, fixes, D12 in `docs/03`,
   README start-up steps (by 7 Dec).
5. 8 Dec: rehearsal only, no new code. Streamlit stays ready as the fallback.

**Phase 2: exhibition polish, 10 Dec 2026 to 3 Jan 2027.**

6. Heat Engine in the app: home city on settings, advice on This week (Streamlit still
   shows it on 9 Dec if asked).
7. Mockup visual style, the weekly-km chart (original vs current), rule-trace detail with labels.
8. Phone screenshots for Chapter 3 (Figure 3.3, RPT-34) and Chapter 4; the client-server
   architecture figure.
9. Revisit for the exhibition only if Naji asks: an installable APK (needs an Expo account
   and EAS Build, so it is outside D12 until then).

## 11. Left to the builder

Expo SDK version (the one the current Expo Go supports), router and data-fetching libraries,
the chart library for weekly km, how TypeScript types are kept in step with the API (hand
written or generated from FastAPI's OpenAPI schema), exact endpoint payload shapes.

## 12. Risks

- Viva network: rehearse on the laptop hotspot; keep Streamlit as the fallback demo.
- Defending TypeScript: keep the app small and logic-free so every screen is "fetch, show,
  send"; Naji reads each screen before it is called done.
- 9 Dec is 10 days away. Phase 1 has no slack for extras; anything not on the phase 1 list
  waits for phase 2.
- Thesis time: the three Chapter 3 blockers (RPT-01 ACWR zone, RPT-02 VO2max, CIT-01 missing
  papers) are in the report being presented on 9 Dec. Fix at least RPT-01 and RPT-02 in the
  report and slides before 9 Dec.
