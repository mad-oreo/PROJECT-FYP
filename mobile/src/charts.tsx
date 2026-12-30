// Plain-View charts for Today, Plan and Adapt (no chart library). Display only: bar heights are
// scaled to the largest value on screen; every number and sentence comes from the server.
import React from "react";
import { useEntrance } from "./motion";
import { Animated, Pressable, Text, View } from "react-native";

import { makeStyles, useTheme } from "./theme";
import type { MinutesPoint, PaceRow } from "./types";

const CHART_H = 96;

// --- KmChart --------------------------------------------------------------------------------------

type KmChartProps = {
  /** Planned km of each week. */
  weeks: number[];
  /** Km actually run in each week (null = not run yet); same length as `weeks`. */
  ran: (number | null)[];
  /** The current week: drawn in red (selected state). */
  currentIndex: number | null;
  /** Weeks PACU changed: a small amber dot above the bar. */
  eased?: boolean[];
  /** Phase letter under each bar ("base", "build"...), null for none. */
  phases?: (string | null)[];
  /** Week names for the axis and screen readers; falls back to 1, 2, 3... Plan labels can restart after a re-plan. */
  labels?: string[];
  /** Tap a bar to pick that week. */
  onSelect?: (index: number) => void;
};

/** Planned km per week as bars, with the km run as a navy bar beside each (both scaled to the same maximum). */
export function KmChart({ weeks, ran, currentIndex, eased, phases, labels, onSelect }: KmChartProps) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const grow = useEntrance(540);
  const max = Math.max(1, ...weeks, ...ran.map((v) => v ?? 0));
  const name = (i: number) => labels?.[i] ?? String(i + 1);
  const label = `Planned km per week: ${weeks.map((k, i) => `week ${name(i)} ${k}${ran[i] != null ? `, ran ${ran[i]}` : ""}${eased?.[i] ? ", eased" : ""}`).join("; ")}.`;
  return (
    <View accessible={!onSelect} accessibilityLabel={onSelect ? undefined : label} style={styles.kmRow}>
      {weeks.map((km, i) => {
        const current = i === currentIndex;
        const r = ran[i];
        const bar = (
          <View style={styles.kmCol}>
            <View style={styles.dotSlot}>{eased?.[i] ? <View style={[styles.dot, { backgroundColor: palette.amber }]} /> : null}</View>
            <Animated.View style={[styles.kmTrack, { transformOrigin: "center bottom", transform: [{ scaleY: grow }] }]}>
              <View style={[styles.kmBar, { height: Math.max(2, (km / max) * CHART_H), backgroundColor: current ? palette.red : palette.periwinkle }]} />
              <View style={[styles.kmBar, styles.kmRanBar, r != null && r > 0 ? { height: Math.max(2, (r / max) * CHART_H) } : styles.kmNone]} />
            </Animated.View>
            <Text style={[type.small, styles.axis]} numberOfLines={1}>{name(i)}</Text>
            {phases ? <Text style={[type.small, styles.axis]} numberOfLines={1}>{phases[i] ?? ""}</Text> : null}
          </View>
        );
        return onSelect ? (
          <Pressable key={i} accessibilityRole="button" accessibilityState={{ selected: current }} accessibilityLabel={`Week ${name(i)}, ${km} km planned${r != null ? ", ran " + r + " km" : ""}`} onPress={() => onSelect(i)} style={styles.kmCell}>
            {bar}
          </Pressable>
        ) : (
          <View key={i} style={styles.kmCell}>{bar}</View>
        );
      })}
    </View>
  );
}

// --- MinutesChart ---------------------------------------------------------------------------------

/** Planned vs ran minutes per week: a pair of bars (periwinkle planned, navy ran). `series` is Adjustments.minutes_series. */
export function MinutesChart({ series }: { series: MinutesPoint[] }) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  const grow = useEntrance(540);
  if (series.length === 0) return null;
  const max = Math.max(1, ...series.map((p) => Math.max(p.planned, p.ran)));
  const label = `Minutes planned and ran per week: ${series.map((p, i) => `week ${i + 1} planned ${Math.round(p.planned)}, ran ${Math.round(p.ran)}`).join("; ")}.`;
  return (
    <View accessible accessibilityLabel={label}>
      <View style={styles.kmRow}>
        {series.map((p, i) => (
          <View key={p.week_start} style={styles.kmCell}>
            <Animated.View style={[styles.pairTrack, { transformOrigin: "center bottom", transform: [{ scaleY: grow }] }]}>
              <View style={[styles.pairBar, { height: Math.max(2, (p.planned / max) * CHART_H), backgroundColor: palette.periwinkle }]} />
              <View style={[styles.pairBar, { height: Math.max(2, (p.ran / max) * CHART_H), backgroundColor: palette.strong }]} />
            </Animated.View>
            <Text style={[type.small, styles.axis]}>{i + 1}</Text>
          </View>
        ))}
      </View>
      <View style={styles.legend}>
        <View style={[styles.swatch, { backgroundColor: palette.periwinkle }]} />
        <Text style={type.small}>Planned</Text>
        <View style={[styles.swatch, { backgroundColor: palette.strong }]} />
        <Text style={type.small}>Ran</Text>
      </View>
    </View>
  );
}

// --- StepBar --------------------------------------------------------------------------------------

export type StepSegment = { minutes: number; zone: string | null; label?: string };

/** One run as a bar of its segments (warm-up, reps, cool-down), widths by minutes, colours by zone. */
export function StepBar({ segments }: { segments: StepSegment[] }) {
  const styles = useStyles();
  const { zoneColors, type } = useTheme();
  if (segments.length === 0) return null;
  const label = `Run structure: ${segments.map((s) => `${s.label ?? s.zone ?? "segment"} ${Math.round(s.minutes)} min`).join(", ")}.`;
  return (
    <View accessible accessibilityLabel={label} style={styles.stepBar}>
      {segments.map((s, i) => {
        const z = zoneColors(s.zone);
        return (
          <View key={i} style={[styles.stepSeg, { flexGrow: Math.max(s.minutes, 0.5), backgroundColor: z.bar }]}>
            {s.zone ? <Text style={[type.pill, { color: z.text }]} numberOfLines={1}>{s.zone}</Text> : null}
          </View>
        );
      })}
    </View>
  );
}

// --- PaceTiles ------------------------------------------------------------------------------------

/** The pace table as tiles. `highlightZone` ("Z2") marks the tile whose label starts with it. */
export function PaceTiles({ paces, highlightZone }: { paces: PaceRow[]; highlightZone?: string | null }) {
  const styles = useStyles();
  const { palette, type, outline } = useTheme();
  const label = `Paces: ${paces.map((p) => `${p.label} ${p.pace}`).join("; ")}.`;
  return (
    <View accessible accessibilityLabel={label} style={styles.tiles}>
      {paces.map((p) => {
        const hit = !!highlightZone && (p.label === highlightZone || p.label.split(" ")[0] === highlightZone);
        return (
          <View key={p.label} style={[styles.tile, outline, hit && { backgroundColor: palette.tintSoft, borderWidth: 2.5 }]}>
            <Text style={type.small}>{p.label}</Text>
            <Text style={[type.label, { color: palette.strong }]}>{p.pace}</Text>
          </View>
        );
      })}
    </View>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  kmRow: { flexDirection: "row", alignItems: "flex-end", gap: 4 },
  kmCell: { flex: 1, minWidth: 0 },
  kmCol: { alignItems: "center" },
  dotSlot: { height: 10, justifyContent: "center" },
  dot: { width: 7, height: 7, borderRadius: 4 },
  kmTrack: { height: CHART_H, width: "100%", flexDirection: "row", alignItems: "flex-end", gap: 1 },
  kmBar: { flex: 1, borderWidth: 1.5, borderColor: palette.outlineColor, borderRadius: 3 },
  kmNone: { height: 0, borderWidth: 0 },
  kmRanBar: { backgroundColor: palette.strong },
  axis: { fontSize: 10, lineHeight: 14, marginTop: 3, textAlign: "center" },
  pairTrack: { height: CHART_H, flexDirection: "row", alignItems: "flex-end", gap: 2 },
  pairBar: { flex: 1, borderWidth: 1.5, borderColor: palette.outlineColor, borderRadius: 3 },
  legend: { flexDirection: "row", alignItems: "center", gap: 6, marginTop: 8 },
  swatch: { width: 12, height: 12, borderRadius: 3, borderWidth: 1.5, borderColor: palette.outlineColor },
  stepBar: { flexDirection: "row", height: 30, borderWidth: 1.5, borderColor: palette.outlineColor, borderRadius: 8, overflow: "hidden" },
  stepSeg: { flexBasis: 0, alignItems: "center", justifyContent: "center", borderRightWidth: 1, borderRightColor: palette.outlineColor },
  tiles: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  tile: { flexGrow: 1, flexBasis: "30%", borderRadius: 12, paddingVertical: 8, paddingHorizontal: 10, backgroundColor: palette.card },
}));
