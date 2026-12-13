# 05 — Thesis Progress

## Chapter status

| Chapter | State | Notes |
|---|---|---|
| **Ch 1 — Introduction** | Drafted | Fix the **Lerebourg 2022 vs 2023** inconsistency here. |
| **Ch 2 — Literature Review** | Drafted | Structure 2.2 Domain / 2.3 Technique / 2.4 Related Works, 7–10 papers each; comparison-table format. |
| **Ch 3 — Research Methodology** | **ACTIVE** | Prose drafted in short, concise register (2–3 paragraphs per component). All three components designed. |
| **Ch 4 — Results / Evaluation** | Planned | Carries the K-gain justification and the ACWR-ceiling-as-heuristic framing. |

## Immediate next actions

1. ~~Lock the cross-distance conversion method~~ — done 21 Nov 2026: Riegel power
   law, exponent 1.06 (D7, P-2); sources Riegel (1981) and Vickers & Vertosick (2016)
   verified.
2. **Finalise Chapter 3** — all three components fully written, in the concise
   paragraph register. K-value and ACWR-ceiling rationale stay deferred to Ch 4.
3. **Citation cleanup** — work through the flagged items in
   `docs/04-citations-and-sources.md`, especially verifying Gabbett (2016) before
   any direct citation of the 1.5 cap.

## Stage 4: integrated prototype (started 21 Nov 2026, D10)

Goal: a runner gets a prediction, a plan, logs a week and sees the plan adjust, all on
the real Component 1/2/3 code. Streamlit (`app/streamlit_app.py`) on top of `pacu/`.

| Screen | Collects / shows | Calls |
|---|---|---|
| 1 Prediction | the model's 11 inputs (personal best at any of the four distances, converted by P-3) + target distance; marathon time, Riegel times, typical-error band, out-of-range warnings | C1 `models/model.joblib`, `src/riegel.py` (P-2) |
| 2 Plan setup | easy pace, 3 recovery questions, injury flag, race/start date, long-run day, max HR | `pacu.handoff` (P-1) -> C2 `generate_plan` |
| 3 Training plan | weeks, phases, sessions, zones, paces, warnings, rule traces; original vs current km | `PlanResult` |
| 4 This week | log each session (done/skipped, minutes, RPE, km) + weekly check-in (3 recovery questions, pain) | C3 `SessionLog`, `WeeklyCheckIn` |
| 5 Adjustments | what changed next week and why, week by week | C3 `replay` -> `AdjustmentRecord` |

Demo clock: the runner's "today" moves one week per submitted week, so a viva can run a
whole plan in minutes. Runner state is one JSON file per runner (`app_data/`, git-ignored);
Component 3 replays every log from the original plan each time, like the CLI.

Mockup mismatches fixed in the prototype: model inputs replace the mockup's easy-HR/slider
inputs; no "learns over time" claim; adjustment is weekly after the check-in (not after
each run); adherence shown in minutes (B-12), not "key sessions done"; a weekly check-in
screen is added; the name is PACU, not PaceForge.

Done when: one runner can go through every screen on the real engine, the demo clock shows
K1 easing, U1 step-forward and the R1 pain path, an end-to-end test passes, Component 2
output stays byte-identical, and screenshots exist for Chapters 3 and 4.

### Mobile app, phase 1 (D12, started 29 Nov 2026)

The proposal's Objective iii says "mobile application prototype" and the audit (RPT-13) flagged the
Streamlit web app as not meeting it, so the five steps above are now also an Android app: Expo
(React Native, TypeScript) in `mobile/` over a FastAPI server in `api/` that calls `pacu/`. Streamlit stays
as a frozen fallback. Design: `docs/superpowers/specs/2026-11-29-mobile-app-design.md`. Demo steps:
`docs/mobile-demo-checklist.md`.

**Status, 29 Nov 2026: code-complete, not yet run on a phone.** Evidence so far (laptop only):
- `python -m pytest -q`: 600 passed in 147.55 s (2 min 27 s); 118 warnings. This includes `tests/test_api.py` (the full loop over HTTP, K1, U1, the
  R1 pain pause and resume, bad input leaves the runner file unchanged), `tests/test_views.py`, and
  `tests/test_c3_api.py::test_persona_output_unchanged_without_c3` (Component 2 output unchanged).
- The four report scripts (`persona_report.py`, `simulate.py`, `full_pipeline_demo.py --tag current`,
  `heat_evaluation.py`) re-run with no diff in `reports/`.
- `cd mobile && npx tsc --noEmit`: exit 0, no errors (Expo SDK 58.1.0).
- The tsc check and the API tests do not prove anything about how the screens look or behave on a phone.

**Pending with Naji (needs the phone, not done):**
- [ ] The on-phone run-through over the laptop hotspot (the demo script in the checklist): every screen
      loads, no red error, numbers match Streamlit for the same runner file. Fix what it finds.
- [ ] Check that the Expo Go app on the phone supports SDK 58; if not, recreate the project on the SDK
      it supports (`--template default@sdk-<n>`, steps in the checklist).
- [ ] Windows firewall: allow Python (port 8000) and Node (port 8081) when asked.
- [ ] 8 Dec: rehearse the checklist end to end; no code changes that day. 9 Dec: report presentation.

**Phase 2 (10 Dec 2026 to the exhibition on 3 Jan 2027).** Design D13, approved 7 Dec 2026:
`docs/superpowers/specs/2026-12-07-mobile-daily-use-design.md`. Timing: the spec said nothing would be built
before the 9 Dec presentation. It was built on 7 Dec 2026 on the separate branch `mobile-daily-use`, which is
**not merged**. Branch `mobile-app` (59d60a3) is unchanged and stays the demo branch for 9 Dec. The new
branch is type-checked and API-tested; it has not been run on a phone.
- [x] Daily logging (Day mode, Week mode kept, `POST /day`, `POST /next-day`): built on branch `mobile-daily-use` (not merged).
- [x] Heat Engine in the app (home city and usual start time in Settings and onboarding, heat on Today and Session detail, `GET` and `PUT /heat`): built on branch `mobile-daily-use` (not merged).
- [x] Dashboard (Today tab, `GET /today`): built on branch `mobile-daily-use` (not merged).
- [x] Plan charts (weekly-km chart, session cards, paces table): built on branch `mobile-daily-use` (not merged).
- [x] Adapt Days view next to the Weeks view (`days` on `GET /adjustments`): built on branch `mobile-daily-use` (not merged).
- [ ] Check the branch on the web build and then on the phone; merge only after that.
- [ ] Phone screenshots for Chapter 3 (replace Figure 3.3, RPT-34) and Chapter 4, and the client-server
      architecture figure (phone, FastAPI, `pacu`, C1/C2/C3/Heat) for Chapter 3. The Phase 1 screenshots are out of date for the new branch.
- [ ] Optional, only if Naji asks: an installable APK (needs an Expo account and EAS Build, so outside D12 until then).
- [ ] Chapter 3 knock-on: Objective iii keeps "mobile application prototype", so RPT-13 ("web-based
      prototype") closes once the phone run-through passes.
- [ ] Chapter 3 knock-on from the D13 spec (section 9): add an interface section (tabs, onboarding, daily logging as
      input-only: Component 3 still decides once per week), heat in the app, weather as Open-Meteo model data
      the runner cannot correct (state as a limitation), and new screenshots.

## Chapter 4 plan (when it starts)

- **K gain justification** — explain how the proportional gain was chosen and what
  behaviour it produces (responsiveness vs. stability of week-to-week adjustment).
- **ACWR ceiling as a heuristic** — frame the 1.5 cap honestly as a heuristic
  safety bound, citing **Bornn, Ward & Norman (2019)** that training schedule
  confounds the ACWR–injury relationship.

## Open questions (decide and record in `docs/03-decisions-and-scope.md`)

- [x] Cross-distance conversion: Riegel power law, exponent 1.06 (21 Nov 2026, D7)
- [x] Inference-time feature gap: resolved, the model uses only the 11 self-reportable
      inputs (`results/feature_headroom.md`) *(see C1)*
- [ ] Recovery score: confirm self-report primary vs. computed composite for the
      final implementation. *(D8)*
- [x] Fuzzy Feedback Controller: held as future work (Nov 2026; fuzzy logic is
      future work only, see D4 and D9).

## Thesis and citation fixes from the 2026-11-27 audit (not done yet)

Full findings, evidence and paste-ready APA text: `reports/audit/audit-2026-11-27.md`. The system
findings were fixed on 28 Nov 2026; everything below is in the written report, the slides or the
citation corpus and is still open. IDs: RPT = report consistency, CIT = citations, ML/SPEC = the
code auditors' items that only affect how results are reported.

**Blockers (fix before any submission)**
- [ ] RPT-01 / CIT-03: Ch3 §3.4 says ACWR safe zone 0.8–1.3; the system uses a single 1.5 cap (paste-ready text RPT-01).
- [ ] RPT-02: Ch1 §1.5, §1.6 and Ch3 §3.4 list VO2max as an input; it is not one (paste-ready RPT-02).
- [ ] CIT-01: Bu (2023), Kazemnejad (2023), Saias & Bravo (2024), Tan & Chen (2025) have no copy in the corpus: get and check, or remove.

**Report text: Chapters 1–3 (match the as-built system)**
- [ ] RPT-03: easy pace given as a prediction input (abstract, Ch2 §2.3.4); also update locked decision D1.
- [ ] RPT-04 / RPT-05: Ch3 §3.7.3 must describe Component 3 as built (minutes-based adherence B-12, R/K/U/N/F rules, B-26 to B-29, baselines).
- [ ] RPT-06: Ch1 says the controller minimises RMSE to the goal; PACU eases instead.
- [ ] RPT-07: "12–16 week" plans; length comes from the race date (up to 24 weeks). Closes OPEN O2.
- [ ] RPT-08: "complies strictly with Knopp"; progression is Daniels hold-then-step; add Daniels (2022) to the references.
- [ ] RPT-09 / CIT-02: "polarised 80:20" vs the ≥70% floor (Campos); built plans are 86–96% easy.
- [ ] RPT-10: zone anchoring on easy pace is own design (A-33), not Knopp.
- [ ] RPT-11: Ch3 §3.6 splits, 200 km cap and 1/2 sex coding do not exist; describe the real 6 cleaning rules and CV-only selection.
- [ ] RPT-12: "three objectives" but four are listed; Table 3.1 maps three.
- [ ] RPT-13: "mobile application" → web-based prototype (Streamlit). Changed by D12 (29 Nov 2026): keep "mobile application prototype" and show the Expo app, once the on-phone run-through passes.
- [ ] RPT-14: add the Heat Engine to Ch1 §1.5 and a Ch3 §3.7.4.
- [ ] RPT-15: overclaims ("guarantee", "proves", "proven concept", "demonstrating the effectiveness").
- [ ] RPT-16: Ch1 §1.6 "more comprehensive physiological inputs such as VO2max" contradicts the minimal-input contribution.
- [ ] RPT-19: "ACWR stays within 1.5" holds for planned ACWR only; actual reached 2.61.
- [ ] RPT-20: state the training-data floor (20 km/week, 15 km long run, 6 months, BMI < 30) as a limitation.
- [ ] RPT-21: add handoff rules P-1 and P-3 to Ch3.
- [ ] RPT-22: document the 4-week ACWR baseline (G6, A-42); do not list it as future work.
- [ ] RPT-23 to RPT-26, RPT-28 to RPT-30: wording, abbreviations (RPE, TRIMP, ACWR, PACU name), Riegel (1981) and Vickers & Vertosick (2016) in the references, "uploaded" → "logged", what-if explanations.
- [ ] RPT-34: Figure 3.3 mock-up still says "PaceForge"; replace with prototype screenshots.
- [ ] RPT-36: Ch3 §3.9 should say models are selected on CV MAE (notebook 02 now does this).

**Slides and other documents**
- [ ] RPT-17: July slides still say "Mamdani fuzzy" and "guarantee"; "Conner" → "Connor".
- [ ] RPT-33: Lean Canvas wording (heat adjusts messages only; "without a previous race result").

**Citations (Romaniszyn rule)**
- [ ] CIT-04: Zhou & Zhou's 1.5 is a 3-day:28-day ratio; say the weekly transfer is own design, or add Hulin et al. (2016) (decision, see CIT-25).
- [ ] CIT-05 / CIT-22: get the Daniels (2022) PDF; check Fig. 10.2 rows 13–24 and add page numbers.
- [ ] CIT-06: three Ch1 claims belong to Feely (2022), one is not in Feely et al. (2023), one is stretched.
- [ ] CIT-07: Lerebourg et al. (2023) does not say the models are "outdated".
- [ ] CIT-08: Connor et al. (2022) is team sport; drop "runner's" and "accessible".
- [ ] CIT-09: Knopp et al. (2024) = practice-based benchmarks from 92 sub-elite plans, not "evidence-based".
- [ ] CIT-10: Smyth et al. (2022) has no recovery question set; cite it only for "recovery should be monitored".
- [ ] CIT-11: Muniz-Pumares year and journal unverified (cite without year or get the published version).
- [ ] CIT-12 / CIT-13: Toresdahl (2022) and Bornn (2019) are only reachable second-hand; get primaries or cite as secondary.
- [ ] CIT-14: E-6 upper bound 0.019 (Tan et al., 2022) not reproducible; remove "recreational" in `components/heat/config.py`.
- [ ] CIT-15: record the W4 table's source URL and retrieval date.
- [ ] CIT-16 / SPEC-12: reconcile the 4-week window tag (A-42 OWN DESIGN in C2 vs LIT Smyth in C3) — decision for Naji.
- [ ] CIT-17: tag the 5–9% benchmark `SOURCE: Knopp et al. (2024), Results p. 9` (currently `SOURCE: TBC`).
- [ ] CIT-18 to CIT-21, CIT-23: Dash wording (percentage points), HM taper own choice, Campos for p. 13, Knopp author order, C3 LIT tag locations.
- [ ] CIT-25 to CIT-28: Gabbett/Hulin decision, Mantzios DOI, grey-literature copies, SOURCES.md paths.

**Chapter 4 framing (results reporting, no code change)**
- [ ] ML-03: report has-PB (MAE 10.3) and first-timer (MAE 16.3, R² 0.64) side by side; 11.1 is the whole-test-set figure.
- [ ] ML-05 / RPT-37: call the baseline "Riegel (PB carry-forward, ratio 1)"; compare only with has-PB rows; caption the MAE figures.
- [ ] ML-09, ML-12 to ML-14: no 5K/10K/HM accuracy claims; name the app model (HGB) and the tuned XGBoost as a sensitivity check; use 77,577 / 19,380 rows.
- [ ] RPT-41, SPEC-13, SPEC-20: report direction-check pass/tie/fail and the no-guard row; U1 raised next week only 3 times; the 14–16% build increase on small bases.
- [ ] SPEC-19: mention the pywbgt GPL-3.0 licence in the limitations.

**Setup and decisions (outside the code)**
- [ ] SPEC-01 / ML-11 / RPT-40 / CIT-28: put the briefs, the Daniels PDF and the proposal in `docs/evaluation/sources/`, or fix the paths in `SOURCES.md` and the agent definitions.
- [ ] ML-10 / RPT-39: two "D-n" numbering schemes (`locked-decisions.md` vs `docs/03`); prefix one.
- [ ] SPEC-04: Z and C rule IDs are not in `rule_trace`. Adding them would change every saved plan JSON, which CLAUDE.md rule 6 forbids, so it needs your decision (accept, or add behind a parameter that defaults off).

## Working reminders

- Thesis register = formal academic English, APA 7. Chat register = plain English.
- Methodology subsections stay short (2–3 paragraphs).
- Export diagrams as named PNGs for the `.docx` (e.g. *Figure 3.2 — Component 2
  pipeline flowchart*).
- Keep separating **sourced** material from **Naji's own design** in every section.
