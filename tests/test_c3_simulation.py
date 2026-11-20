"""Component 3 conformance, mode and simulation tests (brief Section 12)."""
from __future__ import annotations

import json
import random
from functools import lru_cache

import pytest

from components.component2 import generate_plan
from components.component2.long_run import l1_cap_km, l2_cap_km
from components.component2.serialize import plan_to_json
from components.component2.sessions import s2_violations, s4_cap_km
from components.component3 import config as C
from components.component3.logs import validate_log
from components.component3.models import SKIPPED
from components.component3.serialize import record_to_dict
from components.component3.simulation import (
    SCENARIOS, RpeCounter, direction_check, generate_week, metrics, simulate, week_number,
)
from personas.loader import all_personas

PERSONAS = {meta["id"]: inputs for meta, inputs in all_personas()}


@lru_cache(maxsize=None)
def original(pid):
    return generate_plan(PERSONAS[pid])


OK_IDS = [pid for pid in PERSONAS if original(pid).status == "OK"]


@lru_cache(maxsize=None)
def sim(pid, scenario, mode="adaptive", seed=0):
    return simulate(pid, PERSONAS[pid], scenario, mode, seed, original=original(pid))


def _conforms(plan):
    cfg, ctx = plan.context.cfg, plan.context
    assert s2_violations([s for w in plan.weeks for s in w.sessions], cfg) == []
    for w in plan.weeks:
        assert w.acwr <= cfg.ACWR_CAP + 1e-9, w.label
        assert w.easy_share >= cfg.MIN_EASY_SHARE - 1e-9, w.label
        for s in w.sessions:
            if s.slot == "LONG":
                assert s.km <= l1_cap_km(w.km, ctx.paces.easy, cfg) + 1e-9, w.label
                assert s.km <= l2_cap_km(ctx.distance, ctx.paces.easy, cfg) + 1e-9, w.label
            if s.slot == "HARD":
                ms = s.main_set
                assert ms.main_km <= s4_cap_km(ms.s4_class, w.km, ms.pace_s_per_km, cfg) + 1e-9, w.label


# --- conformance: every persona x scenario, adaptive mode -------------------------------

@pytest.mark.parametrize("scenario", SCENARIOS)
@pytest.mark.parametrize("pid", OK_IDS)
def test_conformance(pid, scenario):
    run = sim(pid, scenario)
    for r in run.records:
        if r.next_planned_acwr is not None:
            assert r.next_planned_acwr <= C.ACWR_CAP + 1e-9, r.week_label  # planned ACWR <= 1.5
        assert r.rules_fired and "NONE" not in r.rules_fired, r.week_label  # every week names its rules
        if any(n.code == "PLAN_PAUSED" and "until resume" in n.message for n in r.notes):
            assert r.rules_fired == ["R1"] and r.action == "PAUSE"  # B-17 paused week
    _conforms(run.plan)  # every Component 2 check on the adapted plan
    d = direction_check(run.records)
    assert d["fail"] == 0, d  # B-16 (ties = governor already below the K1 target, see report)
    assert run.records[-1].week_type == "race" or run.state.status == "PAUSED"


def test_determinism_sc8():
    a = simulate("P08", PERSONAS["P08"], "SC8", "adaptive", seed=3)
    b = simulate("P08", PERSONAS["P08"], "SC8", "adaptive", seed=3)
    ja = json.dumps([record_to_dict(r) for r in a.records], sort_keys=True)
    jb = json.dumps([record_to_dict(r) for r in b.records], sort_keys=True)
    assert ja == jb and plan_to_json(a.plan) == plan_to_json(b.plan)


# --- perfect runner (B-12, B-15) -------------------------------------------------------

@pytest.mark.parametrize("pid", OK_IDS)
def test_perfect_runner_compliance(pid):
    run = sim(pid, "SC1")
    for r in run.records:
        assert r.compliance == pytest.approx(1.0, abs=1e-3), r.week_label
        if r.week_type != "race":
            assert "K2" in r.rules_fired and "K1" not in r.rules_fired, r.week_label
            assert "K4" not in r.rules_fired, r.week_label  # B-28: no false load-spike caps


@pytest.mark.parametrize("pid", OK_IDS)
def test_perfect_runner_load_bands(pid):
    run = sim(pid, "SC1")
    weekly = [r.actual_load / r.planned_load for r in run.records if r.planned_load > 0]
    total = sum(r.actual_load for r in run.records) / sum(r.planned_load for r in run.records)
    assert 0.98 <= total <= 1.02, total  # whole plan (B-15)
    assert all(0.90 <= x <= 1.10 for x in weekly), (min(weekly), max(weekly))  # each week (B-15)


def test_rpe_counter_alternates_across_zones():
    c = RpeCounter()
    assert [c.next(z, C) for z in ("Z2", "Z2", "Z4", "Z2", "Z3")] == [3, 4, 7, 4, 5]


# --- SC8 generator (B-13) ----------------------------------------------------------------

def test_sc8_generator_only_valid_logs_and_some_skips():
    skipped = 0
    for pid in OK_IDS:
        plan = original(pid)
        origin = plan.weeks[0].start_date
        for seed in range(C.SC8_RUNS):
            rng, counter = random.Random(seed), RpeCounter()
            for w in plan.weeks:
                logs, _ = generate_week("SC8", w, week_number(w, origin), plan.inputs.easy_pace_s_per_km,
                                        counter, rng, 1)
                for log in logs:
                    validate_log(log, C)
                    skipped += log.status == SKIPPED
    assert skipped >= 1


# --- modes --------------------------------------------------------------------------------

@pytest.mark.parametrize("scenario", SCENARIOS)
def test_open_loop_never_changes_the_plan(scenario):
    for pid in OK_IDS:
        run = sim(pid, scenario, "open_loop")
        assert plan_to_json(run.plan) == plan_to_json(original(pid))
        assert all(r.action == "NONE" and r.rules_fired == [] for r in run.records)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_catch_up_never_applies_r_u_n_rules(scenario):
    for pid in OK_IDS:
        run = sim(pid, scenario, "catch_up")
        for r in run.records:
            assert set(r.rules_fired) <= {"CATCHUP"}, r.rules_fired
            assert r.action in ("NONE", "SCALE")
        assert run.state.plan_version == 1


def test_catch_up_adds_missed_minutes():
    run = sim("P08", "SC4", "catch_up")
    r = next(x for x in run.records if x.action == "SCALE")
    assert r.factor > 1.0  # missed minutes are added back (Connor et al. baseline)


def test_adaptive_eases_where_catch_up_adds():
    p = sim("P08", "SC2", "adaptive")
    c = sim("P08", "SC2", "catch_up")
    assert any(r.factor and r.factor < 1 for r in p.records)
    assert any(r.factor and r.factor > 1 for r in c.records)


def test_cli_replay_matches_simulation(tmp_path):
    """The CLI replays all logs from the original plan; with the same resume date it must
    give exactly the week-by-week simulation's records (SC7: pause and resume)."""
    from datetime import timedelta

    from components.component2.serialize import plan_to_json as p2j
    from components.component3.__main__ import main
    from components.component3.serialize import checkins_to_list, logs_to_list

    run = sim("P08", "SC7")
    resumed = next(r for r in run.records if r.plan_version == 2).week_start
    (tmp_path / "plan.json").write_text(p2j(original("P08")), encoding="utf-8")
    (tmp_path / "logs.json").write_text(json.dumps(logs_to_list(run.logs)), encoding="utf-8")
    (tmp_path / "checkins.json").write_text(json.dumps(checkins_to_list(run.checkins)), encoding="utf-8")
    (tmp_path / "state.json").write_text(json.dumps({"resumed_on": [resumed.isoformat()]}), encoding="utf-8")
    as_of = run.records[-1].week_end + timedelta(days=1)
    main(["--plan", str(tmp_path / "plan.json"), "--logs", str(tmp_path / "logs.json"),
          "--checkins", str(tmp_path / "checkins.json"), "--as-of", as_of.isoformat(),
          "--state", str(tmp_path / "state.json"), "--out", str(tmp_path / "out.json")])
    out = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))
    got = [(r["week_label"], r["plan_version"], r["action"], r["rules_fired"]) for r in out["records"]]
    want = [(r.week_label, r.plan_version, r.action, r.rules_fired) for r in run.records]
    assert got == want
    assert out["state"]["plan_version"] == 2


def test_b25_guard_keeps_the_unchanged_week():
    """B-25: where the eased week would govern heavier than the unchanged week, the unchanged
    week is kept (a tie); with the guard off the same run has direction-check fails."""
    run = simulate("P08", PERSONAS["P08"], "SC4", "adaptive", 0, original=original("P08"),
                   INTENSITY_FIRST_GOVERNOR=False)  # the guard's own behaviour, with Component 2's governor
    guarded = [r for r in run.records if "B-25" in r.rules_fired]
    assert guarded
    for r in guarded:
        assert r.action == "NONE" and r.next_load_after == pytest.approx(r.next_load_counterfactual)
    raw = simulate("P08", PERSONAS["P08"], "SC4", "adaptive", 0, original=original("P08"), K_GOVERNOR_GUARD=False,
                   INTENSITY_FIRST_GOVERNOR=False)
    assert direction_check(raw.records)["fail"] >= 1


@pytest.mark.parametrize("pid", ["P03", "P08"])
def test_intensity_first_stops_plan_collapse(pid):
    """B-27: a runner who skips one session a week keeps most of the final-weeks volume; the
    switch off reproduces the collapse. Safety is unchanged either way."""
    on = metrics(sim(pid, "SC2"))
    off = metrics(simulate(pid, PERSONAS[pid], "SC2", "adaptive", 0, original=original(pid),
                           INTENSITY_FIRST_GOVERNOR=False))
    assert on["end_km_ratio"] >= 0.75 and off["end_km_ratio"] < 0.5
    assert on["short_easy_runs_final_plan"] < off["short_easy_runs_final_plan"]
    for m in (on, off):
        assert m["planned_acwr_over_cap"] == 0 and m["prescribed_vs_actual_over_cap"] == 0
