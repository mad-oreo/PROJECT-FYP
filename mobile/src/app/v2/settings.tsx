// Settings (timing-sheet layout): runner first (it changes most), then the server, the look and
// the way back to the classic layout. Same requests as the classic Settings (src/app/settings.tsx).
import { router } from "expo-router";
import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { ApiError, createRunner, health, listRunners, normalizeUrl } from "@/api";
import { useSession } from "@/session";
import { useLoad } from "@/useLoad";
import { font, makeV2Styles, space, useV2, V2Mode } from "@/v2/theme";
import { Button, Choice, Field, LoadError, Loading, Note, Page, Section } from "@/v2/ui";

const MODES = [
  { code: "light", name: "Light" },
  { code: "dark", name: "Dark" },
  { code: "system", name: "Phone setting" },
];

type Probe = { ok: boolean; text: string };

export default function V2Settings() {
  const s = useStyles();
  const { type, mode, setMode } = useV2();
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
      setProbe(h.ok ? { ok: true, text: `Connected to ${h.name} at ${normalizeUrl(url)}` } : { ok: false, text: "The server answered but says it is not OK." });
    } catch (e) {
      setProbe({ ok: false, text: e instanceof ApiError ? e.message : String(e) });
    }
  };
  const pick = (x: string) => {
    setSlug(x);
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
    <Page title="Settings" bare>
      <Section title="Runner" gap={0}>
        {runners.error ? <LoadError error={runners.error} onRetry={runners.reload} /> : null}
        {!runners.data && !runners.error ? <Loading what="runners" /> : null}
        {runners.data && runners.data.length === 0 ? <Note>No runners on this server yet. Create one below.</Note> : null}
        {runners.data?.map((r) => {
          const on = r.slug === slug;
          return (
            <Pressable
              key={r.slug}
              onPress={() => pick(r.slug)}
              accessibilityRole="radio"
              accessibilityState={{ checked: on }}
              style={({ pressed }) => [s.runner, pressed && s.pressed]}
            >
              <View style={[s.radio, on && s.radioOn]}>{on ? <View style={s.radioDot} /> : null}</View>
              <Text style={[type.body, s.flex, on && s.runnerOn]}>{r.name}</Text>
              {on ? <Text style={type.small}>selected</Text> : null}
            </Pressable>
          );
        })}
        <View style={s.after}>
          <Button title="Reload list" secondary onPress={runners.reload} busy={runners.loading} />
        </View>
      </Section>

      <Section title="New runner">
        <Field label="Name" value={newName} onChangeText={setNewName} autoCapitalize="words" placeholder="Runner's name" />
        {createError ? <Note kind="error">{createError}</Note> : null}
        <Button title="Create runner" secondary onPress={create} disabled={newName.trim().length === 0} />
      </Section>

      <Section title="Server">
        <Field label="PACU server address" value={url} onChangeText={setUrl} keyboardType="url" placeholder="http://192.168.137.1:8000" />
        <View style={s.buttons}>
          <View style={s.flex}>
            <Button title="Save address" secondary onPress={save} disabled={saved} />
          </View>
          <View style={s.flex}>
            <Button title="Test connection" secondary onPress={test} />
          </View>
        </View>
        {probe ? <Note kind={probe.ok ? "success" : "error"}>{probe.text}</Note> : null}
        {!saved ? <Note>The address above is not saved yet.</Note> : null}
      </Section>

      <Section title="Appearance">
        <Choice options={MODES} value={mode} onChange={(m) => setMode(m as V2Mode)} />
      </Section>

      <Section title="Layout">
        <Text style={type.soft}>You are using the timing-sheet layout. The classic layout uses the same runner and server.</Text>
        <Button title="Switch to the classic layout" secondary onPress={() => router.replace("/")} />
      </Section>
    </Page>
  );
}

const useStyles = makeV2Styles(({ c }) => ({
  flex: { flex: 1, minWidth: 0 },
  pressed: { opacity: 0.7 },
  runner: { flexDirection: "row", alignItems: "center", gap: space.m, minHeight: 52, borderBottomWidth: 1, borderBottomColor: c.rule },
  runnerOn: { fontFamily: font.bold },
  radio: { width: 22, height: 22, borderRadius: 11, borderWidth: 1.5, borderColor: c.ink, alignItems: "center", justifyContent: "center" },
  radioOn: { borderWidth: 2 },
  radioDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: c.ink },
  after: { paddingTop: space.l },
  buttons: { flexDirection: "row", gap: space.s },
}));
