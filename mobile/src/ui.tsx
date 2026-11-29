// Plain building blocks for the tabs. No theme work: readable defaults only.
import { router } from "expo-router";
import React, { useRef, useState } from "react";
import {
  ActivityIndicator,
  KeyboardTypeOptions,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleProp,
  StyleSheet,
  Text,
  TextInput,
  View,
  ViewStyle,
} from "react-native";

import { ApiError } from "./api";
import { fmtDate } from "./format";
import { useSession } from "./session";
import type { CodeName } from "./types";

export const colors = {
  bg: "#f4f5f7",
  card: "#ffffff",
  text: "#1a1d21",
  muted: "#5f6670",
  border: "#d5d9df",
  primary: "#1f5fbf",
  primaryText: "#ffffff",
  disabled: "#9bb3d8",
  infoBg: "#e8f0fb",
  infoText: "#17407f",
  warnBg: "#fff4d6",
  warnText: "#6b4a00",
  errorBg: "#fde8e8",
  errorText: "#8a1c1c",
  okBg: "#e3f4e6",
  okText: "#1e5a2b",
};

// --- Screen -------------------------------------------------------------------------------------

type ScreenProps = {
  children: React.ReactNode;
  /** Pull-to-refresh: pass both to enable it. */
  onRefresh?: () => void;
  refreshing?: boolean;
};

/** Scroll container with a header: runner name and demo-clock date. */
export function Screen({ children, onRefresh, refreshing = false }: ScreenProps) {
  const { runner, slug } = useSession();
  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.screenContent}
      keyboardShouldPersistTaps="handled"
      refreshControl={onRefresh ? <RefreshControl refreshing={refreshing} onRefresh={onRefresh} /> : undefined}
    >
      <View style={styles.header}>
        <Text style={styles.headerName}>{runner ? runner.name : slug ? slug : "No runner selected"}</Text>
        {runner?.today ? <Text style={styles.headerDate}>Demo clock: {fmtDate(runner.today)}</Text> : null}
        {!slug ? (
          <Pressable accessibilityRole="link" onPress={() => router.navigate("/settings")}>
            <Text style={styles.link}>Pick or create a runner in Settings</Text>
          </Pressable>
        ) : null}
      </View>
      {children}
    </ScrollView>
  );
}

// --- Card ---------------------------------------------------------------------------------------

export function Card({ title, children, style }: { title?: string; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  return (
    <View style={[styles.card, style]}>
      {title ? <Text style={styles.cardTitle}>{title}</Text> : null}
      {children}
    </View>
  );
}

// --- Field --------------------------------------------------------------------------------------

type FieldProps = {
  label: string;
  value: string;
  onChangeText: (text: string) => void;
  /** text (default), integer (whole numbers) or decimal. The value is always a string; the caller parses it. */
  kind?: "text" | "integer" | "decimal";
  placeholder?: string;
  hint?: string;
  error?: string;
  editable?: boolean;
  autoCapitalize?: "none" | "sentences" | "words" | "characters";
  keyboardType?: KeyboardTypeOptions; // overrides `kind` (for example "url")
};

export function Field({ label, value, onChangeText, kind = "text", placeholder, hint, error, editable = true, autoCapitalize, keyboardType }: FieldProps) {
  const kb: KeyboardTypeOptions = keyboardType ?? (kind === "integer" ? "number-pad" : kind === "decimal" ? "decimal-pad" : "default");
  return (
    <View style={styles.field}>
      <Text style={styles.label}>{label}</Text>
      <TextInput
        style={[styles.input, !editable && styles.inputOff, !!error && styles.inputError]}
        value={value}
        onChangeText={onChangeText}
        keyboardType={kb}
        placeholder={placeholder}
        placeholderTextColor={colors.muted}
        editable={editable}
        autoCapitalize={autoCapitalize ?? "none"}
        autoCorrect={false}
        accessibilityLabel={label}
      />
      {hint ? <Text style={styles.hint}>{hint}</Text> : null}
      {error ? <Text style={styles.fieldError}>{error}</Text> : null}
    </View>
  );
}

// --- Choice -------------------------------------------------------------------------------------

type ChoiceProps = {
  label?: string;
  options: CodeName[];
  value: string | null;
  onChange: (code: string) => void;
};

/** Segmented buttons over {code, name}[] (distances, presets; map plain string lists to code = name). */
export function Choice({ label, options, value, onChange }: ChoiceProps) {
  return (
    <View style={styles.field}>
      {label ? <Text style={styles.label}>{label}</Text> : null}
      <View style={styles.segRow}>
        {options.map((o) => {
          const on = o.code === value;
          return (
            <Pressable
              key={o.code}
              onPress={() => onChange(o.code)}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              style={[styles.seg, on && styles.segOn]}
            >
              <Text style={[styles.segText, on && styles.segTextOn]}>{o.name}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

// --- Scale --------------------------------------------------------------------------------------

/** One button per whole number from meta.recovery_range (low to high). Renders nothing until meta has loaded. */
export function Scale({ label, value, onChange }: { label?: string; value: number | null; onChange: (n: number) => void }) {
  const { meta } = useSession();
  if (!meta) return null;
  const [lo, hi] = meta.recovery_range;
  const options: CodeName[] = [];
  for (let n = lo; n <= hi; n++) options.push({ code: String(n), name: String(n) });
  return (
    <View style={styles.field}>
      {label ? <Text style={styles.label}>{label}</Text> : null}
      <View style={styles.segRow}>
        {options.map((o) => {
          const on = value !== null && Number(o.code) === value;
          return (
            <Pressable
              key={o.code}
              onPress={() => onChange(Number(o.code))}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              style={[styles.seg, styles.segNum, on && styles.segOn]}
            >
              <Text style={[styles.segText, on && styles.segTextOn]}>{o.name}</Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={styles.hint}>{meta.recovery_scale}</Text>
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
};

export function PrimaryButton({ title, onPress, busy = false, disabled = false, secondary = false }: ButtonProps) {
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
    <Pressable
      onPress={press}
      disabled={off}
      accessibilityRole="button"
      accessibilityState={{ disabled: off, busy: busy || pending }}
      style={[styles.button, secondary && styles.buttonSecondary, off && (secondary ? styles.buttonSecondaryOff : styles.buttonOff)]}
    >
      {busy || pending ? <ActivityIndicator color={secondary ? colors.primary : colors.primaryText} /> : null}
      <Text style={[styles.buttonText, secondary && styles.buttonTextSecondary]}>{title}</Text>
    </Pressable>
  );
}

// --- Notice -------------------------------------------------------------------------------------

export type NoticeKind = "info" | "warning" | "error" | "success";

export function Notice({ kind = "info", children }: { kind?: NoticeKind; children: React.ReactNode }) {
  const s = noticeStyles[kind];
  return (
    <View style={[styles.notice, { backgroundColor: s.bg }]} accessibilityRole={kind === "error" ? "alert" : undefined}>
      <Text style={{ color: s.fg, fontSize: 14, lineHeight: 20 }}>{children}</Text>
    </View>
  );
}

const noticeStyles: Record<NoticeKind, { bg: string; fg: string }> = {
  info: { bg: colors.infoBg, fg: colors.infoText },
  warning: { bg: colors.warnBg, fg: colors.warnText },
  error: { bg: colors.errorBg, fg: colors.errorText },
  success: { bg: colors.okBg, fg: colors.okText },
};

// --- ServerDown / ErrorNotice -------------------------------------------------------------------

export function ServerDown({ onRetry }: { onRetry: () => void }) {
  const { serverUrl } = useSession();
  return (
    <Card>
      <Notice kind="error">{`Can't reach the PACU server at ${serverUrl}`}</Notice>
      <View style={styles.row}>
        <PrimaryButton title="Retry" onPress={onRetry} />
        <PrimaryButton title="Open settings" secondary onPress={() => router.navigate("/settings")} />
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

// --- styles -------------------------------------------------------------------------------------

const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  screenContent: { padding: 16, gap: 12 },
  header: { gap: 2 },
  headerName: { fontSize: 20, fontWeight: "700", color: colors.text },
  headerDate: { fontSize: 14, color: colors.muted },
  link: { fontSize: 14, color: colors.primary, textDecorationLine: "underline", paddingVertical: 4 },
  card: { backgroundColor: colors.card, borderRadius: 10, borderWidth: 1, borderColor: colors.border, padding: 14, gap: 10 },
  cardTitle: { fontSize: 16, fontWeight: "700", color: colors.text },
  field: { gap: 4 },
  label: { fontSize: 14, fontWeight: "600", color: colors.text },
  input: { borderWidth: 1, borderColor: colors.border, borderRadius: 8, paddingHorizontal: 10, paddingVertical: 8, fontSize: 16, color: colors.text, backgroundColor: "#fff" },
  inputOff: { backgroundColor: colors.bg, color: colors.muted },
  inputError: { borderColor: colors.errorText },
  hint: { fontSize: 12, color: colors.muted },
  fieldError: { fontSize: 12, color: colors.errorText },
  segRow: { flexDirection: "row", flexWrap: "wrap", gap: 6 },
  seg: { borderWidth: 1, borderColor: colors.border, borderRadius: 8, paddingHorizontal: 12, paddingVertical: 8, backgroundColor: "#fff" },
  segNum: { minWidth: 44, alignItems: "center" },
  segOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  segText: { fontSize: 14, color: colors.text },
  segTextOn: { color: colors.primaryText, fontWeight: "600" },
  button: { flexDirection: "row", gap: 8, alignItems: "center", justifyContent: "center", backgroundColor: colors.primary, borderRadius: 8, paddingHorizontal: 16, paddingVertical: 12 },
  buttonOff: { backgroundColor: colors.disabled },
  buttonSecondary: { backgroundColor: "#fff", borderWidth: 1, borderColor: colors.primary },
  buttonSecondaryOff: { borderColor: colors.disabled },
  buttonText: { color: colors.primaryText, fontSize: 16, fontWeight: "600" },
  buttonTextSecondary: { color: colors.primary },
  notice: { borderRadius: 8, padding: 10 },
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
});
