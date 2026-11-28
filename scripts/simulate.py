"""Component 3 simulation: Chapter 4 evidence (Component 3 brief, Section 9).

Run from the project root:  python scripts/simulate.py [--workers N]

Every Component 2 persona with status OK x every scenario (SC1-SC8) x every
controller mode (open_loop, catch_up, adaptive). SC8 runs 30 seeded times per persona
and mode. Writes
  reports/c3_simulation.md            summary tables (results only, no verdicts)
  reports/c3_simulation.csv           one row per persona x scenario x mode (SC8 aggregated)
  reports/c3_simulation_sc8_seeds.csv one row per SC8 seed
  reports/c3_traces/<persona>_<scenario>_<mode>.json   full AdjustmentRecords
                                      (SC8: seed 0 only; metrics use all 30 seeds)
No timestamps are written, so re-running with unchanged code gives identical files.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from statistics import mean
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.component2 import generate_plan  # noqa: E402
from components.component3 import config as C  # noqa: E402
from components.component3.serialize import record_to_dict  # noqa: E402
from components.component3.simulation import SCENARIO_NAMES, SCENARIOS, metrics, simulate  # noqa: E402
from personas.loader import all_personas  # noqa: E402

REPORTS = ROOT / "reports"
TRACES = REPORTS / "c3_traces"
MODES = ("open_loop", "catch_up", "adaptive")
SUM_KEYS = ("dir_pass", "dir_tie", "dir_fail", "dir_excluded", "planned_acwr_over_cap")


def _job(args: tuple[str, str, str, int]) -> tuple[tuple[str, str, str, int], dict[str, Any], list[dict], dict]:
    pid, scenario, mode, seed = args
    personas = {m["id"]: i for m, i in all_personas()}
    if mode == "adaptive_noguard":  # B-25 guard off: direction check only, no trace
        run = simulate(pid, personas[pid], scenario, "adaptive", seed, K_GOVERNOR_GUARD=False)
        return args, metrics(run), [], None
    run = simulate(pid, personas[pid], scenario, mode, seed)
    trace = None
    if seed == 0:
        trace = {
            "persona": pid, "scenario": scenario, "scenario_name": SCENARIO_NAMES[scenario], "mode": mode,
            "seed": seed, "metrics": _round(metrics(run)),
            "final_status": run.state.status, "plan_versions": run.state.plan_version,
            "resume_notes": run.resume_notes,
            "records": [record_to_dict(r) for r in run.records],
        }
    extra = []  # B-15 check: weekly actual / planned load of the perfect runner
    if scenario == "SC1" and mode == "adaptive" and seed == 0:
        extra = [r.actual_load / r.planned_load for r in run.records if r.planned_load > 0]
        extra.append(sum(r.actual_load for r in run.records) / sum(r.planned_load for r in run.records))
    return args, metrics(run), extra, trace


def _round(d: dict[str, Any]) -> dict[str, Any]:
    return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in d.items()}


def aggregate_sc8(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """SC8 over 30 seeds: max of maxima, sum of pass/fail counts, mean of everything else."""
    out: dict[str, Any] = {}
    for k in rows[0]:
        vals = [r[k] for r in rows if r[k] is not None]
        if not vals:
            out[k] = None
        elif k.startswith("max_"):
            out[k] = max(vals)
        elif k in SUM_KEYS:
            out[k] = sum(vals)
        else:
            out[k] = mean(vals)
    return out


def _f(x: Any, nd: int = 2) -> str:
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def md_table(header: list[str], rows: list[list[str]]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    args = ap.parse_args(argv)

    personas = all_personas()
    ok = [m["id"] for m, i in personas if generate_plan(i).status == "OK"]
    skipped = [m["id"] for m, i in personas if m["id"] not in ok]
    jobs = []
    for pid in ok:
        for sc in SCENARIOS:
            for mode in MODES + ("adaptive_noguard",):
                for seed in (range(C.SC8_RUNS) if sc == "SC8" else (0,)):
                    jobs.append((pid, sc, mode, seed))
    results: dict[tuple, dict[str, Any]] = {}
    TRACES.mkdir(parents=True, exist_ok=True)
    sc1_ratios: dict[str, list[float]] = {}  # persona -> weekly ratios + whole-plan ratio last
    with ProcessPoolExecutor(max_workers=args.workers) as ex:
        for key, m, extra, trace in ex.map(_job, jobs, chunksize=4):
            results[key] = m
            if extra:
                sc1_ratios[key[0]] = extra
            if trace is not None:
                pid, sc, mode, _ = key
                (TRACES / f"{pid}_{sc}_{mode}.json").write_text(json.dumps(trace, indent=1) + "\n", encoding="utf-8")

    # one row per persona x scenario x mode
    table: dict[tuple[str, str, str], dict[str, Any]] = {}
    seed_rows = []
    for pid in ok:
        for sc in SCENARIOS:
            for mode in MODES:
                if sc == "SC8":
                    rows = [results[(pid, sc, mode, s)] for s in range(C.SC8_RUNS)]
                    table[(pid, sc, mode)] = aggregate_sc8(rows)
                    seed_rows += [{"persona": pid, "mode": mode, "seed": s, **_round(r)} for s, r in enumerate(rows)]
                else:
                    table[(pid, sc, mode)] = results[(pid, sc, mode, 0)]
    keys = list(next(iter(table.values())).keys())

    with open(REPORTS / "c3_simulation.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["persona", "scenario", "mode", *keys])
        for (pid, sc, mode), m in table.items():
            w.writerow([pid, sc, mode, *[_f(m[k], 4) for k in keys]])
    with open(REPORTS / "c3_simulation_sc8_seeds.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(seed_rows[0].keys()))
        w.writeheader()
        w.writerows(seed_rows)

    # every SC8 seed counts for the success criteria
    all_runs = list(results.items())

    def runs_of(mode: str) -> list[dict[str, Any]]:
        return [m for (p, s, md, sd), m in all_runs if md == mode]

    md: list[str] = [
        "# Component 3 simulation report",
        "",
        "Generated by `python scripts/simulate.py` (Component 3 brief, Section 9). Results only; "
        "interpretation is in the thesis.",
        "",
        f"- Personas with Component 2 status OK: {len(ok)} ({', '.join(ok)}). Not simulated "
        f"(status not OK): {', '.join(skipped) or 'none'}.",
        f"- Scenarios: {', '.join(f'{s} {SCENARIO_NAMES[s]}' for s in SCENARIOS)}.",
        f"- Modes: {', '.join(MODES)}. SC8 = {C.SC8_RUNS} seeded runs per persona and mode "
        f"(noise SD {C.SC8_NOISE_SD} of planned minutes).",
        f"- Total simulated runs: {len(results) - len(runs_of('adaptive_noguard'))} (plus "
        f"{len(runs_of('adaptive_noguard'))} adaptive runs with the B-25 guard off, used only for the direction check).",
        "- **The runners are scripted scenarios, not real logs**, and the plans come from synthetic persona "
        "inputs. The numbers test the controller's rules and safety behaviour, not real-world outcomes.",
        f"- Controller constants: KP {C.KP}, DEADBAND {C.DEADBAND}, OVERDO_STREAK_MAX {C.OVERDO_STREAK_MAX}, "
        f"U1_STREAK {C.U1_STREAK}, U1_COOLDOWN_WEEKS {C.U1_COOLDOWN_WEEKS}, BREAK_DAYS {C.BREAK_DAYS}, "
        f"ACWR cap {C.ACWR_CAP}, K_GOVERNOR_GUARD {C.K_GOVERNOR_GUARD}, INTENSITY_FIRST_GOVERNOR {C.INTENSITY_FIRST_GOVERNOR} (B-27).",
        "- Each simulated week: the runner logs against the plan as it stands that week, then the controller "
        "runs with as_of = the day after the week. Logged RPE follows B-15 (alternate rounding).",
        "- SC8 rows in the tables: maxima = max over seeds; direction-check and over-cap counts = sum over "
        "seeds; all other columns = mean over seeds. Per-seed rows are in `c3_simulation_sc8_seeds.csv`.",
        "",
        "## Rule names used in this report",
        "",
        "Modes: `open_loop` = no adjustments (baseline); `catch_up` = missed minutes added back (Connor et al., "
        "2022 baseline); `adaptive` = all Component 3 rules (proposed controller).",
        "",
        "| ID | Name | ID | Name |",
        "|---|---|---|---|",
        "| R1 | Pain (easier week; twice in a row = pause) | K1 | Ease next week (ran under plan) |",
        "| R2 | Training break (7+ days, re-plan) | K2 | On plan (no change) |",
        "| R3 | Low recovery (easier week) | K3a / K3b | Slightly above plan / Too much too soon (note only) |",
        "| U1 | Step forward (progression one week earlier) | K4 | Load-spike cap (runner's ACWR > 1.5) |",
        "| N1 | Easy runs too hard (note) | N2 | Consider a new prediction (note) |",
        "| F1 | Race-week protection | B-16 | Direction check |",
        "| B-25 | Governor guard (keep the unchanged week if easing comes out heavier) | B-27 | Intensity before "
        "volume (governor drops hard sessions before cutting volume) |",
        "",
        "SC1 Perfect, SC2 Misses 1 session a week, SC3 Misses a whole week, SC4 Steady 70%, SC5 Overdoer, "
        "SC6 Low recovery spike, SC7 Pain, SC8 Random disturbance. ACWR = acute:chronic workload ratio "
        "(this week's load / mean of the previous 4 weeks). Full list of IDs: Component 3 brief, Section 1.1.",
        "",
        "## Success criteria (brief Section 9)",
        "",
    ]
    rows = []
    for mode in MODES + ("adaptive_noguard",):
        rs = runs_of(mode)
        acting = sum(r["dir_pass"] + r["dir_tie"] + r["dir_fail"] for r in rs)
        strict = f"{100 * sum(r['dir_pass'] for r in rs) / acting:.1f}%" if acting else ""
        never_heavier = (f"{100 * sum(r['dir_pass'] + r['dir_tie'] for r in rs) / acting:.1f}%"
                         if acting else "")
        rows.append([mode, str(len(rs)), _f(max(r["max_planned_acwr"] for r in rs), 3),
                     str(sum(r["planned_acwr_over_cap"] for r in rs)),
                     str(sum(r["dir_pass"] for r in rs)), str(sum(r["dir_tie"] for r in rs)),
                     str(sum(r["dir_fail"] for r in rs)), str(sum(r["dir_excluded"] for r in rs)), never_heavier,
                     strict, str(sum(r["n_K_guard"] for r in rs))])
    md += md_table(["mode", "runs", "max planned ACWR", "weeks planned ACWR > 1.5", "direction pass",
                    "direction tie", "direction fail", "direction excluded", "never heavier (criterion)",
                    "strictly lighter",
                    "B-25 guard used"], rows)
    md += [
        "",
        "Direction check (B-16), adaptive only: in each week where K1 changed next week, next week's post-governor "
        "load is compared with the same week without the K1/K4 change (same history, same governor). "
        "*pass* = lower; *tie* = equal (the governor had already cut the unchanged week below the eased "
        "target); *fail* = higher; *excluded* = e < -0.10 but K1 could not act (an R rule fired first, next "
        "week is race week, plan paused, or no next week). *B-25 guard used* = weeks where the eased week "
        "came out higher than the unchanged week after the governor, so the unchanged week was kept "
        "(each of these is counted as a tie). *adaptive_noguard* is the same adaptive runs with the guard off: its "
        "fails are what the guard hides. **Criterion (decided 21 Nov 2026): easing never makes next week heavier**, i.e. "
        "0 fails = 100% (*never heavier* column); ties count as passing and are reported separately. The B-25 "
        "guard is kept (decided 21 Nov 2026).",
        "",
        "## Per mode (all personas and scenarios, every SC8 seed)",
        "",
    ]
    rows = []
    for mode in MODES:
        rs = runs_of(mode)
        rows.append([mode, str(sum(r["pre_gov_over_cap"] for r in rs)),
                     str(sum(r["prescribed_vs_actual_over_cap"] for r in rs)),
                     _f(max(r["max_prescribed_acwr_vs_actual"] or 0 for r in rs)),
                     _f(max(r["max_actual_acwr"] or 0 for r in rs)),
                     _f(mean(r["rmse"] for r in rs), 1), _f(mean(r["pdv"] for r in rs), 1),
                     str(sum(r["n_R1_pain"] for r in rs)), str(sum(r["n_pause_weeks"] for r in rs)),
                     *[str(sum(r[f"n_{k}"] for r in rs)) for k in ("R2", "R3", "K1", "K3b", "K4", "U1", "N1", "N2")]])
    md += md_table(["mode", "governor cuts (pre-gov ACWR > 1.5)", "next week > 1.5 x actual history",
                    "max next week / actual history", "max actual ACWR", "mean RMSE", "mean PΔv",
                    "R1 (pain weeks)", "paused weeks", "R2", "R3", "K1", "K3b", "K4", "U1", "N1", "N2"], rows)
    md += ["", "RMSE: weekly planned load given to the runner vs the original plan (Connor et al., 2022 outcome "
           "measure). PΔv: mean absolute change in weekly planned load between consecutive weeks (B-7). "
           "Governor cuts: weeks whose next-week target went above ACWR 1.5 before the Component 2 "
           "governor (open_loop: the original plan's own G2 cuts, measured on planned history, so they do not "
           "depend on the runner). *Next week > 1.5 x actual history*: the load prescribed for next week "
           "divided by the mean of the runner's last 4 ACTUAL weekly loads, for every mode, so open_loop's real "
           "exposure is comparable. R1 (pain weeks) excludes paused weeks (B-17 records also carry R1). K4 "
           "counts firings; a firing changes the plan only when next week's level was above this week's.", "",
           "## Per scenario and mode (summed or averaged over personas)", ""]
    rows = []
    for sc in SCENARIOS:
        for mode in MODES:
            ms = [table[(p, sc, mode)] for p in ok]
            rows.append([sc, mode, _f(max(m["max_actual_acwr"] or 0 for m in ms)), _f(max(m["max_planned_acwr"] for m in ms), 3),
                         _f(sum(m["pre_gov_over_cap"] for m in ms), 1), _f(mean(m["rmse"] for m in ms), 1),
                         _f(mean(m["pdv"] for m in ms), 1), _f(sum(m["dir_pass"] for m in ms), 0),
                         _f(sum(m["dir_tie"] for m in ms), 0), _f(sum(m["dir_fail"] for m in ms), 0),
                         *[_f(sum(m[f"n_{k}"] for m in ms), 1) for k in ("R1_pain", "R2", "R3", "K1", "K3b", "K4", "U1")],
                         _f(mean(m["peak_km_given"] / m["peak_target_km"] for m in ms), 2),
                         _f(mean(m["end_km_ratio"] for m in ms if m["end_km_ratio"] is not None), 2),
                         _f(min(m["end_km_ratio"] for m in ms if m["end_km_ratio"] is not None), 2),
                         _f(sum(m["short_easy_runs_final_plan"] for m in ms), 1),
                         _f(mean(m["weeks_with_running"] for m in ms), 1)])
    md += md_table(["scenario", "mode", "max actual ACWR", "max planned ACWR", "gov. cuts", "mean RMSE",
                    "mean PΔv", "dir pass", "dir tie", "dir fail", "R1 (pain)", "R2", "R3", "K1", "K3b", "K4", "U1",
                    "peak km given / target", "last-4-weeks km vs original (mean)", "(min)",
                    "easy runs < 30 min in final plan", "weeks with running"], rows)
    md += ["", "*Peak km given* is the post-governor week km actually prescribed (Component 2's A-31 "
           "definition), not the pre-governor level. *Last-4-weeks km vs original*: km prescribed in the last 4 "
           "weeks before race day divided by the original plan's km for the same weeks; a low value means the "
           "plan shrank before the race (see 'Plan collapse' below)."]
    md += ["", "SC8 rows: counts are per-persona means over 30 seeds, then summed over personas; direction "
           "counts are totals over all seeds.", "", "## U1 progression (adaptive)", ""]
    rows = []
    for sc in SCENARIOS:
        rs = [m for (p, s, md_, sd), m in all_runs if md_ == "adaptive" and s == sc]
        rows.append([sc, str(sum(r["n_U1"] for r in rs)), str(sum(r["n_U1_step"] for r in rs)),
                     str(sum(r["n_U1_next_raised"] for r in rs)), str(sum(r["n_U1_governor_cut"] for r in rs))])
    md += md_table(["scenario", "U1 fired", "U1 changed the plan", "U1 raised next week's level",
                    "governor cut that next week"], rows)
    md += ["", "U1 fired without changing the plan = no volume step was left before the taper (all remaining "
           "normal-week levels equal, often because an earlier U1 already pulled the last step forward; note "
           "U1_NO_EFFECT).", "", "## R2 re-plans (adaptive)", ""]
    rows = []
    for (p, s, md_, sd), m in sorted(all_runs):
        if md_ == "adaptive" and (m["n_replan"] or m["n_replan_failed"]) and sd == 0:
            rows.append([p, s, str(m["n_replan"]), str(m["n_replan_warning"]), str(m["n_replan_failed"]),
                         str(m["plan_versions"]), str(m["n_pause_weeks"])])
    md += md_table(["persona", "scenario", "re-plans", "with BELOW_ENTRY_MINIMUM / PLAN_SHORTER_THAN_MINIMUM",
                    "re-plan failed", "plan versions", "paused weeks"], rows)
    sc8_replans = sum(m["n_replan"] for (p, s, md_, sd), m in all_runs if md_ == "adaptive" and s == "SC8")
    md += ["", f"SC8 (all seeds): {sc8_replans} re-plans in total (seed-0 rows are listed above).",
           "", "## Perfect runner (SC1, adaptive): K4 firings", ""]
    rows = [[p, str(table[(p, "SC1", "adaptive")]["n_K4"]), _f(table[(p, "SC1", "adaptive")]["max_actual_acwr"], 3)]
            for p in ok]
    md += md_table(["persona", "K4 fired", "max actual ACWR"], rows)
    weekly = [x for v in sc1_ratios.values() for x in v[:-1]]
    whole = [v[-1] for v in sc1_ratios.values()]
    md += ["", f"B-15 whole-number RPE makes single weeks wobble against planned load: observed weekly actual / "
           f"planned load {min(weekly):.3f} to {max(weekly):.3f}, whole plan {min(whole):.3f} to {max(whole):.3f} "
           f"(all personas). So a week the governor planned at exactly ACWR {C.ACWR_CAP} can log slightly above "
           f"it. K4 does not fire: since B-28 it needs the runner to run clearly more minutes than planned "
           f"(e > +{C.DEADBAND:.2f}), and whole-number RPE changes load, not minutes.", "",
           "## Plan collapse (seed 0, all modes)", "",
           "Runs whose last 4 weeks before race day were prescribed less than half of the original plan's km. "
           "Cause: re-governing against actual history (B-20) caps next week at 1.5 x recent actual load; "
           "Component 2's governor meets the cap by shrinking easy volume while keeping hard sessions, so a "
           "runner who skips hard sessions logs well under the planned load and the cap shrinks week after week. Every rule still holds, so the conformance tests do not catch it. B-27 (intensity "
           "before volume when Component 3 re-governs) was added to stop this; rows below are what remains.", ""]
    rows = [[p, s, mode, _f(m["end_km_ratio"], 2), str(m["short_easy_runs_final_plan"]), _f(m["peak_km_given"], 1)]
            for (p, s, mode), m in table.items()
            if s != "SC8" and m["end_km_ratio"] is not None and m["end_km_ratio"] < 0.5]
    md += md_table(["persona", "scenario", "mode", "last-4-weeks km vs original", "easy runs < 30 min (final plan)",
                    "peak km given"], rows) if rows else ["None."]
    md += ["", "## Full table (persona x scenario x mode)", ""]
    cols = ["max_actual_acwr", "max_planned_acwr", "pre_gov_over_cap", "prescribed_vs_actual_over_cap",
            "dir_pass", "dir_tie", "dir_fail", "rmse", "pdv", "n_R1_pain", "n_R2", "n_R3", "n_K1", "n_K3b", "n_K4",
            "n_U1", "n_N1", "n_N2", "peak_km_given", "peak_target_km", "end_km_ratio", "short_easy_runs_final_plan",
            "weeks_with_running"]
    rows = [[p, s, mode, *[_f(m[c], 2) for c in cols]] for (p, s, mode), m in table.items()]
    md += md_table(["persona", "scenario", "mode", *cols], rows)
    (REPORTS / "c3_simulation.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"{len(results)} runs; wrote reports/c3_simulation.md, .csv, c3_simulation_sc8_seeds.csv, c3_traces/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
