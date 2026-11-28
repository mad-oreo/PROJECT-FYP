// Fetch on mount and again whenever the server, the runner or refreshKey (bump()) changes.
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "./api";
import { useSession } from "./session";

export type Loaded<T> = {
  /** The last good result for the current server and runner, or null. Never another runner's or server's data. */
  data: T | null;
  /** The last failure for the current server and runner, or null. A success clears it. */
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
};

type Settled<T> = { key: string; data: T | null; error: ApiError | null };

/**
 * useLoad((slug) => getPlan(slug)) fetches for the selected runner. Skipped while no runner is selected
 * (pass needsRunner = false for calls that do not need one).
 *
 * Refetches for the same server and runner (bump(), reload(), a new refreshKey) keep the last good `data`
 * while loading, and keep it when the refetch fails (`error` is then set as well). A different server or
 * runner returns data = null and error = null on the very next render, before the new request answers.
 * Out-of-order replies are ignored.
 */
export function useLoad<T>(fetcher: (slug: string) => Promise<T>, needsRunner = true): Loaded<T> {
  const { serverUrl, slug, refreshKey } = useSession();
  const enabled = !needsRunner || !!slug;
  const key = needsRunner ? `${serverUrl}\n${slug ?? ""}` : serverUrl;
  const [settled, setSettled] = useState<Settled<T> | null>(null);
  const [loading, setLoading] = useState(false);
  const [again, setAgain] = useState(0);
  const latest = useRef(fetcher);
  useEffect(() => {
    latest.current = fetcher; // declared first, so it runs before the fetch effect
  });

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    latest.current(slug ?? "").then(
      (d) => {
        if (cancelled) return;
        setSettled({ key, data: d, error: null });
        setLoading(false);
      },
      (e: unknown) => {
        if (cancelled) return;
        const err = e instanceof ApiError ? e : new ApiError(0, String(e));
        setSettled((prev) => ({ key, data: prev && prev.key === key ? prev.data : null, error: err }));
        setLoading(false);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [key, enabled, refreshKey, again]);

  const reload = useCallback(() => setAgain((n) => n + 1), []);
  const current = enabled && settled !== null && settled.key === key ? settled : null;
  // A changed key has not started fetching until its effect runs, so count it as loading already.
  return { data: current ? current.data : null, error: current ? current.error : null, loading: enabled && (loading || current === null), reload };
}
