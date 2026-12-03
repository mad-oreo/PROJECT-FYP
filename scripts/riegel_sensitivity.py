"""Riegel exponent sensitivity (docs/07, Q2 and Q3).

How much the 5K / 10K / HM times, and the paces built from them, change if the Riegel
exponent is 1.07 or 1.08 instead of PACU's 1.06 (P-2). Two directions, as in PACU:
  A. marathon prediction -> shorter distances (Component 1 pipeline), using the four
     demo runners' predicted marathon times from reports/full_pipeline_current.json;
  B. shorter-race personal best -> marathon equivalent (P-3), illustrative PBs.

Writes results/riegel_sensitivity.md and .csv. No timestamps, so re-runs are identical.
Nothing here changes src/riegel.py: 1.06 stays the PACU value (D7).
"""
import csv
import json
from pathlib import Path

from src.riegel import DISTANCES_KM, riegel

ROOT = Path(__file__).resolve().parent.parent
DEMO_JSON = ROOT / "reports" / "full_pipeline_current.json"
OUT_MD = ROOT / "results" / "riegel_sensitivity.md"
OUT_CSV = ROOT / "results" / "riegel_sensitivity.csv"

PACU_EXPONENT = 1.06            # P-2, src/riegel.py default
ALTERNATIVES = (1.07, 1.08)     # 1.07: Vickers & Vertosick (2016) main value; 1.08: Riegel (1981) world-class
MARATHON_KM = DISTANCES_KM["42K"]
SHORT = ("5K", "10K", "21K")
LABEL = {"5K": "5K", "10K": "10K", "21K": "HM", "42K": "M"}

# Illustrative personal bests for direction B (inputs, not design rules)
EXAMPLE_PBS = (("5K", 25.0), ("5K", 30.0), ("5K", 35.0),
               ("10K", 50.0), ("10K", 60.0), ("21K", 120.0), ("21K", 135.0))


def hms(minutes):
    s = round(minutes * 60)
    h, rest = divmod(s, 3600)
    m, sec = divmod(rest, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def signed_seconds(x):
    return f"{x:+.0f} s"


def demo_runners():
    rows = json.loads(DEMO_JSON.read_text(encoding="utf-8"))
    seen = {}
    for r in rows:
        seen.setdefault(r["runner"], (r["label"], r["predicted_marathon_min"]))
    return [(rid, label, m) for rid, (label, m) in seen.items()]


def main():
    exponents = (PACU_EXPONENT,) + ALTERNATIVES
    csv_rows = []
    md = ["# Riegel exponent sensitivity", "",
          "PACU converts times with Riegel's power law, T2 = T1 x (D2 / D1)^b, with b = 1.06 "
          "(`src/riegel.py`; D7, P-2). This table shows what changes at b = 1.07 (the value "
          "Vickers & Vertosick, 2016, used for recreational runners) and b = 1.08 (Riegel, 1981, "
          "world-class runners). It measures the size of the exponent choice only: the data has no "
          "times at 5K, 10K or HM, so which exponent is right for these runners cannot be tested here.",
          ""]

    # Direction A: relative effect (independent of the runner)
    md += ["## A. Marathon prediction -> shorter distances (Component 1 pipeline)", "",
           "### How much slower 1.06 is, by distance (same for every runner)", "",
           "| Distance | vs 1.07 | vs 1.08 |", "|---|---|---|"]
    for d in SHORT:
        ratio = MARATHON_KM / DISTANCES_KM[d]
        cells = [f"{(ratio ** (alt - PACU_EXPONENT) - 1) * 100:+.1f}%" for alt in ALTERNATIVES]
        md.append(f"| {LABEL[d]} | " + " | ".join(cells) + " |")
    md += ["", "Positive = the 1.06 time is slower. Riegel multiplies by a fixed factor, so the "
           "model's own percentage error (MAPE 3.92%, `results/tuning_v2_report.md`) carries over "
           "unchanged and the exponent effect comes on top.", ""]

    md += ["### Demo runners (predicted marathon from `reports/full_pipeline_current.json`)", "",
           "The JSON rounds the predicted marathon to 0.1 min, so times can differ by a second or "
           "two from `reports/full_pipeline_current.md`.", "",
           "Pace change = (1.06 time - other time) / distance: how much slower per km the paces "
           "built from that distance are at 1.06.", "",
           "| Runner | Predicted M | Distance | b = 1.06 | b = 1.07 | b = 1.08 | Pace change vs 1.07 | vs 1.08 |",
           "|---|---|---|---|---|---|---|---|"]
    for rid, label, m in demo_runners():
        for d in SHORT:
            km = DISTANCES_KM[d]
            t = {b: riegel(m, MARATHON_KM, km, b) for b in exponents}
            pace = [(t[PACU_EXPONENT] - t[alt]) * 60 / km for alt in ALTERNATIVES]
            md.append(f"| {rid} ({label}) | {hms(m)} | {LABEL[d]} | {hms(t[1.06])} | {hms(t[1.07])} | "
                      f"{hms(t[1.08])} | {signed_seconds(pace[0])}/km | {signed_seconds(pace[1])}/km |")
            csv_rows.append({"direction": "A_marathon_to_short", "case": rid, "from": "M",
                             "from_min": round(m, 2), "to": LABEL[d],
                             **{f"b{b}_min": round(t[b], 2) for b in exponents},
                             **{f"pace_s_per_km_vs_{alt}": round(p, 1) for alt, p in zip(ALTERNATIVES, pace)}})

    # Direction B: PB -> marathon equivalent (P-3)
    md += ["", "## B. Shorter-race personal best -> marathon equivalent (P-3)", "",
           "Illustrative personal bests. Here 1.06 gives the **faster** marathon, the direction "
           "Vickers & Vertosick (2016, Abstract; Table 4) found too fast for recreational runners.", "",
           "| PB | b = 1.06 | b = 1.07 | b = 1.08 | 1.06 faster than 1.08 by |", "|---|---|---|---|---|"]
    for d, pb in EXAMPLE_PBS:
        t = {b: riegel(pb, DISTANCES_KM[d], MARATHON_KM, b) for b in exponents}
        md.append(f"| {LABEL[d]} {hms(pb)} | {hms(t[1.06])} | {hms(t[1.07])} | {hms(t[1.08])} | "
                  f"{t[1.08] - t[1.06]:.1f} min |")
        csv_rows.append({"direction": "B_pb_to_marathon", "case": f"{LABEL[d]} {hms(pb)}", "from": LABEL[d],
                         "from_min": pb, "to": "M", **{f"b{b}_min": round(t[b], 2) for b in exponents},
                         **{f"pace_s_per_km_vs_{alt}": "" for alt in ALTERNATIVES}})

    md += ["", "## Reading", "",
           "- The exponent matters most where the distance gap is largest: about 4% at 5K, "
           "under 1.5% at HM. At 5K that is as large as the model's own error.",
           "- Direction A (the pipeline): 1.06 gives slower short-race times, so Z4/Z5 paces are "
           "conservative. Direction B (a 5K/10K PB as input): 1.06 gives a faster marathon "
           "equivalent, so the model input leans optimistic.",
           "- 1.06 is kept (D7). This table is the evidence for how much that choice moves the "
           "numbers; it is not a test of which exponent is correct.", ""]

    OUT_MD.write_text("\n".join(md), encoding="utf-8")
    with OUT_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0]))
        w.writeheader()
        w.writerows(csv_rows)
    print(f"wrote {OUT_MD.relative_to(ROOT)} and {OUT_CSV.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
