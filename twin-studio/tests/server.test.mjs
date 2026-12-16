// The server: localhost only, refuses bad input, and has no way to reach a robot.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { readdirSync, readFileSync } from 'node:fs';
import { request } from 'node:http';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const root = new URL('../', import.meta.url);
const PORT = 5197;
let server;

before(async () => {
  server = spawn(process.execPath, ['server.mjs'], { cwd: fileURLToPath(root), env: { ...process.env, TWIN_STUDIO_PORT: String(PORT) } });
  await new Promise((resolve, reject) => {
    server.stdout.once('data', resolve);
    server.once('exit', () => reject(new Error('server did not start')));
  });
});
after(() => server.kill());

function call(method, path, { body, headers = {} } = {}) {
  return new Promise((resolve, reject) => {
    const req = request({ host: '127.0.0.1', port: PORT, method, path, headers: { host: `localhost:${PORT}`, ...headers } }, (res) => {
      let text = '';
      res.setEncoding('utf8').on('data', (c) => (text += c)).on('end', () => resolve({ status: res.statusCode, text }));
    });
    req.on('error', reject);
    req.end(body);
  });
}
const start = (body, headers) => call('POST', '/api/experiments', { body: typeof body === 'string' ? body : JSON.stringify(body), headers: { 'content-type': 'application/json', ...headers } });
const good = { code: 'r12', scenario: 'blind_corner', seeds: [1], attempts: [1], params: {} };

test('lists and opens the recorded runs', async () => {
  const runs = JSON.parse((await call('GET', '/api/runs')).text);
  assert.ok(runs.some((r) => r.id === 'recorded/blind_corner_s1_attempt1' && r.source === 'recorded'));
  const run = JSON.parse((await call('GET', '/api/runs/recorded/blind_corner_s1_attempt1')).text);
  assert.equal(run.states.length, 300);
});

test('answers only to localhost and to its own page', async () => {
  assert.equal((await call('GET', '/api/runs', { headers: { host: 'robot.example' } })).status, 403);
  assert.equal((await start(good, { origin: 'http://evil.example' })).status, 403);
  assert.equal((await start(good, { 'content-type': 'text/plain' })).status, 415);
});

test('refuses settings the robot code does not have', async () => {
  for (const bad of [
    { ...good, code: 'x' }, { ...good, scenario: '../../x' }, { ...good, seeds: [-1] }, { ...good, seeds: [] },
    { ...good, seeds: [...Array(61).keys()] }, { ...good, params: { constructor: { a: 1 } } },
    { ...good, params: { follow_stop: { nope: 1 } } }, { ...good, params: { follow_stop: { target_distance: '1' } } }, 'null', '{',
  ]) assert.equal((await start(bad)).status, 400, JSON.stringify(bad));
  assert.equal(JSON.parse((await call('GET', '/api/jobs')).text).length, 0);
});

test('serves no file from outside the app and no other route', async () => {
  for (const path of ['/api/runs/recorded/..%2f..%2fpackage.json', '/api/motor', '/api/cmd_vel', '/api/deploy'])
    assert.equal((await call('GET', path)).status, 404, path);
  assert.ok(!(await call('GET', '/..%2fserver.mjs')).text.includes('createServer'));
});

test('no code here can talk to a robot', () => {
  const files = ['server.mjs', 'start.mjs', ...readdirSync(new URL('runner/', root)).filter((f) => f.endsWith('.py')).map((f) => `runner/${f}`)];
  const banned = /^\s*(?:import|from)\b.*\b(?:socket|serial|paramiko|ssh2|node-ssh|roslib|http\.client|urllib|requests|node:net|node:dgram|node:tls|node:https)\b/m;
  for (const f of files) assert.doesNotMatch(readFileSync(new URL(f, root), 'utf8'), banned, f);
});
