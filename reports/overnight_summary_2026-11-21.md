# Overnight summary (20-21 Nov 2026)

## Done
- **Component 2 hooks** (brief §7.2): `scale_week`, `cap_week_level`, `advance_progression`, `regovern_from`, `strip_hard_sessions`. Persona plans are byte-identical when Component 3 is not used (checked independently).
- **Component 3** built in `components/component3/` (one commit per module). Assumptions B-1 to B-25 are in `ASSUMPTIONS.md`; B-19 to B-25 are build-time decisions for you to review. The README has a Component 3 section.
- **Tests:** 455 passed before the last fixes. The hook and rule tests (84) pass after them. A full re-run (tests + simulation + demo) was still running when the session stopped: re-run `python -m pytest -q` and `python scripts/simulate.py`, then commit the regenerated `reports/c3_*`.
- **Simulation:** `reports/c3_simulation.md`, 1443 runs. Planned ACWR never above 1.5. Direction check: 1637 pass / 374 tie / 0 fail, with the B-25 guard used 94 times. With the guard off there would be 80 fails.
- **Full pipeline demo** (C1 -> C2 -> C3): `reports/full_pipeline_current.md`. Re-run it, because the demo script was fixed after the last run.
- **Component 1 retuning:** `scripts/tune_component1.py`. The quick run (20% budget) chose a tuned XGBoost: CV MAE 11.10 vs 11.13 for the current model, test MAE 11.10 vs 11.12. That is about 2 seconds, effectively a noise floor. A full-budget run was started; if it finished, see `results/tuning_v2_report.md` and `models/model_tuned.joblib`. The current `models/model.joblib` is unchanged.
- **Three independent evaluations** are in the side-session notes folder: `eval_component2.md`, `eval_component3.md`, `eval_pipeline.md`.

## Serious finding: plans collapse when a runner under-delivers
In SC2, P08's marathon plan ends with four 5.5-minute runs before race day, yet every check passes. Three things combine:
1. Re-governing every week against actual history (B-20).
2. Levels that keep climbing (B-11).
3. Component 2's G2 governor over-cutting (bisection is not monotonic; weeks are cut to ACWR 0.44).

Once a runner does less than about two-thirds of the plan, the plan spirals down. This needs your decision: a level floor, re-governing only after a change, or a governor fix (scan-then-bisect).

## Decisions you need to make
- The plan collapse above.
- R1 vs R2 precedence. The brief contradicts itself (§4.2 says R1 first, §5 says R2 first); the code follows §5. As a result, a runner with pain who stops running gets a re-plan and no pain advisory.
- B-25 guard, and whether ties count as direction-check passes.
- B-20: re-govern every week, or only after a change.
- A K4 margin. Whole-number RPE makes a perfect runner trip K4.
- Whether U1 may fire while processing a recovery week.
- The N2 short window (B-24).
- 60% of test-set runners fall below the 25 km marathon entry minimum (A-35).
- Riegel 1.06 has no verified source.
- Notebook 02 picks its best model on the test set. The tuning script selects on CV.

## Left to do
- Add the evaluator's missing tests (N1, N2, B-25, NO_PLANNED_LOAD, pain vs break) and fix two always-true assertions.
- Fix the failed mid-week `resume()` that drops a week's record.
- Fix the report labels: "peak / target" should use post-governor km; open_loop ACWR should be measured against actual history; the U1 governor metric; the R1 count, which includes paused weeks.
- Update `docs/02` (the controller now acts on minutes, not load) and `docs/04` (Connor, Beato & O'Neill, 2022, JSAMS 25 is verified from the corpus; team-sport context). Qualify the Smyth tag (secondary: Barros/Bowen).
