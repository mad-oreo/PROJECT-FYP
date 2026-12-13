// The predicted race times as the server returns them: the marathon on a race bib, the other three
// distances as tiles, then the server's notes. Shared by onboarding Predict and the Predict tab.
import React from "react";
import { Text, View } from "react-native";

import { fmtPace, fmtTime } from "@/format";
import { fonts, makeStyles, radius, useTheme } from "@/theme";
import { Notice, Section, TripleStripe } from "@/ui";
import type { Prediction, PredictedTime } from "@/types";

/** Nothing until the server has a prediction with a marathon time. */
export function PredictionView({ result }: { result: Prediction }) {
  const styles = useStyles();
  const { type } = useTheme();
  const marathon = result.times.find((t) => t.distance === "M");
  if (!result.available || !marathon) return null;
  const others = result.times.filter((t) => t.distance !== "M");
  return (
    <>
      <Hero main={marathon} />
      <Section title="Your full range" />
      <View style={styles.tiles}>
        {others.map((t) => (
          <View key={t.distance} style={styles.tile}>
            <View style={styles.tileChip}>
              <Text style={styles.tileChipText}>{t.name}</Text>
            </View>
            <Text style={styles.tileTime} numberOfLines={1} adjustsFontSizeToFit>
              {fmtTime(t.time_s)}
            </Text>
            <Text style={type.small}>{fmtPace(t.pace_s_per_km)}</Text>
          </View>
        ))}
      </View>
      <Notice>{result.error_note}</Notice>
      {result.conversion_note ? <Notice>{result.conversion_note}</Notice> : null}
      {result.out_of_range.map((w) => (
        <Notice key={w} kind="warning">
          {w}
        </Notice>
      ))}
    </>
  );
}

/** The prediction card: a white race bib with four pin holes on a navy card with the triple stripe. */
function Hero({ main }: { main: PredictedTime }) {
  const styles = useStyles();
  return (
    <View style={styles.hero}>
      <TripleStripe />
      <View style={styles.heroBody}>
        <View style={styles.bib}>
          <View style={[styles.hole, { top: 9, left: 9 }]} />
          <View style={[styles.hole, { top: 9, right: 9 }]} />
          <View style={[styles.hole, { bottom: 9, left: 9 }]} />
          <View style={[styles.hole, { bottom: 9, right: 9 }]} />
          <Text style={styles.bibEyebrow}>Predicted finish</Text>
          <Text style={styles.bibName}>{main.name}</Text>
          <Text style={styles.bibTime} numberOfLines={1} adjustsFontSizeToFit>
            {fmtTime(main.time_s)}
          </Text>
          <View style={styles.bibPace}>
            <Text style={styles.bibPaceLabel}>PACE</Text>
            <Text style={styles.bibPaceValue}>{fmtPace(main.pace_s_per_km)}</Text>
          </View>
        </View>
      </View>
    </View>
  );
}

// The bib is light in both modes, so its eyebrow colour is fixed (dark red), not themed.
const BIB_RED = "#B81C25";

const useStyles = makeStyles(({ palette, shadow, outline }) => ({
  hero: { backgroundColor: palette.heroBg, borderRadius: radius.card, overflow: "hidden", boxShadow: shadow.red, marginRight: 4, marginBottom: 4, ...outline },
  heroBody: { padding: 14 },
  bib: { backgroundColor: palette.bib, borderRadius: 10, borderWidth: 1.5, borderColor: palette.bibInk, paddingVertical: 20, paddingHorizontal: 28, gap: 4 },
  hole: { position: "absolute", width: 9, height: 9, borderRadius: 5, backgroundColor: palette.heroBg, borderWidth: 1.5, borderColor: palette.bibInk },
  bibEyebrow: { fontFamily: fonts.heading, fontSize: 11, letterSpacing: 1.2, textTransform: "uppercase", color: BIB_RED },
  bibName: { fontFamily: fonts.heading, fontSize: 16, color: palette.bibInk },
  bibTime: { fontFamily: fonts.display, fontSize: 54, lineHeight: 62, letterSpacing: -1.5, color: palette.bibInk },
  bibPace: { flexDirection: "row", alignSelf: "flex-start", alignItems: "center", gap: 7, backgroundColor: palette.periwinkle, borderWidth: 1.5, borderColor: palette.bibInk, paddingHorizontal: 12, paddingVertical: 6, borderRadius: radius.pill, marginTop: 6 },
  bibPaceLabel: { fontFamily: fonts.bodySemi, fontSize: 11, letterSpacing: 0.5, color: palette.bibInk },
  bibPaceValue: { fontFamily: fonts.heading, fontSize: 14, color: palette.bibInk },

  tiles: { flexDirection: "row", gap: 10 },
  tile: { flex: 1, minWidth: 0, alignItems: "center", gap: 8, backgroundColor: palette.card, borderRadius: radius.card, paddingVertical: 14, paddingHorizontal: 8, ...outline },
  tileChip: { backgroundColor: palette.tint, borderRadius: 12, borderWidth: 1.5, borderColor: palette.outlineColor, paddingHorizontal: 10, paddingVertical: 3, maxWidth: "100%" },
  tileChipText: { fontFamily: fonts.heading, fontSize: 11, lineHeight: 14, textAlign: "center", color: palette.onTint },
  tileTime: { fontFamily: fonts.display, fontSize: 19, letterSpacing: -0.4, color: palette.ink },
}));
