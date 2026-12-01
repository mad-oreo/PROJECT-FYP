// One processed week (an AdjustmentRecord), shared by Adapt (the whole history) and Week (the record
// of the week just submitted). The server sends every number and sentence shown here; the phone only
// lays them out (no differences, percentages or totals). Layout from the Plan Adjustment mockup.
import React from "react";
import { StyleSheet, Text, View } from "react-native";

import { fmtKm, fmtMin, fmtRange } from "./format";
import { fonts, makeStyles, radius, useTheme } from "./theme";
import type { Msg, RecordView } from "./types";
import { Notice, Stat } from "./ui";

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

/** Stable React key of a record (labels restart after a re-plan, so the plan version and start date are part of it). */
export function recordKey(rec: RecordView): string {
  return `${rec.plan_version}-${rec.week_label}-${rec.week_start}`;
}

export function RecordCard({ rec }: { rec: RecordView }) {
  const styles = useStyles();
  const { type } = useTheme();
  const hasNext = rec.next_level_km_before !== null && rec.next_level_km_after !== null;
  return (
    <View style={styles.card}>
      <View style={styles.banner}>
        <View style={styles.bannerTop}>
          <View style={styles.chip}>
            <Text style={styles.chipText}>{`Week ${rec.week_label} · plan v${rec.plan_version}`}</Text>
          </View>
          <Text style={styles.bannerDates}>{fmtRange(rec.week_start, rec.week_end)}</Text>
        </View>
        <Text style={styles.bannerTitle}>{rec.action_name}</Text>
        <Text style={styles.bannerText}>{rec.message}</Text>
      </View>

      <View style={styles.body}>
        <View style={styles.grid}>
          <Stat style={styles.half} label="Planned" value={fmtMin(rec.planned_minutes)} />
          <Stat style={styles.half} label="You ran" value={fmtMin(rec.actual_minutes)} sub={rec.compliance_text ?? undefined} accent />
          <Stat style={styles.half} label="Load ratio (ACWR)" value={show2(rec.actual_acwr)} sub={"this week's load compared with the weeks before"} />
          {hasNext ? (
            <Stat
              style={styles.half}
              label={`Next week${rec.next_week_label ? ` (${rec.next_week_label})` : ""} level`}
              value={fmtKm(rec.next_level_km_after as number)}
              sub={rec.next_level_change_text ?? undefined}
              accent
            />
          ) : null}
        </View>
        {rec.rule_labels.length > 0 ? (
          <Text style={type.small}>
            <Text style={styles.rulesHead}>Rules that fired: </Text>
            {rec.rule_labels.join("; ")}
          </Text>
        ) : null}
        <Notes items={rec.advisories} kind="warning" />
        <Notes items={rec.notes} kind="info" />
      </View>
    </View>
  );
}

const useStyles = makeStyles(({ palette, outline }) => ({
  card: { backgroundColor: palette.card, borderRadius: radius.card, overflow: "hidden", ...outline },
  banner: { backgroundColor: palette.banner, padding: 20, gap: 8, borderBottomWidth: 1.5, borderBottomColor: palette.outlineColor },
  bannerTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8, flexWrap: "wrap" },
  chip: { backgroundColor: "rgba(255,255,255,0.14)", borderRadius: radius.pill, paddingHorizontal: 11, paddingVertical: 5 },
  chipText: { fontFamily: fonts.heading, fontSize: 11, letterSpacing: 0.6, textTransform: "uppercase", color: palette.white },
  bannerDates: { fontFamily: fonts.bodySemi, fontSize: 12.5, color: "rgba(255,255,255,0.8)" },
  bannerTitle: { fontFamily: fonts.display, fontSize: 20, lineHeight: 25, letterSpacing: -0.3, color: palette.white },
  bannerText: { fontFamily: fonts.body, fontSize: 13.5, lineHeight: 20, color: "rgba(255,255,255,0.88)" },
  body: { padding: 18, gap: 14 },
  grid: { flexDirection: "row", flexWrap: "wrap", rowGap: 14, columnGap: 12 },
  half: { width: "47%" },
  rulesHead: { fontFamily: fonts.bodyBold, color: palette.ink },
}));
