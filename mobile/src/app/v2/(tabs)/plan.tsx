// Step 3, Plan (timing-sheet layout). Same data as the classic Plan tab (src/app/(tabs)/plan.tsx);
// the phone computes nothing. Built around the question "what do I run, and where am I in the plan":
// a week strip grouped by phase (tap a week to read it), then that week's sessions as sheet rows.
import React, { useMemo, useRef, useState } from "react";
import { Pressable, ScrollView, ScrollViewInstance, Text, View } from "react-native";

import { getPlan } from "@/api";
import { capitalize, fmtDate, fmtDayParts, fmtKm, fmtMin, fmtRange } from "@/format";
import { useSession } from "@/session";
import type { KmPoint, Msg, PlanSession, PlanView, PlanWeek } from "@/types";
import { useLoad } from "@/useLoad";
import { font, makeV2Styles, radius, space, useV2 } from "@/v2/theme";
import { Ledger, Loading, LoadError, Note, NoRunner, Page, Section, StepFirst, V2, ZoneMeter } from "@/v2/ui";

function show2(n: number | null | undefined): string {
  return typeof n === "number" && Number.isFinite(n) ? n.toFixed(2) : "-";
}
function hrText(r: PlanSession["hr_range"]): string {
  if (!r) return "";
  return `${r[0] ?? ""}-${r[1] ?? ""}`;
}

export default function PlanTab() {
  const { slug, serverUrl, meta, metaError, reloadMeta } = useSession();
  const { data, error, loading, reload } = useLoad(getPlan);

  let body: React.ReactNode;
  if (!slug) body = <NoRunner />;
  else if (metaError && !meta) body = <LoadError error={metaError} onRetry={reloadMeta} />;
  else if (error && !data)
    body = error.status === 409 ? <StepFirst message={error.message} step="Set up" href={V2.setup} /> : <LoadError error={error} onRetry={reload} />;
  else if (!data) body = <Loading what="your plan" />;
  else
    body = (
      <>
        {error ? <LoadError error={error} onRetry={reload} /> : null}
        <PlanBody key={`${serverUrl}|${slug}`} plan={data} />
      </>
    );
  return (
    <Page title="Training plan" step="3 of 5" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Page>
  );
}

function Notes({ items, kind }: { items: Msg[]; kind: "warning" | "info" }) {
  return (
    <>
      {items.map((m, i) => (
        <Note key={`${m.code}-${i}`} kind={kind}>
          {m.message}
        </Note>
      ))}
    </>
  );
}

/** Consecutive weeks of the same phase, in plan order (display grouping only). */
function phaseGroups(weeks: PlanWeek[]): { phase: string; weeks: PlanWeek[] }[] {
  const out: { phase: string; weeks: PlanWeek[] }[] = [];
  for (const w of weeks) {
    const last = out[out.length - 1];
    if (last && last.phase === w.pacu_phase) last.weeks.push(w);
    else out.push({ phase: w.pacu_phase, weeks: [w] });
  }
  return out;
}

function PlanBody({ plan }: { plan: PlanView }) {
  const s = useStyles();
  const { type } = useV2();
  const f = plan.facts;
  const current = plan.weeks.find((w) => w.is_current) ?? null;
  const [picked, setPicked] = useState<string | null>(current?.start_date ?? plan.weeks[0]?.start_date ?? null);
  const week = plan.weeks.find((w) => w.start_date === picked) ?? current ?? plan.weeks[0] ?? null;
  const original = useMemo(() => {
    const m = new Map<string, KmPoint>();
    for (const p of plan.km_series.original) m.set(p.start_date, p);
    return m;
  }, [plan.km_series.original]);
  const anyChanged = plan.weeks.some((w) => w.c3_changes.length > 0);

  // Open the strip at this week: once the current cell and its phase group have been laid out.
  const stripRef = useRef<ScrollViewInstance>(null);
  const at = useRef<{ group: number | null; cell: number | null; done: boolean }>({ group: null, cell: null, done: false });
  const scrollToCurrent = () => {
    const a = at.current;
    if (a.done || a.group === null || a.cell === null) return;
    a.done = true;
    stripRef.current?.scrollTo({ x: Math.max(0, a.group + a.cell - 60), animated: false });
  };

  return (
    <>
      <View style={s.lead}>
        <Text style={type.small}>{`${f.race_name} on ${fmtDate(f.race_date)} ${f.race_date.slice(0, 4)}`}</Text>
        {current ? (
          <>
            <View style={s.baseline}>
              <Text style={type.numMid}>{`Week ${current.label}`}</Text>
              <Text style={s.of}>{`of ${f.weeks}`}</Text>
            </View>
            <Text style={type.soft}>{`${capitalize(current.pacu_phase)} phase · ${current.week_type} week`}</Text>
          </>
        ) : (
          <Text style={type.numMid}>{`${f.weeks} weeks`}</Text>
        )}
      </View>

      <View style={s.stripBlock}>
        <ScrollView ref={stripRef} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={s.strip}>
          {phaseGroups(plan.weeks).map((g, gi) => (
            <View
              key={`${g.phase}-${gi}`}
              style={s.group}
              onLayout={
                g.weeks.some((w) => w.is_current)
                  ? (e) => {
                      at.current.group = e.nativeEvent.layout.x;
                      scrollToCurrent();
                    }
                  : undefined
              }
            >
              <Text style={s.groupLabel} numberOfLines={1}>
                {capitalize(g.phase)}
              </Text>
              <View style={s.cells}>
                {g.weeks.map((w) => {
                  const on = week?.start_date === w.start_date;
                  const changed = w.c3_changes.length > 0;
                  return (
                    <Pressable
                      key={w.start_date}
                      onPress={() => setPicked(w.start_date)}
                      accessibilityRole="tab"
                      accessibilityState={{ selected: on }}
                      accessibilityLabel={`Week ${w.label}, ${fmtKm(w.km)}${w.is_current ? ", this week" : ""}${changed ? ", changed by Component 3" : ""}`}
                      style={({ pressed }) => [s.cell, on && s.cellOn, pressed && !on && s.cellPressed]}
                      onLayout={
                        w.is_current
                          ? (e) => {
                              at.current.cell = e.nativeEvent.layout.x;
                              scrollToCurrent();
                            }
                          : undefined
                      }
                    >
                      <Text style={[s.cellLabel, on && s.cellTextOn]}>{w.label}</Text>
                      <Text style={[s.cellKm, on && s.cellTextOn]}>{w.km.toFixed(0)}</Text>
                      <View style={[s.nowBar, w.is_current && s.nowBarOn]} />
                      {changed ? <View style={[s.changed, on && s.changedOn]} /> : null}
                    </Pressable>
                  );
                })}
              </View>
            </View>
          ))}
        </ScrollView>
        <Text style={type.small}>{`Numbers under each week are planned km. Bar under a week: this week.${anyChanged ? " Corner mark: changed by Component 3." : ""}`}</Text>
      </View>

      <Notes items={plan.warnings} kind="warning" />
      <Notes items={plan.advisories} kind="warning" />

      {week ? <WeekDetail week={week} original={original.get(week.start_date) ?? null} /> : null}

      <Section title="Plan facts">
        <Ledger label="Race" value={f.race_name} />
        <Ledger label="Race day" value={`${fmtDate(f.race_date)} ${f.race_date.slice(0, 4)}`} />
        <Ledger label="Weeks" value={String(f.weeks)} />
        <Ledger label="Capacity" value={f.capacity} sub={`rule ${f.c_rule}, recovery score ${f.recovery_score}`} />
        <Ledger label="Plan version" value={String(f.plan_version)} sub={f.plan_reason || undefined} />
        <Ledger label="Status" value={capitalize(f.status.toLowerCase())} strong />
      </Section>

      {plan.paces.length > 0 ? (
        <Section title="Paces used in this plan">
          {plan.paces.map((p) => (
            <Ledger key={p.label} label={p.label} value={p.pace} />
          ))}
        </Section>
      ) : null}
    </>
  );
}

function WeekDetail({ week: w, original }: { week: PlanWeek; original: KmPoint | null }) {
  const { type } = useV2();
  const changed = w.c3_changes.length > 0;
  return (
    <Section title={`Week ${w.label}${w.is_current ? " · this week" : ""}`} aside={fmtRange(w.start_date, w.end_date)} gap={space.m}>
      <Text style={type.soft}>{`${capitalize(w.pacu_phase)} phase · ${w.week_type} week · ${w.sessions.length} runs · ACWR ${show2(w.acwr)}`}</Text>
      <Ledger label="Current plan" value={fmtKm(w.km)} strong />
      <Ledger label="Original plan" value={original ? fmtKm(original.km) : "-"} />
      {changed ? <Note kind="warning">{`Changed by Component 3: ${w.c3_changes.join(", ")}`}</Note> : null}
      <View>
        {w.sessions.map((s) => (
          <SessionLine key={s.ref} s={s} />
        ))}
      </View>
      <Notes items={w.notes} kind="info" />
    </Section>
  );
}

function SessionLine({ s: x }: { s: PlanSession }) {
  const s = useStyles();
  const { type } = useV2();
  const d = fmtDayParts(x.date);
  const key = x.slot === "LONG" || x.slot === "RACE";
  const hr = hrText(x.hr_range);
  const facts = [fmtMin(x.minutes), x.target_rpe !== null ? `RPE ${x.target_rpe}` : null, hr ? `HR ${hr}` : null].filter((v): v is string => v !== null);
  return (
    <View style={s.session}>
      <View style={s.day}>
        <Text style={s.dow}>{d.dow}</Text>
        <Text style={s.dnum}>{d.day}</Text>
      </View>
      <View style={s.flexGap}>
        <Text style={key ? type.h2 : type.h3}>{x.title}</Text>
        <Text style={type.small}>{facts.join(" · ")}</Text>
        {x.rule_labels.length > 0 ? <Text style={type.small}>{`Why: ${x.rule_labels.join("; ")}`}</Text> : null}
      </View>
      <View style={s.right}>
        <Text style={[type.num, key && s.keyKm]}>{fmtKm(x.km)}</Text>
        <ZoneMeter zone={x.main_zone} />
      </View>
    </View>
  );
}

const useStyles = makeV2Styles(({ c, type }) => ({
  lead: { gap: 2 },
  baseline: { flexDirection: "row", alignItems: "baseline", gap: space.s },
  of: { ...type.soft, fontFamily: font.medium },

  stripBlock: { gap: space.s, marginTop: -space.m },
  strip: { gap: space.m, paddingRight: 20 },
  group: { gap: space.xs },
  groupLabel: { fontFamily: font.semi, fontSize: 12, lineHeight: 16, color: c.ink2, borderBottomWidth: 1, borderBottomColor: c.ink, paddingBottom: 2 },
  cells: { flexDirection: "row", gap: 3 },
  cell: { width: 44, minHeight: 58, alignItems: "center", justifyContent: "center", borderRadius: radius.chip, borderWidth: 1, borderColor: c.rule, paddingTop: 6 },
  cellOn: { backgroundColor: c.inverse, borderColor: c.inverse },
  cellPressed: { backgroundColor: c.rule },
  cellLabel: { fontFamily: font.bold, fontSize: 15, lineHeight: 18, color: c.ink, fontVariant: ["tabular-nums"] },
  cellKm: { fontFamily: font.regular, fontSize: 11, lineHeight: 14, color: c.muted, fontVariant: ["tabular-nums"] },
  cellTextOn: { color: c.onInverse },
  nowBar: { width: 22, height: 3, borderRadius: 1, marginTop: 4, backgroundColor: "transparent" },
  nowBarOn: { backgroundColor: c.accent },
  changed: { position: "absolute", top: 3, right: 3, width: 6, height: 6, backgroundColor: c.ink },
  changedOn: { backgroundColor: c.onInverse },

  session: { flexDirection: "row", alignItems: "flex-start", gap: space.m, paddingVertical: space.m, borderTopWidth: 1, borderTopColor: c.rule },
  day: { width: 36, alignItems: "flex-start" },
  dow: { fontFamily: font.semi, fontSize: 11, lineHeight: 14, color: c.muted },
  dnum: { fontFamily: font.bold, fontSize: 19, lineHeight: 23, color: c.ink, fontVariant: ["tabular-nums"] },
  flexGap: { flex: 1, minWidth: 0, gap: 2 },
  right: { alignItems: "flex-end", gap: space.s },
  keyKm: { fontFamily: font.bold, fontSize: 17 },
}));
