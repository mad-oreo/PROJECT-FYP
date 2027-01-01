// Settings: heat advice, the Log tab's opening mode, redo the first-open steps, the demo clock, and which server and runner.
import { router } from "expo-router";
import { useEffect, useState } from "react";
import { Pressable, Text, View } from "react-native";

import { ApiError, createRunner, getToday, health, listRunners, nextDay, normalizeUrl, putHeat } from "@/api";
import { fmtDate } from "@/format";
import { RunnerGuide } from "@/RunnerGuide";
import { useMotion } from "@/motion";
import { HeatForm } from "@/HeatForm";
import { LogMode, useLogMode, useSession } from "@/session";
import { useLoad } from "@/useLoad";
import { fonts, makeStyles, radius, ThemeMode, useTheme } from "@/theme";
import { Card, Choice, ErrorNotice, Field, Notice, PrimaryButton, Screen, ToggleRow } from "@/ui";

const LOG_MODES = [
  { code: "day", name: "Each day" },
  { code: "week", name: "Whole week" },
];

const MODES = [
  { code: "light", name: "Light" },
  { code: "dark", name: "Dark" },
  { code: "system", name: "Phone setting" },
];

type Probe = { ok: true; text: string } | { ok: false; text: string };

export default function Settings() {
  const styles = useStyles();
  const { reduced, setReduced, system } = useMotion();
  const { mode, setMode, type } = useTheme();
  const { serverUrl, setServerUrl, slug, setSlug, bump, reloadMeta, runner } = useSession();
  const [logMode, setLogMode] = useLogMode();
  const [heatOn, setHeatOn] = useState(false);
  const [heatError, setHeatError] = useState<string | null>(null);
  const [clockNote, setClockNote] = useState<{ ok: boolean; text: string } | null>(null);
  const [url, setUrl] = useState(serverUrl);
  const [probe, setProbe] = useState<Probe | null>(null);
  const [newName, setNewName] = useState("");
  const [createError, setCreateError] = useState<string | null>(null);
  const runners = useLoad(() => listRunners(), false);
  const today = useLoad(getToday); // only for next_day_warning; a runner with no plan gets a 409, ignored here
  const [confirmNext, setConfirmNext] = useState(false);
  const nextDayWarning = today.data?.next_day_warning ?? null;
  useEffect(() => setConfirmNext(false), [slug]);

  const saved = normalizeUrl(url) === serverUrl;

  // The switch follows the saved runner (city on file = on); turning it on only opens the fields.
  const serverHeatOn = runner?.heat_on ?? false;
  useEffect(() => setHeatOn(serverHeatOn), [serverHeatOn, slug]);

  const switchHeat = async (on: boolean) => {
    setHeatOn(on);
    setHeatError(null);
    if (on || !slug) return;
    try {
      await putHeat(slug, { city: null });
      bump();
    } catch (e) {
      setHeatOn(true);
      setHeatError(e instanceof ApiError ? e.message : String(e));
    }
  };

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
      <RunnerGuide replay />
      <Card title="Heat advice">
        <ToggleRow label="Heat advice on" value={heatOn} onValueChange={switchHeat} />
        <Text style={type.small}>Shows the heat for each run, slower paces when it is hot and a cooler time to start. It never changes your plan.</Text>
        {heatError ? <Notice kind="warning">{heatError}</Notice> : null}
        {heatOn && slug ? <HeatForm key={`${slug}|${runner?.home_city ?? ""}|${runner?.usual_run_time ?? ""}`} slug={slug} initialCity={runner?.home_city} initialTime={runner?.usual_run_time} saveTitle="Save heat settings" secondary /> : null}
        {!slug ? <Notice>Pick or create a runner below first.</Notice> : null}
      </Card>

      <Card title="Log tab opens on">
        <Choice options={LOG_MODES} value={logMode} onChange={(c) => setLogMode(c as LogMode)} />
      </Card>

      <Card title="Your setup (first-run steps)">
        <PrimaryButton title="Redo prediction" secondary onPress={() => router.push("/onboarding/predict")} disabled={!slug} />
        <PrimaryButton title="Rebuild plan" secondary onPress={() => router.push("/onboarding/setup")} disabled={!slug} />
        <Notice kind="warning">Rebuilding starts a new plan from week 1. If you have logged runs, you are asked to confirm first.</Notice>
      </Card>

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

      <Card title="Appearance">
        <Choice options={MODES} value={mode} onChange={(c) => setMode(c as ThemeMode)} />
        {system ? <Text style={type.small}>Reduce Motion is on in your device settings.</Text> : (
          <ToggleRow label="Reduce motion" value={reduced} onValueChange={setReduced} />
        )}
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
