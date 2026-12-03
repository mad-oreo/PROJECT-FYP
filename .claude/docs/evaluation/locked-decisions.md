# PACU locked decisions

Decisions made in planning discussions (Oct–Nov 2026). The audit agents treat each **D-n** as a requirement. **OPEN** items are reported, not failed. Update this file when a decision changes, and say what it replaced.

## Framing
- **D0 Contribution.** The novel contribution is the cold-start integrated three-component pipeline, not any single algorithm. Differentiators: full transparency and traceability (rule trace on every output), cold-start access without race history, safety-bounded pipeline. Target users: recreational and beginner runners.
- **D0b Name.** PACU = "Personalized Adaptive Coach for U" (formerly PaceForge). Tagline "Pacu Je".
- **D0c No overclaims.** No "guarantee". No real-world accuracy claims (the dataset is synthetic, so results are a pipeline demonstration). No "no studies combine X and Y" if the bibliography shows otherwise.

## Component 1 — race-time prediction
- **D1 Inputs.** Cold-start required inputs: easy pace and resting heart rate (**not VO2max**). Optional: personal best, injury severity.
- **D2 Models.** Core: linear regression, random forest, gradient boosting, neural network. Supplementary notebook: KNN (k-nearest neighbours) and XGBoost.
- **D3 Data.** Synthetic Kaggle marathon dataset (~80,000 rows, 41 columns). `target_finish_time_minutes` excluded (leakage). The provided `test.csv` (20,000 rows) is the independent hold-out set — replaces the proposal's 50/50, 70/30, 80/20 splits.
- **D4 Riegel.** Riegel's power law is the traditional baseline and the cross-distance conversion tool. Chapter 1 criticises only its specific limits (fixed exponent, needs prior race data).

## Component 2 — rule-based plan engine
- **D5 Method.** Staged crisp IF-THEN rule engine. **Not fuzzy logic** (switched on the examiner's suggestion; Mamdani fuzzy dropped).
- **D6 Inputs.** Weekly mileage + recovery score.
- **D7 Intensity.** Five-zone model (Knopp et al., 2024, adapted from Seiler/Jamnick); easy/hard split (Campos et al., 2022) — weekly floor ≥ 70% easy, plan average ≈ 80% reported.
- **D8 Safety.** Single ACWR (acute:chronic workload ratio) hard cap ≤ 1.5 (Zhou & Zhou, 2025). Four-band version (<0.8 / 0.8–1.3 / 1.3–1.5 / >1.5) was considered and **rejected**.
- **D9 Progression.** Daniels-style hold-then-step weekly volume (hold a level, then step up). Knopp-style weekly % increases **rejected** (Knopp's 5–9% is reported as a benchmark only).
- **D10 Tracks.** 5K/10K = own design (base → threshold → race-specific → taper). Half marathon and marathon follow Daniels' novice marathon plan structure.
- **D11 Plan length.** Race-date-driven, Daniels (2022) Fig. 10.2 phase allocation, capped at 24 weeks; distance changes phase content, not length. Never cite Daniels for per-distance week counts he doesn't state. Chapter 3 wording "duration determined by distance" may need updating.
- **D12 Recovery score.** Three questions (sleep, muscle recovery, freshness), 1–5 each, asked at sign-up and then weekly; weekly results feed Component 3.
- **D13 Long-run day.** Chosen by the user at plan start, pre-filled with the race weekday; the week is built around it.
- **D14a Own design (Component 2).** Rule base, conflict-resolution ordering, rep structures, capacity bands, intra-phase content, beginner entry thresholds, volume scaling, load-safety bounds, all A-n assumptions.

## Component 3 — feedback controller
- **D15 Architecture.** Closed-loop weekly controller, structure from Connor et al. (2022). ACWR bounds every adjustment (all changes go back through the Component 2 governor).
- **D16 Easing polarity (own design).** Skipping makes next week easier; missed load is never added back.
- **D17 "Tougher".** For consistent runners, bring the next volume step forward a week.
- **D18 Logging.** Minimum log = done/skipped + minutes + RPE (rating of perceived exertion, Borg CR10). Adherence measured in minutes; session-RPE load used for ACWR history only.
- **D19 Overdoers.** Overperformance earns progression eligibility, never extra load (resolved in the Component 3 brief).
- **D14b Own design (Component 3).** Easing polarity, all gains and thresholds, R2 re-plan action, all B-n assumptions.

## Heat Engine (semester 2, approved by Madam SV)
- **D20** Weather fetched automatically, not typed by the user. Focus is the training period, not race-day prediction (Malaysian races flag off ~3–4am). Weather is **not** an ML input. Heat is a separate rule-based advice layer that never edits the plan. Race-day time adjustment is future work.

## Evaluation framing
- **D21** Component 1: RMSE, MAE, MAPE, R² vs Riegel baseline. Component 2: structural conformance to evidence-based benchmarks (persona report), not outcome effectiveness. Component 3: scenario-based simulation adapted from Connor et al. (2022); success = planned ACWR never > 1.5 and direction check 100%. Heat: scenario-based verification.

## UI
- **D22** Gresini 2024 MotoGP livery-inspired colour scheme (colours only), retro style, Inter font (not a retro display font). Open-Meteo attribution footer. Store only city + rounded coordinates.

## Citation scope
- Locked set: Knopp et al. (2024), Campos et al. (2022), Zhou & Zhou (2025), Connor et al. (2022), Dziomdziora & Taibi (2022), Muniz-Pumares et al. (year unverified — don't state one), Dash (2024, cold-start illustration only), Daniels (2022, limited scope), Smyth et al. (2022), Feely et al. (2023), plus supporting: Tanda (2022), Lerebourg et al. (2023), Braschler et al. (2025).
- Heat sources: as listed in the Heat brief §11, with secondary-citation flags.

## Future work (must not be claimed as done)
- Real-data validation; fuzzy feedback controller for Component 3; race-day heat adjustment; "skipped for heat" reason; phone GPS.
- ACWR cold-start bootstrapping was listed as future work in the thesis; Component 2 now has G6 baseline weeks — **framing must be made consistent**.

## OPEN
- **O1** Reward section (users earn something for completing races) — under consideration.
- **O2** Chapter 3 plan-length wording update (see D11).
