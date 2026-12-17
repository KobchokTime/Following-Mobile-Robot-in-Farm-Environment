// The local simulator: needs Python with numpy, and git. About 10 s.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const runner = fileURLToPath(new URL('../runner/local_twin.py', import.meta.url));
const tmp = mkdtempSync(join(tmpdir(), 'twin-studio-'));
after(() => rmSync(tmp, { recursive: true, force: true }));

async function run(name, attempt, params) {
  const out = join(tmp, name);
  await promisify(execFile)(process.env.TWIN_STUDIO_PYTHON ?? 'python', [runner, 'run', '--scenario', 'straight', '--seed', '1',
    '--attempt', String(attempt), '--out', out, ...(params ? ['--params', JSON.stringify(params)] : [])], { env: { ...process.env, PYTHONUTF8: '1' } });
  return { states: readFileSync(join(out, 'state.jsonl'), 'utf8'), score: JSON.parse(readFileSync(join(out, 'score.json'), 'utf8')), run: JSON.parse(readFileSync(join(out, 'run.json'), 'utf8')) };
}

test('the same attempt repeats exactly, another attempt differs, and a parameter takes effect', async () => {
  const [a, again, other, far] = await Promise.all([run('a', 1), run('again', 1), run('other', 2), run('far', 1, { follow_stop: { target_distance: 1.0 } })]);
  assert.equal(a.states, again.states);
  assert.notEqual(a.states, other.states);
  assert.equal(a.run.source, 'local');
  assert.ok(a.score.final_gap_m > 0.3 && a.score.final_gap_m < 0.8, `gap ${a.score.final_gap_m}`);
  assert.ok(far.score.median_gap_m > a.score.median_gap_m + 0.3, `gap ${far.score.median_gap_m} against ${a.score.median_gap_m}`);
});

test('tune.py compares settings run by run and writes one row per run', async () => {
  const tune = fileURLToPath(new URL('../runner/tune.py', import.meta.url));
  const grid = join(tmp, 'grid.json');
  const out = join(tmp, 'rows.json');
  writeFileSync(grid, JSON.stringify({ base: {}, same: {}, far: { params: { follow_stop: { target_distance: 1.0 } } } }));
  const { stdout } = await promisify(execFile)(process.env.TWIN_STUDIO_PYTHON ?? 'python', [tune, '--code', 'r12', '--scenarios', 'straight',
    '--seeds', '1-2', '--grid', grid, '--out', out, '--jobs', '4'], { env: { ...process.env, PYTHONUTF8: '1' } });
  assert.match(stdout, /^base +2\/2 /m);
  const { rows } = JSON.parse(readFileSync(out, 'utf8'));
  assert.equal(rows.length, 6);
  const gap = (setting, seed) => rows.find((r) => r.setting === setting && r.seed === seed).final_gap_m;
  assert.equal(gap('base', 2), gap('same', 2));
  assert.ok(gap('far', 2) > gap('base', 2) + 0.3);
  assert.ok(rows.every((r) => r.wrong_person_s === 0 && r.wrong_range_s === 0 && r.turned_away_s === 0));
});

test('tune.py notices when the robot follows something at another distance than the target', async () => {
  const tune = fileURLToPath(new URL('../runner/tune.py', import.meta.url));
  const out = join(tmp, 'bush.json');
  // known case: the LiDAR track jumps to a bush 1 m behind the target, outside the image, and the image check misses it
  await promisify(execFile)(process.env.TWIN_STUDIO_PYTHON ?? 'python', [tune, '--code', 'r13', '--scenarios', 'side_step',
    '--seeds', '160', '--attempts', '2', '--out', out], { env: { ...process.env, PYTHONUTF8: '1' } });
  const [row] = JSON.parse(readFileSync(out, 'utf8')).rows;
  assert.equal(row.wrong_person_s, 0);
  assert.ok(row.wrong_range_s >= 0.5, `wrong_range_s ${row.wrong_range_s}`);
});
