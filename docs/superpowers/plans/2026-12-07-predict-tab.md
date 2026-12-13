# Predict Tab Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a fifth classic-layout tab, Predict, that shows the saved race-time prediction.

**Architecture:** Move the bib, tiles and notes out of `onboarding/predict.tsx` into a shared `src/prediction.tsx`;
a new read-only tab renders it from `GET /prediction` and links to the onboarding form to predict again.

**Tech Stack:** Expo Router (`expo-router/js-tabs`), React Native, TypeScript. No JS test runner in `mobile/`:
checks are `npx tsc --noEmit` and the `pacu-web` preview (port 8082) with the API on port 8000.

**Spec:** `docs/superpowers/specs/2026-12-07-predict-tab-design.md`

## Global Constraints
- Classic layout only; `mobile/src/app/v2/` untouched. No change in `api/`, `pacu/` or `components/`.
- Tab order: Today / Plan / Log / Adapt / Predict, glyph `⏱`.
- The UI holds no logic: show what `GET /prediction` returns.

## Review Focus
- Runner with no prediction yet (`available: false`): tab shows a notice and a "Predict my race time" button, not a blank screen.
- No runner picked in Settings: the usual "Pick or create a runner in Settings to start." notice.
- Server down: `ErrorNotice` with Retry.
- After "Redo prediction" and back, the tab shows the new time (relies on `useLoad` refetching after `bump()`).
- Onboarding Predict screen looks exactly as before the extraction.

---

### Task 1: Shared prediction view

**Files:**
- Create: `mobile/src/prediction.tsx`
- Modify: `mobile/src/app/onboarding/predict.tsx` (results block ~lines 186-210, `Hero`, styles)

**Interfaces:**
- Produces: `export function PredictionView({ result }: { result: Prediction }): JSX.Element | null`.
  Renders nothing unless `result.available` and a marathon (`distance === "M"`) time exist; otherwise the `Hero`,
  `Section "Your full range"`, the three tiles, `error_note`, `conversion_note` and `out_of_range` warnings,
  exactly as onboarding does today. `Hero`, `BIB_RED` and the styles move with it.

- [ ] **Step 1:** Create `src/prediction.tsx` with `PredictionView` (code moved, not rewritten).
- [ ] **Step 2:** In onboarding, replace the moved block with `<PredictionView result={result} />`, keeping the
  "Continue to plan setup" button and the "Your details" section after it (still inside `result.available`). Drop
  imports that become unused.
- [ ] **Step 3:** Run `npx tsc --noEmit` in `mobile/`. Expected: no errors.

### Task 2: Predict tab

**Files:**
- Create: `mobile/src/app/(tabs)/predict.tsx`
- Modify: `mobile/src/app/(tabs)/_layout.tsx` (`TABS`)

**Interfaces:**
- Consumes: `PredictionView` (Task 1), `getPrediction` (`@/api`), `useLoad`, `useSession().slug`.

- [ ] **Step 1:** Add `{ name: "predict", title: "Predict", glyph: "⏱" }` last in `TABS`; update the comment to "five tabs".
- [ ] **Step 2:** Write the tab: `Screen` with eyebrow "Component 1 · Predict" and title "Your predicted race times"; the
  same `!slug` / error / loading branches as onboarding; then `PredictionView`. If `available`, a secondary
  `PrimaryButton` "Redo prediction"; if not, a `Notice` "No prediction yet." and a primary "Predict my race time". Both
  `router.push("/onboarding/predict")`. End with a small line saying the time only changes when you predict again.
- [ ] **Step 3:** Run `npx tsc --noEmit`. Expected: no errors.
- [ ] **Step 4:** Start the API and `pacu-web`, open the Predict tab for a runner with a prediction and check the
  Review Focus cases you can reach; screenshot the tab and onboarding Predict.
- [ ] **Step 5:** Commit spec, plan and code: `Mobile: Predict tab shows the saved prediction`.
