# 03 — Decisions & Scope

A log of the decisions already made, why, and the defences prepared for the viva.
The point of writing these down: **named scope cuts must not silently creep back
in.** If a future idea reopens one of these, treat it as a real decision to revisit,
not a default.

## Decisions made

| # | Decision | Rationale |
|---|---|---|
| D1 | **DDPG-LSTM reinforcement learning — OUT** | No simulator/environment to train an RL agent against, and the data is cross-sectional (one row per runner), which is incompatible with the sequential state-transition setup RL needs. (Wu, 2025 is the DDPG-LSTM reference, kept as related work / future direction only.) |
| D2 | **VDOT — DROPPED** | It was an undisclosed dependency. Removed to keep the methodology self-contained and defensible. |
| D3 | **Component 1 = pipeline demonstration** | Dataset is synthetic and marathon-only; honest framing avoids over-claiming accuracy. |
| D4 | **Controller priority: PC > Differential Evolution (future work)**. *Updated Nov 2026:* the Fuzzy Feedback Controller is no longer a time-permitting enhancement; fuzzy logic is future work only (see D9). | The Proportional Controller is the achievable core deliverable; DE is demoted to future work. |
| D5 | **Calendar placement: fixed + fallback for the FYP** | Adaptive placement is the long-term target but is out of scope for the timeline. A viva script is prepared (below). |
| D6 | **Adjustment polarity: easing (not make-up)** | Naji's own design choice, distinct from Connor et al. For beginner/recreational runners, easing after missed load is safer than piling missed load back on. |
| D7 | **Cross-distance conversion: Riegel power law, exponent 1.06 (decided 21 Nov 2026)** | Equation form t = a·x^b from Riegel (1981), Table 1, p. 286. The exponent 1.06 is the conventional default (the Runner's World calculator value, as reported by Vickers & Vertosick, 2016, Methods), **not** a value Riegel fitted for any general group: his world-class runners are 1.08 (men 1.07732, women 1.08283) and only men aged 40–70 (age-group records) are 1.05–1.06. Stated limitation: on 2,303 recreational runners Riegel was well calibrated up to the half marathon but predicted marathon times at least 10 min too fast for about half of runners (Vickers & Vertosick, 2016, Abstract; Results, Table 4). Dash (2024) is dropped as a conversion method: it is an LSTM trained on each runner's full running log (15 runners), and PACU has no running log at prediction time. Own-design entry: P-2 in `ASSUMPTIONS.md`. |
| D8 | **Recovery score: self-report primary, computed composite alternative** | Self-report is simplest for the user; composite is the fallback when objective markers are available. |
| D9 | **Nov 2026: Component 2 capacity layer changed from Mamdani fuzzy to crisp rules C1–C4.** Component 2 is now a staged crisp rule-based engine (`components/component2/`). Fuzzy logic is not moved to Component 3; it stays only as future work in the thesis. | Examiner's suggestion at the viva; full traceability of every rule (each week and session lists the rule IDs that produced it). Fuzzy smoothing of band edges is future work. |
| D10 | **Stage 4 prototype UI: Streamlit (decided 21 Nov 2026).** One Python app (`app/`) on top of a thin integration package (`pacu/`) that calls the real Component 1/2/3 code. No logic is copied into the UI. Out of scope: watch/Strava import, user accounts, deployment, retraining on user data, notifications. | Pure Python, calls the components directly, about half the work of an API + HTML front end. The HTML mockups are design-tool exports, not reusable code; they stay in Chapter 3 as the target interface design. |
| D11 | **Heat Engine as a separate rule-based layer (21 Nov 2026).** Weather is kept out of the Component 1 ML model (synthetic data has no weather; race-day weather is unknown at prediction time). The focus is training advice, not race day: race-day time adjustment is out of scope (future work). Advice only: it never edits the plan (Component 2 owns the plan, Component 3 the adjustments). Behind `HEAT_ENABLED` in Component 3 (off by default). WBGT by the Liljegren method (pywbgt). Scope addition made while Chapter 3 is active: 13 rules (W1-W13), 11 own-design items (E-1 to E-11), 8 literature sources, read 21 Nov 2026 (two flags, see docs/04). | Malaysian runners train in hot, humid weather. Minutes-based adherence (B-12) already makes Component 3 heat-neutral for compliance; the gap was the advice (paces and timing) and the N1/M5 messages. Brief: `..\Claude outputs\heat-engine-claude-code-prompt.md`. |

## Scope guardrails

- Keep ambition at **undergraduate level**. A clean, well-justified, working
  pipeline beats a half-built ambitious system.
- Anything cut above is **future work**, written up transparently — not hidden.

## Prepared viva defences

**"Why fixed calendar placement instead of adaptive?"**
Adaptive placement is the target design, but within the FYP timeline a fixed
placement with a fallback rule delivers a complete, testable plan generator. The
adaptive version is scoped as future work; the architecture leaves room for it.

**"Why not reinforcement learning, given the DDPG-LSTM literature?"**
RL needs an environment/simulator and sequential per-athlete trajectories. The
available data is cross-sectional, so there's nothing for an agent to interact
with. A staged crisp rule-based engine plus closed-loop control achieves adaptivity
without fabricating a simulator. (See D1.)

**"Your capacity bands are crisp. A runner on 19 km/week gets a different plan from one
on 21 km/week. Isn't that an arbitrary cliff edge?"** (See D9.)
- Capacity changes only the plan's *shape*: runs per week, the V2 step size, the number
  of hard sessions, the peak target and (for a Conservative marathon) the minimum plan
  length.
- Every plan, on both sides of a band edge, passes the same safety checks (ACWR ≤ 1.5
  every week and ≥ 70% easy every week), so neither side is unsafe.
- Evidence: the persona report compares P04 (19 km) with P05 (21 km)
  (`reports/persona_report.md`, section 4). Both pass every check.
- Fuzzy smoothing of the band edges is listed as future work.

**"Your dataset is synthetic — how is the prediction valid?"**
The contribution is the **methodology and pipeline**, demonstrated end-to-end. The
synthetic, marathon-only nature is declared up front; accuracy figures are
illustrative of the method, not a claim about real-world runners. (See D3.)
