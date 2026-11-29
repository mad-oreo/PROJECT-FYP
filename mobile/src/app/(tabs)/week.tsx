// Step 4, Week: log the week, check in, and (when the plan is paused) resume or submit a rest week
// (Streamlit page 4). The server decides everything: which week is next, what the presets contain,
// whether a log is valid, what Component 3 does with it. The phone sends what the runner typed and
// shows the reply; it adds up nothing and checks no range (only "is this text a number").
import React, { useEffect, useRef, useState } from "react";
import { ActivityIndicator, StyleSheet, Switch, Text, View } from "react-native";

import { ApiError, getWeek, postWeek, resume } from "@/api";
import { fmtDate, fmtKm, fmtMin } from "@/format";
import { RecordCard, recordKey } from "@/RecordCard";
import { useSession } from "@/session";
import type { CodeName, Entry, Meta, RecordView, WeekBody, WeekSubmitResult, WeekView } from "@/types";
import { Card, Choice, ErrorNotice, Field, Notice, PrimaryButton, Scale, Screen, colors } from "@/ui";
import { useLoad } from "@/useLoad";

/** Quick-fill choice "Enter it myself": the as_planned preset with every `done` off (the brief). */
const MANUAL_CODE = "manual";
const MANUAL_NAME = "Enter it myself";
const MANUAL_PRESET = "as_planned";
/** Fixed texts from the brief. */
const FINISHED_TEXT = "Race week is done. Congratulations! See Adapt for the whole story.";
const PAIN_TEXT = "I had pain while running this week";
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

export default function WeekTab() {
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
  useEffect(() => {
    // Another runner or server: the cards of the last submit belong to the old one and must not come back.
    setSubmitted(null);
    setFresh(null);
  }, [key]);

  /** After a POST: show the server's new week at once (no second submit of the old refs), then refetch. */
  const accept = (week: WeekView, records: RecordView[] | null) => {
    setSubmitted(records ? { key, at: weekId(week), records } : null); // resume ends the old cards too
    setFresh({ key, base: latest.current, week });
    setSubmits((n) => n + 1);
    bump(); // header, Plan and Adapt refetch too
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
        <Card>
          <Notice kind="warning">{error.message}</Notice>
          <Text style={styles.small}>Open the Setup tab and build your plan first.</Text>
        </Card>
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!meta || !view) {
    body = <ActivityIndicator style={{ marginTop: 24 }} />;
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
          <ActiveForm key={formKey} slug={slug} meta={meta} view={view} onSubmitted={(res) => accept(res.week, res.submitted)} onStale={reload} reloading={loading} />
        )}
      </>
    );
  }
  return (
    <Screen onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Screen>
  );
}

// --- shared pieces ------------------------------------------------------------------------------

function ToggleRow({ label, value, onValueChange }: { label: string; value: boolean; onValueChange: (v: boolean) => void }) {
  return (
    <View style={styles.toggle}>
      <Text style={styles.toggleLabel}>{label}</Text>
      <Switch value={value} onValueChange={onValueChange} accessibilityLabel={label} />
    </View>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <View style={styles.stat}>
      <Text style={styles.statLabel}>{label}</Text>
      <Text style={styles.statValue}>{value}</Text>
    </View>
  );
}

/**
 * What went wrong with a submit. Status 0 (no answer, a timeout or a lost reply) does not say whether the
 * server saved the week, so Retry never sends the submit again: it reloads the week, and the runner then sees
 * what the server really holds (the next week, or the same one) and submits from a form that matches it.
 */
function SubmitError({ error, onCheck, busy }: { error: ApiError; onCheck: () => void; busy: boolean }) {
  const { serverUrl } = useSession();
  if (error.status === 0) {
    return (
      <>
        <Notice kind="error">{`Can't reach the PACU server at ${serverUrl}`}</Notice>
        <Text style={styles.small}>Your entries are kept. Retry loads this week from the server again; nothing is sent twice.</Text>
        <PrimaryButton title="Retry" secondary busy={busy} onPress={onCheck} />
      </>
    );
  }
  // 409: nothing to submit or not paused (the server's text); 400: the engine's message about the entries.
  return <Notice kind={error.status === 409 ? "warning" : "error"}>{error.message}</Notice>;
}

/** The three recovery questions, one Scale each (questions, scale and range come from GET /meta). */
function CheckIn({ meta, answers, setAnswers }: { meta: Meta; answers: number[]; setAnswers: (a: number[]) => void }) {
  return (
    <>
      {meta.recovery_questions.map((q, i) => (
        <Scale key={q} label={q} value={answers[i]} onChange={(n) => setAnswers(answers.map((a, j) => (j === i ? n : a)))} />
      ))}
    </>
  );
}

// --- active week --------------------------------------------------------------------------------

type Row = { ref: string; done: boolean; minutes: string; rpe: string; km: string };

/** One row per planned session, filled from a preset (looked up by ref). "Enter it myself" = as_planned, nothing done. */
function rowsFor(view: WeekView, code: string): Row[] {
  const manual = code === MANUAL_CODE;
  const byRef = new Map<string, Entry>((view.presets[manual ? MANUAL_PRESET : code] ?? []).map((e) => [e.ref, e]));
  return view.sessions.map((s) => {
    const e = byRef.get(s.ref);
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
};

function ActiveForm({ slug, meta, view, onSubmitted, onStale, reloading }: ActiveProps) {
  const week = view.week;
  const [preset, setPreset] = useState(MANUAL_CODE);
  const [rows, setRows] = useState<Row[]>(() => rowsFor(view, MANUAL_CODE));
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
    setRows(rowsFor(view, code));
  };
  const setRow = (i: number, patch: Partial<Row>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  // Only "is this a number" is checked here; ranges, dates and what is allowed are the server's call.
  const rowBad = (r: Row) => r.done && [r.minutes, r.rpe, r.km].some((t) => isBad(parseNum(t)));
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
        <Card title={`Week ${week.label}`}>
          <Text style={styles.small}>{`${fmtDate(week.start_date)} to ${fmtDate(week.end_date)}`}</Text>
          <Text style={styles.line}>{`${week.phase} phase, ${week.type} week`}</Text>
          <View style={styles.stats}>
            <Stat label="Planned km" value={fmtKm(week.planned_km)} />
            <Stat label="Planned time" value={fmtMin(week.planned_min)} />
            <Stat label="Runs" value={String(week.runs)} />
          </View>
          {view.demo_clock_note ? (
            <Text style={styles.small}>{view.demo_clock_note}</Text>
          ) : view.next_today ? (
            <Text style={styles.small}>{`Submitting moves the clock to ${fmtDate(view.next_today)}.`}</Text>
          ) : null}
        </Card>
      ) : null}
      {view.new_plan_note ? <Notice>{view.new_plan_note}</Notice> : null}

      <Card title="Your runs">
        <Choice label="Quick fill (demo)" options={quickFill} value={preset} onChange={pick} />
        {view.sessions.map((s, i) => {
          const r = rows[i];
          if (!r) return null;
          const bad = tried && rowBad(r);
          return (
            <View key={s.ref} style={styles.session}>
              <Text style={styles.sessionTitle}>{`${fmtDate(s.date)}: ${s.title}`}</Text>
              <Text style={styles.small}>{`Planned ${fmtMin(s.planned_min)}, ${fmtKm(s.planned_km)}`}</Text>
              <ToggleRow label="Done" value={r.done} onValueChange={(v) => setRow(i, { done: v })} />
              {r.done ? (
                <View style={styles.inputs}>
                  <View style={styles.inputCell}>
                    <Field label="Minutes" kind="decimal" value={r.minutes} onChangeText={(t) => setRow(i, { minutes: t })} error={bad && isBad(parseNum(r.minutes)) ? "Enter a number." : undefined} />
                  </View>
                  <View style={styles.inputCell}>
                    <Field label="RPE" kind="integer" value={r.rpe} onChangeText={(t) => setRow(i, { rpe: t })} error={bad && isBad(parseNum(r.rpe)) ? "Enter a number." : undefined} />
                  </View>
                  <View style={styles.inputCell}>
                    <Field label="km" kind="decimal" value={r.km} onChangeText={(t) => setRow(i, { km: t })} error={bad && isBad(parseNum(r.km)) ? "Enter a number." : undefined} />
                  </View>
                </View>
              ) : null}
            </View>
          );
        })}
      </Card>

      <Card title="Extra run">
        <ToggleRow label="Add an extra run that was not in the plan" value={extraOn} onValueChange={setExtraOn} />
        {extraOn ? (
          <>
            <Field label="Date" value={exDate} onChangeText={setExDate} placeholder="YYYY-MM-DD" />
            <View style={styles.inputs}>
              <View style={styles.inputCell}>
                <Field label="Minutes" kind="decimal" value={exMin} onChangeText={setExMin} error={tried && (extraNum(exMin) === null || isBad(extraNum(exMin))) ? "Enter a number." : undefined} />
              </View>
              <View style={styles.inputCell}>
                <Field label="RPE" kind="integer" value={exRpe} onChangeText={setExRpe} error={tried && (extraNum(exRpe) === null || isBad(extraNum(exRpe))) ? "Enter a number." : undefined} />
              </View>
              <View style={styles.inputCell}>
                <Field label="km" kind="decimal" value={exKm} onChangeText={setExKm} error={tried && (extraNum(exKm) === null || isBad(extraNum(exKm))) ? "Enter a number." : undefined} />
              </View>
            </View>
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
        <PrimaryButton title="Submit this week" onPress={submit} busy={reloading} />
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
          {view.rest_week_note ? <Text style={styles.line}>{view.rest_week_note}</Text> : null}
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

const styles = StyleSheet.create({
  small: { fontSize: 12, lineHeight: 17, color: colors.muted },
  line: { fontSize: 14, lineHeight: 20, color: colors.text },
  stats: { flexDirection: "row", flexWrap: "wrap", gap: 16 },
  stat: { gap: 1 },
  statLabel: { fontSize: 12, color: colors.muted },
  statValue: { fontSize: 17, fontWeight: "700", color: colors.text },
  toggle: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 12 },
  toggleLabel: { flex: 1, fontSize: 14, fontWeight: "600", color: colors.text },
  session: { gap: 6, paddingTop: 10, borderTopWidth: 1, borderTopColor: colors.border },
  sessionTitle: { fontSize: 15, fontWeight: "700", color: colors.text },
  inputs: { flexDirection: "row", gap: 8 },
  inputCell: { flex: 1 },
});
