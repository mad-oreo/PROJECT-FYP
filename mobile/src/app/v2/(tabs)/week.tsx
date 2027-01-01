import { RunDuration } from "@/TimerField";
import { CalendarField } from "@/CalendarField";
// Step 4, Week (timing-sheet layout). Same data, requests and submit safety as the classic Week tab
// (src/app/(tabs)/week.tsx): the server decides everything; the phone sends what the runner ticked
// and typed and shows the reply. Laid out as a log sheet: tick each run off, fill in what you did.
import React, { useEffect, useRef, useState } from "react";
import { Text, View } from "react-native";

import { ApiError, getWeek, postWeek, resume } from "@/api";
import { capitalize, fmtDate, fmtDayParts, fmtKm, fmtMin, fmtRange } from "@/format";
import { useSession } from "@/session";
import type { CodeName, Entry, Meta, RecordView, WeekBody, WeekSubmitResult, WeekView } from "@/types";
import { useLoad } from "@/useLoad";
import { RecordEntry, recordKey } from "@/v2/RecordEntry";
import { font, makeV2Styles, space, useV2 } from "@/v2/theme";
import { Button, Check, Choice, Field, Loading, LoadError, Note, NoRunner, Page, Row, Scale, Section, StepFirst, V2, ZoneMeter } from "@/v2/ui";

const MANUAL_CODE = "manual";
const MANUAL_NAME = "Enter it myself";
const MANUAL_PRESET = "as_planned";
const FINISHED_TEXT = "Race week is done. Congratulations! See Adapt for the whole story.";
const PAIN_TEXT = "I had pain while running this week";
const STILL_PAIN_TEXT = "I still have pain";
const STILL_PAIN_DEFAULT = true;

function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}
const isBad = (n: number | null): boolean => n !== null && Number.isNaN(n);
const asText = (n: number | null | undefined): string => (n === null || n === undefined ? "" : String(n));
const asError = (e: unknown): ApiError => (e instanceof ApiError ? e : new ApiError(0, String(e)));

type Submitted = { key: string; at: string; records: RecordView[] };
const weekId = (v: WeekView): string => `${v.status}|${v.week?.label ?? ""}|${v.week?.start_date ?? ""}`;
type Fresh = { key: string; base: WeekView | null; week: WeekView };

export default function WeekTab() {
  const { serverUrl, slug } = useSession();
  return <RunnerWeek key={[serverUrl, slug].join("|")} />;
}

function RunnerWeek() {
  const { slug, serverUrl, meta, metaError, reloadMeta, bump } = useSession();
  const { data, error, loading, reload } = useLoad(getWeek);
  const key = `${serverUrl}|${slug ?? ""}`;
  const [submitted, setSubmitted] = useState<Submitted | null>(null);
  const [fresh, setFresh] = useState<Fresh | null>(null);
  const [submits, setSubmits] = useState(0);
  const latest = useRef<WeekView | null>(data);
  useEffect(() => {
    latest.current = data;
  });

  const accept = (week: WeekView, records: RecordView[] | null) => {
    setSubmitted(records ? { key, at: weekId(week), records } : null);
    setFresh({ key, base: latest.current, week });
    setSubmits((n) => n + 1);
    bump();
  };

  const view = fresh && fresh.key === key && fresh.base === data ? fresh.week : data;
  const records = submitted && submitted.key === key && view && weekId(view) === submitted.at ? submitted.records : [];

  let body: React.ReactNode;
  if (!slug) body = <NoRunner />;
  else if (metaError && !meta) body = <LoadError error={metaError} onRetry={reloadMeta} />;
  else if (error && !view)
    body = error.status === 409 ? <StepFirst message={error.message} step="Set up" href={V2.setup} /> : <LoadError error={error} onRetry={reload} />;
  else if (!meta || !view) body = <Loading what="this week" />;
  else {
    const formKey = [key, view.status, view.week?.label ?? "", view.week?.start_date ?? "", submits].join("|");
    body = (
      <>
        {records.length > 0 ? (
          <Section title="Just recorded" gap={0}>
            {records.map((r, i) => (
              <RecordEntry key={recordKey(r)} rec={r} last={i === records.length - 1} />
            ))}
          </Section>
        ) : null}
        {error ? <LoadError error={error} onRetry={reload} /> : null}
        {view.status === "finished" ? (
          <Note kind="success">{FINISHED_TEXT}</Note>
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
    <Page title="Log this week" step="4 of 5" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Page>
  );
}

/** Status 0 does not say whether the server saved the week, so Retry reloads instead of sending again. */
function SubmitError({ error, onCheck, busy }: { error: ApiError; onCheck: () => void; busy: boolean }) {
  const { type } = useV2();
  const { serverUrl } = useSession();
  if (error.status === 0) {
    return (
      <>
        <Note kind="error">{`Can't reach the PACU server at ${serverUrl}`}</Note>
        <Text style={type.small}>Your entries are kept. Reload checks what the server holds for this week; nothing is sent twice.</Text>
        <Button title="Reload this week" secondary busy={busy} onPress={onCheck} />
      </>
    );
  }
  return <Note kind={error.status === 409 ? "warning" : "error"}>{error.message}</Note>;
}

function CheckIn({ meta, answers, setAnswers }: { meta: Meta; answers: number[]; setAnswers: (a: number[]) => void }) {
  return (
    <>
      {meta.recovery_questions.map((q, i) => (
        <Scale key={q} label={q} value={answers[i]} onChange={(n) => setAnswers(answers.map((a, j) => (j === i ? n : a)))} />
      ))}
    </>
  );
}

type LogRow = { ref: string; done: boolean; minutes: string; rpe: string; km: string };

function rowsFor(view: WeekView, code: string): LogRow[] {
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
  reloading: boolean;
};

function ActiveForm({ slug, meta, view, onSubmitted, onStale, reloading }: ActiveProps) {
  const s = useStyles();
  const { type } = useV2();
  const week = view.week;
  const [preset, setPreset] = useState(MANUAL_CODE);
  const [rows, setRows] = useState<LogRow[]>(() => rowsFor(view, MANUAL_CODE));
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
  const setRow = (i: number, patch: Partial<LogRow>) => setRows(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  const rowBad = (r: LogRow) => r.done && [r.minutes, r.rpe, r.km].some((t) => isBad(parseNum(t)));
  const exBad = (t: string) => parseNum(t) === null || isBad(parseNum(t));
  const extraBad = extraOn && [exMin, exRpe, exKm].some(exBad);
  const blocked = rows.some(rowBad) || extraBad;
  const doneCount = rows.filter((r) => r.done).length;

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
      extra_run: extraOn ? { date: exDate.trim(), minutes: parseNum(exMin) as number, rpe: parseNum(exRpe) as number, km: parseNum(exKm) as number } : null,
      recovery_answers: answers,
      pain,
    };
    try {
      onSubmitted(await postWeek(slug, req));
    } catch (e) {
      const err = asError(e);
      setSubmitError(err);
      if (err.status === 409) onStale();
    }
  };

  return (
    <>
      {week ? (
        <View style={s.lead}>
          <View style={s.leadTop}>
            <Text style={type.numMid}>{`Week ${week.label}`}</Text>
            <Text style={type.small}>{fmtRange(week.start_date, week.end_date)}</Text>
          </View>
          <Text style={type.soft}>{`${capitalize(week.phase)} phase · ${week.type} week`}</Text>
          <View style={s.planned}>
            <Figure label="Planned" value={fmtKm(week.planned_km)} />
            <Figure label="Time" value={fmtMin(week.planned_min)} />
            <Figure label="Runs" value={String(week.runs)} />
          </View>
          {view.demo_clock_note ? (
            <Text style={type.small}>{view.demo_clock_note}</Text>
          ) : view.next_today ? (
            <Text style={type.small}>{`Submitting moves the demo clock to ${fmtDate(view.next_today)}.`}</Text>
          ) : null}
        </View>
      ) : null}
      {view.new_plan_note ? <Note>{view.new_plan_note}</Note> : null}

      <Section title="Your runs" aside={`${doneCount} of ${rows.length} ticked`} gap={0}>
        <View style={s.quick}>
          <Choice label="Quick fill (demo)" options={quickFill} value={preset} onChange={pick} />
        </View>
        {view.sessions.map((x, i) => {
          const r = rows[i];
          if (!r) return null;
          const bad = tried && rowBad(r);
          const d = fmtDayParts(x.date);
          return (
            <View key={x.ref} style={s.run}>
              <View style={s.runHead}>
                <View style={s.day}>
                  <Text style={s.dow}>{d.dow}</Text>
                  <Text style={s.dnum}>{d.day}</Text>
                </View>
                <View style={s.flex}>
                  <Check label={x.title} sub={`Planned ${fmtMin(x.planned_min)} · ${fmtKm(x.planned_km)}`} value={r.done} onChange={(v) => setRow(i, { done: v })} />
                </View>
                <ZoneMeter zone={x.zone} />
              </View>
              {r.done ? (
                <View style={s.runFields}>
                  <RunDuration value={r.minutes} onChange={(t) => setRow(i, { minutes: t })} error={bad && isBad(parseNum(r.minutes)) ? "Check your duration." : undefined} />
                  <Row>
                    <Field label="RPE" kind="integer" value={r.rpe} onChangeText={(t) => setRow(i, { rpe: t })} error={bad && isBad(parseNum(r.rpe)) ? "not a number" : undefined} />
                    <Field label="Distance" unit="km" kind="decimal" value={r.km} onChangeText={(t) => setRow(i, { km: t })} error={bad && isBad(parseNum(r.km)) ? "not a number" : undefined} />
                  </Row>
                </View>
              ) : null}
            </View>
          );
        })}
      </Section>

      <Section title="Extra run">
        <Check label="Add a run that was not in the plan" value={extraOn} onChange={setExtraOn} />
        {extraOn ? (
          <>
            <CalendarField label="Date" value={exDate} onChange={setExDate} min={week?.start_date} max={week?.end_date} />
            <RunDuration value={exMin} onChange={setExMin} error={tried && exBad(exMin) ? "needed" : undefined} />
            <Row>
              <Field label="RPE" kind="integer" value={exRpe} onChangeText={setExRpe} error={tried && exBad(exRpe) ? "needed" : undefined} />
              <Field label="Distance" unit="km" kind="decimal" value={exKm} onChangeText={setExKm} error={tried && exBad(exKm) ? "needed" : undefined} />
            </Row>
          </>
        ) : null}
      </Section>

      <Section title="Weekly check-in" gap={space.xl}>
        <CheckIn meta={meta} answers={answers} setAnswers={setAnswers} />
        <Check label={PAIN_TEXT} value={pain} onChange={setPain} />
      </Section>

      <Section gap={space.m}>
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
        {tried && blocked ? <Note kind="warning">Check the numbers marked Error above.</Note> : null}
        <Button title="Submit this week" onPress={submit} busy={reloading} />
      </Section>
    </>
  );
}

function Figure({ label, value }: { label: string; value: string }) {
  const s = useStyles();
  const { type } = useV2();
  return (
    <View style={s.figure}>
      <Text style={type.small}>{label}</Text>
      <Text style={[type.num, s.figureValue]}>{value}</Text>
    </View>
  );
}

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
  const { type } = useV2();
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
      <Section title="Plan paused" gap={space.m}>
        {view.message ? <Note kind="error">{view.message}</Note> : null}
        {view.notes.map((m, i) => (
          <Note key={`${m.code}-${i}`} kind="warning">
            {m.message}
          </Note>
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
        <Button title="I can run again: resume today" onPress={doResume} busy={reloading} />
      </Section>
      {view.week ? (
        <Section title="Still not running?" gap={space.xl}>
          {view.rest_week_note ? <Text style={type.body}>{view.rest_week_note}</Text> : null}
          <CheckIn meta={meta} answers={answers} setAnswers={setAnswers} />
          <Check label={STILL_PAIN_TEXT} value={pain} onChange={setPain} />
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
          <Button title="Submit a rest week" secondary onPress={submitRest} busy={reloading} />
        </Section>
      ) : null}
    </>
  );
}

const useStyles = makeV2Styles(({ c }) => ({
  flex: { flex: 1, minWidth: 0 },
  lead: { gap: space.xs },
  leadTop: { flexDirection: "row", alignItems: "baseline", justifyContent: "space-between", gap: space.s, flexWrap: "wrap" },
  planned: { flexDirection: "row", marginVertical: space.s, borderTopWidth: 1, borderBottomWidth: 1, borderColor: c.rule },
  figure: { flex: 1, paddingVertical: space.s, gap: 2 },
  figureValue: { fontFamily: font.bold, fontSize: 17 },
  quick: { paddingBottom: space.l },
  run: { borderTopWidth: 1, borderTopColor: c.rule, paddingVertical: space.s },
  runHead: { flexDirection: "row", alignItems: "center", gap: space.m },
  day: { width: 36 },
  dow: { fontFamily: font.semi, fontSize: 11, lineHeight: 14, color: c.muted },
  dnum: { fontFamily: font.bold, fontSize: 19, lineHeight: 23, color: c.ink, fontVariant: ["tabular-nums"] },
  runFields: { paddingTop: space.xs, paddingBottom: space.s },
}));
