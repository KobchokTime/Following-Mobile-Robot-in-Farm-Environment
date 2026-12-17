// The grid view: which runs it shows, in which order, and where a world point lands in a tile.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { arrange, boundsOf, fitView, MAX_TILES, NO_FILTER, toScreen } from '../src/lib/grid.ts';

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
