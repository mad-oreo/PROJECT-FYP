import { Tabs } from "expo-router/js-tabs";
import { Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { font, useV2 } from "@/v2/theme";

// The five steps, in the order a runner does them. The number is real information (the order), so it
// is the tab's mark; the open tab gets the accent bar above it as well as bold ink, not colour alone.
const STEPS = [
  { name: "index", title: "Predict" },
  { name: "setup", title: "Set up" },
  { name: "plan", title: "Plan" },
  { name: "week", title: "Week" },
  { name: "adapt", title: "Adapt" },
] as const;

function StepMark({ n, focused }: { n: number; focused: boolean }) {
  const { c } = useV2();
  return (
    <View style={{ alignItems: "center", gap: 3 }}>
      <View style={{ width: 22, height: 3, borderRadius: 1, backgroundColor: focused ? c.accent : "transparent" }} />
      <Text style={{ fontFamily: focused ? font.bold : font.medium, fontSize: 15, lineHeight: 18, color: focused ? c.ink : c.muted, fontVariant: ["tabular-nums"] }}>{n}</Text>
    </View>
  );
}

export default function V2Tabs() {
  const { c } = useV2();
  const insets = useSafeAreaInsets();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: c.ink,
        tabBarInactiveTintColor: c.muted,
        tabBarLabelStyle: { fontFamily: font.semi, fontSize: 12, lineHeight: 16 },
        // Taller than the default: the step mark (bar + number) and the label both need room.
        tabBarStyle: { backgroundColor: c.paper, borderTopWidth: 1, borderTopColor: c.ink, height: 64 + insets.bottom, paddingTop: 6, paddingBottom: 6 + insets.bottom },
        sceneStyle: { backgroundColor: c.paper },
      }}
    >
      {STEPS.map((s, i) => (
        <Tabs.Screen
          key={s.name}
          name={s.name}
          options={{ title: s.title, tabBarAccessibilityLabel: `Step ${i + 1}: ${s.title}`, tabBarIcon: ({ focused }) => <StepMark n={i + 1} focused={focused} /> }}
        />
      ))}
    </Tabs>
  );
}
