import { router } from "expo-router";
import { useState } from "react";
import { Text } from "react-native";

import { ApiError, getToday, health, nextDay, normalizeUrl } from "@/api";
import { fmtDate } from "@/format";
import { useSession } from "@/session";
import { useTheme } from "@/theme";
import { Card, Field, Notice, PrimaryButton, Screen, ToggleRow } from "@/ui";
import { useLoad } from "@/useLoad";

type Probe = { ok: boolean; text: string };

export default function DeveloperSettings() {
  const { slug, serverUrl } = useSession();
  return <DeveloperOptions key={[serverUrl, slug].join("|")} />;
}

function DeveloperOptions() {
  const { type } = useTheme();
  const { serverUrl, setServerUrl, slug, bump, reloadMeta, runner, demoPresets, setDemoPresets } = useSession();
  const [clockNote, setClockNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [url, setUrl] = useState(serverUrl);
  const [probe, setProbe] = useState<Probe | null>(null);
  const today = useLoad(getToday); // only for next_day_warning; a runner with no plan gets a 409, ignored here
  const [confirmNext, setConfirmNext] = useState(false);
  const nextDayWarning = today.data?.next_day_warning ?? null;

  const saved = normalizeUrl(url) === serverUrl;

  /** A day that would start a training break (R2) is moved only after the runner confirms. */
  const askNextDay = () => {
    setClockNote(null);
    if (nextDayWarning) setConfirmNext(true);
    else void advanceDay();
  };

  const advanceDay = async () => {
    if (!slug) return;
    setConfirmNext(false);
    setClockNote(null);
    try {
      const t = await nextDay(slug);
      setClockNote({ ok: true, text: `Today is now ${fmtDate(t.today)}.` });
      bump();
    } catch (e) {
      setClockNote({ ok: false, text: e instanceof ApiError ? e.message : String(e) });
    }
  };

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

  return (
    <Screen>
      {runner?.today ? (
        <Card title="Demo clock">
          <Text style={type.body}>{`Today in the app: ${fmtDate(runner.today)}`}</Text>
          <Text style={type.small}>This date controls which runs you can log in the demo.</Text>
          <PrimaryButton title="Next day" secondary onPress={askNextDay} />
          {confirmNext && nextDayWarning ? (
            <>
              <Notice kind="warning">{nextDayWarning}</Notice>
              <PrimaryButton title="Yes, move to the next day" secondary onPress={advanceDay} />
            </>
          ) : null}
          {clockNote ? <Notice kind={clockNote.ok ? "success" : "warning"}>{clockNote.text}</Notice> : null}
        </Card>
      ) : null}

      <Card title="Weekly log">
        <ToggleRow label="Show demo presets" value={demoPresets} onValueChange={setDemoPresets} />
        <Text style={type.small}>Enables quick fill for the current app session. A selected preset stays visible until you switch back to manual entry.</Text>
      </Card>

      {/* The timing-sheet layout (/v2), kept side by side for comparison. Same runner and server. */}
      <Card title="Layout">
        <PrimaryButton title="Try the new layout" secondary onPress={() => router.replace("/v2")} />
      </Card>

      <Card title="Server">
        <Field label="PACU server address" value={url} onChangeText={setUrl} keyboardType="url" placeholder="http://192.168.137.1:8000" />
        <PrimaryButton title="Save address" onPress={save} disabled={saved} />
        <PrimaryButton title="Test connection" secondary onPress={test} />
        {probe ? <Notice kind={probe.ok ? "success" : "error"}>{probe.text}</Notice> : null}
        {!saved ? <Notice kind="info">The address above is not saved yet.</Notice> : null}
      </Card>

    </Screen>
  );
}
