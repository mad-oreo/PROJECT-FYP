# Predict tab (classic layout) — short design

Date: 7 Dec 2026. Branch `mobile-daily-use` (D13). Approved by Naji in chat.

## Intent
After the D13 redesign the full prediction view (race bib with the marathon time, 5K / 10K / Half tiles)
only shows once, in onboarding. Naji wants a tab that shows the predicted times again, as the old Predict tab
on `mobile-app` did.

## Goals / non-goals
- Goal: a fifth tab, **Predict**, in the classic layout, showing the saved prediction at any time.
- Non-goal: a second copy of the profile form; the tab links to the existing onboarding form instead.
- Non-goal: any API, `pacu/` or engine change. The v2 timing-sheet layout already has a Predict tab and is untouched.
- Anti-goal: suggesting the time updates from logged runs. Component 1 reads only the profile, so the time changes
  only when the runner predicts again.

## Approaches
1. **Read-only tab + shared view component (picked).** No duplicated form, one source for the bib and tiles.
2. Full form in the tab, as on `mobile-app`. Rejected: duplicates `onboarding/predict.tsx`.
3. Bigger Race card on Today. Rejected: Naji asked for a tab.

## Design
- Tabs: Today / Plan / Log / Adapt / Predict (glyph ⏱), daily tabs first.
- `mobile/src/app/(tabs)/predict.tsx`: loads `GET /prediction` (`getPrediction`), shows the bib, tiles, error note,
  conversion note and out-of-range warnings, and a "Redo prediction" button to `/onboarding/predict`.
  No runner picked, server down, or no prediction yet each show the usual notices.
- The bib (`Hero`), tiles and notes move from `onboarding/predict.tsx` into one shared component
  (`mobile/src/prediction.tsx`) used by both screens.

## Left to the builder
Exact wording of the screen intro, and the empty-state message.
