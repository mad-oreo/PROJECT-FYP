// Step 3, Plan: the training plan (Streamlit page 3). Shows the server's plan view as it is: the phone
// computes nothing (no totals, differences or ratios). Phase 1 has no chart; the original and current
// km are two numbers per week row.
import React, { useMemo, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";

import { getPlan } from "@/api";
import { fmtDate, fmtKm, fmtMin } from "@/format";
import { useSession } from "@/session";
import type { KmPoint, Msg, PlanSession, PlanView, PlanWeek } from "@/types";
import { Card, ErrorNotice, Notice, Screen, colors } from "@/ui";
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
        <Card>
          <Notice kind="warning">{error.message}</Notice>
          <Text style={styles.small}>Open the Setup tab and build your plan first.</Text>
        </Card>
      ) : (
        <ErrorNotice error={error} onRetry={reload} />
      );
  } else if (!data) {
    body = <ActivityIndicator style={{ marginTop: 24 }} />;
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
    <Screen onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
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

function Fact({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <View style={styles.fact}>
      <Text style={styles.factLabel}>{label}</Text>
      <Text style={styles.factValue}>{value}</Text>
      {sub ? <Text style={styles.small}>{sub}</Text> : null}
    </View>
  );
}

function PlanBody({ plan }: { plan: PlanView }) {
  const f = plan.facts;
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [pacesOpen, setPacesOpen] = useState(false);
  // Original km by week start, to show next to the current km (a lookup for display, nothing is calculated).
  const original = useMemo(() => {
    const m = new Map<string, KmPoint>();
    for (const p of plan.km_series.original) m.set(p.start_date, p);
    return m;
  }, [plan.km_series.original]);

  return (
    <>
      <Card title="Your training plan">
        <Fact label="Race" value={f.race_name} sub={`${fmtDate(f.race_date)} ${f.race_date.slice(0, 4)}`} />
        <Fact label="Weeks" value={String(f.weeks)} />
        <Fact label="Capacity" value={f.capacity} sub={`rule ${f.c_rule}, recovery score ${f.recovery_score}`} />
        <Fact label="Plan version" value={String(f.plan_version)} sub={f.plan_reason || undefined} />
        <Fact label="Status" value={f.status} />
      </Card>

      <Notes items={plan.warnings} kind="warning" />
      <Notes items={plan.advisories} kind="warning" />

      <Card title="Weeks">
        <Text style={styles.small}>Tap a week to see its sessions.</Text>
        {plan.weeks.map((w) => (
          <WeekRow
            key={w.start_date}
            week={w}
            original={original.get(w.start_date) ?? null}
            expanded={!!open[w.start_date]}
            onToggle={() => setOpen((o) => ({ ...o, [w.start_date]: !o[w.start_date] }))}
          />
        ))}
      </Card>

      <Card title="Paces used in this plan">
        <Pressable
          onPress={() => setPacesOpen((v) => !v)}
          accessibilityRole="button"
          accessibilityState={{ expanded: pacesOpen }}
        >
          <Text style={styles.link}>{pacesOpen ? "Hide paces" : "Show paces"}</Text>
        </Pressable>
        {pacesOpen
          ? plan.paces.map((p) => (
              <View key={p.label} style={styles.paceRow}>
                <Text style={styles.paceLabel}>{p.label}</Text>
                <Text style={styles.paceValue}>{p.pace}</Text>
              </View>
            ))
          : null}
      </Card>
    </>
  );
}

function WeekRow({ week: w, original, expanded, onToggle }: { week: PlanWeek; original: KmPoint | null; expanded: boolean; onToggle: () => void }) {
  const changed = w.c3_changes.length > 0;
  return (
    <View style={[styles.week, w.is_current && styles.weekNow]}>
      <Pressable onPress={onToggle} accessibilityRole="button" accessibilityState={{ expanded }} style={styles.weekHead}>
        <View style={styles.weekTitleRow}>
          <Text style={styles.weekTitle}>
            {`Week ${w.label}: ${fmtDate(w.start_date)} - ${fmtDate(w.end_date)}`}
          </Text>
          {w.is_current ? <Text style={styles.badgeNow}>This week</Text> : null}
        </View>
        <Text style={styles.weekLine}>{`${w.pacu_phase} · ${w.week_type} · ${fmtKm(w.km)} · ACWR ${show2(w.acwr)}`}</Text>
        <Text style={styles.small}>{`Original plan ${original ? fmtKm(original.km) : "-"} · Current plan ${fmtKm(w.km)}`}</Text>
        {changed ? <Text style={styles.badgeC3}>Changed by Component 3</Text> : null}
        <Text style={styles.link}>{expanded ? "Hide sessions" : "Show sessions"}</Text>
      </Pressable>
      {expanded ? (
        <View style={styles.weekBody}>
          {changed ? <Text style={styles.small}>{`Component 3: ${w.c3_changes.join(", ")}`}</Text> : null}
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
  const hr = hrText(s.hr_range);
  const facts = [
    s.main_zone,
    fmtKm(s.km),
    fmtMin(s.minutes),
    s.target_rpe !== null ? `Target RPE ${s.target_rpe}` : null,
    hr ? `HR ${hr}` : null,
  ].filter((x): x is string => x !== null);
  return (
    <View style={styles.session}>
      <Text style={styles.sessionTitle}>{`${fmtDate(s.date)}: ${s.title}`}</Text>
      <Text style={styles.weekLine}>{facts.join(" · ")}</Text>
      {s.rule_labels.length > 0 ? <Text style={styles.small}>{`Why: ${s.rule_labels.join("; ")}`}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  small: { fontSize: 12, lineHeight: 17, color: colors.muted },
  link: { fontSize: 13, color: colors.primary, paddingVertical: 2 },
  fact: { gap: 1 },
  factLabel: { fontSize: 12, color: colors.muted },
  factValue: { fontSize: 17, fontWeight: "700", color: colors.text },
  week: { borderWidth: 1, borderColor: colors.border, borderRadius: 8, backgroundColor: colors.card },
  weekNow: { borderColor: colors.primary, borderWidth: 2, backgroundColor: colors.infoBg },
  weekHead: { padding: 10, gap: 3 },
  weekTitleRow: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  weekTitle: { flex: 1, fontSize: 14, fontWeight: "700", color: colors.text },
  weekLine: { fontSize: 13, color: colors.text },
  badgeNow: { fontSize: 11, fontWeight: "700", color: colors.primaryText, backgroundColor: colors.primary, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 2, overflow: "hidden" },
  badgeC3: { alignSelf: "flex-start", fontSize: 11, fontWeight: "700", color: colors.warnText, backgroundColor: colors.warnBg, borderRadius: 6, paddingHorizontal: 6, paddingVertical: 2, overflow: "hidden" },
  weekBody: { paddingHorizontal: 10, paddingBottom: 10, gap: 8, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: 8 },
  session: { gap: 2 },
  sessionTitle: { fontSize: 14, fontWeight: "600", color: colors.text },
  paceRow: { flexDirection: "row", justifyContent: "space-between", gap: 8 },
  paceLabel: { fontSize: 14, color: colors.text, flex: 1 },
  paceValue: { fontSize: 14, fontWeight: "600", color: colors.text },
});
