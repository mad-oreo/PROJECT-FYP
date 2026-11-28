// Step 1, Predict: the profile form (Streamlit page 1) and the four predicted times.
// The phone only collects the answers, sends them and shows what the server returns.
// Lists (sex, course, injury, distances) and number limits come from GET /meta; the engine's
// own message is shown when the server answers 400.
import React, { useState } from "react";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";

import { ApiError, getPrediction, postPrediction } from "@/api";
import { fmtPace, fmtTime } from "@/format";
import { Card, Choice, ErrorNotice, Field, Notice, PrimaryButton, Screen, ServerDown, colors } from "@/ui";
import { useLoad } from "@/useLoad";
import { useSession } from "@/session";
import type { CodeName, Meta, Prediction, ProfileBody, RunnerProfile } from "@/types";

/** The "no personal best" choice. It is sent as pb_distance = null. */
const NO_PB = "None";

type NumKey = "age" | "bmi" | "weekly_km" | "runs_per_week" | "long_run_km" | "resting_hr" | "experience_months";

// Streamlit page 1 labels and help text. `key` is also the name of the field's entry in meta.input_limits.
const NUM_FIELDS: { key: NumKey; label: string; kind: "integer" | "decimal"; help?: string }[] = [
  { key: "age", label: "Age (years)", kind: "integer" },
  { key: "bmi", label: "BMI (kg/m²)", kind: "decimal", help: "Weight in kg divided by height in metres squared." },
  { key: "weekly_km", label: "Weekly running (km)", kind: "decimal" },
  { key: "runs_per_week", label: "Runs per week", kind: "integer" },
  { key: "long_run_km", label: "Longest recent run (km)", kind: "decimal" },
  { key: "resting_hr", label: "Resting heart rate (bpm)", kind: "integer" },
  { key: "experience_months", label: "Running experience (months)", kind: "integer" },
];

/** Blank text gives null, unreadable text NaN, otherwise the number (a comma counts as the decimal point). */
function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}

const strings = (xs: string[]): CodeName[] => xs.map((x) => ({ code: x, name: x }));

/** Splits stored minutes into the three PB fields (the inverse of the server's h/min/s to minutes). */
function splitPb(minutes: number): { h: string; m: string; s: string } {
  const t = Math.round(minutes * 60);
  return { h: String(Math.floor(t / 3600)), m: String(Math.floor((t % 3600) / 60)), s: String(t % 60) };
}

function initialText(p: RunnerProfile | null, key: NumKey): string {
  return p ? String(p[key]) : "";
}

function limitHint(meta: Meta, key: string, help?: string): string {
  const lim = meta.input_limits[key];
  const range = lim ? `Allowed: ${lim[0]} to ${lim[1]}.` : "";
  return [help, range].filter(Boolean).join(" ");
}

// --- page ---------------------------------------------------------------------------------------

export default function PredictTab() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, reload } = useLoad(getPrediction);

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (metaError && !meta) {
    body = <ErrorNotice error={metaError} onRetry={reloadMeta} />;
  } else if (error && !data) {
    body = <ErrorNotice error={error} onRetry={reload} />;
  } else if (!meta || !data) {
    body = <ActivityIndicator style={{ marginTop: 24 }} />;
  } else {
    // A new runner or server remounts the form, so it never shows another runner's answers.
    body = <PredictForm key={`${serverUrl}|${slug}`} slug={slug} meta={meta} saved={data} />;
  }
  return <Screen>{body}</Screen>;
}

// --- form ---------------------------------------------------------------------------------------

function PredictForm({ slug, meta, saved }: { slug: string; meta: Meta; saved: Prediction }) {
  const { bump } = useSession();
  const p = saved.profile;
  const hadPb = p !== null && p.pb_minutes !== null;
  const pb0 = hadPb ? splitPb(p.pb_minutes as number) : { h: "", m: "", s: "" };

  const [nums, setNums] = useState<Record<NumKey, string>>({
    age: initialText(p, "age"),
    bmi: initialText(p, "bmi"),
    weekly_km: initialText(p, "weekly_km"),
    runs_per_week: initialText(p, "runs_per_week"),
    long_run_km: initialText(p, "long_run_km"),
    resting_hr: initialText(p, "resting_hr"),
    experience_months: initialText(p, "experience_months"),
  });
  const [gender, setGender] = useState(p ? p.gender : meta.genders[0]);
  const [course, setCourse] = useState(p ? p.course : meta.courses[0]);
  const [injury, setInjury] = useState(p ? p.injury_history : meta.injuries[0]);
  const [pbDist, setPbDist] = useState(hadPb ? (p as RunnerProfile).pb_distance : NO_PB);
  const [pbH, setPbH] = useState(pb0.h);
  const [pbM, setPbM] = useState(pb0.m);
  const [pbS, setPbS] = useState(pb0.s);
  const [tried, setTried] = useState(false);
  const [submitError, setSubmitError] = useState<ApiError | null>(null);
  const [result, setResult] = useState<Prediction>(saved);

  const distName = (code: string) => meta.distances.find((d) => d.code === code)?.name ?? code;
  const pbOptions: CodeName[] = [{ code: NO_PB, name: NO_PB }, ...meta.pb_distances.map((c) => ({ code: c, name: distName(c) }))];
  const hasPb = pbDist !== NO_PB;

  // Only "is this a number" is checked here; ranges are the server's call.
  const bad = (text: string) => {
    const v = parseNum(text);
    return v === null || Number.isNaN(v);
  };
  const pbBad = (text: string) => Number.isNaN(parseNum(text));
  const numError = (text: string) => (tried && bad(text) ? "Enter a number." : undefined);
  const pbError = (text: string) => (tried && pbBad(text) ? "Enter a number." : undefined);

  const submit = async () => {
    setTried(true);
    setSubmitError(null);
    if (NUM_FIELDS.some((f) => bad(nums[f.key])) || (hasPb && [pbH, pbM, pbS].some(pbBad))) return;
    const num = (k: NumKey) => Number(parseNum(nums[k]));
    const req: ProfileBody = {
      age: num("age"),
      bmi: num("bmi"),
      gender,
      weekly_km: num("weekly_km"),
      runs_per_week: num("runs_per_week"),
      long_run_km: num("long_run_km"),
      resting_hr: num("resting_hr"),
      experience_months: num("experience_months"),
      course,
      injury_history: injury,
      pb_distance: hasPb ? pbDist : null,
    };
    if (hasPb) {
      // A blank PB field is left out; the server reads it as 0.
      const h = parseNum(pbH);
      const m = parseNum(pbM);
      const s = parseNum(pbS);
      if (h !== null) req.pb_h = h;
      if (m !== null) req.pb_m = m;
      if (s !== null) req.pb_s = s;
    }
    try {
      const res = await postPrediction(slug, req);
      setResult(res);
      bump(); // Setup and the other tabs refetch
    } catch (e) {
      setSubmitError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    }
  };

  const marathon = result.times.find((t) => t.distance === "M");
  const others = result.times.filter((t) => t.distance !== "M");

  return (
    <>
      <Card title="Predict your race times">
        <Text style={styles.small}>
          Component 1 predicts your marathon time from 11 inputs. Riegel's formula then converts it to 5K, 10K and half-marathon times. A personal
          best from a 5K, 10K or half marathon is first converted to a marathon time the same way.
        </Text>

        <Field label={NUM_FIELDS[0].label} kind="integer" value={nums.age} onChangeText={(t) => setNums({ ...nums, age: t })} hint={limitHint(meta, "age")} error={numError(nums.age)} />
        <Choice label="Sex" options={strings(meta.genders)} value={gender} onChange={setGender} />
        {NUM_FIELDS.slice(1).map((f) => (
          <Field
            key={f.key}
            label={f.label}
            kind={f.kind}
            value={nums[f.key]}
            onChangeText={(t) => setNums({ ...nums, [f.key]: t })}
            hint={limitHint(meta, f.key, f.help)}
            error={numError(nums[f.key])}
          />
        ))}
        <Choice label="Race course" options={strings(meta.courses)} value={course} onChange={setCourse} />
        <Choice label="Injury history" options={strings(meta.injuries)} value={injury} onChange={setInjury} />

        <Choice label="Personal best distance" options={pbOptions} value={pbDist} onChange={setPbDist} />
        <Text style={styles.small}>Your best race time at any of the four distances. Pick None if you have not raced.</Text>
        {hasPb ? (
          <View style={styles.row}>
            <View style={styles.cell}>
              <Field label="PB h" kind="integer" value={pbH} onChangeText={setPbH} hint="Hours" error={pbError(pbH)} />
            </View>
            <View style={styles.cell}>
              <Field label="PB min" kind="integer" value={pbM} onChangeText={setPbM} hint="Minutes" error={pbError(pbM)} />
            </View>
            <View style={styles.cell}>
              <Field label="PB s" kind="integer" value={pbS} onChangeText={setPbS} hint="Seconds" error={pbError(pbS)} />
            </View>
          </View>
        ) : null}

        {tried && (NUM_FIELDS.some((f) => bad(nums[f.key])) || (hasPb && [pbH, pbM, pbS].some(pbBad))) ? (
          <Notice kind="warning">Fill in every field with a number first.</Notice>
        ) : null}
        {submitError ? (
          submitError.status === 0 ? (
            <ServerDown onRetry={submit} />
          ) : (
            <Notice kind="error">{submitError.message}</Notice>
          )
        ) : null}
        <PrimaryButton title="Predict my race times" onPress={submit} />
      </Card>

      {result.available && marathon ? (
        <>
          <Card title="Your predicted times">
            <Text style={styles.big}>{fmtTime(marathon.time_s)}</Text>
            <Text style={styles.bigLabel}>
              {marathon.name} · {fmtPace(marathon.pace_s_per_km)} pace
            </Text>
            <View style={styles.row}>
              {others.map((t) => (
                <View key={t.distance} style={[styles.cell, styles.mini]}>
                  <Text style={styles.miniName}>{t.name}</Text>
                  <Text style={styles.miniTime}>{fmtTime(t.time_s)}</Text>
                  <Text style={styles.miniPace}>{fmtPace(t.pace_s_per_km)} pace</Text>
                </View>
              ))}
            </View>
            <Text style={styles.small}>{result.error_note}</Text>
            {result.conversion_note ? <Text style={styles.small}>{result.conversion_note}</Text> : null}
          </Card>
          {result.out_of_range.map((w) => (
            <Notice key={w} kind="warning">
              {w}
            </Notice>
          ))}
          <Notice>Next: open the Setup tab to build your plan.</Notice>
        </>
      ) : null}
      <Text style={styles.small}>{meta.notice}</Text>
    </>
  );
}

const styles = StyleSheet.create({
  small: { fontSize: 12, lineHeight: 17, color: colors.muted },
  big: { fontSize: 40, fontWeight: "700", color: colors.text },
  bigLabel: { fontSize: 14, color: colors.muted },
  row: { flexDirection: "row", gap: 8 },
  cell: { flex: 1 },
  mini: { borderWidth: 1, borderColor: colors.border, borderRadius: 8, padding: 8, gap: 2 },
  miniName: { fontSize: 12, color: colors.muted },
  miniTime: { fontSize: 18, fontWeight: "700", color: colors.text },
  miniPace: { fontSize: 11, color: colors.muted },
});
