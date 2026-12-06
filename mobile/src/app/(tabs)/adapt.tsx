// Step 5, Adapt: what Component 3 did. Days shows each closed week's sessions (planned and run) and that
// week's record; Weeks shows the minutes chart and every record. The server sends every number and
// sentence shown here; the phone only lays them out (no judging, no percentages, no totals).
import React, { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { getAdjustments } from "@/api";
import { MinutesChart } from "@/charts";
import { fmtDate, fmtKm, fmtMin, fmtRange } from "@/format";
import { HeatChip } from "@/heat";
import { RecordCard, recordKey } from "@/RecordCard";
import { useSession } from "@/session";
import { fonts, makeStyles, radius, useTheme } from "@/theme";
import type { AdjustDay, AdjustRow, Adjustments, CodeName } from "@/types";
import { Choice, ErrorNotice, Loading, Notice, Screen, StepFirst, ZonePill } from "@/ui";
import { useLoad } from "@/useLoad";

const VIEWS: CodeName[] = [
  { code: "days", name: "Days" },
  { code: "weeks", name: "Weeks" },
];

// --- days ---------------------------------------------------------------------------------------

/** Planned vs run minutes as two plain bars; the longer of the two fills the track. */
function MinuteBars({ planned, ran }: { planned: number | null; ran: number | null }) {
  const styles = useStyles();
  const { palette } = useTheme();
  const top = Math.max(planned ?? 0, ran ?? 0);
  const pct = (v: number | null) => (top > 0 && v != null ? `${Math.max(0, Math.min(100, (v / top) * 100))}%` : "0%");
  const label = `${planned != null ? `Planned ${fmtMin(planned)}` : "Extra run"}${ran != null ? `, ran ${fmtMin(ran)}` : ""}`;
  return (
    <View accessible accessibilityLabel={label} style={styles.bars}>
      {planned != null ? (
        <View style={styles.barLine}>
          <Text style={styles.barName}>Plan</Text>
          <View style={styles.barTrack}>
            <View style={[styles.barFill, { width: pct(planned) as `${number}%`, backgroundColor: palette.periwinkle }]} />
          </View>
          <Text style={styles.barValue}>{fmtMin(planned)}</Text>
        </View>
      ) : null}
      <View style={styles.barLine}>
        <Text style={styles.barName}>Ran</Text>
        <View style={styles.barTrack}>
          <View style={[styles.barFill, { width: pct(ran) as `${number}%`, backgroundColor: palette.strong }]} />
        </View>
        <Text style={styles.barValue}>{ran != null ? fmtMin(ran) : "-"}</Text>
      </View>
    </View>
  );
}

function DayRow({ row }: { row: AdjustRow }) {
  const styles = useStyles();
  const { type } = useTheme();
  const done = row.status === "done";
  const w = row.weather;
  const facts = [row.km != null ? fmtKm(row.km) : null, row.pace_text].filter((s): s is string => !!s);
  return (
    <View style={styles.row}>
      <View style={styles.rowHead}>
        <View style={styles.flex}>
          <Text style={type.label}>{row.title}</Text>
          <Text style={type.small}>{fmtDate(row.date)}</Text>
        </View>
        <ZonePill zone={row.zone} />
      </View>
      {done ? (
        <MinuteBars planned={row.planned_min} ran={row.minutes} />
      ) : (
        <>
          {row.planned_min != null ? <Text style={type.small}>{`Plan ${fmtMin(row.planned_min)}`}</Text> : null}
          <Text style={type.bodySoft}>{row.status === "missing" ? "not logged" : row.status}</Text>
        </>
      )}
      {done && row.rpe != null && row.rpe_range ? (
        <Text style={type.small}>{`RPE ${row.rpe} · aim ${row.rpe_range[0]}–${row.rpe_range[1]}`}</Text>
      ) : null}
      {done && facts.length > 0 ? <Text style={type.small}>{facts.join(" · ")}</Text> : null}
      {w && w.label && w.colour ? (
        <View style={styles.heatLine}>
          <HeatChip level={w.level} label={w.label} colour={w.colour} />
          {w.replayed_from ? <Text style={type.small}>{`replayed from ${fmtDate(w.replayed_from)}`}</Text> : null}
        </View>
      ) : null}
    </View>
  );
}

function DaysView({ days }: { days: AdjustDay[] }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const [picked, setPicked] = useState<string | null>(null);
  // Keyed by start_date; a stale or missing key falls back to the newest closed week.
  const week = days.find((d) => d.start_date === picked) ?? days[0];
  return (
    <>
      <View style={styles.picker}>
        {days.map((d) => {
          const on = d.start_date === week.start_date;
          return (
            <Pressable
              key={d.start_date}
              onPress={() => setPicked(d.start_date)}
              accessibilityRole="button"
              accessibilityState={{ selected: on }}
              style={[styles.pick, on && { backgroundColor: palette.red, borderColor: palette.red }]}
            >
              <Text style={[type.label, { color: on ? palette.white : palette.ink }]}>{`Week ${d.week_label}`}</Text>
              <Text style={[type.small, { color: on ? palette.white : palette.muted }]}>{fmtRange(d.start_date, d.end_date)}</Text>
            </Pressable>
          );
        })}
      </View>
      <View style={styles.card}>
        {week.rows.map((r, i) => (
          <DayRow key={`${r.ref ?? "x"}-${r.date}-${i}`} row={r} />
        ))}
        {week.extras.length > 0 ? <Text style={styles.extrasHead}>Extra runs</Text> : null}
        {week.extras.map((r, i) => (
          <DayRow key={`e-${r.date}-${i}`} row={r} />
        ))}
      </View>
      <RecordCard rec={week.record} />
    </>
  );
}

// --- weeks --------------------------------------------------------------------------------------

function WeeksView({ data }: { data: Adjustments }) {
  const { type } = useTheme();
  return (
    <>
      <MinutesChart series={data.minutes_series} />
      {data.records.map((r) => (
        <RecordCard key={recordKey(r)} rec={r} />
      ))}
      <Text style={type.small}>{data.minutes_note}</Text>
    </>
  );
}

// --- page ---------------------------------------------------------------------------------------

export default function AdaptTab() {
  const { type } = useTheme();
  const { slug, meta, metaError, reloadMeta } = useSession();
  const { data, error, loading, reload } = useLoad(getAdjustments);
  const [view, setView] = useState<"days" | "weeks">("days");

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
  } else if (data.empty_note) {
    body = (
      <>
        {error ? <ErrorNotice error={error} onRetry={reload} /> : null /* a failed refresh, old data still shown */}
        <Notice>{data.empty_note}</Notice>
      </>
    );
  } else {
    body = (
      <>
        {error ? <ErrorNotice error={error} onRetry={reload} /> : null /* a failed refresh, old data still shown */}
        <Choice options={VIEWS} value={view} onChange={(c) => setView(c === "weeks" ? "weeks" : "days")} />
        <Text style={type.small}>PACU changes only next week, after you close a week.</Text>
        {data.notes.map((m, i) => (
          <Notice key={`n-${m.code}-${i}`}>{m.message}</Notice>
        ))}
        {data.replaced_versions.map((v) => (
          <Notice key={`v-${v.version}`}>
            {`Plan version ${v.version} (${v.reason}) was replaced on ${fmtDate(v.superseded_on)} ${v.superseded_on.slice(0, 4)}.`}
          </Notice>
        ))}
        {view === "days" ? (
          data.days.length > 0 ? (
            <DaysView days={data.days} />
          ) : (
            <Notice>No closed weeks in this plan yet.</Notice>
          )
        ) : (
          <WeeksView data={data} />
        )}
      </>
    );
  }
  return (
    <Screen eyebrow="Adapt" title="How your plan adapted" onRefresh={slug ? reload : undefined} refreshing={loading && !!data}>
      {body}
    </Screen>
  );
}

const useStyles = makeStyles(({ palette, outline }) => ({
  flex: { flex: 1 },
  picker: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  pick: { borderRadius: radius.pill, borderWidth: 1.5, borderColor: palette.outlineColor, backgroundColor: palette.card, paddingHorizontal: 14, paddingVertical: 8 },
  card: { backgroundColor: palette.card, borderRadius: radius.card, padding: 16, gap: 16, ...outline },
  row: { gap: 6 },
  rowHead: { flexDirection: "row", alignItems: "center", gap: 8 },
  heatLine: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: 8 },
  extrasHead: { fontFamily: fonts.heading, fontSize: 12, letterSpacing: 0.6, textTransform: "uppercase", color: palette.muted },
  bars: { gap: 4 },
  barLine: { flexDirection: "row", alignItems: "center", gap: 8 },
  barName: { width: 34, fontFamily: fonts.body, fontSize: 12, color: palette.muted },
  barTrack: { flex: 1, height: 10, borderRadius: 5, backgroundColor: palette.track, overflow: "hidden" },
  barFill: { height: 10, borderRadius: 5 },
  barValue: { width: 56, fontFamily: fonts.bodySemi, textAlign: "right", fontSize: 12, color: palette.ink },
}));
