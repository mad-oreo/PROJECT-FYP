import { FieldLabel, type FieldHelp } from "@/FieldLabel";
// Building blocks for the tabs, styled after the interface mockups (see theme.ts).
// Display only: every number and sentence comes from the server.
import { router } from "expo-router";
import React, { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  Animated,
  Platform,
  KeyboardTypeOptions,
  Pressable,
  RefreshControl,
  ScrollView,
  ScrollViewInstance,
  StyleProp,
  Switch,
  Text,
  TextInput,
  View,
  ViewStyle,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { FocusLine, useEntrance, useMotion, usePressScale } from "./motion";
import { ApiError } from "./api";
import { fmtDate, fmtDayParts } from "./format";
import { useSession } from "./session";
import { fonts, makeStyles, radius, useTheme, Palette } from "./theme";
import type { CodeName } from "./types";

// --- Screen -------------------------------------------------------------------------------------

type ScreenProps = {
  children: React.ReactNode;
  /** Page heading. Tabs pass it; Settings (which has a stack header) leaves it out. */
  title?: string;
  /** Small red line above the title, for example "Step 1 of 5". */
  eyebrow?: string;
  /** Pull-to-refresh: pass both to enable it. */
  onRefresh?: () => void;
  refreshing?: boolean;
  /** Lets the page scroll itself (for example to the top after a result comes back). */
  scrollRef?: React.Ref<ScrollViewInstance>;
};

/** Scroll container. With a title it draws the app bar (logo, settings), the page heading and the runner strip. */
export function Screen({ children, title, eyebrow, onRefresh, refreshing = false, scrollRef }: ScreenProps) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const insets = useSafeAreaInsets();
  const withBar = title !== undefined;
  return (
    <ScrollView
      ref={scrollRef}
      style={styles.screen}
      contentContainerStyle={[styles.screenContent, withBar && { paddingTop: insets.top + 8 }]}
      keyboardShouldPersistTaps="handled"
      refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} colors={[palette.strong]} tintColor={palette.strong} /> : undefined}
    >
      {withBar ? (
        <>
          <AppBar />
          <View style={styles.heading}>
            {eyebrow ? <Text style={type.eyebrow}>{eyebrow}</Text> : null}
            <Text style={type.pageTitle} accessibilityRole="header">
              {title}
            </Text>
          </View>
        </>
      ) : null}
      <RunnerStrip />
      {children}
    </ScrollView>
  );
}

function AppBar() {
  const styles = useStyles();
  const { palette } = useTheme();
  return (
    <View style={styles.appBar}>
      <View style={styles.brand}>
        <View style={styles.logo}>
          {[palette.periwinkle, palette.ink, palette.red].map((color) => <View key={color} style={[styles.slash, { backgroundColor: color }]} />)}
        </View>
        <Text style={styles.brandText}>PACU</Text>
      </View>
      <IconButton label="Settings" glyph="⚙" onPress={() => router.push("/settings")} />
    </View>
  );
}

export function IconButton({ label, glyph, onPress }: { label: string; glyph: string; onPress: () => void }) {
  const styles = useStyles();
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} hitSlop={6} style={({ pressed }) => [styles.iconButton, pressed && styles.pressed]}>
      <Text style={styles.iconGlyph}>{glyph}</Text>
    </Pressable>
  );
}

/** Current runner and training date. */
function RunnerStrip() {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const { runner, slug } = useSession();
  if (!slug) return null;
  return (
    <View style={styles.strip}>
      <View style={styles.runnerChip}>
        <View style={[styles.dot, { backgroundColor: palette.green }]} />
        <Text style={styles.runnerName} numberOfLines={1}>
          {runner ? runner.name : slug}
        </Text>
      </View>
      {runner?.today ? <Text style={type.small}>{`Training day · ${fmtDate(runner.today)}`}</Text> : null}
    </View>
  );
}

// --- Card and section ---------------------------------------------------------------------------

type CardProps = {
  title?: string;
  /** Small text on the right of the title (a date range, a count). */
  aside?: string;
  children: React.ReactNode;
  style?: StyleProp<ViewStyle>;
  /** Teal-tinted card for the item that matters now (this week, the long run). */
  tint?: boolean;
};

export function Card({ title, aside, children, style, tint = false }: CardProps) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <View style={[styles.card, tint && styles.cardTint, style]}>
      {title ? (
        <View style={styles.cardHead}>
          <Text style={[type.cardTitle, styles.flex]} accessibilityRole="header">
            {title}
          </Text>
          {aside ? <Text style={type.small}>{aside}</Text> : null}
        </View>
      ) : null}
      {children}
    </View>
  );
}

/** Three bands (red, pale blue, periwinkle): the retro trim of the prediction and week summary cards. */
export function TripleStripe() {
  const stripeColors = useTheme().stripe;
  return (
    <View>
      {stripeColors.map((c) => (
        <View key={c} style={{ height: 5, backgroundColor: c }} />
      ))}
    </View>
  );
}

/** A key card: navy outline, triple stripe on top and a solid navy offset shadow. Use on one or two cards per screen. */
export function StripeCard({ children, style }: { children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const styles = useStyles();
  return (
    <View style={styles.stripeCard}>
      <TripleStripe />
      <View style={[styles.stripeBody, style]}>{children}</View>
    </View>
  );
}

/** A heading between cards, as "This week ........ Mar 12 - 18" in the mockup. */
export function Section({ title, aside }: { title: string; aside?: string }) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <View style={styles.section}>
      <Text style={[type.cardTitle, styles.flex]} accessibilityRole="header">
        {title}
      </Text>
      {aside ? <Text style={type.small}>{aside}</Text> : null}
    </View>
  );
}

// --- Small display pieces -----------------------------------------------------------------------

type PillTone = "teal" | "amber" | "grey" | "green" | "red";
const pillColors = (palette: Palette): Record<PillTone, { bg: string; fg: string }> => ({
  teal: { bg: palette.tint, fg: palette.onTint },
  amber: { bg: palette.amberSoft, fg: palette.amberText },
  grey: { bg: palette.track, fg: palette.inkSoft },
  green: { bg: palette.greenSoft, fg: palette.greenText },
  red: { bg: palette.wineSoft, fg: palette.wineText },
});

export function Pill({ text, tone = "teal", solid = false }: { text: string; tone?: PillTone; solid?: boolean }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const c = pillColors(palette)[tone];
  const solidBg = tone === "teal" ? palette.strong : c.fg;
  const solidText = tone === "teal" ? palette.onStrong : palette.white;
  return (
    <View style={[styles.pill, { backgroundColor: solid ? solidBg : c.bg }]}>
      <Text style={[type.pill, { color: solid ? solidText : c.fg }]}>{text.toUpperCase()}</Text>
    </View>
  );
}

/** The zone label of a session ("Z2") on its zone colour. */
export function ZonePill({ zone }: { zone: string | null }) {
  const styles = useStyles();
  const { type, zoneColors } = useTheme();
  if (!zone) return null;
  const z = zoneColors(zone);
  return (
    <View style={[styles.pill, styles.patch, { backgroundColor: z.bar }]}>
      <Text style={[type.pill, { color: z.text }]}>{zone.toUpperCase()}</Text>
    </View>
  );
}

/** A number with a label, as the stat tiles in the mockups. `value` is already formatted. */
export function Stat({ label, value, sub, accent = false, style }: { label: string; value: string; sub?: string; accent?: boolean; style?: StyleProp<ViewStyle> }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  return (
    <View style={[styles.stat, style]}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={[styles.statValue, accent && { color: palette.strong }]}>{value}</Text>
      {sub ? <Text style={type.small}>{sub}</Text> : null}
    </View>
  );
}

/** Two stats per row. */
export function StatGrid({ children }: { children: React.ReactNode }) {
  const styles = useStyles();
  return <View style={styles.statGrid}>{children}</View>;
}

/** Thin line between groups inside a card. */
export function Divider() {
  const styles = useStyles();
  return <View style={styles.divider} />;
}

// --- Session card (Plan and Week) ---------------------------------------------------------------

type SessionCardProps = {
  date: string; // ISO date
  title: string;
  /** One line under the title ("45 min · RPE 3"). */
  detail?: string;
  /** Right-hand number, already formatted ("8.0 km"). */
  amount?: string;
  zone: string | null;
  /** Teal-tinted (the long run or the race). */
  highlight?: boolean;
  /** Extra content under the main row (inputs, rule names). */
  children?: React.ReactNode;
  /** Something on the right instead of the amount (a switch). */
  right?: React.ReactNode;
};

/** A day card from the Training Plan mockup: zone stripe, day and date, title, km and zone pill. */
export function SessionCard({ date, title, detail, amount, zone, highlight = false, children, right }: SessionCardProps) {
  const styles = useStyles();
  const { palette, type, zoneColors } = useTheme();
  const z = zoneColors(zone);
  const d = fmtDayParts(date);
  return (
    <View style={[styles.session, highlight && styles.sessionHighlight]}>
      <View style={[styles.stripe, { backgroundColor: z.bar }]} />
      <View style={styles.sessionRow}>
        <View style={styles.dayCol}>
          <Text style={styles.dayName}>{d.dow}</Text>
          <Text style={styles.dayNum}>{d.day}</Text>
        </View>
        <View style={styles.vline} />
        <View style={styles.flex}>
          <Text style={[styles.sessionTitle, highlight && { color: palette.strong }]}>{title}</Text>
          {detail ? <Text style={type.small}>{detail}</Text> : null}
        </View>
        {right ?? (
          <View style={styles.sessionRight}>
            {amount ? <Text style={[styles.sessionAmount, highlight && { color: palette.strong }]}>{amount}</Text> : null}
            <ZonePill zone={zone} />
          </View>
        )}
      </View>
      {children ? <View style={styles.sessionExtra}>{children}</View> : null}
    </View>
  );
}

// --- Field --------------------------------------------------------------------------------------

type FieldProps = {
  label: string;
  help?: FieldHelp;
  value: string;
  onChangeText: (text: string) => void;
  /** text (default), integer (whole numbers) or decimal. The value is always a string; the caller parses it. */
  kind?: "text" | "integer" | "decimal";
  /** Unit shown inside the box on the right ("km", "bpm"). */
  unit?: string;
  placeholder?: string;
  hint?: string;
  error?: string;
  editable?: boolean;
  autoCapitalize?: "none" | "sentences" | "words" | "characters";
  keyboardType?: KeyboardTypeOptions; // overrides `kind` (for example "url")
};

export function Field({ label, help, value, onChangeText, kind = "text", unit, placeholder, hint, error, editable = true, autoCapitalize, keyboardType }: FieldProps) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const [focused, setFocused] = useState(false);
  const active = focused && editable;
  const accent = error ? palette.wineText : palette.focus;
  const kb: KeyboardTypeOptions = keyboardType ?? (kind === "integer" ? "number-pad" : kind === "decimal" ? "decimal-pad" : "default");
  return (
    <View style={styles.field}>
      <FieldLabel label={label} help={help} color={active ? accent : undefined} />
      <View style={[styles.inputBox, active && styles.inputFocus, !editable && styles.inputOff, !!error && styles.inputError]}>
        <TextInput
          style={[styles.input, Platform.OS === "web" && { outlineStyle: "solid", outlineWidth: 0 }]}
          underlineColorAndroid="transparent"
          cursorColor={accent}
          value={value}
          onChangeText={onChangeText}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          keyboardType={kb}
          placeholder={placeholder}
          placeholderTextColor={palette.faint}
          editable={editable}
          autoCapitalize={autoCapitalize ?? "none"}
          autoCorrect={false}
          accessibilityLabel={unit ? `${label} (${unit})` : label}
        />
        {unit ? <Text style={[styles.inputUnit, active && { color: accent }]}>{unit}</Text> : null}
        {active ? <FocusLine color={accent} /> : null}
      </View>
      {hint ? <Text style={type.small}>{hint}</Text> : null}
      {error ? <Text style={styles.fieldError}>{error}</Text> : null}
    </View>
  );
}

/** Lays fields (or anything) out side by side, each taking an equal share. */
export function Row({ children }: { children: React.ReactNode }) {
  const styles = useStyles();
  return (
    <View style={styles.row}>
      {React.Children.map(children, (c) => (c ? <View style={styles.flex}>{c}</View> : null))}
    </View>
  );
}

// --- Choice -------------------------------------------------------------------------------------

type ChoiceProps = {
  label?: string;
  help?: FieldHelp;
  options: CodeName[];
  value: string | null;
  onChange: (code: string) => void;
};

// All segments share the same width. Measure one to account for track padding and screen size.
const segmentGap = 5;

function Selection({ width, index }: { width: number; index: number }) {
  const styles = useStyles();
  const { reduced } = useMotion();
  const offset = index * (width + segmentGap);
  const [position] = useState(() => new Animated.Value(offset));
  useEffect(() => {
    if (reduced) {
      position.setValue(offset);
      return;
    }
    const animation = Animated.spring(position, {
      toValue: offset, speed: 28, bounciness: 4,
      isInteraction: false, useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [offset, position, reduced]);
  return (
    <Animated.View pointerEvents="none" style={[styles.segOn, {
      position: "absolute", left: 4, top: 4, bottom: 4, width, borderRadius: 10, borderWidth: 1.5,
      transform: [{ translateX: reduced ? offset : position }],
    }]} />
  );
}

export function Choice({ label, help, options, value, onChange }: ChoiceProps) {
  const styles = useStyles();
  const segmented = options.length <= 4 && options.every((o) => o.name.length <= 14);
  const [width, setWidth] = useState(0);
  const index = options.findIndex(o => o.code === value);
  const pop = useEntrance(230, value ?? "");
  const scale = pop.interpolate({ inputRange: [0, 0.5, 1], outputRange: [0.92, 1.06, 1] });
  return (
    <View style={styles.field}>
      {label ? <FieldLabel label={label} help={help} /> : null}
      <View style={segmented ? styles.segTrack : styles.chipRow}>
        {segmented && width > 0 && index >= 0 && <Selection width={width} index={index} />}
        {options.map((o, i) => {
          const on = o.code === value;
          return (
            <Pressable
              key={o.code}
              onLayout={segmented && i === 0 ? e => setWidth(e.nativeEvent.layout.width) : undefined}
              onPress={() => onChange(o.code)}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              style={segmented ? [styles.seg, on && !width && styles.segOn] : [styles.chip, on && styles.chipOn]}
            >
              <Animated.Text style={[styles.segText, on && styles.segTextOn, on && { transform: [{ scale }] }]}>
                {o.name}
              </Animated.Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

// --- Scale --------------------------------------------------------------------------------------

/** One button per whole number from meta.recovery_range (low to high). Renders nothing until meta has loaded. */
export function Scale({ label, help, value, onChange }: { label?: string; help?: FieldHelp; value: number | null; onChange: (n: number) => void }) {
  const styles = useStyles();
  const { type } = useTheme();
  const { meta } = useSession();
  if (!meta) return null;
  const [lo, hi] = meta.recovery_range;
  const options: number[] = [];
  for (let n = lo; n <= hi; n++) options.push(n);
  return (
    <View style={styles.field}>
      {label ? <FieldLabel label={label} help={help} /> : null}
      <View style={styles.segTrack}>
        {options.map((n) => {
          const on = value !== null && n === value;
          return (
            <Pressable
              key={n}
              onPress={() => onChange(n)}
              accessibilityRole="button"
              accessibilityLabel={`${label ?? "Answer"}: ${n}`}
              accessibilityState={{ selected: on }}
              style={[styles.seg, on && styles.segOn]}
            >
              <Text style={[styles.scaleText, on && styles.segTextOn]}>{n}</Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={type.small}>{meta.recovery_scale}</Text>
    </View>
  );
}

// --- Toggle -------------------------------------------------------------------------------------

export function ToggleRow({ label, help, value, onValueChange }: { label: string; help?: FieldHelp; value: boolean; onValueChange: (v: boolean) => void }) {
  const styles = useStyles();
  const { palette } = useTheme();
  return (
    <View style={styles.toggle}>
      <FieldLabel label={label} help={help} flex />
      <Switch
        value={value}
        onValueChange={onValueChange}
        accessibilityLabel={label}
        trackColor={{ false: palette.line, true: palette.strong }}
        thumbColor={palette.white}
        ios_backgroundColor={palette.line}
      />
    </View>
  );
}

// --- PrimaryButton ------------------------------------------------------------------------------

type ButtonProps = {
  title: string;
  /** May return a promise: the button stays disabled until it settles, so a double tap sends one request. */
  onPress: () => void | Promise<unknown>;
  /** Also disable (and show a spinner) while a request that you started yourself is in flight. */
  busy?: boolean;
  disabled?: boolean;
  /** A quieter button for secondary actions. */
  secondary?: boolean;
  /** Show the arrow after the title (moves the runner to the next step). */
  arrow?: boolean;
};

export function PrimaryButton({ title, onPress, busy = false, disabled = false, secondary = false, arrow = false }: ButtonProps) {
  const styles = useStyles();
  const { palette } = useTheme();
  const feedback = usePressScale();
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false); // set synchronously, so two taps in one frame still send one request
  const off = busy || pending || disabled;

  const press = async () => {
    if (off || inFlight.current) return;
    inFlight.current = true;
    setPending(true);
    try {
      await onPress();
    } finally {
      inFlight.current = false;
      setPending(false);
    }
  };

  return (
    <Animated.View style={{ transform: [{ scale: feedback.scale }] }}>
      <Pressable
        onPress={press}
        onPressIn={feedback.onPressIn}
        onPressOut={feedback.onPressOut}
        disabled={off}
        accessibilityRole="button"
        accessibilityState={{ disabled: off, busy: busy || pending }}
        style={({ pressed }) => [styles.button, secondary ? styles.buttonSecondary : styles.buttonMain, off && styles.buttonOff, pressed && !off && { opacity: 0.9 }]}
      >
        {busy || pending ? <ActivityIndicator color={secondary ? palette.onTint : palette.white} /> : null}
        <Text style={[styles.buttonText, secondary && styles.buttonTextSecondary]}>{arrow && !secondary ? `${title}  →` : title}</Text>
      </Pressable>
    </Animated.View>
  );
}

// --- Notice -------------------------------------------------------------------------------------

export type NoticeKind = "info" | "warning" | "error" | "success";

const noticeColors = (palette: Palette): Record<NoticeKind, { bg: string; fg: string; mark: string; glyph: string }> => ({
  info: { bg: palette.tint, fg: palette.onTint, mark: palette.strong, glyph: "i" },
  warning: { bg: palette.warnSoft, fg: palette.warnText, mark: palette.warnMark, glyph: "!" },
  error: { bg: palette.wineSoft, fg: palette.wineText, mark: palette.wine, glyph: "!" },
  success: { bg: palette.greenSoft, fg: palette.greenText, mark: palette.green, glyph: "✓" },
});

export function Notice({ kind = "info", children }: { kind?: NoticeKind; children: React.ReactNode }) {
  const styles = useStyles();
  const { palette } = useTheme();
  const s = noticeColors(palette)[kind];
  return (
    <View style={[styles.notice, { backgroundColor: s.bg }]} accessibilityRole={kind === "error" ? "alert" : undefined}>
      <View style={[styles.noticeMark, { borderColor: s.mark }]}>
        <Text style={[styles.noticeGlyph, { color: s.mark }]}>{s.glyph}</Text>
      </View>
      <Text style={[styles.noticeText, { color: s.fg }]}>{children}</Text>
    </View>
  );
}

// --- Loading, ServerDown, ErrorNotice -----------------------------------------------------------

export function Loading() {
  const { palette } = useTheme();
  return <ActivityIndicator style={{ marginTop: 32 }} color={palette.strong} size="large" />;
}

export function ServerDown({ onRetry }: { onRetry: () => void }) {
  const styles = useStyles();
  const { serverUrl } = useSession();
  return (
    <Card>
      <Notice kind="error">{`Can't reach the PACU server at ${serverUrl}`}</Notice>
      <View style={styles.buttonRow}>
        <View style={styles.flex}>
          <PrimaryButton title="Retry" onPress={onRetry} />
        </View>
        <View style={styles.flex}>
          <PrimaryButton title="Connection" secondary onPress={() => router.navigate("/developer")} />
        </View>
      </View>
    </Card>
  );
}

/** A failed load: ServerDown when the server is unreachable (status 0), otherwise the server's message. */
export function ErrorNotice({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  if (error.status === 0) return <ServerDown onRetry={onRetry} />;
  return (
    <Card>
      <Notice kind="error">{error.message}</Notice>
      <PrimaryButton title="Retry" secondary onPress={onRetry} />
    </Card>
  );
}

/** "Do the earlier step first" (a 409 from the server), with a pointer to the tab that does it. */
export function StepFirst({ message, hint }: { message: string; hint: string }) {
  const { type } = useTheme();
  return (
    <Card>
      <Notice kind="warning">{message}</Notice>
      <Text style={type.bodySoft}>{hint}</Text>
    </Card>
  );
}

// --- styles -------------------------------------------------------------------------------------

const useStyles = makeStyles(({ palette, shadow, outline }) => ({
  flex: { flex: 1, minWidth: 0 },
  pressed: { opacity: 0.9, transform: [{ translateX: 2 }, { translateY: 2 }] },

  screen: { flex: 1, backgroundColor: palette.bg },
  screenContent: { width: "100%", maxWidth: 680, alignSelf: "center", paddingHorizontal: 18, paddingTop: 16, paddingBottom: 40, gap: 14 },
  appBar: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  brand: { flexDirection: "row", alignItems: "center", gap: 9 },
  logo: { flexDirection: "row", gap: 3, marginLeft: 5, transform: [{ skewX: "-24deg" }] },
  slash: { height: 20, width: 6 },
  brandText: { fontFamily: fonts.display, fontSize: 24, letterSpacing: -1.3, color: palette.ink, transform: [{ skewX: "-10deg" }] },
  iconButton: { width: 40, height: 40, borderRadius: 12, backgroundColor: palette.tint, alignItems: "center", justifyContent: "center", ...outline },
  iconGlyph: { fontSize: 19, color: palette.ink },
  heading: { gap: 6, marginTop: 6 },
  strip: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 10 },
  runnerChip: { flexDirection: "row", alignItems: "center", gap: 7, backgroundColor: palette.tint, paddingHorizontal: 11, paddingVertical: 5, borderRadius: radius.pill, maxWidth: "60%", ...outline },
  runnerName: { fontFamily: fonts.heading, fontSize: 12.5, color: palette.onTint },
  stripLink: { fontFamily: fonts.heading, fontSize: 13.5, color: palette.strong, textDecorationLine: "underline" },
  dot: { width: 7, height: 7, borderRadius: 4 },

  card: { backgroundColor: palette.card, borderRadius: radius.card, padding: 18, gap: 14, ...outline },
  cardTint: { backgroundColor: palette.tintSoft },
  stripeCard: { backgroundColor: palette.card, borderRadius: radius.card, overflow: "hidden", boxShadow: shadow.ink, ...outline },
  stripeBody: { padding: 18, gap: 14 },
  cardHead: { flexDirection: "row", alignItems: "baseline", gap: 8 },
  section: { flexDirection: "row", alignItems: "baseline", gap: 8, marginTop: 6, paddingHorizontal: 2 },

  pill: { alignSelf: "flex-start", borderRadius: radius.pill, paddingHorizontal: 9, paddingVertical: 3, ...outline },
  patch: { borderRadius: 8 },
  stat: { gap: 2, minWidth: 0 },
  statLabel: { fontFamily: fonts.label, fontSize: 11.5, letterSpacing: 0.4, textTransform: "uppercase", color: palette.muted },
  statValue: { fontFamily: fonts.display, fontSize: 22, lineHeight: 27, letterSpacing: -0.4, color: palette.ink },
  statGrid: { flexDirection: "row", flexWrap: "wrap", rowGap: 14, columnGap: 12 },
  divider: { height: 1, backgroundColor: palette.line },

  session: { backgroundColor: palette.card, borderRadius: radius.card, overflow: "hidden", ...outline },
  sessionHighlight: { backgroundColor: palette.tintSoft },
  stripe: { position: "absolute", left: 0, top: 0, bottom: 0, width: 7, borderRightWidth: 1.5, borderRightColor: palette.outlineColor },
  sessionRow: { flexDirection: "row", alignItems: "center", gap: 12, paddingVertical: 14, paddingLeft: 21, paddingRight: 14 },
  dayCol: { width: 36, alignItems: "center" },
  dayName: { fontFamily: fonts.heading, fontSize: 11, letterSpacing: 0.5, color: palette.muted },
  dayNum: { fontFamily: fonts.display, fontSize: 19, lineHeight: 23, color: palette.ink },
  vline: { width: 1.5, alignSelf: "stretch", backgroundColor: palette.outlineColor },
  sessionTitle: { fontFamily: fonts.heading, fontSize: 15, lineHeight: 20, color: palette.ink },
  sessionRight: { alignItems: "flex-end", gap: 6 },
  sessionAmount: { fontFamily: fonts.display, fontSize: 16.5, letterSpacing: -0.3, color: palette.ink },
  sessionExtra: { paddingLeft: 21, paddingRight: 14, paddingBottom: 14, gap: 10 },

  field: { gap: 7 },
  inputBox: { flexDirection: "row", alignItems: "center", backgroundColor: palette.control, borderRadius: radius.control, borderWidth: 1.5, borderColor: palette.line, paddingHorizontal: 14 },
  inputFocus: { backgroundColor: palette.tint, borderColor: "transparent" },
  inputOff: { opacity: 0.6 },
  inputError: { borderColor: palette.wine },
  input: { flex: 1, minWidth: 0, paddingVertical: 12, fontFamily: fonts.bodySemi, fontSize: 16, color: palette.ink },
  inputUnit: { fontFamily: fonts.bodySemi, fontSize: 13, color: palette.muted, marginLeft: 8 },
  fieldError: { fontFamily: fonts.bodySemi, fontSize: 12.5, color: palette.wineText },
  row: { flexDirection: "row", gap: 12, alignItems: "flex-start" },

  segTrack: { flexDirection: "row", gap: segmentGap, backgroundColor: palette.track, padding: 4, borderRadius: 14, ...outline },
  seg: { flex: 1, minHeight: 44, borderRadius: 10, borderWidth: 1.5, borderColor: "transparent", alignItems: "center", justifyContent: "center", paddingHorizontal: 6, paddingVertical: 8 },
  segOn: { backgroundColor: palette.red, borderColor: palette.outlineColor },
  chipRow: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  chip: { minHeight: 42, justifyContent: "center", borderRadius: 12, paddingHorizontal: 14, paddingVertical: 9, backgroundColor: palette.control, ...outline },
  chipOn: { backgroundColor: palette.red },
  segText: { fontFamily: fonts.heading, fontSize: 13.5, textAlign: "center", color: palette.inkSoft },
  segTextOn: { color: palette.white },
  scaleText: { fontFamily: fonts.display, fontSize: 16, color: palette.inkSoft },

  toggle: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 12, minHeight: 44 },

  button: { flexDirection: "row", gap: 9, alignItems: "center", justifyContent: "center", borderRadius: radius.button, paddingHorizontal: 18, minHeight: 54, ...outline },
  buttonMain: { backgroundColor: palette.cta, boxShadow: shadow.ink, marginRight: 4, marginBottom: 4 },
  buttonSecondary: { backgroundColor: palette.tint },
  buttonOff: { opacity: 0.45, boxShadow: "none" },
  buttonText: { fontFamily: fonts.display, fontSize: 16, letterSpacing: 0.3, color: palette.white },
  buttonTextSecondary: { color: palette.onTint, fontSize: 15.5 },
  buttonRow: { flexDirection: "row", gap: 10 },

  notice: { flexDirection: "row", alignItems: "flex-start", gap: 10, borderRadius: 16, paddingHorizontal: 14, paddingVertical: 12 },
  noticeMark: { width: 18, height: 18, borderRadius: 9, borderWidth: 1.5, alignItems: "center", justifyContent: "center", marginTop: 1 },
  noticeGlyph: { fontFamily: fonts.bodyBold, fontSize: 10.5, lineHeight: 13 },
  noticeText: { flex: 1, fontFamily: fonts.body, fontSize: 13.5, lineHeight: 20 },
}));
