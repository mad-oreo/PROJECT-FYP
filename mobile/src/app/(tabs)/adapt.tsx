// Step 5, Adapt: what Component 3 did, week by week (Streamlit page 5). The server sends every number
// and sentence shown here; the phone only lays them out (no differences, percentages or totals).
import React from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import { getAdjustments } from "@/api";
import { fmtDate, fmtKm, fmtMin } from "@/format";
import { useSession } from "@/session";
import type { Msg, RecordView } from "@/types";
import { Card, ErrorNotice, Notice, Screen, colors } from "@/ui";
import { useLoad } from "@/useLoad";

/** Two decimals for display; a missing or non-finite number shows as a dash. */
function show2(n: number | null | undefined): string {
  return typeof n === "number" && Number.isFinite(n) ? n.toFixed(2) : "-";
}

// --- page ---------------------------------------------------------------------------------------

export default function AdaptTab() {
  const { slug, meta, metaError, reloadMeta } = useSession();
  const { data, error, loading, reload } = useLoad(getAdjustments);

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (metaError && !meta) {
    body = <ErrorNotice error={metaError} onRetry={reloadMeta} />;
  } else if (error && !data) {
    // 409 "Do 2 · Plan setup first." is a prompt for the earlier step, not a failure.
    body =
      error.status === 409 ? (
        <Card>
          <Notice kind="warning">{error.message}</Notice>
          <Text style={styles.small}>Open the Setup tab and build your plan first.</Text>
        </Card>
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!data) {
    body = <ActivityIndicator style={{ marginTop: 24 }} />;
  } else if (data.empty_note) {
    body = <Notice>{data.empty_note}</Notice>;
  } else {
    body = (
      <>
        {data.notes.map((m, i) => (
          <Notice key={`n-${m.code}-${i}`}>{m.message}</Notice>
        ))}
        {data.replaced_versions.map((v) => (
          <Notice key={`v-${v.version}`}>
            {`Plan version ${v.version} (${v.reason}) was replaced on ${fmtDate(v.superseded_on)} ${v.superseded_on.slice(0, 4)}.`}
          </Notice>
        ))}
        {data.records.map((r) => (
          <RecordCard key={`${r.plan_version}-${r.week_label}-${r.week_start}`} rec={r} />
        ))}
        <Text style={styles.small}>{data.minutes_note}</Text>
      </>
    );
  }
  return (
    <Screen onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Screen>
  );
}

// --- one processed week -------------------------------------------------------------------------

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

function RecordCard({ rec }: { rec: RecordView }) {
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
          sub={rec.compliance !== null ? `Compliance ${show2(rec.compliance)} of planned minutes` : undefined}
        />
        <Stat label="Load ratio (ACWR)" value={show2(rec.actual_acwr)} sub={"this week's load compared with the weeks before"} />
        {hasNext ? (
          <Stat
            label={`Next week${rec.next_week_label ? ` (${rec.next_week_label})` : ""} level`}
            value={`${fmtKm(rec.next_level_km_before as number)} → ${fmtKm(rec.next_level_km_after as number)}`}
            sub="before and after the change"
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
