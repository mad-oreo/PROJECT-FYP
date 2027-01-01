import { Welcome } from "@/Welcome";
import { useSession } from "@/session";
import { Tabs } from "expo-router/js-tabs";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useEntrance, useMotion } from "@/motion";
import { Animated, Text } from "react-native";

import { fonts, useTheme } from "@/theme";

// The four daily tabs, then Predict (the saved race-time prediction). Each screen draws its own header
// (logo, title, settings button). Predict, Setup and Heat are the first-open flow under /onboarding.
const TABS = [
  { name: "index", title: "Today", glyph: "◎" }, // sun-like ring
  { name: "plan", title: "Plan", glyph: "▦" }, // calendar grid
  { name: "log", title: "Log", glyph: "✎" }, // pencil
  { name: "adapt", title: "Progress", glyph: "↻" }, // loop arrows
  { name: "predict", title: "Predict", glyph: "⏱︎" }, // stopwatch; U+FE0E asks for the text form, so Android does not draw a colour emoji
] as const;

/** The tab's small glyph in a rounded square: filled navy when the tab is open. */
function TabIcon({ glyph, focused }: { glyph: string; focused: boolean }) {
  const { palette } = useTheme();
  const progress = useEntrance(290, Number(focused));
  const scale = focused ? progress.interpolate({ inputRange: [0, 0.4, 1], outputRange: [0.86, 1.12, 1] }) : 1;
  return (
    <Animated.View
      style={{
        transform: [{ scale }],
        width: 24,
        height: 24,
        borderRadius: 7,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: focused ? palette.strong : palette.track,
      }}
    >
      <Text style={{ fontFamily: fonts.heading, fontSize: 14, lineHeight: 18, color: focused ? palette.onStrong : palette.inkSoft }}>{glyph}</Text>
    </Animated.View>
  );
}

export default function TabsLayout() {
  const bottom = Math.max(10, useSafeAreaInsets().bottom);
  const { reduced } = useMotion();
  const { palette } = useTheme();
  const { slug } = useSession();
  if (!slug) return <Welcome />;
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        animation: reduced ? "none" : "fade",
        tabBarActiveTintColor: palette.strong,
        tabBarInactiveTintColor: palette.muted,
        tabBarLabelStyle: { fontFamily: fonts.heading, fontSize: 11, lineHeight: 15 },
        tabBarStyle: {
          height: 57 + bottom,
          paddingTop: 6,
          paddingBottom: bottom,
          backgroundColor: palette.card,
          borderTopWidth: 1.5,
          borderTopColor: palette.outlineColor,
        },
        sceneStyle: { backgroundColor: palette.bg },
      }}
    >
      {TABS.map((s) => (
        <Tabs.Screen
          key={s.name}
          name={s.name}
          options={{
            title: s.title,
            tabBarIcon: ({ focused }) => <TabIcon glyph={s.glyph} focused={focused} />,
          }}
        />
      ))}
    </Tabs>
  );
}
