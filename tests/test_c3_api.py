"""Section 7: the functions Component 3 will call."""
from datetime import date

import pytest

from components.component2 import (
    change_long_run_day, clear_injury_flag, generate_plan, govern_week, make_recovery_week,
)
from components.component2.engine import load_history
from components.component2.sessions import s2_violations

from helpers import make_inputs, riegel_times

CASES = {  # one per capacity
    "Conservative": dict(target_distance="HM", current_weekly_km=19, recovery_answers=(4, 4, 4),
                         easy_pace_s_per_km=420, predicted_times_s=riegel_times(1740), race_date=date(2027, 3, 14)),
    "Standard": dict(),
    "Progressive": dict(target_distance="HM", current_weekly_km=45, recovery_answers=(5, 4, 4),
                        easy_pace_s_per_km=350, predicted_times_s=riegel_times(1380), race_date=date(2027, 3, 14)),
}


def _all_sessions(plan):
    return [s for w in plan.weeks for s in w.sessions]


def test_govern_week_is_exported_and_idempotent_on_plan_weeks():
    p = generate_plan(make_inputs())
    w = p.weeks[5]
    acwr = w.acwr
    govern_week(w, load_history(p, 5), p.context.cfg)
    assert w.acwr == pytest.approx(acwr)


def test_make_recovery_week():
    p = generate_plan(make_inputs())
    q = make_recovery_week(p, "6")
    w = q.week("6")
    assert w.week_type == "recovery" and w.hard_sessions == []
    assert w.level_km == pytest.approx(0.8 * q.week("5").level_km)
    assert all(x.acwr <= 1.5 + 1e-9 for x in q.weeks)
    assert [x.level_km for x in q.weeks[6:]] == [x.level_km for x in p.weeks[6:]]  # later levels kept (G4)
    assert p.week("6").week_type == "normal"  # original plan untouched
    assert "RECOVERY_WEEK_INSERTED" in [n.code for n in q.notes]


def test_make_recovery_week_rejects_taper():
    p = generate_plan(make_inputs())
    with pytest.raises(ValueError):
        make_recovery_week(p, str(p.N))


@pytest.mark.parametrize("capacity", list(CASES))
@pytest.mark.parametrize("new_day", range(7))
def test_change_long_run_day(capacity, new_day):
    p = generate_plan(make_inputs(**CASES[capacity]))
    assert p.capacity == capacity
    q = change_long_run_day(p, new_day, "6")
    i = q.week_index("6")
    for w in q.weeks[i:]:
        for s in w.sessions:
            if s.slot == "LONG":
                assert s.date.weekday() == new_day
        assert w.level_km == p.weeks[q.week_index(w.label)].level_km  # volumes kept
        assert w.acwr <= 1.5 + 1e-9
    violations = s2_violations(_all_sessions(q), q.context.cfg)
    if violations:  # only the documented A-26 case may remain, and it must be flagged
        assert q.week("6").has_note("S2_TRANSITION_UNRESOLVED")
        assert len(violations) == 1


def test_clear_injury_flag():
    p = generate_plan(make_inputs(target_distance="5K", current_weekly_km=15, recovery_answers=(3, 3, 3),
                                  injury_flag=True, race_date=date(2027, 2, 14),
                                  predicted_times_s=riegel_times(1920), easy_pace_s_per_km=450))
    assert all(s.slot != "HARD" for s in _all_sessions(p))
    q = clear_injury_flag(p, "5")
    i = q.week_index("5")
    assert all(s.slot != "HARD" for w in q.weeks[:i] for s in w.sessions)
    assert any(s.slot == "HARD" for w in q.weeks[i:] for s in w.sessions)
    assert q.advisories == [] and "INJURY_CLEARED" in [n.code for n in q.notes]
    assert all(w.acwr <= 1.5 + 1e-9 for w in q.weeks)
    assert s2_violations(_all_sessions(q), q.context.cfg) == []


# ---------------------------------------------------------------------------
# Component 3 additions (Component 3 brief, Section 7.2)
# ---------------------------------------------------------------------------
from pathlib import Path  # noqa: E402

from components.component2 import (  # noqa: E402
    advance_progression, cap_week_level, regovern_from, scale_week, strip_hard_sessions,
)
from components.component2.serialize import plan_to_json  # noqa: E402
from personas.loader import all_personas  # noqa: E402

REPORT_PLANS = Path(__file__).resolve().parents[1] / "reports" / "plans"


def _conforms(plan):
    """Every Component 2 conformance check that must hold after a Component 3 change."""
    cfg, ctx = plan.context.cfg, plan.context
    from components.component2.long_run import l1_cap_km, l2_cap_km
    from components.component2.sessions import s4_cap_km
    assert s2_violations(_all_sessions(plan), cfg) == []
    for w in plan.weeks:
        assert w.acwr <= cfg.ACWR_CAP + 1e-9, w.label
        assert w.easy_share >= cfg.MIN_EASY_SHARE - 1e-9, w.label
        for s in w.sessions:
            if s.slot == "LONG":
                assert s.km <= l1_cap_km(w.km, ctx.paces.easy, cfg) + 1e-9
                assert s.km <= l2_cap_km(ctx.distance, ctx.paces.easy, cfg) + 1e-9
            if s.slot == "HARD":
                ms = s.main_set
                assert ms.main_km <= s4_cap_km(ms.s4_class, w.km, ms.pace_s_per_km, cfg) + 1e-9


@pytest.mark.parametrize("meta_inputs", all_personas(), ids=lambda p: p[0]["id"])
def test_persona_output_unchanged_without_c3(meta_inputs):
    """The Section 7.2 additions must not change Component 2's output (reports/plans)."""
    meta, inputs = meta_inputs
    path = REPORT_PLANS / f"{meta['id']}.json"
    if not path.exists():
        pytest.skip("no committed plan for this persona")
    assert plan_to_json(generate_plan(inputs)) + "\n" == path.read_text(encoding="utf-8")


def test_scale_week():
    p = generate_plan(make_inputs())
    q = scale_week(p, "6", 0.79)
    w, w0 = q.week("6"), p.week("6")
    assert w.level_km == pytest.approx(0.79 * w0.level_km)
    assert "C3:K1" in w.rule_trace and w.has_note("C3_SCALED")
    assert w.governor["load_before"] < w0.load  # rebuilt load is close to, not exactly, 0.79 x
    assert [x.level_km for x in q.weeks[6:]] == [x.level_km for x in p.weeks[6:]]  # next week only
    assert p.week("6").level_km == w0.level_km and "C3:K1" not in p.week("6").rule_trace  # original untouched
    _conforms(q)


def test_scale_week_trace_survives_rebuild():
    p = scale_week(generate_plan(make_inputs()), "6", 0.8)
    q = regovern_from(p, "5", [x.load for x in p.weeks[:4]])
    assert "C3:K1" in q.week("6").rule_trace and q.week("6").has_note("C3_SCALED")


def test_scale_week_rejects_race_week():
    p = generate_plan(make_inputs())
    with pytest.raises(ValueError):
        scale_week(p, str(p.N), 0.9)


def test_cap_week_level():
    p = generate_plan(make_inputs())
    cap = p.week("5").level_km - 3.0
    q = cap_week_level(p, "5", cap)
    assert q.week("5").level_km == pytest.approx(cap)
    assert "C3:K4" in q.week("5").rule_trace
    r = cap_week_level(p, "5", p.week("5").level_km + 10)  # a cap above the level changes nothing
    assert r.week("5").level_km == p.week("5").level_km
    assert "C3:K4" not in r.week("5").rule_trace and not r.week("5").has_note("C3_LEVEL_CAPPED")
    _conforms(q)


@pytest.mark.parametrize("capacity", list(CASES))
def test_advance_progression(capacity):
    p = generate_plan(make_inputs(**CASES[capacity]))
    normal = [w for w in p.weeks if w.week_type == "normal" and w.spec.plan_index and w.spec.plan_index > 1]
    start = normal[0]
    q = advance_progression(p, start.label)
    i = p.week_index(start.label)
    old = [w.level_km for w in p.weeks[i:] if w.week_type == "normal"]
    new = [w.level_km for w in q.weeks[i:] if w.week_type == "normal"]
    assert new == pytest.approx(old[1:] + old[-1:])  # one week earlier, last level repeats
    assert max(w.level_km for w in q.weeks) <= q.context.peak_target_km + 1e-9  # V3
    for a, b in zip(p.weeks, q.weeks):  # recovery weeks keep their dates; taper unchanged
        assert a.week_type == b.week_type and a.start_date == b.start_date
        if a.week_type in ("taper", "race"):
            assert b.level_km == pytest.approx(a.level_km)
    for j, w in enumerate(q.weeks):
        if w.week_type == "recovery" and j >= i:
            assert w.level_km == pytest.approx(0.8 * q.weeks[j - 1].level_km)
    changed = [w for a, w in zip(p.weeks, q.weeks) if abs(a.level_km - w.level_km) > 1e-9]
    assert changed and all("C3:U1" in w.rule_trace for w in changed)
    assert all(w.level_km >= a.level_km - 1e-9 for a, w in zip(p.weeks, q.weeks))  # U1 never lowers
    _conforms(q)


def test_advance_progression_rejects_non_normal_week():
    p = generate_plan(make_inputs())
    rec = next(w for w in p.weeks if w.week_type == "recovery")
    with pytest.raises(ValueError):
        advance_progression(p, rec.label)


def test_regovern_from_uses_given_history():
    p = generate_plan(make_inputs())
    i = p.week_index("6")
    low = [0.5 * x.load for x in p.weeks[:i]]  # runner did half: lower chronic load
    q = regovern_from(p, "6", low)
    w = q.week("6")
    assert w.chronic_load == pytest.approx(sum(low[-4:]) / 4)
    assert w.acwr <= 1.5 + 1e-9
    assert w.load <= p.week("6").load + 1e-9
    hist = low + [x.load for x in q.weeks[i:]]
    for j in range(i, len(q.weeks)):  # each later week governed on the running history
        assert q.weeks[j].chronic_load == pytest.approx(sum(hist[j - 4:j]) / 4)


def test_regovern_from_pads_short_history():
    p = generate_plan(make_inputs())
    q = regovern_from(p, "2", [p.weeks[0].load])
    assert q.week("2").acwr <= 1.5 + 1e-9


def test_regovern_from_can_lift_a_cut():
    """Rebuilt from the spec, so a higher history lifts an earlier G2 cut."""
    p = generate_plan(make_inputs())
    cut = next((w for w in p.weeks if w.governor["fired"]), None)
    if cut is None:
        pytest.skip("no G2 cut in this plan")
    i = p.week_index(cut.label)
    q = regovern_from(p, cut.label, [2.0 * x.load for x in p.weeks[:i]])
    assert q.week(cut.label).load > cut.load


def test_strip_hard_sessions_on_taper_week():
    p = generate_plan(make_inputs(target_distance="M", current_weekly_km=35, recovery_answers=(4, 4, 3),
                                  easy_pace_s_per_km=380, predicted_times_s=riegel_times(1560),
                                  race_date=date(2027, 4, 11)))
    taper = next(w for w in p.weeks if w.week_type == "taper" and w.hard_sessions)
    q = strip_hard_sessions(p, taper.label)
    w = q.week(taper.label)
    assert w.hard_sessions == []
    assert w.level_km == pytest.approx(taper.level_km)
    assert w.easy_share >= 0.70
    assert "C3:B-5" in w.rule_trace
    assert all(s.strides == 0 for s in w.sessions if s.slot == "EASY")
    assert any(s.has_note("HARD_STRIPPED_C3") for s in w.sessions)
    assert len(w.runs) == len(taper.runs)  # frequency kept
    _conforms(q)


def test_strip_hard_sessions_rejects_race_week():
    p = generate_plan(make_inputs())
    with pytest.raises(ValueError):
        strip_hard_sessions(p, str(p.N))


def test_scale_week_respects_v3_peak():
    p = generate_plan(make_inputs())
    peak = p.context.peak_target_km
    q = scale_week(p, "6", 3.0, rule="C3:CATCHUP")
    assert q.week("6").level_km == pytest.approx(max(peak, p.week("6").level_km))
    assert "V3" in q.week("6").rule_trace and q.week("6").has_note("C3_SCALED")
    _conforms(q)


def test_scale_week_note_replaces_old_note():
    p = generate_plan(make_inputs())
    q = scale_week(scale_week(p, "6", 0.9), "6", 0.8)
    notes = [n for n in q.week("6").notes if n.code == "C3_SCALED"]
    assert len(notes) == 1 and "x0.800" in notes[0].message


def test_hooks_record_nothing_when_nothing_changes():
    p = generate_plan(make_inputs())
    no_hard = next(w for w in p.weeks if not w.hard_sessions and w.week_type != "race")
    q = strip_hard_sessions(p, no_hard.label)
    assert "C3:B-5" not in q.week(no_hard.label).rule_trace
    last_normal = [w for w in p.weeks if w.week_type == "normal"][-1]
    r = advance_progression(p, last_normal.label)  # nothing left to move
    assert all("C3:U1" not in w.rule_trace for w in r.weeks)


def test_govern_week_intensity_first_option():
    """B-27 (Component 3 only): an over-cap week loses hard sessions before volume; off by default."""
    import copy as _copy
    from components.component2 import config as _cfg
    p = generate_plan(make_inputs())
    w0 = next(w for w in p.weeks if w.hard_sessions)
    low = [0.5 * w0.load / 1.5] * 4  # chronic so low that the week is far over the cap
    a = _copy.deepcopy(w0, memo={id(w0.ctx): w0.ctx})
    b = _copy.deepcopy(w0, memo={id(w0.ctx): w0.ctx})
    govern_week(a, low, _cfg)  # Component 2 as designed: scales volume, may keep hard sessions
    govern_week(b, low, _cfg, intensity_first=True)
    assert b.governor["fired"] and b.governor.get("hard_converted", 0) >= 1
    assert b.hard_sessions == [] and b.acwr <= 1.5 + 1e-9
    assert b.km >= a.km - 1e-9  # volume kept at least as well as the default cut
    assert "C3:B-27" in b.rule_trace and "C3:B-27" not in a.rule_trace
