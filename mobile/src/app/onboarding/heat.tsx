// Onboarding step 3, Heat: optional. A home city and usual start time turn on weather advice.
// Save or "Skip for now" both end on Today.
import { router } from "expo-router";

import { HeatForm } from "@/HeatForm";
import { useSession } from "@/session";
import { Card, Notice, PrimaryButton, Screen } from "@/ui";

export default function HeatScreen() {
  const { slug, runner } = useSession();
  return (
    <Screen eyebrow="Step 3 of 3 · Heat" title="Heat advice (optional)">
      {slug ? (
        <Card title="Where do you run?">
          <Notice>Shows the heat for each run, slower paces when it is hot and a cooler time to start. It never changes your plan.</Notice>
          <HeatForm slug={slug} initialCity={runner?.home_city} initialTime={runner?.usual_run_time} onSaved={() => router.replace("/")} saveTitle="Save and finish" />
        </Card>
      ) : (
        <Notice>Pick or create a runner in Settings to start.</Notice>
      )}
      <PrimaryButton title="Skip for now" secondary onPress={() => router.replace("/")} />
    </Screen>
  );
}
