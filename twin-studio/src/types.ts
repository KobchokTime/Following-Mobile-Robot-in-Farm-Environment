export type Range = [number, number];

export interface StateRow {
  t: number;
  robot: { x: number; y: number; yaw_deg: number; v: number; w: number; rpm_left: number; rpm_right: number };
  cmd: { linear_x: number; angular_z: number; age_s: number | null };
  people: Record<string, { range_m: number; bearing_deg: number; is_target: boolean }>;
  blackout: boolean;
  synced?: string[];
}

export interface Score {
  scenario: string;
  seed: number;
  doc: string;
  contact: boolean;
  final_gap_m: number;
  median_gap_m: number;
  max_gap_m: number;
  max_abs_target_bearing_deg: number;
  final_target_bearing_deg: number;
  target_in_camera_fov_end: boolean;
  target_visible_share?: number;
  min_person_range_m: number;
  time_moving_s: number;
  max_speed_mps: number;
  distance_travelled_m: number;
  published?: number;
  published_other?: number;
  published_unmatched?: number;
}

export interface ScenePerson {
  name: string;
  is_target: boolean;
  clothing_cbcr: Range;
  waypoints: [number, number, number][];
  hidden: Range[];
}

export interface SceneSpec {
  people: ScenePerson[];
  clutter: [number, number, number][];
  shade: [number, number, number][];
  blackouts: Range[];
  camera: { hfov_deg: number; width: number; height: number; height_m: number; detect_range_m: Range };
  lidar: { rays: number; range_max_m: number };
  robot: { wheel_radius_m: number; track_width_m: number };
  person_radius_m: number;
  person_height_m: number;
  duration_s: number;
}

export type Params = Record<string, Record<string, number | boolean | string>>;

interface RunBase {
  source: 'recorded' | 'local';
  engine: string;
  scenario: string;
  seed: number;
  attempt: number | null;
  realism: boolean;
  bridge_mode: string;
  params: Params;
  passed: boolean;
  code: { id: string; label: string; commit: string };
}

export interface RunSummary extends RunBase {
  id: string;
  score: Score;
  /** When state.jsonl was written, ms. */
  updated: number;
}

export interface Manifest extends RunBase {
  log_offset_s: number;
  scene: SceneSpec;
  origin?: { commit?: string; path?: string; workflow_run?: number; folder?: string };
  alignment?: { matched_commands: number; residual_p95_s: number };
  sensors_proof?: { moving_steps_checked: number; max_speed_difference: number; same_stream: boolean };
}

export interface SensorFrame {
  t: number;
  scan: number[]; // [ray index, range in mm, ...]
  boxes: [number, number, number, number][];
}

export interface Sensors {
  origin: 'rebuilt' | 'published';
  note: string;
  rays: number;
  frames: SensorFrame[];
}

export interface RunFile {
  id: string;
  run: Manifest;
  score: Score;
  states: StateRow[];
  sensors: Sensors | null;
  logs: Record<string, string>;
}

export interface ParamSpec {
  name: string;
  default: number | boolean | string;
  type: 'float' | 'int' | 'bool' | 'str';
}

export interface Version {
  id: string;
  label: string;
  note: string;
  available: boolean;
  error?: string;
  scenarios?: { name: string; doc: string; duration_s: number }[];
  params?: Record<string, ParamSpec[]>;
}

export interface Job {
  id: number;
  code: string;
  scenario: string;
  seed: number;
  attempt: number;
  params: Params;
  name: string;
  status: 'queued' | 'running' | 'done' | 'failed' | 'cancelled';
  progress: number;
  passed: boolean | null;
  error: string | null;
  runId: string | null;
  /** Where the run will be once done, known from the start. */
  planned: string;
  /** Jobs started by one press of the button share it. */
  batch: number;
  /** ms */
  startedAt: number | null;
  endedAt: number | null;
}
