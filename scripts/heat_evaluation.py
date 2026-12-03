"""Heat Engine evaluation EV1-EV6 (brief Section 9) -> reports/heat_evaluation.md and .csv.

Run from the project root:   python scripts/heat_evaluation.py

Fixtures only (tests/fixtures/weather/), no network, no timestamps: re-running unchanged code
reproduces the report byte for byte. Numbers only; the choice of HEAT_PACE_COEF is made in the
thesis, not here.

Scenario dates (EV4): every persona's first two plan weeks are mapped onto fixed fixture dates,
plan day 1 -> Monday 2 Nov 2026 (inside both the Kuala Lumpur and the Cameron Highlands
fixture). The runner's home is Kuala Lumpur, so the W6 baseline is the KL median at the usual
run time over the 30 days before 2 Nov. Two usual run times are reported: 06:30 (the brief's
default) and 17:30 (an after-work runner); the second is an extra scenario, not a rule.
EV6 maps every simulated log date cyclically onto the 92 KL fixture days.
"""
from __future__ import annotations

import csv
import io
import os
import statistics
import sys
import warnings
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from pathlib import Path

warnings.filterwarnings("ignore")
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "4")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.component2 import generate_plan  # noqa: E402
from components.component2.zones import fmt_pace  # noqa: E402
from components.component3 import config as c3config  # noqa: E402
from components.component3.logs import session_ref  # noqa: E402
from components.component3.replay import replay  # noqa: E402
from components.component3.serialize import record_to_dict  # noqa: E402
from components.component3.simulation import SCENARIOS, simulate  # noqa: E402
from components.heat import config as H  # noqa: E402
from components.heat.advice import adjusted_pace, advise  # noqa: E402
from components.heat.attach import attach_weather  # noqa: E402
from components.heat.baseline import baseline_wbgt  # noqa: E402
from components.heat.levels import heat_level, level_label  # noqa: E402
from components.heat.models import HourlyWeather  # noqa: E402
from components.heat.provider import FixtureProvider  # noqa: E402
from components.heat.wbgt import add_wbgt, wbgt_hours  # noqa: E402
from components.heat.window import window  # noqa: E402
from personas.loader import all_personas  # noqa: E402

EV4_DAY1 = date(2026, 11, 2)  # DEFINITION: fixed fixture date for plan day 1 (EV4)
RUN_TIMES = (time(6, 30), time(17, 30))  # 06:30 = brief default; 17:30 = extra evening scenario
DELTAS = (1, 2, 4, 6)  # EV5 delta WBGT (deg C), from the brief
LIMITATIONS = (
    "WBGT is estimated from model weather, not measured on site (Racinais et al., 2023).",
    "Grid weather, not microclimate.",
    "The coefficients come from marathon races and from Twb / sWBGT / WBGT, but are applied here to "
    "training sessions using WBGT.",
    "The ability effect is contested, so one slope is used for everyone.",
    "No real-runner validation.",
)


def table(header, rows):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return out


def ev1():
    rows = [(f"{v:.2f}", heat_level(v), level_label(heat_level(v)))
            for v in (20.99, 21.0, 24.99, 25.0, 27.99, 28.0, 30.99, 31.0)]
    expected = [1, 2, 2, 3, 3, 4, 4, 5]
    ok = [r[1] for r in rows] == expected
    return rows, ok


def ev2():
    """The library's own published test case (kwodzicki/pywbgt tests/test_liljegren.py, values for
    metpy==1.6.3), run through our wrapper with the test's settings."""
    lat = 33 + (43 + 59 / 60) / 60
    lon = -84 + (22 + 59 / 60) / 60
    mph = 0.44704
    hours = [HourlyWeather(datetime(2000, 6, 1, 16), 25.0, 0.0, 15.0, 1.0 * mph, 500.0, 985.0),
             HourlyWeather(datetime(2000, 6, 1, 16), 35.0, 0.0, 25.0, 5.0 * mph, 805.0, 1013.0)]
    got = wbgt_hours(hours, lat, lon, gmt=0.0, avg_min=1.0, zspeed_m=2.0, min_speed_ms=0.13)
    ref = [27.218622, 33.58471]
    return [(i + 1, f"{g:.4f}", f"{r:.4f}", f"{abs(g - r):.4f}") for i, (g, r) in enumerate(zip(got, ref))], \
        all(abs(g - r) < 1e-3 for g, r in zip(got, ref))


def ev3(fx, kl):
    s = add_wbgt(fx.series(kl, date(2026, 8, 21), date(2026, 11, 20)))
    rows = []
    for hr in range(5, 22):
        vals = [h.wbgt_c for h in s.hours if h.time.hour == hr]
        lv = [heat_level(v) for v in vals]
        pct = [100.0 * lv.count(k) / len(lv) for k in range(1, 6)]
        rows.append((f"{hr:02d}:00", f"{statistics.median(vals):.1f}") + tuple(f"{p:.0f}" for p in pct))
    return rows, s


def ev4(fx, kl, cam, personas):
    detail, summary = [], []
    for rt in RUN_TIMES:
        base = baseline_wbgt(fx, kl, rt, EV4_DAY1)
        for pid, inputs in personas:
            plan = generate_plan(inputs)
            if plan.status != "OK":
                continue
            d0 = plan.weeks[0].start_date
            for loc in (kl, cam):
                fired = {"W7": 0, "slowed": 0, "W8": 0, "W9": 0, "W10": 0}
                n = 0
                for w in plan.weeks[:2]:
                    for s in sorted(w.runs, key=lambda x: x.date):
                        real = EV4_DAY1 + timedelta(days=(s.date - d0).days)
                        ser = add_wbgt(fx.series(loc, real, real))
                        adv = advise(replace(s, date=real), session_ref(w, s), ser, base, loc, rt)
                        n += 1
                        for k in ("W7", "W8", "W9", "W10"):
                            fired[k] += k in adv.rules_fired
                        fired["slowed"] += bool(adv.pace_target_adjusted and adv.pace_target_original
                                                and adv.pace_target_adjusted
                                                > adv.pace_target_original + H.PACE_CHANGE_DISPLAY_MIN_S)
                        target = ("effort " + (f"RPE {adv.rpe_range[0]}-{adv.rpe_range[1]}" if adv.rpe_range else "")
                                  if adv.effort_mode else
                                  f"{fmt_pace(adv.pace_target_original)} -> {fmt_pace(adv.pace_target_adjusted)}"
                                  if adv.pace_target_adjusted else "-")
                        detail.append({"run_time": rt.strftime("%H:%M"), "persona": pid, "location": loc.city,
                                       "week": w.label, "date": real.isoformat(), "session": s.title,
                                       "minutes": round(s.minutes), "wbgt_mean": adv.wbgt_mean,
                                       "wbgt_max": adv.wbgt_max, "level": adv.heat_level,
                                       "baseline": round(base, 2), "target": target,
                                       "best_start": adv.best_start.strftime("%H:%M") if adv.best_start else "",
                                       "swaps": "; ".join(adv.swap_options), "rules": ",".join(adv.rules_fired)})
                summary.append((rt.strftime("%H:%M"), pid, loc.city.split(",")[0], n, fired["W7"], fired["slowed"],
                                fired["W8"], fired["W9"], fired["W10"]))
    return detail, summary


def ev5(personas, kl_series):
    rows = []
    for pid, inputs in personas:
        plan = generate_plan(inputs)
        if plan.status != "OK":
            continue
        p = plan.context.paces
        for name, pace in (("easy", p.easy), ("threshold (Z4)", p.z4)):
            cells = [pid, name, fmt_pace(pace)]
            for coef in H.EV5_COEFS:
                cells.append(" / ".join(fmt_pace(adjusted_pace(pace, b + d, b, coef))
                                        for b, d in ((0.0, dd) for dd in DELTAS)))
            rows.append(tuple(cells))
    # on the KL fixture: delta = W5 mean (60 min from the usual time) minus the 30-day baseline
    fx_rows = []
    for rt in RUN_TIMES:
        deltas = []
        days = sorted({h.time.date() for h in kl_series.hours})
        for d in days[30:]:
            past = [x for x in kl_series.hours if d - timedelta(days=30) <= x.time.date() < d
                    and x.time.hour == rt.hour]
            b = statistics.median([x.wbgt_c for x in past])
            w = window(kl_series.day(d), datetime.combine(d, rt), 60)
            deltas.append(max(0.0, w[0] - b))
        deltas.sort()
        med, p90 = statistics.median(deltas), deltas[int(0.9 * (len(deltas) - 1))]
        fx_rows.append((rt.strftime("%H:%M"), f"{med:.2f}", f"{p90:.2f}", f"{max(deltas):.2f}")
                       + tuple(f"+{100 * c * med:.1f}% / +{100 * c * p90:.1f}%" for c in H.EV5_COEFS))
    return rows, fx_rows


def ev6(fx, personas, kl):
    on_cfg = c3config.with_overrides(HEAT_ENABLED=True)
    runs = records = mismatches = changed = 0
    for pid, inputs in personas:
        original = generate_plan(inputs)
        if original.status != "OK":
            continue
        for sc in SCENARIOS:
            run = simulate(pid, inputs, sc, "adaptive", 0, original=original)
            resumed = [r.week_start for r in run.records if r.plan_version == 2][:1]
            as_of = run.records[-1].week_end + timedelta(days=1)
            dates = sorted({x.date for x in run.logs})
            dmap = {d: date(2026, 8, 21) + timedelta(days=(d - dates[0]).days % 92) for d in dates}
            hot = attach_weather(run.logs, kl, fx.with_date_map(dmap), time(6, 30))
            base = replay(original, run.logs, run.checkins, as_of, resumed)
            on = replay(original, hot, run.checkins, as_of, resumed, cfg=on_cfg)
            strip = lambda r: {k: v for k, v in record_to_dict(r).items() if k not in ("notes", "user_message")}
            runs += 1
            records += len(base.records)
            mismatches += sum(strip(a) != strip(b) for a, b in zip(base.records, on.records))
            mismatches += abs(len(base.records) - len(on.records))
            changed += sum(record_to_dict(a) != record_to_dict(b) for a, b in zip(base.records, on.records))
    return runs, records, mismatches, changed


def main() -> int:
    fx = FixtureProvider()
    cam, kl = sorted(fx.locations(), key=lambda l: l.city)
    personas = [(m["id"], i) for m, i in all_personas()]
    md = ["# Heat Engine evaluation (EV1-EV6)", "",
          "Fixtures only: Kuala Lumpur (3.1, 101.7), 21 Aug - 20 Nov 2026, and Cameron Highlands (4.5, 101.4), "
          "22 Oct - 20 Nov 2026, recorded from the Open-Meteo Historical API (`scripts/record_weather_fixtures.py`). "
          "WBGT: Liljegren method via pywbgt 3.0.7. Numbers only; no coefficient is chosen here. "
          f"{H.ATTRIBUTION}.", ""]

    r1, ok1 = ev1()
    md += ["## EV1 Threshold verification (W4)", ""] + table(["WBGT", "level", "label"], r1) + \
          ["", f"All levels as specified: {'yes' if ok1 else 'NO'}.", ""]
    r2, ok2 = ev2()
    md += ["## EV2 WBGT check", "",
           "The library's own published Liljegren test case (kwodzicki/pywbgt, `tests/test_liljegren.py`, reference "
           "values for metpy 1.6.3), run through our wrapper with the test's settings (UTC, 1-min averaging, 2 m "
           "wind, minimum speed 0.13 m/s).", ""] + \
          table(["case", "our WBGT (C)", "library reference (C)", "difference"], r2) + \
          ["", f"Reproduced within 0.001 C: {'yes' if ok2 else 'NO'}.", ""]
    r3, kl_series = ev3(fx, kl)
    md += ["## EV3 Hour-of-day profile, Kuala Lumpur, 92 days", "",
           "Median WBGT and % of hours at each level, per clock hour (each hourly value covers [hour, hour+1)).",
           ""] + table(["hour", "median WBGT", "% L1", "% L2", "% L3", "% L4", "% L5"], r3) + [""]
    detail, summary = ev4(fx, kl, cam, personas)
    md += ["## EV4 Scenario runs (first 2 plan weeks per persona)", "",
           "Counts of sessions where each rule fired. Per-session detail (levels, adjusted paces, best times, swaps) "
           "is in `reports/heat_evaluation.csv`.", ""] + \
          table(["usual run time", "persona", "location", "sessions", "W7 applied", f"pace slowed (> {H.PACE_CHANGE_DISPLAY_MIN_S} s/km)",
                 "W8 effort mode", "W9 better time", "W10 safety swap"], summary)
    tot = {k: sum(r[i] for r in summary) for k, i in (("n", 3), ("W7", 4), ("slowed", 5), ("W8", 6), ("W9", 7),
                                                         ("W10", 8))}
    md += ["", f"Totals: {tot['n']} sessions; W7 applied {tot['W7']} (pace slowed {tot['slowed']}), W8 {tot['W8']}, "
               f"W9 {tot['W9']}, W10 {tot['W10']}.", ""]
    for rt in RUN_TIMES:
        ex = [d for d in detail if d["run_time"] == rt.strftime("%H:%M") and d["persona"] == "P03"]
        md += [f"Readable example, P03, usual run time {rt:%H:%M}:", ""] + \
              table(["location", "date", "session", "WBGT mean / max", "level", "target", "better time", "swaps"],
                    [(d["location"].split(",")[0], d["date"], d["session"], f"{d['wbgt_mean']} / {d['wbgt_max']}",
                      d["level"], d["target"], d["best_start"] or "-", d["swaps"] or "-") for d in ex]) + [""]
    r5, fx5 = ev5(personas, kl_series)
    md += ["## EV5 Sensitivity of HEAT_PACE_COEF", "",
           f"Adjusted pace at delta WBGT = {', '.join(str(d) for d in DELTAS)} C (in that order) for each coefficient.",
           ""] + table(["persona", "pace", "base"] + [f"coef {c}" for c in H.EV5_COEFS], r5) + \
          ["", "On the KL fixture: delta WBGT = 60-min W5 mean from the usual run time minus that day's 30-day "
               "baseline (negative deltas count as 0, E-5), over the last 62 fixture days; resulting slow-down "
               "at the median / 90th-percentile delta.", ""] + \
          table(["usual run time", "median delta", "90th pct delta", "max delta"]
                + [f"coef {c}" for c in H.EV5_COEFS], fx5) + [""]
    runs, records, mism, changed = ev6(fx, personas, kl)
    md += ["## EV6 Non-regression", "",
           "- Heat off: Component 2 reports (`reports/plans`, `reports/persona_report.md`) and the Component 3 "
           "simulation (`reports/c3_simulation.*`) regenerate byte-identical (checked when this code was "
           "committed; `git status` shows no report change).",
           f"- Heat on, weather attached to SC1-SC8 logs: {runs} runs (every persona x scenario, seed 0), "
           f"{records} weekly records; records that differ outside `notes` / `user_message`: {mism}; records whose "
           f"notes or message changed: {changed}. (The simulated logs use each zone's target RPE, so they never trigger "
           "N1 or an M5 failure and W13 has nothing to change; W13 itself is exercised in `tests/test_heat.py`.)", "",
           "## Limitations", ""] + [f"- {x}" for x in LIMITATIONS]
    (ROOT / "reports" / "heat_evaluation.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    buf = io.StringIO()
    wr = csv.DictWriter(buf, fieldnames=list(detail[0]), lineterminator="\n")
    wr.writeheader()
    wr.writerows(detail)
    (ROOT / "reports" / "heat_evaluation.csv").write_text(buf.getvalue(), encoding="utf-8")
    print("wrote reports/heat_evaluation.md and .csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
