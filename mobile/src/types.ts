// Hand-written mirror of the JSON the PACU server sends and receives (api/main.py, api/schemas.py,
// pacu/views.py). Field names are exactly the server's. The phone only displays these values: it
// computes nothing. Dates are ISO strings ("2027-01-04"); paces are "m:ss" or "m:ss/km" strings.

/** A coded note from the engine (warning, advisory, note, suggestion). */
export type Msg = { code: string; message: string };

// --- GET /meta ----------------------------------------------------------------------------------

export type CodeName = { code: string; name: string };

export type Meta = {
  genders: string[];
  courses: string[];
  injuries: string[];
  distances: CodeName[]; // 5K, 10K, HM, M
  pb_distances: string[];
  weekdays: string[]; // "Monday" ... "Sunday" (Mon = 0)
  presets: CodeName[]; // quick-fill presets of the week log
  recovery_questions: string[];
  recovery_scale: string;
  recovery_range: [number, number];
  default_recovery_answer: number;
  input_limits: Record<string, [number, number]>;
  training_range: Record<string, [number, number]>;
  notice: string;
  attribution: string;
};

// --- runners ------------------------------------------------------------------------------------

/** GET /health */
export type Health = { ok: boolean; name: string };

/** GET /runners (one item) */
export type RunnerSummary = { name: string; slug: string };

/** GET /runners/{slug} and POST /runners */
export type RunnerView = {
  name: string;
  slug: string;
  today: string | null; // demo clock; null until a plan exists
  has_prediction: boolean;
  has_plan: boolean;
  heat_on: boolean;
  home_city: string | null;
  usual_run_time: string | null; // "HH:MM"; null until heat is set up
};

// --- 1 prediction -------------------------------------------------------------------------------

export type RunnerProfile = {
  age: number;
  bmi: number;
  gender: string;
  weekly_km: number;
  runs_per_week: number;
  long_run_km: number;
  resting_hr: number;
  experience_months: number;
  course: string;
  injury_history: string;
  pb_minutes: number | null; // personal best at pb_distance; null = no personal best
  pb_distance: string; // "5K" | "10K" | "HM" | "M"
  weight_kg: number | null;
  height_cm: number | null;
};

export type PredictedTime = {
  distance: string; // "5K" | "10K" | "HM" | "M"
  name: string;
  time_s: number;
  pace_s_per_km: number;
};

/** GET and POST /runners/{slug}/prediction. `available: false` means no prediction yet (empty fields). */
export type Prediction = {
  target_distance?: string | null; // selected race from the saved plan
  available: boolean;
  profile: RunnerProfile | null;
  marathon_min: number | null;
  times: PredictedTime[];
  typical_error_min: number | null; // null when not measured (converted personal best)
  error_note: string;
  conversion_note: string | null;
  out_of_range: string[];
  pb_hms: { h: number; m: number; s: number } | null; // personal best split for the PB fields; null = no personal best
};

// --- 2 plan setup -------------------------------------------------------------------------------

/** GET /runners/{slug}/setup: pre-filled values of the plan form. */
export type SetupDefaults = {
  easy_pace_hint: string; // "m:ss"
  start_date: string;
  race_date: string;
  current_weekly_km: number;
  has_logs: boolean;
  replace_warning: string | null;
};

/** POST /runners/{slug}/plan. A refusal is a 200 with `built: false` and `suggestions`. */
export type PlanBuildResult = {
  built: boolean;
  status: string; // "OK" | "BELOW_ENTRY_MINIMUM"
  weeks: number;
  capacity: string | null;
  c_rule: string | null;
  warnings: Msg[];
  advisories: Msg[];
  suggestions: Msg[];
};

// --- 3 plan -------------------------------------------------------------------------------------

export type Segment = {
  kind: string; // warmup | rep | jog | steady | cooldown
  km: number;
  zone: string | null;
  pace_s_per_km: number;
  pace: string; // "m:ss/km"
  minutes: number;
};

export type PlanSession = {
  date: string;
  weekday: number; // Mon = 0
  day: string; // "Mon"
  slot: string; // LONG | HARD | EASY | RACE
  title: string;
  main_zone: string | null;
  segments: Segment[];
  reps: number | null;
  rep_length: string | null;
  km: number;
  minutes: number;
  target_rpe: number | null;
  load: number | null;
  hr_range: [number | null, number | null] | null;
  strides: number;
  run_walk_ok: boolean;
  rule_trace: string[];
  notes: Msg[];
  ref: string; // session reference used by the week log
  rule_labels: string[]; // plain names of rule_trace
  main_pace: string | null; // pace of the main segment, "m:ss/km"
};

export type PlanWeek = {
  label: string;
  start_date: string;
  end_date: string;
  daniels_phase: string;
  pacu_phase: string; // base | build | peak | taper
  week_type: string; // normal | recovery | taper | race
  level_km: number;
  km: number;
  easy_km: number;
  easy_share: number;
  load: number;
  chronic_load: number;
  acwr: number;
  governor: { fired: boolean; factor: number; iterations: number };
  rule_trace: string[];
  notes: Msg[];
  sessions: PlanSession[];
  c3_changes: string[]; // rule_trace entries that Component 3 added ("C3:...")
  c3_labels: string[]; // plain names of c3_changes ("K1: Ease next week ...")
  is_current: boolean;
};

export type KmPoint = { start_date: string; km: number };

export type PlanFacts = {
  race_name: string;
  race_date: string;
  weeks: number;
  capacity: string;
  c_rule: string;
  recovery_score: number;
  plan_version: number;
  plan_reason: string;
  status: string; // "ACTIVE" | "PAUSED"
};

export type PaceRow = { label: string; pace: string };

/** GET /runners/{slug}/plan */
export type PlanView = {
  facts: PlanFacts;
  warnings: Msg[];
  advisories: Msg[];
  km_series: { original: KmPoint[]; current: KmPoint[]; ran: KmPoint[] };
  weeks: PlanWeek[];
  paces: PaceRow[];
};

// --- 4 week -------------------------------------------------------------------------------------

/** One planned session in a week log: sent in the request and returned in `presets`. */
export type Entry = {
  ref: string;
  done: boolean;
  minutes: number | null;
  rpe: number | null;
  km: number | null;
};

export type WeekCard = {
  label: string;
  start_date: string;
  end_date: string;
  phase: string;
  type: string;
  planned_km: number;
  planned_min: number;
  runs: number;
};

export type WeekSession = {
  ref: string;
  date: string;
  day: string; // "Mon"
  title: string;
  zone: string | null;
  planned_min: number;
  planned_km: number;
  /** Target RPE range [low, high] for the session's zone, or null. */
  rpe_range: [number, number] | null;
  /** The log already saved for this session (by day or week); null = nothing saved. */
  saved: SavedLog | null;
};

export type SavedLog = {
  done: boolean;
  minutes: number | null;
  km: number | null;
  rpe: number | null;
  start_time: string | null; // "HH:MM"
  indoor: boolean;
  /** The heat level saved with the run, or null when there is none. */
  weather: LogWeather | null;
};

export type WeekStatus = "active" | "paused" | "finished";

/** GET /runners/{slug}/week, POST /runners/{slug}/resume and `week` of POST .../week. Every key is always present. */
export type WeekView = {
  status: WeekStatus;
  today: string;
  message: string | null;
  notes: Msg[];
  week: WeekCard | null;
  next_today: string | null;
  demo_clock_note: string | null;
  new_plan_note: string | null;
  rest_week_note: string | null;
  day_saved_note: string | null; // the week already has runs saved by day: what submitting here keeps
  sessions: WeekSession[];
  presets: Record<string, Entry[]>; // keyed by Meta.presets[].code
};

// --- 5 adjustments ------------------------------------------------------------------------------

/** One processed week (Component 3 AdjustmentRecord) plus plain names. */
export type RecordView = {
  week_label: string;
  plan_version: number;
  week_start: string;
  week_end: string;
  week_type: string;
  planned_level_km: number;
  planned_km: number;
  planned_load: number;
  planned_minutes: number;
  actual_load: number;
  actual_minutes: number;
  actual_km: number;
  compliance: number | null;
  error: number | null;
  actual_acwr: number | null;
  recovery_score: number | null;
  recovery_band: string;
  pain: boolean;
  days_since_last_run: number;
  hard_rpe_on_target: boolean;
  easy_too_hard_count: number;
  missed_sessions: number;
  streak_before: number;
  streak_after: number;
  rules_fired: string[];
  action: string; // NONE | SCALE | RECOVERY | CAP_LEVEL | STEP_FORWARD | REPLAN | PAUSE
  factor: number | null;
  next_week_label: string | null;
  next_level_km_before: number | null;
  next_level_km_after: number | null;
  next_load_before: number | null;
  next_load_after: number | null;
  next_load_counterfactual: number | null;
  next_pre_governor_acwr: number | null;
  next_planned_acwr: number | null;
  governor_fired: boolean | null;
  governor_factor: number | null;
  notes: Msg[];
  advisories: Msg[];
  user_message: string;
  action_name: string;
  rule_labels: string[];
  message: string; // user_message, or "Week recorded."
  compliance_text: string | null; // "77% of plan"; null when compliance is null
  next_level_change_text: string | null; // "was 40.0 km (-4.7 km)"; null when either next level is null
};

export type MinutesPoint = { week_start: string; planned: number; ran: number };

export type ReplacedVersion = { version: number; reason: string; superseded_on: string };

/** GET /runners/{slug}/adjustments (records are newest first). */
export type Adjustments = {
  records: RecordView[];
  minutes_series: MinutesPoint[];
  minutes_note: string;
  empty_note: string | null;
  replaced_versions: ReplacedVersion[];
  notes: Msg[];
  days: AdjustDay[]; // closed weeks only, same order as records
  days_note: string | null; // the Days view's empty text; null when days is not empty
};

/** Heat on a logged run (null when heat is off or the weather was unavailable). */
export type LogWeather = {
  level: number;
  label: string | null;
  colour: string | null;
  wbgt_mean: number | null;
  source: string | null;
  replayed_from: string | null;
};

/** One planned session (or an extra run: ref/zone/planned_* null) with what was logged. */
export type AdjustRow = {
  ref: string | null;
  date: string;
  dow: string;
  title: string;
  zone: string | null;
  planned_min: number | null;
  planned_km: number | null;
  rpe_range: [number, number] | null;
  status: "done" | "skipped" | "missing";
  minutes: number | null;
  km: number | null;
  rpe: number | null;
  pace_text: string | null;
  weather: LogWeather | null;
};

/** The days of one closed week. */
export type AdjustDay = {
  week_label: string;
  start_date: string;
  end_date: string;
  record: RecordView;
  rows: AdjustRow[];
  extras: AdjustRow[];
};

/** POST /runners/{slug}/week response. */
export type WeekSubmitResult = { submitted: RecordView[]; week: WeekView };

// --- 6 today ------------------------------------------------------------------------------------

/** Week card of the Today screen: WeekCard plus the minutes logged so far. */
export type TodayWeek = WeekCard & { logged_min: number };

/** One day of the week strip. */
export type DayCell = {
  date: string;
  dow: string; // "Mon"
  is_today: boolean;
  session: { ref: string; title: string; zone: string | null; planned_min: number } | null;
  logged: { done: boolean; minutes: number | null } | null;
};

export type SessionSegment = { kind: string; minutes: number; km: number; zone: string | null; pace: string };

/** A planned run in full (today's run). */
export type SessionDetail = {
  ref: string;
  date: string;
  dow: string;
  title: string;
  zone: string | null;
  minutes: number;
  km: number;
  target_rpe: number | null;
  rpe_range: [number, number] | null;
  main_pace: string | null;
  segments: SessionSegment[];
};

export type NextRun = {
  ref: string;
  date: string;
  dow: string;
  title: string;
  zone: string | null;
  planned_min: number;
  main_pace: string | null;
};

export type RaceInfo = {
  name: string;
  date: string;
  days_left: number;
  predicted_time: string;
  race_pace: string;
};

/** GET /runners/{slug}/today, POST .../day and POST .../next-day. */
export type TodayView = {
  status: WeekStatus;
  message: string | null;
  today: string;
  week: TodayWeek | null;
  days: DayCell[]; // 7, or [] when finished
  today_sessions: SessionDetail[];
  next_runs: NextRun[];
  paces: PaceRow[];
  race: RaceInfo;
  heat_on: boolean;
  home_city: string | null;
  next_day_warning: string | null; // set when "Next day" would start a training break (R2 re-plan)
  replan_note: string | null; // set while the current plan is a fresh R2 re-plan
  close_label: string | null; // "Close week N, set week N+1" (active weeks only)
};

/** POST /runners/{slug}/close-week: the check-in alone; the runs saved by day stay as they are. */
export type CheckInBody = { recovery_answers?: number[]; pain?: boolean; week_start?: string | null };

/** POST /runners/{slug}/day. ref null = an extra run (needs date and done true). */
export type DayBody = {
  ref: string | null;
  date: string | null;
  done: boolean;
  minutes: number | null;
  km: number | null;
  rpe: number | null;
  start_time: string | null; // "HH:MM"
  indoor?: boolean;
};

// --- 7 heat -------------------------------------------------------------------------------------

export type HeatLevel = {
  level: number;
  label: string;
  colour: string;
  lower: number | null;
  upper: number | null;
};

export type HourWbgt = { hour: string; wbgt: number; level: number }; // hour "HH:00"

/** Heat Engine advice for one run (HeatAdvice.to_dict()). */
export type HeatAdvice = {
  session_ref: string;
  date: string;
  planned_start: string | null;
  location_city: string;
  weather_source: string | null;
  wbgt_mean: number | null;
  wbgt_max: number | null;
  heat_level: number | null;
  heat_label: string | null;
  baseline_wbgt: number | null;
  pace_target_original: number | null;
  pace_target_adjusted: number | null;
  paces_adjusted: Record<string, number>;
  effort_mode: boolean;
  rpe_range: [number, number] | null;
  hr_range: [number | null, number | null] | null;
  best_start: string | null;
  best_wbgt_mean: number | null;
  best_level: number | null;
  swap_options: string[];
  rules_fired: string[];
  notes: Msg[];
  advisories: Msg[];
  replayed_from: string | null;
  user_message: string;
};

export type HeatSession = {
  ref: string;
  date: string;
  treadmill: boolean;
  advice: HeatAdvice | null;
  level_label: string | null;
  colour: string | null;
  pace_original: string | null;
  pace_adjusted: string | null;
  paces_adjusted: Record<string, string>;
  best_start: string | null; // "HH:MM"
  hours: HourWbgt[]; // [] when the weather is down
};

/** GET /runners/{slug}/heat. Heat off: on false, sessions [] (no weather fetch). Weather down: still 200; each
 *  session's advice falls back to effort guidance (W2) with level_label null and hours []. */
export type HeatView = {
  on: boolean;
  city: string | null;
  usual_run_time: string | null;
  baseline_wbgt: number | null;
  attribution: string;
  levels: HeatLevel[];
  sessions: HeatSession[];
};

/** PUT /runners/{slug}/heat. city null or blank turns heat off. */
export type HeatBody = { city: string | null; usual_run_time?: string };

// --- request bodies -----------------------------------------------------------------------------

/** POST /runners/{slug}/prediction. Numeric bounds are Meta.input_limits. pb_distance null = no personal best. */
export type ProfileBody = {
  age: number;
  bmi?: number;
  weight_kg?: number;
  height_cm?: number;
  gender: string;
  weekly_km: number;
  runs_per_week: number;
  long_run_km: number;
  resting_hr: number;
  experience_months: number;
  course: string;
  injury_history: string;
  pb_distance: string | null;
  pb_h?: number;
  pb_m?: number;
  pb_s?: number;
};

/** POST /runners/{slug}/plan. long_run_weekday: Mon = 0, null = the race weekday. max_hr: null or 0 = unknown. */
export type PlanBody = {
  target_distance: string;
  easy_pace: string; // "m:ss" per km
  start_date: string;
  race_date: string;
  current_weekly_km: number;
  long_run_weekday?: number | null;
  max_hr?: number | null;
  injured?: boolean;
  recovery_answers?: number[]; // one per Meta.recovery_questions
  replace_existing?: boolean;
};

/** A run that was not in the plan. */
export type ExtraRun = { date: string; minutes: number; rpe: number; km: number };

/** POST /runners/{slug}/week. entries: one per planned session, or [] for a rest week while paused. */
export type WeekBody = {
  entries?: Entry[];
  extra_run?: ExtraRun | null;
  recovery_answers?: number[];
  pain?: boolean;
};
