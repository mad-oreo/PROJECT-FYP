// One async function per server route. The phone only fetches and sends: no rule lives here.
// The base URL is set by the session (see session.tsx) through setBaseUrl().
import type {
  Adjustments,
  CheckInBody,
  DayBody,
  HeatBody,
  HeatView,
  Health,
  Meta,
  PlanBody,
  PlanBuildResult,
  PlanView,
  Prediction,
  ProfileBody,
  RunnerSummary,
  RunnerView,
  SetupDefaults,
  TodayView,
  WeekBody,
  WeekSubmitResult,
  WeekView,
} from "./types";

/** A failed request. status 0 = the server could not be reached; otherwise the HTTP status. message = the server's `detail`. */
export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    Object.setPrototypeOf(this, ApiError.prototype);
  }
}

// Network plumbing, not a rule: how long to wait for the server (the first prediction loads the model).
const REQUEST_TIMEOUT_MS = 30000;

let baseUrl = "";

/** "192.168.137.1:8000/" -> "http://192.168.137.1:8000". Empty stays empty. */
export function normalizeUrl(raw: string): string {
  const t = raw.trim().replace(/\/+$/, "");
  if (!t) return "";
  return /^https?:\/\//i.test(t) ? t : `http://${t}`;
}

export function setBaseUrl(url: string): void {
  baseUrl = normalizeUrl(url);
}

export function getBaseUrl(): string {
  return baseUrl;
}

async function request<T>(method: "GET" | "POST" | "PUT", path: string, body?: unknown, base: string = baseUrl): Promise<T> {
  if (!base) throw new ApiError(0, "No server address is set. Open Settings, then Developer settings and enter the PACU server address.");
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    let res: Response;
    let text: string;
    try {
      res = await fetch(base + path, {
        method,
        headers: body === undefined ? { Accept: "application/json" } : { Accept: "application/json", "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
      text = await res.text();
    } catch {
      throw new ApiError(0, controller.signal.aborted ? `The PACU server at ${base} did not answer in time.` : `Can't reach the PACU server at ${base}`);
    }
    let json: unknown;
    try {
      json = text ? JSON.parse(text) : null;
    } catch {
      json = undefined;
    }
    if (!res.ok) {
      const detail = json && typeof json === "object" && "detail" in json ? (json as { detail: unknown }).detail : undefined;
      throw new ApiError(res.status, typeof detail === "string" && detail ? detail : `Server error (HTTP ${res.status}).`);
    }
    if (json === undefined) throw new ApiError(res.status, "The server sent a reply the app cannot read.");
    return json as T;
  } finally {
    clearTimeout(timer);
  }
}

const runner = (slug: string) => `/runners/${encodeURIComponent(slug)}`;

/** GET /health. `url` tests an address that is not saved yet (Settings); default is the session's. */
export const health = (url?: string): Promise<Health> => request<Health>("GET", "/health", undefined, url === undefined ? baseUrl : normalizeUrl(url));

export const getMeta = (): Promise<Meta> => request<Meta>("GET", "/meta");

export const listRunners = (): Promise<RunnerSummary[]> => request<RunnerSummary[]>("GET", "/runners");

export const createRunner = (name: string): Promise<RunnerView> => request<RunnerView>("POST", "/runners", { name });

export const getRunner = (slug: string): Promise<RunnerView> => request<RunnerView>("GET", runner(slug));

export const getPrediction = (slug: string): Promise<Prediction> => request<Prediction>("GET", `${runner(slug)}/prediction`);

export const postPrediction = (slug: string, body: ProfileBody): Promise<Prediction> =>
  request<Prediction>("POST", `${runner(slug)}/prediction`, body);

export const getSetup = (slug: string): Promise<SetupDefaults> => request<SetupDefaults>("GET", `${runner(slug)}/setup`);

export const postPlan = (slug: string, body: PlanBody): Promise<PlanBuildResult> =>
  request<PlanBuildResult>("POST", `${runner(slug)}/plan`, body);

export const getPlan = (slug: string): Promise<PlanView> => request<PlanView>("GET", `${runner(slug)}/plan`);

export const getWeek = (slug: string): Promise<WeekView> => request<WeekView>("GET", `${runner(slug)}/week`);

export const postWeek = (slug: string, body: WeekBody): Promise<WeekSubmitResult> =>
  request<WeekSubmitResult>("POST", `${runner(slug)}/week`, body);

/** Close the week logged day by day: check-in only (same reply as postWeek). */
export const closeWeek = (slug: string, body: CheckInBody): Promise<WeekSubmitResult> =>
  request<WeekSubmitResult>("POST", `${runner(slug)}/close-week`, body);

export const resume = (slug: string): Promise<WeekView> => request<WeekView>("POST", `${runner(slug)}/resume`);

export const getAdjustments = (slug: string): Promise<Adjustments> => request<Adjustments>("GET", `${runner(slug)}/adjustments`);

export const getToday = (slug: string): Promise<TodayView> => request<TodayView>("GET", `${runner(slug)}/today`);

export const postDay = (slug: string, body: DayBody): Promise<TodayView> => request<TodayView>("POST", `${runner(slug)}/day`, body);

export const nextDay = (slug: string): Promise<TodayView> => request<TodayView>("POST", `${runner(slug)}/next-day`);

/** `indoor`: refs of runs the runner will do on a treadmill (no weather advice for them). */
export const getHeat = (slug: string, indoor: string[] = []): Promise<HeatView> =>
  request<HeatView>("GET", `${runner(slug)}/heat${indoor.length ? `?indoor=${indoor.map(encodeURIComponent).join(",")}` : ""}`);

export const putHeat = (slug: string, body: HeatBody): Promise<RunnerView> => request<RunnerView>("PUT", `${runner(slug)}/heat`, body);
