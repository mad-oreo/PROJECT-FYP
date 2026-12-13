// Log: Day mode (one run at a time) or Week mode (the whole week and the check-in). Opens on the mode chosen in Settings.
import React from "react";

import { getToday } from "@/api";
import { DayLog } from "@/DayLog";
import { useLogMode, useSession } from "@/session";
import type { CodeName } from "@/types";
import { Card, Choice, ErrorNotice, Loading, Notice, Screen, StepFirst } from "@/ui";
import { useLoad } from "@/useLoad";
import { WeekForm } from "@/WeekForm";

const MODES: CodeName[] = [
  { code: "day", name: "Day" },
  { code: "week", name: "Week" },
];

export default function LogTab() {
  const { slug } = useSession();
  const [mode, setMode] = useLogMode();
  const { data: today, error, reload } = useLoad(getToday);

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (error && !today) {
    body = error.status === 409 ? <StepFirst message={error.message} hint="Build your plan first: Settings, then Rebuild plan." /> : <ErrorNotice error={error} onRetry={reload} />;
  } else if (!today) {
    body = <Loading />;
  } else if (today.status === "paused") {
    body = (
      <>
        <Notice>Day logging is off while your plan is paused. Use the steps below.</Notice>
        <WeekForm />
      </>
    );
  } else if (today.status === "finished") {
    body = (
      <Card>
        <Notice kind="success">{today.message ?? "Race week is done."}</Notice>
      </Card>
    );
  } else {
    body = (
      <>
        <Choice options={MODES} value={mode} onChange={(c) => setMode(c === "week" ? "week" : "day")} />
        {today.replan_note ? <Notice>{today.replan_note}</Notice> : null}
        {mode === "day" ? <DayLog today={today} /> : <WeekForm prefillSaved />}
      </>
    );
  }

  return (
    <Screen eyebrow="Log" title={mode === "week" && today?.status === "active" ? "Log your week" : "Log a run"}>
      {body}
    </Screen>
  );
}
