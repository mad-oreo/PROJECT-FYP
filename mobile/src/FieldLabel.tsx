import { useRef, useState } from "react";
import { Modal, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { makeStyles, useTheme } from "@/theme";

export type FieldHelp = { body: string; example?: string };

type Props = { label: string; help?: FieldHelp; color?: string; flex?: boolean };
type Anchor = { x: number; y: number; height: number };

export function FieldLabel({ label, help, color, flex }: Props) {
  const { type } = useTheme();
  const text = <Text style={[type.label, color ? { color } : null, help && styles.shrink, flex && !help && styles.flex]}>{label}</Text>;
  if (!help) return text;
  return (
    <View style={[styles.row, flex && styles.flex]}>
      {text}
      <InfoButton label={label} help={help} />
    </View>
  );
}

function InfoButton({ label, help }: { label: string; help: FieldHelp }) {
  const theme = useStyles();
  const trigger = useRef<React.ComponentRef<typeof Pressable>>(null);
  const [anchor, setAnchor] = useState<Anchor | null>(null);
  const open = () => trigger.current?.measureInWindow((x, y, width, height) => {
    setAnchor({ x: x + width / 2, y, height });
  });
  return (
    <>
      <Pressable ref={trigger} onPress={open} accessibilityRole="button" accessibilityLabel={"Help with " + label}
        aria-expanded={!!anchor} hitSlop={6} style={styles.trigger}>
        <Text style={theme.info} allowFontScaling={false}>i</Text>
      </Pressable>
      {anchor && <Tip label={label} help={help} anchor={anchor} close={() => setAnchor(null)} />}
    </>
  );
}

function Tip({ label, help, anchor, close }: { label: string; help: FieldHelp; anchor: Anchor; close: () => void }) {
  const { type } = useTheme();
  const theme = useStyles();
  const { width, height } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const w = Math.min(350, width - insets.left - insets.right - 32);
  const left = Math.max(insets.left + 16, Math.min(anchor.x - w / 2, width - insets.right - 16 - w));
  // Align to the button without reserving space in the form, even after scrolling.
  const above = anchor.y - insets.top;
  const below = height - insets.bottom - anchor.y - anchor.height;
  const up = below < 235 && above > below;
  const pin = up ? { bottom: height - anchor.y + 9 } : { top: anchor.y + anchor.height + 9 };
  const arrow = up ? { bottom: -6 } : { top: -6 };
  return (
    <Modal transparent visible onRequestClose={close}>
      <Pressable style={StyleSheet.absoluteFill} accessible={false} onPress={close} />
      <View accessibilityViewIsModal style={[theme.box, pin, { width: w, left, maxHeight: Math.max(100, (up ? above : below) - 24) }]}>
        <View style={[theme.arrow, arrow, { left: Math.min(w - 30, Math.max(14, anchor.x - left - 7)) }]} />
        <View style={styles.header}>
          <Text accessibilityRole="header" style={[type.cardTitle, styles.flex]}>{label}</Text>
          <Pressable onPress={close} accessibilityRole="button" accessibilityLabel="Close tip" style={styles.close}>
            <Text style={type.cardTitle}>×</Text>
          </Pressable>
        </View>
        <ScrollView contentContainerStyle={styles.body}>
          <Text style={type.bodySoft}>{help.body}</Text>
          {help.example && <Text style={[type.label, theme.example]}>{help.example}</Text>}
        </ScrollView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  shrink: { flexShrink: 1 },
  row: { flexDirection: "row", alignItems: "center", gap: 5 },
  trigger: { width: 24, height: 24, marginVertical: -3, justifyContent: "center", alignItems: "center" },
  header: { flexDirection: "row", alignItems: "center", paddingLeft: 15, paddingRight: 3, paddingTop: 3 },
  close: { width: 44, height: 44, justifyContent: "center", alignItems: "center" },
  body: { paddingHorizontal: 15, paddingBottom: 15, gap: 10 },
});

const useStyles = makeStyles(({ palette, type }) => ({
  info: { ...type.label, textAlign: "center", fontSize: 12, lineHeight: 16, width: 18, height: 18, borderRadius: 9,
    color: palette.strong, borderColor: palette.strong, borderWidth: 1, backgroundColor: palette.tint },
  box: { position: "absolute", borderWidth: 1.5, borderColor: palette.strong, borderRadius: 16,
    backgroundColor: palette.card, boxShadow: "0px 8px 24px rgba(0, 10, 36, 0.32)" },
  arrow: { position: "absolute", height: 12, width: 12, backgroundColor: palette.strong, transform: [{ rotate: "45deg" }] },
  example: { padding: 11, backgroundColor: palette.tint, color: palette.onTint, borderRadius: 10 },
}));
