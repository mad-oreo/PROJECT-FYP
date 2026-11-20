"""End-to-end demo: Component 1 -> Component 2 -> Component 3.

Run from the project root:  python scripts/full_pipeline_demo.py [--model models/model.joblib] [--tag current]

1. Component 1: the saved model (``models/model.joblib``) predicts a marathon finish
   time for four runners from the test set (``dataset/clean_test.csv``), picked by a
   fixed rule (no cherry-picking): the has-PB runners at the 25th, 50th and 75th
   percentile of predicted time, and the median first-timer (no PB).
2. Riegel conversion (``src/riegel.py``, exponent 1.06) gives 5K / 10K / HM / M times.
   NOTE: the cross-distance method is still an open decision (CLAUDE.md, next action 1);
   Riegel is what the code uses today.
3. Component 2 builds a marathon plan (and a half-marathon plan for the median runner).
4. Component 3 runs the plan week by week under SC1 (perfect), SC2 (misses one session a
   week), SC4 (steady 70%) and SC8 (random disturbance, seed 0), adaptive mode.

HANDOFF RULE P-1 (Naji, 21 Nov 2026; see ASSUMPTIONS.md): a runner with a marathon personal
best has shown they can finish, so the Component 1 -> 2 handoff sets override_entry_minimum
and Component 2 builds the plan with a BELOW_ENTRY_MINIMUM warning instead of refusing it.
First-timers (no PB) still get the entry check.

DEMO INPUTS (not design rules, chosen only so Component 2 has every input it needs; the
dataset has no easy pace, recovery answers or dates): easy pace = predicted marathon pace
+ 60 s/km; recovery answers (4, 4, 4), the same as Component 3's simulated weekly check-ins
(config SIM_DEFAULT_CHECKIN); no injury flag; start 2026-12-07, race 2027-04-11.
current_weekly_km = the runner's ``weekly_km`` from the dataset.

Writes reports/full_pipeline_<tag>.md and .json. The dataset is synthetic and
marathon-only: the predicted times demonstrate the pipeline, not real-world accuracy.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import pandas as pd  # noqa: E402

from components.component2 import PlanInputs, generate_plan  # noqa: E402
from components.component2.zones import fmt_time  # noqa: E402
from components.component3.simulation import metrics, simulate  # noqa: E402
from src.pipeline import PB, feature_list  # noqa: E402
from src.riegel import all_distances  # noqa: E402

TARGET = "actual_finish_time_minutes"
DEMO_EASY_OFFSET_S = 60.0  # DEMO INPUT, not a design rule
DEMO_RECOVERY = (4, 4, 4)  # DEMO INPUT: same as Component 3's SIM_DEFAULT_CHECKIN, so plan and check-ins agree
DEMO_START, DEMO_RACE = date(2026, 12, 7), date(2027, 4, 11)  # DEMO INPUT
SCENARIOS = ("SC1", "SC2", "SC4", "SC8")
KEY = {"5K": "5K", "10K": "10K", "21K": "HM", "42K": "M"}


def pick_runners(test: pd.DataFrame, pred: pd.Series) -> list[tuple[str, int]]:
    """Fixed rule: has-PB runners at the 25/50/75th percentile of predicted time, and the
    median first-timer. Returns (label, row index)."""
    out = []
    has = test[PB].notna()
    for q, label in ((0.25, "Has PB, fast (P25)"), (0.5, "Has PB, median (P50)"), (0.75, "Has PB, slow (P75)")):
        p = pred[has]
        target = p.quantile(q)
        out.append((label, int((p - target).abs().idxmin())))
    p = pred[~has]
    out.append(("First-timer, median", int((p - p.median()).abs().idxmin())))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "models" / "model.joblib"))
    ap.add_argument("--tag", default="current")
    args = ap.parse_args(argv)

    model = joblib.load(args.model)
    test = pd.read_csv(ROOT / "dataset" / "clean_test.csv")
    X = test[feature_list()]
    pred = pd.Series(model.predict(X), index=test.index)
    lines = [f"# Full pipeline demo: Component 1 -> 2 -> 3 ({args.tag})", "",
             f"Model: `{Path(args.model).relative_to(ROOT).as_posix()}` "
             f"({type(model.named_steps['model']).__name__}). Synthetic, marathon-only data: "
             "the times demonstrate the pipeline, not real-world accuracy.", "",
             "Demo inputs (not design rules): easy pace = predicted marathon pace + 60 s/km; recovery "
             "answers (4, 4, 4) at plan creation and in every simulated weekly check-in (Component 3 "
             "`SIM_DEFAULT_CHECKIN`); no injury flag; plan 2026-12-07 to race 2027-04-11; current km = the "
             "runner's `weekly_km`. Cross-distance conversion: Riegel power law (Riegel, 1981), exponent "
             "1.06 (`src/riegel.py`; P-2: conventional default, so the 5K/10K/HM times are on the slow, "
             "conservative side for recreational runners; Vickers & Vertosick, 2016). Handoff rule P-1: a runner with a marathon PB skips the entry "
             "minimum (the plan carries a BELOW_ENTRY_MINIMUM warning); first-timers keep the check.", "",
             "Reading the Component 3 tables: *max actual ACWR* is the runner's logged load ratio. In SC1 "
             "(perfect runner) it can sit slightly above 1.5 because logged RPE is a whole number (B-15: "
             "3/4 around a planned 3.5), so a week planned at exactly 1.5 can log a little higher; K4 then "
             "holds next week's level. *Max planned ACWR* (what the plan prescribes) never exceeds 1.5.", ""]
    out = []
    for label, i in pick_runners(test, pred):
        row = test.loc[i]
        m_min = float(pred[i])
        times = {KEY[k]: v * 60.0 for k, v in all_distances(m_min).items()}
        m_pace = times["M"] / 42.195
        targets = ["M", "HM"] if "median (P50)" in label else ["M"]
        lines += [f"## {label}: runner {row['runner_id']}", "",
                  f"- Inputs: age {row['age']}, {row['gender']}, weekly_km {row['weekly_km']:.1f}, "
                  f"runs/week {row['runs_per_week']}, long run {row['long_run_distance_km']:.1f} km, RHR "
                  f"{row['resting_heart_rate_bpm']}, experience {row['running_experience_months']} months, "
                  f"PB {'none' if pd.isna(row[PB]) else fmt_time(row[PB] * 60)}, course "
                  f"{row['course_difficulty']}, injury history {row['injury_severity']}.",
                  f"- Component 1: predicted marathon {fmt_time(m_min * 60)} (actual in the dataset "
                  f"{fmt_time(row[TARGET] * 60)}, error {m_min - row[TARGET]:+.1f} min).",
                  "- Riegel: " + ", ".join(f"{d} {fmt_time(t)}" for d, t in times.items()) + ".", ""]
        for dist in targets:
            inputs = PlanInputs(target_distance=dist, predicted_times_s=times,
                                easy_pace_s_per_km=m_pace + DEMO_EASY_OFFSET_S,
                                current_weekly_km=float(row["weekly_km"]),
                                recovery_answers=DEMO_RECOVERY, injury_flag=False, race_date=DEMO_RACE,
                                override_entry_minimum=not pd.isna(row[PB]),  # P-1
                                start_date=DEMO_START)
            plan = generate_plan(inputs)
            lines.append(f"### Component 2: {dist} plan")
            lines.append("")
            if plan.status != "OK":
                tries = [m.code[4:] for m in plan.suggestions if m.code.startswith("TRY_")]
                follow = tries[-1] if tries else None  # the longest distance Component 2 suggests
                note = ""
                if follow and follow not in targets:
                    targets.append(follow)
                    note = f". The demo follows Component 2's suggestion and builds a {follow} plan instead."
                elif follow:
                    note = f". Component 2 suggests {follow}, which is built below."
                lines += [f"Status **{plan.status}**: " + "; ".join(m.code for m in plan.warnings + plan.suggestions)
                          + note, ""]
                out.append({"runner": row["runner_id"], "label": label, "distance": dist, "status": plan.status,
                            "predicted_marathon_min": round(m_min, 1), "actual_min": float(row[TARGET])})
                continue
            s = plan.summary
            lines += [f"Status OK, capacity {plan.capacity} ({plan.c_rule}), N = {plan.N} weeks, hold weeks "
                      f"{plan.hold_weeks}, peak {s['peak_km_reached']:.1f} / target {s['peak_target_km']:.0f} km, "
                      f"G2 fired {s['g2_fire_count']}x, max ACWR {s['max_acwr']:.2f}, plan easy share "
                      f"{s['plan_easy_share'] * 100:.0f}%. Warnings: "
                      f"{', '.join(m.code for m in plan.warnings) or 'none'}.", "",
                      "Component 3 (adaptive mode):", "",
                      "| scenario | weeks | K1 | K3b | K4 | U1 | R2 | max actual ACWR | max planned ACWR | "
                      "dir pass/tie/fail | RMSE vs plan | peak km |",
                      "|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for sc in SCENARIOS:
                run = simulate(row["runner_id"], inputs, sc, "adaptive", 0, original=plan)
                mt = metrics(run)
                lines.append(f"| {sc} | {mt['weeks_processed']} | {mt['n_K1']} | {mt['n_K3b']} | {mt['n_K4']} | "
                             f"{mt['n_U1']} | {mt['n_R2']} | {mt['max_actual_acwr']:.2f} | "
                             f"{mt['max_planned_acwr']:.2f} | {mt['dir_pass']}/{mt['dir_tie']}/{mt['dir_fail']} | "
                             f"{mt['rmse']:.0f} | {mt['peak_km_given']:.1f} |")
                out.append({"runner": row["runner_id"], "label": label, "distance": dist, "scenario": sc,
                            "predicted_marathon_min": round(m_min, 1), "actual_min": float(row[TARGET]),
                            "capacity": plan.capacity, "N": plan.N,
                            "metrics": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in mt.items()},
                            "messages": [r.user_message for r in run.records]})
            lines.append("")
            ex = simulate(row["runner_id"], inputs, "SC2", "adaptive", 0, original=plan)
            lines += ["Example week-by-week messages (SC2):", ""]
            for r in ex.records[:6]:
                lines.append(f"- Week {r.week_label}: planned {r.planned_minutes:.0f} min, done "
                             f"{r.actual_minutes:.0f} min, rules {', '.join(r.rules_fired)} -> {r.action}. "
                             f"\"{r.user_message}\"")
            lines.append("")
    (ROOT / "reports" / f"full_pipeline_{args.tag}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "reports" / f"full_pipeline_{args.tag}.json").write_text(json.dumps(out, indent=1) + "\n",
                                                                     encoding="utf-8")
    print(f"wrote reports/full_pipeline_{args.tag}.md and .json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
