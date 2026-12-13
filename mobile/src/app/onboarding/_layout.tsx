import { Stack } from "expo-router";

// The first-open flow: Predict, Setup, Heat. Each screen draws its own header.
export default function OnboardingLayout() {
  return <Stack screenOptions={{ headerShown: false }} />;
}
