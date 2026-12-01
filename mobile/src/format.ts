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

/** "2027-01-12" -> { dow: "TUE", day: "12" } for the day column of a session card. */
export function fmtDayParts(iso: string): { dow: string; day: string } {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return { dow: "", day: iso };
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return { dow: DAYS[d.getDay()].toUpperCase(), day: String(d.getDate()) };
}

/** "2027-01-12", "2027-01-18" -> "12 - 18 Jan" (or "29 Jan - 4 Feb"). */
export function fmtRange(startIso: string, endIso: string): string {
  const a = /^(\d{4})-(\d{2})-(\d{2})/.exec(startIso);
  const b = /^(\d{4})-(\d{2})-(\d{2})/.exec(endIso);
  if (!a || !b) return `${startIso} - ${endIso}`;
  const ma = MONTHS[Number(a[2]) - 1];
  const mb = MONTHS[Number(b[2]) - 1];
  return ma === mb ? `${Number(a[3])} - ${Number(b[3])} ${mb}` : `${Number(a[3])} ${ma} - ${Number(b[3])} ${mb}`;
}

/** "build" -> "Build". */
export function capitalize(s: string): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}

/** 9.333 -> "9.3 km". */
export function fmtKm(km: number): string {
  return Number.isFinite(km) ? `${km.toFixed(1)} km` : DASH;
}

/** 67.98 -> "68 min". */
export function fmtMin(minutes: number): string {
  return Number.isFinite(minutes) ? `${Math.round(minutes)} min` : DASH;
}
