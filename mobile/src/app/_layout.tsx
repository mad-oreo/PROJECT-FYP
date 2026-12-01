import { useFonts } from "expo-font";
import { Stack } from "expo-router";
import { StatusBar } from "expo-status-bar";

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
        <Stack.Screen name="settings" options={{ title: "Settings" }} />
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
        <Shell />
      </ThemeProvider>
    </SessionProvider>
  );
}
