// Look of the app: the "Gresini retro" design (docs: pacu-ui-design-choice, 25 Nov 2026).
// Periwinkle blue, navy and Ducati red, inspired by the Gresini Racing 2024 livery (the hex codes are
// estimates, not official), in Inter, with a retro print treatment: thick outlines, a triple stripe and
// solid offset shadows on one or two key elements per screen. Light is the default; dark is a switch
// in Settings. Rules from the design document:
//   1. Red is for action only: the main button, the selected state, the current phase. Never a warning.
//   2. Periwinkle always takes navy text, never white.
//   3. Small red text uses the darker red (redText).
// Display only: nothing here decides anything.
//
// Colours come from useTheme(); a screen or component gets its styles from makeStyles(), so they
// change when the mode changes. Fonts and radii do not change, so they are plain exports.
import AsyncStorage from "@react-native-async-storage/async-storage";
import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import { StyleSheet, TextStyle, useColorScheme, ViewStyle } from "react-native";

// --- palettes ------------------------------------------------------------------------------------

const lightPalette = {
  bg: "#F3F6FB", // screen background (cloud)
  card: "#FFFFFF",
  ink: "#0E1E45", // navy: headings and body text
  inkSoft: "#3F4B6B", // secondary text that must stay readable
  muted: "#55617E", // slate: captions, units, helper text
  faint: "#8D99B5", // decoration only, never body text
  line: "#D9E1F0", // dividers
  track: "#DCE7F8", // segmented-control track (pale blue)
  focus: "#2359B4",
  control: "#FFFFFF", // inputs

  strong: "#0E1E45", // key numbers, links, the open tab, "on" switches
  onStrong: "#FFFFFF", // text on `strong`
  outlineColor: "#0E1E45", // the thick outlines
  heroBg: "#0E1E45", // prediction card and logo
  banner: "#0E1E45", // header of an adjustment card (white text)
  shadowInk: "#0E1E45", // solid offset shadow
  bib: "#FFFFFF", // the race bib
  bibInk: "#0E1E45", // text on the bib (always navy)

  periwinkle: "#7FA5DE", // tags, stripes (always with navy text)
  tint: "#DCE7F8", // pale blue: chips, info notices
  onTint: "#0E1E45", // text on `tint`
  tintSoft: "#EAF1FB", // highlighted cards (current week, long run)
  tintBorder: "#B9CDEC",

  red: "#D7222B", // Ducati red: the main button, the selected state, the current phase
  redText: "#B81C25", // small red text on light backgrounds
  cta: "#D7222B", // main button fill (white text, 5.1:1)

  // Warnings are never red (rule 1): the heat-level amber instead.
  warnSoft: "#FBF1D6",
  warnText: "#6B500E",
  warnMark: "#8A6A12",

  amber: "#B5531A", // "eased back" (plan adjusted down): heat L3
  amberSoft: "#F8E8DC",
  amberText: "#8A3F10",

  green: "#277A4B", // done, success: zone 2 green
  greenSoft: "#E1F1E8",
  greenText: "#1D5C39",

  wine: "#8E1126", // errors: the dark wine of zone 5, so it never looks like the red button
  wineSoft: "#F6E3E6",
  wineText: "#8E1126",

  white: "#FFFFFF",
};

export type Palette = { [K in keyof typeof lightPalette]: string };

// Dark values from the design document (background, cards, text, muted text, border; periwinkle and
// red unchanged); the rest are matching dark-mode versions.
const darkPalette: Palette = {
  bg: "#0A1330",
  card: "#121E45",
  ink: "#F3F6FB",
  inkSoft: "#C3CEE8",
  muted: "#A7B3D1",
  faint: "#6F7DA6",
  line: "#2A3A6B",
  track: "#1B2A5C",
  focus: "#96C1FF",
  control: "#0E1A3D",

  strong: "#7FA5DE",
  onStrong: "#0A1330",
  outlineColor: "#3B4C86",
  heroBg: "#7FA5DE", // the prediction card stays periwinkle with navy text
  banner: "#1B2A5C",
  shadowInk: "#04091A",
  bib: "#F3F6FB",
  bibInk: "#0E1E45",

  periwinkle: "#7FA5DE",
  tint: "#1B2A5C",
  onTint: "#DCE7F8",
  tintSoft: "#16244F",
  tintBorder: "#2A3A6B",

  red: "#D7222B",
  redText: "#F2767C",
  cta: "#D7222B",

  warnSoft: "#33290D",
  warnText: "#F0DC8E",
  warnMark: "#E3C341",

  amber: "#F08A3E",
  amberSoft: "#3A2415",
  amberText: "#F5B27E",

  green: "#3FA36B",
  greenSoft: "#12301F",
  greenText: "#9BDDB7",

  wine: "#F0544A",
  wineSoft: "#3A1520",
  wineText: "#FF9F98",

  white: "#FFFFFF",
};

/** Zone colours: `bar` is the fill (stripes, dots, badges) and `text` is the label colour on it. */
type ZoneSet = Record<string, { bar: string; text: string }>;
const lightZones: ZoneSet = {
  Z1: { bar: "#8FA9AD", text: "#0E1E45" },
  Z2: { bar: "#277A4B", text: "#FFFFFF" },
  Z3: { bar: "#E0B126", text: "#2A1F00" },
  Z4: { bar: "#E0702F", text: "#2A1300" },
  Z5: { bar: "#8E1126", text: "#FFFFFF" },
};
const darkZones: ZoneSet = {
  Z1: { bar: "#8FA9AD", text: "#0A1330" },
  Z2: { bar: "#3FA36B", text: "#0A1330" },
  Z3: { bar: "#E3C341", text: "#0A1330" },
  Z4: { bar: "#F08A3E", text: "#0A1330" },
  Z5: { bar: "#F0544A", text: "#0A1330" },
};

// --- fonts and sizes (the same in both modes) ----------------------------------------------------

// Font files are in assets/fonts (Inter, SIL Open Font License, see OFL-Inter.txt).
// Each weight is its own family: Android does not pick a weight from one family name.
export const fontFiles = {
  Inter_400: require("../assets/fonts/Inter_400Regular.ttf"),
  Inter_500: require("../assets/fonts/Inter_500Medium.ttf"),
  Inter_600: require("../assets/fonts/Inter_600SemiBold.ttf"),
  Inter_700: require("../assets/fonts/Inter_700Bold.ttf"),
  Inter_900: require("../assets/fonts/Inter_900Black.ttf"),
};

// One family, hierarchy by weight: 900 for big numbers and titles, 700 and 600 for labels, 400-500 for body.
export const fonts = {
  display: "Inter_900", // big numbers and page titles
  heading: "Inter_700", // card titles, buttons, labels
  label: "Inter_600",
  body: "Inter_500",
  bodyRegular: "Inter_400",
  bodySemi: "Inter_600",
  bodyBold: "Inter_700",
};

export const radius = { card: 18, control: 12, pill: 999, button: 14 };

// --- tokens that depend on the palette -----------------------------------------------------------

function makeTokens(scheme: "light" | "dark") {
  const palette: Palette = scheme === "dark" ? darkPalette : lightPalette;
  const zones = scheme === "dark" ? darkZones : lightZones;
  const noZone = { bar: scheme === "dark" ? "#3B4C86" : "#C4CCDD", text: palette.ink };

  /** Ready-made text styles. Every Text in the app uses one of these (or starts from one). */
  const type = {
    pageTitle: { fontFamily: fonts.display, fontSize: 26, lineHeight: 31, letterSpacing: -0.5, color: palette.ink },
    eyebrow: { fontFamily: fonts.heading, fontSize: 11, letterSpacing: 1.2, textTransform: "uppercase", color: palette.redText },
    cardTitle: { fontFamily: fonts.heading, fontSize: 15, lineHeight: 20, color: palette.ink },
    label: { fontFamily: fonts.heading, fontSize: 13, lineHeight: 18, color: palette.ink },
    sectionLabel: { fontFamily: fonts.label, fontSize: 12, letterSpacing: 0.6, textTransform: "uppercase", color: palette.muted },
    body: { fontFamily: fonts.body, fontSize: 14.5, lineHeight: 21, color: palette.ink },
    bodySoft: { fontFamily: fonts.body, fontSize: 14, lineHeight: 20, color: palette.inkSoft },
    small: { fontFamily: fonts.body, fontSize: 12.5, lineHeight: 18, color: palette.muted },
    number: { fontFamily: fonts.display, fontSize: 26, lineHeight: 30, letterSpacing: -0.5, color: palette.ink },
    unit: { fontFamily: fonts.bodySemi, fontSize: 12, color: palette.muted },
    pill: { fontFamily: fonts.heading, fontSize: 10.5, letterSpacing: 0.5 },
  } satisfies Record<string, TextStyle>;

  /** Retro print look: thick outlines everywhere ... */
  const outline = { borderWidth: 1.5, borderColor: palette.outlineColor } as const;

  /** ... and a solid offset shadow (no blur) on one or two key elements per screen only
   *  (the prediction card, the week summary card, the main button). */
  const shadow = {
    ink: `4px 4px 0px 0px ${palette.shadowInk}`,
    red: `4px 4px 0px 0px ${palette.red}`,
  };

  /** Triple stripe (red, pale blue, periwinkle) of the prediction card and the week summary card. */
  const stripe = [palette.red, scheme === "dark" ? "#DCE7F8" : palette.tint, palette.periwinkle];

  /** Colours for a zone code such as "Z2" (anything else gets the neutral grey). */
  const zoneColors = (zone: string | null | undefined) => {
    if (!zone) return noZone;
    return zones[zone.trim().toUpperCase().slice(0, 2)] ?? noZone;
  };

  return { scheme, palette, type, outline, shadow, stripe, zones, zoneColors };
}

export type Tokens = ReturnType<typeof makeTokens>;

// --- provider and hooks --------------------------------------------------------------------------

export type ThemeMode = "light" | "dark" | "system";
const KEY_MODE = "pacu.theme";

type ThemeValue = Tokens & { mode: ThemeMode; setMode: (m: ThemeMode) => void };

const lightTokens = makeTokens("light");
const darkTokens = makeTokens("dark");
const ThemeContext = createContext<ThemeValue>({ ...lightTokens, mode: "light", setMode: () => {} });

/** Light is the default (it reads better in midday sun); the choice is kept on the phone. */
export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const system = useColorScheme();
  const [mode, setModeState] = useState<ThemeMode>("light");

  useEffect(() => {
    AsyncStorage.getItem(KEY_MODE)
      .then((v) => {
        if (v === "light" || v === "dark" || v === "system") setModeState(v);
      })
      .catch(() => {}); // a convenience only: the app still works for this run
  }, []);

  const setMode = (m: ThemeMode) => {
    setModeState(m);
    AsyncStorage.setItem(KEY_MODE, m).catch(() => {});
  };

  const scheme = mode === "system" ? (system === "dark" ? "dark" : "light") : mode;
  const value = useMemo<ThemeValue>(() => ({ ...(scheme === "dark" ? darkTokens : lightTokens), mode, setMode }), [scheme, mode]);
  return React.createElement(ThemeContext.Provider, { value }, children);
}

export function useTheme(): ThemeValue {
  return useContext(ThemeContext);
}

type Named = { [key: string]: ViewStyle | TextStyle };

/** Builds a component file's styles once per mode: `const useStyles = makeStyles(({ palette }) => ({ ... }))`. */
export function makeStyles<T extends Named>(factory: (t: Tokens) => T) {
  return function useStyles(): T {
    const t = useTheme();
    return useMemo(() => StyleSheet.create(factory(t)), [t]);
  };
}
