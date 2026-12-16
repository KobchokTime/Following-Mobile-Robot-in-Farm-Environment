// `npm start`: install what is missing, build, then serve on localhost.
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('.', import.meta.url));
const run = (cmd) => {
  // one fixed command string; npm is a .cmd file on Windows, which needs a shell
  const done = spawnSync(cmd, { cwd: root, stdio: 'inherit', shell: true });
  if (done.status !== 0) process.exit(done.status ?? 1);
};
if (!existsSync(new URL('node_modules/vite', import.meta.url))) run('npm ci --no-audit --no-fund');
run('npm run build --silent');
await import('./server.mjs');
