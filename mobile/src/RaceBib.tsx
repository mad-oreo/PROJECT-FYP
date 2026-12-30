import AsyncStorage from "@react-native-async-storage/async-storage";
import React, { useEffect, useState } from "react";
import { Animated, Pressable, Text, View } from "react-native";

import { fmtPace, fmtTime } from "./format";
import { useEntrance } from "./motion";
import { useSession } from "./session";
import { fonts, makeStyles, radius, useTheme } from "./theme";
import type { PredictedTime } from "./types";
import { Card, Field, Notice, PrimaryButton, Row, TripleStripe } from "./ui";

function FlipClock({ seconds }: { seconds: number }) {
  const styles = useStyles();
  const time = fmtTime(seconds).padStart(8, "0");
  const progress = useEntrance(720, time, true);
  return (
    <View accessible accessibilityLabel={time} style={styles.clock}>
      {Array.from(time, (digit, i) => {
        if (digit === ":") return <Text key={i} style={styles.colon}>:</Text>;
        const rotateX = progress.interpolate({
          inputRange: [i * .09, i * .09 + .28, i * .09 + .37],
          outputRange: ["-88deg", "5deg", "0deg"], extrapolate: "clamp",
        });
        return (
          <Animated.View key={i} style={[styles.flap, { transform: [{ perspective: 320 }, { rotateX }] }]}>
            <Text style={styles.digit} adjustsFontSizeToFit numberOfLines={1} maxFontSizeMultiplier={1.1}>{digit}</Text>
            <View style={styles.seam} />
          </Animated.View>
        );
      })}
    </View>
  );
}

// The key remounts the editor on a runner, server or distance change. Goals never enter training calculations.
export function RaceBib({ race, editable }: { race: PredictedTime; editable: boolean }) {
  const { serverUrl, slug } = useSession();
  const storageKey = JSON.stringify(["pacu.goal", serverUrl, slug, race.distance]);
  return <Bib key={storageKey} storageKey={storageKey} race={race} editable={editable} />;
}

function Bib({ storageKey, race, editable }: { storageKey: string; race: PredictedTime; editable: boolean }) {
  const styles = useStyles();
  const { type } = useTheme();
  const [goal, setGoal] = useState<number | null>(null);
  const [ready, setReady] = useState(!editable);
  const [draft, setDraft] = useState<string[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!editable) return;
    let active = true;
    AsyncStorage.getItem(storageKey).then((value) => {
      const n = Number(value);
      if (active && Number.isInteger(n) && n > 0 && n < 360000) setGoal(n);
    }).catch(() => {
      if (active) setError("Couldn’t load the goal on this device.");
    }).finally(() => { if (active) setReady(true); });
    return () => { active = false; };
  }, [editable, storageKey]);

  const updateGoal = async (next: number | null) => {
    setBusy(true);
    try {
      if (next === null) await AsyncStorage.removeItem(storageKey);
      else await AsyncStorage.setItem(storageKey, String(next));
      setGoal(next);
      setDraft(null);
      setError("");
    } catch {
      setError("Couldn’t save the change on this device. Try again.");
    } finally {
      setBusy(false);
    }
  };
  const save = async () => {
    if (!draft) return;
    const [h, m, s] = draft.map(Number);
    const seconds = h * 3600 + m * 60 + s;
    if (!draft.every((v) => /^\d{1,2}$/.test(v)) || m >= 60 || s >= 60 || seconds <= 0) {
      setError("Enter a positive finish time. Use 0–99 hours and 0–59 minutes and seconds.");
      return;
    }
    await updateGoal(seconds);
  };
  // Derive the exact distance from the unrounded prediction so race lengths stay server-defined.
  const pace = goal === null ? race.pace_s_per_km : goal / (race.time_s / race.pace_s_per_km);
  return (
    <>
      <View style={styles.hero}>
        <TripleStripe />
        <View style={styles.heroBody}>
          <View style={styles.bib}>
            <View style={[styles.hole, { top: 9, left: 9 }]} />
            <View style={[styles.hole, { top: 9, right: 9 }]} />
            <View style={[styles.hole, { bottom: 9, left: 9 }]} />
            <View style={[styles.hole, { bottom: 9, right: 9 }]} />
            <Text style={styles.bibEyebrow}>{goal === null ? "Predicted finish" : "My goal finish"}</Text>
            <Text style={styles.bibName}>{race.name}</Text>
            {ready ? <FlipClock seconds={goal ?? race.time_s} /> : <View style={styles.clock} />}
            <View style={styles.bibPace}>
              <Text style={styles.bibPaceLabel}>{goal === null ? "PACE" : "GOAL PACE"}</Text>
              <Text style={styles.bibPaceValue}>{fmtPace(pace)}</Text>
            </View>
            {goal !== null && <Text style={styles.estimate}>PACU prediction · {fmtTime(race.time_s)}</Text>}
          </View>
        </View>
      </View>
      {editable && ready && (draft ? (
        <Card title={race.name + " goal"}>
          <Row>
            {["Hours", "Minutes", "Seconds"].map((label, i) => (
              <Field key={label} label={label} kind="integer" value={draft[i]} editable={!busy}
                onChangeText={(v) => { setError(""); setDraft(draft.map((old, j) => i === j ? v : old)); }} />
            ))}
          </Row>
          <Text style={type.small}>Saved on this device for this runner and distance. Your prediction and training paces stay the same.</Text>
          {error ? <Notice kind="warning">{error}</Notice> : null}
          <PrimaryButton title="Save goal" busy={busy} onPress={save} />
          {goal !== null && <PrimaryButton title="Clear goal" secondary disabled={busy} onPress={() => updateGoal(null)} />}
          <Pressable accessibilityRole="button" disabled={busy} style={styles.edit} onPress={() => { setDraft(null); setError(""); }}>
            <Text style={type.label}>Cancel</Text>
          </Pressable>
        </Card>
      ) : (
        <>
          {error ? <Notice kind="warning">{error}</Notice> : null}
          <Pressable accessibilityRole="button" style={styles.edit} onPress={() => { setDraft(fmtTime(goal ?? race.time_s).split(":")); setError(""); }}>
            <Text style={type.label}>{goal === null ? "+ Set a finish goal" : "Edit finish goal"}</Text>
          </Pressable>
        </>
      ))}
    </>
  );
}

const BIB_RED = "#B81C25";
const useStyles = makeStyles(({ palette, shadow, outline }) => ({
  hero: { width: "100%", maxWidth: 560, alignSelf: "center", backgroundColor: palette.heroBg, borderRadius: radius.card, overflow: "hidden", boxShadow: shadow.red, marginRight: 4, marginBottom: 4, ...outline },
  heroBody: { padding: 14 },
  bib: { backgroundColor: palette.bib, borderRadius: 10, borderWidth: 1.5, borderColor: palette.bibInk, paddingVertical: 20, paddingHorizontal: 18, gap: 4 },
  hole: { position: "absolute", width: 9, height: 9, borderRadius: 5, backgroundColor: palette.heroBg, borderWidth: 1.5, borderColor: palette.bibInk },
  bibEyebrow: { fontFamily: fonts.heading, fontSize: 11, letterSpacing: 1.2, textTransform: "uppercase", color: BIB_RED },
  bibName: { fontFamily: fonts.heading, fontSize: 16, color: palette.bibInk },
  bibPace: { flexDirection: "row", alignSelf: "flex-start", alignItems: "center", gap: 7, backgroundColor: palette.periwinkle, borderWidth: 1.5, borderColor: palette.bibInk, paddingHorizontal: 12, paddingVertical: 6, borderRadius: radius.pill, marginTop: 6 },
  bibPaceLabel: { fontFamily: fonts.bodySemi, fontSize: 11, letterSpacing: 0.5, color: palette.bibInk },
  bibPaceValue: { fontFamily: fonts.heading, fontSize: 14, color: palette.bibInk },
  estimate: { color: palette.bibInk, fontFamily: fonts.label, fontSize: 13, marginTop: 6 },
  clock: { height: 58, flexDirection: "row", alignItems: "center", marginVertical: 6, gap: 2 },
  flap: { flex: 1, minWidth: 0, height: "100%", justifyContent: "center", borderRadius: 6, backgroundColor: palette.bibInk },
  digit: { color: palette.bib, fontFamily: fonts.display, textAlign: "center", fontSize: 29, fontVariant: ["tabular-nums"] },
  seam: { opacity: 0.55, position: "absolute", top: "50%", backgroundColor: palette.bibInk, height: 1, width: "100%" },
  colon: { fontFamily: fonts.display, color: palette.bibInk, fontSize: 23 },
  edit: { minHeight: 44, alignItems: "center", justifyContent: "center", backgroundColor: palette.tintSoft, borderRadius: 12 },
}));
