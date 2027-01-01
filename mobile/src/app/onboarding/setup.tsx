import { recoveryHelp, setupHelp } from "@/setupHelp";
import { TimerField } from "@/TimerField";
import { Reveal } from "@/motion";
// Onboarding step 2, Setup: the plan form (Streamlit page 2). The phone sends the answers and shows the
// server's reply; every check and every rule is the engine's. Defaults come from GET /setup
// (the saved prediction) and GET /meta.
import { router } from "expo-router";
import { CalendarField } from "@/CalendarField";
import { FormSteps } from "@/FormSteps";
import React, { useRef, useState } from "react";
import { ScrollViewInstance, Text } from "react-native";

import { ApiError, getSetup, postPlan } from "@/api";
import { useTheme } from "@/theme";
import { Card, Choice, ErrorNotice, Field, Loading, Notice, PrimaryButton, Scale, Screen, ServerDown, StepFirst, ToggleRow } from "@/ui";
import { useLoad } from "@/useLoad";
import { useSession } from "@/session";
import type { CodeName, Meta, PlanBody, PlanBuildResult, SetupDefaults } from "@/types";

/** Target race pre-selected, as in Streamlit: the marathon (code "M" in meta.distances). */
const DEFAULT_TARGET_CODE = "M";
/** Choice code of "the long run is on the race weekday" (sent as long_run_weekday = null). */
const RACE_WEEKDAY_CODE = "race";
const RACE_WEEKDAY_NAME = "Same weekday as the race";

/** Blank text gives null, unreadable text NaN, otherwise the number (a comma counts as the decimal point). */
function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}

// --- page ---------------------------------------------------------------------------------------

export default function SetupScreen() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, reload } = useLoad(getSetup);

  const scroll = useRef<ScrollViewInstance>(null);
  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (metaError && !meta) {
    body = <ErrorNotice error={metaError} onRetry={reloadMeta} />;
  } else if (error && !data) {
    // 409 "Do 1 · Prediction first." is a prompt for the earlier step, not a failure.
    body =
      error.status === 409 ? (
        <StepFirst message={error.message} hint="Predict your race times first." />
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!meta || !data) {
    body = <Loading />;
  } else {
    // A new runner, server or set of defaults (a new prediction) remounts the form with fresh defaults.
    const formKey = [serverUrl, slug, data.easy_pace_hint, data.start_date, data.race_date, data.current_weekly_km].join("|");
    body = <SetupForm scrollTop={() => scroll.current?.scrollTo({ y: 0, animated: false })} key={formKey} slug={slug} meta={meta} defaults={data} />;
  }
  return (
    <Screen scrollRef={scroll} eyebrow="Training plan" title="Set up your plan">
      {body}
    </Screen>
  );
}

// --- form ---------------------------------------------------------------------------------------

function SetupForm({ slug, meta, defaults, scrollTop }: { scrollTop: () => void; slug: string; meta: Meta; defaults: SetupDefaults }) {
  const { type } = useTheme();
  const { bump } = useSession();
  const [page, setPage] = useState(0);
  const [target, setTarget] = useState(DEFAULT_TARGET_CODE);
  const [easy, setEasy] = useState(defaults.easy_pace_hint);
  const [start, setStart] = useState(defaults.start_date);
  const [race, setRace] = useState(defaults.race_date);
  const [km, setKm] = useState(String(defaults.current_weekly_km));
  const [longDay, setLongDay] = useState(RACE_WEEKDAY_CODE);
  const [maxHr, setMaxHr] = useState("");
  const [injured, setInjured] = useState(false);
  const [answers, setAnswers] = useState<number[]>(() => meta.recovery_questions.map(() => meta.default_recovery_answer));
  const [replace, setReplace] = useState(false);
  const [tried, setTried] = useState(false);
  const [submitError, setSubmitError] = useState<ApiError | null>(null);
  const [outcome, setOutcome] = useState<PlanBuildResult | null>(null);

  const dayOptions: CodeName[] = [
    { code: RACE_WEEKDAY_CODE, name: RACE_WEEKDAY_NAME },
    ...meta.weekdays.map((d, i) => ({ code: String(i), name: d })),
  ];

  const kmNum = parseNum(km);
  const hrNum = parseNum(maxHr);
  const kmLimit = meta.input_limits.weekly_km;
  const hrLimit = meta.input_limits.max_hr;
  const kmBad = kmNum === null || !Number.isFinite(kmNum) || (kmLimit && (kmNum < kmLimit[0] || kmNum > kmLimit[1]));
  const hrBad = hrNum !== null && (!Number.isInteger(hrNum) || (hrLimit && (hrNum < hrLimit[0] || hrNum > hrLimit[1])));
  const paceBad = !/^\d+:[0-5]\d$/.test(easy.trim()) || !/[1-9]/.test(easy);
  const datesBad = !start || !race || race <= start;
  const blocked = defaults.has_logs && !replace;

  const go = (next: number) => {
    setPage(next);
    setSubmitError(null);
    setOutcome(null);
    setTried(false);
    setReplace(false);
    scrollTop();
  };

  const submit = async () => {
    setTried(true);
    setSubmitError(null);
    if (page === 0) return datesBad ? undefined : go(1);
    if (kmBad || hrBad || paceBad) return;
    if (page === 1) return go(2);
    const req: PlanBody = {
      target_distance: target,
      easy_pace: easy.trim(),
      start_date: start.trim(),
      race_date: race.trim(),
      current_weekly_km: kmNum as number,
      long_run_weekday: longDay === RACE_WEEKDAY_CODE ? null : Number(longDay),
      max_hr: hrNum,
      injured,
      recovery_answers: answers,
      replace_existing: replace,
    };
    try {
      const res = await postPlan(slug, req);
      setOutcome(res);
      scrollTop();
      if (res.built) {
        setReplace(false);
        bump(); // Today, Plan, Log and Adapt refetch
        // Warnings stay on screen until the runner taps Continue; a clean build moves on at once.
        if (res.warnings.length === 0 && res.advisories.length === 0) router.replace("/onboarding/heat");
      }
    } catch (e) {
      setOutcome(null);
      setSubmitError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    }
  };

  if (outcome?.built) return <Outcome outcome={outcome} />;
  return (
    <Reveal replay={page} gap={14}>
      <FormSteps page={page} names={["Race dates", "Training preferences", "Recovery check"]} />
      {outcome ? <Outcome outcome={outcome} /> : null}
      {page === 0 ? (
        <Card title="Your race">
          <Choice label="Target race" help={setupHelp.target} options={meta.distances} value={target} onChange={setTarget} />
          <CalendarField label="Plan start" help={setupHelp.start} value={start} onChange={setStart} />
          <CalendarField label="Race date" help={setupHelp.race} value={race} onChange={setRace} />
          {datesBad ? <Notice kind="warning">Choose a race date after your plan starts.</Notice> : null}
        </Card>
      ) : page === 1 ? (
        <Card title="Your running">
          <TimerField label="Easy pace per kilometre" help={setupHelp.pace} mode="pace" value={easy} onChange={setEasy}
            error={tried && paceBad ? "Enter a pace greater than zero." : undefined} hint="Choose a pace where you can talk comfortably. For example, 7 minutes and 30 seconds per kilometre." />
          <Field
            label="Weekly running" help={setupHelp.current}
            unit="km"
            kind="decimal"
            value={km}
            onChangeText={setKm}
            hint={kmLimit ? `Allowed: ${kmLimit[0]} to ${kmLimit[1]}.` : undefined}
            error={tried && kmBad ? "Check your weekly distance." : undefined}
          />
          <Field
            label="Max heart rate" help={setupHelp.max}
            unit="bpm"
            kind="integer"
            value={maxHr}
            onChangeText={setMaxHr}
            placeholder="optional"
            hint={`Highest beats per minute during exercise. Leave blank if unknown.${hrLimit ? ` Allowed: ${hrLimit[0]} to ${hrLimit[1]}.` : ""}`}
            error={tried && hrBad ? "Check the range or leave this blank." : undefined}
          />
          <Choice label="Long-run day" help={setupHelp.day} options={dayOptions} value={longDay} onChange={setLongDay} />
          <Text style={type.small}>Choose the day you have the most time for your longest run each week.</Text>
          <ToggleRow label="I am injured or in pain right now" help={setupHelp.pain} value={injured} onValueChange={setInjured} />
        </Card>
      ) : (
        <>
          <Card title="How has your week been?">
            {meta.recovery_questions.map((q, i) => (
              <Scale key={q} label={q} help={recoveryHelp[i]} value={answers[i]} onChange={(n) => setAnswers(answers.map((a, j) => (j === i ? n : a)))} />
            ))}
          </Card>

          {defaults.has_logs && defaults.replace_warning ? <Notice kind="warning">{defaults.replace_warning}</Notice> : null}
          {defaults.has_logs ? (
            <Card>
              <ToggleRow label="Yes, replace my current plan" help={setupHelp.replace} value={replace} onValueChange={setReplace} />
              {blocked ? <Text style={type.small}>Confirm above to replace your plan.</Text> : null}
            </Card>
          ) : null}
        </>
      )}
      {submitError ? (
        submitError.status === 0 ? (
          <ServerDown onRetry={submit} />
        ) : (
          // 409: the server asks for an earlier step or for the replace switch; 400: the engine's own message.
          <Notice kind={submitError.status === 409 ? "warning" : "error"}>{submitError.message}</Notice>
        )
      ) : null}
      <PrimaryButton title={page < 2 ? "Next" : "Build my training plan"} onPress={submit} disabled={page === 2 && blocked} arrow />

      {page > 0 ? <PrimaryButton title="Back" secondary onPress={() => go(page - 1)} /> : null}
    </Reveal>
  );
}

function Outcome({ outcome }: { outcome: PlanBuildResult }) {
  if (outcome.built) {
    return (
      <>
        <Notice kind="success">{`Your ${outcome.weeks}-week plan is ready.`}</Notice>
        {outcome.warnings.map((m) => (
          <Notice key={`w-${m.code}-${m.message}`} kind="warning">
            {m.message}
          </Notice>
        ))}
        {outcome.advisories.map((m) => (
          <Notice key={`a-${m.code}-${m.message}`} kind="warning">
            {m.message}
          </Notice>
        ))}
        <PrimaryButton title="Continue" onPress={() => router.replace("/onboarding/heat")} arrow />
      </>
    );
  }
  return (
    <>
      <Notice kind="error">{`No plan built: ${outcome.status}.`}</Notice>
      {outcome.warnings.map((m) => (
        <Notice key={`w-${m.code}-${m.message}`} kind="warning">
          {m.message}
        </Notice>
      ))}
      {outcome.suggestions.map((m) => (
        <Notice key={`s-${m.code}-${m.message}`} kind="info">
          {m.message}
        </Notice>
      ))}
    </>
  );
}
