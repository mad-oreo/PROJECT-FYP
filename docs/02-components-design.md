# 02 — Components Design

This is the detailed design of the three components. Items marked **[Naji's own
design]** are original contributions and must never be presented as
literature-derived. Items marked **[OPEN]** are unresolved decisions.

---

## Component 1 — Race Time Prediction

**Goal:** predict a runner's finish time, then express it across the four race
distances (5K, 10K, 21.1K, 42.2K).

**Approach:** supervised ML **regression** on `train.csv`.

- **Label:** `actual_finish_time_minutes`.
- **Excluded as leakage:** `target_finish_time_minutes` (it is the runner's *goal*,
  is highly correlated with the outcome, and would not be a learned input). Other
  outcome-derived columns to review for leakage: `goal_completion_rate`,
  `medal_outcome`. See `docs/06-data-dictionary.md`.
- **Redundancy:** `weekly_mileage_km` and `weekly_mileage_miles` are the same
  quantity — keep one.
- **Strong legitimate predictors:** `personal_best_minutes`, `weekly_mileage_km`,
  `long_run_distance_km`, experience. `vo2_max` is in the data but adds almost nothing
  once these are known (CV MAE 11.13 → 11.12, `results/feature_headroom.md`), and a runner
  cannot self-report it, so it is not a model input.

**Cross-distance conversion — decided 21 Nov 2026 (D7).** The dataset is
marathon-only, so a marathon prediction is converted to the other distances with
Riegel's power law, T2 = T1 × (D2 / D1)^1.06 (`src/riegel.py`). Form: Riegel (1981),
Table 1, p. 286. Exponent 1.06: conventional default, own-design item P-2 (Riegel's own
world-class value is 1.08). Limitation: Vickers & Vertosick (2016) found it too fast
for recreational marathons. Dash (2024) was the other candidate but needs each
runner's full running log, which PACU does not have. Details: `docs/03` D7,
`ASSUMPTIONS.md` P-2.

**Personal best from any distance (P-3, 25 Nov 2026).** In the app the personal best can
be a 5K, 10K, half-marathon or marathon time. A non-marathon time is converted to a
marathon equivalent with the same Riegel 1.06 before it goes into the model, because the
model was trained on marathon personal bests only. This is the direction Vickers &
Vertosick (2016) found too fast, so such predictions lean optimistic; it does not count as
a marathon finish for P-1. Details: `ASSUMPTIONS.md` P-3.

**Honesty note:** because data is synthetic and marathon-only, frame this component
as a **methodological pipeline demonstration**, not a real-world accuracy claim.

### [RESOLVED] Inference-time feature gap
Resolved by training the model on only the 11 inputs a runner can type in (10 required
plus an optional personal best; `src/pipeline.py`). The 21 extra dataset columns,
VO2max included, improve CV MAE by at most 0.15 min (`results/feature_headroom.md`), so
nothing measurable is lost. Easy pace is not a model input; it goes to Component 2.

---

## Component 2 — Training Plan Generation

A **staged crisp rule-based engine**: IF-THEN rules only, with no fuzzy logic, no ML and
no randomness, so it is deterministic. It is implemented in `components/component2/` (see
`README.md`). Every week and every session lists the IDs of the rules that produced it
(`rule_trace`). Rule families: Z (zones), C (capacity), P (plan length and phases),
V (volume), L (long run), T (taper), S (sessions), G (ACWR governor). Every number is
in `components/component2/config.py` with its source tag. Every own-design choice is in
`ASSUMPTIONS.md` (A-1 to A-49).

**Changed Nov 2026 (D9):** the capacity layer was a Mamdani fuzzy layer; it is now
crisp rules C1–C4. Fuzzy smoothing of the band edges is future work only.

### Capacity layer (crisp rules C1–C4) **[Naji's own design: bands, rules, priority]**
- **Inputs:** current weekly mileage (bands < 20 / 20–40 / > 40 km) and a recovery
  score from three self-report questions (sleep, muscle recovery, freshness; each 1–5;
  sum 3–15; bands 3–7 / 8–11 / 12–15).
- **Rules, lowest priority number wins:** C1 recovery Low → Conservative;
  C2 mileage Low → Conservative; C3 mileage High AND recovery High → Progressive;
  C4 otherwise → Standard. Capacity is fixed for the whole plan.
- **Capacity sets:** runs per week (3/4/5), hard sessions per week (1/2/2), the weekly
  volume step (1.6 km × runs) and the peak target.
- **Sourced parts:** the question set and 1–5 scale (Daniels, 2022, Table 2.1;
  Goldberg et al., 2025; Smyth et al., 2022), runs per week and hard sessions per week
  (Daniels, 2022, Ch. 16; Knopp et al., 2024). The bands, cut-offs, rules and priority
  order are own design. Full source map: `docs/04-citations-and-sources.md`.

### Intensity model
- **Five-zone HR/RPE intensity model**, anchored on **Knopp et al. (2024)**, the
  quantitative analysis of 92 sub-elite 12-week marathon plans, which provides
  evidence-based volume and intensity benchmarks for recreational runners.
- **Citation accuracy:** Knopp et al. **adapted** the five-zone model from
  **Jamnick et al.** and **Seiler**. Do **not** credit Knopp as the originator of the
  zone framework (confirmed in the paper's Table 2 and methods).
- Zone paces come from the runner's easy pace and Component 1's predicted paces (no
  VDOT, D2). The pace targets and load RPE values are own design (A-12, A-33).

### Periodisation, volume, taper
- Phase allocation from Daniels (2022), Fig. 10.2, mapped to base / build / peak /
  taper (A-1). Volume is held for 3 weeks, then a recovery week, then stepped up, and
  never exceeds the peak target. Long-run caps (L1, L2). Taper of 1/1/2/3 weeks
  (5K/10K/HM/M).

### Session synthesis
- Maps week volume + phase → named workouts on a fixed weekly layout around the
  long-run day: long run, easy runs, and hard sessions (threshold reps, tempo, race
  pace, intervals). Main-set caps follow Daniels (2022) Ch. 4. Long-track content
  follows Daniels (2022) Table 16.2. Short-track content and the rep sizing rules are
  **[Naji's own design]** (A-45, A-46).

### Safety governor
- Weekly **ACWR ≤ 1.5** (Zhou & Zhou, 2025), applied last to every week. A week above
  the cap is scaled down; the cut trims only that week. The way the cut factor is
  computed (A-49, bisection) is an implementation decision awaiting Naji's confirmation.

### Recovery score source
- **Primary (built):** the three-question self-report above.
- **Alternative:** a computed composite from objective markers (e.g. sleep, RHR,
  recovery_score field), D8.

### Calendar placement — [scope decision]
- **FYP-scoped implementation:** **fixed** weekly layout relative to a user-chosen
  long-run day (default: the race weekday). Component 3 can move the long-run day
  mid-plan with `change_long_run_day`.
- **Target / future work:** adaptive placement. Defended with a prepared viva
  script (see `docs/03-decisions-and-scope.md`).

---

## Component 3 — Closed-Loop Plan Adjustment

**Core deliverable:** a **Proportional Controller (PC)**.
**Fuzzy Feedback Controller:** future work only (Nov 2026; fuzzy logic is not used anywhere in the build, D9).
**Stretch / future work:** a **Differential Evolution** controller (demoted).

### Load currency
- **Adherence is measured in minutes** (B-12, Nov 2026): compliance = logged minutes ÷
  planned minutes; this is the signal the K rules act on. Reason: Component 2 plans load
  with midpoint RPE (e.g. Z2 = 3.5) but runners log whole numbers, so comparing loads would
  read a perfect runner as about 12% under plan.
- **session-RPE** = Borg CR10 rating × session duration in minutes, summed across
  the week into **arbitrary units (AU)**. It is used only for the ACWR safety history
  (M9, H1, H2).

### Control logic
- Each week, the controller compares logged minutes against the plan and outputs a
  scaling signal for the next week (K1: f = 1 + 0.5 e, only when e < -0.10).
- **Adjustment polarity: easing.** Skipping sessions → an **easier** next week.
  **[Naji's own design]** — this is deliberately *different* from Connor et al.'s
  *make-up* polarity (where missed load is added back). The choice of polarity and
  the **gain K** are Naji's contributions.
- **Architecture precedent:** Connor et al. (2022) for the closed-loop controller
  architecture — cite for the *architecture*, not for the easing polarity.

### Safety constraint
- **ACWR (acute:chronic workload ratio) cap of 1.5** limits how fast load can ramp.
- **Sourcing:** the 1.5 cap is taken via **Zhou & Zhou (2025)**. **Gabbett (2016)**
  is the conceptual origin of the ACWR injury-risk idea **but must be verified
  against the primary paper before being cited for the 1.5 figure** — Gabbett
  (2016) appears in the corpus only inside other papers' reference lists, not as a
  readable source. See `docs/04-citations-and-sources.md`.
- **Critique to acknowledge:** Bornn, Ward & Norman (2019) argue training schedule
  confounds the ACWR–injury relationship. Chapter 4 should frame the 1.5 ceiling
  as a **heuristic**, citing this critique honestly.

### Hooks provided by Component 2
- `govern_week` (every Component 3 target passes the ACWR governor), `make_recovery_week`
  (when the weekly recovery score is Low, 3–7), `change_long_run_day`,
  `clear_injury_flag`. See `README.md`.
- Added for Component 3 (Nov 2026, Component 3 brief Section 7.2): `scale_week` (K1 and
  catch_up), `cap_week_level` (K4), `advance_progression` (U1), `regovern_from` (H2),
  `strip_hard_sessions` (B-5). See `ASSUMPTIONS.md`, "Component 2 additions made for
  Component 3".

### Deferred justification
- The specific **K gain value** and the **ACWR ceiling rationale** are justified in
  **Chapter 4**, not Chapter 3.

---

## Heat Engine (W rules) — `components/heat/` (D11)

A separate rule-based layer that turns weather into training advice. It never edits the plan and is
not an input to the ML model. Brief: `..\Claude outputs\heat-engine-claude-code-prompt.md`; own-design
items E-1 to E-11 in `ASSUMPTIONS.md`; numbers in `components/heat/config.py`.

- **Weather (W1-W3).** Location = log location, else home (rounded to 1 decimal, E-1). Hourly
  temperature, humidity, dew point, 10 m wind, global radiation and pressure from Open-Meteo
  (forecast API for real dates; Historical API for replayed demo dates; recorded fixtures for tests).
  WBGT per hour by the Liljegren method via pywbgt 3.0.7 (never a simplified WBGT).
- **Levels (W4).** L1 < 21, L2 21-<25, L3 25-<28, L4 28-<31, L5 >= 31 C WBGT.
- **Session window (W5).** Time-weighted mean WBGT over the planned minutes; level from the hottest hour (E-3).
- **Baseline (W6).** Median WBGT at home at the usual run time over the 30 days before the plan (E-4).
- **Advice (W7-W11).** L1-L3: paces slowed by `1 + 0.010 x max(0, WBGT_mean - baseline)` (E-5, E-6).
  L4+: effort mode (RPE range from Component 2, no pace, E-7). Best start time 05:00-21:00 if at least
  1 C cooler (W9, E-8). L4+: safety swaps (move, treadmill, easy run of the same minutes for a HARD
  session; at L5 rest and `HEAT_DANGER`), always keeping the planned minutes (E-9). Treadmill = no advice.
- **Logs (W12).** Each done outdoor log gets a `WeatherSnapshot` (WBGT mean, level, temperature, RH,
  source). Weather never changes compliance.
- **Component 3 (W13, only when `HEAT_ENABLED`).** If N1 (easy runs too hard) fires on a run at L3+, the
  message mentions heat; a hot M5 failure adds `HARD_RPE_HIGH_IN_HEAT`. No change to M, R, K, U or H (E-10).
- **Modes.** `live`, `replay` (app default: demo dates outside the live window replay real weather from
  the same month and day of the most recent past year, labelled; E-11), `fixture` (tests, evaluation).
- **Evidence.** `scripts/heat_evaluation.py` -> `reports/heat_evaluation.md` (EV1-EV6); fixtures
  recorded once by `scripts/record_weather_fixtures.py` (KL 92 days, Cameron Highlands 30 days).
- **Data note.** The forecast API's stored past for KL only reached back to 7 Sep 2026 (about 75 days,
  not the documented 92), so the fixtures come from the Historical API.
