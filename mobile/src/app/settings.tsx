// Settings: which server to talk to, and which runner (or a new one).
import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { ApiError, createRunner, health, listRunners, normalizeUrl } from "@/api";
import { useSession } from "@/session";
import { useLoad } from "@/useLoad";
import { Card, ErrorNotice, Field, Notice, PrimaryButton, Screen, colors } from "@/ui";

type Probe = { ok: true; text: string } | { ok: false; text: string };

export default function Settings() {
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
      <Card title="Server">
        <Field label="PACU server address" value={url} onChangeText={setUrl} keyboardType="url" placeholder="http://192.168.137.1:8000" />
        <View style={{ flexDirection: "row", flexWrap: "wrap", gap: 8 }}>
          <PrimaryButton title="Save address" onPress={save} disabled={saved} />
          <PrimaryButton title="Test connection" secondary onPress={test} />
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
              style={{
                borderWidth: 1,
                borderColor: on ? colors.primary : colors.border,
                backgroundColor: on ? colors.infoBg : "#fff",
                borderRadius: 8,
                padding: 12,
              }}
            >
              <Text style={{ fontSize: 16, color: colors.text, fontWeight: on ? "700" : "400" }}>{on ? `${r.name} (selected)` : r.name}</Text>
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
