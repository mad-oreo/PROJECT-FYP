import { FieldLabel, type FieldHelp } from "@/FieldLabel";
import { useRef, useState } from "react";
import { Platform, Pressable, Text, TextInput, View } from "react-native";

import { fmtTime } from "@/format";
import { FocusLine } from "@/motion";
import { fonts, radius, useTheme } from "@/theme";

type Mode = "duration" | "clock" | "pace";
type Props = {
  label: string;
  help?: FieldHelp;
  value: string;
  onChange: (time: string) => void;
  mode?: Mode;
  error?: string;
  hint?: string;
  editable?: boolean;
  clearable?: boolean;
};

const units = {
  duration: ["Hours", "Minutes", "Seconds"],
  clock: ["Hours", "Minutes"],
  pace: ["Minutes", "Seconds"],
};
const pad = (v: number) => String(v).padStart(2, "0");

// Keep the in-progress digit separate so the keyboard can enter "06" while
// the form always receives a complete, padded time, including on direct submit.
export function TimerField({ label, help, value, onChange, mode = "duration", error, hint, editable = true, clearable }: Props) {
  const { palette, type } = useTheme();
  const inputs = useRef<(React.ComponentRef<typeof TextInput> | null)[]>([]);
  const [draft, setDraft] = useState<{ index: number; text: string } | null>(null);
  const [warning, setWarning] = useState("");
  const labels = units[mode];
  const parts = value.split(":");
  const numbers = labels.map((_, i) => Number(parts[i] || 0));
  const empty = !parts.some(Boolean);

  function change(index: number, n: number) {
    setWarning("");
    onChange(numbers.map((v, i) => pad(i === index ? n : v)).join(":"));
  }

  return (
    <View style={{ gap: 6 }}>
      <View style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
        <FieldLabel label={label} help={help} flex />
        {clearable && !empty && (
          <Pressable accessibilityRole="button" accessibilityLabel={"Clear " + label} hitSlop={8}
            onPress={() => { inputs.current.forEach(input => input?.blur()); setDraft(null); setWarning(""); onChange(""); }}>
            <Text style={[type.label, { color: palette.focus }]}>Clear</Text>
          </Pressable>
        )}
      </View>
      <View style={{ flexDirection: "row", justifyContent: "center", alignItems: "flex-start" }}>
        {labels.map((unit, i) => {
          const max = i === 0 ? (mode === "clock" ? 23 : 99) : 59;
          const active = draft?.index === i;
          const name = label + ", " + unit.toLowerCase();
          const enter = (raw: string) => {
            if (!/^\d{0,2}$/.test(raw) || Number(raw) > max) {
              setWarning(unit + " must be between 00 and " + max + ".");
              return;
            }
            setDraft({ index: i, text: raw });
            change(i, Number(raw));
            if (raw.length === 2) inputs.current[i + 1]?.focus();
          };
          const step = (delta: number) => {
            inputs.current.forEach(input => input?.blur());
            setDraft(null);
            change(i, (numbers[i] + delta + max + 1) % (max + 1));
          };
          return (
            <View key={unit} style={{ flex: 1, maxWidth: 116, flexDirection: "row" }}>
              <View style={{ flex: 1, gap: 4 }}>
                <Text style={[type.small, { textAlign: "center", color: active ? palette.focus : palette.muted }]}>{unit}</Text>
                <View style={{ borderRadius: radius.control, overflow: "hidden", backgroundColor: active ? palette.tint : palette.track }}>
                  <TextInput
                    ref={input => { inputs.current[i] = input; }}
                    accessibilityLabel={name} keyboardType="number-pad" editable={editable}
                    placeholder={empty ? (clearable ? "––" : "00") : pad(numbers[i])} placeholderTextColor={palette.muted}
                    maxLength={2} underlineColorAndroid="transparent" cursorColor={palette.focus}
                    value={active ? draft.text : empty ? "" : pad(numbers[i])}
                    onFocus={() => setDraft({ index: i, text: "" })}
                    onBlur={() => setDraft(current => current?.index === i ? null : current)}
                    onChangeText={enter}
                    style={[{
                      textAlign: "center", minHeight: 54, padding: 0, fontFamily: fonts.display,
                      fontSize: 29, fontVariant: ["tabular-nums"], color: active ? palette.focus : palette.ink,
                    }, Platform.OS === "web" && { outlineStyle: "solid", outlineWidth: 0 }]}
                  />
                  {active && <FocusLine color={palette.focus} />}
                </View>
                <View style={{ flexDirection: "row", gap: 3 }}>
                  {[-1, 1].map(delta => (
                    <Pressable key={delta} disabled={!editable} accessibilityRole="button"
                      accessibilityLabel={(delta > 0 ? "Increase " : "Decrease ") + name}
                      onPress={() => step(delta)}
                      style={({ pressed }) => ({
                        flex: 1, minHeight: 40, justifyContent: "center", alignItems: "center",
                        backgroundColor: pressed ? palette.tint : palette.tintSoft, borderRadius: 9,
                      })}>
                      <Text style={{ fontFamily: fonts.heading, fontSize: 20, color: palette.focus }}>{delta > 0 ? "+" : "−"}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
              {i < labels.length - 1 && (
                <Text style={{ marginTop: 22, lineHeight: 54, width: 15, textAlign: "center", fontFamily: fonts.display, color: palette.ink, fontSize: 22 }}>:</Text>
              )}
            </View>
          );
        })}
      </View>
      {hint && <Text style={type.small}>{hint}</Text>}
      {warning || error ? <Text accessibilityLiveRegion="polite" style={[type.small, { color: palette.wineText }]}>{warning || error}</Text> : null}
    </View>
  );
}

// The API stores decimal minutes. Only convert back when a runner edits the timer.
export function RunDuration({ value, onChange, error }: { value: string; onChange: (v: string) => void; error?: string }) {
  const time = value ? fmtTime(Number(value) * 60) : "";
  return (
    <TimerField label="Run duration" value={time} error={error} clearable onChange={next => {
      if (!next) return onChange("");
      const [h, m, s] = next.split(":").map(Number);
      onChange(String((h * 3600 + m * 60 + s) / 60));
    }} />
  );
}
