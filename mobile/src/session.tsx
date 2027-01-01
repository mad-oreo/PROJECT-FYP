// App-wide state: which server, which runner, the static lists (meta) and a refresh counter.
// The server URL and the runner slug persist in AsyncStorage.
import AsyncStorage from "@react-native-async-storage/async-storage";
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ActivityIndicator, Platform, View } from "react-native";

import { ApiError, getMeta, getRunner, normalizeUrl, setBaseUrl } from "./api";
import type { Meta, RunnerView } from "./types";

/** The Windows Mobile Hotspot gateway: the laptop's address as seen from a phone joined to its hotspot. */
export const DEFAULT_SERVER_URL = "http://192.168.137.1:8000";

/** When opened from a hosted web origin (not the local Expo dev server), talk to that same origin by default. */
function resolveDefaultServerUrl(): string {
  if (Platform.OS === "web" && typeof window !== "undefined" && /^https?:\/\//i.test(window.location.origin)) {
    const { hostname, port } = window.location;
    const isExpoDevServer = (hostname === "localhost" || hostname === "127.0.0.1") && (port === "8081" || port === "8082");
    if (!isExpoDevServer) return normalizeUrl(window.location.origin);
  }
  return DEFAULT_SERVER_URL;
}

const KEY_URL = "pacu.serverUrl";
const KEY_SLUG = "pacu.slug";
const KEY_LOG_MODE = "pacu.logMode";

/** Which mode the Log tab opens on: one day at a time, or the whole week. Phone preference. */
export type LogMode = "day" | "week";
const DEFAULT_LOG_MODE: LogMode = "day";

export type SessionValue = {
  serverUrl: string;
  setServerUrl: (url: string) => void;
  slug: string | null;
  setSlug: (slug: string | null) => void;
  /** Static lists and limits from GET /meta; null until loaded or while the server is unreachable. */
  meta: Meta | null;
  metaError: ApiError | null;
  /** Fetch meta again (after a failed load or a changed server). */
  reloadMeta: () => void;
  /** The selected runner (name and demo-clock date for the screen header); null when none is selected. */
  runner: RunnerView | null;
  /** Add this to an effect's dependencies: it changes after bump(), so every tab fetches again. */
  refreshKey: number;
  /** Call after a submit (prediction, plan, week, resume) so every tab refetches. */
  bump: () => void;
  /** The Log tab's opening mode (pacu.logMode in AsyncStorage). Read it with useLogMode(). */
  demoPresets: boolean;
  setDemoPresets: (enabled: boolean) => void;
  logMode: LogMode;
  setLogMode: (mode: LogMode) => void;
};

const SessionContext = createContext<SessionValue | null>(null);

async function readStored(key: string): Promise<string | null> {
  try {
    return await AsyncStorage.getItem(key);
  } catch {
    return null;
  }
}

async function writeStored(key: string, value: string | null): Promise<void> {
  try {
    if (value === null) await AsyncStorage.removeItem(key);
    else await AsyncStorage.setItem(key, value);
  } catch {
    // Persisting is a convenience: the app still works for this run.
  }
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [serverUrl, setServerUrlState] = useState(resolveDefaultServerUrl);
  const [slug, setSlugState] = useState<string | null>(null);
  const [meta, setMeta] = useState<Meta | null>(null);
  const [metaError, setMetaError] = useState<ApiError | null>(null);
  const [metaKey, setMetaKey] = useState(0);
  const [runner, setRunner] = useState<RunnerView | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [demoPresets, setDemoPresets] = useState(false);
  const [logMode, setLogModeState] = useState<LogMode>(DEFAULT_LOG_MODE);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const [url, stored, mode] = await Promise.all([readStored(KEY_URL), readStored(KEY_SLUG), readStored(KEY_LOG_MODE)]);
      if (cancelled) return;
      const start = normalizeUrl(url ?? "") || resolveDefaultServerUrl();
      setBaseUrl(start);
      setServerUrlState(start);
      setSlugState(stored || null);
      setLogModeState(mode === "week" ? "week" : DEFAULT_LOG_MODE);
      setReady(true);
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const setServerUrl = useCallback((url: string) => {
    const next = normalizeUrl(url) || resolveDefaultServerUrl();
    setBaseUrl(next); // before any re-render fetches
    setServerUrlState(next);
    void writeStored(KEY_URL, next);
  }, []);

  const setSlug = useCallback((next: string | null) => {
    setSlugState(next);
    setRunner(null);
    void writeStored(KEY_SLUG, next);
  }, []);

  const setLogMode = useCallback((mode: LogMode) => {
    setLogModeState(mode);
    void writeStored(KEY_LOG_MODE, mode);
  }, []);

  const bump = useCallback(() => setRefreshKey((k) => k + 1), []);
  const reloadMeta = useCallback(() => {
    setMetaError(null);
    setMetaKey((k) => k + 1);
  }, []);

  // meta: on start, after a server change, and on reloadMeta()
  useEffect(() => {
    if (!ready) return;
    let cancelled = false;
    getMeta().then(
      (m) => {
        if (!cancelled) {
          setMeta(m);
          setMetaError(null);
        }
      },
      (e: unknown) => {
        if (cancelled) return;
        setMeta(null);
        setMetaError(e instanceof ApiError ? e : new ApiError(0, String(e)));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [ready, serverUrl, metaKey]);

  // runner: the header shows its name and demo-clock date; refetched after every bump()
  useEffect(() => {
    if (!ready || !slug) return;
    let cancelled = false;
    getRunner(slug).then(
      (r) => {
        if (!cancelled) setRunner(r);
      },
      (e: unknown) => {
        if (cancelled) return;
        setRunner(null);
        if (e instanceof ApiError && e.status === 404) {
          setSlugState(null); // the saved runner no longer exists on this server
          void writeStored(KEY_SLUG, null);
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, [ready, slug, serverUrl, refreshKey]);

  const value = useMemo<SessionValue>(
    () => ({ serverUrl, setServerUrl, slug, setSlug, meta, metaError, reloadMeta, runner, refreshKey, bump, demoPresets, setDemoPresets, logMode, setLogMode }),
    [serverUrl, setServerUrl, slug, setSlug, meta, metaError, reloadMeta, runner, refreshKey, bump, demoPresets, logMode, setLogMode],
  );

  if (!ready) {
    return (
      <View style={{ flex: 1, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator />
      </View>
    );
  }
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionValue {
  const v = useContext(SessionContext);
  if (!v) throw new Error("useSession must be used inside <SessionProvider>");
  return v;
}

/** The Log tab's opening mode and its setter: `const [mode, setMode] = useLogMode()`. Shared by Settings and the Log tab. */
export function useLogMode(): [LogMode, (mode: LogMode) => void] {
  const { logMode, setLogMode } = useSession();
  return [logMode, setLogMode];
}
