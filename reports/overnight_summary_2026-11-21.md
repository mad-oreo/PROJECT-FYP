# Overnight summary (20-21 Nov 2026, updated after the follow-up run)

## Done
- **Component 2 hooks** (brief §7.2): `scale_week`, `cap_week_level`, `advance_progression`, `regovern_from`, `strip_hard_sessions`. Persona plans are byte-identical when Component 3 is not used (checked independently). After review: `scale_week` keeps the V3 peak cap, and the hooks record a trace entry only when they actually change the week.
- **Component 3** built in `components/component3/` (one commit per module). Assumptions B-1 to B-26 are in `ASSUMPTIONS.md`. B-19 to B-26 are build-time decisions for you to review. The README has a Component 3 section.
- **Tests:** 464 pass (`python -m pytest -q`, about 2.5 min). This includes the evaluator's missing tests (N1, N2, B-25, no planned minutes, pain with a break, failed mid-week resume) and replacements for two always-true assertions. open_loop and catch_up are now checked on all 13 personas.
- **Simulation:** `reports/c3_simulation.md`. 1443 runs, plus 481 adaptive runs with the B-25 guard off. The runners are scripted scenarios, and the report now says so.
  - Planned ACWR is never above 1.5. Against the runner's *actual* history, open_loop prescribes more than 1.5 in 746 weeks (max 2.90); catch_up and adaptive in 0.
  - Direction check (adaptive): 1637 pass, 374 tie, 0 fail. Strict pass is **81.4%**, so the brief's 100% holds only if ties count. With the guard off: 1645 pass, 285 tie, 80 fail.
- **Full pipeline demo** (C1 -> C2 -> C3): `reports/full_pipeline_current.md`, regenerated with the fixed script. Recovery answers are now (4,4,4) both at plan creation and in the check-ins, and the "peak km" column shows post-governor km.
- **Component 1 retuning (full budget):** `results/tuning_v2_report.md`. The CV-chosen tuned XGBoost scores CV MAE 11.100 vs 11.133 for the current model. It is better on 15 of 15 paired folds, but the mean gain is 0.034 min (about 2 seconds). Test MAE is 11.10 vs 11.12. First-timers are slightly worse (16.38 vs 16.34). The model is saved as `models/model_tuned.joblib`; `models/model.joblib` is unchanged. The data has reached a noise floor.
- **Three independent evaluations** are in the side-session notes folder: `eval_component2.md`, `eval_component3.md`, `eval_pipeline.md`. Every follow-up item they raised is done (report labels, docs/02 minutes, docs/04 Connor verified, Smyth tag qualified as a secondary citation).

## Serious finding: plans collapse when a runner under-delivers
The report now shows this directly, in the "last-4-weeks km vs original" column and the "Plan collapse" table.

In SC2 (misses one session a week), adaptive prescribes on average **52%** of the original km in the last 4 weeks before race day; the worst run gets **11%**. In SC4 (steady 70%), the figures are 57% and 35%. catch_up collapses too (SC2: 67%, worst 15%). P08's marathon ends with four 5.5-minute runs before race day, and every rule still holds. Three things combine:
1. Re-governing every week against actual history (B-20) caps next week at 1.5 x recent actual load.
2. Component 2's G2 governor over-cuts. Governed load is not monotonic in the week level, because workout switches and the A-25 cutoff interact, and some weeks are cut to ACWR 0.44.
3. The skipped session becomes a larger share of a shrinking week.

**Decided (21 Nov): option E-prime, implemented as B-27.** A side experiment showed that neither re-governing only after a change nor a corrected bisection fixes it; the cause is that the governor keeps hard sessions and cuts easy volume. With B-27 (hard sessions made easy before volume is cut, only when Component 3 re-governs), SC2 keeps about 85% of the final-weeks km and safety is unchanged. Switch: `INTENSITY_FIRST_GOVERNOR`; pre-change state: git tag `before-e-prime`. After the change (full simulation): SC2 adaptive keeps 85% of the final-weeks km (worst 60%), SC4 79% (worst 71%), no run below 50%, 467 tests pass. Side effect: the B-25 guard is used more often (212 weeks, up from 94; with the guard off there would be 183 direction-check fails, up from 80), because the new cut order makes the governed load jump more between nearby levels. Direction check with the guard: 1623 pass / 387 tie / 0 fail (strict 80.7%).

## Decisions you need to make
- R1 vs R2 precedence. The brief contradicts itself (§4.2 puts R1 first, §5 runs the daily R2 check first); the code follows §5. B-26 now keeps the pain advisory and injury flag when both happen, but the precedence itself is your call.
- B-25 guard, and whether ties count as direction-check passes (B-16).
- B-20: re-govern every week, or only after a change.
- A K4 margin. Whole-number RPE makes a perfect runner trip K4 9 times.
- Whether U1 may fire while processing a recovery week.
- The N2 short window (B-24).
- The 4-week ACWR window: Component 2 tags it OWN DESIGN (A-42), Component 3 tags it LIT Smyth. The two should be reconciled.
- 60% of test-set runners fall below the 25 km marathon entry minimum (A-35).
- Riegel 1.06 has no verified source, yet it drives every plan's training paces.
- Notebook 02 picks its best model on the test set. The ranking is the same on CV, but the wording should change. `scripts/tune_component1.py` selects on CV.
- Whether to switch to the tuned model (2 seconds better, adds the `xgboost` dependency). Notebook 03's tie rule (within 0.5 min) says keep the current one.
