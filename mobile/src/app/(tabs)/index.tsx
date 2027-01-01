// Today: today's run, the week so far, paces, the next runs and the race. The server decides everything
// (today's run, heat level, adjusted paces); this screen only lays it out. The heat row is the only part
// that needs weather, so a weather failure shows a notice there and nothing else changes.
import { Image } from "expo-image";
import { useIsFocused, Redirect, router } from "expo-router";
import React, { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { ApiError, getHeat, getToday, resume } from "@/api";
import { PaceTiles, StepBar } from "@/charts";
import { fmtDate, fmtKm, fmtMin, fmtRange } from "@/format";
import { HeatChip, HeatSource } from "@/heat";
import { RunnerGuide } from "@/RunnerGuide";
import { useMotion, WeekProgress } from "@/motion";
import { useSession } from "@/session";
import { fonts, makeStyles, useTheme } from "@/theme";
import type { DayCell, HeatSession, HeatView, SessionDetail, TodayView } from "@/types";
import { Card, ErrorNotice, Loading, Notice, PrimaryButton, Screen, SessionCard, Section, StripeCard, ZonePill } from "@/ui";
import { useLoad } from "@/useLoad";

export default function TodayTab() {
  const { slug, runner, metaError, reloadMeta, bump } = useSession();
  const today = useLoad(getToday);
  // Always asked: with heat off the server answers {on: false} without fetching weather.
  const heat = useLoad(getHeat);
  const [resumeError, setResumeError] = useState<ApiError | null>(null);

  if (slug && !runner) {
    return <Screen0>{metaError ? <ErrorNotice error={metaError} onRetry={reloadMeta} /> : <Loading />}</Screen0>;
  }
  if (runner && !runner.has_prediction) return <Redirect href="/onboarding/predict" />;
  if (runner && !runner.has_plan) return <Redirect href="/onboarding/setup" />;
  if (!slug) {
    return (
      <Screen0>
        <Notice>Pick or create a runner in Settings to start.</Notice>
      </Screen0>
    );
  }

  const refresh = () => {
    today.reload();
    heat.reload();
  };
  const doResume = async () => {
    setResumeError(null);
    try {
      await resume(slug);
      bump(); // every tab refetches
    } catch (e) {
      setResumeError(e instanceof ApiError ? e : new ApiError(0, String(e)));
    }
  };

  const view = today.data;
  return (
    <Screen0 onRefresh={refresh} refreshing={(today.loading || heat.loading) && !!view}>
      {!view ? (
        today.error ? <ErrorNotice error={today.error} onRetry={today.reload} /> : <Loading />
      ) : (
        <TodayBody
          view={view}
          heat={!heat.error && heat.data?.on && heat.data.city === view.home_city ? heat.data : null}
          heatFailed={view.heat_on && !!heat.error}
          heatLoading={view.heat_on && heat.loading && !heat.error}
          onResume={doResume}
          resumeError={resumeError}
        />
      )}
    </Screen0>
  );
}

function Screen0({ children, onRefresh, refreshing }: { children: React.ReactNode; onRefresh?: () => void; refreshing?: boolean }) {
  const { runner } = useSession();
  return (
    <Screen title={runner ? "Hi, " + runner.name + "!" : "Today"} onRefresh={onRefresh} refreshing={refreshing}>
      {children}
    </Screen>
  );
}

type BodyProps = {
  view: TodayView;
  heat: HeatView | null;
  heatFailed: boolean;
  heatLoading: boolean;
  onResume: () => Promise<void>;
  resumeError: ApiError | null;
};

function TodayBody({ view, heat, heatFailed, heatLoading, onResume, resumeError }: BodyProps) {
  const { type } = useTheme();
  const styles = useStyles();
  const heatFor = (ref: string): HeatSession | undefined => heat?.sessions.find((h) => h.ref === ref);
  const first = view.today_sessions[0] ?? null;
  const today = view.days.find((d) => d.is_today);

  return (
    <>
      <RunnerGuide />
      {view.status === "paused" ? (
        <Card>
          {view.message ? <Notice kind="warning">{view.message}</Notice> : null}
          {resumeError ? <Notice kind="warning">{resumeError.message}</Notice> : null}
          <PrimaryButton title="I can run again: resume today" onPress={onResume} />
        </Card>
      ) : null}
      {view.status === "finished" ? <Notice>{view.message ?? "Your plan is finished."}</Notice> : null}
      {view.replan_note ? <Notice>{view.replan_note}</Notice> : null}

      {view.status === "active" && view.today_sessions.length === 0 ? (
        <StripeCard>
          <Text style={type.sectionLabel}>{`Today, ${fmtDate(view.today)}`}</Text>
          <Text style={type.cardTitle}>Rest day</Text>
          <Text style={type.bodySoft}>No run planned today. Rest is part of the plan.</Text>
        </StripeCard>
      ) : null}

      {view.status === "active"
        ? view.today_sessions.map((s) => (
            <TodayRun
              key={s.ref}
              s={s}
              logged={today?.session?.ref === s.ref ? today.logged : null}
              heat={heatFor(s.ref)}
              heatOn={!!heat?.on || heatFailed || heatLoading}
              heatFailed={heatFailed}
              heatLoading={heatLoading}
              attribution={heat?.attribution ?? null}
            />
          ))
        : null}

      {view.status === "active" && first ? (
        <PrimaryButton title={today?.logged ? "Edit today's log" : "Log today's run"} onPress={() => router.push("/log")} />
      ) : null}

      {view.week ? (
        <>
          <Section title="This week" aside={fmtRange(view.week.start_date, view.week.end_date)} />
          <Card tint>
            <Text style={type.small}>{`${view.week.label} · ${view.week.phase}`}</Text>
            <Text style={type.number}>
              {Math.round(view.week.logged_min)}
              <Text style={type.unit}>{` / ${Math.round(view.week.planned_min)} min`}</Text>
            </Text>
            <WeekProgress logged={view.week.logged_min} planned={view.week.planned_min} />
            <View style={styles.days}>
              {view.days.map((d) => (
                <DayBox key={d.date} d={d} />
              ))}
            </View>
          </Card>
        </>
      ) : null}

      <Section title="Your paces" aside="per km" />
      <Text style={type.small}>Pace is the time it takes to run one kilometre. A pace of 6:30 means 6 minutes and 30 seconds per km.</Text>
      <PaceTiles paces={view.paces} highlightZone={first?.zone ?? null} />

      {view.next_runs.length > 0 ? (
        <>
          <Section title="Next runs" />
          {view.next_runs.map((n) => {
            const h = heatFor(n.ref);
            return (
              <Pressable key={n.ref} onPress={() => router.push({ pathname: "/session/[ref]", params: { ref: n.ref } })} accessibilityRole="link" accessibilityLabel={`${n.title}, open details`}>
                <SessionCard date={n.date} title={n.title} detail={[fmtMin(n.planned_min), n.main_pace].filter(Boolean).join(" · ")} zone={n.zone}>
                  {h && h.level_label && h.colour ? <HeatChip level={h.advice?.heat_level} label={h.level_label} colour={h.colour} /> : null}
                  {h?.advice ? <HeatSource advice={h.advice} showCity /> : null}
                </SessionCard>
              </Pressable>
            );
          })}
        </>
      ) : null}

      <Section title="Race" />
      <StripeCard>
        <Text style={type.cardTitle}>{`${view.race.name} · ${fmtDate(view.race.date)}`}</Text>
        <Text style={type.bodySoft}>{`Predicted ${view.race.predicted_time} · ${view.race.race_pace}`}</Text>
        <Text style={type.number}>
          {view.race.days_left}
          <Text style={type.unit}>{" days to go"}</Text>
        </Text>
      </StripeCard>
    </>
  );
}

function runScene(title: string, logged: DayCell["logged"], animate: boolean) {
  if (logged?.done) {
    return {
      heading: "Run logged",
      source: animate ? require("@/assets/images/finish.webp") : require("@/assets/images/finish-still.webp"),
    };
  }
  if (logged) return { heading: "Run skipped", source: require("@/assets/images/stride-still.webp") };

  const kind = /^(easy|long|tempo|recovery)\b/i.exec(title)?.[1];
  return {
    heading: kind ? kind + " run" : "Today’s run",
    source: animate ? require("@/assets/images/stride.webp") : require("@/assets/images/stride-still.webp"),
  };
}

function TodayRun({ s, logged, heat, heatOn, heatFailed, heatLoading, attribution }: { s: SessionDetail; logged: DayCell["logged"]; heat?: HeatSession; heatOn: boolean; heatFailed: boolean; heatLoading: boolean; attribution: string | null }) {
  const { type, palette } = useTheme();
  const styles = useStyles();
  const open = () => router.push({ pathname: "/session/[ref]", params: { ref: s.ref } });
  const { reduced } = useMotion();
  const focused = useIsFocused();
  const scene = runScene(s.title, logged, focused && !reduced);
  const hasHeat = !!heat && !!heat.level_label && !!heat.colour;
  return (
    <StripeCard>
      <View style={styles.scene}>
        <Image
          accessible={false}
          source={scene.source}
          style={{ width: "100%", aspectRatio: 370 / 197 }}
          contentFit="cover"
        />
        <View style={styles.sceneText}>
          <ZonePill zone={s.zone} />
          <Text style={[type.pageTitle, styles.sceneTitle]} numberOfLines={1} adjustsFontSizeToFit maxFontSizeMultiplier={1.1}>
            {scene.heading}
          </Text>
        </View>
      </View>
      <View style={styles.head}>
        {[[fmtKm(s.km), "Distance"], [fmtMin(s.minutes), "Duration"], [s.main_pace, "Main pace"]].map(([value, label]) =>
          value ? <View key={label} style={styles.stat}>
            <Text style={styles.statValue} numberOfLines={1} adjustsFontSizeToFit>{value}</Text>
            <Text style={type.small}>{label}</Text>
          </View> : null
        )}
      </View>
      <Text style={type.label}>{s.title}</Text>
      <StepBar segments={s.segments} />
      {s.rpe_range ? <Text style={type.small}>{`Effort out of 10 · ${s.rpe_range[0]}–${s.rpe_range[1]}`}</Text> : null}
      {heatOn ? (
        <View style={styles.heatRow}>
          {heatFailed ? (
            <Notice kind="warning">Weather is unavailable, so there is no heat advice right now.</Notice>
          ) : hasHeat && heat ? (
            <Pressable onPress={open} accessibilityRole="link" accessibilityLabel="Heat advice for today's run, open details" style={styles.heatTap}>
              <HeatChip level={heat.advice?.heat_level} label={heat.level_label ?? ""} colour={heat.colour ?? palette.faint} />
              <Text style={type.bodySoft}>
                {heat.pace_adjusted ? `Heat pace ${heat.pace_adjusted}. ` : "Run by feel in this heat. "}
                {heat.best_start ? `Cooler at ${heat.best_start}.` : ""}
              </Text>
              {heat.advice ? <HeatSource advice={heat.advice} showCity /> : null}
              {attribution ? <Text style={type.small}>{attribution}</Text> : null}
            </Pressable>
          ) : heat?.advice ? (
            <Text style={type.bodySoft}>{heat.advice.user_message}</Text>
          ) : heatLoading ? (
            <Text style={type.small}>Checking the weather...</Text>
          ) : null}
        </View>
      ) : null}
      <Pressable onPress={open} accessibilityRole="link" accessibilityLabel="Session details">
        <Text style={[type.label, { color: palette.strong }]}>Details  →</Text>
      </Pressable>
    </StripeCard>
  );
}

function DayBox({ d }: { d: DayCell }) {
  const styles = useStyles();
  const { type } = useTheme();
  const text = d.logged ? (d.logged.done ? `✓ ${Math.round(d.logged.minutes ?? 0)}'` : "skip") : d.session ? `${Math.round(d.session.planned_min)}'` : "rest";
  return (
    <View style={[styles.day, d.is_today && styles.dayToday]} accessible accessibilityLabel={`${d.dow}${d.is_today ? " today" : ""}: ${text}`}>
      <Text style={type.small}>{d.dow}</Text>
      <Text style={type.label}>{text}</Text>
    </View>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  stat: { flex: 1, alignItems: "center", gap: 2 },
  statValue: { fontFamily: fonts.display, fontSize: 16, color: palette.ink, letterSpacing: -0.4 },
  head: { flexDirection: "row", alignItems: "center", gap: 8 },
  scene: { margin: -18, marginBottom: 0, backgroundColor: palette.periwinkle },
  sceneText: { position: "absolute", left: "5%", top: "8%", width: "49%", gap: 4 },
  sceneTitle: { fontSize: 25, lineHeight: 30, color: "#0E1E45", letterSpacing: -1, transform: [{ skewX: "-8deg" }] },
  heatRow: { gap: 6, borderTopWidth: 1, borderTopColor: palette.line, paddingTop: 10 },
  heatTap: { gap: 6 },
  days: { flexDirection: "row", gap: 4, marginTop: 10 },
  day: { flex: 1, alignItems: "center", paddingVertical: 6, borderRadius: 8, borderWidth: 1.5, borderColor: palette.line, backgroundColor: palette.card },
  dayToday: { borderColor: palette.strong, borderWidth: 2.5 },
}));
