// One processed week (an AdjustmentRecord) as an entry on a timeline: week number on the rail, what
// Component 3 did as the headline, then the figures as timing-sheet rows. Shared by Adapt and Week.
// Every number and sentence comes from the server; nothing is added up here.
import React from "react";
import { Text, View } from "react-native";

import { fmtKm, fmtMin, fmtRange } from "@/format";
import type { RecordView } from "@/types";
import { font, makeV2Styles, space, useV2 } from "./theme";
import { Ledger, Note } from "./ui";

function show2(n: number | null | undefined): string {
  return typeof n === "number" && Number.isFinite(n) ? n.toFixed(2) : "-";
}

/** Labels restart after a re-plan, so the plan version and start date are part of the key. */
export function recordKey(rec: RecordView): string {
  return `${rec.plan_version}-${rec.week_label}-${rec.week_start}`;
}

export function RecordEntry({ rec, last = false }: { rec: RecordView; last?: boolean }) {
  const s = useStyles();
  const { type } = useV2();
  const hasNext = rec.next_level_km_before !== null && rec.next_level_km_after !== null;
  return (
    <View style={s.entry}>
      <View style={s.rail}>
        <Text style={s.railWeek}>Week</Text>
        <Text style={s.railNum}>{rec.week_label}</Text>
        {last ? null : <View style={s.railLine} />}
      </View>
      <View style={s.body}>
        <View style={s.headline}>
          <Text style={type.h2}>{rec.action_name}</Text>
          <Text style={type.small}>{`${fmtRange(rec.week_start, rec.week_end)} · plan v${rec.plan_version}`}</Text>
        </View>
        <Text style={type.body}>{rec.message}</Text>
        <View style={s.figures}>
          <Ledger label="Planned" value={fmtMin(rec.planned_minutes)} />
          <Ledger label="You ran" value={fmtMin(rec.actual_minutes)} sub={rec.compliance_text ?? undefined} strong />
          <Ledger label="Load ratio (ACWR)" value={show2(rec.actual_acwr)} sub="this week's load against the weeks before" />
          {hasNext ? (
            <Ledger
              label={`Next week${rec.next_week_label ? ` (${rec.next_week_label})` : ""} level`}
              value={fmtKm(rec.next_level_km_after as number)}
              sub={rec.next_level_change_text ?? undefined}
              strong
            />
          ) : null}
        </View>
        {rec.rule_labels.length > 0 ? (
          <Text style={type.small}>
            <Text style={s.rulesHead}>Rules that fired: </Text>
            {rec.rule_labels.join("; ")}
          </Text>
        ) : null}
        {rec.advisories.map((m, i) => (
          <Note key={`a-${m.code}-${i}`} kind="warning">
            {m.message}
          </Note>
        ))}
        {rec.notes.map((m, i) => (
          <Note key={`n-${m.code}-${i}`}>{m.message}</Note>
        ))}
      </View>
    </View>
  );
}

const useStyles = makeV2Styles(({ c }) => ({
  entry: { flexDirection: "row", gap: space.l },
  rail: { width: 44, alignItems: "center" },
  railWeek: { fontFamily: font.semi, fontSize: 11, lineHeight: 14, color: c.muted },
  railNum: { fontFamily: font.bold, fontSize: 24, lineHeight: 28, color: c.ink, fontVariant: ["tabular-nums"] },
  railLine: { flex: 1, width: 1, backgroundColor: c.ink, marginTop: space.s },
  body: { flex: 1, minWidth: 0, gap: space.m, paddingBottom: space.xl },
  headline: { gap: 2 },
  figures: { gap: space.s },
  rulesHead: { fontFamily: font.semi, color: c.ink2 },
}));
