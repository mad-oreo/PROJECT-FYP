// The timing-sheet layout (v2): its own theme, the five step tabs and its own Settings page.
// It shares the session (server, runner) and the API calls with the classic layout at "/".
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";

import { font } from "@/v2/theme";
import { useV2, V2ThemeProvider } from "@/v2/theme";

function Shell() {
  const { c, scheme } = useV2();
  return (
    <>
      <StatusBar style={scheme === "dark" ? "light" : "dark"} />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: c.paper },
          headerShadowVisible: false,
          headerTintColor: c.ink,
          headerTitleStyle: { fontFamily: font.bold, fontSize: 17, color: c.ink },
          contentStyle: { backgroundColor: c.paper },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="settings" options={{ title: "Settings" }} />
      </Stack>
    </>
  );
}

export default function V2Layout() {
  return (
    <V2ThemeProvider>
      <Shell />
    </V2ThemeProvider>
  );
}
