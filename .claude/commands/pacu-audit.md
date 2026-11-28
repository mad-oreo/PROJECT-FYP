---
description: Run the PACU evaluation agents and write one combined audit report
argument-hint: "[all | c1 | c2 | c3 | heat | citations | report]"
---

Run a PACU audit. Scope: `$ARGUMENTS` (empty = `all`).

1. Pick agents for the scope:
   - `all` → pacu-spec-auditor, pacu-ml-auditor, pacu-citation-auditor, pacu-report-auditor
   - `c1` → pacu-ml-auditor
   - `c2` / `c3` / `heat` → pacu-spec-auditor (pass the scope to it)
   - `citations` → pacu-citation-auditor
   - `report` → pacu-report-auditor
2. Launch the chosen agents **in parallel** in one message. Give each the scope and today's date.
3. When all return, write `reports/audit/audit-<YYYY-MM-DD>.md` (create the folder if needed):
   - **Top summary** in plain simple English: counts by severity, then the BLOCKERs and MAJORs as a short numbered list (one line each, with finding ID).
   - **Viva risks**: findings an examiner is most likely to ask about, with a one-line suggested answer or fix.
   - Each agent's full section, unchanged.
   - If an older `reports/audit/audit-*.md` exists, add a **Changes since last audit** section: new findings, resolved findings (same rule/location no longer flagged), still open.
4. Do **not** fix anything. After writing the file, show me the top summary and ask which findings I want fixed first.
