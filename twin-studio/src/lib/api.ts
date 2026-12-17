import type { Job, Params, RunFile, RunSummary, Version } from '../types';
import type { TrackFile } from './grid';

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api/${path}`, init);
  const body = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
  if (!res.ok) throw new Error(body.error ?? `HTTP ${res.status}`);
  return body as T;
}

const post = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify(body),
});

export const api = {
  runs: () => call<RunSummary[]>('runs'),
  run: (id: string) => call<RunFile>(`runs/${id}`),
  track: (id: string) => call<TrackFile>(`tracks/${id}`),
  versions: () => call<{ default: string; versions: Version[] }>('versions'),
  jobs: () => call<Job[]>('jobs'),
  start: (body: { code: string; scenarios: string[]; seeds: number[]; attempts: number[]; params: Params }) =>
    call<Job[]>('experiments', post(body)),
  limits: () => call<{ parallel: number; maxBatch: number }>('limits'),
  cancel: (id: number) => call<Job>(`jobs/${id}/cancel`, post({})),
};
