// Onboarding step 1, Predict: the profile form (Streamlit page 1) and the four predicted times.
// The phone only collects the answers, sends them and shows what the server returns.
// Lists (sex, course, injury, distances) and number limits come from GET /meta; the engine's
// own message is shown when the server answers 400.
import { router } from "expo-router";
import React, { useRef, useState } from "react";
import { ScrollViewInstance, StyleSheet, Text, View } from "react-native";

import { ApiError, getPrediction, postPrediction } from "@/api";
import { fmtPace, fmtTime } from "@/format";
import { fonts, makeStyles, radius, useTheme } from "@/theme";
import { Card, Choice, ErrorNotice, Field, Loading, Notice, PrimaryButton, Row, Screen, Section, ServerDown, TripleStripe } from "@/ui";
import { useLoad } from "@/useLoad";
import { useSession } from "@/session";
import type { CodeName, Meta, Prediction, PredictedTime, ProfileBody, RunnerProfile } from "@/types";

/** The "no personal best" choice. It is sent as pb_distance = null. */
const NO_PB = "None";

type NumKey = "age" | "bmi" | "weekly_km" | "runs_per_week" | "long_run_km" | "resting_hr" | "experience_months";

// Streamlit page 1 labels and help text (the unit moved into the box). `key` is also the name of the
// field's entry in meta.input_limits.
const NUM_FIELDS: Record<NumKey, { label: string; unit: string; kind: "integer" | "decimal"; help?: string }> = {
  age: { label: "Age", unit: "years", kind: "integer" },
  bmi: { label: "BMI", unit: "kg/m²", kind: "decimal", help: "Weight in kg divided by height in metres squared." },
  weekly_km: { label: "Weekly running", unit: "km", kind: "decimal" },
  runs_per_week: { label: "Runs per week", unit: "runs", kind: "integer" },
  long_run_km: { label: "Longest recent run", unit: "km", kind: "decimal" },
  resting_hr: { label: "Resting heart rate", unit: "bpm", kind: "integer" },
  experience_months: { label: "Running experience", unit: "months", kind: "integer" },
};
const NUM_KEYS = Object.keys(NUM_FIELDS) as NumKey[];

/** Blank text gives null, unreadable text NaN, otherwise the number (a comma counts as the decimal point). */
function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}

const strings = (xs: string[]): CodeName[] => xs.map((x) => ({ code: x, name: x }));

function initialText(p: RunnerProfile | null, key: NumKey): string {
  return p ? String(p[key]) : "";
}

function limitHint(meta: Meta, key: string, help?: string): string {
  const lim = meta.input_limits[key];
  const range = lim ? `Allowed: ${lim[0]} to ${lim[1]}.` : "";
  return [help, range].filter(Boolean).join(" ");
}

// --- page ---------------------------------------------------------------------------------------

export default function PredictScreen() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, reload } = useLoad(getPrediction);
  const scroll = useRef<ScrollViewInstance>(null);

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (metaError && !meta) {
    body = <ErrorNotice error={metaError} onRetry={reloadMeta} />;
  } else if (error && !data) {
    body = <ErrorNotice error={error} onRetry={reload} />;
  } else if (!meta || !data) {
    body = <Loading />;
  } else {
    // A new runner or server remounts the form, so it never shows another runner's answers.
    body = <PredictForm key={`${serverUrl}|${slug}`} slug={slug} meta={meta} saved={data} onPredicted={() => scroll.current?.scrollTo({ y: 0, animated: true })} />;
  }
  return (
    <Screen eyebrow="Step 1 of 3 · Predict" title="Let's predict your race time" scrollRef={scroll}>
      {body}
    </Screen>
  );
}

// --- form ---------------------------------------------------------------------------------------

function PredictForm({ slug, meta, saved, onPredicted }: { slug: string; meta: Meta; saved: Prediction; onPredicted: () => void }) {
  const styles = useStyles();
  const { type } = useTheme();
  const { bump } = useSession();
  const p = saved.profile;
  const pb0 = saved.pb_hms; // the server splits the saved personal best into hours, minutes and seconds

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
  const [pbDist, setPbDist] = useState(p && pb0 ? p.pb_distance : NO_PB);
  const [pbH, setPbH] = useState(pb0 ? String(pb0.h) : "");
  const [pbM, setPbM] = useState(pb0 ? String(pb0.m) : "");
  const [pbS, setPbS] = useState(pb0 ? String(pb0.s) : "");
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
    if (NUM_KEYS.some((k) => bad(nums[k])) || (hasPb && [pbH, pbM, pbS].some(pbBad))) return;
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
      onPredicted();
      router.replace("/onboarding/setup");
    } catch (e) {
      setSubmitError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    }
  };

  /** One number field from NUM_FIELDS. */
  const num = (k: NumKey) => {
    const f = NUM_FIELDS[k];
    return (
      <Field
        label={f.label}
        unit={f.unit}
        kind={f.kind}
        value={nums[k]}
        onChangeText={(t) => setNums({ ...nums, [k]: t })}
        hint={limitHint(meta, k, f.help)}
        error={numError(nums[k])}
      />
    );
  };

  const marathon = result.times.find((t) => t.distance === "M");
  const others = result.times.filter((t) => t.distance !== "M");

  return (
    <>
      <Text style={type.bodySoft}>
        Component 1 predicts your marathon time from 11 inputs. Riegel's formula then converts it to 5K, 10K and half-marathon times. A personal best
        from a 5K, 10K or half marathon is first converted to a marathon time the same way.
      </Text>

      {result.available && marathon ? (
        <>
          <Hero main={marathon} />
          <Section title="Your full range" />
          <View style={styles.tiles}>
            {others.map((t) => (
              <View key={t.distance} style={styles.tile}>
                <View style={styles.tileChip}>
                  <Text style={styles.tileChipText}>
                    {t.name}
                  </Text>
                </View>
                <Text style={styles.tileTime} numberOfLines={1} adjustsFontSizeToFit>
                  {fmtTime(t.time_s)}
                </Text>
                <Text style={type.small}>{fmtPace(t.pace_s_per_km)}</Text>
              </View>
            ))}
          </View>
          <Notice>{result.error_note}</Notice>
          {result.conversion_note ? <Notice>{result.conversion_note}</Notice> : null}
          {result.out_of_range.map((w) => (
            <Notice key={w} kind="warning">
              {w}
            </Notice>
          ))}
          <PrimaryButton title="Continue to plan setup" onPress={() => router.replace("/onboarding/setup")} arrow />
          <Section title="Your details" aside="change and predict again" />
        </>
      ) : null}

      <Card title="About you">
        <Row>
          {num("age")}
          {num("bmi")}
        </Row>
        <Choice label="Sex" options={strings(meta.genders)} value={gender} onChange={setGender} />
      </Card>

      <Card title="Your running">
        <Row>
          {num("weekly_km")}
          {num("runs_per_week")}
        </Row>
        <Row>
          {num("long_run_km")}
          {num("resting_hr")}
        </Row>
        {num("experience_months")}
        <Choice label="Race course" options={strings(meta.courses)} value={course} onChange={setCourse} />
        <Choice label="Injury history" options={strings(meta.injuries)} value={injury} onChange={setInjury} />
      </Card>

      <Card title="Personal best" aside="optional">
        <Choice label="Distance" options={pbOptions} value={pbDist} onChange={setPbDist} />
        <Text style={type.small}>Your best race time at any of the four distances. Pick None if you have not raced.</Text>
        {hasPb ? (
          <Row>
            <Field label="Hours" unit="h" kind="integer" value={pbH} onChangeText={setPbH} error={pbError(pbH)} />
            <Field label="Minutes" unit="min" kind="integer" value={pbM} onChangeText={setPbM} error={pbError(pbM)} />
            <Field label="Seconds" unit="s" kind="integer" value={pbS} onChangeText={setPbS} error={pbError(pbS)} />
          </Row>
        ) : null}
      </Card>

      {tried && (NUM_KEYS.some((k) => bad(nums[k])) || (hasPb && [pbH, pbM, pbS].some(pbBad))) ? (
        <Notice kind="warning">Fill in every field with a number first.</Notice>
      ) : null}
      {submitError ? submitError.status === 0 ? <ServerDown onRetry={submit} /> : <Notice kind="error">{submitError.message}</Notice> : null}
      <PrimaryButton title={result.available ? "Predict again" : "Predict my race time"} onPress={submit} arrow />
      <Text style={type.small}>{meta.notice}</Text>
    </>
  );
}

/** The prediction card: a white race bib with four pin holes on a navy card with the triple stripe. */
function Hero({ main }: { main: PredictedTime }) {
  const styles = useStyles();
  return (
    <View style={styles.hero}>
      <TripleStripe />
      <View style={styles.heroBody}>
        <View style={styles.bib}>
          <View style={[styles.hole, { top: 9, left: 9 }]} />
          <View style={[styles.hole, { top: 9, right: 9 }]} />
          <View style={[styles.hole, { bottom: 9, left: 9 }]} />
          <View style={[styles.hole, { bottom: 9, right: 9 }]} />
          <Text style={styles.bibEyebrow}>Predicted finish</Text>
          <Text style={styles.bibName}>{main.name}</Text>
          <Text style={styles.bibTime} numberOfLines={1} adjustsFontSizeToFit>
            {fmtTime(main.time_s)}
          </Text>
          <View style={styles.bibPace}>
            <Text style={styles.bibPaceLabel}>PACE</Text>
            <Text style={styles.bibPaceValue}>{fmtPace(main.pace_s_per_km)}</Text>
          </View>
        </View>
      </View>
    </View>
  );
}

// The bib is light in both modes, so its text colours are fixed (navy, slate, dark red), not themed.
const BIB_SLATE = "#55617E";
const BIB_RED = "#B81C25";

const useStyles = makeStyles(({ palette, shadow, outline }) => ({
  hero: { backgroundColor: palette.heroBg, borderRadius: radius.card, overflow: "hidden", boxShadow: shadow.red, marginRight: 4, marginBottom: 4, ...outline },
  heroBody: { padding: 14 },
  bib: { backgroundColor: palette.bib, borderRadius: 10, borderWidth: 1.5, borderColor: palette.bibInk, paddingVertical: 20, paddingHorizontal: 28, gap: 4 },
  hole: { position: "absolute", width: 9, height: 9, borderRadius: 5, backgroundColor: palette.heroBg, borderWidth: 1.5, borderColor: palette.bibInk },
  bibEyebrow: { fontFamily: fonts.heading, fontSize: 11, letterSpacing: 1.2, textTransform: "uppercase", color: BIB_RED },
  bibName: { fontFamily: fonts.heading, fontSize: 16, color: palette.bibInk },
  bibTime: { fontFamily: fonts.display, fontSize: 54, lineHeight: 62, letterSpacing: -1.5, color: palette.bibInk },
  bibPace: { flexDirection: "row", alignSelf: "flex-start", alignItems: "center", gap: 7, backgroundColor: palette.periwinkle, borderWidth: 1.5, borderColor: palette.bibInk, paddingHorizontal: 12, paddingVertical: 6, borderRadius: radius.pill, marginTop: 6 },
  bibPaceLabel: { fontFamily: fonts.bodySemi, fontSize: 11, letterSpacing: 0.5, color: palette.bibInk },
  bibPaceValue: { fontFamily: fonts.heading, fontSize: 14, color: palette.bibInk },

  tiles: { flexDirection: "row", gap: 10 },
  tile: { flex: 1, minWidth: 0, alignItems: "center", gap: 8, backgroundColor: palette.card, borderRadius: radius.card, paddingVertical: 14, paddingHorizontal: 8, ...outline },
  tileChip: { backgroundColor: palette.tint, borderRadius: 12, borderWidth: 1.5, borderColor: palette.outlineColor, paddingHorizontal: 10, paddingVertical: 3, maxWidth: "100%" },
  tileChipText: { fontFamily: fonts.heading, fontSize: 11, lineHeight: 14, textAlign: "center", color: palette.onTint },
  tileTime: { fontFamily: fonts.display, fontSize: 19, letterSpacing: -0.4, color: palette.ink },
}));
