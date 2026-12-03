// Step 1, Predict (timing-sheet layout). Same data and requests as the classic Predict tab
// (src/app/(tabs)/index.tsx): the phone collects the answers, sends them and shows the reply.
// The result reads like a race result line: the marathon time large, the other distances as splits.
import { router } from "expo-router";
import React, { useRef, useState } from "react";
import { ScrollViewInstance, Text, View } from "react-native";

import { ApiError, getPrediction, postPrediction } from "@/api";
import { fmtPace, fmtTime } from "@/format";
import { useSession } from "@/session";
import type { CodeName, Meta, Prediction, PredictedTime, ProfileBody, RunnerProfile } from "@/types";
import { useLoad } from "@/useLoad";
import { font, makeV2Styles, space, useV2 } from "@/v2/theme";
import { Button, Choice, Field, Loading, LoadError, Note, NoRunner, Page, Row, Section, ServerDown, V2 } from "@/v2/ui";

const NO_PB = "None";

type NumKey = "age" | "bmi" | "weekly_km" | "runs_per_week" | "long_run_km" | "resting_hr" | "experience_months";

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

function parseNum(text: string): number | null {
  const t = text.trim().replace(",", ".");
  if (t === "") return null;
  return Number(t);
}

const strings = (xs: string[]): CodeName[] => xs.map((x) => ({ code: x, name: x }));
const initialText = (p: RunnerProfile | null, key: NumKey): string => (p ? String(p[key]) : "");

function limitHint(meta: Meta, key: string, help?: string): string {
  const lim = meta.input_limits[key];
  const range = lim ? `Allowed ${lim[0]} to ${lim[1]}.` : "";
  return [help, range].filter(Boolean).join(" ");
}

export default function PredictTab() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, reload } = useLoad(getPrediction);
  const scroll = useRef<ScrollViewInstance>(null);

  let body: React.ReactNode;
  if (!slug) body = <NoRunner />;
  else if (metaError && !meta) body = <LoadError error={metaError} onRetry={reloadMeta} />;
  else if (error && !data) body = <LoadError error={error} onRetry={reload} />;
  else if (!meta || !data) body = <Loading what="your profile" />;
  else body = <PredictForm key={`${serverUrl}|${slug}`} slug={slug} meta={meta} saved={data} onPredicted={() => scroll.current?.scrollTo({ y: 0, animated: true })} />;

  return (
    <Page title="Predict" step="1 of 5" scrollRef={scroll}>
      {body}
    </Page>
  );
}

function PredictForm({ slug, meta, saved, onPredicted }: { slug: string; meta: Meta; saved: Prediction; onPredicted: () => void }) {
  const { type } = useV2();
  const { bump } = useSession();
  const p = saved.profile;
  const pb0 = saved.pb_hms;

  const [nums, setNums] = useState<Record<NumKey, string>>(() => {
    const o = {} as Record<NumKey, string>;
    for (const k of NUM_KEYS) o[k] = initialText(p, k);
    return o;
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

  const bad = (text: string) => {
    const v = parseNum(text);
    return v === null || Number.isNaN(v);
  };
  const pbBad = (text: string) => Number.isNaN(parseNum(text));
  const anyBad = NUM_KEYS.some((k) => bad(nums[k])) || (hasPb && [pbH, pbM, pbS].some(pbBad));

  const submit = async () => {
    setTried(true);
    setSubmitError(null);
    if (anyBad) return;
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
      bump();
      onPredicted();
    } catch (e) {
      setSubmitError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    }
  };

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
        error={tried && bad(nums[k]) ? "enter a number." : undefined}
      />
    );
  };

  const marathon = result.times.find((t) => t.distance === "M");
  const others = result.times.filter((t) => t.distance !== "M");
  const how =
    "Component 1 predicts your marathon time from 11 inputs. Riegel's formula then converts it to 5K, 10K and half-marathon times. A personal best from a 5K, 10K or half marathon is first converted to a marathon time the same way.";

  return (
    <>
      {result.available && marathon ? (
        <>
          <Result main={marathon} others={others} />
          <Section gap={space.m}>
            <Note>{result.error_note}</Note>
            {result.conversion_note ? <Note>{result.conversion_note}</Note> : null}
            {result.out_of_range.map((w) => (
              <Note key={w} kind="warning">
                {w}
              </Note>
            ))}
            <Button title="Next: set up your plan" secondary onPress={() => router.navigate(V2.setup)} />
          </Section>
        </>
      ) : (
        <Text style={type.soft}>{how}</Text>
      )}

      <Section title={result.available ? "Your details" : "About you"} aside={result.available ? "change and predict again" : undefined}>
        <Row>
          {num("age")}
          {num("bmi")}
        </Row>
        <Choice label="Sex" options={strings(meta.genders)} value={gender} onChange={setGender} />
      </Section>

      <Section title="Your running">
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
      </Section>

      <Section title="Personal best" aside="optional">
        <Choice label="Distance" options={pbOptions} value={pbDist} onChange={setPbDist} />
        <Text style={type.small}>Your best race time at any of the four distances. Pick None if you have not raced.</Text>
        {hasPb ? (
          <Row>
            <Field label="Hours" unit="h" kind="integer" value={pbH} onChangeText={setPbH} error={tried && pbBad(pbH) ? "not a number" : undefined} />
            <Field label="Minutes" unit="min" kind="integer" value={pbM} onChangeText={setPbM} error={tried && pbBad(pbM) ? "not a number" : undefined} />
            <Field label="Seconds" unit="s" kind="integer" value={pbS} onChangeText={setPbS} error={tried && pbBad(pbS) ? "not a number" : undefined} />
          </Row>
        ) : null}
      </Section>

      <Section gap={space.m}>
        {tried && anyBad ? <Note kind="warning">Fill in every field with a number first. The fields marked Error need fixing.</Note> : null}
        {submitError ? submitError.status === 0 ? <ServerDown onRetry={submit} /> : <Note kind="error">{submitError.message}</Note> : null}
        <Button title={result.available ? "Predict again" : "Predict my race time"} onPress={submit} />
        {result.available ? <Text style={type.small}>{how}</Text> : null}
        <Text style={type.small}>{meta.notice}</Text>
      </Section>
    </>
  );
}

/** The result line: the marathon large (the one number the runner came for), the shorter distances as splits. */
function Result({ main, others }: { main: PredictedTime; others: PredictedTime[] }) {
  const s = useStyles();
  const { type } = useV2();
  return (
    <View style={s.result}>
      <View>
        <Text style={type.label}>{`Predicted ${main.name.toLowerCase()} finish`}</Text>
        <Text style={type.numBig} numberOfLines={1} adjustsFontSizeToFit accessibilityLabel={`Predicted ${main.name}: ${fmtTime(main.time_s)}`}>
          {fmtTime(main.time_s)}
        </Text>
        <Text style={type.soft}>{`${fmtPace(main.pace_s_per_km)} average pace`}</Text>
      </View>
      <View style={s.splits}>
        <View style={s.splitHead}>
          <Text style={[s.colHead, s.flex]}>Distance</Text>
          <Text style={[s.colHead, s.colTime]}>Time</Text>
          <Text style={[s.colHead, s.colPace]}>Pace</Text>
        </View>
        {others.map((t) => (
          <View key={t.distance} style={s.split}>
            <Text style={[type.body, s.flex]}>{t.name}</Text>
            <Text style={[type.num, s.colTime]}>{fmtTime(t.time_s)}</Text>
            <Text style={[type.small, s.colPace]}>{fmtPace(t.pace_s_per_km)}</Text>
          </View>
        ))}
      </View>
    </View>
  );
}

const useStyles = makeV2Styles(({ c }) => ({
  flex: { flex: 1, minWidth: 0 },
  result: { gap: space.xl },
  splits: { borderTopWidth: 1, borderTopColor: c.ink },
  splitHead: { flexDirection: "row", paddingVertical: space.s, borderBottomWidth: 1, borderBottomColor: c.rule },
  colHead: { fontFamily: font.semi, fontSize: 12, color: c.muted },
  split: { flexDirection: "row", alignItems: "baseline", paddingVertical: space.m, borderBottomWidth: 1, borderBottomColor: c.rule },
  colTime: { width: 84, textAlign: "right" },
  colPace: { width: 80, textAlign: "right", fontVariant: ["tabular-nums"] },
}));
