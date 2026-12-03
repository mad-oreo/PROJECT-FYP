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
};

export type PredictedTime = {
  distance: string; // "5K" | "10K" | "HM" | "M"
  name: string;
  time_s: number;
  pace_s_per_km: number;
};

/** GET and POST /runners/{slug}/prediction. `available: false` means no prediction yet (empty fields). */
export type Prediction = {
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
};

/** POST /runners/{slug}/week response. */
export type WeekSubmitResult = { submitted: RecordView[]; week: WeekView };

// --- request bodies -----------------------------------------------------------------------------

/** POST /runners/{slug}/prediction. Numeric bounds are Meta.input_limits. pb_distance null = no personal best. */
export type ProfileBody = {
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
