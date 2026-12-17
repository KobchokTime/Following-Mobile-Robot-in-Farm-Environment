// Everything the screen shows that is not a raw field of state.jsonl is computed here.
import type { Params, RunFile, Score, SensorFrame, StateRow } from '../types';

export const CAMERA_HALF_DEG = 35; // score.py
export const VISIBLE_GAP_M = 2.0; // score.py
export const STOPPED_MPS = 0.02; // score.py
export const PASS = { finalGap: 1.5, visibleShare: 0.9 }; // collect_runs.py

const RAD = Math.PI / 180;

export interface Pose {
  x: number;
  y: number;
  yaw: number; // radians; for people, the direction they walk
  speed: number;
}

export interface LogLine {
  key: number;
  t: number | null; // simulated time; null for text without a stamp
  node: string;
  level: string;
  tag: string | null;
  text: string;
  routine: boolean; // repeats every few frames ([MOVE], [SYNC], ...)
}

export type Motion = 'moving' | 'coasting' | 'stopped';

export interface Span<T> {
  from: number;
  to: number;
  kind: T;
}

export interface Run extends RunFile {
  label: string;
  target: string;
  times: number[];
  duration: number;
  robot: Pose[];
  people: Record<string, Pose[]>;
  frames: (SensorFrame | undefined)[];
  log: LogLine[];
  events: LogLine[];
  view: Span<'in' | 'out'>[];
  motion: Span<Motion>[];
  /** Longest time the robot stood still while the target was walking, s. */
  leftBehind: number;
  series: { range: number[]; bearing: number[]; cmdV: number[]; cmdW: number[]; v: number[]; w: number[] };
  check: { name: string; file: number | boolean; recomputed: number | boolean; same: boolean }[];
}

const LINE = /^\[(\w+)\] \[(\d+)\.(\d+)\] \[([^\]]+)\]: (.*)$/;
const ROUTINE = new Set(['MOVE', 'SYNC', 'GATE', 'HOLD']);
const EVENT_NODES = new Set(['sync_fusion', 'follow_stop']);

function parseLogs(logs: Record<string, string>, offset: number): LogLine[] {
  const whole = Math.floor(offset);
  const part = offset - whole;
  const lines: LogLine[] = [];
  for (const [node, text] of Object.entries(logs)) {
    for (const raw of text.split('\n')) {
      if (!raw.trim()) continue;
      const m = LINE.exec(raw);
      if (!m) {
        lines.push({ key: 0, t: null, node, level: 'RAW', tag: null, text: raw, routine: true });
        continue;
      }
      const tag = /^\[([A-Z_]+)/.exec(m[5])?.[1] ?? null;
      const routine = tag ? ROUTINE.has(tag) : node === 'fusion_prob' || node === 'lidar_sectorizer';
      lines.push({ key: 0, t: Number(m[2]) - whole + Number(`0.${m[3]}`) - part, node, level: m[1], tag, text: m[5], routine });
    }
  }
  lines.sort((a, b) => (a.t ?? Infinity) - (b.t ?? Infinity));
  lines.forEach((l, i) => (l.key = i));
  return lines;
}

function spans<T extends string>(rows: StateRow[], kind: (r: StateRow, i: number) => T): Span<T>[] {
  const out: Span<T>[] = [];
  for (const [i, r] of rows.entries()) {
    const k = kind(r, i);
    const last = out[out.length - 1];
    if (last) last.to = r.t;
    if (!last || last.kind !== k) out.push({ from: r.t, to: r.t, kind: k });
  }
  return out;
}

/** Whether a command is zero: the wheels may still be slowing down under the bridge's ramp. */
function motionOf(r: StateRow): Motion {
  if (Math.abs(r.robot.v) <= STOPPED_MPS && Math.abs(r.robot.w) <= STOPPED_MPS) return 'stopped';
  return r.cmd.linear_x === 0 && r.cmd.angular_z === 0 ? 'coasting' : 'moving';
}

const median = (list: number[]) => {
  const s = [...list].sort((a, b) => a - b);
  const mid = s.length >> 1;
  return s.length % 2 ? s[mid] : (s[mid - 1] + s[mid]) / 2;
};

/** score.py's main measures, worked out again from state.jsonl, so the two files can be checked. */
export function recompute(rows: StateRow[], target: string, radius: number): Partial<Score> {
  const gap = rows.map((r) => r.people[target].range_m - radius);
  const bearing = rows.map((r) => r.people[target].bearing_deg);
  const later = rows.map((_, i) => i).filter((i) => rows[i].t >= 3);
  const nearest = Math.min(...rows.flatMap((r) => Object.values(r.people).map((p) => p.range_m)));
  return {
    final_gap_m: gap[gap.length - 1],
    median_gap_m: median(gap),
    max_gap_m: Math.max(...gap),
    max_abs_target_bearing_deg: Math.max(...bearing.map(Math.abs)),
    target_in_camera_fov_end: Math.abs(bearing[bearing.length - 1]) <= CAMERA_HALF_DEG,
    target_visible_share: later.filter((i) => Math.abs(bearing[i]) <= CAMERA_HALF_DEG && gap[i] <= VISIBLE_GAP_M).length / later.length,
    min_person_range_m: nearest,
    contact: nearest < 2 * radius,
    max_speed_mps: Math.max(...rows.map((r) => r.robot.v)),
  };
}

/**
 * Where each person stood, from the robot's pose and the range and bearing state.jsonl records
 * ([range m, bearing deg] per state). The grid view uses this too, so both draw people alike.
 */
export function walkPaths(times: number[], robot: Pose[], seen: Record<string, [number, number][]>, target: string): Record<string, Pose[]> {
  const people: Record<string, Pose[]> = {};
  for (const [name, rows] of Object.entries(seen)) {
    const path = rows.map(([range, bearing], i) => {
      const a = robot[i].yaw + bearing * RAD;
      return { x: robot[i].x + range * Math.cos(a), y: robot[i].y + range * Math.sin(a), yaw: 0, speed: 0 };
    });
    // face the way they walk; someone who never walks faces the robot's start
    let facing = Math.PI;
    for (let i = 0; i < path.length; i++) {
      const j = Math.min(i + 1, path.length - 1);
      const k = Math.max(0, j - 1);
      const dt = times[j] - times[k] || 1;
      const [dx, dy] = [path[j].x - path[k].x, path[j].y - path[k].y];
      path[i].speed = Math.hypot(dx, dy) / dt;
      if (path[i].speed > 0.02) facing = Math.atan2(dy, dx);
      else if (name === target && i === 0) facing = 0;
      path[i].yaw = facing;
    }
    people[name] = path;
  }
  return people;
}

export function buildRun(file: RunFile): Run {
  const { states, score, run } = file;
  const target = Object.entries(states[0].people).find(([, p]) => p.is_target)![0];
  const robot = states.map<Pose>(({ robot: r }) => ({ x: r.x, y: r.y, yaw: r.yaw_deg * RAD, speed: r.v }));
  const seen = Object.fromEntries(Object.keys(states[0].people).map((name) =>
    [name, states.map((s): [number, number] => [s.people[name].range_m, s.people[name].bearing_deg])]));
  const people = walkPaths(states.map((s) => s.t), robot, seen, target);
  const byTime = new Map(file.sensors?.frames.map((f) => [f.t, f]));
  const log = parseLogs(file.logs, run.log_offset_s);
  const again = recompute(states, target, run.scene.person_radius_m);
  return {
    ...file,
    label: runLabel(run),
    target,
    times: states.map((s) => s.t),
    duration: states[states.length - 1].t,
    robot,
    people,
    frames: states.map((s) => byTime.get(s.t)),
    log,
    events: log.filter((l) => l.t !== null && l.t >= 0 && l.tag && !l.routine && EVENT_NODES.has(l.node)),
    view: spans(states, (r) => (Math.abs(r.people[target].bearing_deg) <= CAMERA_HALF_DEG ? 'in' : 'out')),
    motion: spans(states, motionOf),
    leftBehind: Math.max(0, ...spans(states, (r, i) => (motionOf(r) === 'stopped' && people[target][i].speed > 0.05 ? 'still' : 'other'))
      .filter((s) => s.kind === 'still').map((s) => s.to - s.from)),
    series: {
      range: states.map((s) => s.people[target].range_m),
      bearing: states.map((s) => s.people[target].bearing_deg),
      cmdV: states.map((s) => s.cmd.linear_x),
      cmdW: states.map((s) => s.cmd.angular_z),
      v: states.map((s) => s.robot.v),
      w: states.map((s) => s.robot.w),
    },
    check: Object.entries(again).map(([name, value]) => {
      const stored = score[name as keyof Score] as number | boolean;
      const same = typeof value === 'number' ? Math.abs(value - (stored as number)) < 1e-9 : value === stored;
      return { name, file: stored, recomputed: value as number | boolean, same };
    }),
  };
}

export const paramText = (params: Params) =>
  Object.values(params).flatMap((kv) => Object.entries(kv).map(([k, v]) => `${k}=${v}`)).join(', ');

export function runLabel(r: { scenario: string; seed: number; attempt: number | null; source: string }): string {
  return `${r.scenario} s${r.seed} · ${r.source === 'recorded' ? 'CI' : 'local'} #${r.attempt ?? '?'}`;
}

/** Index of the last state at or before t. */
export function indexAt(times: number[], t: number): number {
  let lo = 0;
  let hi = times.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (times[mid] <= t + 1e-6) lo = mid;
    else hi = mid - 1;
  }
  return lo;
}

/** Pose between two recorded states, for smooth drawing only. Panels show the recorded row. */
export function poseAt(path: Pose[], times: number[], t: number): Pose {
  const i = indexAt(times, t);
  const a = path[i];
  const b = path[Math.min(i + 1, path.length - 1)];
  const gap = times[Math.min(i + 1, times.length - 1)] - times[i];
  const k = gap > 0 ? Math.min(1, Math.max(0, (t - times[i]) / gap)) : 0;
  const turn = ((b.yaw - a.yaw + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
  return { x: a.x + (b.x - a.x) * k, y: a.y + (b.y - a.y) * k, yaw: a.yaw + turn * k, speed: a.speed };
}

/** The YCbCr clothing colour of the simulator at mid brightness, as world.py's clothing_hist draws it. */
export function clothingColor([cb, cr]: [number, number]): string {
  const y = 120;
  const rgb = [y + 1.402 * (cr - 128), y - 0.344136 * (cb - 128) - 0.714136 * (cr - 128), y + 1.772 * (cb - 128)];
  return `rgb(${rgb.map((v) => Math.round(Math.min(255, Math.max(0, v)))).join(',')})`;
}

export const fmt = (v: number | null | undefined, digits = 2, unit = '') => {
  if (v === null || v === undefined || !Number.isFinite(v)) return '–';
  const text = v.toFixed(digits);
  return `${Number(text) === 0 ? text.replace('-', '') : text.replace('-', '−')}${unit}`; // no "−0.0"
};
