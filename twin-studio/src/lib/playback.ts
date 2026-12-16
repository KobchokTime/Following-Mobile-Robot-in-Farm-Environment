import { useSyncExternalStore } from 'react';

/** One clock for every viewport, plot and log. Time is simulated seconds. */
export class Playback {
  t = 0;
  duration = 30;
  playing = false;
  speed = 1;
  private last = 0;
  private listeners = new Set<() => void>();

  subscribe = (fn: () => void) => {
    this.listeners.add(fn);
    return () => void this.listeners.delete(fn);
  };

  private emit() {
    for (const fn of this.listeners) fn();
  }

  private tick = (now: number) => {
    if (!this.playing) return;
    this.t = Math.min(this.duration, this.t + ((now - this.last) / 1000) * this.speed);
    this.last = now;
    if (this.t >= this.duration) this.playing = false;
    else requestAnimationFrame(this.tick);
    this.emit();
  };

  play() {
    if (this.playing) return;
    if (this.t >= this.duration - 1e-6) this.t = 0;
    this.playing = true;
    this.last = performance.now();
    requestAnimationFrame(this.tick);
    this.emit();
  }

  pause() {
    this.playing = false;
    this.emit();
  }

  toggle() {
    if (this.playing) this.pause();
    else this.play();
  }

  seek(t: number) {
    this.t = Math.min(this.duration, Math.max(0, t));
    this.emit();
  }

  /** Pause on the next or previous recorded state (0.1 s apart). */
  step(n: number) {
    this.playing = false;
    this.seek(Math.round((this.t + n * 0.1) * 10) / 10);
  }

  setSpeed(speed: number) {
    this.speed = speed;
    this.emit();
  }

  setDuration(d: number) {
    this.duration = d;
    this.t = Math.min(this.t, d);
    this.emit();
  }
}

export const playback = new Playback();

/** Re-renders only when `pick` returns something new, e.g. the index of the current state. */
export function usePlayback<T extends string | number | boolean>(pick: (p: Playback) => T): T {
  return useSyncExternalStore(playback.subscribe, () => pick(playback));
}
