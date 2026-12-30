// Day mode of the Log tab: pick a day of this week, say whether you ran it, save it. Each save goes straight into
// the runner's logs (POST /day). The week closes with the check-in at the bottom (POST /close-week), which keeps the
// saved runs as they are. The server checks every value; this file only shows the reply.
import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { ApiError, closeWeek, getWeek, postDay } from "@/api";
import { fmtDate, fmtDayParts, fmtKm, fmtMin } from "@/format";
import { HeatChip } from "@/heat";
import { RunSaved } from "@/motion";
import { RecordCard, recordKey } from "@/RecordCard";
import { useSession } from "@/session";
import { fonts, makeStyles, useTheme } from "@/theme";
import type { CodeName, DayBody, DayCell, LogWeather, Meta, RecordView, SavedLog, TodayView, WeekSession } from "@/types";
import { CheckIn, PAIN_TEXT } from "@/WeekForm";
import { Card, ErrorNotice, Field, Loading, Notice, PrimaryButton, Row, StepFirst, ToggleRow, ZonePill, Choice } from "@/ui";
import { useLoad } from "@/useLoad";

const YES_NO: CodeName[] = [
  { code: "yes", name: "Yes" },
  { code: "no", name: "No" },
];
const RPE_VALUES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10];
const TIME_FORMAT = /^\d{2}:\d{2}$/;

function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  return t === "" ? null : Number(t);
}
const isBad = (n: number | null): boolean => n !== null && Number.isNaN(n);
const asText = (n: number | null | undefined): string => (n === null || n === undefined ? "" : String(n));
const asError = (e: unknown): ApiError => (e instanceof ApiError ? e : new ApiError(0, String(e)));

/** Only run days of this week that are today or earlier can be logged. */
const selectable = (d: DayCell, today: string): boolean => d.session !== null && d.date <= today;

/** Today if it has a run, else the latest earlier day with one, else null. */
function defaultDate(days: DayCell[], today: string): string | null {
  const ok = days.filter((d) => selectable(d, today));
  const t = ok.find((d) => d.date === today);
  return t ? t.date : ok.length ? ok[ok.length - 1].date : null;
}

// --- pieces -------------------------------------------------------------------------------------

/** RPE 1 to 10. The target range of the session is tinted and named in the caption. */
function RpePicker({ value, onChange, range }: { value: number | null; onChange: (n: number) => void; range: [number, number] | null }) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <View style={styles.fieldGap}>
      <Text style={type.label}>Effort (RPE 1 to 10)</Text>
      <View style={styles.rpeRow}>
        {RPE_VALUES.map((n) => {
          const on = value === n;
          const target = range !== null && n >= range[0] && n <= range[1];
          return (
            <Pressable
              key={n}
              onPress={() => onChange(n)}
              accessibilityRole="button"
              accessibilityLabel={`Effort ${n}${target ? ", target" : ""}`}
              accessibilityState={{ selected: on }}
              style={[styles.rpe, target && styles.rpeTarget, on && styles.rpeOn]}
            >
              <Text style={[styles.rpeText, on && styles.rpeTextOn]}>{n}</Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={type.small}>{range ? `Target for this run: ${range[0]} to ${range[1]} (shaded).` : "How hard it felt, 1 easy to 10 all out."}</Text>
    </View>
  );
}

function WeatherLine({ weather }: { weather: LogWeather }) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <View style={styles.weather}>
      {weather.label && weather.colour ? <HeatChip level={weather.level} label={weather.label} colour={weather.colour} /> : null}
      <Text style={type.small}>
        {[
          weather.wbgt_mean !== null ? `WBGT ${weather.wbgt_mean.toFixed(1)}` : null,
          weather.replayed_from ? `replayed from ${fmtDate(weather.replayed_from)}` : null,
        ]
          .filter(Boolean)
          .join(" · ")}
      </Text>
    </View>
  );
}

// --- one planned run ----------------------------------------------------------------------------

type RunFormProps = { slug: string; session: WeekSession; dow: string; onSaved: (ref: string, ran: boolean) => void };

/** Keyed by session and saved log by the parent, so it starts fresh for every day. */
function RunForm({ slug, session, dow, onSaved }: RunFormProps) {
  const saved: SavedLog | null = session.saved;
  const [ran, setRan] = useState<boolean>(saved ? saved.done : true);
  const [minutes, setMinutes] = useState(asText(saved?.minutes));
  const [km, setKm] = useState(asText(saved?.km));
  const [rpe, setRpe] = useState<number | null>(saved?.rpe ?? null);
  const [start, setStart] = useState(saved?.start_time ?? "");
  const [indoor, setIndoor] = useState(saved?.indoor ?? false);
  const [tried, setTried] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const badMin = ran && isBad(parseNum(minutes));
  const badKm = ran && isBad(parseNum(km));
  const badTime = ran && start.trim() !== "" && !TIME_FORMAT.test(start.trim());

  const save = async () => {
    setTried(true);
    setError(null);
    if (badMin || badKm || badTime) return;
    const body: DayBody = ran
      ? { ref: session.ref, date: null, done: true, minutes: parseNum(minutes), km: parseNum(km), rpe, start_time: start.trim() || null, indoor }
      : { ref: session.ref, date: null, done: false, minutes: null, km: null, rpe: null, start_time: null, indoor: false };
    try {
      await postDay(slug, body);
      onSaved(session.ref, ran);
    } catch (e) {
      setError(asError(e));
    }
  };

  return (
    <Card>
      <Choice label="Did you run it?" options={YES_NO} value={ran ? "yes" : "no"} onChange={(c) => setRan(c === "yes")} />
      {ran ? (
        <>
          <Row>
            <Field label="Minutes" kind="decimal" unit="min" value={minutes} onChangeText={setMinutes} error={tried && badMin ? "Enter a number" : undefined} />
            <Field label="Distance" kind="decimal" unit="km" value={km} onChangeText={setKm} error={tried && badKm ? "Enter a number" : undefined} />
          </Row>
          <Field label="Start time (optional)" value={start} onChangeText={setStart} placeholder="06:30" hint="24-hour, like 06:30." error={tried && badTime ? "Use HH:MM, for example 06:30" : undefined} />
          <RpePicker value={rpe} onChange={setRpe} range={session.rpe_range} />
          <ToggleRow label="Treadmill (indoors)" value={indoor} onValueChange={setIndoor} />
        </>
      ) : null}
      {error ? <Notice kind="warning">{error.message}</Notice> : null}
      <PrimaryButton title={`Save ${dow}'s run`} onPress={save} />
    </Card>
  );
}

// --- extra run ----------------------------------------------------------------------------------

function ExtraForm({ slug, days, today, onSaved }: { slug: string; days: DayCell[]; today: string; onSaved: () => void }) {
  const { type } = useTheme();
  const options = days.filter((d) => d.date <= today);
  const [date, setDate] = useState(today);
  const [minutes, setMinutes] = useState("");
  const [km, setKm] = useState("");
  const [rpe, setRpe] = useState<number | null>(null);
  const [start, setStart] = useState("");
  const [indoor, setIndoor] = useState(false);
  const [tried, setTried] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const badMin = isBad(parseNum(minutes));
  const badKm = isBad(parseNum(km));
  const badTime = start.trim() !== "" && !TIME_FORMAT.test(start.trim());
  const chips: CodeName[] = options.map((d) => ({ code: d.date, name: `${d.dow} ${fmtDayParts(d.date).day}` }));

  const save = async () => {
    setTried(true);
    setError(null);
    if (badMin || badKm || badTime) return;
    try {
      await postDay(slug, { ref: null, date, done: true, minutes: parseNum(minutes), km: parseNum(km), rpe, start_time: start.trim() || null, indoor });
      onSaved();
    } catch (e) {
      setError(asError(e));
    }
  };

  return (
    <Card title="Extra run">
      <Choice label="Which day?" options={chips} value={date} onChange={setDate} />
      <Row>
        <Field label="Minutes" kind="decimal" unit="min" value={minutes} onChangeText={setMinutes} error={tried && badMin ? "Enter a number" : undefined} />
        <Field label="Distance" kind="decimal" unit="km" value={km} onChangeText={setKm} error={tried && badKm ? "Enter a number" : undefined} />
      </Row>
      <Field label="Start time (optional)" value={start} onChangeText={setStart} placeholder="06:30" hint="24-hour, like 06:30." error={tried && badTime ? "Use HH:MM, for example 06:30" : undefined} />
      <RpePicker value={rpe} onChange={setRpe} range={null} />
      <ToggleRow label="Treadmill (indoors)" value={indoor} onValueChange={setIndoor} />
      {error ? <Notice kind="warning">{error.message}</Notice> : null}
      <PrimaryButton title="Save extra run" onPress={save} />
      <Text style={type.small}>To change or remove an extra run, use Week.</Text>
    </Card>
  );
}

// --- close the week -----------------------------------------------------------------------------

type CloseProps = { slug: string; meta: Meta; label: string; title: string; weekStart: string; onClosed: (records: RecordView[]) => void };

/** The check-in alone: the runs saved above stay as they are; a planned run not saved counts as missed. */
function CloseWeekCard({ slug, meta, label, title, weekStart, onClosed }: CloseProps) {
  const [answers, setAnswers] = useState<number[]>(() => meta.recovery_questions.map(() => meta.default_recovery_answer));
  const [pain, setPain] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const close = async () => {
    setError(null);
    setBusy(true);
    try {
      // week_start: if an earlier tap already closed this week, the server refuses instead of closing the next one.
      const res = await closeWeek(slug, { recovery_answers: answers, pain, week_start: weekStart });
      onClosed(res.submitted);
    } catch (e) {
      setError(asError(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title={title}>
      <CheckIn meta={meta} answers={answers} setAnswers={setAnswers} />
      <ToggleRow label={PAIN_TEXT} value={pain} onValueChange={setPain} />
      {error ? <Notice kind="warning">{error.message}</Notice> : null}
      <PrimaryButton title={label} onPress={close} busy={busy} arrow />
    </Card>
  );
}

// --- the day screen -----------------------------------------------------------------------------

export function DayLog({ today }: { today: TodayView }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const { slug, bump, meta } = useSession();
  const { data: week, error, loading, reload } = useLoad(getWeek);
  const [picked, setPicked] = useState<string | null>(null);
  const [justSaved, setJustSaved] = useState<string | null>(null); // ref of the run saved a moment ago
  const [completed, setCompleted] = useState(false);
  const [extraOpen, setExtraOpen] = useState(false);
  const [extraSaved, setExtraSaved] = useState(false);
  const [closed, setClosed] = useState<RecordView[]>([]); // the record of the week just closed here

  if (!slug) return <Notice>Pick or create a runner in Settings to start.</Notice>;
  if (error && !week) {
    return error.status === 409 ? <StepFirst message={error.message} hint="Build your plan first: Settings, then Rebuild plan." /> : <ErrorNotice error={error} onRetry={reload} />;
  }
  if (!week) return <Loading />;

  const todayIso = today.today;
  const sel = picked && today.days.some((d) => d.date === picked && selectable(d, todayIso)) ? picked : defaultDate(today.days, todayIso);
  const cell = today.days.find((d) => d.date === sel) ?? null;
  const session = cell?.session ? week.sessions.find((s) => s.ref === cell.session!.ref) ?? null : null;

  const pick = (date: string) => {
    setPicked(date);
    setJustSaved(null);
    setExtraSaved(false);
    setClosed([]);
  };
  const saved = (ref: string, ran: boolean) => {
    setCompleted(ran);
    setJustSaved(ref);
    setExtraSaved(false);
    setClosed([]);
    bump(); // Today and the header refetch; this screen's two loads do too
  };

  return (
    <>
      {closed.map((r) => (
        <RecordCard key={recordKey(r)} rec={r} />
      ))}
      <Text style={type.small}>{`Week ${today.week?.label ?? ""}. Each run you save is added to your log. Your plan changes once a week, when you close the week.`}</Text>
      {error ? <ErrorNotice error={error} onRetry={reload} /> : null}
      <View style={styles.strip}>
        {today.days.map((d) => {
          const on = d.date === sel;
          const ok = selectable(d, todayIso);
          const mark = d.logged ? (d.logged.done ? "done" : "skipped") : d.session ? "to do" : "rest";
          return (
            <Pressable
              key={d.date}
              disabled={!ok}
              onPress={() => pick(d.date)}
              accessibilityRole="button"
              accessibilityLabel={`${d.dow} ${fmtDate(d.date)}, ${d.session ? d.session.title : "no run planned"}, ${mark}`}
              accessibilityState={{ selected: on, disabled: !ok }}
              style={[styles.day, on && styles.dayOn, !ok && styles.dayOff]}
            >
              <Text style={[styles.dayDow, on && styles.dayTextOn]}>{d.dow}</Text>
              <Text style={[styles.dayNum, on && styles.dayTextOn]}>{fmtDayParts(d.date).day}</Text>
              <Text style={[styles.dayMark, on && styles.dayTextOn]}>{mark}</Text>
            </Pressable>
          );
        })}
      </View>

      {session && cell ? (
        <>
          <Card tint>
            <View style={styles.planTop}>
              <Text style={type.cardTitle}>{session.title}</Text>
              <ZonePill zone={session.zone} />
            </View>
            <Text style={type.small}>{`${fmtDate(session.date)} · planned ${fmtMin(session.planned_min)} · ${fmtKm(session.planned_km)}`}</Text>
          </Card>
          <RunForm key={`${session.ref}|${JSON.stringify(session.saved)}`} slug={slug} session={session} dow={cell.dow} onSaved={saved} />
          {justSaved === session.ref ? (completed ? <RunSaved /> : <Notice kind="success">Saved as skipped.</Notice>) : null}
          {session.saved?.weather ? <WeatherLine weather={session.saved.weather} /> : null}
        </>
      ) : (
        <Notice>No run planned on or before today yet. You can still add an extra run below.</Notice>
      )}

      {extraSaved ? <RunSaved /> : null}
      {extraOpen ? (
        <ExtraForm
          slug={slug}
          days={today.days}
          today={todayIso}
          onSaved={() => {
            setExtraOpen(false);
            setExtraSaved(true);
            setJustSaved(null);
            setClosed([]);
            bump();
          }}
        />
      ) : (
        <PrimaryButton title="+ Add a run that wasn't in the plan" secondary onPress={() => setExtraOpen(true)} />
      )}
      {meta && today.week && today.close_label ? (
        <CloseWeekCard
          key={`${today.week.label}|${today.week.start_date}`}
          slug={slug}
          meta={meta}
          title={`Close week ${today.week.label}`}
          label={today.close_label}
          weekStart={today.week.start_date}
          onClosed={(records) => {
            setClosed(records);
            setPicked(null);
            setJustSaved(null);
            setExtraSaved(false);
            bump(); // every tab refetches: the clock moved to the next week
          }}
        />
      ) : null}
      {loading ? <Text style={[type.small, { color: palette.muted }]}>Updating…</Text> : null}
    </>
  );
}

const useStyles = makeStyles(({ palette, outline }) => ({
  strip: { flexDirection: "row", gap: 5 },
  day: { flex: 1, minHeight: 64, borderRadius: 12, alignItems: "center", justifyContent: "center", paddingVertical: 6, backgroundColor: palette.white, ...outline },
  dayOn: { backgroundColor: palette.red },
  dayOff: { opacity: 0.45 },
  dayDow: { fontFamily: fonts.heading, fontSize: 11, color: palette.muted },
  dayNum: { fontFamily: fonts.display, fontSize: 18, color: palette.ink },
  dayMark: { fontFamily: fonts.heading, fontSize: 9, color: palette.muted },
  dayTextOn: { color: palette.white },
  planTop: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  fieldGap: { gap: 6 },
  rpeRow: { flexDirection: "row", gap: 4 },
  rpe: { flex: 1, minHeight: 44, borderRadius: 10, alignItems: "center", justifyContent: "center", backgroundColor: palette.white, borderWidth: 1.5, borderColor: palette.line },
  rpeTarget: { backgroundColor: palette.tint, borderColor: palette.strong },
  rpeOn: { backgroundColor: palette.red, borderColor: palette.outlineColor },
  rpeText: { fontFamily: fonts.display, fontSize: 15, color: palette.inkSoft },
  rpeTextOn: { color: palette.white },
  weather: { flexDirection: "row", alignItems: "center", gap: 10, flexWrap: "wrap" },
}));
