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
| 1 Prediction | the model's 11 inputs + target distance; marathon time, Riegel times, typical-error band, out-of-range warnings | C1 `models/model.joblib`, `src/riegel.py` (P-2) |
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

## Chapter 4 plan (when it starts)

- **K gain justification** — explain how the proportional gain was chosen and what
  behaviour it produces (responsiveness vs. stability of week-to-week adjustment).
- **ACWR ceiling as a heuristic** — frame the 1.5 cap honestly as a heuristic
  safety bound, citing **Bornn, Ward & Norman (2019)** that training schedule
  confounds the ACWR–injury relationship.

## Open questions (decide and record in `docs/03-decisions-and-scope.md`)

- [x] Cross-distance conversion: Riegel power law, exponent 1.06 (21 Nov 2026, D7)
- [ ] Inference-time feature gap: reduced-feature model, imputation, or documented
      "demo uses full features" caveat? *(see C1)*
- [ ] Recovery score: confirm self-report primary vs. computed composite for the
      final implementation. *(D8)*
- [x] Fuzzy Feedback Controller: held as future work (Nov 2026; fuzzy logic is
      future work only, see D4 and D9).

## Working reminders

- Thesis register = formal academic English, APA 7. Chat register = plain English.
- Methodology subsections stay short (2–3 paragraphs).
- Export diagrams as named PNGs for the `.docx` (e.g. *Figure 3.2 — Component 2
  pipeline flowchart*).
- Keep separating **sourced** material from **Naji's own design** in every section.
