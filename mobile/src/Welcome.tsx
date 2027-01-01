import { Image } from "expo-image";
import { useIsFocused } from "expo-router";
import { useMotion } from "@/motion";
import { useState } from "react";
import { Text } from "react-native";

import { CreateProfile, ProfileList } from "@/Profiles";
import { useTheme } from "@/theme";
import { PrimaryButton, Screen, StripeCard } from "@/ui";

export function Welcome() {
  const { reduced } = useMotion();
  const focused = useIsFocused();
  const { type } = useTheme();
  const [mode, setMode] = useState<"welcome" | "create" | "select">("welcome");
  return (
    <Screen key={mode} title={mode === "welcome" ? "Welcome to PACU" : mode === "create" ? "Let’s get started" : "Choose your profile"}>
      {mode === "welcome" ? (
        <>
          <StripeCard>
            <Image source={reduced || !focused ? require("@/assets/images/stride-still.webp") : require("@/assets/images/stride.webp")} accessible={false}
              style={{ width: "100%", aspectRatio: 370 / 197, borderRadius: 12 }} />
            <Text style={type.cardTitle}>Your personal running coach</Text>
            <Text style={type.bodySoft}>Estimate your race time, build a training plan and see what to run each day. Your plan adapts as you log your runs.</Text>
          </StripeCard>
          <PrimaryButton title="Get started" onPress={() => setMode("create")} arrow />
          <PrimaryButton title="I already have a profile" secondary onPress={() => setMode("select")} />
        </>
      ) : (
        <>
          {mode === "create" ? <CreateProfile /> : <ProfileList />}
          <PrimaryButton title="Back" secondary onPress={() => setMode("welcome")} />
        </>
      )}
    </Screen>
  );
}
