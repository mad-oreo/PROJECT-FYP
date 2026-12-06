// Today (filled in the next step). For now it only sends a new runner into the first-open flow.
import { Redirect } from "expo-router";

import { useSession } from "@/session";
import { ErrorNotice, Loading, Notice, Screen } from "@/ui";

export default function TodayTab() {
  const { slug, runner, metaError, reloadMeta } = useSession();
  if (slug && !runner) {
    return <Screen title="Today">{metaError ? <ErrorNotice error={metaError} onRetry={reloadMeta} /> : <Loading />}</Screen>;
  }
  if (runner && !runner.has_prediction) return <Redirect href="/onboarding/predict" />;
  if (runner && !runner.has_plan) return <Redirect href="/onboarding/setup" />;
  return (
    <Screen eyebrow="Today" title="Today">
      <Notice>{slug ? "Today: coming in the next step." : "Pick or create a runner in Settings to start."}</Notice>
    </Screen>
  );
}
