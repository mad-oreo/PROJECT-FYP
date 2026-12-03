# 07 — System concerns (examiner questions)

Questions Naji raised on 29 Nov 2026 about Component 1 (race time prediction) and the
plans, with answers and what to do about each. Every number below comes from a file in
this repo or a passage in the corpus; the location is given. Papers marked
**[VERIFY]** in `docs/04-citations-and-sources.md` must be checked there before they go
into the thesis.

## Summary

| # | Question | Short answer | Action |
|---|---|---|---|
| Q1 | Do I need another dataset? | Not to finish. One small real dataset for an external check would help, but it is optional. | Keep D3 framing. Add the "training inputs carry no weight" limitation. External check only if a matching dataset turns up quickly. |
| Q2 | Do non-marathon predictions need Riegel first? Effect on accuracy? | Yes, always. The 5K/10K/HM accuracy is **not measured** and cannot be with this data. | Say so in Chapter 3/4. Add the exponent sensitivity table. |
| Q3 | Is Riegel the only way? | No. But the alternatives need data PACU does not have, or were dropped (VDOT, D2; Dash LSTM, D7). | Keep Riegel (D7). Defend it with the sensitivity table, not with "it is standard". |
| Q4 | How does the prediction compare with the literature? | The numbers sit in the same range as published models, but they are **not comparable** (synthetic data). | Compare on MAPE, in a table, with a "not comparable" caveat. Never claim PACU beats published models. |
| Q5 | Do I need a running coach's opinion? | Not required, but it is the cheapest strong evidence for Components 2 and 3. If no coach: literature traceability + safety checks + a published precedent. | Try for a 30-minute structured review of 3–4 persona plans. Prepared viva answer below. |

---

## Q1. Do I need another dataset to support `train.csv`?

**Answer: no, not to complete the FYP. Adding data is optional and has a cost.**

What the current data can and cannot do:
- `train.csv` is synthetic and marathon-only (`docs/06-data-dictionary.md`). The model has
  reached the dataset's noise floor: seven model families score between 11.10 and 11.46
  min CV MAE, and adding all 21 other non-leaking columns lowers CV MAE by only 0.15 min
  (`results/tuning_v2_report.md`, `results/feature_headroom.md`). More columns from the
  same dataset will not help.
- **New risk to know about before the viva:** in this dataset the training inputs barely
  matter. Permutation importance (`results/permutation_importance.csv`): personal best
  13.5 min, running experience 7.0 min, weekly km 0.21 min, runs per week 0.0, long run
  0.0. Real-world work says the opposite: Tanda (2022, Abstract) predicts marathon time
  from mean weekly distance and mean training pace alone, with RMSE 5.4 min for
  2:47–3:36 finishers. So the synthetic generator does not seem to encode training
  physiology. An examiner who reads the importance chart may ask why weekly km does not
  matter. Answer: it is a property of the synthetic data, and it is exactly why
  Component 1 is framed as a pipeline demonstration (D3).
- The PB baseline is also unrealistic here: predicting "you will run your marathon PB"
  scores MAE 29.6 min and R² −0.02, worse than the mean predictor
  (`results/table2_test_by_group.csv`; notebook 02 explains most synthetic runners
  finished slower than their PB). On real runners a PB is a strong predictor, so this is
  another synthetic-data artefact.

Options:

| Option | What it is | Cost | Verdict |
|---|---|---|---|
| A. No new data | Keep D3: pipeline demonstration, accuracy not a real-world claim. | None | **Recommended baseline.** Already defensible. |
| B. External check only | Score the frozen model once on a small real dataset. No retraining. Reports how far a synthetic-trained model transfers. | 1–3 days if a dataset with similar columns exists. Missing inputs must be filled with the model's missing-value handling, which weakens the test. Result is likely poor, but an honest poor result is still a finding. | Do it only if a public dataset with at least PB, age, sex and weekly km turns up quickly, with a clear licence. |
| C. Retrain on real data | Replace or combine with real data. | Weeks. Different columns, cleaning, re-tuning, and every downstream report changes. | **No.** Scope creep before 9 Dec. Future work. |

No specific real dataset is named here because none has been checked yet. If one is
found, record its source, licence and columns in `docs/04` before using it.

## Q2. Do non-marathon predictions have to go through Riegel? How does it affect accuracy?

**Answer: yes. The model only knows marathon times, so every 5K, 10K and half-marathon
time is the marathon prediction converted with Riegel 1.06 (`src/riegel.py`, D7, P-2).**
Riegel is also used in the other direction: a 5K/10K/HM personal best is converted to a
marathon equivalent before it goes into the model (P-3, `pacu/handoff.py`).

Effect on accuracy — two errors stack:

1. **The model's own error carries over in proportion.** Riegel multiplies by a fixed
   factor, so the percentage error stays the same. Test MAPE is 3.92% overall, 3.63%
   with a PB, 5.82% for first-timers (`results/tuning_v2_report.md`). On a 30-minute 5K,
   3.9% is about ±1.2 min.
2. **The exponent adds its own error, and it grows as the distance shrinks.** The
   exponent 1.06 is a calculator convention, not a value Riegel fitted for recreational
   runners (P-2). How much slower a time is at 1.06 than at 1.08, from the same marathon
   time (own calculation, ratio = (d/42.195)^−0.02):

   | Distance | 1.06 vs 1.08 | Example from a 4:51:25 marathon (P-2) |
   |---|---|---|
   | 5K | +4.4% slower | 30:23 vs 29:06 |
   | 10K | +2.9% slower | |
   | Half marathon | +1.4% slower | |

   So at 5K the exponent choice (about 4%) is as large as the model's whole error
   (about 4%).

3. **The 5K/10K/HM accuracy is not measured.** There is no ground truth at those
   distances in the data. The thesis must say this plainly: the reported MAE is for the
   marathon only.

Direction of the bias: Vickers & Vertosick (2016, Abstract; Results, Table 4) found
Riegel well calibrated up to the half marathon but too fast for the marathon when
predicting from shorter races. In PACU's marathon → shorter direction, 1.06 gives
shorter-race times that are **slower** than 1.07–1.08 would, so the Z4/Z5 paces built
from them are conservative (P-2). For a beginner plan that is the safer error. In the
PB direction (P-3, 5K PB → marathon), the bias goes the other way: optimistic.

**Sensitivity table (built 29 Nov 2026):** `results/riegel_sensitivity.md` (and `.csv`),
from `scripts/riegel_sensitivity.py`. For the four demo runners, 1.06 makes the 5K paces
7–8 s/km slower than 1.07 and 14–16 s/km slower than 1.08; at HM only 3–6 s/km. In the
PB direction (P-3), a 30:00 5K gives a marathon equivalent 12.5 min faster at 1.06 than
at 1.08. It shows how much the exponent moves the numbers, not which exponent is right.

**Action:** put that table in Chapter 4, and one sentence in Chapter 3 saying the
non-marathon accuracy is unmeasured.

## Q3. Is Riegel the only way? What else is there?

**Answer: no, but each alternative needs data PACU does not have, or was dropped on
purpose.**

| Method | What it needs | Fits PACU? | Source / status |
|---|---|---|---|
| Riegel power law, 1.06 (current) | One time at one distance | Yes | Riegel (1981), Table 1, p. 286; exponent convention via Vickers & Vertosick (2016), Methods. D7, P-2 |
| Riegel with 1.07 or 1.08 | Same | Yes, one-line change | Vickers & Vertosick (2016) used 1.07 and tested 1.06/1.08 (Methods; Results). Use as a **sensitivity analysis**, not a silent switch |
| Personal exponent from two race times | Two PBs at different distances | Partly (most beginners have one PB or none) | Own design if used. Future work |
| ML conversion, e.g. 10K time + BMI, age, sex → marathon | Paired race data at both distances | No (marathon-only data) | Lerebourg et al. (2023), Abstract: KNN and ANN on 820 French athletes. **[VERIFY]** in docs/04 (year flag: 2023, not 2022) |
| Training-based formula (weekly km + training pace) | Training log | No: marathon only, valid 2:47–3:36, outside the recreational 4–5 h range | Tanda (2022), Abstract |
| Per-runner sequence model (LSTM) | Full running log | No | Dash (2024). Dropped as a method in D7 |
| Daniels VDOT tables | One race time | Technically yes | **Dropped (D2).** Must not come back silently |
| Separate model per distance | Labels at each distance | No | — |

**Why Riegel is still the right choice for this FYP:** it needs only one time, it is the
published default, the data has no other distance, and its bias direction is known and
documented. The weak spot is the exponent, and the sensitivity table answers that
directly.

## Q4. How does the prediction compare with the literature?

PACU Component 1 (synthetic test set, scored once; `results/tuning_v2_report.md`):
MAE 11.10 min, MAPE 3.92%, R² 0.823 overall; with a PB 10.30 min (3.63%); first-timers
16.38 min (5.82%).

Published marathon predictions (compare on MAPE, since finish-time ranges differ):

| Study | Data | Inputs | Error | Location |
|---|---|---|---|---|
| Smyth et al. (2022), GB with combined fitness model | Real Strava training data, recreational | Weeks of training data | 14.34 min (< 6%) | §4.3.2 Results |
| Keogh et al. (2019), 19 formulas | — | Many need lab tests | 14.35 min average | **Secondary**, as cited in Smyth et al. (2022), §4.3.2 |
| Riegel formula | — | One race | about 10% (> 23 min) | **Secondary**: Berndsen et al. (2017), as cited in Smyth et al. (2022), §4.3.2 |
| Smyth et al. (2022), PB-based "Mean" method | Real data | Past PBs only | about 5% | §7 Results |
| Lerebourg et al. (2023), KNN / ANN | 820 French athletes | 10K time, BMI, age, sex | KNN 4 min 48 s (2.4%); ANN 11 min 16 s (5.6%) | Abstract; Results, Table 1. **[VERIFY]** |
| Tanda (2022) | Author's data + Strava | Weekly km, training pace | RMSE 5.4 min (2:47–3:36); 9.5 min below 2:47 | Abstract |
| Zhou (2025), DeepRace GRU | — | Sequence data | MAPE 5.2%, RMSE 0.11 h; linear regression 10% | Abstract. **[VERIFY]** [FLAG] in docs/04 |

**How to read this:**
- PACU's 3.9% sits inside the published range (2.4%–10%). It looks good, but it is
  **not a fair comparison**: the data is synthetic, the population is different, and
  the test set comes from the same generator as the training set. Write "within the
  range reported in the literature", never "better than".
- The fair comparisons are the internal ones on the same test set: chosen model 11.10
  min vs linear regression 12.40 vs mean predictor 27.37 vs PB baseline 29.6 (has-PB
  group) (`results/tuning_v2_report.md`, `results/table2_test_by_group.csv`). These show
  the pipeline works as a method.
- The literature also shows what real data looks like: PB-based prediction is strong on
  real runners (about 5%, Smyth et al., 2022, §7), while here the PB baseline is worse
  than the mean. That gap is evidence for the synthetic-data caveat, not against the
  pipeline.

## Q5. Do I need a running coach's opinion? What if I can't get one?

**Answer: it is not required, and Component 1 does not need it (its ground truth is the
data). For Components 2 and 3 it is the cheapest strong evidence, and examiners often
ask "who checked these plans?". So try, but have a full answer ready if it does not
happen.**

**If a coach is available (recommended, about 30 minutes of their time):**
- Who: a certified coach from a running club or the UiTM sports centre. An experienced
  runner or pacer is weaker evidence; call it "experienced runner review", not "coach
  review".
- What to show: 3–4 persona plans from `reports/plans/` (a beginner 5K, a marathon, a
  capacity-band pair such as P04 vs P05) and one Component 3 trace where the runner
  misses sessions (`reports/c3_traces/`).
- What to ask: a short form, 1–5 scale plus comments: Is it safe? Is the progression
  realistic? Is the easing after missed sessions sensible? What would you change?
- How to report it: "qualitative expert review, n = 1–3", not "validation". Any change
  they suggest is either adopted (new own-design item) or listed as a limitation.
- Ethics: reviewing documents with no personal data is low risk, but ask the supervisor
  whether UiTM needs a form for it.

**If no coach is available — the answer for the viva:**
1. **The rules come from a coaching source.** Phases, volume steps, long-run caps and
   session limits come from Daniels (2022), and every week and session carries a
   `rule_trace` back to the rule that produced it (`docs/04`, Component 2 source map).
2. **Every plan is checked against published thresholds:** ACWR ≤ 1.5 every week (Zhou &
   Zhou, 2025, §4.1.3), ≥ 70% easy every week (Campos et al., 2022, p. 305), about 80%
   easy plan-wide (Knopp et al., 2024, p. 1). All personas pass
   (`reports/persona_report.md`).
3. **Published work in this area also stopped short of a live trial.** Feely et al.
   (2020, RecSys '20, §3.1) write that evaluating plan recommendations ideally requires
   a live-user trial, which was beyond their paper's scope, so they ran a
   proof-of-concept evaluation instead. (Not yet in the docs/04 inventory: add it there
   before citing.)
4. **Own design is named as own design** (A-, B-, P-, E- items in `ASSUMPTIONS.md`), so
   the examiner can see exactly which parts rest on Naji's judgement.
5. **Limitation and future work:** expert review and a user trial with real logs.

Prepared one-line answer: *"I could not get a coach review in the timeline, so the plans
are traced rule by rule to Daniels (2022), every plan passes the published safety
thresholds, and an expert review plus a real-user trial are the first items in future
work."*

---

## Follow-ups from this note

1. ~~Exponent sensitivity table (1.06 / 1.07 / 1.08)~~ built: `results/riegel_sensitivity.md`.
   Still to do: move it into Chapter 4.
2. One sentence in Chapter 3: non-marathon accuracy is unmeasured.
3. Literature comparison table (Q4) for Chapter 4, with the "not comparable" caveat.
4. Limitation: training inputs carry almost no weight in the synthetic data.
5. Add Feely et al. (2020) to the docs/04 inventory; verify Lerebourg et al. (2023) and
   Zhou (2025) before citing.
6. Ask the supervisor about a coach review and whether it needs an ethics form.
