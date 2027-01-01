import { setupHelp } from "@/setupHelp";
import { TimerField } from "@/TimerField";
import { Expand, Reveal } from "@/motion";
// Onboarding step 1, Predict: the profile form (Streamlit page 1) and the four predicted times.
// The phone only collects the answers, sends them and shows what the server returns.
// Lists (sex, course, injury, distances) and number limits come from GET /meta; the engine's
// own message is shown when the server answers 400.
import { FormSteps } from "@/FormSteps";
import { router } from "expo-router";
import React, { useRef, useState } from "react";
import { ScrollViewInstance, Text, View } from "react-native";

import { ApiError, getPrediction, postPrediction } from "@/api";
import { fonts, makeStyles, radius, useTheme } from "@/theme";
import { Card, Choice, ErrorNotice, Field, Loading, Notice, PrimaryButton, Row, Screen, ServerDown } from "@/ui";
import { useLoad } from "@/useLoad";
import { useSession } from "@/session";
import type { CodeName, Meta, Prediction, ProfileBody, RunnerProfile } from "@/types";
import { PredictionView } from "@/prediction";

/** The "no personal best" choice. It is sent as pb_distance = null. */
const NO_PB = "None";

type NumKey = "age" | "weight_kg" | "height_cm" | "weekly_km" | "runs_per_week" | "long_run_km" | "resting_hr" | "experience_months";

// Streamlit page 1 labels and help text (the unit moved into the box). `key` is also the name of the
// field's entry in meta.input_limits.
const NUM_FIELDS: Record<NumKey, { label: string; unit: string; kind: "integer" | "decimal"; help?: string }> = {
  age: { label: "Age", unit: "years", kind: "integer" },
  weight_kg: { label: "Weight", unit: "kg", kind: "decimal" },
  height_cm: { label: "Height", unit: "cm", kind: "decimal" },
  weekly_km: { label: "Weekly running", help: "Add up a typical week. Three 5 km runs make 15 km.", unit: "km", kind: "decimal" },
  runs_per_week: { label: "Runs per week", unit: "runs", kind: "integer" },
  long_run_km: { label: "Longest recent run", help: "Distance of a single run.", unit: "km", kind: "decimal" },
  resting_hr: { label: "Resting heart rate", help: "Your pulse in beats per minute while resting. Check your watch for resting HR.", unit: "bpm", kind: "integer" },
  experience_months: { label: "Running experience", unit: "months", kind: "integer" },
};
const PAGES: NumKey[][] = [
  ["age", "weight_kg", "height_cm"],
  ["weekly_km", "runs_per_week", "long_run_km", "experience_months"],
  ["resting_hr"],
];

/** Blank text gives null, unreadable text NaN, otherwise the number (a comma counts as the decimal point). */
function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}

const strings = (xs: string[]): CodeName[] => xs.map((x) => ({ code: x, name: x }));

function initialText(p: RunnerProfile | null, key: NumKey): string {
  const v = p?.[key];
  return v === null || v === undefined ? "" : String(v);
}

function calcBmi(weightText: string, heightText: string, meta: Meta): number | null {
  const w = parseNum(weightText);
  const h = parseNum(heightText);
  if (w === null || h === null || !Number.isFinite(w) || !Number.isFinite(h)) return null;
  const wLim = meta.input_limits.weight_kg;
  const hLim = meta.input_limits.height_cm;
  if (wLim ? w < wLim[0] || w > wLim[1] : w <= 0) return null;
  if (hLim ? h < hLim[0] || h > hLim[1] : h <= 0) return null;
  return Math.round((w / ((h / 100) ** 2)) * 10) / 10;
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
    body = <PredictForm key={`${serverUrl}|${slug}`} slug={slug} meta={meta} saved={data} scrollTop={() => scroll.current?.scrollTo({ y: 0, animated: false })} />;
  }
  return (
    <Screen eyebrow="Race prediction" title="Let's predict your race time" scrollRef={scroll}>
      {body}
    </Screen>
  );
}

// --- form ---------------------------------------------------------------------------------------

function PredictForm({ slug, meta, saved, scrollTop }: { slug: string; meta: Meta; saved: Prediction; scrollTop: () => void }) {
  const styles = useStyles();
  const { type } = useTheme();
  const { bump } = useSession();
  const p = saved.profile;
  const pb0 = saved.pb_hms; // the server splits the saved personal best into hours, minutes and seconds

  const [nums, setNums] = useState<Record<NumKey, string>>({
    age: initialText(p, "age"),
    weight_kg: initialText(p, "weight_kg"),
    height_cm: initialText(p, "height_cm"),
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
  const [page, setPage] = useState(saved.available ? 3 : 0);
  const [tried, setTried] = useState(false);
  const [submitError, setSubmitError] = useState<ApiError | null>(null);
  const [result, setResult] = useState<Prediction>(saved);

  const distName = (code: string) => meta.distances.find((d) => d.code === code)?.name ?? code;
  const pbOptions: CodeName[] = [{ code: NO_PB, name: NO_PB }, ...meta.pb_distances.map((c) => ({ code: c, name: distName(c) }))];
  const hasPb = pbDist !== NO_PB;

  const liveBmi = calcBmi(nums.weight_kg, nums.height_cm, meta);
  const bmiHint =
    liveBmi === null && p && (p.weight_kg === null || p.height_cm === null)
      ? limitHint(meta, "bmi", `Saved BMI: ${p.bmi.toFixed(1)} kg/m². Enter weight and height to recalculate.`)
      : limitHint(meta, "bmi", "Calculated automatically from weight and height.");

  const numError = (key: NumKey) => {
    const v = parseNum(nums[key]);
    if (v === null || !Number.isFinite(v)) return "Enter a number.";
    if (NUM_FIELDS[key].kind === "integer" && !Number.isInteger(v)) return "Enter a whole number.";
    const range = meta.input_limits[key];
    if (range && (v < range[0] || v > range[1])) return "Enter a value from " + range[0] + " to " + range[1] + ".";
  };
  const pbBad = (text: string) => {
    const v = parseNum(text);
    return v !== null && (!Number.isInteger(v) || v < 0);
  };
  const invalidTime = hasPb && [pbH, pbM, pbS].every(t => !parseNum(t));

  const go = (next: number) => {
    setSubmitError(null);
    setTried(false);
    setPage(next);
    scrollTop();
  };

  const submit = async () => {
    setTried(true);
    setSubmitError(null);
    if (PAGES[page].some(numError)) return;
    if (page < 2) return go(page + 1);
    if (hasPb && (invalidTime || [pbH, pbM, pbS].some(pbBad))) return;
    const num = (k: NumKey) => Number(parseNum(nums[k]));
    const req: ProfileBody = {
      age: num("age"),
      weight_kg: num("weight_kg"),
      height_cm: num("height_cm"),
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
      go(3);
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
        help={setupHelp[k]}
        unit={f.unit}
        kind={f.kind}
        value={nums[k]}
        onChangeText={(t) => setNums({ ...nums, [k]: t })}
        hint={limitHint(meta, k, f.help)}
        error={tried ? numError(k) : undefined}
      />
    );
  };

  if (page === 3) {
    return (
      <>
        <PredictionView result={result} />
        <Text style={type.bodySoft}>
          <Text style={type.label}>What’s next? </Text>
          These times are estimates based on your profile. Check your details, then choose the race you want to train for.
        </Text>
        <PrimaryButton title="Continue to plan setup" onPress={() => router.replace("/onboarding/setup")} arrow />
        <PrimaryButton title="Edit my details" secondary onPress={() => go(0)} />
      </>
    );
  }

  return (
    <Reveal replay={page} gap={14}>
      <FormSteps page={page} names={["Your details", "Typical week", "Race background"]} />
      {page === 0 ? (
        <Card title="About you">
          {num("age")}
          <Row>
            {num("weight_kg")}
            {num("height_cm")}
          </Row>
          <View
            style={styles.bmiBox}
            accessible
            accessibilityLabel={`BMI auto-calculated: ${liveBmi !== null ? `${liveBmi.toFixed(1)} kg per square metre` : "enter weight and height"}. ${bmiHint}`}
          >
            <View style={styles.bmiTop}>
              <Text style={type.label}>Body mass index (BMI)</Text>
              <Text style={liveBmi !== null ? styles.bmiValue : styles.bmiPlaceholder}>
                {liveBmi !== null ? `${liveBmi.toFixed(1)} kg/m²` : "Enter weight & height"}
              </Text>
            </View>
            <Text style={type.small}>{bmiHint}</Text>
          </View>
          <Choice label="Sex" help={setupHelp.sex} options={strings(meta.genders)} value={gender} onChange={setGender} />
        </Card>
      ) : page === 1 ? (
        <Card title="Your running">
          {num("weekly_km")}
          {num("runs_per_week")}
          {num("long_run_km")}
          {num("experience_months")}
        </Card>
      ) : (
        <>
          <Card title="Your running history">
            {num("resting_hr")}
            <Choice label="Race course" help={setupHelp.course} options={strings(meta.courses)} value={course} onChange={setCourse} />
            <Text style={type.small}>Choose the terrain closest to your race route.</Text>
            <Choice label="Injury history" help={setupHelp.injury} options={strings(meta.injuries)} value={injury} onChange={setInjury} />
          </Card>
          <Card title="Personal best" aside="optional">
            <Choice label="Distance" help={setupHelp.distance} options={pbOptions} value={pbDist} onChange={setPbDist} />
            <Text style={type.small}>Your best race time at any of the four distances. Pick None if you have not raced.</Text>
            <Expand open={hasPb}>
              <TimerField label="Finish time" help={setupHelp.finish} value={[pbH, pbM, pbS].join(":")}
                onChange={time => {
                  const [hours, minutes, seconds] = time.split(":");
                  setPbH(hours);
                  setPbM(minutes);
                  setPbS(seconds);
                }} />
            </Expand>
          </Card>
          {tried && invalidTime ? <Notice kind="warning">Enter a finish time or choose None.</Notice> : null}
        </>
      )}
      {submitError ? submitError.status === 0 ? <ServerDown onRetry={submit} /> : <Notice kind="error">{submitError.message}</Notice> : null}
      <PrimaryButton title={page < 2 ? "Next" : result.available ? "Predict again" : "Predict my race time"} onPress={submit} arrow />
      {page > 0 ? <PrimaryButton secondary title="Back" onPress={() => go(page - 1)} /> : null}
      {page === 2 ? <Text style={type.small}>{meta.notice}</Text> : null}
    </Reveal>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  bmiBox: {
    backgroundColor: palette.tintSoft,
    borderColor: palette.tintBorder,
    borderWidth: 1.5,
    borderRadius: radius.control,
    padding: 12,
    gap: 4,
  },
  bmiTop: {
    flexDirection: "row",
    alignItems: "baseline",
    justifyContent: "space-between",
    flexWrap: "wrap",
    gap: 8,
  },
  bmiValue: { fontFamily: fonts.heading, fontSize: 16, color: palette.strong },
  bmiPlaceholder: { fontFamily: fonts.bodySemi, fontSize: 13.5, color: palette.muted },
}));
