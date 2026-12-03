// Look of the "timing sheet" layout (v2, 2 Dec 2026), built to compare with the Gresini retro layout
// in src/theme.ts. The classic files are not changed; this layout lives under /v2.
//
// Design read: a training log and coach for recreational runners, used outdoors on a phone between
// runs, in the language of a printed race timing sheet. Dials: ENERGY 2 / RHYTHM 2 / MOTION 1.
//   - Warm paper and black ink: a timing sheet is printed, and dark ink on paper reads in midday sun.
//   - Hairline rules instead of cards: rows of a sheet, not boxes floating on a page. No shadows.
//   - Numbers in tabular figures, right-aligned behind a dotted leader (the identity motif).
//   - One accent, track-tartan red-orange, for "you are here / do this" only: the main button,
//     the current week and the open tab. Nothing else is orange.
//   - Training zones are a five-step meter in ink, not colours, so no zone can be mistaken for the
//     accent and nothing depends on colour alone.
// Display only: nothing here decides anything.
import AsyncStorage from "@react-native-async-storage/async-storage";
import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { StyleSheet, TextStyle, useColorScheme, ViewStyle } from "react-native";

// Contrast (WCAG) checked 2 Dec 2026: ink 15.1, ink2 7.5, muted 5.1 on paper; white on accent 6.0;
// accent text on paper 5.3; control border 3.15 on paper. Dark: ink 14.9, muted 5.6 on surface,
// dark text on accent 7.0, control border 3.45.
const light = {
  paper: "#F4F1EA", // page
  surface: "#FFFFFF", // inputs
  ink: "#1A1C20",
  ink2: "#4A4D55", // secondary text
  muted: "#626670", // captions, units
  placeholder: "#6B6F78",
  rule: "#C4BFB3", // hairlines (decoration only)
  controlBorder: "#85888F",
  accent: "#B23A1A",
  onAccent: "#FFFFFF",
  inverse: "#1A1C20", // selected segment
  onInverse: "#F4F1EA",
  warnBg: "#FAEFD0",
  warnInk: "#7A5300",
  errorBg: "#FBE5E2",
  errorInk: "#9B1C1C",
  okBg: "#E3F0E6",
  okInk: "#1E6B3E",
};

export type V2Palette = { [K in keyof typeof light]: string };

const dark: V2Palette = {
  paper: "#16171B",
  surface: "#202227",
  ink: "#ECEAE4",
  ink2: "#B7B4AC",
  muted: "#9C9991",
  placeholder: "#8E8B84",
  rule: "#44464D",
  controlBorder: "#77756F",
  accent: "#F08458",
  onAccent: "#16171B",
  inverse: "#ECEAE4",
  onInverse: "#16171B",
  warnBg: "#2E2611",
  warnInk: "#F0D58A",
  errorBg: "#35191A",
  errorInk: "#F4A6A0",
  okBg: "#162A1E",
  okInk: "#9FD6B2",
};

// Inter is already bundled (src/theme.ts loads it): it has true tabular figures, which the timing
// sheet columns need, and it stays legible small. The voice comes from layout, not a new font.
export const font = {
  regular: "Inter_400",
  medium: "Inter_500",
  semi: "Inter_600",
  bold: "Inter_700",
  black: "Inter_900",
};

/** Spacing scale. Rows sit close (s, m); groups breathe (l); sections are separated by xxl. */
export const space = { xs: 4, s: 8, m: 12, l: 16, xl: 24, xxl: 36 };

/** Square-ish corners: a printed form, not a pill app. */
export const radius = { control: 6, chip: 4 };

const TAB: TextStyle = { fontVariant: ["tabular-nums"] };

function makeTokens(scheme: "light" | "dark") {
  const c = scheme === "dark" ? dark : light;
  const type = {
    title: { fontFamily: font.bold, fontSize: 30, lineHeight: 35, letterSpacing: -0.6, color: c.ink },
    h2: { fontFamily: font.bold, fontSize: 17, lineHeight: 22, color: c.ink },
    h3: { fontFamily: font.semi, fontSize: 15, lineHeight: 20, color: c.ink },
    body: { fontFamily: font.regular, fontSize: 15, lineHeight: 22, color: c.ink },
    bodyStrong: { fontFamily: font.semi, fontSize: 15, lineHeight: 22, color: c.ink },
    soft: { fontFamily: font.regular, fontSize: 14, lineHeight: 20, color: c.ink2 },
    small: { fontFamily: font.regular, fontSize: 13, lineHeight: 18, color: c.muted },
    label: { fontFamily: font.semi, fontSize: 13, lineHeight: 18, color: c.ink2 },
    num: { fontFamily: font.semi, fontSize: 15, lineHeight: 20, color: c.ink, ...TAB },
    numBig: { fontFamily: font.bold, fontSize: 58, lineHeight: 64, letterSpacing: -1.8, color: c.ink, ...TAB },
    numMid: { fontFamily: font.bold, fontSize: 28, lineHeight: 33, letterSpacing: -0.6, color: c.ink, ...TAB },
  } satisfies Record<string, TextStyle>;
  return { scheme, c, type };
}

export type V2Tokens = ReturnType<typeof makeTokens>;
export type V2Mode = "light" | "dark" | "system";
const KEY_MODE = "pacu.v2.theme";

type V2Value = V2Tokens & { mode: V2Mode; setMode: (m: V2Mode) => void };

const lightTokens = makeTokens("light");
const darkTokens = makeTokens("dark");
const Ctx = createContext<V2Value>({ ...lightTokens, mode: "light", setMode: () => {} });

/** Light by default (paper in the sun); the choice is kept on the phone, apart from the classic layout's. */
export function V2ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [mode, setModeState] = useState<V2Mode>("light");
  useEffect(() => {
    AsyncStorage.getItem(KEY_MODE)
      .then((v) => {
        if (v === "light" || v === "dark" || v === "system") setModeState(v);
      })
      .catch(() => {});
  }, []);
  const setMode = (m: V2Mode) => {
    setModeState(m);
    AsyncStorage.setItem(KEY_MODE, m).catch(() => {});
  };
  const scheme = mode === "system" ? (system === "dark" ? "dark" : "light") : mode;
  const value = useMemo<V2Value>(() => ({ ...(scheme === "dark" ? darkTokens : lightTokens), mode, setMode }), [scheme, mode]);
  return React.createElement(Ctx.Provider, { value }, children);
}

export function useV2(): V2Value {
  return useContext(Ctx);
}

type Named = { [key: string]: ViewStyle | TextStyle };

export function makeV2Styles<T extends Named>(factory: (t: V2Tokens) => T) {
  return function useStyles(): T {
    const t = useV2();
    return useMemo(() => StyleSheet.create(factory(t)), [t]);
  };
}
