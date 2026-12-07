# 03 — Decisions & Scope

A log of the decisions already made, why, and the defences prepared for the viva.
The point of writing these down: **named scope cuts must not silently creep back
in.** If a future idea reopens one of these, treat it as a real decision to revisit,
not a default.

## Decisions made

| # | Decision | Rationale |
|---|---|---|
| D1 | **DDPG-LSTM reinforcement learning — OUT** | No simulator/environment to train an RL agent against, and the data is cross-sectional (one row per runner), which is incompatible with the sequential state-transition setup RL needs. (Wu, 2025 is the DDPG-LSTM reference, kept as related work / future direction only.) |
| D2 | **VDOT — DROPPED** | It was an undisclosed dependency. Removed to keep the methodology self-contained and defensible. |
| D3 | **Component 1 = pipeline demonstration** | Dataset is synthetic and marathon-only; honest framing avoids over-claiming accuracy. |
| D4 | **Controller priority: PC > Differential Evolution (future work)**. *Updated Nov 2026:* the Fuzzy Feedback Controller is no longer a time-permitting enhancement; fuzzy logic is future work only (see D9). | The Proportional Controller is the achievable core deliverable; DE is demoted to future work. |
| D5 | **Calendar placement: fixed + fallback for the FYP** | Adaptive placement is the long-term target but is out of scope for the timeline. A viva script is prepared (below). |
| D6 | **Adjustment polarity: easing (not make-up)** | Naji's own design choice, distinct from Connor et al. For beginner/recreational runners, easing after missed load is safer than piling missed load back on. |
| D7 | **Cross-distance conversion: Riegel power law, exponent 1.06 (decided 21 Nov 2026)** | Equation form t = a·x^b from Riegel (1981), Table 1, p. 286. The exponent 1.06 is the conventional default (the Runner's World calculator value, as reported by Vickers & Vertosick, 2016, Methods), **not** a value Riegel fitted for any general group: his world-class runners are 1.08 (men 1.07732, women 1.08283) and only men aged 40–70 (age-group records) are 1.05–1.06. Stated limitation: on 2,303 recreational runners Riegel was well calibrated up to the half marathon but predicted marathon times at least 10 min too fast for about half of runners (Vickers & Vertosick, 2016, Abstract; Results, Table 4). Dash (2024) is dropped as a conversion method: it is an LSTM trained on each runner's full running log (15 runners), and PACU has no running log at prediction time. Own-design entry: P-2 in `ASSUMPTIONS.md`. |
| D8 | **Recovery score: self-report primary, computed composite alternative** | Self-report is simplest for the user; composite is the fallback when objective markers are available. |
| D9 | **Nov 2026: Component 2 capacity layer changed from Mamdani fuzzy to crisp rules C1–C4.** Component 2 is now a staged crisp rule-based engine (`components/component2/`). Fuzzy logic is not moved to Component 3; it stays only as future work in the thesis. | Examiner's suggestion at the viva; full traceability of every rule (each week and session lists the rule IDs that produced it). Fuzzy smoothing of band edges is future work. |
| D10 | **Stage 4 prototype UI: Streamlit (decided 21 Nov 2026; the UI choice is replaced by D12, the out-of-scope list stays).** One Python app (`app/`) on top of a thin integration package (`pacu/`) that calls the real Component 1/2/3 code. No logic is copied into the UI. Out of scope: watch/Strava import, user accounts, deployment, retraining on user data, notifications. | Pure Python, calls the components directly, about half the work of an API + HTML front end. The HTML mockups are design-tool exports, not reusable code; they stay in Chapter 3 as the target interface design. |
| D11 | **Heat Engine as a separate rule-based layer (21 Nov 2026).** Weather is kept out of the Component 1 ML model (synthetic data has no weather; race-day weather is unknown at prediction time). The focus is training advice, not race day: race-day time adjustment is out of scope (future work). Advice only: it never edits the plan (Component 2 owns the plan, Component 3 the adjustments). Behind `HEAT_ENABLED` in Component 3 (off by default). WBGT by the Liljegren method (pywbgt). Scope addition made while Chapter 3 is active: 13 rules (W1-W13), 11 own-design items (E-1 to E-11), 8 literature sources, read 21 Nov 2026 (two flags, see docs/04). | Malaysian runners train in hot, humid weather. Minutes-based adherence (B-12) already makes Component 3 heat-neutral for compliance; the gap was the advice (paces and timing) and the N1/M5 messages. Brief: `..\Claude outputs\heat-engine-claude-code-prompt.md`. |
| D12 | **Mobile app: Expo (React Native) on the phone + FastAPI on the laptop (29 Nov 2026).** Replaces D10's UI choice (Streamlit). D10's out-of-scope list is kept: watch/Strava import, user accounts, deployment, retraining on user data, notifications; also no cloud hosting, no installable APK or store build, no offline mode. `api/` holds routes only and calls `pacu/`; `mobile/` fetches, shows and sends; `pacu/views.py` and `pacu/entries.py` shape the data as JSON, so no rule, threshold or number lives in the app and the phone shows what Streamlit and the CLI would show for the same runner file. Components 1/2/3 and the Heat Engine are unchanged (rule 6 holds: `test_persona_output_unchanged_without_c3`, `reports/` regenerate byte for byte). Streamlit (`app/streamlit_app.py`) stays as a frozen fallback for the demo: no new features. No authentication, so the server is for a local network only (the laptop hotspot for the viva). Android only, in Expo Go. Phase 1 (demo for 9 Dec 2026, no heat screens): Predict, Setup, Plan, Week, Adapt, Settings. Phase 2 (10 Dec 2026 to the 3 Jan 2027 exhibition): Heat Engine screens, mockup styling, weekly-km chart, screenshots, optional APK (only if Naji asks; needs an Expo account, so outside D12 until then). No new own-design items (no A-, B-, P- or E- entry): nothing was added to any component's config. | Reason: the proposal's Objective iii promises a "mobile application prototype", and the 27 Nov 2026 audit (RPT-13) flagged the Streamlit web app as not meeting it. A phone app meets the objective as written and gives the lecturer and examiner a phone demo (report presentation 9 Dec 2026). The engine is Python (scikit-learn model), so the phone has to call a server. Rejected: a phone-friendly Streamlit page (still a website, RPT-13 only half answered), and cloud hosting with logins, a database and an APK (5 to 8 weeks; real users' health data would need UiTM ethics approval). Flutter was not considered: it needs the Android SDK and Dart for no gain over Expo. Cost: new language (TypeScript) to defend, so the app is kept small, one "fetch, show, send" screen per step. Design: `docs/superpowers/specs/2026-11-29-mobile-app-design.md`; demo steps: `docs/mobile-demo-checklist.md`. |
| D13 | **Mobile app daily-use redesign: four tabs, onboarding, daily logging, heat on the phone (design approved by Naji 7 Dec 2026).** Tabs become Today / Plan / Log / Adapt. Predict and Set up move to a first-open onboarding flow (Predict, Set up, Heat; Heat is skippable) and Settings links to the same screens. Runs are logged daily (Day mode); Week mode is kept and is pre-filled with the runs already saved. A saved day run goes straight into the runner's logs, and the week closes when the Sunday check-in is sent. Session detail shows the heat advice (W9 to W11); W12 is the weather saved with a run, shown in Log and Adapt. Adapt has a Days view and a Weeks view. New routes: `GET /today`, `POST /day`, `POST /next-day`, `POST /close-week` (the check-in alone, from Day mode), `GET` and `PUT /heat`; `GET /adjustments` gains `days`. **Scope cuts, named:** (1) No daily plan adaptation: Component 3 still decides once per week and changes only next week; daily logging is an input change only. (2) Weather is Open-Meteo model data for a grid cell and the runner cannot correct it (decided 7 Dec 2026). A forecast that missed rain makes the advice over-cautious for that day and never changes adherence or the plan (W12 changes only the weather field; W13 adds a note only). State this as a limitation in the thesis. (3) The `/v2` layout and Streamlit are frozen. Everything D12 listed as out of scope stays out. Note: the demo clock now moves one day at a time, so R2 (7 days with no run) can fire in the middle of a week. Same rule as before, reached earlier. **Timing:** the spec said nothing would be built before the 9 Dec presentation. In fact it was built on 7 Dec 2026 on the separate branch `mobile-daily-use`, which is **not merged**. Branch `mobile-app` (59d60a3) is unchanged and stays the demo branch for 9 Dec. D13 has been type-checked and API-tested only; it has not been run on a phone. No new own-design items; Components 1/2/3 and the Heat Engine are unchanged. | Reason: runners who already have a plan open the app to see today's run, and the five step tabs got in the way. The Plan tab was crammed, runners should log daily, Adapt needed a day view, and the Heat Engine was missing from the phone. Rejected for the daily log: drafts kept in a separate list (two stores, and R2 would not see them) and drafts kept on the phone (state on the phone, against D12). Design: `docs/superpowers/specs/2026-12-07-mobile-daily-use-design.md`; screens: `docs/mockups/2026-12-06-app-redesign/project/`; demo steps: `docs/mobile-demo-checklist.md` (branch `mobile-daily-use`). |

## Scope guardrails

- Keep ambition at **undergraduate level**. A clean, well-justified, working
  pipeline beats a half-built ambitious system.
- Anything cut above is **future work**, written up transparently — not hidden.

## Prepared viva defences

**"Why fixed calendar placement instead of adaptive?"**
Adaptive placement is the target design, but within the FYP timeline a fixed
placement with a fallback rule delivers a complete, testable plan generator. The
adaptive version is scoped as future work; the architecture leaves room for it.

**"Why not reinforcement learning, given the DDPG-LSTM literature?"**
RL needs an environment/simulator and sequential per-athlete trajectories. The
available data is cross-sectional, so there's nothing for an agent to interact
with. A staged crisp rule-based engine plus closed-loop control achieves adaptivity
without fabricating a simulator. (See D1.)

**"Your capacity bands are crisp. A runner on 19 km/week gets a different plan from one
on 21 km/week. Isn't that an arbitrary cliff edge?"** (See D9.)
- Capacity changes only the plan's *shape*: runs per week, the V2 step size, the number
  of hard sessions, the peak target and (for a Conservative marathon) the minimum plan
  length.
- Every plan, on both sides of a band edge, passes the same safety checks (ACWR ≤ 1.5
  every week and ≥ 70% easy every week), so neither side is unsafe.
- Evidence: the persona report compares P04 (19 km) with P05 (21 km)
  (`reports/persona_report.md`, section 4). Both pass every check.
- Fuzzy smoothing of the band edges is listed as future work.

**"Your dataset is synthetic — how is the prediction valid?"**
The contribution is the **methodology and pipeline**, demonstrated end-to-end. The
synthetic, marathon-only nature is declared up front; accuracy figures are
illustrative of the method, not a claim about real-world runners. (See D3.)
