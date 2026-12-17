// The summary tab: pass counts per code version and scenario, and the project's bar on one CI set.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { columnKey, NOT_COUNTED, SET_SEEDS, summarize } from '../src/lib/summary.ts';

let clock = 0;
const run = (scenario, code, seed, extra = {}) => ({
  id: `local/${scenario}_s${seed}_${code}_${++clock}`, source: 'local', scenario, seed, attempt: 1, passed: true,
  params: {}, code: { id: code, label: code, commit: '' }, score: { contact: false }, updated: clock, ...extra,
});
const SCENARIOS = ['blind_corner', 'come_back', 'fast_side_step_left'];

test('counts the latest run of each seed once, and leaves out runs that have not finished', () => {
  const runs = [
    run('blind_corner', 'r13', 0, { passed: false }),
    run('blind_corner', 'r13', 0), // a rerun of the same seed, later: this one counts
    run('blind_corner', 'r13', 1, { passed: false }),
    run('blind_corner', 'r13', 2, { updated: 0 }), // planned
  ];
  const s = summarize(runs, SCENARIOS);
  assert.equal(s.columns.length, 1);
  assert.equal(s.columns[0].runs, 3);
  const cell = s.cell(s.columns[0].key, 'blind_corner');
  assert.deepEqual({ passed: cell.passed, total: cell.total }, { passed: 1, total: 2 });
  assert.deepEqual(cell.ids, [runs[1].id, runs[2].id]);
  assert.deepEqual(cell.seeds, [0, 1]);
  assert.equal(s.cell(s.columns[0].key, 'come_back'), undefined);
});

test('keeps code versions, changed parameters and where runs come from apart', () => {
  const runs = [
    run('come_back', 'r13', 0),
    run('come_back', 'r13', 0, { params: { follow_stop: { avoid_arc: true } } }),
    run('come_back', 'r13', 0, { source: 'recorded', id: 'recorded/come_back_s0_ci1' }),
    run('come_back', 'r12', 0),
  ];
  const s = summarize(runs, SCENARIOS, ['r13', 'r12']);
  assert.deepEqual(s.columns.map((c) => [c.code.id, c.source, c.params]), [
    ['r13', 'recorded', ''], ['r13', 'local', ''], ['r13', 'local', 'avoid_arc=true'], ['r12', 'local', ''],
  ]);
  assert.equal(new Set(s.columns.map((c) => c.key)).size, 4);
  assert.equal(columnKey(runs[1]), 'local|r13|avoid_arc=true');
});

test('a set is complete only with every counted scenario and seed, and the bar is 106 of 110 with no contact', () => {
  const expected = Array.from({ length: 22 }, (_, i) => `scenario_${String(i).padStart(2, '0')}`).concat('fast_side_step_left');
  assert.ok(NOT_COUNTED.has('fast_side_step_left'));
  const full = (code, fails, contact = 0) => expected.flatMap((scenario, i) => SET_SEEDS.map((seed) => {
    const n = i * SET_SEEDS.length + seed;
    return run(scenario, code, seed, { passed: n >= fails, score: { contact: n < contact } });
  }));

  // fast_side_step_left fails everywhere here and is not counted
  const leftOut = (code) => SET_SEEDS.map((seed) => run('fast_side_step_left', code, seed, { passed: false }));
  const s = summarize([...full('ok', 4), ...full('short', 5), ...full('touch', 1, 1), ...leftOut('ok')], expected, ['ok', 'short', 'touch']);
  const check = (code) => s.set(s.columns.find((c) => c.code.id === code).key);
  assert.deepEqual(({ ...check('ok'), ids: undefined }), { have: 110, need: 110, passed: 106, contact: 0, meets: true, ids: undefined });
  assert.equal(check('short').passed, 105);
  assert.equal(check('short').meets, false);
  assert.equal(check('touch').passed, 109);
  assert.equal(check('touch').contact, 1);
  assert.equal(check('touch').meets, false);

  const part = summarize(full('ok', 0).slice(0, 40), expected);
  const p = part.set(part.columns[0].key);
  assert.deepEqual([p.have, p.need, p.passed, p.meets], [40, 110, 40, null]);
});

test('seeds outside the CI set show in their scenario but never count toward the set', () => {
  const s = summarize([200, 201].map((seed) => run('blind_corner', 'arc', seed)), SCENARIOS);
  assert.equal(s.cell(s.columns[0].key, 'blind_corner').total, 2);
  assert.deepEqual([s.set(s.columns[0].key).have, s.set(s.columns[0].key).need], [0, 10]);
});

test('without the list of scenarios no column is a complete set', () => {
  const s = summarize([run('come_back', 'r13', 0)], []);
  assert.equal(s.set(s.columns[0].key).meets, null);
  assert.deepEqual(s.scenarios, ['come_back']);
});
