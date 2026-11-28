// One processed week (an AdjustmentRecord), shared by Adapt (the whole history) and Week (the record
// of the week just submitted). The server sends every number and sentence shown here; the phone only
// lays them out (no differences, percentages or totals).
import React from "react";
import { StyleSheet, Text, View } from "react-native";

import { fmtDate, fmtKm, fmtMin } from "./format";
import type { Msg, RecordView } from "./types";
import { Card, Notice, colors } from "./ui";

/** Two decimals for display; a missing or non-finite number shows as a dash. */
function show2(n: number | null | undefined): string {
  return typeof n === "number" && Number.isFinite(n) ? n.toFixed(2) : "-";
}

function Notes({ items, kind }: { items: Msg[]; kind: "warning" | "info" }) {
  return (
    <>
      {items.map((m, i) => (
        <Notice key={`${m.code}-${i}`} kind={kind}>
          {m.message}
        </Notice>
      ))}
    </>
  );
}

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <View style={styles.stat}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={styles.statValue}>{value}</Text>
      {sub ? <Text style={styles.small}>{sub}</Text> : null}
    </View>
  );
}

/** Stable React key of a record (labels restart after a re-plan, so the plan version and start date are part of it). */
export function recordKey(rec: RecordView): string {
  return `${rec.plan_version}-${rec.week_label}-${rec.week_start}`;
}

export function RecordCard({ rec }: { rec: RecordView }) {
  const hasNext = rec.next_level_km_before !== null && rec.next_level_km_after !== null;
  return (
    <Card title={`Week ${rec.week_label} (plan v${rec.plan_version}): ${rec.action_name}`}>
      <Text style={styles.small}>{`${fmtDate(rec.week_start)} - ${fmtDate(rec.week_end)}`}</Text>
      <Notice kind="success">{rec.message}</Notice>
      <View style={styles.stats}>
        <Stat label="Planned" value={fmtMin(rec.planned_minutes)} />
        <Stat
          label="You ran"
          value={fmtMin(rec.actual_minutes)}
          sub={rec.compliance_text ?? undefined}
        />
        <Stat label="Load ratio (ACWR)" value={show2(rec.actual_acwr)} sub={"this week's load compared with the weeks before"} />
        {hasNext ? (
          <Stat
            label={`Next week${rec.next_week_label ? ` (${rec.next_week_label})` : ""} level`}
            value={fmtKm(rec.next_level_km_after as number)}
            sub={rec.next_level_change_text ?? undefined}
          />
        ) : null}
      </View>
      {rec.rule_labels.length > 0 ? (
        <Text style={styles.rules}>
          <Text style={styles.rulesHead}>Rules that fired: </Text>
          {rec.rule_labels.join("; ")}
        </Text>
      ) : null}
      <Notes items={rec.advisories} kind="warning" />
      <Notes items={rec.notes} kind="info" />
    </Card>
  );
}

const styles = StyleSheet.create({
  small: { fontSize: 12, lineHeight: 17, color: colors.muted },
  stats: { gap: 8 },
  stat: { gap: 1 },
  statLabel: { fontSize: 12, color: colors.muted },
  statValue: { fontSize: 17, fontWeight: "700", color: colors.text },
  rules: { fontSize: 13, lineHeight: 19, color: colors.text },
  rulesHead: { fontWeight: "700" },
});
