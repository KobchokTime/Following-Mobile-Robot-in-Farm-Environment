// Twin Studio's local server: serves the app, the run files, and starts simulator runs on this PC.
// It listens on 127.0.0.1 only. It has no ROS, SSH, serial or motor code, and no route that could
// reach a robot: a "run" is runner/local_twin.py, which simulates everything in one process.
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { createReadStream, existsSync } from 'node:fs';
import { mkdir, readFile, readdir, rename, rm, stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { availableParallelism } from 'node:os';
import { extname, join, normalize, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('.', import.meta.url));
const DATA = join(ROOT, 'data');
const DIST = join(ROOT, 'dist');
const RUNNER = join(ROOT, 'runner', 'local_twin.py');
const PORT = Number(process.env.TWIN_STUDIO_PORT ?? 5190);
const PYTHON = process.env.TWIN_STUDIO_PYTHON ?? 'python';
// Each run is one Python process on one core. On a 32-thread laptop a 115-run set took 34 s with 8 at a
// time, 27 s with 16 and 24 s with 24, so 20 leaves cores for the browser and costs little.
const PARALLEL = Math.max(1, Number(process.env.TWIN_STUDIO_JOBS ?? Math.min(20, availableParallelism() - 4)));
const MAX_BATCH = 400; // a whole CI set three times over is 345
const KEEP_JOBS = 1000;
const LOGS = ['sync_fusion', 'follow_stop', 'fusion_prob', 'lidar_sectorizer', 'world'];
const NAME = /^[A-Za-z0-9_.-]{1,120}$/;

class HttpError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const readJson = async (path) => JSON.parse(await readFile(path, 'utf8'));
const pyEnv = { ...process.env, PYTHONUTF8: '1', PYTHONDONTWRITEBYTECODE: '1' };

// ---------------------------------------------------------------- runs on disk
async function listRuns() {
  const runs = [];
  for (const source of ['recorded', 'local']) {
    const dir = join(DATA, source);
    if (!existsSync(dir)) continue;
    for (const entry of await readdir(dir, { withFileTypes: true })) {
      if (!entry.isDirectory() || entry.name.startsWith('.')) continue;
      try {
        const [run, score, states] = await Promise.all([
          readJson(join(dir, entry.name, 'run.json')),
          readJson(join(dir, entry.name, 'score.json')),
          stat(join(dir, entry.name, 'state.jsonl')),
        ]);
        const { scene: _scene, code, ...rest } = run;
        // `updated` changes when a local run is made again under the same name
        runs.push({ id: `${source}/${entry.name}`, ...rest, code: { id: code.id, label: code.label, commit: code.commit }, score, updated: Math.round(states.mtimeMs) });
      } catch {
        // a folder without a complete run is not a run
      }
    }
  }
  return runs;
}

function runDir(source, name) {
  if (!['recorded', 'local'].includes(source) || !NAME.test(name) || name.startsWith('.')) throw new HttpError(404, 'no such run');
  const dir = join(DATA, source, name);
  if (!existsSync(join(dir, 'run.json'))) throw new HttpError(404, 'no such run');
  return dir;
}

async function loadRun(source, name) {
  const dir = runDir(source, name);
  const optional = async (file, read) => (existsSync(join(dir, file)) ? read(join(dir, file)) : null);
  const [run, score, states, sensors] = await Promise.all([
    readJson(join(dir, 'run.json')),
    readJson(join(dir, 'score.json')),
    readFile(join(dir, 'state.jsonl'), 'utf8'),
    optional('sensors.json', readJson),
  ]);
  const logs = {};
  for (const log of LOGS) {
    const text = await optional(`${log}.log`, (p) => readFile(p, 'utf8'));
    if (text !== null) logs[log] = text;
  }
  return { id: `${source}/${name}`, run, score, states: states.split('\n').filter(Boolean).map((l) => JSON.parse(l)), sensors, logs };
}

const round = (v, digits) => Math.round(v * 10 ** digits) / 10 ** digits;

/** Only where the robot and the people were, for the grid view: about 16 KB of a 600 KB run. */
async function loadTrack(source, name) {
  const dir = runDir(source, name);
  const [run, states] = await Promise.all([readJson(join(dir, 'run.json')), readFile(join(dir, 'state.jsonl'), 'utf8')]);
  const rows = states.split('\n').filter(Boolean).map((l) => JSON.parse(l));
  const { scene } = run;
  const names = Object.keys(rows[0].people);
  return {
    id: `${source}/${name}`,
    scene: {
      clutter: scene.clutter, shade: scene.shade, person_radius_m: scene.person_radius_m, hfov_deg: scene.camera.hfov_deg,
      detect_range_m: scene.camera.detect_range_m, people: names.map((n) => ({ name: n, is_target: rows[0].people[n].is_target })),
    },
    t: rows.map((r) => r.t),
    robot: rows.map(({ robot: r }) => [round(r.x, 3), round(r.y, 3), round(r.yaw_deg, 2)]),
    people: Object.fromEntries(names.map((n) => [n, rows.map((r) => [round(r.people[n].range_m, 3), round(r.people[n].bearing_deg, 2)])])),
  };
}

// ---------------------------------------------------------------- code versions
const described = new Map();

function runPython(args, onLine) {
  const child = spawn(PYTHON, args, { cwd: ROOT, env: pyEnv, windowsHide: true });
  let buffer = '';
  let errors = '';
  child.stdout.setEncoding('utf8').on('data', (chunk) => {
    buffer += chunk;
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) if (line.trim()) onLine(line);
  });
  child.stderr.setEncoding('utf8').on('data', (chunk) => (errors = (errors + chunk).slice(-4000)));
  const done = new Promise((resolve, reject) => {
    child.on('error', (e) => reject(new Error(`cannot start Python (${PYTHON}): ${e.message}`)));
    child.on('close', (code) => (code === 0 ? resolve() : reject(new Error(errors.trim().split('\n').slice(-3).join('\n') || `Python exited with ${code}`))));
  });
  return { child, done };
}

async function describe(id) {
  if (!described.has(id)) {
    let output = '';
    const job = runPython([RUNNER, 'describe', '--code', id], (l) => (output += l)).done.then(() => JSON.parse(output));
    described.set(id, job);
    job.catch(() => described.delete(id));
  }
  return described.get(id);
}

async function readVersions() {
  const out = await readJson(join(ROOT, 'code_versions.json'));
  const local = join(ROOT, 'code_versions.local.json'); // versions only this PC has; not in git
  if (existsSync(local)) out.versions.push(...(await readJson(local)).versions);
  return out;
}

async function listVersions() {
  const { default: fallback, versions } = await readVersions();
  const full = await Promise.all(versions.map(async ({ id, label, note }) => {
    try {
      return { id, label, note, available: true, ...(await describe(id)) };
    } catch (e) {
      return { id, label, note, available: false, error: e.message };
    }
  }));
  return { default: fallback, versions: full };
}

// ---------------------------------------------------------------- jobs
const jobs = [];
let nextJob = 1;
let nextBatch = 1;

function cleanParams(params, spec) {
  const out = {};
  for (const [node, values] of Object.entries(params ?? {})) {
    if (!Object.hasOwn(spec.params, node)) throw new HttpError(400, `unknown node ${node}`);
    const known = new Map(spec.params[node].map((p) => [p.name, p]));
    for (const [name, value] of Object.entries(values ?? {})) {
      const p = known.get(name);
      if (!p) throw new HttpError(400, `${node} has no parameter ${name}`);
      const ok = p.type === 'bool' ? typeof value === 'boolean'
        : p.type === 'int' ? Number.isInteger(value)
        : p.type === 'float' ? Number.isFinite(value)
        : typeof value === 'string' && /^[\w.-]{1,40}$/.test(value);
      if (!ok) throw new HttpError(400, `${name} must be ${p.type}`);
      if (value !== p.default) (out[node] ??= {})[name] = value;
    }
  }
  return out;
}

const integers = (list, low, high) => Array.isArray(list) && list.length > 0 && list.every((n) => Number.isInteger(n) && n >= low && n <= high);

async function startExperiment(body) {
  const { versions } = await readVersions();
  if (!versions.some((v) => v.id === body.code)) throw new HttpError(400, 'unknown code version');
  const spec = await describe(body.code).catch((e) => { throw new HttpError(409, e.message); });
  // one scenario, or several at once (`scenarios`), as a CI set runs them
  const scenarios = body.scenarios ?? [body.scenario];
  if (!Array.isArray(scenarios) || !scenarios.length || !scenarios.every((n) => spec.scenarios.some((s) => s.name === n))) throw new HttpError(400, 'unknown scenario');
  if (!integers(body.seeds, 0, 9999)) throw new HttpError(400, 'seeds must be whole numbers from 0 to 9999');
  if (!integers(body.attempts, 1, 99)) throw new HttpError(400, 'attempts must be whole numbers from 1 to 99');
  const params = cleanParams(body.params, spec);
  const runs = [...new Set(scenarios)].flatMap((scenario) => [...new Set(body.seeds)].flatMap((seed) =>
    [...new Set(body.attempts)].map((attempt) => ({ scenario, seed, attempt }))));
  if (runs.length > MAX_BATCH) throw new HttpError(400, `at most ${MAX_BATCH} runs at a time`);
  const json = Object.keys(params).length ? JSON.stringify(params) : null;
  // the name holds every setting, so the same experiment replaces itself instead of piling up
  const tag = json ? `_p${createHash('sha256').update(json).digest('hex').slice(0, 8)}` : '';
  const batch = nextBatch++;
  const created = runs.map(({ scenario, seed, attempt }) => ({
    id: nextJob++, batch, startedAt: null, endedAt: null, code: body.code, scenario, seed, attempt, params, json,
    name: `${scenario}_s${seed}_a${attempt}_${body.code}${tag}`, status: 'queued', progress: 0, error: null, passed: null,
  }));
  jobs.push(...created);
  // forget finished jobs beyond KEEP_JOBS; their runs stay on disk
  while (jobs.length > KEEP_JOBS && ['done', 'failed', 'cancelled'].includes(jobs[0].status)) jobs.shift();
  pump();
  return created.map(publicJob);
}

// `runId` is known before the run ends, so a page can lay out where each run will appear
const publicJob = ({ child: _child, json: _json, ...job }) => ({ ...job, runId: job.status === 'done' ? `local/${job.name}` : null, planned: `local/${job.name}` });

function pump() {
  while (jobs.filter((j) => j.status === 'running').length < PARALLEL) {
    // two jobs with the same name would write the same folder
    const busy = new Set(jobs.filter((j) => j.status === 'running').map((j) => j.name));
    const job = jobs.find((j) => j.status === 'queued' && !busy.has(j.name));
    if (!job) return;
    job.status = 'running';
    job.startedAt = Date.now();
    void execute(job).finally(() => {
      job.endedAt = Date.now();
      pump();
    });
  }
}

async function execute(job) {
  const final = join(DATA, 'local', job.name);
  const part = join(DATA, 'local', `.part-${job.id}-${process.pid}`);
  try {
    await mkdir(part, { recursive: true });
    const args = [RUNNER, 'run', '--progress', '--code', job.code, '--scenario', job.scenario, '--seed', String(job.seed),
      '--attempt', String(job.attempt), '--out', part, ...(job.json ? ['--params', job.json] : [])];
    const { child, done } = runPython(args, (line) => {
      const msg = JSON.parse(line);
      if (msg.progress !== undefined) job.progress = msg.progress;
      if (msg.result) job.passed = msg.result.passed;
    });
    job.child = child;
    await done;
    if (job.status === 'cancelled') return;
    await rm(final, { recursive: true, force: true });
    await rename(part, final);
    job.progress = 1;
    job.status = 'done';
  } catch (e) {
    if (job.status !== 'cancelled') {
      job.status = 'failed';
      job.error = e.message;
    }
  } finally {
    job.child = null;
    await rm(part, { recursive: true, force: true }).catch(() => {});
  }
}

function cancel(id) {
  const job = jobs.find((j) => j.id === id);
  if (!job) throw new HttpError(404, 'no such job');
  if (job.status === 'queued' || job.status === 'running') {
    job.status = 'cancelled';
    job.child?.kill();
  }
  return publicJob(job);
}

// ---------------------------------------------------------------- http
async function readBody(req) {
  if (!/^application\/json\b/.test(req.headers['content-type'] ?? '')) throw new HttpError(415, 'send JSON');
  let text = '';
  for await (const chunk of req) {
    text += chunk;
    if (text.length > 100_000) throw new HttpError(413, 'too large');
  }
  let body;
  try {
    body = JSON.parse(text);
  } catch {
    throw new HttpError(400, 'not valid JSON');
  }
  if (body === null || typeof body !== 'object') throw new HttpError(400, 'send a JSON object');
  return body;
}

async function api(req, path) {
  const parts = path.split('/').slice(2).map(decodeURIComponent);
  const route = `${req.method} ${parts[0]}`;
  if (route === 'GET runs' && parts.length === 1) return listRuns();
  if (route === 'GET runs' && parts.length === 3) return loadRun(parts[1], parts[2]);
  if (route === 'GET tracks' && parts.length === 3) return loadTrack(parts[1], parts[2]);
  if (route === 'GET versions') return listVersions();
  if (route === 'GET jobs') return jobs.map(publicJob);
  if (route === 'GET limits') return { parallel: PARALLEL, maxBatch: MAX_BATCH };
  if (route === 'POST experiments') return startExperiment(await readBody(req));
  if (route === 'POST jobs' && parts[2] === 'cancel') return cancel(Number(parts[1]));
  throw new HttpError(404, 'no such route');
}

const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };

function serveFile(res, path) {
  let file = normalize(join(DIST, path));
  if (!file.startsWith(DIST + sep) || !extname(file)) file = join(DIST, 'index.html');
  if (!existsSync(file)) {
    res.writeHead(404).end('not found');
    return;
  }
  res.writeHead(200, { 'content-type': TYPES[extname(file)] ?? 'application/octet-stream' });
  createReadStream(file).pipe(res);
}

const local = new Set([`localhost:${PORT}`, `127.0.0.1:${PORT}`]);
let vite = null;

const server = createServer(async (req, res) => {
  // another web page must not be able to drive this server through the user's browser
  const origin = req.headers.origin;
  if (!local.has(req.headers.host ?? '') || (origin && !local.has(origin.replace(/^http:\/\//, '')))) {
    res.writeHead(403).end('localhost only');
    return;
  }
  const path = new URL(req.url, 'http://localhost').pathname;
  if (!path.startsWith('/api/')) {
    if (vite) vite.middlewares(req, res);
    else serveFile(res, path);
    return;
  }
  try {
    const body = JSON.stringify(await api(req, path));
    res.writeHead(200, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' }).end(body);
  } catch (e) {
    const status = e instanceof HttpError ? e.status : 500;
    if (status === 500) console.error(e);
    res.writeHead(status, { 'content-type': 'application/json; charset=utf-8' }).end(JSON.stringify({ error: e.message }));
  }
});

if (process.argv.includes('--dev')) {
  const { createServer: createVite } = await import('vite');
  vite = await createVite({ root: ROOT, server: { middlewareMode: true, hmr: { server } }, appType: 'spa' });
}
for (const stop of ['SIGINT', 'SIGTERM']) {
  process.on(stop, () => {
    for (const job of jobs) job.child?.kill();
    process.exit(0);
  });
}
server.on('error', (e) => {
  console.error(e.code === 'EADDRINUSE' ? `Port ${PORT} is in use. Is Twin Studio already open at http://localhost:${PORT} ?` : e);
  process.exit(1);
});
server.listen(PORT, '127.0.0.1', () => {
  console.log(`Twin Studio (simulation and replay only): http://localhost:${PORT}`);
});
