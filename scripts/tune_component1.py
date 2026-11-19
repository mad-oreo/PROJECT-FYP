"""Component 1 retuning (overnight run, 20-21 Nov 2026).

Run from the project root:  python scripts/tune_component1.py [--quick]

Same data, same 11 inputs and same preprocessing as notebook 02 (``src/pipeline.py``),
so results are comparable with ``results/best_params.csv`` and ``table1_test_overall.csv``.

Protocol (fixes one weakness of notebook 02, which picks the best model by TEST MAE):
- every choice (model family, hyperparameters, blend weights) is made on 5-fold CV MAE
  on the TRAIN set only (KFold(5, shuffle=True, random_state=42), as notebook 02);
- the test set is used once, at the end, to score the chosen model; test scores of the
  other candidates are reported for transparency but never used to choose.

Stages:
1. Wide random searches: HistGradientBoosting (squared and absolute-error loss),
   XGBoost (squared and absolute-error objective), random forest, extra trees, MLP.
2. A finer search around the best gradient-boosting settings.
3. Blends: CV-optimised non-negative weights over the out-of-fold predictions of the
   best few models (weights chosen on train folds only).

Writes results/tuning_v2_*.csv, results/tuning_v2_report.md and models/model_tuned.joblib
(the current models/model.joblib is NOT overwritten). Synthetic, marathon-only data:
scores describe this dataset only.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(max(1, (os.cpu_count() or 2) - 2)))
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.optimize import nnls  # noqa: E402
from scipy.stats import loguniform, randint, uniform  # noqa: E402
from sklearn.base import BaseEstimator, RegressorMixin, clone  # noqa: E402
from sklearn.dummy import DummyRegressor  # noqa: E402
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor  # noqa: E402
from sklearn.linear_model import LinearRegression  # noqa: E402
from sklearn.metrics import (mean_absolute_error, mean_absolute_percentage_error, r2_score,  # noqa: E402
                             root_mean_squared_error)
from sklearn.model_selection import KFold, RandomizedSearchCV, cross_val_predict  # noqa: E402
from sklearn.neural_network import MLPRegressor  # noqa: E402
from xgboost import XGBRegressor  # noqa: E402

from src.pipeline import PB, build_pipeline, feature_list  # noqa: E402

RANDOM_STATE = 42
TARGET = "actual_finish_time_minutes"
RESULTS = ROOT / "results"
N_JOBS = int(os.environ["LOKY_MAX_CPU_COUNT"])


class Blend(BaseEstimator, RegressorMixin):
    """Weighted average of fitted pipelines (weights from CV out-of-fold predictions)."""

    def __init__(self, members=None, weights=None):
        self.members = members
        self.weights = weights

    def fit(self, X, y):
        self.fitted_ = [clone(m).fit(X, y) for m in self.members]
        return self

    def predict(self, X):
        preds = np.column_stack([m.predict(X) for m in self.fitted_])
        return preds @ np.asarray(self.weights)


def evaluate(y, p):
    return {"MAE": mean_absolute_error(y, p), "RMSE": root_mean_squared_error(y, p),
            "MAPE (%)": mean_absolute_percentage_error(y, p) * 100, "R2": r2_score(y, p)}


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(RESULTS / "tuning_v2_log.txt", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def searches(quick: bool) -> dict:
    k = 0.2 if quick else 1.0
    n = lambda x: max(2, int(x * k))  # noqa: E731
    return {
        "HGB (squared)": (HistGradientBoostingRegressor(random_state=RANDOM_STATE), {
            "model__learning_rate": loguniform(0.01, 0.2), "model__max_iter": randint(200, 2500),
            "model__max_depth": [None, 3, 4, 5, 6, 8], "model__max_leaf_nodes": randint(8, 64),
            "model__min_samples_leaf": randint(10, 300), "model__l2_regularization": loguniform(1e-3, 10),
            "model__max_features": uniform(0.5, 0.5),
        }, n(60)),
        "HGB (absolute error)": (HistGradientBoostingRegressor(loss="absolute_error", random_state=RANDOM_STATE), {
            "model__learning_rate": loguniform(0.01, 0.2), "model__max_iter": randint(200, 2500),
            "model__max_depth": [None, 3, 4, 5, 6, 8], "model__max_leaf_nodes": randint(8, 64),
            "model__min_samples_leaf": randint(10, 300), "model__l2_regularization": loguniform(1e-3, 10),
            "model__max_features": uniform(0.5, 0.5),
        }, n(60)),
        "XGBoost (squared)": (XGBRegressor(tree_method="hist", random_state=RANDOM_STATE, n_jobs=1), {
            "model__n_estimators": randint(200, 2500), "model__learning_rate": loguniform(0.005, 0.2),
            "model__max_depth": randint(2, 9), "model__min_child_weight": loguniform(1, 200),
            "model__subsample": uniform(0.5, 0.5), "model__colsample_bytree": uniform(0.5, 0.5),
            "model__reg_lambda": loguniform(1e-2, 100), "model__reg_alpha": loguniform(1e-3, 10),
            "model__gamma": loguniform(1e-3, 5),
        }, n(60)),
        "XGBoost (absolute error)": (XGBRegressor(tree_method="hist", objective="reg:absoluteerror",
                                                  random_state=RANDOM_STATE, n_jobs=1), {
            "model__n_estimators": randint(200, 2500), "model__learning_rate": loguniform(0.005, 0.2),
            "model__max_depth": randint(2, 9), "model__min_child_weight": loguniform(1, 200),
            "model__subsample": uniform(0.5, 0.5), "model__colsample_bytree": uniform(0.5, 0.5),
            "model__reg_lambda": loguniform(1e-2, 100), "model__reg_alpha": loguniform(1e-3, 10),
        }, n(60)),
        "Random forest": (RandomForestRegressor(random_state=RANDOM_STATE, n_jobs=1), {
            "model__n_estimators": [200, 400], "model__max_depth": [None, 12, 16, 20, 30],
            "model__min_samples_leaf": randint(1, 40), "model__max_features": uniform(0.3, 0.7),
        }, n(16)),
        "Extra trees": (ExtraTreesRegressor(random_state=RANDOM_STATE, n_jobs=1), {
            "model__n_estimators": [200, 400], "model__max_depth": [None, 12, 16, 20, 30],
            "model__min_samples_leaf": randint(1, 40), "model__max_features": uniform(0.3, 0.7),
        }, n(16)),
        "Neural network": (MLPRegressor(early_stopping=True, max_iter=1000, random_state=RANDOM_STATE), {
            "model__hidden_layer_sizes": [(64,), (128,), (64, 32), (128, 64), (256, 128), (128, 64, 32)],
            "model__alpha": loguniform(1e-5, 1e-1), "model__learning_rate_init": loguniform(1e-4, 1e-2),
            "model__batch_size": [128, 256, 512],
        }, n(24)),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="20% of the search budget (smoke test)")
    args = ap.parse_args(argv)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "tuning_v2_log.txt").write_text("", encoding="utf-8")

    train = pd.read_csv(ROOT / "dataset" / "clean.csv")
    test = pd.read_csv(ROOT / "dataset" / "clean_test.csv")
    assert len(train) == 77_577 and len(test) == 19_380
    features = feature_list()
    X, y = train[features], train[TARGET]
    Xt, yt = test[features], test[TARGET]
    cv = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    log(f"train {X.shape}, test {Xt.shape}, n_jobs {N_JOBS}, quick={args.quick}")

    # reference: the current saved model, re-scored with the same CV
    current = joblib.load(ROOT / "models" / "model.joblib")
    oof_current = cross_val_predict(clone(current), X, y, cv=cv, n_jobs=N_JOBS)
    rows = [{"Candidate": "Current model (notebook 02, HGB)", "Stage": "reference",
             "CV MAE": mean_absolute_error(y, oof_current), "Params": str(current.named_steps["model"].get_params())}]
    oof = {"Current model (notebook 02, HGB)": oof_current}
    pipes = {"Current model (notebook 02, HGB)": current}
    log(f"reference CV MAE {rows[0]['CV MAE']:.3f}")
    lr = build_pipeline(LinearRegression())
    oof["Linear regression"] = cross_val_predict(lr, X, y, cv=cv, n_jobs=N_JOBS)
    pipes["Linear regression"] = lr
    rows.append({"Candidate": "Linear regression", "Stage": "reference",
                 "CV MAE": mean_absolute_error(y, oof["Linear regression"]), "Params": "no tuning"})

    # stage 1: wide searches
    best_search = {}
    for name, (model, space, n_iter) in searches(args.quick).items():
        t0 = time.time()
        s = RandomizedSearchCV(build_pipeline(model), space, n_iter=n_iter, cv=cv,
                               scoring="neg_mean_absolute_error", random_state=RANDOM_STATE, n_jobs=N_JOBS,
                               error_score="raise")
        s.fit(X, y)
        best_search[name] = s
        params = {k.replace("model__", ""): v for k, v in s.best_params_.items()}
        rows.append({"Candidate": name, "Stage": "1 wide search", "CV MAE": -s.best_score_, "Params": str(params)})
        res = pd.DataFrame(s.cv_results_)[["mean_test_score", "std_test_score", "params"]]
        res["mean_test_score"] *= -1
        res.sort_values("mean_test_score").to_csv(
            RESULTS / f"tuning_v2_search_{name.split(' ')[0].lower()}_{'abs' if 'absolute' in name else 'sq'}.csv",
            index=False)
        log(f"{name}: CV MAE {-s.best_score_:.3f} ({n_iter} configs, {time.time() - t0:.0f} s) {params}")

    # stage 2: finer search around the best gradient-boosting family
    gb = min((k for k in best_search if k.startswith(("HGB", "XGBoost"))), key=lambda k: -best_search[k].best_score_)
    bp = best_search[gb].best_params_
    t0 = time.time()
    if gb.startswith("HGB"):
        lr0, it0 = bp["model__learning_rate"], bp["model__max_iter"]
        fine = {
            "model__learning_rate": loguniform(lr0 / 2, lr0 * 2), "model__max_iter": randint(int(it0 * 0.6), int(it0 * 1.6) + 2),
            "model__max_depth": [bp["model__max_depth"]], "model__max_leaf_nodes": randint(max(4, bp["model__max_leaf_nodes"] - 8), bp["model__max_leaf_nodes"] + 9),
            "model__min_samples_leaf": randint(max(5, int(bp["model__min_samples_leaf"] * 0.5)), int(bp["model__min_samples_leaf"] * 1.5) + 2),
            "model__l2_regularization": loguniform(max(1e-4, bp["model__l2_regularization"] / 4), bp["model__l2_regularization"] * 4),
            "model__max_features": uniform(max(0.3, bp["model__max_features"] - 0.15), min(0.3, 1.0 - max(0.3, bp["model__max_features"] - 0.15))),
        }
    else:
        lr0, n0 = bp["model__learning_rate"], bp["model__n_estimators"]
        fine = {
            "model__n_estimators": randint(int(n0 * 0.6), int(n0 * 1.6) + 2), "model__learning_rate": loguniform(lr0 / 2, lr0 * 2),
            "model__max_depth": [max(2, bp["model__max_depth"] - 1), bp["model__max_depth"], bp["model__max_depth"] + 1],
            "model__min_child_weight": loguniform(max(1, bp["model__min_child_weight"] / 3), bp["model__min_child_weight"] * 3),
            "model__subsample": uniform(max(0.4, bp["model__subsample"] - 0.15), 0.3),
            "model__colsample_bytree": uniform(max(0.4, bp["model__colsample_bytree"] - 0.15), 0.3),
            "model__reg_lambda": loguniform(bp["model__reg_lambda"] / 4, bp["model__reg_lambda"] * 4),
            "model__reg_alpha": loguniform(bp["model__reg_alpha"] / 4, bp["model__reg_alpha"] * 4),
        }
    s2 = RandomizedSearchCV(clone(best_search[gb].best_estimator_), fine, n_iter=8 if args.quick else 40, cv=cv,
                            scoring="neg_mean_absolute_error", random_state=RANDOM_STATE + 1, n_jobs=N_JOBS)
    s2.fit(X, y)
    fine_name = f"{gb}, fine search"
    best_search[fine_name] = s2
    params = {k.replace("model__", ""): v for k, v in s2.best_params_.items()}
    rows.append({"Candidate": fine_name, "Stage": "2 fine search", "CV MAE": -s2.best_score_, "Params": str(params)})
    log(f"{fine_name}: CV MAE {-s2.best_score_:.3f} ({time.time() - t0:.0f} s) {params}")

    # stage 3: out-of-fold predictions of each family's best, then NNLS blends
    for name, s in best_search.items():
        oof[name] = cross_val_predict(clone(s.best_estimator_), X, y, cv=cv, n_jobs=N_JOBS)
        pipes[name] = s.best_estimator_
    single = sorted((mean_absolute_error(y, p), k) for k, p in oof.items() if k != "Linear regression")
    top = [k for _, k in single[:5]]
    log("top single candidates by CV MAE: " + ", ".join(f"{k} {m:.3f}" for m, k in single[:5]))
    # weights from NNLS on the OOF predictions of folds, checked by nested CV: fit weights on 4 folds' OOF,
    # score on the 5th, so the blend's CV MAE is not optimistic
    P = np.column_stack([oof[k] for k in top])
    nested = np.zeros(len(y))
    for tr, va in cv.split(X):
        w, _ = nnls(P[tr], y.values[tr])
        nested[va] = P[va] @ w
    w_all, _ = nnls(P, y.values)
    blend_name = "Blend (NNLS weights): " + " + ".join(f"{w:.2f} x {k}" for w, k in zip(w_all, top) if w > 1e-3)
    rows.append({"Candidate": blend_name, "Stage": "3 blend (nested CV)", "CV MAE": mean_absolute_error(y, nested),
                 "Params": json.dumps({k: round(float(w), 4) for k, w in zip(top, w_all)})})
    log(f"blend nested-CV MAE {mean_absolute_error(y, nested):.3f}")
    equal = P.mean(axis=1)
    rows.append({"Candidate": "Blend (equal weights, top 5)", "Stage": "3 blend", "CV MAE": mean_absolute_error(y, equal),
                 "Params": ", ".join(top)})

    table = pd.DataFrame(rows).sort_values("CV MAE").reset_index(drop=True)
    table.to_csv(RESULTS / "tuning_v2_cv.csv", index=False)

    # choose on CV MAE only; prefer a single model unless a blend beats it by more than 0.05 min
    best_single_mae, best_single = single[0]
    blend_mae = mean_absolute_error(y, nested)
    if blend_mae < best_single_mae - 0.05:
        chosen_name = "Blend (NNLS)"
        chosen = Blend(members=[pipes[k] for k in top], weights=list(w_all)).fit(X, y)
    else:
        chosen_name = best_single
        chosen = clone(pipes[best_single]).fit(X, y)
    log(f"chosen on CV: {chosen_name}")

    # is the gain over the current model real? paired per-fold MAE over 3 x 5-fold repeats (train only)
    from sklearn.model_selection import RepeatedKFold
    rkf = RepeatedKFold(n_splits=5, n_repeats=3, random_state=RANDOM_STATE + 7)
    diffs = []
    for tr, va in rkf.split(X):
        a = (chosen if chosen_name.startswith("Blend") else clone(pipes[chosen_name]))
        a = clone(a).fit(X.iloc[tr], y.iloc[tr])
        b = clone(current).fit(X.iloc[tr], y.iloc[tr])
        diffs.append(mean_absolute_error(y.iloc[va], b.predict(X.iloc[va]))
                     - mean_absolute_error(y.iloc[va], a.predict(X.iloc[va])))
    diffs = np.array(diffs)
    se = diffs.std(ddof=1) / np.sqrt(len(diffs))
    paired = {"mean_gain_min": float(diffs.mean()), "sd": float(diffs.std(ddof=1)), "se": float(se),
              "folds": len(diffs), "folds_better": int((diffs > 0).sum())}
    log(f"paired gain over current model: {paired}")

    # test set: once for the chosen model; other candidates reported for transparency only
    test_rows = []
    has_pb = test[PB].notna()
    for name in [chosen_name] + [k for k in ("Current model (notebook 02, HGB)", "Linear regression") if k != chosen_name]:
        model = chosen if name == chosen_name else clone(pipes[name]).fit(X, y)
        p = model.predict(Xt)
        for group, mask in (("All", np.ones(len(yt), bool)), ("Has PB", has_pb.values), ("First-timer", ~has_pb.values)):
            test_rows.append({"Model": name + (" (CHOSEN on CV)" if name == chosen_name else ""), "Group": group,
                              "n": int(mask.sum()), **{k: round(v, 3) for k, v in evaluate(yt[mask], p[mask]).items()}})
    mean_pred = DummyRegressor().fit(X, y).predict(Xt)
    test_rows.append({"Model": "Mean predictor", "Group": "All", "n": len(yt),
                      **{k: round(v, 3) for k, v in evaluate(yt, mean_pred).items()}})
    test_table = pd.DataFrame(test_rows)
    test_table.to_csv(RESULTS / "tuning_v2_test.csv", index=False)
    joblib.dump(chosen, ROOT / "models" / "model_tuned.joblib")
    reloaded = joblib.load(ROOT / "models" / "model_tuned.joblib")
    assert np.allclose(reloaded.predict(Xt.iloc[:5]), chosen.predict(Xt.iloc[:5]))

    md = ["# Component 1 retuning (v2)", "",
          "Same data, 11 inputs and preprocessing as notebook 02. Every choice made on 5-fold CV MAE "
          "(train set only); the test set scores the chosen model once. Synthetic, marathon-only data: "
          "scores describe this dataset only, not real runners.", "",
          "## CV MAE of every candidate (train set, minutes; lower is better)", "",
          "| Candidate | Stage | CV MAE |", "|---|---|---|"]
    md += [f"| {r['Candidate']} | {r['Stage']} | {r['CV MAE']:.3f} |" for _, r in table.iterrows()]
    md += ["", f"**Chosen on CV:** {chosen_name}. Saved as `models/model_tuned.joblib` "
           "(`models/model.joblib` from notebook 02 is unchanged).", "",
           "**Is the gain over the current model real?** Paired comparison on the train set, 3 x 5-fold "
           f"repeated CV ({paired['folds']} folds, both models refitted on each fold): mean MAE gain "
           f"{paired['mean_gain_min']:.3f} min (SD {paired['sd']:.3f}, SE {paired['se']:.3f}); the chosen model "
           f"was better on {paired['folds_better']} of {paired['folds']} folds. For scale: 0.05 min = 3 seconds "
           "on a 4-5 hour marathon.", "",
           "## Test set (scored once; the current model and linear regression for comparison)", "",
           "| Model | Group | n | MAE | RMSE | MAPE (%) | R2 |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['Model']} | {r['Group']} | {r['n']} | {r['MAE']:.2f} | {r['RMSE']:.2f} | {r['MAPE (%)']:.2f} | "
           f"{r['R2']:.3f} |" for _, r in test_table.iterrows()]
    md += ["", "Best settings per search are in the `Params` column of `results/tuning_v2_cv.csv`; every "
           "configuration tried is in `results/tuning_v2_search_*.csv`; the run log is "
           "`results/tuning_v2_log.txt`."]
    (RESULTS / "tuning_v2_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
