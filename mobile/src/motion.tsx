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

// Keep interactive feedback local so typing never restarts an entrance animation.
export function FocusLine({ color }: { color: string }) {
  const reveal = useEntrance(190);
  return (
    <Animated.View pointerEvents="none" style={{
      position: "absolute", left: 10, right: 10, bottom: 0, height: 3, borderRadius: 2,
      backgroundColor: color, transform: [{ scaleX: reveal }],
    }} />
  );
}

export function usePressScale() {
  const { reduced } = useMotion();
  const [scale] = useState(() => new Animated.Value(1));
  const animate = (down: boolean) => {
    if (reduced) return;
    Animated.spring(scale, {
      toValue: down ? 0.97 : 1, speed: down ? 42 : 25, bounciness: down ? 0 : 6,
      isInteraction: false, useNativeDriver: Platform.OS !== "web",
    }).start();
  };
  return { scale: reduced ? 1 : scale, onPressIn: () => animate(true), onPressOut: () => animate(false) };
}

export function Reveal({ children, replay, gap = 0 }: { children: React.ReactNode; replay: string | number; gap?: number }) {
  const progress = useEntrance(240, replay);
  return (
    <Animated.View style={{
      gap,
      opacity: progress.interpolate({ inputRange: [0, 1], outputRange: [0.6, 1] }),
      transform: [{ translateY: progress.interpolate({ inputRange: [0, 1], outputRange: [10, 0] }) }],
    }}>
      {children}
    </Animated.View>
  );
}

// Measure the content so expanded fields also fit large text and wrapped hints.
export function Expand({ open, children }: { open: boolean; children: React.ReactNode }) {
  const { reduced } = useMotion();
  const [height, setHeight] = useState(0);
  const [progress] = useState(() => new Animated.Value(open ? 1 : 0));
  const [closing, setClosing] = useState(open);
  useEffect(() => {
    const animation = Animated.timing(progress, {
      toValue: open ? 1 : 0, duration: reduced ? 0 : open ? 260 : 180,
      easing: Easing.out(Easing.cubic), useNativeDriver: false, isInteraction: false,
    });
    animation.start(({ finished }) => { if (finished) setClosing(open); });
    return () => animation.stop();
  }, [open, progress, reduced]);

  if (reduced) return open ? <>{children}</> : null;
  if (!open && !closing) return null;
  return (
    <Animated.View style={{ overflow: "hidden", height: Animated.multiply(progress, height), opacity: progress }}
      pointerEvents={open ? "auto" : "none"} accessibilityElementsHidden={!open} importantForAccessibility={open ? "auto" : "no-hide-descendants"}>
      <View style={{ position: "absolute", top: 0, left: 0, right: 0 }}
        onLayout={e => setHeight(e.nativeEvent.layout.height)}>
        {children}
      </View>
    </Animated.View>
  );
}
