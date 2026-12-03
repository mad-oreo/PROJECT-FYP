// Step 5, Adapt (timing-sheet layout). Same data as the classic Adapt tab (src/app/(tabs)/adapt.tsx).
// The history is a timeline: one entry per processed week, the week number on the rail.
import React from "react";
import { Text } from "react-native";

import { getAdjustments } from "@/api";
import { fmtDate } from "@/format";
import { useSession } from "@/session";
import { useLoad } from "@/useLoad";
import { RecordEntry, recordKey } from "@/v2/RecordEntry";
import { space, useV2 } from "@/v2/theme";
import { Button, Loading, LoadError, Note, NoRunner, Page, Section, StepFirst, V2 } from "@/v2/ui";
import { router } from "expo-router";

export default function AdaptTab() {
  const { type } = useV2();
  const { slug, meta, metaError, reloadMeta } = useSession();
  const { data, error, loading, reload } = useLoad(getAdjustments);

  let body: React.ReactNode;
  if (!slug) body = <NoRunner />;
  else if (metaError && !meta) body = <LoadError error={metaError} onRetry={reloadMeta} />;
  else if (error && !data)
    body = error.status === 409 ? <StepFirst message={error.message} step="Set up" href={V2.setup} /> : <LoadError error={error} onRetry={reload} />;
  else if (!data) body = <Loading what="the adjustment history" />;
  else if (data.empty_note)
    body = (
      <>
        {error ? <LoadError error={error} onRetry={reload} /> : null}
        <Section gap={space.m}>
          <Note>{data.empty_note}</Note>
          <Button title="Log a week" secondary onPress={() => router.navigate(V2.week)} />
        </Section>
      </>
    );
  else
    body = (
      <>
        {error ? <LoadError error={error} onRetry={reload} /> : null}
        {data.notes.length + data.replaced_versions.length > 0 ? (
          <Section gap={space.m}>
            {data.notes.map((m, i) => (
              <Note key={`n-${m.code}-${i}`}>{m.message}</Note>
            ))}
            {data.replaced_versions.map((v) => (
              <Note key={`v-${v.version}`}>{`Plan version ${v.version} (${v.reason}) was replaced on ${fmtDate(v.superseded_on)} ${v.superseded_on.slice(0, 4)}.`}</Note>
            ))}
          </Section>
        ) : null}
        <Section gap={0}>
          {data.records.map((r, i) => (
            <RecordEntry key={recordKey(r)} rec={r} last={i === data.records.length - 1} />
          ))}
        </Section>
        <Text style={type.small}>{data.minutes_note}</Text>
      </>
    );

  return (
    <Page title="How your plan adapted" step="5 of 5" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Page>
  );
}
