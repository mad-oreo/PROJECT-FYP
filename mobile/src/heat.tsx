// Heat pieces: the level chip, the hour strip and the legend. Level names and colours come from the
// server (HeatView.levels); nothing is hard-coded here, and colour is never the only signal.
import React from "react";
import { ScrollView, Text, View } from "react-native";

import { makeStyles, useTheme } from "./theme";
import type { HeatAdvice, HeatLevel, HourWbgt } from "./types";

/** A colour square plus the level text (ink), e.g. "Hot". */
export function HeatChip({ level, label, colour }: { level?: number | null; label: string; colour: string }) {
  const styles = useStyles();
  const { type } = useTheme();
  return (
    <View accessible accessibilityLabel={`Heat: ${label}`} style={styles.chip}>
      <View style={[styles.square, { backgroundColor: colour }]} />
      <Text style={type.label}>{level != null ? `${level} · ${label}` : label}</Text>
    </View>
  );
}

/** Keep the year visible when a demo date uses an older day's weather. */
export function HeatSource({ advice, showCity = false }: { advice: HeatAdvice; showCity?: boolean }) {
  const { type } = useTheme();
  if (!advice.weather_source || advice.wbgt_mean == null) return null;
  const source = advice.replayed_from
    ? `Historical replay from ${advice.replayed_from}`
    : advice.weather_source === "fixture" ? "Recorded sample" : "Hourly weather estimate";
  return <Text style={type.small}>{showCity ? `${advice.location_city} · ${source}` : source}</Text>;
}

type HourStripProps = {
  hours: HourWbgt[];
  /** HeatSession.best_start ("HH:MM") or null. */
  best: string | null;
  /** HeatView.levels: the colour of each hour comes from here. */
  levels: HeatLevel[];
};

/** WBGT by start hour: a coloured bar, the hour and the value under it; the best start is outlined and marked. */
export function HourStrip({ hours, best, levels }: HourStripProps) {
  const styles = useStyles();
  const { palette, type } = useTheme();
  if (hours.length === 0) return null;
  const colourOf = (n: number) => levels.find((l) => l.level === n)?.colour ?? palette.faint;
  const labelOf = (n: number) => levels.find((l) => l.level === n)?.label ?? "";
  const bestHour = best ? best.slice(0, 2) : null;
  const label = `WBGT by start hour: ${hours.map((h) => `${h.hour} ${h.wbgt}${labelOf(h.level) ? `, ${labelOf(h.level)}` : ""}`).join("; ")}.${best ? ` Best start ${best}.` : ""}`;
  return (
    <ScrollView
      horizontal
      accessible
      accessibilityLabel={label}
      showsHorizontalScrollIndicator
      contentContainerStyle={styles.strip}
    >
      {hours.map((h) => {
        const isBest = bestHour !== null && h.hour.slice(0, 2) === bestHour;
        return (
          <View key={h.hour} style={styles.hourCol}>
            {bestHour ? <Text style={[type.small, styles.mark]}>{isBest ? "best" : "\u00a0"}</Text> : null}
            <View style={[styles.hourBar, { backgroundColor: colourOf(h.level) }, isBest && { borderWidth: 3 }]} />
            <Text style={[type.small, styles.hourText]}>{h.hour.slice(0, 2)}</Text>
            <Text style={[type.label, styles.hourText]}>{h.wbgt.toFixed(1)}</Text>
          </View>
        );
      })}
    </ScrollView>
  );
}

/** The heat levels with their bounds, colour square first. */
export function HeatLegend({ levels }: { levels: HeatLevel[] }) {
  const styles = useStyles();
  const { type } = useTheme();
  const range = (l: HeatLevel) => (l.lower == null ? `below ${l.upper}` : l.upper == null ? `${l.lower} and above` : `${l.lower} to ${l.upper}`);
  const label = `Heat levels (WBGT): ${levels.map((l) => `${l.level} ${l.label}, ${range(l)}`).join("; ")}.`;
  return (
    <View accessible accessibilityLabel={label} style={styles.legend}>
      {levels.map((l) => (
        <View key={l.level} style={styles.legendItem}>
          <View style={[styles.square, { backgroundColor: l.colour }]} />
          <Text style={type.small}>{`${l.label} · ${range(l)}`}</Text>
        </View>
      ))}
    </View>
  );
}

const useStyles = makeStyles(({ palette }) => ({
  chip: { flexDirection: "row", alignItems: "center", gap: 7, alignSelf: "flex-start", paddingVertical: 4, paddingHorizontal: 10, borderRadius: 999, borderWidth: 1.5, borderColor: palette.outlineColor, backgroundColor: palette.card },
  square: { width: 12, height: 12, borderRadius: 3, borderWidth: 1.5, borderColor: palette.outlineColor },
  strip: { flexGrow: 1, gap: 6, paddingBottom: 6 },
  hourCol: { flexGrow: 1, minWidth: 40, alignItems: "center" },
  mark: { fontSize: 11, lineHeight: 15, marginBottom: 3, color: palette.strong },
  hourBar: { width: "100%", height: 34, borderRadius: 4, borderWidth: 1.5, borderColor: palette.outlineColor },
  hourText: { fontSize: 12, lineHeight: 16, textAlign: "center" },
  legend: { gap: 6 },
  legendItem: { flexDirection: "row", alignItems: "center", gap: 8 },
}));
