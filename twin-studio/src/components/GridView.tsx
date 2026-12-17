import { X } from 'lucide-react';
import { memo, useEffect, useMemo, useRef, useState, type MouseEvent } from 'react';
import { api } from '../lib/api';
import { fmt } from '../lib/derive';
import { boundsOf, buildTrack, fitView, MAX_TILES, TILE_SIZES, type Bounds, type GridFilter, type Group, type TileSize, type Track } from '../lib/grid';
import { playback } from '../lib/playback';
import { GRID_COLORS, paintMoment, paintStill } from '../scene/gridPaint';
import type { RunSummary } from '../types';
import { cx, Empty, Slot, Verdict } from './common';

// ------------------------------------------------------------ loading
const cache = new Map<string, Promise<Track>>();
const waiting: (() => void)[] = [];
let busy = 0;

/** At most six requests at a time, so a hundred tiles do not queue up the browser. */
function limited<T>(job: () => Promise<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    const go = () => {
      busy++;
      job().then(resolve, reject).finally(() => {
        busy--;
        waiting.shift()?.();
      });
    };
    if (busy < 6) go();
    else waiting.push(go);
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
function useTracks(runs: RunSummary[]) {
  const [tracks, setTracks] = useState<Map<string, Track>>(new Map());
  const [failed, setFailed] = useState<Set<string>>(new Set());
  const key = runs.map((r) => `${r.id}@${r.updated}`).join('\n');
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

// ------------------------------------------------------------ toolbar
interface ToolbarProps {
  runs: RunSummary[];
  filter: GridFilter;
  onFilter: (f: GridFilter) => void;
  size: TileSize;
  onSize: (s: TileSize) => void;
}

const SIZES: Record<TileSize, string> = { s: 'เล็ก', m: 'กลาง', l: 'ใหญ่' };

export function GridToolbar({ runs, filter, onFilter, size, onSize }: ToolbarProps) {
  const scenarios = useMemo(() => [...new Set(runs.map((r) => r.scenario))].sort(), [runs]);
  const codes = useMemo(() => [...new Map(runs.map((r) => [r.code.id, r.code.label])).entries()].sort(), [runs]);
  const set = (patch: Partial<GridFilter>) => onFilter({ ...filter, ...patch });
  const small = 'field min-w-0 py-0 text-xs'; // filters narrow down before anything is pushed off the bar
  return (
    <>
      <select className={small} aria-label="กรอง scenario" value={filter.scenario} onChange={(e) => set({ scenario: e.target.value })}>
        <option value="">ทุก scenario</option>
        {scenarios.map((s) => <option key={s}>{s}</option>)}
      </select>
      <select className={cx(small, 'max-w-[160px]')} aria-label="กรองโค้ดหุ่น" value={filter.code} onChange={(e) => set({ code: e.target.value })}>
        <option value="">ทุกโค้ดหุ่น</option>
        {codes.map(([id, label]) => <option key={id} value={id}>{label}</option>)}
      </select>
      <select className={small} aria-label="กรองที่มา" value={filter.source} onChange={(e) => set({ source: e.target.value as GridFilter['source'] })}>
        <option value="">ทุกที่มา</option>
        <option value="recorded">บันทึกจาก CI</option>
        <option value="local">รันในเครื่อง</option>
      </select>
      <select className={small} aria-label="กรองผล" value={filter.result} onChange={(e) => set({ result: e.target.value as GridFilter['result'] })}>
        <option value="">ทุกผล</option>
        <option value="pass">ผ่าน</option>
        <option value="fail">ไม่ผ่าน</option>
      </select>
      {filter.ids && (
        <span className="inline-flex h-6 items-center gap-1 rounded bg-accent/20 pl-2 text-xs whitespace-nowrap">
          จากแท็บทดลอง
          <button className="icon-btn size-6" title="ดูทุกรัน" onClick={() => set({ ids: null })}><X size={13} /></button>
        </span>
      )}
      <span className="flex-1" />
      <select className={cx(small, 'shrink-0')} aria-label="ขนาดช่อง" title="ขนาดช่อง" value={size} onChange={(e) => onSize(e.target.value as TileSize)}>
        {(Object.keys(SIZES) as TileSize[]).map((s) => <option key={s} value={s}>ช่อง{SIZES[s]}</option>)}
      </select>
    </>
  );
}

// ------------------------------------------------------------ tiles
interface Props {
  runs: RunSummary[];
  groups: Group[];
  matched: number;
  size: TileSize;
  a: string | null;
  b: string | null;
  onOpen: (slot: 'A' | 'B', id: string) => void;
}

export function GridView({ runs, groups, matched, size, a, b, onOpen }: Props) {
  const shown = useMemo(() => groups.flatMap((g) => g.runs), [groups]);
  const { tracks, failed } = useTracks(shown);

  // one area per scenario, so that runs of one scenario line up tile against tile
  const stable = useRef(new Map<string, Bounds>());
  const bounds = useMemo(() => {
    const scenarioOf = new Map(runs.map((r) => [r.id, r.scenario]));
    const by = new Map<string, Track[]>();
    for (const t of tracks.values()) {
      const s = scenarioOf.get(t.id);
      if (s) by.set(s, [...(by.get(s) ?? []), t]);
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

  const longest = Math.max(0, ...shown.map((r) => tracks.get(r.id)?.duration ?? 0));
  useEffect(() => {
    if (longest) playback.setDuration(longest);
  }, [longest]);

  if (!groups.length) return <Empty>{runs.length ? 'ไม่มีรันที่ตรงกับตัวกรอง' : 'ยังไม่มีรัน ลองเริ่มรันที่แท็บ “ทดลอง”'}</Empty>;
  return (
    <div className="h-full overflow-auto bg-bg px-3 pb-4">
      <Legend shown={shown} matched={matched} />
      {groups.map((g) => (
        <section key={g.key} className="mt-2">
          <h3 className="m-0 mb-1.5 flex flex-wrap items-baseline gap-x-2 text-xs font-semibold">
            <span className="font-mono">{g.scenario}</span>
            <span className="font-normal">{g.code.label}</span>
            <span className="font-mono font-normal text-muted">{g.params || 'ค่าเดิมทั้งหมด'}</span>
            <span className="font-normal text-muted">· {g.runs.length} รัน · ผ่าน {g.runs.filter((r) => r.passed).length}</span>
          </h3>
          <div className="flex flex-wrap gap-2">
            {g.runs.map((r) => (
              <Tile
                key={r.id}
                run={r}
                track={tracks.get(r.id)}
                bounds={bounds.get(r.scenario)}
                failed={failed.has(r.id)}
                size={size}
                slot={r.id === a ? 'A' : r.id === b ? 'B' : null}
                onOpen={onOpen}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

function Legend({ shown, matched }: { shown: RunSummary[]; matched: number }) {
  const dot = (color: string) => <span className="inline-block size-2.5 rounded-full" style={{ background: color }} />;
  return (
    <p className="sticky top-0 z-10 m-0 flex flex-wrap items-center gap-x-3 gap-y-0.5 bg-bg py-1.5 text-[11px] text-muted">
      <span className="font-semibold text-text">
        {matched > shown.length ? `${shown.length} รันแรกจาก ${matched} รัน` : `${shown.length} รัน`} · ผ่าน {shown.filter((r) => r.passed).length}
      </span>
      <span className="inline-flex items-center gap-1"><span className="inline-block size-0 border-y-[5px] border-l-[9px] border-y-transparent" style={{ borderLeftColor: GRID_COLORS.robot }} />หุ่น</span>
      <span className="inline-flex items-center gap-1">{dot(GRID_COLORS.target)}เป้า</span>
      <span className="inline-flex items-center gap-1">{dot(GRID_COLORS.other)}คนอื่น</span>
      <span className="inline-flex items-center gap-1"><span className="inline-block h-2.5 w-3.5 rounded-sm opacity-70" style={{ background: GRID_COLORS.outOfView }} />มุมกล้องเป็นสีแดงเมื่อเป้าหลุดมุมกล้อง</span>
      <span>เส้นจาง: ทางที่เดินทั้งรัน</span>
      <span className="ml-auto">คลิกเพื่อเปิดดูแบบ 3 มิติ · Shift+คลิกเพื่อเทียบเป็นรัน B{matched > MAX_TILES && ` · แสดงได้ทีละ ${MAX_TILES} รัน กรองให้แคบลงเพื่อดูที่เหลือ`}</span>
    </p>
  );
}

interface TileProps {
  run: RunSummary;
  track: Track | undefined;
  bounds: Bounds | undefined;
  failed: boolean;
  size: TileSize;
  slot: 'A' | 'B' | null;
  onOpen: (slot: 'A' | 'B', id: string) => void;
}

const Tile = memo(function Tile({ run, track, bounds, failed, size, slot, onOpen }: TileProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const width = TILE_SIZES[size];
  const height = Math.round(width * 0.75);

  useEffect(() => {
    if (!track || !bounds) return;
    const el = canvas.current!;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    el.width = Math.round(width * dpr);
    el.height = Math.round(height * dpr);
    const ctx = el.getContext('2d')!;
    const view = fitView(bounds, width, height);
    const still = document.createElement('canvas');
    still.width = el.width;
    still.height = el.height;
    const sctx = still.getContext('2d')!;
    sctx.scale(dpr, dpr);
    paintStill(sctx, track, view, width, height);

    let visible = true;
    let drawn = -1;
    const draw = () => {
      const t = Math.min(playback.t, track.duration); // a shorter run stays on its last moment
      if (!visible || t === drawn) return;
      drawn = t;
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.drawImage(still, 0, 0);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      paintMoment(ctx, track, view, t);
    };
    const seen = new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      draw();
    });
    seen.observe(el);
    const stop = playback.subscribe(draw);
    draw();
    return () => {
      stop();
      seen.disconnect();
    };
  }, [track, bounds, width, height]);

  const name = `${run.scenario} s${run.seed} #${run.attempt ?? '?'}`;
  const recorded = run.source === 'recorded';
  const detail = [
    `${name} · ${recorded ? 'บันทึกจาก CI' : 'รันในเครื่อง'} (จำลอง)`,
    run.code.label,
    run.passed ? 'ผ่าน' : 'ไม่ผ่าน',
    `เห็นเป้า ${fmt((run.score.target_visible_share ?? NaN) * 100, 1, '%')} · ระยะห่างตอนจบ ${fmt(run.score.final_gap_m, 2, ' m')}${run.score.contact ? ' · ชนคน' : ''}`,
  ].join('\n');
  const click = (e: MouseEvent) => onOpen(e.shiftKey ? 'B' : 'A', run.id);
  return (
    <button
      className={cx(
        'flex shrink-0 flex-col overflow-hidden rounded border bg-panel p-0 text-left hover:border-muted',
        run.passed ? 'border-line' : 'border-critical/70',
        slot === 'A' && 'ring-2 ring-a',
        slot === 'B' && 'ring-2 ring-b',
      )}
      style={{ width: width + 2 }}
      title={detail}
      aria-label={`${name} ${run.passed ? 'ผ่าน' : 'ไม่ผ่าน'} เปิดดูแบบ 3 มิติ`}
      onClick={click}
    >
      <div className="relative" style={{ width, height }}>
        <canvas ref={canvas} className="block" style={{ width, height }} aria-hidden />
        {!track && <span className="absolute inset-0 flex items-center justify-center text-[11px] text-muted">{failed ? 'เปิดรันนี้ไม่ได้' : 'กำลังโหลด…'}</span>}
      </div>
      <span className="flex h-5 items-center gap-1.5 px-1.5 text-[11px]">
        <Verdict passed={run.passed}><span className="font-mono">s{run.seed} #{run.attempt ?? '?'}</span></Verdict>
        <span className="flex-1" />
        <span className="inline-flex items-center gap-1 text-muted">
          <span className={cx('size-1.5 rounded-full', recorded ? 'bg-text' : 'bg-amber')} />
          {recorded ? 'CI' : 'เครื่อง'}
        </span>
        {slot && <Slot slot={slot} />}
      </span>
    </button>
  );
});
