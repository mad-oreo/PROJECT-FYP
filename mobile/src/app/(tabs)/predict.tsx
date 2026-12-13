// Predict tab: the saved race-time prediction (GET /prediction), shown at any time after onboarding.
// Read only; the profile form lives in onboarding Predict, which "Redo prediction" opens.
import { router } from "expo-router";
import React from "react";
import { Text } from "react-native";

import { getPrediction } from "@/api";
import { PredictionView } from "@/prediction";
import { useSession } from "@/session";
import { useTheme } from "@/theme";
import { ErrorNotice, Loading, Notice, PrimaryButton, Screen } from "@/ui";
import { useLoad } from "@/useLoad";

export default function PredictTab() {
  const { type } = useTheme();
  const { slug } = useSession();
  const { data, error, loading, reload } = useLoad(getPrediction);
  const redo = () => router.push("/onboarding/predict");

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (error && !data) {
    body = <ErrorNotice error={error} onRetry={reload} />;
  } else if (!data) {
    body = <Loading />;
  } else if (!data.available) {
    body = (
      <>
        <Notice>No prediction yet.</Notice>
        <PrimaryButton title="Predict my race time" onPress={redo} arrow />
      </>
    );
  } else {
    body = (
      <>
        <PredictionView result={data} />
        <PrimaryButton title="Redo prediction" secondary onPress={redo} />
        <Text style={type.small}>
          The prediction comes from your profile, not from the runs you log, so it changes only when you predict again. Your plan's
          paces, and the time on Today, change only when you rebuild the plan.
        </Text>
      </>
    );
  }
  return (
    <Screen eyebrow="Component 1 · Predict" title="Your predicted race times" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Screen>
  );
}
