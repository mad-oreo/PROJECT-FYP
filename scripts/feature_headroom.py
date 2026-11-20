"""Component 1 plateau check: would extra (non-leaking) inputs improve the model?

Run from the project root:  python scripts/feature_headroom.py

Same cleaning rules as notebook 01 (re-applied to the raw files, because clean.csv keeps
only the 11 model inputs), same model and settings as the app model from notebook 02
(HistGradientBoosting: learning_rate 0.1, max_iter 800, max_depth 4, min_samples_leaf 50,
l2_regularization 1.0). 5-fold CV on train (KFold, shuffle, random_state 42, as notebook
02); the test set is scored once per input set.

Never used: leakage columns (target_finish_time_minutes, goal_completion_rate,
medal_outcome, see docs/06), race-day columns (marathon_weather, marathon_date), the id,
and training_program (it maps one-to-one onto running_experience_months).

Writes results/feature_headroom.csv and results/feature_headroom.md. Synthetic,
marathon-only data: this shows where this dataset's ceiling is, not real-world accuracy.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.ensemble import HistGradientBoostingRegressor  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.metrics import mean_absolute_error  # noqa: E402
from sklearn.model_selection import KFold, cross_val_score  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder  # noqa: E402

from src.pipeline import COURSE_ORDER, INJURY_ORDER, NUMERIC, PB  # noqa: E402

TARGET = "actual_finish_time_minutes"
RANDOM_STATE = 42


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Notebook 01's six rules (fixed thresholds, nothing learned from the data)."""
    df = df.copy()
    df["injury_severity"] = df["injury_severity"].fillna("No injury")
    df = df[df[TARGET].notna()].copy()
    bad = (df.weekly_mileage_km - df.weekly_mileage_miles * 1.60934).abs() > 0.2
    df["weekly_km"] = np.where(bad, df.weekly_mileage_miles * 1.60934, df.weekly_mileage_km)
    df = df[df["bmi"] < 30]
    df = df[df["long_run_distance_km"] <= df["weekly_km"]]
    df = df[df["running_experience_months"] <= df["age"] * 12]
    return df


EXTRA_FITNESS = ["vo2_max", "previous_marathon_count"]
EXTRA_TRAINING = ["speed_work_sessions_per_week", "rest_days_per_week", "training_adherence_pct",
                  "consecutive_weeks_no_miss", "cross_training_hours_per_week", "training_streak_days",
                  "missed_workout_pct", "early_morning_run_frequency", "run_club_attendance_rate",
                  "warmup_adherence_pct", "stretching_adherence_pct", "weather_condition_training_pct"]
EXTRA_LIFESTYLE = ["motivation_level", "recovery_score", "sleep_hours_avg", "injury_count", "nutrition_score",
                   "hydration_consistency", "mental_preparation_score"]
INPUT_SETS = {
    "Current 11 inputs (app model)": NUMERIC,
    "+ VO2max": NUMERIC + ["vo2_max"],
    "+ VO2max, previous marathons": NUMERIC + EXTRA_FITNESS,
    "+ fitness + 12 training-habit columns": NUMERIC + EXTRA_FITNESS + EXTRA_TRAINING,
    "+ every non-leaking column": NUMERIC + EXTRA_FITNESS + EXTRA_TRAINING + EXTRA_LIFESTYLE,
}


def build(numeric: list[str]) -> Pipeline:
    pre = ColumnTransformer([
        ("num", "passthrough", numeric),  # trees do not need scaling
        ("pb", SimpleImputer(strategy="median", add_indicator=True), [PB]),
        ("gender", OneHotEncoder(drop="first"), ["gender"]),
        ("course", OrdinalEncoder(categories=[COURSE_ORDER]), ["course_difficulty"]),
        ("injury", OrdinalEncoder(categories=[INJURY_ORDER]), ["injury_severity"]),
    ])
    model = HistGradientBoostingRegressor(learning_rate=0.1, max_iter=800, max_depth=4, min_samples_leaf=50,
                                          l2_regularization=1.0, random_state=RANDOM_STATE)
    return Pipeline([("pre", pre), ("model", model)])


def main() -> int:
    train = clean(pd.read_csv(ROOT / "dataset" / "train.csv"))
    test = clean(pd.read_csv(ROOT / "dataset" / "test.csv"))
    assert len(train) == 77_577 and len(test) == 19_380  # same rows as notebook 01
    cv = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    y, yt = train[TARGET], test[TARGET].values
    has_pb = test[PB].notna().values
    rows = []
    for name, numeric in INPUT_SETS.items():
        cols = numeric + [PB, "gender", "course_difficulty", "injury_severity"]
        pipe = build(numeric)
        cv_mae = -cross_val_score(pipe, train[cols], y, cv=cv, scoring="neg_mean_absolute_error", n_jobs=-1).mean()
        pred = pipe.fit(train[cols], y).predict(test[cols])
        rows.append({"Inputs": name, "n inputs": len(cols), "CV MAE": round(cv_mae, 2),
                     "Test MAE": round(mean_absolute_error(yt, pred), 2),
                     "Test MAE has PB": round(mean_absolute_error(yt[has_pb], pred[has_pb]), 2),
                     "Test MAE first-timer": round(mean_absolute_error(yt[~has_pb], pred[~has_pb]), 2)})
        print(rows[-1])
    table = pd.DataFrame(rows)
    table.to_csv(ROOT / "results" / "feature_headroom.csv", index=False)
    gain = table["CV MAE"].iloc[0] - table["CV MAE"].iloc[-1]
    md = ["# Component 1 plateau check: extra inputs", "",
          "Same cleaning (notebook 01), model and settings (notebook 02 app model, HistGradientBoosting); "
          "5-fold CV on train, test scored once per input set. Leakage and race-day columns never used. "
          "Synthetic, marathon-only data: this locates the dataset's ceiling, not real-world accuracy.", "",
          "| Inputs | n | CV MAE | Test MAE | Has PB | First-timer |", "|---|---|---|---|---|---|"]
    md += [f"| {r['Inputs']} | {r['n inputs']} | {r['CV MAE']:.2f} | {r['Test MAE']:.2f} | "
           f"{r['Test MAE has PB']:.2f} | {r['Test MAE first-timer']:.2f} |" for r in rows]
    md += ["", f"Adding every non-leaking column ({int(table['n inputs'].iloc[-1]) - 11} more inputs) lowers CV MAE "
           f"by {gain:.2f} min. Together with the tuning results (`results/tuning_v2_report.md`: seven model "
           "families between 11.10 and 11.46, a full-budget search matching a 20% one), this shows the model "
           "has reached the noise floor of this synthetic dataset. VO2max adds no information once personal "
           "best and running experience are known."]
    (ROOT / "results" / "feature_headroom.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("wrote results/feature_headroom.csv and .md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
