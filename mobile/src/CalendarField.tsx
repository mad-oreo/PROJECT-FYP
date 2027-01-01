import { FieldLabel, type FieldHelp } from "@/FieldLabel";
import { Reveal } from "@/motion";
import { useState } from "react";
import { Pressable, Text, View } from "react-native";

import { fmtDate } from "@/format";
import { radius, useTheme } from "@/theme";

type Props = {
  label: string;
  help?: FieldHelp;
  value: string;
  onChange: (date: string) => void;
  min?: string;
  max?: string;
};

// Work in calendar dates throughout. Converting local midnight to UTC can shift a day.
function iso(year: number, month: number, day: number) {
  return [year, month + 1, day].map(n => String(n).padStart(2, "0")).join("-");
}

export function CalendarField({ label, help, value, onChange, min, max }: Props) {
  const { palette, type } = useTheme();
  const [month, setMonth] = useState<Date | null>(null);
  const selected = value ? fmtDate(value) + " " + value.slice(0, 4) : "Choose date";

  function toggle() {
    const [y, m] = (value || min || "").split("-").map(Number);
    setMonth(month ? null : y && m ? new Date(y, m - 1, 1) : new Date());
  }

  function calendar(cursor: Date) {
    const y = cursor.getFullYear();
    const m = cursor.getMonth();
    const first = new Date(y, m, 1);
    const offset = (first.getDay() + 6) % 7;
    const count = new Date(y, m + 1, 0).getDate();
    const rows = Math.ceil((offset + count) / 7);
    const weekdays = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"];

    function move(direction: number) {
      const disabled = direction < 0 ? !!min && iso(y, m, 1) <= min : !!max && iso(y, m, count) >= max;
      return (
        <Pressable accessibilityRole="button" accessibilityLabel={direction < 0 ? "Previous month" : "Next month"}
          disabled={disabled} accessibilityState={{ disabled }}
          onPress={() => setMonth(new Date(y, m + direction, 1))}
          style={{ width: 44, height: 44, alignItems: "center", justifyContent: "center", opacity: disabled ? 0.3 : 1 }}>
          <Text style={type.pageTitle}>{direction < 0 ? "‹" : "›"}</Text>
        </Pressable>
      );
    }

    return (
      <View>
        <View style={{ flexDirection: "row", justifyContent: "space-between", alignItems: "center" }}>
          {move(-1)}
          <Text style={type.cardTitle} accessibilityLiveRegion="polite">{first.toLocaleDateString("en-GB", { month: "long", year: "numeric" })}</Text>
          {move(1)}
        </View>
        <View style={{ flexDirection: "row" }}>
          {weekdays.map(day => <Text key={day} style={[type.small, { flex: 1, textAlign: "center" }]}>{day}</Text>)}
        </View>
        {Array.from({ length: rows }, (_, row) => (
          <View key={row} style={{ flexDirection: "row" }}>
            {weekdays.map((name, col) => {
              const d = row * 7 + col - offset + 1;
              if (d < 1 || d > count) return <View key={name} style={{ flex: 1 }} />;
              const date = iso(y, m, d);
              const active = value === date;
              const disabled = !!((min && date < min) || (max && date > max));
              return (
                <Pressable key={name} accessibilityRole="button" accessibilityLabel={fmtDate(date) + " " + y}
                  accessibilityState={{ selected: active, disabled }} disabled={disabled}
                  onPress={() => { onChange(date); setMonth(null); }}
                  style={({ pressed }) => ({
                    flex: 1, minHeight: 44, alignItems: "center", justifyContent: "center", borderRadius: radius.control,
                    backgroundColor: active ? palette.strong : pressed ? palette.tintSoft : "transparent", opacity: disabled ? 0.3 : 1,
                  })}>
                  <Text style={[type.label, active && { color: palette.onStrong }]}>{d}</Text>
                </Pressable>
              );
            })}
          </View>
        ))}
      </View>
    );
  }

  return (
    <View style={{ gap: 6 }}>
      <FieldLabel label={label} help={help} />
      <Pressable accessibilityRole="button" accessibilityLabel={label + ", " + selected} accessibilityState={{ expanded: !!month }}
        onPress={toggle} style={{ flexDirection: "row", alignItems: "center", gap: 8, backgroundColor: palette.control, padding: 14, borderRadius: radius.control }}>
        <Text style={[type.body, { flex: 1 }]}>{selected}</Text>
        <Text style={type.label}>{month ? "Close" : "Change"}</Text>
      </Pressable>
      {month && <Reveal replay={month.getTime()}>{calendar(month)}</Reveal>}
    </View>
  );
}
