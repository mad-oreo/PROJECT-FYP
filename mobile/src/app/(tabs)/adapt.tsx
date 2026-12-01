// Step 5, Adapt: what Component 3 did, week by week (Streamlit page 5). The server sends every number
// and sentence shown here; the phone only lays them out (no differences, percentages or totals).
import React from "react";
import { Text } from "react-native";

import { getAdjustments } from "@/api";
import { fmtDate } from "@/format";
import { RecordCard, recordKey } from "@/RecordCard";
import { useSession } from "@/session";
import { useTheme } from "@/theme";
import { ErrorNotice, Loading, Notice, Screen, StepFirst } from "@/ui";
import { useLoad } from "@/useLoad";

// --- page ---------------------------------------------------------------------------------------

export default function AdaptTab() {
  const { type } = useTheme();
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
        <StepFirst message={error.message} hint="Open the Setup tab and build your plan first." />
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!data) {
    body = <Loading />;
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
        <Text style={type.small}>{data.minutes_note}</Text>
      </>
    );
  }
  return (
    <Screen eyebrow="Step 5 of 5 · Adapt" title="How your plan adapted" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Screen>
  );
}
