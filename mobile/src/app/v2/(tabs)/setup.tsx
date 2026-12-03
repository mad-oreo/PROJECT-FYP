// Step 2, Set up (timing-sheet layout). Same data and requests as the classic Setup tab
// (src/app/(tabs)/setup.tsx): every check and every rule is the engine's.
import { router } from "expo-router";
import React, { useState } from "react";

import { ApiError, getSetup, postPlan } from "@/api";
import { useSession } from "@/session";
import type { CodeName, Meta, PlanBody, PlanBuildResult, SetupDefaults } from "@/types";
import { useLoad } from "@/useLoad";
import { space } from "@/v2/theme";
import { Button, Check, Choice, Field, Loading, LoadError, Note, NoRunner, Page, Row, Scale, Section, ServerDown, StepFirst, V2 } from "@/v2/ui";

const DEFAULT_TARGET_CODE = "M";
const RACE_WEEKDAY_CODE = "race";
const RACE_WEEKDAY_NAME = "Same weekday as the race";

function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}

export default function SetupTab() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, reload } = useLoad(getSetup);

  let body: React.ReactNode;
  if (!slug) body = <NoRunner />;
  else if (metaError && !meta) body = <LoadError error={metaError} onRetry={reloadMeta} />;
  else if (error && !data)
    body = error.status === 409 ? <StepFirst message={error.message} step="Predict" href={V2.predict} /> : <LoadError error={error} onRetry={reload} />;
  else if (!meta || !data) body = <Loading what="your plan settings" />;
  else {
    const formKey = [serverUrl, slug, data.easy_pace_hint, data.start_date, data.race_date, data.current_weekly_km].join("|");
    body = <SetupForm key={formKey} slug={slug} meta={meta} defaults={data} />;
  }
  return (
    <Page title="Set up plan" step="2 of 5">
      {body}
    </Page>
  );
}

function SetupForm({ slug, meta, defaults }: { slug: string; meta: Meta; defaults: SetupDefaults }) {
  const { bump } = useSession();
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

  const dayOptions: CodeName[] = [{ code: RACE_WEEKDAY_CODE, name: RACE_WEEKDAY_NAME }, ...meta.weekdays.map((d, i) => ({ code: String(i), name: d }))];

  const kmNum = parseNum(km);
  const hrNum = parseNum(maxHr);
  const kmBad = kmNum === null || Number.isNaN(kmNum);
  const hrBad = hrNum !== null && Number.isNaN(hrNum);
  const kmLimit = meta.input_limits.weekly_km;
  const hrLimit = meta.input_limits.max_hr;
  const blocked = defaults.has_logs && !replace;

  const submit = async () => {
    setTried(true);
    setSubmitError(null);
    if (kmBad || hrBad) return;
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
      if (res.built) {
        setReplace(false);
        bump();
      }
    } catch (e) {
      setOutcome(null);
      setSubmitError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    }
  };

  return (
    <>
      {defaults.has_logs && defaults.replace_warning ? <Note kind="warning">{defaults.replace_warning}</Note> : null}

      <Section title="Your race">
        <Choice label="Target race" options={meta.distances} value={target} onChange={setTarget} />
        <Row>
          <Field label="Plan start" value={start} onChangeText={setStart} placeholder="YYYY-MM-DD" />
          <Field label="Race date" value={race} onChangeText={setRace} placeholder="YYYY-MM-DD" />
        </Row>
      </Section>

      <Section title="Your running">
        <Field
          label="Easy (conversational) pace"
          unit="min/km"
          value={easy}
          onChangeText={setEasy}
          placeholder="m:ss"
          hint="Pre-filled from your predicted marathon pace. Replace it with the pace of your own easy runs."
        />
        <Row>
          <Field
            label="Weekly running"
            unit="km"
            kind="decimal"
            value={km}
            onChangeText={setKm}
            hint={kmLimit ? `Allowed ${kmLimit[0]} to ${kmLimit[1]}.` : undefined}
            error={tried && kmBad ? "enter a number." : undefined}
          />
          <Field
            label="Max heart rate"
            unit="bpm"
            kind="integer"
            value={maxHr}
            onChangeText={setMaxHr}
            placeholder="optional"
            hint={`Leave blank if unknown.${hrLimit ? ` Allowed ${hrLimit[0]} to ${hrLimit[1]}.` : ""}`}
            error={tried && hrBad ? "enter a number or leave it blank." : undefined}
          />
        </Row>
        <Choice label="Long-run day" options={dayOptions} value={longDay} onChange={setLongDay} />
        <Check label="I am injured or in pain right now" value={injured} onChange={setInjured} />
      </Section>

      <Section title="How has your week been?" gap={space.xl}>
        {meta.recovery_questions.map((q, i) => (
          <Scale key={q} label={q} value={answers[i]} onChange={(n) => setAnswers(answers.map((a, j) => (j === i ? n : a)))} />
        ))}
      </Section>

      <Section gap={space.m}>
        {defaults.has_logs ? (
          <Check
            label="Yes, replace my current plan"
            value={replace}
            onChange={setReplace}
            sub={blocked ? "Tick this to build a new plan." : undefined}
          />
        ) : null}
        {submitError ? (
          submitError.status === 0 ? (
            <ServerDown onRetry={submit} />
          ) : (
            <Note kind={submitError.status === 409 ? "warning" : "error"}>{submitError.message}</Note>
          )
        ) : null}
        <Button title="Build my training plan" onPress={submit} disabled={blocked} />
        {outcome ? <Outcome outcome={outcome} /> : null}
      </Section>
    </>
  );
}

function Outcome({ outcome }: { outcome: PlanBuildResult }) {
  const msgs = (items: { code: string; message: string }[], kind: "warning" | "info", tag: string) =>
    items.map((m) => (
      <Note key={`${tag}-${m.code}-${m.message}`} kind={kind}>
        {m.message}
      </Note>
    ));
  if (outcome.built) {
    const cap = outcome.capacity ? `, capacity ${outcome.capacity}${outcome.c_rule ? ` (${outcome.c_rule})` : ""}` : "";
    return (
      <>
        <Note kind="success">{`Plan built: ${outcome.weeks} weeks${cap}.`}</Note>
        {msgs(outcome.warnings, "warning", "w")}
        {msgs(outcome.advisories, "warning", "a")}
        <Button title="Open the plan" secondary onPress={() => router.navigate(V2.plan)} />
      </>
    );
  }
  return (
    <>
      <Note kind="error">{`No plan built: ${outcome.status}.`}</Note>
      {msgs(outcome.warnings, "warning", "w")}
      {msgs(outcome.suggestions, "info", "s")}
    </>
  );
}
