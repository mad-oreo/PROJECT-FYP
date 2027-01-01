import { useFonts } from "expo-font";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";

import { MotionProvider } from "@/motion";
import { SessionProvider } from "@/session";
import { fontFiles, fonts, ThemeProvider, useTheme } from "@/theme";

function Shell() {
  const { palette, scheme } = useTheme();
  return (
    <>
      <StatusBar style={scheme === "dark" ? "light" : "dark"} />
      <Stack
        screenOptions={{
          headerStyle: { backgroundColor: palette.bg },
          headerShadowVisible: false,
          headerTintColor: palette.ink,
          headerTitleStyle: { fontFamily: fonts.heading, fontSize: 16, color: palette.ink },
          contentStyle: { backgroundColor: palette.bg },
        }}
      >
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        {/* First-open flow: Predict, Setup, Heat. Also reached from Settings (Redo prediction, Rebuild plan). */}
        <Stack.Screen name="onboarding" options={{ headerShown: false }} />
        <Stack.Screen name="session/[ref]" options={{ title: "Session" }} />
        <Stack.Screen name="developer" options={{ title: "Developer settings" }} />
        <Stack.Screen name="settings" options={{ title: "Settings" }} />
        {/* The timing-sheet layout (v2) under /v2, kept side by side with this one for comparison. */}
        <Stack.Screen name="v2" options={{ headerShown: false }} />
      </Stack>
    </>
  );
}

export default function RootLayout() {
  // Fonts are bundled, so this is quick. On a load error the app still runs with the system font.
  const [loaded, error] = useFonts(fontFiles);
  if (!loaded && !error) return null;

  return (
    <SessionProvider>
      <ThemeProvider>
        <MotionProvider>
          <Shell />
        </MotionProvider>
      </ThemeProvider>
    </SessionProvider>
  );
}
