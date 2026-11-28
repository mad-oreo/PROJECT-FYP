import { router } from "expo-router";
import { Tabs } from "expo-router/js-tabs";
import { Pressable, Text } from "react-native";

import { colors } from "@/ui";

// The five steps, in order. Settings opens from the header icon.
const STEPS = [
  { name: "index", title: "Predict" },
  { name: "setup", title: "Setup" },
  { name: "plan", title: "Plan" },
  { name: "week", title: "Week" },
  { name: "adapt", title: "Adapt" },
] as const;

function SettingsButton() {
  return (
    <Pressable
      onPress={() => router.push("/settings")}
      accessibilityRole="button"
      accessibilityLabel="Settings"
      hitSlop={10}
      style={{ paddingHorizontal: 16 }}
    >
      <Text style={{ fontSize: 22, color: colors.text }}>{"⚙"}</Text>
    </Pressable>
  );
}

export default function TabsLayout() {
  return (
    <Tabs screenOptions={{ headerRight: () => <SettingsButton />, tabBarActiveTintColor: colors.primary }}>
      {STEPS.map((s, i) => (
        <Tabs.Screen
          key={s.name}
          name={s.name}
          options={{
            title: s.title,
            tabBarIcon: ({ color }) => <Text style={{ color, fontSize: 16, fontWeight: "700" }}>{i + 1}</Text>,
          }}
        />
      ))}
    </Tabs>
  );
}
