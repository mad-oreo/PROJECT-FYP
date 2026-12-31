// Session detail: the steps of one run (plan pace and heat pace) and its heat advice. Everything shown
// comes from the server; heat advice never changes the plan.
import { router, useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { getHeat, getToday } from "@/api";
import { StepBar } from "@/charts";
import { fmtDate, fmtKm, fmtMin } from "@/format";
import { HeatChip, HeatLegend, HeatSource, HourStrip } from "@/heat";
import { makeStyles, useTheme } from "@/theme";
import type { HeatSession, HeatView, SessionDetail } from "@/types";
import { Card, Divider, ErrorNotice, Loading, Notice, PrimaryButton, Screen, ToggleRow, ZonePill } from "@/ui";
import { useLoad } from "@/useLoad";

export default function SessionScreen() {
  const params = useLocalSearchParams<{ ref: string }>();
  const ref = Array.isArray(params.ref) ? params.ref[0] : params.ref;
  const styles = useStyles();
  const { type } = useTheme();
  const [indoor, setIndoor] = useState(false);
  const today = useLoad(getToday);
  // Always asked: with heat off the server answers {on: false} without fetching weather.
  const heat = useLoad((s) => getHeat(s, indoor ? [ref] : []));
  const toggleIndoor = (v: boolean) => {
    setIndoor(v);
    heat.reload();
  };

  const view = today.data;
  if (!view) {
    return <Screen>{today.error ? <ErrorNotice error={today.error} onRetry={today.reload} /> : <Loading />}</Screen>;
  }
  const full = view.today_sessions.find((s) => s.ref === ref) ?? null;
  const next = view.next_runs.find((n) => n.ref === ref) ?? null;
  if (!full && !next) {
    return (
      <Screen>
        <Notice kind="warning">Session not found.</Notice>
        <PrimaryButton title="Back to Today" secondary onPress={() => router.replace("/")} />
      </Screen>
    );
  }
  const h = heat.data?.sessions.find((x) => x.ref === ref);

  return (
    <Screen onRefresh={() => (today.reload(), heat.reload())} refreshing={today.loading || heat.loading}>
      {full ? <FullRun s={full} h={heat.error ? undefined : h} /> : null}
      {!full && next ? (
        <Card title={next.title}>
          <View style={styles.row}>
            <Text style={type.bodySoft}>{fmtDate(next.date)}</Text>
            <ZonePill zone={next.zone} />
          </View>
          <Text style={type.bodySoft}>{[fmtMin(next.planned_min), next.main_pace].filter(Boolean).join(" · ")}</Text>
        </Card>
      ) : null}
      {heat.data?.on || (view.heat_on && (heat.error || !heat.data)) ? (
        <HeatCard
          data={heat.error ? null : heat.data}
          h={h}
          failed={!!heat.error}
          loading={heat.loading && !heat.data}
          indoor={indoor}
          onIndoor={toggleIndoor}
        />
      ) : null}
    </Screen>
  );
}

function FullRun({ s, h }: { s: SessionDetail; h?: HeatSession }) {
  const { type } = useTheme();
  const styles = useStyles();
  const adv = h?.advice ?? null;
  const showHeat = !!adv;
  const effort = !!adv?.effort_mode;
  // Effort mode has no pace target; a zone missing from paces_adjusted shows a dash, never the plan pace.
  const heatCell = (zone: string | null) =>
    effort ? (adv?.rpe_range ? `By feel · RPE ${adv.rpe_range[0]}–${adv.rpe_range[1]}` : "By feel") : (zone && h?.paces_adjusted[zone]) || "–";
  return (
    <Card title={s.title} aside={fmtDate(s.date)}>
      <View style={styles.row}>
        <Text style={[type.small, styles.flex]}>
          {`${fmtMin(s.minutes)} · ${fmtKm(s.km)}`}
          {s.rpe_range ? ` · feel RPE ${s.rpe_range[0]}-${s.rpe_range[1]}` : ""}
        </Text>
        <ZonePill zone={s.zone} />
      </View>
      <StepBar segments={s.segments} />
      <View style={styles.table}>
        <View style={styles.tr}>
          <Text style={[type.sectionLabel, styles.cStep]}>Step</Text>
          <Text style={[type.sectionLabel, styles.cPace]}>Plan</Text>
          {showHeat ? <Text style={[type.sectionLabel, styles.cPace]}>In heat</Text> : null}
        </View>
        {s.segments.map((g, i) => (
          <View key={i} style={styles.tr}>
            <View style={styles.cStep}>
              <Text style={type.label}>{g.kind}</Text>
              <Text style={type.small}>{`${fmtMin(g.minutes)} · ${fmtKm(g.km)}${g.zone ? ` · ${g.zone}` : ""}`}</Text>
            </View>
            <Text style={[type.label, styles.cPace]}>{g.pace}</Text>
            {showHeat ? <Text style={[type.label, styles.cPace]}>{heatCell(g.zone)}</Text> : null}
          </View>
        ))}
      </View>
      <Text style={type.small}>
        {effort
          ? `Paces per km. ${adv?.user_message || "No pace target in this heat: run by feel."}`
          : showHeat
          ? `Paces per km. "In heat" is the plan pace slowed for the weather${adv?.planned_start ? ` at ${adv.planned_start}` : ""}.`
          : "Paces per km."}
      </Text>
    </Card>
  );
}

type HeatCardProps = {
  data: HeatView | null;
  h?: HeatSession;
  failed: boolean;
  loading: boolean;
  indoor: boolean;
  onIndoor: (v: boolean) => void;
};

function HeatCard({ data, h, failed, loading, indoor, onIndoor }: HeatCardProps) {
  const { type, palette } = useTheme();
  const styles = useStyles();
  const [picked, setPicked] = useState<string | null>(null);
  const adv = h?.advice ?? null;
  const title = data?.city ? `Heat${adv?.planned_start ? ` at ${adv.planned_start}` : ""} · ${data.city}` : "Heat";
  return (
    <>
      <Card title={title}>
        {failed ? <Notice kind="warning">Weather is unavailable, so there is no heat advice right now.</Notice> : null}
        {loading ? <Loading /> : null}
        {data && !h && !failed ? <Notice>No weather forecast for this run yet.</Notice> : null}
        {data && h && !adv ? <Notice>Treadmill: no heat advice for this run.</Notice> : null}
        {data && h && adv ? (
          <>
            <View style={styles.row}>
              {h.level_label && h.colour ? <HeatChip level={adv.heat_level} label={h.level_label} colour={h.colour} /> : null}
              {adv.wbgt_mean != null ? (
                <Text style={type.bodySoft}>{`${adv.wbgt_mean.toFixed(1)}° WBGT${adv.wbgt_max != null ? ` · max ${adv.wbgt_max.toFixed(1)}` : ""}`}</Text>
              ) : null}
            </View>
            <HeatSource advice={adv} />
            {adv.user_message ? <Text style={type.body}>{adv.user_message}</Text> : null}
            {h.hours.length > 0 ? (
              <>
                <Text style={type.sectionLabel}>Start time · WBGT by hour</Text>
                <HourStrip hours={h.hours} best={h.best_start} levels={data.levels} />
              </>
            ) : null}
            {h.best_start ? (
              <Text style={type.body}>
                {`Cooler start: ${h.best_start}`}
                {adv.best_wbgt_mean != null ? `, ${adv.best_wbgt_mean.toFixed(1)}° WBGT` : ""}
              </Text>
            ) : null}
            {adv.swap_options.length > 0 ? (
              <View style={styles.swaps}>
                {adv.swap_options.map((o) => (
                  <Pressable
                    key={o}
                    onPress={() => setPicked(o)}
                    accessibilityRole="button"
                    accessibilityState={{ selected: picked === o }}
                    style={[styles.swap, picked === o && { backgroundColor: palette.tint }]}
                  >
                    <Text style={type.label}>{o}</Text>
                  </Pressable>
                ))}
              </View>
            ) : null}
            {picked ? <Notice>{`${picked}. This is advice only.`}</Notice> : null}
            <Text style={type.small}>Advice only — your plan does not change.</Text>
          </>
        ) : null}
        {data || indoor ? (
          <>
            <Divider />
            <ToggleRow label="On a treadmill (no heat advice)" value={indoor} onValueChange={onIndoor} />
          </>
        ) : null}
      </Card>
      {data ? (
        <>
          <Card title="Heat levels (WBGT)">
            <HeatLegend levels={data.levels} />
          </Card>
          <Text style={type.small}>{data.attribution}</Text>
        </>
      ) : null}
    </>
  );
}

const useStyles = makeStyles(({ palette, outline }) => ({
  flex: { flex: 1 },
  row: { flexDirection: "row", alignItems: "center", gap: 10, flexWrap: "wrap" },
  table: { gap: 8, marginTop: 4 },
  tr: { flexDirection: "row", alignItems: "center", gap: 8 },
  cStep: { flex: 1 },
  cPace: { width: 78, textAlign: "right" },
  swaps: { gap: 8 },
  swap: { ...outline, borderRadius: 12, paddingVertical: 10, paddingHorizontal: 12, backgroundColor: palette.card },
}));
