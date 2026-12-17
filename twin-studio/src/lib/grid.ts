// The grid view: many runs side by side, each a small top-down map, all on one clock.
// It replays runs that have finished; nothing here runs the simulator.
import type { Job, Range, RunSummary, Score } from '../types';
// with its extension, so that the tests can load this file in Node as it is
import { CAMERA_HALF_DEG, paramText, walkPaths, type Pose } from './derive.ts';

const RAD = Math.PI / 180;

/** What GET /api/tracks/<run> sends: state.jsonl without commands, wheels or sensors, rounded to the millimetre. */
export interface TrackFile {
  id: string;
  scene: {
    clutter: [number, number, number][];
    shade: [number, number, number][];
    person_radius_m: number;
    hfov_deg: number;
    detect_range_m: Range;
    people: { name: string; is_target: boolean }[];
  };
  t: number[];
  robot: [number, number, number][]; // x m, y m, yaw deg
  people: Record<string, [number, number][]>; // range m, bearing deg
}

export interface Track {
  id: string;
  scene: TrackFile['scene'];
  times: number[];
  duration: number;
  robot: Pose[];
  people: Record<string, Pose[]>;
  target: string;
  /** The target inside the camera's angle at each state, as the timeline's camera lane counts it. */
  inView: boolean[];
}

export function buildTrack(file: TrackFile): Track {
  const target = file.scene.people.find((p) => p.is_target)!.name;
  const robot = file.robot.map(([x, y, yaw], i) => ({
    x, y, yaw: yaw * RAD,
    speed: i ? Math.hypot(x - file.robot[i - 1][0], y - file.robot[i - 1][1]) / (file.t[i] - file.t[i - 1] || 1) : 0,
  }));
  return {
    id: file.id,
    scene: file.scene,
    times: file.t,
    duration: file.t[file.t.length - 1],
    robot,
    people: walkPaths(file.t, robot, file.people, target),
    target,
    inView: file.people[target].map(([, bearing]) => Math.abs(bearing) <= CAMERA_HALF_DEG),
  };
}

export interface Bounds {
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

/** The area every robot and person of these runs covered, with room around it. */
export function boundsOf(tracks: Track[], pad = 1): Bounds | null {
  let b: Bounds | null = null;
  for (const t of tracks) {
    for (const path of [t.robot, ...Object.values(t.people)]) {
      for (const p of path) {
        if (!b) b = { x0: p.x, x1: p.x, y0: p.y, y1: p.y };
        b.x0 = Math.min(b.x0, p.x);
        b.x1 = Math.max(b.x1, p.x);
        b.y0 = Math.min(b.y0, p.y);
        b.y1 = Math.max(b.y1, p.y);
      }
    }
  }
  return b && { x0: b.x0 - pad, x1: b.x1 + pad, y0: b.y0 - pad, y1: b.y1 + pad };
}

/** Screen point of a world point: x to the right, y up, one scale for both axes. */
export interface View {
  scale: number; // px per m
  ox: number;
  oy: number;
}

export function fitView(b: Bounds, width: number, height: number): View {
  const scale = Math.min(width / (b.x1 - b.x0), height / (b.y1 - b.y0));
  return {
    scale,
    ox: (width - (b.x1 - b.x0) * scale) / 2 - b.x0 * scale,
    oy: (height + (b.y1 - b.y0) * scale) / 2 + b.y0 * scale,
  };
}

export const toScreen = (v: View, x: number, y: number): [number, number] => [v.ox + x * v.scale, v.oy - y * v.scale];

// ------------------------------------------------------------ runs still being made
/** The job making a run, while it is not done. Such a run shows its progress, not an older file of the same name. */
export function unfinished(jobs: Map<string, Job>, id: string): Job | null {
  const job = jobs.get(id);
  return job && job.status !== 'done' ? job : null;
}

/** Counts for a heading. A run with no files yet (`updated` 0) counts as running. */
export function tally(runs: RunSummary[], jobs: Map<string, Job>) {
  let passed = 0;
  let running = 0;
  let broken = 0;
  for (const r of runs) {
    const job = unfinished(jobs, r.id);
    if (job?.status === 'failed' || job?.status === 'cancelled') broken++;
    else if (job || !r.updated) running++;
    else if (r.passed) passed++;
  }
  return { total: runs.length, passed, running, broken };
}

/** The runs on disk, plus one stand-in for each run a job is still making, so it has its place from the start. */
export function withPlanned(runs: RunSummary[], jobs: Job[], labels: Map<string, string>): RunSummary[] {
  const have = new Set(runs.map((r) => r.id));
  const extra = new Map<string, RunSummary>();
  for (const j of jobs) {
    if (have.has(j.planned)) continue;
    if (j.status === 'cancelled') extra.delete(j.planned);
    else extra.set(j.planned, {
      id: j.planned, source: 'local', engine: 'local', scenario: j.scenario, seed: j.seed, attempt: j.attempt, realism: true,
      bridge_mode: '', params: j.params, passed: false, code: { id: j.code, label: labels.get(j.code) ?? j.code, commit: '' },
      score: {} as Score, updated: 0,
    });
  }
  return extra.size ? [...runs, ...extra.values()] : runs;
}

export const tallyText = (t: ReturnType<typeof tally>) =>
  `${t.total} รัน · ผ่าน ${t.passed}${t.running ? ` · กำลังรัน ${t.running}` : ''}${t.broken ? ` · รันไม่สำเร็จ ${t.broken}` : ''}`;

// ------------------------------------------------------------ which runs, in which order
export const MAX_TILES = 120; // a CI set is 110 runs
export const MAX_FIELD = 400; // the 3D field draws every run with a few shared meshes, so it can take more
export const TILE_SIZES = { s: 168, m: 232, l: 320 } as const;
export type TileSize = keyof typeof TILE_SIZES;

export interface GridFilter {
  scenario: string;
  code: string;
  source: '' | 'recorded' | 'local';
  result: '' | 'pass' | 'fail';
  /** Only these runs, e.g. the ones the Experiment tab just made. Not kept in the address. */
  ids: string[] | null;
}

export const NO_FILTER: GridFilter = { scenario: '', code: '', source: '', result: '', ids: null };

export interface Group {
  key: string;
  scenario: string;
  code: RunSummary['code'];
  params: string;
  runs: RunSummary[];
}

const byText = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);
const ciFirst = (r: RunSummary) => (r.source === 'recorded' ? 0 : 1);

/** The runs to show, grouped by scenario, code version and changed parameters, at most MAX_TILES. */
export function arrange(runs: RunSummary[], f: GridFilter, limit = MAX_TILES): { groups: Group[]; matched: number; shown: number } {
  const only = f.ids && new Set(f.ids);
  const list = runs
    .filter((r) => (!only || only.has(r.id)) && (!f.scenario || r.scenario === f.scenario) && (!f.code || r.code.id === f.code)
      && (!f.source || r.source === f.source) && (!f.result || (r.updated > 0 && r.passed === (f.result === 'pass'))))
    .map((r) => ({ r, params: paramText(r.params) }))
    .sort((a, b) => byText(a.r.scenario, b.r.scenario) || byText(a.r.code.id, b.r.code.id) || byText(a.params, b.params)
      || a.r.seed - b.r.seed || ciFirst(a.r) - ciFirst(b.r) || (a.r.attempt ?? 0) - (b.r.attempt ?? 0) || byText(a.r.id, b.r.id));
  const groups: Group[] = [];
  for (const { r, params } of list.slice(0, limit)) {
    const key = `${r.scenario}|${r.code.id}|${params}`;
    let g = groups[groups.length - 1];
    if (!g || g.key !== key) groups.push((g = { key, scenario: r.scenario, code: r.code, params, runs: [] }));
    g.runs.push(r);
  }
  return { groups, matched: list.length, shown: Math.min(list.length, limit) };
}

// ------------------------------------------------------------ the 3D field
/** Where an area of this size sits before any run of its scenario has loaded. */
const FIRST_AREA: Bounds = { x0: -2, x1: 12, y0: -4, y1: 4 };
export const FIELD_GAP = 2; // m between two runs

export interface Plot {
  id: string;
  /** World point of the run's own (0, 0). */
  x: number;
  y: number;
  /** The plot's rectangle, centre and size. */
  cx: number;
  cy: number;
  w: number;
  h: number;
}

export interface FieldLayout {
  plots: Plot[];
  /** Above the first plot of each group, for its heading; `w` is the width of the group's block. */
  heads: { key: string; x: number; y: number; w: number }[];
  width: number;
  height: number;
}

/**
 * Every run on one ground, as Isaac Lab clones an environment: plots of one size in rows, a group
 * (scenario, code version, changed parameters) at a time, groups side by side until the field is
 * about `aspect` times as wide as it is deep. x runs to the right, y runs up, the field starts at (0, 0).
 */
export function layoutField(groups: Group[], bounds: Map<string, Bounds>, aspect = 1.6, atLeast = { w: 0, h: 0 }): FieldLayout {
  const known = [...bounds.values()];
  const w = Math.max(atLeast.w, ...(known.length ? known : [FIRST_AREA]).map((b) => b.x1 - b.x0));
  const h = Math.max(atLeast.h, ...(known.length ? known : [FIRST_AREA]).map((b) => b.y1 - b.y0));
  const stepX = w + FIELD_GAP;
  const stepY = h + FIELD_GAP;
  const head = 3; // m of room above a group for its heading
  // as many plots in a row as the most usual group has runs (a CI group is 5 seeds), so one big group grows deeper, not wider
  const sizes = new Map<number, number>();
  for (const g of groups) sizes.set(g.runs.length, (sizes.get(g.runs.length) ?? 0) + 1);
  const usual = [...sizes].sort((a, b) => b[1] - a[1] || b[0] - a[0])[0]?.[0] ?? 1;
  const cols = Math.min(10, Math.max(1, usual));
  const blocks = groups.map((g) => ({ g, rows: Math.ceil(g.runs.length / cols) }));
  const blockW = cols * stepX;
  const depthOf = (rows: number) => rows * stepY + head;

  // as many groups side by side as brings the field closest to `aspect`
  let best = { across: 1, score: Infinity };
  for (let across = 1; across <= Math.max(1, blocks.length); across++) {
    let depth = 0;
    for (let i = 0; i < blocks.length; i += across) depth += depthOf(Math.max(...blocks.slice(i, i + across).map((b) => b.rows)));
    const score = Math.abs(Math.log((across * blockW) / depth / aspect));
    if (score < best.score) best = { across, score };
  }

  const plots: Plot[] = [];
  const heads: FieldLayout['heads'] = [];
  let top = 0;
  for (let i = 0; i < blocks.length; i += best.across) {
    const row = blocks.slice(i, i + best.across);
    row.forEach(({ g }, k) => {
      const left = k * blockW;
      heads.push({ key: g.key, x: left, y: top - head * 0.3, w: blockW - FIELD_GAP });
      g.runs.forEach((r, n) => {
        const cx = left + (n % cols) * stepX + w / 2;
        const cy = top - head - Math.floor(n / cols) * stepY - h / 2;
        const b = bounds.get(r.scenario) ?? FIRST_AREA;
        plots.push({ id: r.id, x: cx - (b.x0 + b.x1) / 2, y: cy - (b.y0 + b.y1) / 2, cx, cy, w, h });
      });
    });
    top -= depthOf(Math.max(...row.map((b) => b.rows)));
  }
  return { plots, heads, width: Math.max(0, best.across * blockW - FIELD_GAP), height: -top };
}
