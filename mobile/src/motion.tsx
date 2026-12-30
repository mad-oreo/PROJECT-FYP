import AsyncStorage from "@react-native-async-storage/async-storage";
import { useIsFocused } from "expo-router";
import React, { createContext, useContext, useEffect, useState } from "react";
import { AccessibilityInfo, Animated, Easing, Platform, View } from "react-native";

import { useTheme } from "./theme";

const key = "pacu.reduceMotion";
const Motion = createContext({ reduced: true, system: false, setReduced: (_on: boolean) => {} });

export function MotionProvider({ children }: { children: React.ReactNode }) {
  const [preference, setPreference] = useState<boolean | null>(null);
  const [system, setSystem] = useState<boolean | null>(null);
  useEffect(() => {
    let active = true;
    AsyncStorage.getItem(key).catch(() => null).then((v) => {
      if (active) setPreference((current) => current ?? v === "1");
    });
    if (Platform.OS === "web" && typeof window !== "undefined" && window.matchMedia) {
      const media = window.matchMedia("(prefers-reduced-motion: reduce)");
      const update = () => setSystem(media.matches);
      update();
      media.addEventListener("change", update);
      return () => { active = false; media.removeEventListener("change", update); };
    }
    AccessibilityInfo.isReduceMotionEnabled().catch(() => false).then((v) => {
      if (active) setSystem((current) => current ?? v);
    });
    const sub = AccessibilityInfo.addEventListener("reduceMotionChanged", setSystem);
    return () => { active = false; sub.remove(); };
  }, []);
  const setReduced = (on: boolean) => {
    setPreference(on);
    void AsyncStorage.setItem(key, on ? "1" : "0").catch(() => {});
  };
  return (
    <Motion.Provider value={{ reduced: preference !== false || system !== false, system: system === true, setReduced }}>
      {children}
    </Motion.Provider>
  );
}

export const useMotion = () => useContext(Motion);

// Bounded animations finish at their readable state. No clocks run in hidden tabs.
export function useEntrance(duration = 420, replay: number | string = 0, linear = false) {
  const { reduced } = useMotion();
  const focused = useIsFocused();
  const [value] = useState(() => new Animated.Value(1));
  useEffect(() => {
    if (reduced || !focused) {
      value.setValue(1);
      return;
    }
    value.setValue(0);
    const animation = Animated.timing(value, {
      toValue: 1, duration, easing: linear ? Easing.linear : Easing.out(Easing.cubic),
      isInteraction: false, useNativeDriver: Platform.OS !== "web",
    });
    animation.start();
    return () => animation.stop();
  }, [value, reduced, focused, duration, replay, linear]);
  return value;
}

export function WeekProgress({ logged, planned }: { logged: number; planned: number }) {
  const { palette } = useTheme();
  const fill = useEntrance(650, logged);
  if (planned <= 0) return null;
  const ratio = Math.max(0, Math.min(1, logged / planned));
  return (
    <View style={{ height: 9, borderRadius: 5, backgroundColor: palette.track, overflow: "hidden" }}>
      <Animated.View style={{
        width: `${ratio * 100}%`, height: "100%", borderRadius: 5, backgroundColor: ratio === 1 ? palette.green : palette.strong,
        transformOrigin: "left center", transform: [{ scaleX: fill }],
      }} />
    </View>
  );
}

export function RunSaved() {
  const { palette, type } = useTheme();
  const [burst] = useState(() => new Animated.Value(1));
  const { reduced } = useMotion();
  useEffect(() => {
    if (reduced) return;
    burst.setValue(0);
    const animation = Animated.timing(burst, { toValue: 1, duration: 900, isInteraction: false, useNativeDriver: Platform.OS !== "web" });
    animation.start();
    return () => animation.stop();
  }, [burst, reduced]);
  return (
    <View accessibilityLiveRegion="polite" style={{ alignItems: "center", justifyContent: "center", padding: 16, backgroundColor: palette.greenSoft, borderRadius: 12 }}>
      <Animated.Text style={[type.label, { color: palette.greenText, transform: [{ scale: reduced ? 1 : burst.interpolate({ inputRange: [0, .25, 1], outputRange: [.8, 1.12, 1] }) }] }]}>
        ✓ Run logged
      </Animated.Text>
      {!reduced && Array.from({ length: 18 }, (_, i) => {
        const side = i % 2 ? 1 : -1;
        const fly = (start: number, end: number) => burst.interpolate({ inputRange: [0, 1], outputRange: [start, end] });
        return <Animated.View key={i} pointerEvents="none" style={{
          position: "absolute", height: 9, width: 5, backgroundColor: [palette.red, palette.periwinkle, palette.green][i % 3],
          opacity: burst.interpolate({ inputRange: [0, .5, 1], outputRange: [0, 1, 0] }),
          transform: [{ translateX: fly(54 * side, side * (76 + i * 3)) }, { translateY: fly(0, 30 * Math.sin(i * 7)) },
            { rotate: burst.interpolate({ inputRange: [0, 1], outputRange: ["0deg", `${i * 30}deg`] }) }],
        }} />;
      })}
    </View>
  );
}
