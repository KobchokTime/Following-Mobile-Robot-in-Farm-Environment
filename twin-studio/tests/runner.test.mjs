// The local simulator: needs Python with numpy, and git. About 5 s.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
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
