// The plan distance leads on Predict. Onboarding starts with the marathon estimate.
import React, { useState } from "react";
import { RaceBib } from "./RaceBib";
import { Pressable, Text, View } from "react-native";

import { fmtPace, fmtTime } from "@/format";
import { fonts, makeStyles, radius, useTheme } from "@/theme";
import { Notice, Section } from "@/ui";
import type { Prediction } from "@/types";

/** Keep all distances available without changing the training plan. */
export function PredictionView({ result, editable = false }: { result: Prediction; editable?: boolean }) {
  const styles = useStyles();
  const { type } = useTheme();
  const [selected, setSelected] = useState<string | null>(null);
  const [notesOpen, setNotesOpen] = useState(false);
  const distance = selected ?? (editable ? result.target_distance : null) ?? "M";
  const race = result.times.find((t) => t.distance === distance) ?? result.times[0];
  if (!result.available || !race) return null;
  const others = result.times.filter((t) => t.distance !== race.distance);
  return (
    <>
      <RaceBib race={race} editable={editable} />
      <Section title="Other predictions" aside="Tap to view" />
      <View style={styles.tiles}>
        {others.map((t) => (
          <Pressable key={t.distance} style={styles.tile} accessibilityRole="button" accessibilityLabel={"Show " + t.name + " on bib"} onPress={() => setSelected(t.distance)}>
            <View style={styles.tileChip}>
              <Text style={styles.tileChipText}>{t.name}</Text>
            </View>
            <Text style={styles.tileTime} numberOfLines={1} adjustsFontSizeToFit>
              {fmtTime(t.time_s)}
            </Text>
            <Text style={type.small}>{fmtPace(t.pace_s_per_km)}</Text>
          </Pressable>
        ))}
      </View>
      <Pressable
        onPress={() => setNotesOpen((open) => !open)}
        accessibilityRole="button"
        aria-expanded={notesOpen}
        style={styles.notesToggle}
      >
        <Text style={styles.notesToggleText}>Prediction notes</Text>
        <View style={[styles.chevron, { transform: [{ rotate: notesOpen ? "225deg" : "45deg" }] }]} />
      </Pressable>
      {notesOpen ? (
        <View style={styles.notes}>
          <Notice>{result.error_note}</Notice>
          {result.conversion_note ? <Notice>{result.conversion_note}</Notice> : null}
        </View>
      ) : null}
      {result.out_of_range.map((w) => (
        <Notice key={w} kind="warning">
          {w}
        </Notice>
      ))}
    </>
  );
}

const useStyles = makeStyles(({ palette, outline }) => ({
  notes: { gap: 8 },
  notesToggle: { minHeight: 44, flexDirection: "row", alignItems: "center", gap: 12, paddingHorizontal: 16, backgroundColor: palette.card, borderRadius: radius.card, ...outline },
  notesToggleText: { flex: 1, fontFamily: fonts.heading, fontSize: 14, color: palette.strong },
  chevron: { width: 9, height: 9, borderRightWidth: 2, borderBottomWidth: 2, borderColor: palette.strong },
  tiles: { flexDirection: "row", gap: 10 },
  tile: { flex: 1, minWidth: 0, alignItems: "center", gap: 8, backgroundColor: palette.card, borderRadius: radius.card, paddingVertical: 14, paddingHorizontal: 8, ...outline },
  tileChip: { backgroundColor: palette.tint, borderRadius: 12, borderWidth: 1.5, borderColor: palette.outlineColor, paddingHorizontal: 5, paddingVertical: 3, maxWidth: "100%" },
  tileChipText: { fontFamily: fonts.heading, fontSize: 11, lineHeight: 14, textAlign: "center", color: palette.onTint },
  tileTime: { fontFamily: fonts.display, fontSize: 16, letterSpacing: -0.4, color: palette.ink },
}));
