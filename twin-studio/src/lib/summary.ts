// The summary tab: how often each code version passes each scenario, and whether it reaches the project's bar.
// It only counts runs that have finished; every number here comes from the twin, never from the real robot.
import type { RunSummary } from '../types';
// with its extension, so that the tests can load this file in Node as it is
import { paramText } from './derive.ts';

/** The seeds of one CI set. */
export const SET_SEEDS = [0, 1, 2, 3, 4];
/** The project's bar leaves this scenario out (collect_runs.py). */
export const NOT_COUNTED = new Set(['fast_side_step_left']);
/** At least this many passes out of the counted runs of one set, and no contact at all. */
export const BAR_PASSES = 106;

export interface Column {
  key: string;
  source: RunSummary['source'];
  code: { id: string; label: string };
  /** The changed parameters as text, '' for the code version's own values. */
  params: string;
  /** Finished runs in this column, reruns of one scenario and seed included. */
  runs: number;
}

export interface Cell {
  passed: number;
  /** How many seeds have a finished run: each seed counts once, with its latest run. */
  total: number;
  contact: number;
  /** The latest run of each seed. */
  ids: string[];
  seeds: number[];
}

export interface SetCheck {
  /** Scenario and seed pairs of one CI set that this column has a run for. */
  have: number;
  /** Scenario and seed pairs one CI set has, the scenario the bar leaves out not included. */
  need: number;
  passed: number;
  contact: number;
  /** null while the set is not complete. */
  meets: boolean | null;
  ids: string[];
}

export interface Summary {
  columns: Column[];
  scenarios: string[];
  cell: (column: string, scenario: string) => Cell | undefined;
  set: (column: string) => SetCheck;
}

export const columnKey = (r: Pick<RunSummary, 'source' | 'code' | 'params'>) => `${r.source}|${r.code.id}|${paramText(r.params)}`;

/**
 * Groups finished runs by where they come from, code version and changed parameters (one column each).
 * A scenario and seed run more than once counts once, with its latest run, as one CI set has each pair once.
 * `expected` is the scenarios one CI set has; without it no column can be a complete set.
 * `order` is the code versions in the order the server lists them.
 */
export function summarize(runs: RunSummary[], expected: string[], order: string[] = []): Summary {
  const latest = new Map<string, RunSummary>(); // column|scenario|seed
  const columns = new Map<string, Column>();
  for (const r of runs) {
    if (!r.updated) continue; // planned, not finished
    const key = columnKey(r);
    const column = columns.get(key) ?? { key, source: r.source, code: { id: r.code.id, label: r.code.label }, params: paramText(r.params), runs: 0 };
    column.runs++;
    columns.set(key, column);
    const at = `${key}|${r.scenario}|${r.seed}`;
    const was = latest.get(at);
    if (!was || r.updated > was.updated) latest.set(at, r);
  }

  const cells = new Map<string, Cell>();
  for (const r of latest.values()) {
    const at = `${columnKey(r)}|${r.scenario}`;
    const cell = cells.get(at) ?? { passed: 0, total: 0, contact: 0, ids: [], seeds: [] };
    cell.total++;
    if (r.passed) cell.passed++;
    if (r.score?.contact) cell.contact++;
    cell.ids.push(r.id);
    cell.seeds.push(r.seed);
    cells.set(at, cell);
  }

  const counted = expected.filter((s) => !NOT_COUNTED.has(s));
  const need = counted.length * SET_SEEDS.length;
  const set = (column: string): SetCheck => {
    const check: SetCheck = { have: 0, need, passed: 0, contact: 0, meets: null, ids: [] };
    for (const scenario of counted) for (const seed of SET_SEEDS) {
      const r = latest.get(`${column}|${scenario}|${seed}`);
      if (!r) continue;
      check.have++;
      check.ids.push(r.id);
      if (r.passed) check.passed++;
      if (r.score?.contact) check.contact++;
    }
    // need is 110 for the 23 scenarios of today; the bar is 106 of those 110
    if (need && check.have === need) check.meets = check.contact === 0 && check.passed >= BAR_PASSES * need / 110;
    return check;
  };

  const rank = (id: string) => (order.includes(id) ? order.indexOf(id) : order.length);
  const sorted = [...columns.values()].sort((x, y) =>
    rank(x.code.id) - rank(y.code.id) || x.code.id.localeCompare(y.code.id)
    || (x.source === y.source ? 0 : x.source === 'recorded' ? -1 : 1)
    || x.params.localeCompare(y.params));
  const seen = new Set(runs.filter((r) => r.updated).map((r) => r.scenario));
  const scenarios = [...new Set([...expected, ...seen])].sort();
  return { columns: sorted, scenarios, cell: (column, scenario) => cells.get(`${column}|${scenario}`), set };
}
