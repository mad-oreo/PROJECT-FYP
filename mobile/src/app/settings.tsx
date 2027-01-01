import { router } from "expo-router";
import { useState } from "react";
import { Text } from "react-native";

import { ApiError, putHeat } from "@/api";
import { RunnerGuide } from "@/RunnerGuide";
import { useMotion } from "@/motion";
import { HeatForm } from "@/HeatForm";
import { CreateProfile, ProfileList } from "@/Profiles";
import { LogMode, useLogMode, useSession } from "@/session";
import { ThemeMode, useTheme } from "@/theme";
import { Card, Choice, Notice, PrimaryButton, Screen, ToggleRow } from "@/ui";

const LOG_MODES = [
  { code: "day", name: "Each day" },
  { code: "week", name: "Whole week" },
];

const MODES = [
  { code: "light", name: "Light" },
  { code: "dark", name: "Dark" },
  { code: "system", name: "Phone setting" },
];

export default function Settings() {
  const { reduced, setReduced, system } = useMotion();
  const { mode, setMode, type } = useTheme();
  const { slug, runner } = useSession();
  const [logMode, setLogMode] = useLogMode();
  return (
    <Screen>
      <RunnerGuide replay />
      <ProfileList />
      <CreateProfile />
      {slug && runner ? <HeatSettings key={[slug, runner.heat_on].join("|")} /> : null}

      <Card title="Log tab opens on">
        <Choice options={LOG_MODES} value={logMode} onChange={(c) => setLogMode(c as LogMode)} />
      </Card>

      <Card title="Training plan">
        <PrimaryButton title="Redo prediction" secondary onPress={() => router.push("/onboarding/predict")} disabled={!slug} />
        <PrimaryButton title="Rebuild plan" secondary onPress={() => router.push("/onboarding/setup")} disabled={!slug} />
        <Notice kind="warning">Rebuilding starts a new plan from week 1. If you have logged runs, you are asked to confirm first.</Notice>
      </Card>

      <Card title="Appearance">
        <Choice options={MODES} value={mode} onChange={(c) => setMode(c as ThemeMode)} />
        {system ? <Text style={type.small}>Reduce Motion is on in your device settings.</Text> : (
          <ToggleRow label="Reduce motion" value={reduced} onValueChange={setReduced} />
        )}
      </Card>

      <PrimaryButton title="Developer settings" secondary onPress={() => router.push("/developer")} />
    </Screen>
  );
}

function HeatSettings() {
  const { type } = useTheme();
  const { slug, runner, bump } = useSession();
  const [heatOn, setHeatOn] = useState(runner?.heat_on ?? false);
  const [heatError, setHeatError] = useState<string | null>(null);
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

  return (
    <Card title="Heat advice">
        <ToggleRow label="Heat advice on" value={heatOn} onValueChange={switchHeat} />
        <Text style={type.small}>Shows the heat for each run, slower paces when it is hot and a cooler time to start. It never changes your plan.</Text>
        {heatError ? <Notice kind="warning">{heatError}</Notice> : null}
        {heatOn && slug ? <HeatForm key={`${slug}|${runner?.home_city ?? ""}|${runner?.usual_run_time ?? ""}`} slug={slug} initialCity={runner?.home_city} initialTime={runner?.usual_run_time} saveTitle="Save heat settings" secondary /> : null}
    </Card>
  );
}
