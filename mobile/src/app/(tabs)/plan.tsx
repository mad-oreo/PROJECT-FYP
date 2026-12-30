// Plan tab: weekly km bar chart (current plan, km run, weeks PACU changed, phases), the chosen week's
// sessions as cards and the paces table. Shows the server's plan view as it is: the phone computes nothing.
import React, { useMemo, useState } from "react";
import { Pressable, Text, View } from "react-native";

import { getPlan } from "@/api";
import { KmChart } from "@/charts";
import { capitalize, fmtDate, fmtKm, fmtMin, fmtRange } from "@/format";
import { useSession } from "@/session";
import { fonts, makeStyles, useTheme } from "@/theme";
import type { Msg, PlanSession, PlanView, PlanWeek } from "@/types";
import { Card, ErrorNotice, Loading, Notice, Pill, Screen, Section, SessionCard, StepFirst, ZonePill } from "@/ui";
import { useLoad } from "@/useLoad";

// --- page ---------------------------------------------------------------------------------------

export default function PlanTab() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, loading, reload } = useLoad(getPlan);

  let body: React.ReactNode;
  if (!slug) {
    body = <Notice>Pick or create a runner in Settings to start.</Notice>;
  } else if (metaError && !meta) {
    body = <ErrorNotice error={metaError} onRetry={reloadMeta} />;
  } else if (error && !data) {
    // 409 "Do 2 · Plan setup first." is a prompt for the earlier step, not a failure.
    body =
      error.status === 409 ? (
        <StepFirst message={error.message} hint="Build your plan first: Settings, then Rebuild plan." />
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!data) {
    body = <Loading />;
  } else {
    // Another runner or server remounts the view, so no expanded week carries over.
    body = (
      <>
        {error ? <ErrorNotice error={error} onRetry={reload} /> : null /* a failed refresh, old data still shown */}
        <PlanBody key={`${serverUrl}|${slug}`} plan={data} />
      </>
    );
  }
  return (
    <Screen eyebrow="Plan" title="Training plan" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Screen>
  );
}

// --- plan ---------------------------------------------------------------------------------------

function Notes({ items, kind }: { items: Msg[]; kind: "warning" | "info" }) {
  return (
    <>
      {items.map((m, i) => (
        <Notice key={`${m.code}-${i}`} kind={kind}>
          {m.message}
        </Notice>
      ))}
    </>
  );
}

function PlanBody({ plan }: { plan: PlanView }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const f = plan.facts;
  const weeks = plan.weeks;
  const currentIndex = weeks.findIndex((w) => w.is_current);
  // The pick is kept by start date; a date no longer in the plan falls back to the current week, then week 0.
  const [pickedDate, setPickedDate] = useState<string | null>(null);
  const pickedIndex = pickedDate ? weeks.findIndex((w) => w.start_date === pickedDate) : -1;
  const at = pickedIndex >= 0 ? pickedIndex : currentIndex >= 0 ? currentIndex : 0;
  const week: PlanWeek | undefined = weeks[at];
  // Km run by week start (a lookup for display, nothing is calculated).
  const ran = useMemo(() => {
    const m = new Map<string, number>();
    for (const p of plan.km_series.ran) m.set(p.start_date, p.km);
    return m;
  }, [plan.km_series.ran]);

  if (weeks.length === 0) return <Notice>No plan yet. Build one in Settings, then Rebuild plan.</Notice>;

  return (
    <>
      <Text style={type.small}>{`${f.race_name} on ${fmtDate(f.race_date)} ${f.race_date.slice(0, 4)} · ${f.weeks} weeks${f.status === "PAUSED" ? " · paused" : ""}`}</Text>

      <Card title="Weekly km" aside="Tap a bar">
        <KmChart
          weeks={weeks.map((w) => w.km)}
          ran={weeks.map((w) => ran.get(w.start_date) ?? null)}
          currentIndex={at}
          eased={weeks.map((w) => w.c3_changes.length > 0)}
          phases={weeks.map((w) => capitalize(w.pacu_phase.slice(0, 2)))}
          labels={weeks.map((w) => w.label)}
          onSelect={(i) => setPickedDate(weeks[i].start_date)}
        />
        {week && <Text style={type.label} accessibilityLiveRegion="polite">{`Week ${week.label} · ${fmtKm(week.km)} · ${fmtRange(week.start_date, week.end_date)}`}</Text>}
        <View style={styles.legend}>
          <LegendItem color={palette.periwinkle} text="Planned" />
          <LegendItem color={palette.strong} text="Ran" />
          <LegendItem color={palette.red} text="Selected week" />
          <LegendItem color={palette.amber} text="Changed by PACU" round />
        </View>
        <Text style={type.small}>Phase under each bar: Ba base, Bu build, Pe peak, Ta taper.</Text>
      </Card>

      <Card title="Pace zones" aside="per km" style={styles.paces}>
        {plan.paces.map((p) => {
          const zone = p.label.match(/^Z[1-5]\b/)?.[0];
          return (
            <View key={p.label} style={styles.paceRow}>
              {zone ? <ZonePill zone={zone} /> : <Pill text="Race" tone="teal" />}
              <Text style={[type.bodySoft, styles.flex]}>{zone ? capitalize(p.label.slice(3)) : "Race pace"}</Text>
              <Text style={styles.paceValue}>{p.pace}</Text>
            </View>
          );
        })}
      </Card>

      {week ? (
        <>
          <Section title={`Week ${week.label}`} aside={fmtRange(week.start_date, week.end_date)} />
          <View style={styles.weekLine}>
            <Pill text={`${week.pacu_phase} · ${week.week_type}`} tone="teal" />
            <Text style={styles.weekKm}>{fmtKm(week.km)}</Text>
            {week.is_current ? <Pill text="This week" tone="teal" solid /> : null}
          </View>
          {week.c3_changes.length > 0 ? <Notice>{week.c3_labels.join("; ")}</Notice> : null}
          {week.sessions.map((s) => (
            <SessionRow key={s.ref} s={s} />
          ))}
          <Notes items={week.notes} kind="info" />
        </>
      ) : null}

      <Notes items={plan.warnings} kind="warning" />
      <Notes items={plan.advisories} kind="warning" />

    </>
  );
}

function LegendItem({ color, text, round = false }: { color: string; text: string; round?: boolean }) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <View style={styles.legendItem}>
      <View style={[styles.swatch, round && styles.swatchRound, { backgroundColor: color }]} />
      <Text style={type.small}>{text}</Text>
    </View>
  );
}

function SessionRow({ s }: { s: PlanSession }) {
  const styles = useStyles();
  const { type } = useTheme();
  const [open, setOpen] = useState(false);
  const facts = [fmtMin(s.minutes), s.main_pace].filter((x): x is string => x !== null);
  return (
    <SessionCard date={s.date} title={s.title} detail={facts.join(" · ")} amount={fmtKm(s.km)} zone={s.main_zone} highlight={s.slot === "LONG" || s.slot === "RACE"}>
      {s.rule_labels.length > 0 ? (
        <>
          <Pressable onPress={() => setOpen((v) => !v)} accessibilityRole="button" accessibilityState={{ expanded: open }} style={styles.linkHit}>
            <Text style={styles.link}>{open ? "Hide details" : "Details"}</Text>
          </Pressable>
          {open ? <Text style={type.small}>{`Why: ${s.rule_labels.join("; ")}`}</Text> : null}
        </>
      ) : null}
    </SessionCard>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  flex: { flex: 1, minWidth: 0 },
  legend: { flexDirection: "row", flexWrap: "wrap", gap: 12, marginTop: 4 },
  legendItem: { flexDirection: "row", alignItems: "center", gap: 5 },
  swatch: { width: 12, height: 12, borderRadius: 3, borderWidth: 1.5, borderColor: palette.outlineColor },
  swatchRound: { borderRadius: 6, borderWidth: 0 },
  weekLine: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 10 },
  weekKm: { fontFamily: fonts.display, fontSize: 18, color: palette.ink },
  link: { fontFamily: fonts.heading, fontSize: 14, color: palette.strong },
  linkHit: { minHeight: 32, justifyContent: "center" },
  paces: { gap: 6 },
  paceRow: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 32 },
  paceValue: { fontFamily: fonts.heading, fontSize: 14, color: palette.ink },
}));
