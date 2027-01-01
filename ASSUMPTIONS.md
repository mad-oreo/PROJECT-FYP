# Component 2: own-design assumptions (A-n)

Every own-design choice in `components/component2/` is listed here with its code
location. In code, each one carries a comment `# OWN DESIGN (A-n)`; search for
that string to find it. Numbers live in `components/component2/config.py` under the named
constants.

These are **Naji's own design** (or, for A-48 and A-49, implementation decisions
taken during the build). They are not literature-derived and must not be presented as
such in the thesis.

**Origin** column:
- *Brief §8*: listed in the build brief.
- *Gap n*: a gap found while planning the build; Naji approved the proposed fix on 13 Nov 2026.
- *Source map*: marked OWN DESIGN in the source map (verification log, 11-13 Nov 2026).
- *Build*: a decision taken during implementation, flagged to Naji for review.

| ID | Assumption | Origin | Code location |
|---|---|---|---|
| A-1 | PACU phase mapping: Daniels Phase I = base, II = build, III = peak, IV = peak except its last T1 weeks = taper. | Brief §8 | `phases.py: plan_phases`; config `PACU_PHASE_OF_DANIELS` |
| A-2 | Base phase has 0 hard sessions for every capacity (the optional short Z3 in 5K/10K base is not used). | Brief §8 | `sessions.py: hard_needed` |
| A-3 | Non-race taper weeks keep the capacity's hard-session count (T3); race week has exactly 1. | Brief §8 | `sessions.py: hard_needed`; config `RACE_WEEK_HARD_SESSIONS` |
| A-4 | The race is excluded from week km, easy share, load and ACWR, and reported separately. | Brief §8 | `load.py: session_load, refresh_totals`; `sessions.py: new_race`; `engine.py: generate_plan` (`plan.race`) |
| A-5 | When the 2-rep minimum conflicts with the S4 cap, the cap wins: halve the rep, otherwise EASY + strides (`HARD_SESSION_TOO_SMALL`). | Brief §8 | `sessions.py: size_main_set, build_week`; config `S7_*` |
| A-6 | If current km ≥ the peak target, hold current km (no cut, no steps); note `ABOVE_PEAK_TARGET`. | Brief §8 | `volume.py: weekly_levels` |
| A-7 | Weeks end on race day; leftover 0-6 days before week 1 are unscheduled. Race week: no hard session within 3 days of the race, the single hard session 4-6 days out (prefer 5); no long run when its weekday differs from the race weekday. | Brief §8 | `plan_calendar.py: plan_calendar`; `sessions.py: build_week`; config `RACE_WEEK_*` |
| A-8 | The taper reference ("the week before" the first taper week) is the last non-recovery, non-taper week's level. | Brief §8 | `taper.py: taper_reference_index` |
| A-9 | **Revised 13 Nov 2026 (replaces the brief's A-9).** If `injury_flag` is true, every HARD slot becomes EASY in all weeks (strides only in base and hold weeks). Advisory: "Hard sessions are paused while you report an injury or illness. Please see a doctor or physiotherapist. They will be added back when your weekly check-in is clear." `clear_injury_flag(plan, from_week_label)` rebuilds hard sessions from that week and re-governs in order. | Naji's reply | `engine.py: generate_plan` (`INJURY_ADVISORY`, `hard_paused`), `clear_injury_flag`; `sessions.py: hard_needed, build_week` |
| A-10 | No marathon-pace segments inside long runs in v1 (one steady Z2 block). | Brief §8 | `sessions.py: new_long` |
| A-11 | Below the entry minimum, no plan is generated unless `override_entry_minimum` is set and current km > 0. | Brief §8 | `engine.py: generate_plan`; `volume.py: entry_suggestions` |
| A-12 | Short-track Z3 tempo pace = midpoint of predicted marathon and HM pace. Long-track race-pace run = marathon pace (M) or HM pace (HM). | Brief §8 | `zones.py: build_paces` |
| A-13 | Warm-up and cool-down are 10 min each if week km < 30, otherwise 15 min each. | Brief §8 | `sessions.py: warmup_minutes`; config `WARMUP_*` |
| A-14 | Long-track peak T reps are 8 min with 2 min jog; 10K peak 2 km reps use a 2 min jog; 6 strides (within Daniels' 6-8). | Brief §8 | config `LT_PEAK_*`, `ST_PEAK_10K_*`, `STRIDES_COUNT`; `sessions.py: make_main_set, add_strides` |
| A-15 | The long run = the maximum allowed by L1 and L2. | Brief §8 | `long_run.py: long_run_km` |
| A-16 | Conservative alternation order: short-track build starts with Z4 reps; long-track peak starts with the race-pace run. | Brief §8 | `sessions.py: select_workouts` |
| A-17 | Load method defaults to session-RPE (`"session"`); `"segment"` is kept for comparison. | Brief §8 | config `LOAD_METHOD`; `load.py: session_load` |
| A-18 | Hold weeks (beyond 24 weeks) are all easy at current km, have no recovery weeks, and count in the ACWR history. | Brief §8 | `plan_calendar.py: plan_calendar`; `engine.py: generate_plan`; `sessions.py: hard_needed` |
| A-19 | The P5 hard budget is split evenly across the week's hard sessions. | Brief §8 | `sessions.py: build_week` |
| A-20 | If remaining km per easy run is < 1.0 km, the last hard session becomes EASY + strides (`VOLUME_TOO_LOW_FOR_HARD`). | Brief §8 | `sessions.py: build_week`; config `EASY_RUN_MIN_KM_FOR_HARD` |
| A-21 | Race-week sessions (short: reps of 1 km; long: 4 × 5 min) are a target. Allowance = min(target, S4 cap, P5 budget), then normal S7 sizing (cap wins, as A-5). | Gap 1 | `sessions.py: make_main_set` (`ST_RACE_WEEK`, `LT_RACE_WEEK`), `main_set_allowance`; config `ST_RACE_WEEK_REP_FRACTION` |
| A-22 | "Last build-week reps" = reps of the most recent build week that actually had Z4 1 km reps; if none, 2. | Gap 2 | `sessions.py: last_build_z4_reps` |
| A-23 | Conservative alternation counts only weeks that call for a hard session (recovery weeks skipped). Long track continues the same sequence into non-race taper weeks. Counted on the planned weeks, before S7/G2 conversions. | Gap 3 | `sessions.py: alternation_index` |
| A-24 | Long-track build: the first floor(B/2) build weeks use 3 min reps, the rest 5 min; the 20 min continuous rule applies to the last build week that has hard sessions (5 min reps if the allowance is too small). | Gap 4 | `sessions.py: _lt_build_code, make_main_set` |
| A-25 | Minimum continuous hard run (Z3 tempo, Z3 race pace, continuous Z4) is 10 min; below that, EASY + strides with `HARD_SESSION_TOO_SMALL`. | Gap 5 (value from Naji) | config `MIN_CONTINUOUS_MIN`; `sessions.py: size_main_set` |
| A-26 | After `change_long_run_day`, any HARD session in the first re-laid week that breaks S2 against the previous week becomes EASY + strides (`S2_TRANSITION`). If last week's hard session falls the day before the new long run, it cannot be moved (already scheduled), so the week gets note `S2_TRANSITION_UNRESOLVED`. | Gap 6 | `sessions.py: _apply_s2_transition`; `engine.py: change_long_run_day` |
| A-27 | G2 last resort: convert hard sessions to EASY one at a time, latest first; their km rejoins the S3 split; then rescale. | Gap 7 | `governor.py: _convert_latest_hard, govern_week` |
| A-28 | A plan needs at least 2 whole weeks (error otherwise); taper length = min(T1, N − 1); taper/race overrides any phase for tiny N. | Gap 8 | config `MIN_PLAN_WEEKS`; `plan_calendar.py: plan_calendar`; `phases.py: taper_length, plan_phases` |
| A-29 | The RACE session replaces whatever slot falls on race day. | Gap 9 | `sessions.py: build_week, new_race` |
| A-30 | `make_recovery_week`: level = 80% of the previous week's planned level; later weeks keep their levels (G4) but are rebuilt and re-governed in order; taper and race weeks are rejected. | Gap 10 | `engine.py: make_recovery_week` |
| A-31 | Report definitions: peak km reached = highest post-governor km of non-taper weeks; "reached target" compares it with the peak target (0.05 km tolerance); plan easy share (P7) = easy km / total km over plan weeks 1..N; build increase = mean % change of actual km for non-recovery build weeks, each against the previous non-recovery plan week. | Gap 11 | `engine.py: summarize`; `scripts/persona_report.py`; config `REPORT_KM_TOLERANCE` |
| A-32 | Week note `LONG_RUN_NOT_LONGEST` when an easy run is longer than the long run. Only easy runs are compared with the long run, not hard sessions. In the persona report it appears in Conservative plans (3 runs a week), in Standard plans (4 runs a week: P05, P08) and under an injury flag (P12); counted in the persona report. | Naji's reply | `sessions.py: refresh_week` |
| A-33 | Zone pace targets (Z1 = easy + 30 s/km, Z2 = easy, Z4 = predicted 10K pace, Z5 = predicted 5K pace) and the load RPE values 1.5/3.5/5.5/7.5/9.5 (CR10 range midpoints). | Source map | config `ZONE_LOAD_RPE`, `Z1_PACE_OFFSET_S_PER_KM`, `Z4_PACE_DISTANCE`, `Z5_PACE_DISTANCE`; `zones.py: build_paces` |
| A-34 | Capacity bands (mileage < 20 / 20-40 / > 40 km; recovery 3-7 / 8-11 / 12-15), rules C1-C4 and their priority order. | Source map | `capacity.py`; config `MILEAGE_*`, `RECOVERY_*`, `C_RULE_PRIORITY` |
| A-35 | V1 (week 1 = current km), V3 (cap and hold at the peak target), V4 (entry check) and the entry minimums 5/10/15/25 km. | Source map | `volume.py`; config `ENTRY_MIN_KM` |
| A-36 | Peak targets, all cells except marathon Standard 58 and Progressive 75 (Knopp et al., 2024). | Source map | config `PEAK_TARGET_KM` |
| A-37 | L2 caps for 5K (12 km), 10K (16 km) and HM (20 km). | Source map | config `L2_CAP_KM` |
| A-38 | T1 taper of 1 week for 5K and 10K. | Source map | config `TAPER_WEEKS` |
| A-39 | T2 cut of 25% per non-race taper week (inside Knopp et al.'s 22-31%). | Source map | config `TAPER_WEEK_FRACTION` |
| A-40 | P4 recovery week at 80% of the previous week's planned level. | Source map | config `RECOVERY_WEEK_FRACTION`; `volume.py: weekly_levels` |
| A-41 | P5 easy-share targets by phase: I ≥ 90%, II 80%, III 75%, IV 80%. | Source map | config `EASY_SHARE_TARGET`; `phases.py: easy_share_target` |
| A-42 | G1 4-week chronic window, G6 cold start (4 baseline weeks at current km × easy pace × 3.5), G2 proportional cut with up to 10 iterations. | Source map | config `CHRONIC_WINDOW_WEEKS`, `BASELINE_*`, `G2_MAX_ITERATIONS`; `load.py: baseline_load`; `governor.py` |
| A-43 | Default long-run day = race weekday. | Source map | `engine.py: generate_plan` |
| A-44 | S2: no hard session the day before or after the long run. | Source map | config `S2_LONG_RUN_GAP_DAYS`; `sessions.py: s2_violations` |
| A-45 | S7 rep sizing: minimum 2 reps; halve the rep (round down to 100 m / 30 s) to a floor of 200 m / 1 min. | Source map | config `S7_*`; `sessions.py: size_main_set, halve_rep` |
| A-46 | Short-track session content (build Z4 1 km reps + Z3 tempo, peak Z5 400 m / Z4 2 km reps, race-week 1 km reps). Direction supported by Campos et al. (2022), p. 311; Smyth et al. (2022), Fig. 1; Knopp et al. (2024), pp. 9, 11. | Source map | config `ST_*`; `sessions.py: select_workouts, make_main_set` |
| A-47 | P2 minimum plan length of 6 weeks (5K/10K) and 9 weeks (HM), an own rule built on Daniels (2022), Fig. 10.2. | Source map | config `MIN_WEEKS` |
| A-48 | G2 scales each hard session's main-set **allowance** by f, then S7 re-derives whole reps (rather than scaling the rounded reps, which would lose a rep on every cut). G3 also re-checks **L1** and **S4** against the actual (cut) week km: long-run excess moves to the easy runs (same Z2 load, same km); a main set over its S4 cap is re-sized down. | Build | `sessions.py: main_set_allowance`; `governor.py: _scale_week, _g3_s4, _g3_long_run` |
| A-49 | **G2 factor by bisection.** The brief's f = 1.5 × chronic ÷ load assumes the whole week scales, but warm-up and cool-down never scale and reps change in whole steps. So the brief's iteration only approaches 1.5 from above, runs out of its 10 iterations, and the A-27 last resort then converts a hard session over a tiny residual: 14 conversions across the personas, 9 of them over less than 0.0001 ACWR above the cap (largest 0.0011). The default uses the **largest single f ≤ 1** for which the scaled week has ACWR ≤ 1.5. For a week with no hard sessions this equals the brief's formula exactly (the G2 worked check is unchanged). The literal formula is kept as `G2_FACTOR_METHOD = "literal"`. | Build | `governor.py: g2_factor`; config `G2_FACTOR_METHOD`, `G2_BISECT_STEPS`, `G2_MIN_FACTOR` |
| A-50 | **S1 weekly slot layout per capacity.** Fixed day-offset templates relative to the runner's chosen long-run day (`0 = LONG`; Conservative `3 = HARD, 5 = EASY`; Standard `2 = HARD, 4 = EASY, 5 = HARD`; Progressive `1 = EASY, 2 = HARD, 4 = EASY, 5 = HARD`). | Brief §4 / Reconciled Dec 2026 | `sessions.py: build_week`; config `LAYOUT` |

*(Resolved 26 Dec 2026: `KNOPP_WEEKLY_INCREASE_PCT` [5–9%] is now attributed directly to Knopp et al. [2024, Results p. 9, Conclusions point 3], and `LAYOUT` is registered above as `A-50`. No `SOURCE: TBC` tags remain in Component 2.)*

## Source-map rows not implemented in Component 2

- **"S1: Sunday fallback" (Daniels, 2022, Ch. 10).** The brief has no Sunday fallback rule (`long_run_weekday = None` falls back to the race weekday, A-43), so none is implemented.
- **"Missed-session priority" (Daniels, 2022, Ch. 10).** Not implemented. The Component 3 brief adjusts whole weeks (K1 scales next week's volume); it has no rule for which missed session to make up.

## Secondary citations

Bosquet et al. (2007), Midgley et al. (2007) and Boullosa et al. (2020) are reached only
through Knopp et al. (2024). Cite them as secondary ("as cited in Knopp et al., 2024")
and never put them in the reference list.

---

# Pipeline handoff (Component 1 -> Component 2): own-design rules (P-n)

| ID | Rule | Origin | Code location |
|---|---|---|---|
| P-1 | **Marathon finishers skip the entry minimum.** A runner with a marathon personal best has shown they can finish one, so the Component 1 -> 2 handoff sets `override_entry_minimum = True`; Component 2 (unchanged) then builds the plan with a `BELOW_ENTRY_MINIMUM` warning instead of refusing it (V4, A-11, A-35). First-timers keep the entry check. Reason: 60% of the test-set runners are below the 25 km/week marathon minimum (48.6% sit at exactly 20.0 km/week, a floor in the synthetic data), although all of them finished a marathon in the data. With P-1, only first-timers below the minimum are refused (about 8% of the test set). | Naji (21 Nov 2026) | `pacu/handoff.py: build_plan_inputs` (used by `scripts/full_pipeline_demo.py` and the app, which passes `RunnerProfile.marathon_finisher`) |
| P-2 | **Riegel exponent 1.06 (convention, not fitted).** Cross-distance times use Riegel's power law (form from Riegel, 1981, Table 1, p. 286) with exponent 1.06, the common calculator default (Vickers & Vertosick, 2016, Methods). Riegel (1981) does not give 1.06 for any general group: world-class runners are 1.08 (p. 286, text and Table 1); 1.05–1.06 is men aged 40–70 from age-group records. Known bias (Vickers & Vertosick, 2016, Abstract; Table 4): for recreational runners, 1.06 makes a marathon predicted from a shorter race too fast (≥ 10 min for about half of runners), while up to the half marathon it is well calibrated. Effect in PACU, which converts in two directions: (a) persona fixtures go 5K -> marathon, so their HM/M times are optimistic (a 30:00 5K gives a 4:47:43 marathon at 1.06 vs 5:00:16 at 1.08); (b) the Component 1 pipeline goes marathon -> shorter, so its 5K/10K/HM times and the Z4/Z5 paces built from them are slower than at 1.08, i.e. conservative (4:51:25 marathon: 5K 30:23 vs 29:06, about 15 s/km; HM about 5 s/km). Kept because it is the published default and the dataset is marathon-only; reported as a limitation. | Naji (21 Nov 2026) | `src/riegel.py`; `personas/loader.py: RIEGEL_EXPONENT` |
| P-3 | **A personal best from any distance, converted to a marathon equivalent.** The model's `personal_best_minutes` was trained on marathon personal bests only. In the app a runner can give a 5K, 10K, half-marathon or marathon personal best; a non-marathon time is converted to a marathon time with the same Riegel 1.06 (P-2) and that value goes into the model (`RunnerProfile.pb_marathon_min`). A non-marathon personal best does **not** count as a marathon finish for P-1, so the entry check still applies. Known bias: this is the direction Vickers & Vertosick (2016, Abstract; Table 4) found too fast for recreational runners (a 25:00 5K gives a 3:59:47 marathon at 1.06 vs 4:10:14 at 1.08), so the prediction and the plan paces built from it lean optimistic. The typical error (10.32 min) was measured on marathon personal bests in the synthetic test set only; for a converted personal best it is not measured, so the app says so and shows the with-PB and no-PB errors for reference. Reason: most recreational runners have a 5K or 10K time but no marathon. | Naji (25 Nov 2026) | `pacu/handoff.py: RunnerProfile.pb_distance, pb_marathon_min, marathon_finisher, pb_minutes_from_hms`; `app/streamlit_app.py` page 1 |

---

# Component 3: own-design assumptions (B-n)

Every own-design choice in `components/component3/` is listed here with its code
location. Numbers live in `components/component3/config.py`. Component 3 uses the
prefix **B-** so it never clashes with Component 2's A- list.

These are **Naji's own design**, not literature-derived. Literature supports only what
the `# LIT:` tags in `config.py` say (Component 3 brief, Section 11): Connor et al.
(2022) for the closed-loop structure, the catch-up baseline, the SC8 noise model, the 30
simulations, RMSE and PΔv, and measuring the error in any unit; Zhou & Zhou (2025) for
ACWR > 1.5; Smyth et al. (2022) for ACWR = this week / mean of the previous 4 weeks;
Feely et al. (2023) for the 7-day break trigger only; Campos et al. (2022) for RPE 5-6 =
moderate.

**Origin** column:
- *Brief §10*: listed in the Component 3 build brief, Section 10 (B-1 to B-17 as updated with Naji on 20 Nov 2026).
- *Plan*: decided with Naji when the file plan was approved (20 Nov 2026).
- *Build*: a decision taken during implementation while Naji was away. **Flagged for his review.**
- *Naji (date)*: decided by Naji after the build.

| ID | Assumption (name in bold) | Origin | Code location |
|---|---|---|---|
| B-1 | **Missing check-in default.** A missing check-in: recovery band treated as Moderate (no R3, U1 cannot fire), pain = False, note `NO_CHECKIN`. | Brief §10 | `measures.py: recovery_band, measure_week`; `engine.py: _process_week` |
| B-2 | **No hard session passes M5.** M5 (hard-session effort) passes automatically in a week with no planned HARD session. | Brief §10 | `measures.py: measure_week` |
| B-3 | **Re-plan start date.** The R2 re-plan starts the next day; Component 2 (A-7) anchors weeks on race day, so the new weeks stay on the same grid and still end on race day. `resume()` starts on its `as_of` day. | Brief §10 | `overrides.py: replan`; `engine.py: _r2, resume` |
| B-4 | **km from minutes.** When km is not logged, km = minutes / easy pace (min/km). | Brief §10 | `measures.py: log_km` |
| B-5 | **Taper recovery keeps volume.** In taper weeks R1 and R3 remove the hard sessions but keep the taper volume, via Component 2 `strip_hard_sessions()` (new `WeekSpec.hard_stripped`; easy Z2 runs, no strides). | Brief §10 | `overrides.py: apply_recovery`; C2 `engine.py: strip_hard_sessions`, `sessions.py: hard_needed, build_week` |
| B-6 | **Week-level catch-up baseline.** The Connor et al. (2022) catch-up baseline is applied at week level (next week's target minutes = planned next + planned − actual, floor 0), not session level. A 0 floor is built as `CATCHUP_FLOOR_FACTOR` because Component 2 cannot build a 0 km week. | Brief §10 | `controller.py: catch_up_factor`; `engine.py: _catch_up`; config `CATCHUP_FLOOR_FACTOR` |
| B-7 | **PΔv on weekly loads.** PΔv is computed on weekly planned loads. | Brief §10 | `simulation.py: metrics` |
| B-8 | **Controller constants.** `KP` 0.5, `DEADBAND` 0.10, `OVERDO_STREAK_MAX` 0.20, `U1_STREAK` 3, `U1_COOLDOWN_WEEKS` 4, `EASY_RPE_FLAG_COUNT` 2, `N2_WINDOW` 4, `N2_THRESHOLD` 0.70, `PAIN_PAUSE_CONSECUTIVE` 2. To be tuned with the simulation. | Brief §10 | `config.py` |
| B-9 | **Re-plan from recent km.** The R2 re-plan action (restart from the 4-week mean actual km) is own design; only the 7-day trigger is from Feely et al. (2023). | Brief §10 | `overrides.py: replan, replan_km` |
| B-10 | **Easing polarity.** Easing polarity (K1: missed minutes make next week easier and are never added back) and "no extra load for overperformance" (K3a/K3b). | Brief §10 | `controller.py: k_rules` |
| B-11 | **Next week only.** K rules change next week only; later weeks keep their levels and are protected by re-governing (H2), not by carrying the change forward. | Brief §10 | `engine.py: _process_week`; `history.py: regovern` |
| B-12 | **Adherence in minutes.** Adherence (compliance, error, K rules, N2, catch_up) is measured in minutes; session-RPE load is used only for the ACWR history (M9, H1, H2). | Brief §10 | `measures.py: measure_week`; `notes.py: n2`; `controller.py: catch_up_factor` |
| B-13 | **Tiny noisy sessions = skipped.** SC8: a session whose noisy minutes fall below 1.0 is logged as skipped. | Brief §10 | `simulation.py: generate_week`; config `SC8_MIN_DONE_MINUTES` |
| B-14 | **Hold-week recovery fallback (not needed).** Hold-week fallback to `scale_week(RECOVERY_FACTOR)`. **Not needed and not implemented:** `make_recovery_week()` accepts hold weeks (it rejects only taper and race weeks), so R1/R3 on a hold week use it directly (F3). | Brief §10 (checked) | `overrides.py: apply_recovery` |
| B-15 | **Simulated RPE rounding.** Simulated logged RPE = the zone's load RPE rounded alternately down and up, with one counter across all completed sessions and zones in date order. Test bands (whole plan 0.98-1.02, each week 0.90-1.10) were set from a check on the persona plans. | Brief §10 | `simulation.py: RpeCounter`; `tests/test_c3_simulation.py` |
| B-16 | **Direction check.** In each week where K1 changed next week, next week's post-governor load is compared with the same week built without the change (same H1 history, same governor), not with the original plan. Excluded and counted separately: next week is race week, plan paused, an R rule fired first, no next week. Build detail: the "without" version also drops the K4 cap (when K1 and K4 both fire and K4 gives the lower level, K4 is applied), and equal loads are reported as *ties*. Criterion (Naji, 21 Nov 2026): easing never makes next week heavier (0 fails); ties count as passing and are reported separately. | Brief §10 + Naji (21 Nov 2026) | `engine.py: _process_week` (`next_load_counterfactual`); `simulation.py: direction_check` |
| B-17 | **Paused-week handling.** While PAUSED, each completed week gets a record with action `PAUSE`, `rules_fired = ["R1"]` and M1-M9 computed (H1 stays complete); no R2, K, U or N rules, and the daily R2 check is off. SC7: one rest week (week 9), `resume()` on the first day of week 10. | Brief §10 | `engine.py: _process_week, run_weekly_update`; `simulation.py: simulate`; config `SC7_*` |
| B-18 | **Re-plan always builds a plan.** The R2 re-plan uses `override_entry_minimum=True`, so a plan is always built and `BELOW_ENTRY_MINIMUM` passes through as a warning. If the 4-week mean km is 0: keep the old plan, note `REPLAN_FAILED`, pause. | Plan | `overrides.py: replan` |
| B-19 | **Break and re-plan details.** (a) after a re-plan or resume, M8 counts from that day, so one break triggers one re-plan; before any run, M8 counts from the day before the plan starts; (b) fewer than 4 completed weeks: mean km of those there are; (c) if Component 2 refuses the re-plan (fewer than 2 whole weeks left, A-28), the current plan is kept with notes `REPLAN_FAILED` and `BREAK_BEFORE_RACE`, without pausing. | Build | `engine.py: _anchor, _r2`; `overrides.py: replan_km, replan` |
| B-20 | **Re-govern every week.** H2 re-governs the next week and every later week after **every** processed week in adaptive and catch_up modes, not only after a change, because each week adds a new actual load to the H1 history. open_loop never re-governs. Exception: a paused week (B-17) returns before H2; `resume()` then re-plans and re-governs. | Build | `engine.py: _process_week, _catch_up`; `history.py: regovern` |
| B-21 | **Race week never changed.** F1 also protects race week when it is *next* week: a K1/K4/R1/R3 change aimed at race week becomes a note (`RACE_WEEK_UNCHANGED`); the Component 2 hooks reject race week. | Build | `overrides.py: apply_recovery`; `engine.py: _process_week`; C2 `engine.py: _reject_race_week` |
| B-22 | **Simulation design.** Scenario parameters (`SC*` constants); scenario week numbers count calendar weeks from the original plan's first week, so "week 6" keeps its meaning after a re-plan; SC5's extra run is on the first day of the week with no session; logged km = planned km × the minutes factor; the race itself is not logged; SC8 uses `random.Random(seed)` per run, so every mode sees the same noise sequence. | Build | `simulation.py: generate_week, simulate, week_number`; config `SIM_*`, `SC*` |
| B-23 | **Load-spike cap in hold weeks.** K4 also applies when next week is a hold week. F3 lists K1, R and N for hold weeks but does not exclude K4; only F2 (taper) excludes it, so K4 is kept as a safety rule. | Build | `controller.py: k_rules` |
| B-24 | **Small mechanics.** `WeeklyCheckIn.plan_version` (week labels restart after a re-plan); N2 waits for a full 4-week window (Naji, 21 Nov 2026; it first used the weeks there were); `NO_PLANNED_LOAD` leaves the streak unchanged; every threshold comparison uses `FLOAT_EPS`; an R2 inside race week is a note only and the week is processed normally; a U1 that changes no level (no volume step left before the taper) adds `U1_NO_EFFECT` and still starts the cooldown. | Build | `models.py`; `notes.py: n2`; `engine.py: _process_week` |
| B-25 | **Governor guard.** Component 2's governed load is not monotonic in the week level: a lower level can switch the workout (e.g. a continuous threshold run becomes 5-min T reps) and the A-25 10-minute cutoff then converts one version to easy but not the other, so an eased week can come out of the governor *heavier* than the unchanged week (P08 SC4 week 7: 647 vs 459). This happens with both G2 factor methods. If that happens the unchanged week is kept (note `K_GOVERNOR_GUARD`, rule `B-25`); it counts as a direction-check tie. `K_GOVERNOR_GUARD = False` shows the raw behaviour. Kept (Naji, 21 Nov 2026); the report shows the no-guard run alongside. | Naji (21 Nov 2026) | `engine.py: _process_week`; config `K_GOVERNOR_GUARD` |
| B-26 | **Pain before break.** The brief contradicts itself (§4.2 lists R1 first; §5 runs the daily R2 check first). Decision: pain first. If a completed week has both a 7-day break and a pain check-in, R1 handles the week (recovery week, or pause on the 2nd pain week in a row; note `BREAK_WITH_PAIN`) and R2 does not re-plan; if the runner is still not running the next week, R2 fires then. A break detected mid-week, before that week's check-in exists, still triggers R2; if a pain check-in is already known for that week, the re-plan keeps the pain advisory and `injury_flag = True`. | Naji (21 Nov 2026) | `engine.py: _process_week` (step 1), `_r2` |
| B-27 | **Intensity before volume.** Whenever Component 3 re-governs against actual history (H2, and every hook it calls), a week over the ACWR cap first has its hard sessions made easy runs (latest first, week km kept, re-split with S3) and only then is volume scaled. Reason: Component 2's governor keeps hard sessions (fixed warm-up minutes at high RPE) and shrinks easy volume, so a runner who keeps under-delivering load got a plan that shrank about 10% a week to near nothing (SC2 adaptive: last-4-weeks km 52% of the original, worst 11%; with B-27: about 85%, no easy run under 30 min, safety unchanged). Component 2's own plans are unchanged (the option is off by default in Component 2). It also applies in catch_up mode, so the Connor et al. baseline is re-governed with the same intensity-first governor as adaptive: the comparison is between the K rules, not between governors. `INTENSITY_FIRST_GOVERNOR = False` restores the earlier behaviour; the pre-change state is git tag `before-e-prime`. Own design, no literature claim. | Naji (21 Nov 2026) | C2 `governor.py: _intensity_first, govern_week(intensity_first)`; hooks' `intensity_first`; C3 config `INTENSITY_FIRST_GOVERNOR`; `history.py`, `engine.py`, `overrides.py` |
| B-28 | **Runner-caused spikes only.** K4 (load-spike cap) fires only when the runner's actual ACWR is above 1.5 AND they ran clearly more minutes than planned (e > DEADBAND, i.e. a K3a or K3b week). A spike the plan itself prescribed was already checked by the governor, and whole-number RPE noise sits in load, not minutes; before this, a perfect runner tripped K4 9 times and lost progression (U1). The threshold is the existing K2 band (B-8), not e > 0: logged minutes are rounded (2 decimals in the CLI's JSON, whole minutes from a watch), so a perfect week can show e of about +0.00001, and with e > 0 the CLI replay fired K4 where the simulation did not (Naji, 21 Nov 2026). Trade-off: an overshoot inside the band (up to +10%) that tips ACWR over 1.5 is not capped by K4; H2 still re-governs every future week against the actual history. Consequence: K4 fires only with K3a/K3b, never with K1 or K2, so the brief's "K1 + K4 together" case no longer arises. | Naji (21 Nov 2026) | `controller.py: k_rules` |
| B-29 | **U1 needs two normal weeks.** U1 (step forward) fires only when both the week just finished and next week are normal weeks, so never straight after a recovery or hold week. Reason: an easy recovery week says little about readiness to progress faster, and the week after a recovery week is already a V2 step, so firing U1 there stacked two steps (19 of 32 U1 firings for the perfect runner did this). | Naji (21 Nov 2026) | `progression.py: u1_eligible` |

## Component 2 additions made for Component 3 (Component 3 brief, Section 7.2)

`scale_week`, `cap_week_level`, `advance_progression`, `regovern_from` and
`strip_hard_sessions` in `components/component2/engine.py`, plus `WeekSpec.hard_stripped`,
`WeekSpec.c3_rules` and `WeekSpec.c3_notes` (so Component 3 changes survive every
rebuild) and `governor["load_before"]` (the pre-governor load, for catch_up's
pre-governor ACWR). Each hook takes an optional `load_history` so Component 3 governs
against actual loads in one rebuild. With Component 3 unused, all 14 persona plans are
byte-identical (`tests/test_c3_api.py: test_persona_output_unchanged_without_c3`).

`advance_progression` (U1): the normal-week levels from next week onward shift one place
left and the last level repeats, so the V3 peak and the taper (A-8 reference = last
normal week) do not change. A P4 recovery week whose previous week changed is re-set to
80% of it. U1 never lowers a level.

`scale_week` keeps V3: a factor above 1 (only catch_up mode uses one) never takes the
level above the peak target, or above the current level if that is already higher (A-6);
the week's trace then shows `V3`. The hooks record a `C3:` trace entry only when they
actually change the week, and a new level change replaces the notes of an earlier one.

**Findings about Component 2 surfaced by Component 3 (for Naji's review, not changed):**
(1) Governed load is not monotonic in week level (see B-25). (2) The A-49 bisection does
not always return the largest factor that brings ACWR to 1.5, because load can rise as
the factor falls (fewer, longer reps become more, shorter ones after S7 halving); an
independent check found P04 week 6 at a 50% history: bisection 0.3054, but 0.3525 also
works. (3) Very deep G2 cuts (low chronic load after missed weeks) give weeks that meet
every rule but are odd training, e.g. a 2.2 km long run next to 3 x 1 min threshold reps.

---

# Heat Engine: own-design assumptions (E-n)

Brief: `..\Claude outputs\heat-engine-claude-code-prompt.md` (Section 10). Prefix E- ("environment").
Every number is in `components/heat/config.py`. **Literature status:** all Section 11 sources were read on 21 Nov 2026; locations and two flags (the 0.019 upper bound and the W4 table's attribution) are in `docs/04-citations-and-sources.md`.

| ID | Assumption | Origin | Code location |
|---|---|---|---|
| E-1 | **Coordinates rounded to 1 decimal (~11 km)** before storage and API calls. Roughly the weather-model grid; keeps location at area level (PDPA data minimisation). Only the city name and rounded coordinates are stored. | Brief | `location.py: round_coord, make_location`; config `COORD_DECIMALS`; `pacu/runner.py` (home fields) |
| E-2 | **No weather -> effort guidance**, never normal pace targets ("Weather unavailable, so run by effort today"). | Brief | `advice.py: advise` (W2 branch) |
| E-3 | **Window pace from the mean WBGT, window level from the highest hourly WBGT** (safety errs high). | Brief | `window.py: window`; `advice.py` |
| E-4 | **Baseline = the runner's own usual conditions**: 30-day median WBGT at the usual run time at home, not the cool optimum from the literature (the entered easy pace was already run in that heat). The value for each day is the hour containing the usual run time (W5 convention). Recomputed only for a new plan version (R2 re-plan or resume). | Brief | `baseline.py`; config `BASELINE_DAYS`; `pacu/heat.py: ensure_baseline` |
| E-5 | **No faster targets when cooler than the baseline.** | Brief | `advice.py: adjusted_pace` |
| E-6 | **HEAT_PACE_COEF = 0.010 per C** placeholder inside 0.006 to 0.019. Lower bound reproduced from Inoue et al. (2026), Table 3 Model 2: +15.74 min for +11.0 C sWBGT on a 223.3 min mean = 0.64%/C, but that is the cool range (11 -> 22 C); the same table gives 1.18%/C for 22 -> 31.5 C, the range Malaysian runners train in. Upper bound 0.019 from Tan et al. (2022) is FLAGGED: not reproducible from the text (no mean finish time) and the +559 s per +1.5 C Twb compares morning (0400) with evening (1800) races, so it includes a time-of-day effect. Applying a Twb- or sWBGT-based slope to WBGT is own design. Final value pending EV5. | Brief | config `HEAT_PACE_COEF`, `EV5_COEFS` |
| E-7 | **Effort mode from L4 (WBGT >= 28).** Supported by the W4 table ("above 28 ... endurance races should be avoided") and the ACSM (1975) rule as cited in Ely et al. (2007), p. 491. | Brief | config `EFFORT_MODE_MIN_LEVEL`; `advice.py` |
| E-8 | **ALLOWED_RUN_HOURS 05:00-21:00** (start times on the hour, both ends included), **BEST_TIME_MIN_GAIN 1.0 C**. | Brief | config; `advice.py: best_start` |
| E-9 | **Swaps keep the planned minutes; the Heat Engine never edits the plan.** If "rest" is chosen, Component 3 counts the session as skipped and eases next week: known limitation (no "skipped for heat" reason yet, future work). | Brief | `advice.py` (W10) |
| E-10 | **W13 changes messages only.** M5 still blocks U1 after hot hard sessions (conservative: amateurs tolerate heat less well, Racinais et al., 2023, p. 20). W13 is skipped on PAUSE records (nothing is adjusted then) and runs in every controller mode, so catch_up can also get the HARD_RPE_HIGH_IN_HEAT note. | Brief | `components/component3/heat_notes.py` |
| E-11 | **Replay only maps to days at least 7 days old** (Historical API delay), using the same month and day of the most recent such year; 29 Feb -> 28 Feb. Answer to the brief's Section 8 question, approved by Naji (21 Nov 2026). | Build + Naji | `provider.py: map_replay_date`; config `ARCHIVE_LAG_DAYS` |

**Implementation notes (not design choices):** the WBGT library (pywbgt 3.0.7, Wodzicki, GPL-3.0)
runs with its own defaults for the 10 m -> 2 m wind conversion, stability class, minimum wind speed
(2 knots) and the urban flag (rural). Open-Meteo radiation is the mean of the preceding hour, so the
library gets `avg = 60 min` (solar geometry centred in that hour), while W5 treats each hourly value
as covering [hour, hour + 1). For replayed or date-mapped weather, WBGT is computed on the real
date (sun position matching the measured radiation) and then moved to the requested date.
