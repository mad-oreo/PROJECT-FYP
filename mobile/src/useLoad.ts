// Fetch on mount and again whenever the server, the runner or refreshKey (bump()) changes.
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "./api";
import { useSession } from "./session";

export type Loaded<T> = {
  data: T | null; // the last good result; kept while a refetch runs
  error: ApiError | null;
  loading: boolean;
  reload: () => void;
};

/**
 * useLoad((slug) => getPlan(slug)) fetches for the selected runner. Skipped while no runner is selected
 * (pass needsRunner = false for calls that do not need one). Out-of-order replies are ignored.
 */
export function useLoad<T>(fetcher: (slug: string) => Promise<T>, needsRunner = true): Loaded<T> {
  const { serverUrl, slug, refreshKey } = useSession();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(false);
  const [again, setAgain] = useState(0);
  const latest = useRef(fetcher);
  useEffect(() => {
    latest.current = fetcher; // declared first, so it runs before the fetch effect
  });

  useEffect(() => {
    if (needsRunner && !slug) {
      setData(null);
      setError(null);
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    latest.current(slug ?? "").then(
      (d) => {
        if (cancelled) return;
        setData(d);
        setError(null);
        setLoading(false);
      },
      (e: unknown) => {
        if (cancelled) return;
        setError(e instanceof ApiError ? e : new ApiError(0, String(e)));
        setLoading(false);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [serverUrl, slug, refreshKey, again, needsRunner]);

  const reload = useCallback(() => setAgain((n) => n + 1), []);
  return { data, error, loading, reload };
}
