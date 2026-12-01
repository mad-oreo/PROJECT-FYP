import { Tabs } from "expo-router/js-tabs";
import { Text, View } from "react-native";

import { fonts, useTheme } from "@/theme";

// The five steps, in order. Each screen draws its own header (logo, title, settings button).
const STEPS = [
  { name: "index", title: "Predict" },
  { name: "setup", title: "Setup" },
  { name: "plan", title: "Plan" },
  { name: "week", title: "Week" },
  { name: "adapt", title: "Adapt" },
] as const;

/** The step number in a rounded square: filled teal when the tab is open. */
function StepIcon({ n, focused }: { n: number; focused: boolean }) {
  const { palette } = useTheme();
  return (
    <View
      style={{
        width: 24,
        height: 24,
        borderRadius: 7,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: focused ? palette.strong : palette.track,
      }}
    >
      <Text style={{ fontFamily: fonts.display, fontSize: 13, color: focused ? palette.onStrong : palette.inkSoft }}>{n}</Text>
    </View>
  );
}

export default function TabsLayout() {
  const { palette } = useTheme();
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: palette.strong,
        tabBarInactiveTintColor: palette.muted,
        tabBarLabelStyle: { fontFamily: fonts.heading, fontSize: 11, lineHeight: 15 },
        tabBarStyle: {
          backgroundColor: palette.card,
          borderTopWidth: 1.5,
          borderTopColor: palette.outlineColor,
        },
        sceneStyle: { backgroundColor: palette.bg },
      }}
    >
      {STEPS.map((s, i) => (
        <Tabs.Screen
          key={s.name}
          name={s.name}
          options={{
            title: s.title,
            tabBarIcon: ({ focused }) => <StepIcon n={i + 1} focused={focused} />,
          }}
        />
      ))}
    </Tabs>
  );
}
