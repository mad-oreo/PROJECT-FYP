// Settings: which server to talk to, and which runner (or a new one).
import { router } from "expo-router";
import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { ApiError, createRunner, health, listRunners, normalizeUrl } from "@/api";
import { useSession } from "@/session";
import { useLoad } from "@/useLoad";
import { fonts, makeStyles, radius, ThemeMode, useTheme } from "@/theme";
import { Card, Choice, ErrorNotice, Field, Notice, PrimaryButton, Screen } from "@/ui";

const MODES = [
  { code: "light", name: "Light" },
  { code: "dark", name: "Dark" },
  { code: "system", name: "Phone setting" },
];

type Probe = { ok: true; text: string } | { ok: false; text: string };

export default function Settings() {
  const styles = useStyles();
  const { mode, setMode } = useTheme();
  const { serverUrl, setServerUrl, slug, setSlug, bump, reloadMeta } = useSession();
  const [url, setUrl] = useState(serverUrl);
  const [probe, setProbe] = useState<Probe | null>(null);
  const [newName, setNewName] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const runners = useLoad(() => listRunners(), false);

  const saved = normalizeUrl(url) === serverUrl;

  const save = () => {
    setServerUrl(url);
    setUrl(normalizeUrl(url) || serverUrl);
    setProbe(null);
    reloadMeta();
    bump();
  };

  const test = async () => {
    setProbe(null);
    try {
      const h = await health(url);
      setProbe(h.ok ? { ok: true, text: `OK: connected to ${h.name} at ${normalizeUrl(url)}` } : { ok: false, text: "The server answered but says it is not OK." });
    } catch (e) {
      setProbe({ ok: false, text: e instanceof ApiError ? e.message : String(e) });
    }
  };

  const pick = (s: string) => {
    setSlug(s);
    bump();
  };

  const create = async () => {
    setCreateError(null);
    try {
      const r = await createRunner(newName);
      setNewName("");
      setSlug(r.slug);
      bump();
      runners.reload();
    } catch (e) {
      setCreateError(e instanceof ApiError ? e.message : String(e));
    }
  };

  return (
    <Screen>
      <Card title="Appearance">
        <Choice options={MODES} value={mode} onChange={(c) => setMode(c as ThemeMode)} />
      </Card>

      {/* The timing-sheet layout (/v2), kept side by side for comparison. Same runner and server. */}
      <Card title="Layout">
        <PrimaryButton title="Try the new layout" secondary onPress={() => router.replace("/v2")} />
      </Card>

      <Card title="Server">
        <Field label="PACU server address" value={url} onChangeText={setUrl} keyboardType="url" placeholder="http://192.168.137.1:8000" />
        <View style={styles.buttons}>
          <View style={styles.flex}>
            <PrimaryButton title="Save address" onPress={save} disabled={saved} />
          </View>
          <View style={styles.flex}>
            <PrimaryButton title="Test connection" secondary onPress={test} />
          </View>
        </View>
        {probe ? <Notice kind={probe.ok ? "success" : "error"}>{probe.text}</Notice> : null}
        {!saved ? <Notice kind="info">The address above is not saved yet.</Notice> : null}
      </Card>

      <Card title="Runner">
        {runners.error ? <ErrorNotice error={runners.error} onRetry={runners.reload} /> : null}
        {runners.data && runners.data.length === 0 ? <Notice kind="info">No runners yet. Create one below.</Notice> : null}
        {runners.data?.map((r) => {
          const on = r.slug === slug;
          return (
            <Pressable
              key={r.slug}
              onPress={() => pick(r.slug)}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              style={[styles.runner, on && styles.runnerOn]}
            >
              <View style={[styles.radio, on && styles.radioOn]}>{on ? <View style={styles.radioDot} /> : null}</View>
              <Text style={styles.runnerName}>{on ? `${r.name} (selected)` : r.name}</Text>
            </Pressable>
          );
        })}
        <PrimaryButton title="Reload list" secondary onPress={runners.reload} busy={runners.loading} />
      </Card>

      <Card title="New runner">
        <Field label="Name" value={newName} onChangeText={setNewName} autoCapitalize="words" placeholder="For example Aina" />
        {createError ? <Notice kind="error">{createError}</Notice> : null}
        <PrimaryButton title="Create" onPress={create} disabled={newName.trim().length === 0} />
      </Card>
    </Screen>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  flex: { flex: 1 },
  buttons: { flexDirection: "row", gap: 10 },
  runner: { flexDirection: "row", alignItems: "center", gap: 12, minHeight: 52, paddingHorizontal: 14, borderRadius: radius.control, backgroundColor: palette.control, borderWidth: 1.5, borderColor: "transparent" },
  runnerOn: { backgroundColor: palette.tintSoft, borderColor: palette.tintBorder },
  radio: { width: 20, height: 20, borderRadius: 10, borderWidth: 2, borderColor: palette.faint, alignItems: "center", justifyContent: "center" },
  radioOn: { borderColor: palette.red },
  radioDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: palette.red },
  runnerName: { flex: 1, fontFamily: fonts.heading, fontSize: 15, color: palette.ink },
}));
