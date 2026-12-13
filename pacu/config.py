"""Stage 4 prototype settings.

Tags as in the components: SOURCE (traceable to a file), DEFINITION (a fact or naming
choice), UI DEFAULT (a pre-filled form value the runner can change; never a design rule).
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# DEFINITION: the app model, notebook 02 HistGradientBoosting (the same model as
# scripts/full_pipeline_demo.py). models/model_tuned.joblib is 0.03 min better on CV
# (results/tuning_v2_report.md) and is not used, to keep the demo and the app identical.
MODEL_PATH = ROOT / "models" / "model.joblib"

# DEFINITION: one JSON file per runner. Git-ignored (personal data, even if made up).
DATA_DIR = ROOT / "app_data" / "runners"

# DEFINITION: min and max of each input in the cleaned training data (dataset/clean.csv,
# 77,577 rows, notebook 01). Outside these the model extrapolates: the app warns and still
# predicts. weekly_km ~20 and long run 15 km are floors in the synthetic data (weekly_km min
# 19.956, shown to 2 decimals).
TRAINING_RANGE = {
    "age": (18, 65),
    "bmi": (18.0, 29.9),
    "weekly_km": (19.96, 96.9),
    "runs_per_week": (3, 7),
    "long_run_distance_km": (15.0, 41.2),
    "resting_heart_rate_bpm": (45, 80),
    "running_experience_months": (6, 240),
    "personal_best_minutes": (132.0, 377.0),
}
GENDERS = ("Female", "Male", "Non-binary")  # DEFINITION: categories in the training data

# SOURCE: results/tuning_v2_report.md, test-set table, "Current model (notebook 02, HGB)":
# MAE 10.32 min for runners with a marathon PB, 16.34 min for first-timers. Shown to the
# runner as "typical error" (mean absolute error), not as a confidence interval.
TYPICAL_ERROR_MIN = {"has_pb": 10.32, "first_timer": 16.34}

# UI DEFAULTS (pre-filled values only)
DEFAULT_PLAN_WEEKS = 16  # race date suggested 16 weeks after the start date
DEFAULT_RECOVERY_ANSWER = 4  # each recovery question pre-set to 4 of 5
EASY_PACE_HINT_OFFSET_S = 60.0  # suggested easy pace = predicted marathon pace + 60 s/km
#   (the same demo input as scripts/full_pipeline_demo.py; the runner should replace it)

RECOVERY_QUESTIONS = (  # DEFINITION: wording of Component 2's three questions (sleep, muscles, freshness)
    "How well have you slept this week?",
    "How recovered do your muscles feel?",
    "How fresh and energetic do you feel?",
)
RECOVERY_SCALE = "1 = very poor, 5 = very good"  # DEFINITION: Component 2 scale 1-5

# UI DEFAULT: bounds of the form fields (copied from the Streamlit prediction form, app/streamlit_app.py).
# Wider than TRAINING_RANGE on purpose: they only stop typing errors, the model still warns outside
# the training range. max_hr (0 = not given) is the optional Component 2 field of the plan form.
INPUT_LIMITS = {
    "age": (10, 99),
    "bmi": (12.0, 45.0),
    "weight_kg": (25.0, 250.0),
    "height_cm": (100.0, 250.0),
    "weekly_km": (0.0, 250.0),
    "runs_per_week": (1, 14),
    "long_run_km": (0.0, 60.0),
    "resting_hr": (30, 120),
    "experience_months": (0, 600),
    "max_hr": (0, 230),
}
RECOVERY_RANGE = (1, 5)  # DEFINITION: Component 2's recovery answer scale (see RECOVERY_SCALE)
DEFAULT_SERVER_PORT = 8000  # UI DEFAULT: port the API server listens on
