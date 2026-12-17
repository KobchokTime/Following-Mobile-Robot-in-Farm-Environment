// The recorded runs: files unchanged, and what the app derives from them agrees with score.json.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { test } from 'node:test';
import { buildRun } from '../src/lib/derive.ts';

const root = new URL('../data/recorded/', import.meta.url);

function open(name) {
  const read = (f) => readFileSync(new URL(`${name}/${f}`, root), 'utf8');
  const logs = {};
  for (const node of ['sync_fusion', 'follow_stop']) logs[node] = read(`${node}.log`);
  return buildRun({
    id: `recorded/${name}`, run: JSON.parse(read('run.json')), score: JSON.parse(read('score.json')),
    states: read('state.jsonl').trim().split('\n').map((l) => JSON.parse(l)), sensors: JSON.parse(read('sensors.json')), logs,
  });
}

for (const name of readdirSync(root)) {
  test(`${name}: original files still have their recorded MD5`, () => {
    const sums = readFileSync(new URL(`${name}/MD5SUMS.txt`, root), 'utf8').trim().split('\n');
    const here = sums.map((l) => l.trim().split(/\s+\*?/)).filter(([, f]) => existsSync(new URL(`${name}/${f}`, root)));
    assert.ok(here.length >= 3);
    for (const [md5, f] of here) assert.equal(createHash('md5').update(readFileSync(new URL(`${name}/${f}`, root))).digest('hex'), md5, f);
  });

  test(`${name}: measures worked out from state.jsonl equal score.json`, () => {
    const run = open(name);
    assert.equal(run.check.length, 9);
    for (const c of run.check) assert.ok(c.same, `${c.name}: ${c.file} in score.json, ${c.recomputed} from state.jsonl`);
    assert.equal(run.frames.filter(Boolean).length, run.states.length, 'one sensor frame per state');
  });

  test(`${name}: people are drawn where the simulator put them`, () => {
    const run = open(name);
    // the target walks: in 0.1 s a wrong angle or pose would move them further than anyone walks
    const steps = run.people.target.slice(1).map((p, i) => Math.hypot(p.x - run.people.target[i].x, p.y - run.people.target[i].y));
    assert.ok(Math.max(...steps) < 0.15, `the target jumps ${Math.max(...steps)} m in one step`);
    // the bystander (not in every scenario) never moves, so every range + bearing must point at one place
    const [first, ...rest] = run.people.bystander ?? [];
    for (const p of rest) assert.ok(Math.hypot(p.x - first.x, p.y - first.y) < 1e-6);
  });
}

test('attempt 1: command is zero from 14.1 s, the robot itself stands still from 14.9 s', () => {
  const run = open('blind_corner_s1_attempt1');
  const span = (kind) => run.motion.find((s) => s.kind === kind && s.from > 14 && s.from < 15);
  assert.equal(span('coasting').from, 14.1);
  assert.equal(span('stopped').from, 14.9);
  assert.ok(Math.abs(span('stopped').to - 16.2) < 0.11);
  const stale = run.log.find((l) => l.tag === 'STALE' && l.t > 13);
  assert.ok(Math.abs(stale.t - 14.05) < 0.1, `log line at ${stale.t}`);
});
