// Display formatting only. Nothing here decides anything: it turns numbers and ISO dates the server sent into text.

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DASH = "-";

const pad2 = (n: number) => String(n).padStart(2, "0");

/** 16522.6 -> "4:35:23" (h:mm:ss). */
export function fmtTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return DASH;
  const t = Math.round(seconds);
  return `${Math.floor(t / 3600)}:${pad2(Math.floor((t % 3600) / 60))}:${pad2(t % 60)}`;
}

/** 391.6 -> "6:32/km" (m:ss/km). */
export function fmtPace(secondsPerKm: number): string {
  if (!Number.isFinite(secondsPerKm)) return DASH;
  const t = Math.round(secondsPerKm);
  return `${Math.floor(t / 60)}:${pad2(t % 60)}/km`;
}

/** "2027-01-12" -> "Tue 12 Jan". A malformed string is returned unchanged. */
export function fmtDate(iso: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return iso;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]}`;
}

/** 9.333 -> "9.3 km". */
export function fmtKm(km: number): string {
  return Number.isFinite(km) ? `${km.toFixed(1)} km` : DASH;
}

/** 67.98 -> "68 min". */
export function fmtMin(minutes: number): string {
  return Number.isFinite(minutes) ? `${Math.round(minutes)} min` : DASH;
}
