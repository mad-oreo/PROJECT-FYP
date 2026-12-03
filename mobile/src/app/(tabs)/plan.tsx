// Step 3, Plan: the training plan (Streamlit page 3). Shows the server's plan view as it is: the phone
// computes nothing (no totals, differences or ratios). Phase 1 has no chart; the original and current
// km are two numbers per week row. Layout from the Training Plan mockup: phase bar, this week, day cards.
import React, { useMemo, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { getPlan } from "@/api";
import { capitalize, fmtDate, fmtKm, fmtMin, fmtRange } from "@/format";
import { useSession } from "@/session";
import { fonts, makeStyles, radius, useTheme } from "@/theme";
import type { KmPoint, Msg, PlanSession, PlanView, PlanWeek } from "@/types";
import { Card, ErrorNotice, Loading, Notice, Pill, Screen, Section, SessionCard, Stat, StatGrid, StepFirst, StripeCard } from "@/ui";
import { useLoad } from "@/useLoad";

/** Two decimals for display; a missing or non-finite number shows as a dash. */
function show2(n: number | null | undefined): string {
  return typeof n === "number" && Number.isFinite(n) ? n.toFixed(2) : "-";
}

/** "130-" or "-165" or "130-165", as the Streamlit table writes the heart rate range; "" when there is none. */
function hrText(r: PlanSession["hr_range"]): string {
  if (!r) return "";
  return `${r[0] ?? ""}-${r[1] ?? ""}`;
}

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
        <StepFirst message={error.message} hint="Open the Setup tab and build your plan first." />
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
    <Screen eyebrow="Step 3 of 5 · Plan" title="Training plan" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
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

/** Phases in the order the plan runs them, each marked done, current or still to come (display grouping only). */
function phaseSteps(weeks: PlanWeek[]): { name: string; state: "done" | "current" | "future" }[] {
  const names: string[] = [];
  for (const w of weeks) if (!names.includes(w.pacu_phase)) names.push(w.pacu_phase);
  const now = weeks.find((w) => w.is_current);
  const at = now ? names.indexOf(now.pacu_phase) : -1;
  return names.map((name, i) => ({ name, state: at < 0 ? "future" : i < at ? "done" : i === at ? "current" : "future" }));
}


function PhaseBar({ weeks }: { weeks: PlanWeek[] }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const steps = phaseSteps(weeks);
  const phaseBar = { done: palette.strong, current: palette.red, future: palette.line };
  const now = weeks.find((w) => w.is_current);
  return (
    <View style={styles.phase}>
      {now ? <Text style={type.eyebrow}>{`${now.pacu_phase} phase · ${now.week_type} week`}</Text> : null}
      <View style={styles.phaseBars}>
        {steps.map((p) => (
          <View key={p.name} style={styles.flex}>
            <View style={[styles.phaseBar, { backgroundColor: phaseBar[p.state] }]} />
            <Text style={[styles.phaseLabel, p.state === "current" && styles.phaseLabelNow, p.state === "future" && styles.phaseLabelLater]}>
              {capitalize(p.name)}
            </Text>
          </View>
        ))}
      </View>
    </View>
  );
}

/** The five zone colours, so the stripes on the day cards can be read. */
function ZoneLegend() {
  const { zones } = useTheme();
  const styles = useStyles();
  return (
    <View style={styles.legend}>
      {Object.entries(zones).map(([code, z]) => (
        <View key={code} style={styles.legendItem}>
          <View style={[styles.legendDot, { backgroundColor: z.bar }]} />
          <Text style={styles.legendText}>{code}</Text>
        </View>
      ))}
    </View>
  );
}

/** The current week, large: "Week 3 of 16 ... 52.0 km weekly total". */
function ThisWeek({ week: w, totalWeeks }: { week: PlanWeek; totalWeeks: number }) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <StripeCard style={styles.thisWeek}>
      <View style={styles.thisWeekTop}>
        <View style={styles.flex}>
          <View style={styles.baseline}>
            <Text style={styles.weekBig}>{`Week ${w.label}`}</Text>
            <Text style={styles.weekOf}>{`of ${totalWeeks}`}</Text>
          </View>
          <Text style={type.small}>{`${w.sessions.length} runs · ${w.week_type} week`}</Text>
        </View>
        <View style={styles.kmBox}>
          <Text style={styles.kmBig}>{fmtKm(w.km)}</Text>
          <Text style={type.small}>weekly total</Text>
        </View>
      </View>
      <ZoneLegend />
      {w.c3_changes.length > 0 ? <Pill text="Changed by Component 3" tone="amber" /> : null}
    </StripeCard>
  );
}

function PlanBody({ plan }: { plan: PlanView }) {
  const styles = useStyles();
  const { type } = useTheme();
  const f = plan.facts;
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [pacesOpen, setPacesOpen] = useState(false);
  // Original km by week start, to show next to the current km (a lookup for display, nothing is calculated).
  const original = useMemo(() => {
    const m = new Map<string, KmPoint>();
    for (const p of plan.km_series.original) m.set(p.start_date, p);
    return m;
  }, [plan.km_series.original]);
  const current = plan.weeks.find((w) => w.is_current) ?? null;

  return (
    <>
      <PhaseBar weeks={plan.weeks} />

      {current ? (
        <>
          <ThisWeek week={current} totalWeeks={f.weeks} />
          <Section title="This week" aside={fmtRange(current.start_date, current.end_date)} />
          {current.sessions.map((s) => (
            <SessionRow key={s.ref} s={s} />
          ))}
          <Notes items={current.notes} kind="info" />
        </>
      ) : null}

      <Notes items={plan.warnings} kind="warning" />
      <Notes items={plan.advisories} kind="warning" />

      <Card title="Your plan">
        <StatGrid>
          <Stat style={styles.half} label="Race" value={f.race_name} sub={`${fmtDate(f.race_date)} ${f.race_date.slice(0, 4)}`} />
          <Stat style={styles.half} label="Weeks" value={String(f.weeks)} />
          <Stat style={styles.half} label="Capacity" value={f.capacity} sub={`rule ${f.c_rule}, recovery score ${f.recovery_score}`} />
          <Stat style={styles.half} label="Plan version" value={String(f.plan_version)} sub={f.plan_reason || undefined} />
        </StatGrid>
        <View style={styles.statusRow}>
          <Text style={type.small}>Status</Text>
          <Pill text={f.status} tone={f.status === "ACTIVE" ? "green" : "amber"} />
        </View>
      </Card>

      <Section title="All weeks" aside="tap a week for its sessions" />
      {plan.weeks.map((w) => (
        <WeekRow
          key={w.start_date}
          week={w}
          original={original.get(w.start_date) ?? null}
          expanded={!!open[w.start_date]}
          onToggle={() => setOpen((o) => ({ ...o, [w.start_date]: !o[w.start_date] }))}
        />
      ))}

      <Card title="Paces used in this plan">
        <Pressable onPress={() => setPacesOpen((v) => !v)} accessibilityRole="button" accessibilityState={{ expanded: pacesOpen }} style={styles.linkHit}>
          <Text style={styles.link}>{pacesOpen ? "Hide paces" : "Show paces"}</Text>
        </Pressable>
        {pacesOpen
          ? plan.paces.map((p) => (
              <View key={p.label} style={styles.paceRow}>
                <Text style={[type.bodySoft, styles.flex]}>{p.label}</Text>
                <Text style={styles.paceValue}>{p.pace}</Text>
              </View>
            ))
          : null}
      </Card>
    </>
  );
}

function WeekRow({ week: w, original, expanded, onToggle }: { week: PlanWeek; original: KmPoint | null; expanded: boolean; onToggle: () => void }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const changed = w.c3_changes.length > 0;
  return (
    <View style={[styles.week, w.is_current && styles.weekNow]}>
      <Pressable onPress={onToggle} accessibilityRole="button" accessibilityState={{ expanded }} style={styles.weekHead}>
        <View style={[styles.weekBadge, w.is_current && styles.weekBadgeNow]}>
          <Text style={[styles.weekBadgeText, w.is_current && { color: palette.onStrong }]}>{w.label}</Text>
        </View>
        <View style={[styles.flex, styles.weekText]}>
          <View style={styles.weekTitleRow}>
            <Text style={styles.weekTitle}>{fmtRange(w.start_date, w.end_date)}</Text>
            {w.is_current ? <Pill text="This week" tone="teal" solid /> : null}
          </View>
          <Text style={type.small}>{`${capitalize(w.pacu_phase)} · ${w.week_type} · ACWR ${show2(w.acwr)}`}</Text>
          <Text style={type.small}>{`Original plan ${original ? fmtKm(original.km) : "-"} · Current plan ${fmtKm(w.km)}`}</Text>
          {changed ? <Pill text="Changed by Component 3" tone="amber" /> : null}
        </View>
        <View style={styles.weekRight}>
          <Text style={styles.weekKm}>{fmtKm(w.km)}</Text>
          <Text style={styles.chevron}>{expanded ? "▴" : "▾"}</Text>
        </View>
      </Pressable>
      {expanded ? (
        <View style={styles.weekBody}>
          {changed ? <Text style={type.small}>{`Component 3: ${w.c3_changes.join(", ")}`}</Text> : null}
          {w.sessions.map((s) => (
            <SessionRow key={s.ref} s={s} />
          ))}
          <Notes items={w.notes} kind="info" />
        </View>
      ) : null}
    </View>
  );
}

function SessionRow({ s }: { s: PlanSession }) {
  const { type } = useTheme();
  const hr = hrText(s.hr_range);
  const facts = [fmtMin(s.minutes), s.target_rpe !== null ? `RPE ${s.target_rpe}` : null, hr ? `HR ${hr}` : null].filter((x): x is string => x !== null);
  return (
    <SessionCard date={s.date} title={s.title} detail={facts.join(" · ")} amount={fmtKm(s.km)} zone={s.main_zone} highlight={s.slot === "LONG" || s.slot === "RACE"}>
      {s.rule_labels.length > 0 ? <Text style={type.small}>{`Why: ${s.rule_labels.join("; ")}`}</Text> : null}
    </SessionCard>
  );
}

const useStyles = makeStyles(({ palette, outline }) => ({
  flex: { flex: 1, minWidth: 0 },
  half: { width: "47%" },
  baseline: { flexDirection: "row", alignItems: "baseline", gap: 7 },

  phase: { gap: 9 },
  phaseBars: { flexDirection: "row", gap: 5 },
  phaseBar: { height: 6, borderRadius: 999, marginBottom: 7 },
  phaseLabel: { fontFamily: fonts.label, fontSize: 11.5, textAlign: "center", color: palette.inkSoft },
  phaseLabelNow: { fontFamily: fonts.heading, color: palette.ink },
  phaseLabelLater: { color: palette.muted },

  thisWeek: { gap: 16 },
  thisWeekTop: { flexDirection: "row", alignItems: "flex-start", gap: 12 },
  weekBig: { fontFamily: fonts.display, fontSize: 28, lineHeight: 32, letterSpacing: -0.6, color: palette.ink },
  weekOf: { fontFamily: fonts.label, fontSize: 15, color: palette.muted },
  kmBox: { alignItems: "flex-end" },
  kmBig: { fontFamily: fonts.display, fontSize: 26, lineHeight: 32, letterSpacing: -0.6, color: palette.strong },
  legend: { flexDirection: "row", justifyContent: "space-between" },
  legendItem: { alignItems: "center", gap: 5 },
  legendDot: { width: 10, height: 10, borderRadius: 5 },
  legendText: { fontFamily: fonts.heading, fontSize: 10, color: palette.muted, letterSpacing: 0.3 },

  statusRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  link: { fontFamily: fonts.heading, fontSize: 14, color: palette.strong },
  linkHit: { minHeight: 32, justifyContent: "center" },
  paceRow: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  paceValue: { fontFamily: fonts.heading, fontSize: 14, color: palette.ink },

  week: { backgroundColor: palette.card, borderRadius: radius.card, overflow: "hidden", ...outline },
  weekNow: { backgroundColor: palette.tintSoft },
  weekHead: { flexDirection: "row", alignItems: "center", gap: 12, padding: 14 },
  weekText: { gap: 3 },
  weekBadge: { minWidth: 38, height: 38, borderRadius: 10, paddingHorizontal: 6, backgroundColor: palette.track, alignItems: "center", justifyContent: "center", ...outline },
  weekBadgeNow: { backgroundColor: palette.strong },
  weekBadgeText: { fontFamily: fonts.display, fontSize: 15, color: palette.ink },
  weekTitleRow: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 8 },
  weekTitle: { fontFamily: fonts.heading, fontSize: 14.5, color: palette.ink },
  weekRight: { alignItems: "flex-end", gap: 4 },
  weekKm: { fontFamily: fonts.display, fontSize: 15.5, color: palette.ink },
  chevron: { fontSize: 14, color: palette.muted },
  weekBody: { paddingHorizontal: 12, paddingBottom: 12, gap: 10 },
}));
