// The grid view: many runs side by side, each a small top-down map, all on one clock.
// It replays runs that have finished; nothing here runs the simulator.
import type { Range, RunSummary } from '../types';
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

// ------------------------------------------------------------ which runs, in which order
export const MAX_TILES = 120; // a CI set is 110 runs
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
export function arrange(runs: RunSummary[], f: GridFilter): { groups: Group[]; matched: number; shown: number } {
  const only = f.ids && new Set(f.ids);
  const list = runs
    .filter((r) => (!only || only.has(r.id)) && (!f.scenario || r.scenario === f.scenario) && (!f.code || r.code.id === f.code)
      && (!f.source || r.source === f.source) && (!f.result || r.passed === (f.result === 'pass')))
    .map((r) => ({ r, params: paramText(r.params) }))
    .sort((a, b) => byText(a.r.scenario, b.r.scenario) || byText(a.r.code.id, b.r.code.id) || byText(a.params, b.params)
      || a.r.seed - b.r.seed || ciFirst(a.r) - ciFirst(b.r) || (a.r.attempt ?? 0) - (b.r.attempt ?? 0) || byText(a.r.id, b.r.id));
  const groups: Group[] = [];
  for (const { r, params } of list.slice(0, MAX_TILES)) {
    const key = `${r.scenario}|${r.code.id}|${params}`;
    let g = groups[groups.length - 1];
    if (!g || g.key !== key) groups.push((g = { key, scenario: r.scenario, code: r.code, params, runs: [] }));
    g.runs.push(r);
  }
  return { groups, matched: list.length, shown: Math.min(list.length, MAX_TILES) };
}
