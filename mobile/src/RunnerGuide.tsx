import AsyncStorage from "@react-native-async-storage/async-storage";
import { Image } from "expo-image";
import { router, useIsFocused } from "expo-router";
import { useEffect, useState } from "react";
import { Modal, Pressable, ScrollView, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useSession } from "@/session";
import { fonts, makeStyles, useTheme } from "@/theme";
import { PrimaryButton } from "@/ui";

// Examples stay independent of the runner's real data, including on rest days.
const steps = [
  {
    name: "Today", screen: "Hi, Aina!", sub: "Friday, 1 January · Week 3",
    title: "Start with today’s run",
    body: "Check the distance, duration and pace. Here, 7:00/km means seven minutes per kilometre. Open Details for the warm-up, main run and cool-down.",
    question: "What else is on Today?",
    detail: "Z2 is an easy effort zone. Scroll down for weekly minutes, pace zones, upcoming runs and your race countdown. Rest days appear here too.",
  },
  {
    name: "Heat advice", screen: "Session details", sub: "Easy run · Kuala Lumpur",
    title: "Check the heat before you go",
    body: "Open heat advice on Today. Swipe across the hours to compare conditions and find a cooler start. Look for indoor options too.",
    question: "What does WBGT mean?",
    detail: "Wet-bulb globe temperature estimates heat stress. Check the heat level and suggested effort for your start time. Turn on heat advice and set your city and usual start time in Settings.",
    card: "Heat at 18:00", tag: "Level 4", rows: [["Cooler start", "07:00 · 24.0°"], ["Alternative", "Treadmill"]],
  },
  {
    name: "Plan", screen: "Training plan", sub: "Half marathon · 8 weeks",
    title: "See the week ahead",
    body: "Tap a bar in Plan to see that week’s runs. Compare distances and check the pace zones for each part of your run.",
    question: "How was my plan built?",
    detail: "PACU uses your race distance, dates, easy pace, weekly running and preferred long-run day. You can rebuild your plan in Settings if your schedule changes.",
    card: "Weekly km", tag: "Week 3", rows: [["Fri · Easy run", "6.0 km"], ["Sun · Long run", "10.0 km"]],
  },
  {
    name: "Log", screen: "Log a run", sub: "Day mode · Friday, 1 January",
    title: "Record what you did",
    body: "Pick a day in Log. Enter your actual time, distance and effort, then save. Choose No for a missed run. You can also add an unplanned run.",
    question: "How do I rate effort?",
    detail: "RPE is how hard the run felt, from 1 for very easy to 10 for all out. Add your start time or mark a treadmill run. Save a completed run to see the celebration on Today.",
    card: "Did you run it?", tag: "Yes", rows: [["Duration", "42 min"], ["Distance", "6.0 km"], ["Effort (RPE)", "4 / 10"], ["Start time", "07:00"]],
  },
  {
    name: "Weekly check-in", screen: "Log your week", sub: "Week 3 · Sunday, 3 January",
    title: "Close the week",
    body: "Review your saved runs and answer the recovery and pain questions. Close the week to update the next one. Saving a single run won’t close your week.",
    question: "Can I log everything at once?",
    detail: "Choose Week in Log to enter all sessions and submit your check-in together. If your plan is paused, you can log a rest week or resume when you’re ready.",
    card: "Weekly check-in", tag: "Week 3", rows: [["Runs logged", "3 of 3"], ["Training time", "154 min"], ["Recovery", "4 / 5"], ["Pain or injury", "No"]],
  },
  {
    name: "Adapt", screen: "How your plan adapted", sub: "Week 3 · Check-in complete",
    title: "Understand what changed",
    body: "After your weekly check-in, open Adapt to see whether your plan changed and why. Go back to Plan to see the updated sessions.",
    question: "What if my week stays the same?",
    detail: "Your check-in can leave the plan unchanged. Select a past week to review your runs and see how training and recovery affected the decision.",
    card: "Next week", tag: "Adjusted", rows: [["Planned time", "140 min"], ["Updated time", "126 min"], ["Change", "−14 min"], ["Recovery", "Lower this week"]],
  },
  {
    name: "Predict", screen: "Race times", sub: "Personal best · Half marathon",
    title: "Explore your race times",
    body: "Tap another distance to see its finish time and pace. Set a personal goal for comparison. Open Prediction notes to see how the estimate was calculated.",
    question: "Do logged runs change the prediction?",
    detail: "Predictions use your profile and optional personal best. Use Redo prediction to update them. A finish goal stays on this device and doesn’t change your plan.",
    card: "Predicted finish", tag: "Half marathon", rows: [["5K · 10K · Marathon", "Other times"], ["Prediction notes", "⌄"]],
  },
  {
    name: "Settings", screen: "Settings", sub: "Runner profile · Aina",
    title: "Make PACU yours",
    body: "Use the gear to switch profiles, choose Day or Week logging, change heat settings, pick a theme or reduce motion. Replay this guide here anytime.",
    question: "Where are the other settings?",
    detail: "Redo your prediction or rebuild your plan under setup. Demo clock advances the training date. Layout opens the alternate interface. Server lets you test or change the connection.",
    card: "Preferences", tag: "⚙", rows: [["Heat advice", "On"], ["Log opens on", "Day"], ["Appearance", "System"]],
  },
];

const tabs = [
  { label: "Today", icon: "◎", page: 1 }, { label: "Plan", icon: "▦", page: 3 },
  { label: "Log", icon: "✎", page: 4 }, { label: "Adapt", icon: "↻", page: 6 },
  { label: "Predict", icon: "⏱︎", page: 7 },
];

export function RunnerGuide({ replay = false }: { replay?: boolean }) {
  const { serverUrl, slug, runner } = useSession();
  const key = JSON.stringify(["pacu.guide.v1", serverUrl, slug]);
  const focused = useIsFocused();
  const [openFor, setOpenFor] = useState<string | null>(null);
  useEffect(() => {
    if (replay || !slug || !focused) return;
    let active = true;
    AsyncStorage.getItem(key).then((seen) => {
      if (active && !seen) setOpenFor(key);
    }).catch(() => {}); // Settings still offers manual replay if storage is blocked.
    return () => { active = false; };
  }, [focused, key, replay, slug]);

  const close = (completed: boolean) => {
    setOpenFor(null);
    if (slug) void AsyncStorage.setItem(key, "1").catch(() => {});
    if (replay && completed && runner?.has_plan) router.dismissTo("/");
  };
  return (
    <>
      {replay && <PrimaryButton title="Replay the guide" secondary onPress={() => setOpenFor(key)} />}
      {focused && openFor === key && (
        <Modal visible animationType="none" onRequestClose={() => close(false)}>
          <Tour close={close} canGoHome={!!runner?.has_plan} />
        </Modal>
      )}
    </>
  );
}

function Tour({ close, canGoHome }: { close: (completed: boolean) => void; canGoHome: boolean }) {
  const styles = useStyles();
  const { type, palette } = useTheme();
  const insets = useSafeAreaInsets();
  const [page, setPage] = useState(0);
  const [expanded, setExpanded] = useState(false);
  const step = steps[Math.max(0, page - 1)];
  const last = page === steps.length;
  const go = (next: number) => { setExpanded(false); setPage(next); };
  return (
    <View style={[styles.root, { paddingTop: insets.top, paddingBottom: insets.bottom }]}>
      <ScrollView key={page} contentContainerStyle={styles.content}>
        <View style={styles.preview}>
          <View style={styles.row}>
            <Text style={styles.brand}><Text style={{ color: palette.red }}>{"/// "}</Text>PACU</Text>
            <Text style={type.small}>Sample profile</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="Settings guide" style={styles.gear} onPress={() => go(steps.length)}>
              <Text style={[type.pageTitle, last && styles.accent]}>⚙</Text>
            </Pressable>
          </View>
          <Text style={type.pageTitle}>{step.screen}</Text>
          <Text style={type.small}>{step.sub}</Text>
          <View style={[styles.example, page > 0 && styles.focus]}>
            <Example step={step} restart={() => go(0)} />
          </View>
        </View>
        <View style={styles.sheet}>
          <View style={styles.row}>
            <Text style={[type.eyebrow, styles.accent, styles.flex]}>{page ? `${page} / ${steps.length} · ${step.name}` : "First run · PACU guide"}</Text>
            <Pressable accessibilityRole="button" onPress={() => close(false)} style={styles.touch}><Text style={type.label}>Skip tour</Text></Pressable>
          </View>
          {page > 0 && <View style={styles.meter}>{steps.map((s, i) => <View key={s.name} style={[styles.tick, i < page && styles.filled]} />)}</View>}
          <Text accessibilityRole="header" accessibilityLiveRegion="polite" style={styles.heading}>{page ? step.title : "Ready for your first run?"}</Text>
          <Text style={type.bodySoft}>{page ? step.body : "Take a quick tour of your plan, learn how to log a run and see what changes after your weekly check-in."}</Text>
          {page > 0 && (
            <Pressable accessibilityRole="button" aria-expanded={expanded} onPress={() => setExpanded(!expanded)} style={styles.touch}>
              <Text style={[type.label, styles.accent]}>{expanded ? "▾ " : "▸ "}{step.question}</Text>
            </Pressable>
          )}
          {expanded && <Text style={type.bodySoft}>{step.detail}</Text>}
        </View>
      </ScrollView>
      <View style={styles.footer}>
        <View style={styles.actions}>
          {page > 0 && <PrimaryButton secondary title="Back" onPress={() => go(page - 1)} />}
          <View style={styles.flex}>
            <PrimaryButton arrow title={!page ? "Start the tour" : !last ? "Next" : canGoHome ? "Go to Today" : "Finish"} onPress={() => last ? close(true) : go(page + 1)} />
          </View>
        </View>
        {!page && <Text style={[type.small, styles.center]}>You can replay the tour in Settings.</Text>}
      </View>
      <View style={styles.nav}>
        {tabs.map((tab, i) => {
          const on = !last && Math.max(page, 1) >= tab.page && page < (tabs[i + 1]?.page ?? steps.length);
          return (
            <Pressable key={tab.label} accessibilityRole="button" accessibilityLabel={tab.label + " guide"} accessibilityState={{ selected: on }} onPress={() => go(tab.page)} style={styles.tab}>
              <Text style={[styles.icon, on && styles.filled, on && { color: palette.onStrong }]}>{tab.icon}</Text>
              <Text style={[styles.tabText, on && styles.accent]}>{tab.label}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

function Example({ step, restart }: { step: typeof steps[number]; restart: () => void }) {
  const styles = useStyles();
  const { type, palette } = useTheme();
  if (!step.card) return (
    <>
      <View>
        <Image accessible={false} source={require("@/assets/images/stride-still.webp")} style={{ width: "100%", aspectRatio: 370 / 197 }} />
        <View style={styles.overlay}><Text style={styles.zone}>Z2</Text><Text style={styles.run}>Easy run</Text></View>
      </View>
      <View style={styles.stats}>
        {[["6.0 km", "Distance"], ["42 min", "Duration"], ["7:00/km", "Main pace"]].map(([value, label]) =>
          <View key={label} style={styles.tab}><Text style={type.cardTitle}>{value}</Text><Text style={type.small}>{label}</Text></View>)}
      </View>
    </>
  );
  const heat = step.name === "Heat advice";
  const bars = heat ? [24.2, 24.1, 24, 24.7, 26.9, 29.5] : [15, 18, 22, 16, 24, 28, 19, 12];
  return (
    <View style={styles.inner}>
      <View style={styles.row}><Text style={[type.cardTitle, styles.flex]}>{step.card}</Text><Text style={styles.chip}>{step.tag}</Text></View>
      {(heat || step.name === "Plan") && (
        <View style={styles.chart}>
          {bars.map((v, i) => (
            <View key={i} style={styles.tab}>
              <Text style={styles.tabText}>{heat ? v.toFixed(1) : v}</Text>
              <View style={{ width: "100%", borderRadius: 4, height: heat ? 40 : v * 2,
                backgroundColor: heat ? (i < 4 ? "#96ccfa" : i === 4 ? "#ffd33c" : "#ff970c") : i === 2 ? palette.red : palette.strong }} />
              <Text style={styles.tabText}>{heat ? String(i + 5).padStart(2, "0") : "W" + (i + 1)}</Text>
            </View>
          ))}
        </View>
      )}
      {step.name === "Predict" && <View style={styles.bib}><Text style={type.number}>2:05:47</Text><Text style={type.label}>5:58/km</Text></View>}
      {step.rows.map(([label, value]) => (
        <View key={label} style={[styles.row, styles.line]}><Text style={[type.bodySoft, styles.flex]}>{label}</Text><Text style={type.label}>{value}</Text></View>
      ))}
      {step.name === "Settings" && <Pressable style={styles.bib} accessibilityRole="button" onPress={restart}><Text style={[type.label, styles.accent]}>Replay the guide ↻</Text></Pressable>}
    </View>
  );
}

const useStyles = makeStyles(({ palette, type }) => ({
  root: { flex: 1, backgroundColor: palette.bg },
  content: { flexGrow: 1, width: "100%", maxWidth: 510, alignSelf: "center" },
  preview: { paddingHorizontal: 18, paddingTop: 6, paddingBottom: 20, gap: 5 },
  row: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap" },
  flex: { flex: 1 },
  center: { textAlign: "center" },
  brand: { fontFamily: fonts.display, fontSize: 21, color: palette.ink, transform: [{ skewX: "-10deg" }] },
  gear: { minWidth: 44, minHeight: 44, justifyContent: "center", alignItems: "center" },
  example: { borderRadius: 20, overflow: "hidden", backgroundColor: palette.card, marginTop: 10, borderWidth: 2, borderColor: palette.line },
  focus: { borderColor: palette.strong },
  overlay: { position: "absolute", top: "10%", left: "6%", gap: 4 },
  zone: { ...type.label, color: "#0E1E45", backgroundColor: "#62D6A2", alignSelf: "flex-start", paddingHorizontal: 9, borderRadius: 10 },
  run: { ...type.pageTitle, color: "#0E1E45", transform: [{ skewX: "-8deg" }] },
  stats: { flexDirection: "row", paddingVertical: 12 },
  inner: { padding: 15, gap: 11, minHeight: 214, justifyContent: "center" },
  chip: { ...type.label, color: palette.strong, backgroundColor: palette.tint, borderRadius: 16, paddingHorizontal: 10, paddingVertical: 5 },
  chart: { flexDirection: "row", alignItems: "flex-end", gap: 4 },
  line: { borderTopWidth: 1, borderTopColor: palette.line, paddingTop: 9 },
  bib: { alignItems: "center", backgroundColor: palette.tint, borderRadius: 12, padding: 13 },
  sheet: { backgroundColor: palette.card, borderTopLeftRadius: 24, borderTopRightRadius: 24, borderTopWidth: 1, borderColor: palette.line, paddingHorizontal: 20, paddingTop: 6, paddingBottom: 6, gap: 6, flexGrow: 1 },
  touch: { justifyContent: "center", minHeight: 44 },
  accent: { color: palette.strong },
  heading: { ...type.pageTitle, fontSize: 22, lineHeight: 28 },
  meter: { flexDirection: "row", gap: 4, marginBottom: 6 },
  tick: { height: 4, borderRadius: 3, backgroundColor: palette.line, flex: 1 },
  filled: { backgroundColor: palette.strong },
  footer: { width: "100%", maxWidth: 510, alignSelf: "center", backgroundColor: palette.card, paddingHorizontal: 20, paddingBottom: 10, gap: 6 },
  actions: { flexDirection: "row", gap: 12, marginTop: 9, marginBottom: 6 },
  nav: { flexDirection: "row", backgroundColor: palette.card, borderTopWidth: 1, borderColor: palette.line, paddingVertical: 10 },
  tab: { flex: 1, alignItems: "center", gap: 4 },
  icon: { ...type.label, backgroundColor: palette.tint, paddingHorizontal: 9, paddingVertical: 4, borderRadius: 8, fontSize: 16 },
  tabText: { fontFamily: fonts.heading, fontSize: 11, color: palette.muted },
}));
