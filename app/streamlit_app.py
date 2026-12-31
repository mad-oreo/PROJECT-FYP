"""PACU Stage 4 prototype (D10): Component 1 -> 2 -> 3 in one Streamlit app.

Run from the project root:   streamlit run app/streamlit_app.py

The UI only collects inputs and shows results. Every prediction comes from Component 1,
every plan from Component 2 and every change from Component 3, through ``pacu/``.
Synthetic, marathon-only training data: the predicted times demonstrate the pipeline,
not real-world accuracy.
"""
from __future__ import annotations

import sys
from datetime import date, timedelta
from datetime import time as dtime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from app import theme  # noqa: E402
from components.component2 import generate_plan  # noqa: E402
from components.component2 import config as c2config  # noqa: E402
from components.component2.serialize import parse_duration  # noqa: E402
from components.component2.zones import fmt_pace, fmt_time  # noqa: E402
from components.component3.logs import session_ref  # noqa: E402
from components.component3.models import DONE, SKIPPED, SessionLog  # noqa: E402
from components.heat import config as H  # noqa: E402
from components.heat.models import WeatherUnavailable  # noqa: E402
from pacu import config, heat  # noqa: E402
from pacu.handoff import (PB_DISTANCE_KM, RunnerProfile, build_plan_inputs, load_model,  # noqa: E402
                          out_of_range, pb_hms, pb_minutes_from_hms, predict_marathon_min,
                          predicted_times_s, typical_error_min)
from pacu.labels import ACTION_NAMES, WEEKDAYS, rule_label  # noqa: E402
from pacu.runner import (PRESET_NAMES, PRESETS, Runner, current_week, is_paused, list_runners,  # noqa: E402
                         preset_logs, slug)
from src.pipeline import COURSE_ORDER, INJURY_ORDER  # noqa: E402

DIST_NAMES = {"5K": "5K", "10K": "10K", "HM": "Half marathon", "M": "Marathon"}
RACE_WEEKDAY = "Same weekday as the race"  # long_run_weekday None -> race weekday (A-43)
PAGES = ("1 · Prediction", "2 · Plan setup", "3 · Training plan", "4 · This week", "5 · Adjustments")

st.set_page_config(page_title="PACU", page_icon="🏃", layout="wide")


@st.cache_resource
def model():
    return load_model()


def save(r: Runner) -> None:
    r.save()


def runner() -> Runner | None:
    return st.session_state.get("runner")


def msgs(items, kind="info") -> None:
    for m in items:
        getattr(st, kind)(f"**{m.code}**: {m.message}")


def hms(minutes: float) -> str:
    return fmt_time(minutes * 60)


# Chart series names in the fixed order of chartCategoricalColors (.streamlit/config.toml):
# grey reference, current plan, what the runner ran. Colour follows the series, never its rank.
SERIES = ("Original plan", "Current plan", "You ran")


def series_chart(df: pd.DataFrame, x: str, x_title: str, y_title: str, kind: str = "line") -> alt.Chart:
    """Long-format df with columns x, Series, value. Colours come from the theme (light or dark)."""
    present = [s for s in SERIES if s in set(df["Series"])]
    colour = alt.Color("Series:N", scale=alt.Scale(domain=list(SERIES)),
                       legend=alt.Legend(title=None, orient="top", values=present))
    tip = [alt.Tooltip(f"{x}:T", title=x_title, format="%d %b %Y"), alt.Tooltip("Series:N"),
           alt.Tooltip("value:Q", title=y_title, format=".1f")]
    base = alt.Chart(df).encode(x=alt.X(f"{x}:T", title=x_title, axis=alt.Axis(format="%d %b")),
                                y=alt.Y("value:Q", title=y_title), color=colour, tooltip=tip)
    if kind == "bar":
        return base.mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X(f"yearmonthdate({x}):O", title=x_title, axis=alt.Axis(format="%d %b", labelAngle=0)),
            xOffset=alt.XOffset("Series:N", scale=alt.Scale(domain=present)))
    dash = alt.StrokeDash("Series:N", scale=alt.Scale(domain=list(SERIES), range=[[5, 4], [1, 0], [1, 0]]),
                          legend=None)
    return base.mark_line(strokeWidth=2, point=alt.OverlayMarkDef(size=40, filled=True)).encode(strokeDash=dash)


# ---------------------------------------------------------------------------------------
# Sidebar: runner and demo clock
# ---------------------------------------------------------------------------------------

def sidebar() -> str:
    st.sidebar.title("PACU")
    st.sidebar.html(theme.stripe())
    st.sidebar.caption("Personalized Adaptive Coach for U · FYP prototype")
    files = list_runners()
    names = [p.stem for p in files]
    current = runner()
    if current is None and st.query_params.get("runner") in names:  # keep the runner across page reloads
        current = st.session_state["runner"] = Runner.load(files[names.index(st.query_params["runner"])])
    if current is not None:
        st.query_params["runner"] = slug(current.name)
    cur_name = slug(current.name) if current else None
    choice = st.sidebar.selectbox("Runner", ["(new runner)"] + names,
                                  index=names.index(cur_name) + 1 if cur_name in names else 0)
    if choice == "(new runner)":
        new = st.sidebar.text_input("Name for a new runner", key="new_name")
        if st.sidebar.button("Create runner", disabled=not new.strip()):
            r = Runner(new.strip())
            save(r)
            st.session_state["runner"] = r
            st.rerun()
    elif current is None or cur_name != choice:
        st.session_state["runner"] = Runner.load(files[names.index(choice)])
        st.rerun()
    r = runner()
    if r and r.today:
        st.sidebar.markdown(f"Demo clock (today)  \n**{r.today_date:%a %d %b %Y}**")
        st.sidebar.caption("The clock moves one week each time you submit a week on page 4.")
    page = st.sidebar.radio("Step", PAGES, key="page")
    st.sidebar.divider()
    st.sidebar.caption(f"{H.ATTRIBUTION} (CC BY 4.0).")
    st.sidebar.caption("Synthetic, marathon-only training data: predictions demonstrate the method, "
                       "not real-world accuracy.")
    return page


# ---------------------------------------------------------------------------------------
# 1 Prediction (Component 1)
# ---------------------------------------------------------------------------------------

def page_prediction(r: Runner) -> None:
    st.header("1 · Predict your race times")
    st.write("Component 1 predicts your **marathon** time from 11 inputs. Riegel's formula then converts it "
             "to 5K, 10K and half-marathon times (P-2). A personal best from a 5K, 10K or half marathon "
             "is first converted to a marathon time the same way (P-3).")
    p = r.runner_profile
    with st.form("profile"):
        c1, c2, c3 = st.columns(3)
        age = c1.number_input("Age (years)", 10, 99, p.age if p else 35)
        gender = c2.selectbox("Sex", config.GENDERS, index=config.GENDERS.index(p.gender) if p else 0)
        bmi = c3.number_input("BMI (kg/m²)", 12.0, 45.0, float(p.bmi) if p else 22.5, 0.1,
                              help="Weight in kg divided by height in metres squared.")
        weekly = c1.number_input("Weekly running (km)", 0.0, 250.0, float(p.weekly_km) if p else 30.0, 1.0)
        runs = c2.number_input("Runs per week", 1, 14, p.runs_per_week if p else 4)
        long_run = c3.number_input("Longest recent run (km)", 0.0, 60.0, float(p.long_run_km) if p else 15.0, 0.5)
        rhr = c1.number_input("Resting heart rate (bpm)", 30, 120, p.resting_hr if p else 65)
        exp = c2.number_input("Running experience (months)", 0, 600, p.experience_months if p else 24)
        course = c3.selectbox("Race course", COURSE_ORDER, index=COURSE_ORDER.index(p.course) if p else 0)
        injury = c1.selectbox("Injury history", INJURY_ORDER,
                              index=INJURY_ORDER.index(p.injury_history) if p else 0)
        pb_options = ["None"] + list(PB_DISTANCE_KM)
        pb_dist = c2.selectbox("Personal best distance", pb_options,
                               index=pb_options.index(p.pb_distance) if p and p.has_pb else 0,
                               format_func=lambda d: d if d == "None" else DIST_NAMES[d],
                               help="Your best race time at any of the four distances. Pick None if you "
                                    "have not raced.")
        ph, pm, ps = pb_hms(p.pb_minutes) if p and p.has_pb else (0, 0, 0)
        th, tm, ts = c3.columns(3)
        pb_h = th.number_input("PB h", 0, 9, ph, help="Personal best time: hours")
        pb_m = tm.number_input("PB min", 0, 59, pm, help="Personal best time: minutes")
        pb_s = ts.number_input("PB s", 0, 59, ps, help="Personal best time: seconds")
        go = st.form_submit_button("Predict my race times", type="primary")
    if go:
        try:
            pb = None if pb_dist == "None" else pb_minutes_from_hms(int(pb_h), int(pb_m), int(pb_s))
            prof = RunnerProfile(age=int(age), bmi=float(bmi), gender=gender, weekly_km=float(weekly),
                                 runs_per_week=int(runs), long_run_km=float(long_run), resting_hr=int(rhr),
                                 experience_months=int(exp), course=course, injury_history=injury, pb_minutes=pb,
                                 pb_distance="M" if pb_dist == "None" else pb_dist)
            r.marathon_min = predict_marathon_min(model(), prof)
            r.profile = prof.to_dict()
            save(r)
        except (ValueError, IndexError) as e:
            st.error(f"Could not predict: {e}")
            return
    p = r.runner_profile
    if r.marathon_min is None or p is None:
        return
    err = typical_error_min(p.has_pb)
    st.subheader("Your predicted times")
    times = predicted_times_s(r.marathon_min)
    cards = {d: (DIST_NAMES[d], fmt_time(t), f"{fmt_pace(t / c2config.DISTANCE_KM[d])} pace")
             for d, t in times.items()}
    # The marathon is the model's own output; the other three come from it through Riegel (P-2).
    st.html(theme.bib_card(r.name, cards["M"], [cards[d] for d in ("5K", "10K", "HM")]))
    riegel_note = ("The other distances use Riegel's exponent 1.06; for recreational runners this makes them "
                   "slightly slow (conservative), see P-2.")
    if p.has_pb and not p.marathon_finisher:  # P-3: error not measured for a converted PB
        st.caption(f"Typical error of the marathon prediction: not measured for a {DIST_NAMES[p.pb_distance]} "
                   f"best converted to a marathon. For reference, the mean absolute error on held-out test "
                   f"runners (synthetic data) is ±{typical_error_min(True):.0f} min with a marathon PB and "
                   f"±{typical_error_min(False):.0f} min with no PB. {riegel_note}")
        st.caption(f"Your {DIST_NAMES[p.pb_distance]} best of {hms(p.pb_minutes)} went into "
                   f"the model as a {hms(p.pb_marathon_min)} marathon (Riegel 1.06, P-3). Riegel 1.06 tends to "
                   f"make this marathon equivalent too fast for recreational runners, so your predicted times "
                   f"may be optimistic.")
    else:
        st.caption(f"Typical error of the marathon prediction: ±{err:.0f} min "
                   f"({'runners with a marathon PB' if p.has_pb else 'runners with no PB'}, mean absolute error "
                   f"on held-out test runners, synthetic data). {riegel_note}")
    for w in out_of_range(p):
        st.warning(f"{w}. The model has not seen values like this, so treat the prediction with extra care.")
    st.info("Next: **2 · Plan setup**.")


# ---------------------------------------------------------------------------------------
# 2 Plan setup (handoff -> Component 2)
# ---------------------------------------------------------------------------------------

def next_monday(d: date) -> date:
    return d + timedelta(days=(7 - d.weekday()) % 7 or 7)


def page_setup(r: Runner) -> None:
    st.header("2 · Set up your plan")
    p = r.runner_profile
    if r.marathon_min is None or p is None:
        st.warning("Do **1 · Prediction** first.")
        return
    times = predicted_times_s(r.marathon_min)
    hint = times["M"] / c2config.DISTANCE_KM["M"] + config.EASY_PACE_HINT_OFFSET_S
    start_default = next_monday(date.today())
    if r.logs:
        st.warning("You already have a plan with logged weeks. Building a new plan starts again from week 1 "
                   "and clears those logs.")
    with st.form("setup"):
        c1, c2 = st.columns(2)
        dist = c1.selectbox("Target race", list(DIST_NAMES), index=3, format_func=lambda d: DIST_NAMES[d])
        easy = c2.text_input("Easy (conversational) pace, min:sec per km", value=fmt_pace(hint)[:-3],
                             help="Pre-filled with your predicted marathon pace + 60 s/km. Replace it with "
                                  "the pace of your own easy runs.")
        start = c1.date_input("Plan start date", value=start_default)
        race = c2.date_input("Race date", value=start_default + timedelta(weeks=config.DEFAULT_PLAN_WEEKS, days=-1))
        km = c1.number_input("Current weekly running (km)", 0.0, 250.0, float(p.weekly_km), 1.0)
        lr = c2.selectbox("Long-run day", [RACE_WEEKDAY] + list(WEEKDAYS), index=0,
                          help="Default: the long run is on the same weekday as your race (A-43).")
        maxhr = c1.number_input("Max heart rate (optional, 0 = unknown)", 0, 230, 0)
        injured = c2.checkbox("I am injured or in pain right now")
        city = c1.text_input("Home city (for heat advice; leave blank for none)", value=r.home_city or "Kuala Lumpur",
                             help="Try Ipoh, George Town, Johor Bahru or Kuching. Times are in Malaysia time. "
                                  "Only the city name and coordinates rounded to ~11 km are stored (E-1).")
        usual = c2.time_input("Usual run time", value=dtime.fromisoformat(r.usual_run_time or "06:30"))
        st.markdown(f"**How has your week been?** ({config.RECOVERY_SCALE})")
        q = [st.slider(text, 1, 5, config.DEFAULT_RECOVERY_ANSWER, key=f"setup_q{i}")
             for i, text in enumerate(config.RECOVERY_QUESTIONS)]
        confirm = st.checkbox("Yes, replace my current plan") if r.logs else True
        go = st.form_submit_button("Build my plan", type="primary")
    if not go:
        if r.plan_inputs:
            st.success("You have a plan. See **3 · Training plan**.")
        return
    if not confirm:
        st.error("Tick 'replace my current plan' to build a new one.")
        return
    try:
        inputs = build_plan_inputs(has_pb=p.marathon_finisher, times_s=times, target_distance=dist,
                                   easy_pace_s_per_km=parse_duration(easy), current_weekly_km=km,
                                   recovery_answers=tuple(q), injury_flag=injured, race_date=race,
                                   start_date=start,
                                   long_run_weekday=None if lr == RACE_WEEKDAY else WEEKDAYS.index(lr),
                                   max_hr=int(maxhr) or None)
        plan = generate_plan(inputs)
    except ValueError as e:
        st.error(f"Component 2 could not build a plan: {e}")
        return
    if plan.status != "OK":
        st.error(f"No plan built: **{plan.status}**.")
        msgs(plan.warnings, "warning")
        msgs(plan.suggestions, "info")
        return
    r.set_plan(plan)
    if city.strip():
        try:
            loc = heat.set_home(r, city.strip(), usual)
            st.info(f"Heat advice on for {loc.city} ({loc.lat}, {loc.lon}), usual run time {usual:%H:%M}.")
        except WeatherUnavailable as e:
            r.home_city = r.home_lat = r.home_lon = None
            st.warning(f"Heat advice off: could not find '{city}' or reach the weather service ({e}).")
    else:
        r.home_city = r.home_lat = r.home_lon = None
    save(r)
    st.success(f"Plan built: {plan.N} weeks, capacity **{plan.capacity}** ({plan.c_rule}). "
               "Open **3 · Training plan**.")
    msgs(plan.warnings, "warning")
    msgs(plan.advisories, "warning")


# ---------------------------------------------------------------------------------------
# 3 Training plan (Component 2 output, with Component 3 changes)
# ---------------------------------------------------------------------------------------

def session_rows(week) -> list[dict]:
    rows = []
    for s in week.sessions:
        rows.append({"day": WEEKDAYS[s.weekday][:3], "date": f"{s.date:%d %b}", "title": s.title,
                     "km": f"{s.km:.1f}", "min": f"{s.minutes:.0f}", "zone": s.main_zone,
                     "rpe": "" if s.target_rpe is None else f"{s.target_rpe:g}",
                     "hr": f"{s.hr_range[0] or ''}-{s.hr_range[1] or ''}" if s.hr_range else "",
                     "rules": ", ".join(s.rule_trace)})
    return rows


def page_plan(r: Runner) -> None:
    st.header("3 · Your training plan")
    if not r.plan_inputs:
        st.warning("Do **2 · Plan setup** first.")
        return
    orig = r.original_plan()
    res = r.update()
    plan, state = res.plan, res.state
    st.html(theme.fact_strip([
        ("Race", DIST_NAMES[plan.inputs.target_distance], plan.inputs.race_date.strftime("%a %d %b %Y")),
        ("Weeks", str(plan.N + plan.hold_weeks), ""),
        ("Capacity", str(plan.capacity), f"rule {plan.c_rule}, recovery score {plan.recovery_score}/15"),
        ("Plan version", str(state.plan_version), state.plan_reason or ""),
        ("Status", str(state.status), "")]))
    msgs(plan.warnings, "warning")
    msgs(plan.advisories, "warning")

    points = ([(w.start_date, "Original plan", w.km) for w in orig.weeks]
              + [(w.start_date, "Current plan", w.km) for w in plan.weeks]
              + [(h.start_date, "You ran", h.actual_km) for h in state.history])
    chart = pd.DataFrame(points, columns=["Week starting", "Series", "value"])
    chart["Week starting"] = pd.to_datetime(chart["Week starting"])
    st.subheader("Weekly km: plan against what you ran")
    st.altair_chart(series_chart(chart, "Week starting", "Week starting", "km"), width="stretch")
    st.caption("Dashed grey: the plan as first built. The table below lists the same weeks.")

    cur = current_week(res)
    rows = []
    for w in plan.weeks:
        changes = [t for t in w.rule_trace if t.startswith("C3:")]
        rows.append({"Week": w.label, "Dates": f"{w.start_date:%d %b} - {w.end_date:%d %b}",
                     "Phase": w.pacu_phase, "Type": w.week_type, "km": round(w.km, 1),
                     "Runs": len(w.runs), "ACWR": round(w.acwr, 2),
                     "Component 3 changes": ", ".join(changes),
                     "Now": "◀ this week" if cur is not None and w is cur else ""})
    st.subheader("Weeks")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    labels = [w.label for w in plan.weeks]
    pick = st.selectbox("Show sessions for week", labels,
                        index=labels.index(cur.label) if cur is not None else 0)
    w = plan.week(pick)
    st.html(theme.session_table(session_rows(w)))
    msgs(w.notes, "info")
    with st.expander("Paces used in this plan"):
        pz = plan.context.paces
        st.write({"Z1 recovery": fmt_pace(pz.z1), "Z2 easy": fmt_pace(pz.easy), "Z3 tempo": fmt_pace(pz.z3_tempo),
                  "Z4 threshold (10K pace)": fmt_pace(pz.z4), "Z5 intervals (5K pace)": fmt_pace(pz.z5),
                  "Race pace": fmt_pace(pz.race)})


# ---------------------------------------------------------------------------------------
# 4 This week (log + check-in -> Component 3)
# ---------------------------------------------------------------------------------------

def logs_frame(week, logs: list[SessionLog]) -> pd.DataFrame:
    by_ref = {l.planned_session_ref: l for l in logs}
    rows = []
    for s in sorted(week.runs, key=lambda s: s.date):
        ref = session_ref(week, s)
        lg = by_ref.get(ref)
        rows.append({"ref": ref, "Day": f"{WEEKDAYS[s.weekday][:3]} {s.date:%d %b}", "Session": s.title,
                     "Planned min": round(s.minutes), "Planned km": round(s.km, 1),
                     "Done": lg is not None and lg.status == DONE,
                     "Minutes": lg.minutes if lg and lg.minutes else 0.0,
                     "RPE (1-10)": lg.rpe if lg and lg.rpe else None,
                     "km": lg.km if lg and lg.km else 0.0})
    return pd.DataFrame(rows)


def show_record(rec) -> None:
    st.markdown(f"#### Week {rec.week_label}: {ACTION_NAMES.get(rec.action, rec.action)}")
    st.success(rec.user_message or "Week recorded.")
    c = st.columns(4)
    c[0].metric("Planned", f"{rec.planned_minutes:.0f} min")
    c[1].metric("You ran", f"{rec.actual_minutes:.0f} min")
    if rec.compliance is not None:
        c[1].caption(f"{rec.compliance * 100:.0f}% of plan")
    c[2].metric("Load ratio (ACWR)", f"{rec.actual_acwr:.2f}" if rec.actual_acwr is not None else "-")
    c[2].caption("this week's load / mean of the previous 4 weeks")
    if rec.next_level_km_before is not None and rec.next_level_km_after is not None:
        c[3].metric(f"Next week ({rec.next_week_label}) level", f"{rec.next_level_km_after:.1f} km")
        c[3].caption(f"was {rec.next_level_km_before:.1f} km "
                     f"({rec.next_level_km_after - rec.next_level_km_before:+.1f} km)")
    st.write("**Rules that fired:** " + "; ".join(rule_label(x) for x in rec.rules_fired))
    msgs(rec.advisories, "warning")
    msgs(rec.notes, "info")


def heat_section(r: Runner, res, w, key: str, indoor: frozenset) -> None:
    """Heat Engine advice for this week's runs inside the 7-day window (W5, W7-W11)."""
    st.markdown(f"#### Heat advice · {r.home_city} · usual run time {r.usual_run_time}")
    with st.spinner("Checking the weather (the first time loads the WBGT library, about 15 s)..."):
        before = dict(r.heat_baseline or {})
        adv = heat.week_advice(r, res, w, heat.provider(), indoor)
        if (r.heat_baseline or {}) != before:
            save(r)
    if not adv:
        st.caption("No sessions inside the 7-day forecast window.")
        return
    b = (r.heat_baseline or {}).get("wbgt")
    st.caption(f"Your baseline WBGT at {r.usual_run_time}: {b:.1f} °C (median of the 30 days before the plan, W6). "
               "Paces slow down only when it is hotter than that (W7, E-5)." if b is not None
               else "No baseline yet (W6), so paces are not heat-adjusted.")
    for s in sorted(w.runs, key=lambda s: s.date):
        ref = session_ref(w, s)
        if ref not in adv:
            continue
        a = adv[ref]
        c = st.columns([4, 1], vertical_alignment="center")
        day = f"{WEEKDAYS[s.weekday][:3]} {s.date:%d %b}"
        if a is None:
            c[0].html(theme.heat_row(day, s.title, "", "Treadmill", "No heat advice indoors (W11)."))
        else:
            chip = theme.heat_chip(a.heat_level, a.heat_label or "", H.LEVEL_COLOURS.get(a.heat_level, "#9e9e9e"))
            wb = f"WBGT {a.wbgt_mean:.1f} °C" if a.wbgt_mean is not None else ""
            extra = f" Weather replayed from {a.replayed_from}." if a.replayed_from else ""
            if a.weather_source == "live" and a.wbgt_mean is not None:
                extra = " Hourly weather estimate."
            c[0].html(theme.heat_row(day, s.title, chip, wb, a.user_message + extra))
        c[1].checkbox("Treadmill", key=f"tm-{key}-{ref}")
    st.caption(f"{H.ATTRIBUTION}. Advice only: the plan itself is not changed (E-9).")


def page_week(r: Runner) -> None:
    st.header("4 · This week")
    if not r.plan_inputs:
        st.warning("Do **2 · Plan setup** first.")
        return
    res = r.update()
    last = st.session_state.pop("just_submitted", None)
    if last:
        for rec in [x for x in res.records if (x.plan_version, x.week_label) == tuple(last)]:
            show_record(rec)
        st.divider()
    if is_paused(res):
        st.error("Your plan is **paused** because you reported pain two weeks in a row (R1). "
                 "See a health professional. When you can run without pain, resume: PACU rebuilds the plan "
                 "from your recent training (R2).")
        msgs([m for m in res.notes if m.code in ("STILL_PAUSED", "REPLAN_FAILED")], "warning")
        if st.button("I can run again: resume today", type="primary"):
            r.resume_now()
            save(r)
            st.rerun()
        w = current_week(res)
        if w is None:
            return
        st.markdown(f"**Still not running?** Submit week {w.label} ({w.start_date:%d %b} - {w.end_date:%d %b}) "
                    "as a rest week. Nothing is logged; the plan stays paused.")
        q = [st.slider(text, 1, 5, config.DEFAULT_RECOVERY_ANSWER, key=f"rq{i}-{w.label}")
             for i, text in enumerate(config.RECOVERY_QUESTIONS)]
        pain = st.checkbox("I still have pain", value=True, key=f"rpain-{w.label}")
        if st.button("Submit a rest week"):
            r.submit_week(res, w, [], tuple(q), pain)
            save(r)
            st.session_state["just_submitted"] = [res.state.plan_version, w.label]
            st.rerun()
        return
    if res.state.plan_version > 1 and res.state.plan_created_on == r.today_date:
        st.info(f"New plan (version {res.state.plan_version}) from today: {res.state.plan_reason}. "
                "Component 2 rebuilt it from your recent weekly km.")
    w = current_week(res)
    if w is None:
        st.success("Race week is done. Congratulations! See **5 · Adjustments** for the whole story.")
        return
    st.html(theme.week_card(f"Week {w.label}", f"{w.start_date:%a %d %b} to {w.end_date:%a %d %b}",
                            w.pacu_phase, w.week_type,
                            [("planned km", f"{w.km:.1f}"),
                             ("planned min", f"{sum(s.minutes for s in w.runs):.0f}"),
                             ("runs", str(len(w.runs)))]))
    if r.today_date < w.end_date:
        st.caption(f"Demo clock: {r.today_date:%a %d %b}. Submitting this week moves the clock to "
                   f"{w.end_date + timedelta(days=1):%a %d %b}.")
    key = f"v{res.state.plan_version}-{w.label}"
    indoor = frozenset(session_ref(w, s) for s in w.runs if st.session_state.get(f"tm-{key}-{session_ref(w, s)}"))
    if r.heat_on:
        heat_section(r, res, w, key, indoor)
    preset = st.selectbox("Quick fill (demo)", ("manual",) + PRESETS,
                          format_func=lambda k: "Enter it myself" if k == "manual" else PRESET_NAMES[k],
                          key=f"preset-{key}")
    frame = logs_frame(w, preset_logs(w, "as_planned" if preset == "manual" else preset))
    if preset == "manual":  # planned values pre-filled; the runner ticks what was done
        frame["Done"] = False
    frame["Start"] = r.usual_run_time or "06:30"
    frame["Treadmill"] = [ref in indoor for ref in frame["ref"]]
    edited = st.data_editor(
        frame, key=f"editor-{key}-{preset}-{hash(indoor)}", hide_index=True, width="stretch",
        disabled=["Day", "Session", "Planned min", "Planned km"], column_order=[
            "Day", "Session", "Planned min", "Planned km", "Done", "Minutes", "RPE (1-10)", "km"]
        + (["Start", "Treadmill"] if r.heat_on else []),
        column_config={"Start": st.column_config.TextColumn(help="Start time HH:MM (for the weather, W12)"),
                       "Minutes": st.column_config.NumberColumn(min_value=0.0, step=1.0),
                       "RPE (1-10)": st.column_config.NumberColumn(min_value=1, max_value=10, step=1),
                       "km": st.column_config.NumberColumn(min_value=0.0, step=0.1)})
    with st.expander("Add an extra run that was not in the plan"):
        ex_on = st.checkbox("Add extra run", key=f"ex-{key}")
        ec = st.columns(4)
        ex_day = ec[0].date_input("Date", value=w.start_date, min_value=w.start_date, max_value=w.end_date,
                                  key=f"exd-{key}")
        ex_min = ec[1].number_input("Minutes", 1.0, 400.0, 30.0, key=f"exm-{key}")
        ex_rpe = ec[2].number_input("RPE", 1, 10, 3, key=f"exr-{key}")
        ex_km = ec[3].number_input("km", 0.0, 60.0, 5.0, key=f"exk-{key}")
    st.markdown(f"**Weekly check-in** ({config.RECOVERY_SCALE})")
    q = [st.slider(text, 1, 5, config.DEFAULT_RECOVERY_ANSWER, key=f"q{i}-{key}")
         for i, text in enumerate(config.RECOVERY_QUESTIONS)]
    pain = st.checkbox("I had pain while running this week", key=f"pain-{key}")
    if st.button("Submit this week", type="primary"):
        logs = []
        for _, row in edited.iterrows():
            d = date.fromisoformat(row["ref"].split("-", 1)[1])
            if row["Done"]:
                rpe = row["RPE (1-10)"]
                start = None
                if r.heat_on and str(row.get("Start") or "").strip():
                    try:
                        start = dtime.fromisoformat(str(row["Start"]).strip())
                    except ValueError:
                        st.error(f"Start time '{row['Start']}' is not HH:MM.")
                        return
                logs.append(SessionLog(d, row["ref"], DONE, minutes=float(row["Minutes"] or 0),
                                       rpe=None if pd.isna(rpe) else int(rpe), km=float(row["km"] or 0),
                                       start_time=start, indoor=bool(row.get("Treadmill", False))))
            else:
                logs.append(SessionLog(d, row["ref"], SKIPPED))
        if ex_on:
            logs.append(SessionLog(ex_day, None, DONE, minutes=float(ex_min), rpe=int(ex_rpe), km=float(ex_km)))
        if r.heat_on:
            with st.spinner("Attaching the weather to your runs (W12)..."):
                logs = heat.attach(r, logs, heat.provider())
        try:
            r.submit_week(res, w, logs, tuple(q), pain)
        except ValueError as e:
            st.error(f"Not saved: {e}")
            return
        save(r)
        st.session_state["just_submitted"] = [res.state.plan_version, w.label]
        st.rerun()


# ---------------------------------------------------------------------------------------
# 5 Adjustments (Component 3 records)
# ---------------------------------------------------------------------------------------

def page_adjustments(r: Runner) -> None:
    st.header("5 · How your plan adapted")
    if not r.plan_inputs:
        st.warning("Do **2 · Plan setup** first.")
        return
    res = r.update()
    if not res.records:
        st.info("No weeks submitted yet.")
        return
    df = pd.DataFrame([(pd.Timestamp(x.week_start), s, v) for x in res.records
                       for s, v in (("Current plan", x.planned_minutes), ("You ran", x.actual_minutes))],
                      columns=["Week starting", "Series", "value"])
    df = df.groupby(["Week starting", "Series"], as_index=False)["value"].sum()
    st.subheader("Minutes per week: planned against what you ran")
    st.altair_chart(series_chart(df, "Week starting", "Week starting", "minutes", kind="bar"), width="stretch")
    st.caption("Adherence is measured in minutes (B-12). Component 3 changes only next week, always through "
               "Component 2, which re-checks every safety rule.")
    msgs(res.notes, "info")  # plan-level events: resumes, re-plans, logs outside the plan
    for v in res.state.plan_versions:
        st.info(f"Plan version {v['version']} ({v['reason']}) was replaced on {v['superseded_on']:%d %b %Y}.")
    for rec in reversed(res.records):
        with st.expander(f"Week {rec.week_label} (plan v{rec.plan_version}): "
                         f"{ACTION_NAMES.get(rec.action, rec.action)} · {', '.join(rec.rules_fired)}"):
            show_record(rec)


def main() -> None:
    st.html(theme.css())
    page = sidebar()
    r = runner()
    if r is None:
        st.title("PACU · Personalized Adaptive Coach for U")
        st.write("Create or pick a runner in the sidebar to start.")
        st.markdown("1. **Prediction** (Component 1, machine learning) → 2. **Plan setup** (Component 2, "
                    "rule-based plan) → 3. **Training plan** → 4. **This week**: log runs and check in → "
                    "5. **Adjustments** (Component 3, closed-loop control).")
        return
    {PAGES[0]: page_prediction, PAGES[1]: page_setup, PAGES[2]: page_plan, PAGES[3]: page_week,
     PAGES[4]: page_adjustments}[page](r)


main()
