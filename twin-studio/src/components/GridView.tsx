import { X } from 'lucide-react';
import { memo, useEffect, useMemo, useRef, type MouseEvent } from 'react';
import { fmt } from '../lib/derive';
import { fitView, MAX_TILES, tally, tallyText, TILE_SIZES, unfinished, type Bounds, type GridFilter, type Group, type TileSize, type Track } from '../lib/grid';
import { playback } from '../lib/playback';
import { useLongest, useScenarioBounds, useTracks } from '../lib/useTracks';
import { GRID_COLORS, paintMoment, paintStill } from '../scene/gridPaint';
import type { Job, RunSummary } from '../types';
import { cx, Empty, Slot, Verdict } from './common';

// ------------------------------------------------------------ toolbar
interface ToolbarProps {
  runs: RunSummary[];
  filter: GridFilter;
  onFilter: (f: GridFilter) => void;
  /** null in the field view, which has no tiles to size. */
  size: TileSize | null;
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
      {size && <select className={cx(small, 'shrink-0')} aria-label="ขนาดช่อง" title="ขนาดช่อง" value={size} onChange={(e) => onSize(e.target.value as TileSize)}>
        {(Object.keys(SIZES) as TileSize[]).map((s) => <option key={s} value={s}>ช่อง{SIZES[s]}</option>)}
      </select>}
    </>
  );
}

// ------------------------------------------------------------ tiles
interface Props {
  runs: RunSummary[];
  groups: Group[];
  matched: number;
  /** The latest job for each run the Experiment tab is making, by run id. */
  jobs: Map<string, Job>;
  size: TileSize;
  a: string | null;
  b: string | null;
  onOpen: (slot: 'A' | 'B', id: string) => void;
}

export function GridView({ runs, groups, matched, jobs, size, a, b, onOpen }: Props) {
  const shown = useMemo(() => groups.flatMap((g) => g.runs), [groups]);
  const { tracks, failed } = useTracks(shown, jobs);
  const bounds = useScenarioBounds(tracks, shown);
  useLongest(shown, tracks);

  if (!groups.length) return <Empty>{runs.length ? 'ไม่มีรันที่ตรงกับตัวกรอง' : 'ยังไม่มีรัน ลองเริ่มรันที่แท็บ “ทดลอง”'}</Empty>;
  return (
    <div className="h-full overflow-auto bg-bg px-3 pb-4">
      <Legend text={tallyText(tally(shown, jobs))} shown={shown.length} matched={matched} />
      {groups.map((g) => (
        <section key={g.key} className="mt-2">
          <h3 className="m-0 mb-1.5 flex flex-wrap items-baseline gap-x-2 text-xs font-semibold">
            <span className="font-mono">{g.scenario}</span>
            <span className="font-normal">{g.code.label}</span>
            <span className="font-mono font-normal text-muted">{g.params || 'ค่าเดิมทั้งหมด'}</span>
            <span className="font-normal text-muted">· {tallyText(tally(g.runs, jobs))}</span>
          </h3>
          <div className="flex flex-wrap gap-2">
            {g.runs.map((r) => (
              <Tile
                key={r.id}
                run={r}
                track={tracks.get(r.id)}
                bounds={bounds.get(r.scenario)}
                failed={failed.has(r.id)}
                job={unfinished(jobs, r.id) ?? (r.updated ? null : 'waiting')}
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

function Legend({ text, shown, matched }: { text: string; shown: number; matched: number }) {
  const dot = (color: string) => <span className="inline-block size-2.5 rounded-full" style={{ background: color }} />;
  return (
    <p className="sticky top-0 z-10 m-0 flex flex-wrap items-center gap-x-3 gap-y-0.5 bg-bg py-1.5 text-[11px] text-muted">
      <span className="font-semibold text-text">{matched > shown ? `${shown} รันแรกจาก ${matched} · ` : ''}{text}</span>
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
  /** The job still making this run, or 'waiting' for a run whose files are not listed yet. */
  job: Job | 'waiting' | null;
  size: TileSize;
  slot: 'A' | 'B' | null;
  onOpen: (slot: 'A' | 'B', id: string) => void;
}

/** What a run still being made is doing, in words; null once it is done. */
export function jobText(job: Job | 'waiting' | null): string | null {
  if (!job) return null;
  if (job === 'waiting') return 'กำลังรัน…';
  return { queued: 'รอคิว', running: `กำลังรัน ${Math.round(job.progress * 100)}%`, done: 'กำลังรัน…', failed: 'รันไม่สำเร็จ', cancelled: 'ยกเลิกแล้ว' }[job.status];
}

const Tile = memo(function Tile({ run, track, bounds, failed, job, size, slot, onOpen }: TileProps) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const width = TILE_SIZES[size];
  const height = Math.round(width * 0.75);

  const making = job !== null;
  useEffect(() => {
    const el = canvas.current!;
    if (!track || !bounds || making) {
      el.width = 0; // an older run of the same name must not show while this one is made
      return;
    }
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
  }, [track, bounds, width, height, making]);

  const name = `${run.scenario} s${run.seed} #${run.attempt ?? '?'}`;
  const recorded = run.source === 'recorded';
  const state = jobText(job);
  const detail = [
    `${name} · ${recorded ? 'บันทึกจาก CI' : 'รันในเครื่อง'} (จำลอง)`,
    run.code.label,
    ...(state ? [state] : [
      run.passed ? 'ผ่าน' : 'ไม่ผ่าน',
      `เห็นเป้า ${fmt((run.score.target_visible_share ?? NaN) * 100, 1, '%')} · ระยะห่างตอนจบ ${fmt(run.score.final_gap_m, 2, ' m')}${run.score.contact ? ' · ชนคน' : ''}`,
    ]),
  ].join('\n');
  const click = (e: MouseEvent) => onOpen(e.shiftKey ? 'B' : 'A', run.id);
  return (
    <button
      className={cx(
        'flex shrink-0 flex-col overflow-hidden rounded border bg-panel p-0 text-left hover:border-muted',
        making || run.passed ? 'border-line' : 'border-critical/70',
        slot === 'A' && 'ring-2 ring-a',
        slot === 'B' && 'ring-2 ring-b',
      )}
      style={{ width: width + 2 }}
      title={detail}
      aria-label={`${name} ${state ?? (run.passed ? 'ผ่าน' : 'ไม่ผ่าน')} เปิดดูแบบ 3 มิติ`}
      disabled={making}
      onClick={click}
    >
      <div className="relative" style={{ width, height }}>
        <canvas ref={canvas} className="block" style={{ width, height }} aria-hidden />
        {(making || !track) && (
          <span className="absolute inset-0 flex flex-col items-center justify-center gap-1.5 text-[11px] text-muted">
            {state ?? (failed ? 'เปิดรันนี้ไม่ได้' : 'กำลังโหลด…')}
            {job && job !== 'waiting' && job.status === 'running' && (
              <span className="h-1 w-3/5 overflow-hidden rounded bg-raised"><span className="block h-full bg-accent" style={{ width: `${job.progress * 100}%` }} /></span>
            )}
          </span>
        )}
      </div>
      <span className="flex h-5 items-center gap-1.5 px-1.5 text-[11px]">
        {making ? <span className="font-mono">s{run.seed} #{run.attempt ?? '?'}</span> : <Verdict passed={run.passed}><span className="font-mono">s{run.seed} #{run.attempt ?? '?'}</span></Verdict>}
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
