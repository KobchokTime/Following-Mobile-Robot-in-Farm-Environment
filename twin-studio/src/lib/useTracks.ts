// Loading the light copy of many runs, for the grid and the field views.
import { useEffect, useMemo, useRef, useState } from 'react';
import type { Job, RunSummary } from '../types';
import { api } from './api';
import { boundsOf, buildTrack, unfinished, type Bounds, type Track } from './grid';
import { playback } from './playback';

const cache = new Map<string, Promise<Track>>();
const queue: (() => void)[] = [];
let open = 0;

/** At most six requests at a time, so a hundred runs do not queue up the browser. */
function limited<T>(job: () => Promise<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    const go = () => {
      open++;
      job().then(resolve, reject).finally(() => {
        open--;
        queue.shift()?.();
      });
    };
    if (open < 6) go();
    else queue.push(go);
  });
}

function loadTrack(id: string, updated: number): Promise<Track> {
  const key = `${id}@${updated}`; // a local run made again under the same name has new files
  let job = cache.get(key);
  if (!job) {
    job = limited(() => api.track(id)).then(buildTrack);
    cache.set(key, job);
    job.catch(() => cache.delete(key));
  }
  return job;
}

/** Tracks as they arrive, put on screen once per frame rather than once per run. */
export function useTracks(runs: RunSummary[], jobs: Map<string, Job>) {
  const [tracks, setTracks] = useState<Map<string, Track>>(new Map());
  const [failed, setFailed] = useState<Set<string>>(new Set());
  // `updated` is 0 for a run that has no files yet
  const key = runs.filter((r) => r.updated && !unfinished(jobs, r.id)).map((r) => `${r.id}@${r.updated}`).join('\n');
  useEffect(() => {
    let live = true;
    let frame = 0;
    const arrived = new Map<string, Track>();
    const flush = () => {
      frame = 0;
      const batch = new Map(arrived);
      arrived.clear();
      setTracks((old) => new Map([...old, ...batch]));
    };
    for (const entry of key ? key.split('\n') : []) {
      const at = entry.lastIndexOf('@');
      const id = entry.slice(0, at);
      loadTrack(id, Number(entry.slice(at + 1))).then((t) => {
        if (!live) return;
        arrived.set(id, t);
        frame ||= requestAnimationFrame(flush);
      }, () => live && setFailed((old) => new Set(old).add(id)));
    }
    return () => {
      live = false;
      cancelAnimationFrame(frame);
    };
  }, [key]);
  return { tracks, failed };
}

/** One area per scenario, so that runs of one scenario line up against each other. Kept the same object while it does not change. */
export function useScenarioBounds(tracks: Map<string, Track>, runs: RunSummary[]): Map<string, Bounds> {
  const stable = useRef(new Map<string, Bounds>());
  return useMemo(() => {
    const by = new Map<string, Track[]>();
    for (const r of runs) {
      const t = tracks.get(r.id);
      if (t) by.set(r.scenario, [...(by.get(r.scenario) ?? []), t]);
    }
    const out = new Map<string, Bounds>();
    for (const [s, list] of by) {
      const next = boundsOf(list)!;
      const old = stable.current.get(s);
      const same = old && [next.x0 - old.x0, next.x1 - old.x1, next.y0 - old.y0, next.y1 - old.y1].every((d) => Math.abs(d) < 0.01);
      out.set(s, same ? old : next);
    }
    stable.current = out;
    return out;
  }, [tracks, runs]);
}

/** The timeline runs as long as the longest run shown. */
export function useLongest(runs: RunSummary[], tracks: Map<string, Track>) {
  const longest = Math.max(0, ...runs.map((r) => tracks.get(r.id)?.duration ?? 0));
  useEffect(() => {
    if (longest) playback.setDuration(longest);
  }, [longest]);
}
