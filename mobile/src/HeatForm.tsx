// City and usual start time for heat advice, with Save. Used by the onboarding Heat step and Settings.
// The server finds the city and checks the time ("HH:MM" exactly); its message is shown as a notice (503, 400).
import { useState } from "react";

import { ApiError, putHeat } from "@/api";
import { useSession } from "@/session";
import type { RunnerView } from "@/types";
import { Field, Notice, PrimaryButton } from "@/ui";

/** The start time offered before the runner picks one (the brief's example). */
export const DEFAULT_START_TIME = "06:30";

type Props = {
  slug: string;
  initialCity?: string | null;
  /** The saved start time ("HH:MM"); blank or missing starts at DEFAULT_START_TIME. */
  initialTime?: string | null;
  /** Called after the server saved the city. */
  onSaved?: (runner: RunnerView) => void;
  saveTitle?: string;
  secondary?: boolean;
};

export function HeatForm({ slug, initialCity, initialTime, onSaved, saveTitle = "Save", secondary = false }: Props) {
  const { bump } = useSession();
  const [city, setCity] = useState(initialCity ?? "");
  const [time, setTime] = useState(initialTime || DEFAULT_START_TIME);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState<string | null>(null);

  const save = async () => {
    setError(null);
    setSaved(null);
    try {
      const r = await putHeat(slug, { city: city.trim(), usual_run_time: time.trim() });
      bump();
      setSaved(r.home_city ? `Saved. Home city: ${r.home_city}.` : "Saved.");
      onSaved?.(r);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    }
  };

  return (
    <>
      <Field label="Home city" value={city} onChangeText={setCity} autoCapitalize="words" placeholder="For example Kuala Lumpur" />
      <Field label="Usual start time" value={time} onChangeText={setTime} placeholder="HH:MM" hint="Use 24-hour time, for example 06:30." />
      {error ? <Notice kind="warning">{error}</Notice> : null}
      {saved ? <Notice kind="success">{saved}</Notice> : null}
      <PrimaryButton title={saveTitle} onPress={save} disabled={city.trim().length === 0} secondary={secondary} />
    </>
  );
}
