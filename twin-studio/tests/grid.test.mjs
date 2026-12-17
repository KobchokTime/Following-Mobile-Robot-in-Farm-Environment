// The grid view: which runs it shows, in which order, and where a world point lands in a tile.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { arrange, boundsOf, FIELD_GAP, fitView, layoutField, MAX_FIELD, MAX_TILES, NO_FILTER, tally, toScreen, withPlanned } from '../src/lib/grid.ts';

const run = (scenario, code, seed, attempt, extra = {}) => ({
  id: `local/${scenario}_s${seed}_a${attempt}_${code}${extra.tag ?? ''}`, source: 'local', scenario, seed, attempt, passed: true,
  params: {}, code: { id: code, label: code, commit: '' }, score: {}, updated: 1, ...extra,
});

test('groups runs by scenario, code version and changed parameters, in a fixed order', () => {
  const runs = [
    run('shade_crossing', 'r13', 0, 1),
    run('blind_corner', 'r13', 1, 2),
    run('blind_corner', 'r13', 1, 1, { params: { follow_stop: { avoid_arc: true } }, tag: '_p1' }),
    run('blind_corner', 'r12', 0, 1),
    run('blind_corner', 'r13', 0, 1),
    run('blind_corner', 'r13', 1, 1, { source: 'recorded', passed: false }),
  ];
  const { groups, matched, shown } = arrange(runs, NO_FILTER);
  assert.equal(matched, 6);
  assert.equal(shown, 6);
  assert.deepEqual(groups.map((g) => [g.scenario, g.code.id, g.params, g.runs.length]), [
    ['blind_corner', 'r12', '', 1],
    ['blind_corner', 'r13', '', 3],
    ['blind_corner', 'r13', 'avoid_arc=true', 1],
    ['shade_crossing', 'r13', '', 1],
  ]);
  // seed, then CI before local, then attempt
  assert.deepEqual(groups[1].runs.map((r) => `${r.seed}${r.source[0]}${r.attempt}`), ['0l1', '1r1', '1l2']);
});

test('filters, and never shows more than MAX_TILES', () => {
  const runs = Array.from({ length: 130 }, (_, i) => run('blind_corner', 'r13', i, 1, { passed: i % 2 === 0 }));
  const all = arrange(runs, NO_FILTER);
  assert.equal(all.matched, 130);
  assert.equal(all.shown, MAX_TILES);
  assert.equal(all.groups.flatMap((g) => g.runs).length, MAX_TILES);
  assert.equal(arrange(runs, { ...NO_FILTER, result: 'fail' }).matched, 65);
  assert.equal(arrange(runs, { ...NO_FILTER, source: 'recorded' }).matched, 0);
  assert.equal(arrange(runs, { ...NO_FILTER, scenario: 'shade_crossing' }).matched, 0);
  assert.deepEqual(arrange(runs, { ...NO_FILTER, ids: [runs[3].id, runs[7].id] }).groups[0].runs.map((r) => r.seed), [3, 7]);
});

test('a tile keeps one scale on both axes and shows the whole area, x to the right and y up', () => {
  const path = [{ x: -1, y: -2 }, { x: 9, y: 3 }];
  const b = boundsOf([{ robot: path, people: { target: [{ x: 4, y: 0 }] } }], 1);
  assert.deepEqual(b, { x0: -2, x1: 10, y0: -3, y1: 4 });
  const v = fitView(b, 240, 180);
  assert.equal(v.scale, Math.min(240 / 12, 180 / 7));
  const [left, top] = toScreen(v, b.x0, b.y1);
  const [right, bottom] = toScreen(v, b.x1, b.y0);
  assert.ok(left >= -1e-9 && right <= 240 + 1e-9 && top >= -1e-9 && bottom <= 180 + 1e-9);
  assert.ok(Math.abs(left + right - 240) < 1e-9, 'centred across');
  assert.ok(Math.abs(top + bottom - 180) < 1e-9, 'centred down');
  assert.ok(toScreen(v, 0, 1)[1] < toScreen(v, 0, 0)[1], 'y grows upward on screen');
  assert.equal(boundsOf([]), null);
});

const job = (scenario, seed, status, extra = {}) => ({
  id: seed, code: 'r13', scenario, seed, attempt: 1, params: {}, name: `${scenario}_s${seed}_a1_r13`, status, progress: 0.5,
  passed: null, error: null, runId: null, planned: `local/${scenario}_s${seed}_a1_r13`, batch: 1, startedAt: null, endedAt: null, ...extra,
});

test('a run still being made has its place from the start, and is neither a pass nor a fail', () => {
  const runs = [run('blind_corner', 'r13', 0, 1)];
  const jobs = [job('blind_corner', 0, 'running'), job('blind_corner', 1, 'queued'), job('blind_corner', 2, 'cancelled'), job('side_step', 0, 'failed')];
  const all = withPlanned(runs, jobs, new Map([['r13', 'Round 13']]));
  assert.deepEqual(all.map((r) => r.id), ['local/blind_corner_s0_a1_r13', 'local/blind_corner_s1_a1_r13', 'local/side_step_s0_a1_r13']);
  assert.equal(all[1].code.label, 'Round 13');
  assert.equal(all[1].updated, 0);
  // one group per scenario even before any run of it is done
  assert.deepEqual(arrange(all, NO_FILTER).groups.map((g) => [g.scenario, g.runs.length]), [['blind_corner', 2], ['side_step', 1]]);
  assert.equal(arrange(all, { ...NO_FILTER, result: 'fail' }).matched, 0);
  assert.equal(arrange(all, { ...NO_FILTER, result: 'pass' }).matched, 1);
  const byRun = new Map(jobs.map((j) => [j.planned, j]));
  // the first run is on disk from an earlier time, but a job is making it again
  assert.deepEqual(tally(all, byRun), { total: 3, passed: 0, running: 2, broken: 1 });
  // a run made again after it was cancelled comes back
  assert.equal(withPlanned([], [job('a', 0, 'cancelled'), job('a', 0, 'queued')], new Map()).length, 1);
});

test('lays every run out on one field: same plot size, no overlap, a group at a time', () => {
  const runs = ['blind_corner', 'side_step', 'zigzag'].flatMap((s) => [0, 1, 2, 3, 4].map((seed) => run(s, 'r13', seed, 1)));
  const { groups } = arrange(runs, NO_FILTER, MAX_FIELD);
  const bounds = new Map([['blind_corner', { x0: -1, x1: 11, y0: -3, y1: 3 }], ['side_step', { x0: -1, x1: 7, y0: -2, y1: 4 }]]);
  const field = layoutField(groups, bounds);
  assert.equal(field.plots.length, 15);
  assert.equal(field.heads.length, 3);
  // the widest and the deepest area set the size of every plot, also for a scenario with no run loaded yet
  for (const p of field.plots) assert.deepEqual([p.w, p.h], [12, 6]);
  for (const [i, p] of field.plots.entries()) {
    for (const q of field.plots.slice(i + 1)) {
      const apart = Math.abs(p.cx - q.cx) >= p.w + FIELD_GAP - 1e-9 || Math.abs(p.cy - q.cy) >= p.h + FIELD_GAP - 1e-9;
      assert.ok(apart, `${p.id} overlaps ${q.id}`);
    }
    assert.ok(p.cx - p.w / 2 >= -1e-9 && p.cx + p.w / 2 <= field.width + 1e-9, p.id);
    assert.ok(p.cy + p.h / 2 <= 1e-9 && p.cy - p.h / 2 >= -field.height - 1e-9, p.id);
  }
  // a run's own (0, 0) is placed so that its scenario's area is centred on the plot
  const first = field.plots[0];
  assert.equal(first.x + 5, first.cx);
  assert.equal(first.y + 0, first.cy);
  // runs of one group share a row; the field is wider than deep
  assert.equal(new Set(field.plots.slice(0, 5).map((p) => p.cy)).size, 1);
  assert.ok(field.width > field.height);
  // one big group grows deeper, not wider: rows follow the most usual group
  const big = arrange([...runs, ...[5, 6, 7, 8, 9, 10, 11].map((seed) => run('zigzag', 'r13', seed, 1))], NO_FILTER, MAX_FIELD);
  const wide = layoutField(big.groups, bounds);
  assert.equal(new Set(wide.plots.filter((p) => p.id.includes('zigzag')).map((p) => p.cx)).size, 5);
  // plots never shrink while a batch fills in
  assert.equal(layoutField(groups, new Map(), 1.6, { w: 20, h: 9 }).plots[0].w, 20);
});
