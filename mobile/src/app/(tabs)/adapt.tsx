// Step 5, Adapt: what Component 3 did, week by week (Streamlit page 5). The server sends every number
// and sentence shown here; the phone only lays them out (no differences, percentages or totals).
import React from "react";
import { ActivityIndicator, StyleSheet, Text } from "react-native";

import { getAdjustments } from "@/api";
import { fmtDate } from "@/format";
import { RecordCard, recordKey } from "@/RecordCard";
import { useSession } from "@/session";
import { Card, ErrorNotice, Notice, Screen, colors } from "@/ui";
import { useLoad } from "@/useLoad";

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
    body = (
      <>
        {error ? <ErrorNotice error={error} onRetry={reload} /> : null /* a failed refresh, old data still shown */}
        <Notice>{data.empty_note}</Notice>
      </>
    );
  } else {
    body = (
      <>
        {error ? <ErrorNotice error={error} onRetry={reload} /> : null /* a failed refresh, old data still shown */}
        {data.notes.map((m, i) => (
          <Notice key={`n-${m.code}-${i}`}>{m.message}</Notice>
        ))}
        {data.replaced_versions.map((v) => (
          <Notice key={`v-${v.version}`}>
            {`Plan version ${v.version} (${v.reason}) was replaced on ${fmtDate(v.superseded_on)} ${v.superseded_on.slice(0, 4)}.`}
          </Notice>
        ))}
        {data.records.map((r) => (
          <RecordCard key={recordKey(r)} rec={r} />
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

const styles = StyleSheet.create({
  small: { fontSize: 12, lineHeight: 17, color: colors.muted },
});
