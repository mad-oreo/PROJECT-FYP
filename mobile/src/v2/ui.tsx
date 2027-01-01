// Building blocks of the timing-sheet layout (v2). See src/v2/theme.ts for the direction.
// Display only: every number and sentence comes from the server.
import { router } from "expo-router";
import React, { useRef, useState } from "react";
import {
  ActivityIndicator,
  KeyboardTypeOptions,
  Pressable,
  RefreshControl,
  ScrollView,
  ScrollViewInstance,
  Text,
  Platform,
  TextInput,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { ApiError } from "@/api";
import { fmtDate } from "@/format";
import { useSession } from "@/session";
import type { CodeName } from "@/types";
import { font, makeV2Styles, radius, space, useV2 } from "./theme";

/** The v2 routes, in step order. */
export const V2 = {
  predict: "/v2",
  setup: "/v2/setup",
  plan: "/v2/plan",
  week: "/v2/week",
  adapt: "/v2/adapt",
  settings: "/v2/settings",
} as const;

// --- Page ---------------------------------------------------------------------------------------

type PageProps = {
  children: React.ReactNode;
  title: string;
  /** "1 of 5". Settings leaves it out. */
  step?: string;
  onRefresh?: () => void;
  refreshing?: boolean;
  scrollRef?: React.Ref<ScrollViewInstance>;
  /** Settings has a stack header already, so it hides the sheet head. */
  bare?: boolean;
};

/** The sheet: head (wordmark, runner, settings), title with the step count, a heavy rule, then the content. */
export function Page({ children, title, step, onRefresh, refreshing = false, scrollRef, bare = false }: PageProps) {
  const s = useStyles();
  const { c, type } = useV2();
  const insets = useSafeAreaInsets();
  return (
    <ScrollView
      ref={scrollRef}
      style={s.page}
      contentContainerStyle={[s.pageContent, !bare && { paddingTop: insets.top + space.m }]}
      keyboardShouldPersistTaps="handled"
      refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} colors={[c.ink]} tintColor={c.ink} /> : undefined}
    >
      {bare ? null : (
        <View style={s.head}>
          <View style={s.headTop}>
            <Text style={s.wordmark}>PACU</Text>
            <TextButton label="Settings" onPress={() => router.navigate(V2.settings)} />
          </View>
          <RunnerLine />
          <View style={s.titleRow}>
            <Text style={[type.title, s.flex]} accessibilityRole="header">
              {title}
            </Text>
            {step ? <Text style={s.step}>{step}</Text> : null}
          </View>
          <View style={s.headRule} />
        </View>
      )}
      {children}
    </ScrollView>
  );
}

/** Who the sheet belongs to and the demo-clock date. */
function RunnerLine() {
  const { type } = useV2();
  const { runner, slug } = useSession();
  if (!slug) return <Text style={type.small}>No runner selected</Text>;
  const name = runner ? runner.name : slug;
  const clock = runner?.today ? ` · demo clock ${fmtDate(runner.today)}` : "";
  return (
    <Text style={type.small} numberOfLines={1}>
      {`Runner: ${name}${clock}`}
    </Text>
  );
}

// --- Section and rows ---------------------------------------------------------------------------

/** A block of the sheet: heading with a rule under it. Sections are separated by whitespace, not boxes. */
export function Section({ title, aside, children, gap = space.l }: { title?: string; aside?: string; children: React.ReactNode; gap?: number }) {
  const s = useStyles();
  const { type } = useV2();
  return (
    <View style={s.section}>
      {title ? (
        <View style={s.sectionHead}>
          <Text style={[type.h2, s.flex]} accessibilityRole="header">
            {title}
          </Text>
          {aside ? <Text style={type.small}>{aside}</Text> : null}
        </View>
      ) : null}
      <View style={{ gap }}>{children}</View>
    </View>
  );
}

const LEADER = ". ".repeat(80);

/** A timing-sheet row: label, dotted leader, value right-aligned in tabular figures. */
export function Ledger({ label, value, sub, strong = false }: { label: string; value: string; sub?: string; strong?: boolean }) {
  const s = useStyles();
  const { type } = useV2();
  return (
    <View style={s.ledger}>
      <View style={s.ledgerRow}>
        <Text style={[type.soft, s.ledgerLabel]}>{label}</Text>
        {/* One line of dots, clipped by its box (numberOfLines would add an ellipsis on web). */}
        <View style={s.leaderBox} accessible={false} importantForAccessibility="no-hide-descendants">
          <Text style={s.leader}>{LEADER}</Text>
        </View>
        <Text style={[type.num, strong && s.ledgerStrong]}>{value}</Text>
      </View>
      {sub ? <Text style={[type.small, s.ledgerSub]}>{sub}</Text> : null}
    </View>
  );
}

/** Thin rule between rows. */
export function Rule() {
  const s = useStyles();
  return <View style={s.rule} />;
}

/** Training zone as a five-step meter in ink ("Z3" fills three). The label says the same thing in words. */
export function ZoneMeter({ zone }: { zone: string | null }) {
  const s = useStyles();
  const { c } = useV2();
  if (!zone) return null;
  const n = Number(zone.trim().toUpperCase().replace(/^Z/, "").slice(0, 1));
  const level = Number.isFinite(n) ? Math.max(0, Math.min(5, n)) : 0;
  return (
    <View style={s.zone} accessible accessibilityLabel={`Zone ${level} of 5`}>
      <View style={s.zoneBars}>
        {[1, 2, 3, 4, 5].map((i) => (
          <View key={i} style={[s.zoneBar, { height: 4 + i * 2.4, backgroundColor: i <= level ? c.ink : c.rule }]} />
        ))}
      </View>
      <Text style={s.zoneText}>{zone.toUpperCase()}</Text>
    </View>
  );
}

// --- Controls -----------------------------------------------------------------------------------

/** A quiet text action (Settings, Show more). 44 px tall for the thumb. */
export function TextButton({ label, onPress }: { label: string; onPress: () => void }) {
  const s = useStyles();
  return (
    <Pressable onPress={onPress} accessibilityRole="button" hitSlop={4} style={({ pressed }) => [s.textButton, pressed && s.pressed]}>
      <Text style={s.textButtonText}>{label}</Text>
    </Pressable>
  );
}

type ButtonProps = {
  title: string;
  /** May return a promise: the button stays disabled until it settles, so a double tap sends one request. */
  onPress: () => void | Promise<unknown>;
  busy?: boolean;
  disabled?: boolean;
  /** Outlined, for anything that is not the page's main action. */
  secondary?: boolean;
};

export function Button({ title, onPress, busy = false, disabled = false, secondary = false }: ButtonProps) {
  const s = useStyles();
  const { c } = useV2();
  const [pending, setPending] = useState(false);
  const inFlight = useRef(false);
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
    <Pressable
      onPress={press}
      disabled={off}
      accessibilityRole="button"
      accessibilityState={{ disabled: off, busy: busy || pending }}
      style={({ pressed }) => [s.button, secondary ? s.buttonSecondary : s.buttonMain, off && s.buttonOff, pressed && !off && s.pressed]}
    >
      {busy || pending ? <ActivityIndicator color={secondary ? c.ink : c.onAccent} /> : null}
      <Text style={[s.buttonText, secondary && s.buttonTextSecondary]}>{title}</Text>
    </Pressable>
  );
}

type FieldProps = {
  label: string;
  value: string;
  onChangeText: (text: string) => void;
  kind?: "text" | "integer" | "decimal";
  unit?: string;
  placeholder?: string;
  hint?: string;
  error?: string;
  autoCapitalize?: "none" | "sentences" | "words" | "characters";
  keyboardType?: KeyboardTypeOptions;
};

export function Field({ label, value, onChangeText, kind = "text", unit, placeholder, hint, error, autoCapitalize, keyboardType }: FieldProps) {
  const s = useStyles();
  const { c, type } = useV2();
  const [focused, setFocused] = useState(false);
  const kb: KeyboardTypeOptions = keyboardType ?? (kind === "integer" ? "number-pad" : kind === "decimal" ? "decimal-pad" : "default");
  return (
    <View style={s.field}>
      <Text style={type.label}>{label}</Text>
      <View style={[s.inputBox, focused && s.inputFocus, !!error && s.inputError]}>
        <TextInput
          style={[s.input, Platform.OS === "web" && { outlineStyle: "solid", outlineWidth: 0 }]}
          underlineColorAndroid="transparent"
          value={value}
          onChangeText={onChangeText}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          keyboardType={kb}
          placeholder={placeholder}
          placeholderTextColor={c.placeholder}
          autoCapitalize={autoCapitalize ?? "none"}
          autoCorrect={false}
          accessibilityLabel={unit ? `${label} (${unit})` : label}
        />
        {unit ? <Text style={s.inputUnit}>{unit}</Text> : null}
      </View>
      {hint ? <Text style={type.small}>{hint}</Text> : null}
      {error ? <Text style={s.fieldError}>{`Error: ${error}`}</Text> : null}
    </View>
  );
}

/** Side by side, equal shares. */
export function Row({ children }: { children: React.ReactNode }) {
  const s = useStyles();
  return (
    <View style={s.row}>
      {React.Children.map(children, (ch) => (ch ? <View style={s.flex}>{ch}</View> : null))}
    </View>
  );
}

/**
 * One choice from {code, name}[]. Up to four short options: a ruled segmented bar. More, or long names:
 * wrapping chips. The selected option is inverted (ink fill) and bold, so it does not rely on colour.
 */
export function Choice({ label, options, value, onChange }: { label?: string; options: CodeName[]; value: string | null; onChange: (code: string) => void }) {
  const s = useStyles();
  const { type } = useV2();
  const segmented = options.length <= 4 && options.every((o) => o.name.length <= 14);
  return (
    <View style={s.field}>
      {label ? <Text style={type.label}>{label}</Text> : null}
      <View style={segmented ? s.segBar : s.chips}>
        {options.map((o, i) => {
          const on = o.code === value;
          return (
            <Pressable
              key={o.code}
              onPress={() => onChange(o.code)}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              style={({ pressed }) => [segmented ? [s.seg, i > 0 && s.segDivider] : s.chip, on && s.choiceOn, pressed && !on && s.choicePressed]}
            >
              <Text style={[s.choiceText, on && s.choiceTextOn]}>{o.name}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** One button per whole number from meta.recovery_range. Renders nothing until meta has loaded. */
export function Scale({ label, value, onChange }: { label: string; value: number | null; onChange: (n: number) => void }) {
  const s = useStyles();
  const { type } = useV2();
  const { meta } = useSession();
  if (!meta) return null;
  const [lo, hi] = meta.recovery_range;
  const options: number[] = [];
  for (let n = lo; n <= hi; n++) options.push(n);
  return (
    <View style={s.field}>
      <Text style={type.bodyStrong}>{label}</Text>
      <View style={s.segBar}>
        {options.map((n, i) => {
          const on = value !== null && n === value;
          return (
            <Pressable
              key={n}
              onPress={() => onChange(n)}
              accessibilityRole="radio"
              accessibilityLabel={`${label}: ${n}`}
              accessibilityState={{ checked: on }}
              style={({ pressed }) => [s.seg, i > 0 && s.segDivider, on && s.choiceOn, pressed && !on && s.choicePressed]}
            >
              <Text style={[s.choiceNum, on && s.choiceTextOn]}>{n}</Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={type.small}>{meta.recovery_scale}</Text>
    </View>
  );
}

/** A tick box with its label; the whole row is the target. A log sheet ticks things off. */
export function Check({ label, value, onChange, sub }: { label: string; value: boolean; onChange: (v: boolean) => void; sub?: string }) {
  const s = useStyles();
  const { type } = useV2();
  return (
    <Pressable
      onPress={() => onChange(!value)}
      accessibilityRole="checkbox"
      accessibilityState={{ checked: value }}
      style={({ pressed }) => [s.check, pressed && s.pressed]}
    >
      <View style={[s.box, value && s.boxOn]}>{value ? <Text style={s.tick}>✓</Text> : null}</View>
      <View style={s.flex}>
        <Text style={type.body}>{label}</Text>
        {sub ? <Text style={type.small}>{sub}</Text> : null}
      </View>
    </Pressable>
  );
}

// --- Notes and states ---------------------------------------------------------------------------

export type NoteKind = "info" | "warning" | "error" | "success";
const LEAD: Record<NoteKind, string> = { info: "Note", warning: "Warning", error: "Error", success: "Done" };

/** Info is plain text with a bold lead word; the other kinds get a tinted block. The lead word carries the meaning, not the colour. */
export function Note({ kind = "info", children }: { kind?: NoteKind; children: React.ReactNode }) {
  const s = useStyles();
  const { c, type } = useV2();
  const tone = { info: null, warning: [c.warnBg, c.warnInk], error: [c.errorBg, c.errorInk], success: [c.okBg, c.okInk] }[kind];
  const fg = tone ? tone[1] : c.ink2;
  return (
    <View style={[tone ? [s.noteBlock, { backgroundColor: tone[0] }] : null]} accessibilityRole={kind === "error" ? "alert" : undefined}>
      <Text style={[type.soft, { color: fg }]}>
        <Text style={s.noteLead}>{`${LEAD[kind]}: `}</Text>
        {children}
      </Text>
    </View>
  );
}

/** A spinner that says what it is waiting for. */
export function Loading({ what }: { what: string }) {
  const s = useStyles();
  const { c, type } = useV2();
  return (
    <View style={s.loading} accessibilityLiveRegion="polite">
      <ActivityIndicator color={c.ink} />
      <Text style={type.soft}>{`Loading ${what}…`}</Text>
    </View>
  );
}

/** No runner yet: the one action that fixes it. */
export function NoRunner() {
  const { type } = useV2();
  return (
    <Section>
      <Text style={type.body}>PACU needs a runner before it can predict or plan. Pick one or create one in Settings.</Text>
      <Button title="Choose a runner" onPress={() => router.navigate(V2.settings)} />
    </Section>
  );
}

export function ServerDown({ onRetry }: { onRetry: () => void }) {
  const s = useStyles();
  const { serverUrl } = useSession();
  return (
    <Section>
      <Note kind="error">{`Can't reach the PACU server at ${serverUrl}. Check that the laptop server is running and the phone is on its hotspot.`}</Note>
      <View style={s.buttonRow}>
        <View style={s.flex}>
          <Button title="Try again" secondary onPress={onRetry} />
        </View>
        <View style={s.flex}>
          <Button title="Server settings" secondary onPress={() => router.navigate(V2.settings)} />
        </View>
      </View>
    </Section>
  );
}

/** A failed load: ServerDown when unreachable (status 0), otherwise the server's own message. */
export function LoadError({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  if (error.status === 0) return <ServerDown onRetry={onRetry} />;
  return (
    <Section>
      <Note kind="error">{error.message}</Note>
      <Button title="Try again" secondary onPress={onRetry} />
    </Section>
  );
}

/** "Do the earlier step first" (a 409), with a button that opens that step. */
export function StepFirst({ message, step, href }: { message: string; step: string; href: (typeof V2)[keyof typeof V2] }) {
  return (
    <Section>
      <Note kind="warning">{message}</Note>
      <Button title={`Go to ${step}`} secondary onPress={() => router.navigate(href)} />
    </Section>
  );
}

// --- styles -------------------------------------------------------------------------------------

const useStyles = makeV2Styles(({ c, type }) => ({
  flex: { flex: 1, minWidth: 0 },
  pressed: { opacity: 0.7 },

  page: { flex: 1, backgroundColor: c.paper },
  pageContent: { paddingHorizontal: 20, paddingTop: space.l, paddingBottom: 56, gap: space.xxl },
  head: { gap: space.xs },
  headTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  wordmark: { fontFamily: font.black, fontSize: 17, letterSpacing: 0.4, color: c.ink },
  titleRow: { flexDirection: "row", alignItems: "baseline", gap: space.m, marginTop: space.m },
  step: { ...type.label, color: c.muted, fontVariant: ["tabular-nums"] },
  headRule: { height: 2, backgroundColor: c.ink, marginTop: space.s },

  section: { gap: space.m },
  sectionHead: { flexDirection: "row", alignItems: "baseline", gap: space.s, paddingBottom: space.s, borderBottomWidth: 1, borderBottomColor: c.ink },

  ledger: { gap: 2 },
  ledgerRow: { flexDirection: "row", alignItems: "flex-end", gap: space.xs },
  ledgerLabel: { flexShrink: 1 },
  leaderBox: { flex: 1, minWidth: 12, height: 16, overflow: "hidden", marginBottom: 3 },
  leader: { fontFamily: font.regular, fontSize: 13, lineHeight: 16, color: c.rule, letterSpacing: 1 },
  ledgerStrong: { fontFamily: font.bold, fontSize: 17 },
  ledgerSub: { textAlign: "right" },
  rule: { height: 1, backgroundColor: c.rule },

  zone: { flexDirection: "row", alignItems: "flex-end", gap: 6 },
  zoneBars: { flexDirection: "row", alignItems: "flex-end", gap: 2 },
  zoneBar: { width: 4, borderRadius: 1 },
  zoneText: { fontFamily: font.semi, fontSize: 12, lineHeight: 14, color: c.ink2, fontVariant: ["tabular-nums"] },

  textButton: { minHeight: 44, minWidth: 44, justifyContent: "center", paddingHorizontal: space.xs },
  textButtonText: { fontFamily: font.semi, fontSize: 15, color: c.ink, textDecorationLine: "underline" },

  button: { flexDirection: "row", gap: space.s, alignItems: "center", justifyContent: "center", borderRadius: radius.control, paddingHorizontal: 18, minHeight: 52 },
  buttonMain: { backgroundColor: c.accent },
  buttonSecondary: { borderWidth: 1.5, borderColor: c.ink },
  buttonOff: { opacity: 0.4 },
  buttonText: { fontFamily: font.bold, fontSize: 16, color: c.onAccent },
  buttonTextSecondary: { fontFamily: font.semi, color: c.ink },
  buttonRow: { flexDirection: "row", gap: space.s },

  field: { gap: 6 },
  inputBox: { flexDirection: "row", alignItems: "center", backgroundColor: c.surface, borderRadius: radius.control, borderWidth: 1, borderColor: c.controlBorder, paddingHorizontal: space.m },
  inputFocus: { borderColor: c.ink, borderWidth: 2, paddingHorizontal: space.m - 1 },
  inputError: { borderColor: c.errorInk, borderWidth: 2, paddingHorizontal: space.m - 1 },
  input: { flex: 1, minWidth: 0, minHeight: 46, paddingVertical: 10, fontFamily: font.medium, fontSize: 16, color: c.ink, fontVariant: ["tabular-nums"] },
  inputUnit: { fontFamily: font.regular, fontSize: 13, color: c.muted, marginLeft: space.s },
  fieldError: { fontFamily: font.semi, fontSize: 13, lineHeight: 18, color: c.errorInk },
  row: { flexDirection: "row", gap: space.m, alignItems: "flex-start" },

  segBar: { flexDirection: "row", borderWidth: 1, borderColor: c.ink, borderRadius: radius.control, overflow: "hidden" },
  seg: { flex: 1, minHeight: 46, alignItems: "center", justifyContent: "center", paddingHorizontal: 4, paddingVertical: space.s },
  segDivider: { borderLeftWidth: 1, borderLeftColor: c.ink },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: space.s },
  chip: { minHeight: 44, justifyContent: "center", paddingHorizontal: 14, borderRadius: radius.chip, borderWidth: 1, borderColor: c.ink },
  choiceOn: { backgroundColor: c.inverse },
  choicePressed: { backgroundColor: c.rule },
  choiceText: { fontFamily: font.medium, fontSize: 14, textAlign: "center", color: c.ink },
  choiceNum: { fontFamily: font.semi, fontSize: 16, color: c.ink, fontVariant: ["tabular-nums"] },
  choiceTextOn: { fontFamily: font.bold, color: c.onInverse },

  check: { flexDirection: "row", alignItems: "center", gap: space.m, minHeight: 48 },
  box: { width: 26, height: 26, borderRadius: radius.chip, borderWidth: 1.5, borderColor: c.ink, alignItems: "center", justifyContent: "center", backgroundColor: c.surface },
  boxOn: { backgroundColor: c.inverse },
  tick: { fontFamily: font.bold, fontSize: 16, lineHeight: 19, color: c.onInverse },

  noteBlock: { borderRadius: radius.control, paddingHorizontal: 14, paddingVertical: space.m },
  noteLead: { fontFamily: font.bold },
  loading: { flexDirection: "row", alignItems: "center", gap: space.m, paddingVertical: space.xl },
}));
