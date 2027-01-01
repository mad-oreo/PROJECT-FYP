import { RunDuration } from "@/TimerField";
import { CalendarField } from "@/CalendarField";
// The whole-week log form: log the week, check in, and (when the plan is paused) resume or submit a rest week
// (Streamlit page 4). A component, not a screen: the Log tab draws the Screen around it. The server decides everything: which week is next, what the presets contain,
// whether a log is valid, what Component 3 does with it. The phone sends what the runner typed and
// shows the reply; it adds up nothing and checks no range (only "is this text a number").
import React, { useEffect, useRef, useState } from "react";
import { Switch, Text, View } from "react-native";

import { ApiError, getWeek, postWeek, resume } from "@/api";
import { fmtDate, fmtKm, fmtMin, fmtRange } from "@/format";
import { RecordCard, recordKey } from "@/RecordCard";
import { useSession } from "@/session";
import { fonts, makeStyles, useTheme } from "@/theme";
import type { CodeName, Entry, Meta, RecordView, WeekBody, WeekSubmitResult, WeekView } from "@/types";
import { Card, Choice, ErrorNotice, Field, Loading, Notice, PrimaryButton, Row, Scale, SessionCard, Stat, StepFirst, StripeCard, ToggleRow } from "@/ui";
import { useLoad } from "@/useLoad";

/** Quick-fill choice "Enter it myself": the as_planned preset with every `done` off (the brief). */
const MANUAL_CODE = "manual";
const MANUAL_NAME = "Enter it myself";
const MANUAL_PRESET = "as_planned";
/** Fixed texts from the brief. */
const FINISHED_TEXT = "Race week is done. Congratulations! See your training history in Progress.";
export const PAIN_TEXT = "I had pain while running this week";
const STILL_PAIN_TEXT = "I still have pain";
/** "I still have pain" starts on in the rest-week form (the brief and Streamlit page 4). */
const STILL_PAIN_DEFAULT = true;

/** Blank text gives null, unreadable text NaN, otherwise the number (a comma counts as the decimal point). */
function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}
const isBad = (n: number | null): boolean => n !== null && Number.isNaN(n);
const asText = (n: number | null | undefined): string => (n === null || n === undefined ? "" : String(n));
const asError = (e: unknown): ApiError => (e instanceof ApiError ? e : new ApiError(0, String(e)));

// --- page ---------------------------------------------------------------------------------------

/** `at` names the week the server sent back after the submit; the cards belong to the plan that produced it. */
type Submitted = { key: string; at: string; records: RecordView[] };
/** Which week a view shows: status, label and start date (labels restart in a new plan, dates do not repeat). */
const weekId = (v: WeekView): string => `${v.status}|${v.week?.label ?? ""}|${v.week?.start_date ?? ""}`;
/** The week the server sent back after a POST, used until the refetch replaces `base` (the data it is newer than). */
type Fresh = { key: string; base: WeekView | null; week: WeekView };

export type WeekFormProps = {
  /** Called after the server accepted a submit (the new week is already shown). */
  onSubmitted?: () => void;
  /** Fill each run from the log already saved for it (WeekView.sessions[].saved). Off: every run starts "not done". */
  prefillSaved?: boolean;
};

export function WeekForm(props: WeekFormProps) {
  const { slug, serverUrl } = useSession();
  return <RunnerWeek key={[serverUrl, slug].join("|")} {...props} />;
}

function RunnerWeek({ onSubmitted, prefillSaved = false }: WeekFormProps) {
  const { slug, serverUrl, meta, metaError, reloadMeta, bump } = useSession();
  const { data, error, loading, reload } = useLoad(getWeek);
  const key = `${serverUrl}|${slug ?? ""}`;
  const [submitted, setSubmitted] = useState<Submitted | null>(null);
  const [fresh, setFresh] = useState<Fresh | null>(null);
  const [submits, setSubmits] = useState(0); // part of the form key: every success starts a new form
  const latest = useRef<WeekView | null>(data);
  useEffect(() => {
    latest.current = data;
  });

  /** After a POST: show the server's new week at once (no second submit of the old refs), then refetch. */
  const accept = (week: WeekView, records: RecordView[] | null) => {
    setSubmitted(records ? { key, at: weekId(week), records } : null); // resume ends the old cards too
    setFresh({ key, base: latest.current, week });
    setSubmits((n) => n + 1);
    bump(); // header, Today, Plan and Adapt refetch too
    onSubmitted?.();
  };

  const view = fresh && fresh.key === key && fresh.base === data ? fresh.week : data;
  // A plan rebuilt on Setup changes the week the server returns, so the old cards stop matching and drop out.
  const records = submitted && submitted.key === key && view && weekId(view) === submitted.at ? submitted.records : [];

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (metaError && !meta) {
    body = <ErrorNotice error={metaError} onRetry={reloadMeta} />;
  } else if (error && !view) {
    // 409 "Do 2 · Plan setup first." is a prompt for the earlier step, not a failure.
    body =
      error.status === 409 ? (
        <StepFirst message={error.message} hint="Build your plan first: Settings, then Rebuild plan." />
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!meta || !view) {
    body = <Loading />;
  } else {
    const formKey = [key, view.status, view.week?.label ?? "", view.week?.start_date ?? "", submits].join("|");
    body = (
      <>
        {records.map((r) => (
          <RecordCard key={recordKey(r)} rec={r} />
        ))}
        {error ? <ErrorNotice error={error} onRetry={reload} /> : null /* a failed refetch, old data still shown */}
        {view.status === "finished" ? (
          <Card>
            <Notice kind="success">{FINISHED_TEXT}</Notice>
          </Card>
        ) : view.status === "paused" ? (
          <PausedView
            key={formKey}
            slug={slug}
            meta={meta}
            view={view}
            onSubmitted={(res) => accept(res.week, res.submitted)}
            onResumed={(week) => accept(week, null)}
            onStale={reload}
            reloading={loading}
          />
        ) : (
          <ActiveForm key={formKey} slug={slug} meta={meta} view={view} prefillSaved={prefillSaved} onSubmitted={(res) => accept(res.week, res.submitted)} onStale={reload} reloading={loading} />
        )}
      </>
    );
  }
  return <>{body}</>;
}

// --- shared pieces ------------------------------------------------------------------------------

/**
 * What went wrong with a submit. Status 0 (no answer, a timeout or a lost reply) does not say whether the
 * server saved the week, so Retry never sends the submit again: it reloads the week, and the runner then sees
 * what the server really holds (the next week, or the same one) and submits from a form that matches it.
 */
function SubmitError({ error, onCheck, busy }: { error: ApiError; onCheck: () => void; busy: boolean }) {
  const { type } = useTheme();
  const { serverUrl } = useSession();
  if (error.status === 0) {
    return (
      <>
        <Notice kind="error">{`Can't reach the PACU server at ${serverUrl}`}</Notice>
        <Text style={type.small}>Your entries are kept. Retry loads this week from the server again; nothing is sent twice.</Text>
        <PrimaryButton title="Retry" secondary busy={busy} onPress={onCheck} />
      </>
    );
  }
  // 409: nothing to submit or not paused (the server's text); 400: the engine's message about the entries.
  return <Notice kind={error.status === 409 ? "warning" : "error"}>{error.message}</Notice>;
}

/** The three recovery questions, one Scale each (questions, scale and range come from GET /meta). */
export function CheckIn({ meta, answers, setAnswers }: { meta: Meta; answers: number[]; setAnswers: (a: number[]) => void }) {
  return (
    <>
      {meta.recovery_questions.map((q, i) => (
        <Scale key={q} label={q} value={answers[i]} onChange={(n) => setAnswers(answers.map((a, j) => (j === i ? n : a)))} />
      ))}
    </>
  );
}

// --- active week --------------------------------------------------------------------------------

type RunRow = { ref: string; done: boolean; minutes: string; rpe: string; km: string };

/** One row per planned session, filled from a preset (looked up by ref). "Enter it myself" = as_planned, nothing done. */
function rowsFor(view: WeekView, code: string, prefillSaved = false): RunRow[] {
  const manual = code === MANUAL_CODE;
  const byRef = new Map<string, Entry>((view.presets[manual ? MANUAL_PRESET : code] ?? []).map((e) => [e.ref, e]));
  return view.sessions.map((s) => {
    const e = byRef.get(s.ref);
    if (manual && prefillSaved && s.saved) {
      return { ref: s.ref, done: s.saved.done, minutes: asText(s.saved.minutes), rpe: asText(s.saved.rpe), km: asText(s.saved.km) };
    }
    return { ref: s.ref, done: manual ? false : !!e?.done, minutes: asText(e?.minutes), rpe: asText(e?.rpe), km: asText(e?.km) };
  });
}

type ActiveProps = {
  slug: string;
  meta: Meta;
  view: WeekView;
  onSubmitted: (res: WeekSubmitResult) => void;
  onStale: () => void;
  reloading: boolean; // the week is being fetched again: the submit button waits
  prefillSaved: boolean;
};

function ActiveForm({ slug, meta, view, onSubmitted, onStale, reloading, prefillSaved }: ActiveProps) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const week = view.week;
  const { demoPresets } = useSession();
  const [preset, setPreset] = useState(MANUAL_CODE);
  const [rows, setRows] = useState<RunRow[]>(() => rowsFor(view, MANUAL_CODE, prefillSaved));
  const [extraOn, setExtraOn] = useState(false);
  const [exDate, setExDate] = useState(week ? week.start_date : "");
  const [exMin, setExMin] = useState("");
  const [exRpe, setExRpe] = useState("");
  const [exKm, setExKm] = useState("");
  const [answers, setAnswers] = useState<number[]>(() => meta.recovery_questions.map(() => meta.default_recovery_answer));
  const [pain, setPain] = useState(false);
  const [tried, setTried] = useState(false);
  const [submitError, setSubmitError] = useState<ApiError | null>(null);

  const quickFill: CodeName[] = [{ code: MANUAL_CODE, name: MANUAL_NAME }, ...meta.presets];
  const pick = (code: string) => {
    setPreset(code);
    setRows(rowsFor(view, code, prefillSaved));
  };
  const setRow = (i: number, patch: Partial<RunRow>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  // Only "is this a number" is checked here; ranges, dates and what is allowed are the server's call.
  const rowBad = (r: RunRow) => r.done && [r.minutes, r.rpe, r.km].some((t) => isBad(parseNum(t)));
  const extraNum = (t: string) => parseNum(t);
  const extraBad = extraOn && [exMin, exRpe, exKm].some((t) => extraNum(t) === null || isBad(extraNum(t)));
  const blocked = rows.some(rowBad) || extraBad;

  const submit = async () => {
    setTried(true);
    setSubmitError(null);
    if (blocked) return;
    const entries: Entry[] = rows.map((r) => ({
      ref: r.ref,
      done: r.done,
      minutes: r.done ? parseNum(r.minutes) : null,
      rpe: r.done ? parseNum(r.rpe) : null,
      km: r.done ? parseNum(r.km) : null,
    }));
    const req: WeekBody = {
      entries,
      extra_run: extraOn ? { date: exDate.trim(), minutes: extraNum(exMin) as number, rpe: extraNum(exRpe) as number, km: extraNum(exKm) as number } : null,
      recovery_answers: answers,
      pain,
    };
    try {
      onSubmitted(await postWeek(slug, req));
    } catch (e) {
      const err = asError(e);
      setSubmitError(err);
      if (err.status === 409) onStale(); // the week the server holds is not this one: refetch it
    }
  };

  return (
    <>
      {week ? (
        <StripeCard style={styles.weekCard}>
          <Text style={type.eyebrow}>{`${week.phase} phase · ${week.type} week`}</Text>
          <View style={styles.weekTop}>
            <Text style={styles.weekBig}>{`Week ${week.label}`}</Text>
            <Text style={type.small}>{fmtRange(week.start_date, week.end_date)}</Text>
          </View>
          <View style={styles.stats}>
            <Stat style={styles.third} label="Planned" value={fmtKm(week.planned_km)} accent />
            <Stat style={styles.third} label="Time" value={fmtMin(week.planned_min)} />
            <Stat style={styles.third} label="Runs" value={String(week.runs)} />
          </View>
          {view.demo_clock_note ? (
            <Text style={type.small}>{view.demo_clock_note}</Text>
          ) : view.next_today ? (
            <Text style={type.small}>{`Submitting moves the clock to ${fmtDate(view.next_today)}.`}</Text>
          ) : null}
        </StripeCard>
      ) : null}
      {view.new_plan_note ? <Notice>{view.new_plan_note}</Notice> : null}
      {prefillSaved && view.day_saved_note ? <Notice>{view.day_saved_note}</Notice> : null}

      {demoPresets || preset !== MANUAL_CODE ? (
        <Card title="Quick fill" aside="demo">
          <Choice options={quickFill} value={preset} onChange={pick} />
        </Card>
      ) : null}

      <Text style={[type.cardTitle, styles.sectionTitle]}>Your runs</Text>
      <Text style={type.small}>Rate how hard each run felt (RPE) from 1 for very easy to 10 for your hardest effort.</Text>
      {view.sessions.map((s, i) => {
        const r = rows[i];
        if (!r) return null;
        const bad = tried && rowBad(r);
        return (
          <SessionCard
            key={s.ref}
            date={s.date}
            title={s.title}
            detail={`Planned ${fmtMin(s.planned_min)} · ${fmtKm(s.planned_km)}`}
            zone={s.zone}
            right={
              <View style={styles.doneBox}>
                <Text style={[styles.doneText, r.done && { color: palette.strong }]}>{r.done ? "Done" : "Not done"}</Text>
                <Switch
                  value={r.done}
                  onValueChange={(v) => setRow(i, { done: v })}
                  accessibilityLabel={`Done: ${s.title}, ${fmtDate(s.date)}`}
                  trackColor={{ false: palette.line, true: palette.strong }}
                  thumbColor={palette.white}
                  ios_backgroundColor={palette.line}
                />
              </View>
            }
          >
            {r.done ? (
              <>
                <RunDuration value={r.minutes} onChange={(t) => setRow(i, { minutes: t })} error={bad && isBad(parseNum(r.minutes)) ? "Check your duration." : undefined} />
                <Row>
                  <Field label="RPE" kind="integer" value={r.rpe} onChangeText={(t) => setRow(i, { rpe: t })} error={bad && isBad(parseNum(r.rpe)) ? "Enter a number." : undefined} />
                  <Field label="Distance" unit="km" kind="decimal" value={r.km} onChangeText={(t) => setRow(i, { km: t })} error={bad && isBad(parseNum(r.km)) ? "Enter a number." : undefined} />
                </Row>
              </>
            ) : null}
          </SessionCard>
        );
      })}

      <Card title="Extra run">
        <ToggleRow label="Add an extra run that was not in the plan" value={extraOn} onValueChange={setExtraOn} />
        {extraOn ? (
          <>
            <CalendarField label="Date" value={exDate} onChange={setExDate} min={week?.start_date} max={week?.end_date} />
            <RunDuration value={exMin} onChange={setExMin} error={tried && (extraNum(exMin) === null || isBad(extraNum(exMin))) ? "Check your duration." : undefined} />
            <Row>
              <Field label="RPE" kind="integer" value={exRpe} onChangeText={setExRpe} error={tried && (extraNum(exRpe) === null || isBad(extraNum(exRpe))) ? "Enter a number." : undefined} />
              <Field label="Distance" unit="km" kind="decimal" value={exKm} onChangeText={setExKm} error={tried && (extraNum(exKm) === null || isBad(extraNum(exKm))) ? "Enter a number." : undefined} />
            </Row>
          </>
        ) : null}
      </Card>

      <Card title="Weekly check-in">
        <CheckIn meta={meta} answers={answers} setAnswers={setAnswers} />
        <ToggleRow label={PAIN_TEXT} value={pain} onValueChange={setPain} />
        {submitError ? (
          <SubmitError
            error={submitError}
            busy={reloading}
            onCheck={() => {
              setSubmitError(null);
              onStale();
            }}
          />
        ) : null}
        {tried && blocked ? <Notice kind="warning">Check the numbers marked above.</Notice> : null}
        <PrimaryButton title="Submit this week" onPress={submit} busy={reloading} arrow />
      </Card>
    </>
  );
}

// --- paused -------------------------------------------------------------------------------------

type PausedProps = {
  slug: string;
  meta: Meta;
  view: WeekView;
  onSubmitted: (res: WeekSubmitResult) => void;
  onResumed: (week: WeekView) => void;
  onStale: () => void;
  reloading: boolean;
};

function PausedView({ slug, meta, view, onSubmitted, onResumed, onStale, reloading }: PausedProps) {
  const { type } = useTheme();
  const [answers, setAnswers] = useState<number[]>(() => meta.recovery_questions.map(() => meta.default_recovery_answer));
  const [pain, setPain] = useState(STILL_PAIN_DEFAULT);
  const [resumeError, setResumeError] = useState<ApiError | null>(null);
  const [restError, setRestError] = useState<ApiError | null>(null);

  const doResume = async () => {
    setResumeError(null);
    try {
      onResumed(await resume(slug));
    } catch (e) {
      const err = asError(e);
      setResumeError(err);
      if (err.status === 409) onStale();
    }
  };

  const submitRest = async () => {
    setRestError(null);
    const req: WeekBody = { entries: [], recovery_answers: answers, pain };
    try {
      onSubmitted(await postWeek(slug, req));
    } catch (e) {
      const err = asError(e);
      setRestError(err);
      if (err.status === 409) onStale();
    }
  };

  return (
    <>
      <Card>
        {view.message ? <Notice kind="error">{view.message}</Notice> : null}
        {view.notes.map((m, i) => (
          <Notice key={`${m.code}-${i}`} kind="warning">
            {m.message}
          </Notice>
        ))}
        {resumeError ? (
          <SubmitError
            error={resumeError}
            busy={reloading}
            onCheck={() => {
              setResumeError(null);
              onStale();
            }}
          />
        ) : null}
        <PrimaryButton title="I can run again: resume today" onPress={doResume} busy={reloading} />
      </Card>
      {view.week ? (
        <Card title="Still not running?">
          {view.rest_week_note ? <Text style={type.body}>{view.rest_week_note}</Text> : null}
          <CheckIn meta={meta} answers={answers} setAnswers={setAnswers} />
          <ToggleRow label={STILL_PAIN_TEXT} value={pain} onValueChange={setPain} />
          {restError ? (
            <SubmitError
              error={restError}
              busy={reloading}
              onCheck={() => {
                setRestError(null);
                onStale();
              }}
            />
          ) : null}
          <PrimaryButton title="Submit a rest week" secondary onPress={submitRest} busy={reloading} />
        </Card>
      ) : null}
    </>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  weekCard: { gap: 12 },
  weekTop: { flexDirection: "row", alignItems: "baseline", justifyContent: "space-between", gap: 8, flexWrap: "wrap" },
  weekBig: { fontFamily: fonts.display, fontSize: 28, lineHeight: 32, letterSpacing: -0.6, color: palette.ink },
  stats: { flexDirection: "row", gap: 10, paddingTop: 12, borderTopWidth: 1, borderTopColor: palette.line },
  third: { flex: 1 },
  sectionTitle: { marginTop: 6, paddingHorizontal: 2 },
  doneBox: { alignItems: "center", gap: 2 },
  doneText: { fontFamily: fonts.heading, fontSize: 11, color: palette.muted },
}));
