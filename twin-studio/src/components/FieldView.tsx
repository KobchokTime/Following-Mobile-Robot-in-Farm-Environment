import { Home } from 'lucide-react';
import { useEffect, useMemo, useRef, useState, type MouseEvent, type PointerEvent } from 'react';
import { fmt, paramText } from '../lib/derive';
import { layoutField, MAX_FIELD, tally, tallyText, unfinished, type Group } from '../lib/grid';
import { playback } from '../lib/playback';
import { useLongest, useScenarioBounds, useTracks } from '../lib/useTracks';
import { FieldScene, type EnvState, type FieldEnv, type FieldLabel } from '../scene/FieldScene';
import { GRID_COLORS } from '../scene/gridPaint';
import type { Job, RunSummary } from '../types';
import { Empty, Slot, Verdict } from './common';
import { jobText } from './GridView';

interface Props {
  runs: RunSummary[];
  groups: Group[];
  matched: number;
  jobs: Map<string, Job>;
  a: string | null;
  b: string | null;
  onOpen: (slot: 'A' | 'B', id: string) => void;
}

const KEYS: Record<string, [number, number]> = { w: [1, 0], s: [-1, 0], a: [0, -1], d: [0, 1] };

export function FieldView({ runs, groups, matched, jobs, a, b, onOpen }: Props) {
  const shown = useMemo(() => groups.flatMap((g) => g.runs), [groups]);
  const { tracks, failed } = useTracks(shown, jobs);
  const bounds = useScenarioBounds(tracks, shown);
  useLongest(shown, tracks);

  // the field takes the shape of the screen; seen from a slant the ground looks shallower, hence wider than the screen
  const [aspect, setAspect] = useState(2);
  // plots only grow while runs arrive, so the field does not jump under the camera
  const scenarios = useMemo(() => [...new Set(shown.map((r) => r.scenario))].sort().join(','), [shown]);
  const grown = useRef({ key: '', w: 0, h: 0 });
  const layout = useMemo(() => {
    if (grown.current.key !== scenarios) grown.current = { key: scenarios, w: 0, h: 0 };
    const out = layoutField(groups, bounds, aspect, grown.current);
    const p = out.plots[0];
    if (p) Object.assign(grown.current, { w: p.w, h: p.h });
    return out;
  }, [groups, bounds, scenarios, aspect]);

  const byId = useMemo(() => new Map(shown.map((r) => [r.id, r])), [shown]);
  const envs = useMemo<FieldEnv[]>(() => layout.plots.map((plot) => {
    const run = byId.get(plot.id)!;
    const job = unfinished(jobs, plot.id);
    const track = tracks.get(plot.id) ?? null;
    let state: EnvState = track ? (run.passed ? 'pass' : 'fail') : 'loading';
    if (job) state = job.status === 'failed' || job.status === 'cancelled' ? 'broken' : 'making';
    else if (!run.updated) state = 'making';
    else if (failed.has(plot.id)) state = 'broken';
    return { id: plot.id, plot, track: job ? null : track, state, progress: job?.progress ?? 0 };
  }), [layout, byId, jobs, tracks, failed]);

  const canvas = useRef<HTMLCanvasElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const scene = useRef<FieldScene | null>(null);
  const [labels, setLabels] = useState<FieldLabel[]>([]);
  const [hover, setHover] = useState<{ i: number; x: number; y: number } | null>(null);
  const [focus, setFocus] = useState<string | null>(null);

  useEffect(() => {
    const s = new FieldScene(canvas.current!);
    scene.current = s;
    s.onLabels = setLabels;
    const fit = () => {
      const r = box.current!.getBoundingClientRect();
      s.resize(r.width, r.height);
      if (r.height > 0) setAspect(Math.min(4, Math.max(1, Math.round(((r.width / r.height) * 1.4) / 0.25) * 0.25)));
    };
    const watch = new ResizeObserver(fit);
    watch.observe(box.current!);
    fit();
    const stop = playback.subscribe(() => s.setTime(playback.t));
    return () => {
      stop();
      watch.disconnect();
      s.dispose();
      scene.current = null;
    };
  }, []);
  useEffect(() => scene.current?.setEnvs(envs, layout), [envs, layout]);
  // another set of runs: back to the whole field
  const groupKey = groups.map((g) => g.key).join('\n');
  useEffect(() => {
    scene.current?.focus(-1);
    scene.current?.home(false);
    setFocus(null);
  }, [groupKey]);

  // W A S D move over the field; the arrow keys stay with the timeline
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      const move = KEYS[e.key.toLowerCase()];
      if (!move || e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return;
      scene.current?.walk(...move);
      e.preventDefault();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // a click is a press and release without dragging; dragging turns the camera
  const down = useRef<{ x: number; y: number } | null>(null);
  const local = (e: { clientX: number; clientY: number }) => {
    const r = box.current!.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };
  const onMove = (e: PointerEvent) => {
    if (e.buttons) return;
    const p = local(e);
    const i = scene.current?.pick(p.x, p.y) ?? -1;
    scene.current?.hover(i);
    setHover(i >= 0 ? { i, ...p } : null);
  };
  const onUp = (e: PointerEvent) => {
    const start = down.current;
    down.current = null;
    const p = local(e);
    if (!start || Math.hypot(p.x - start.x, p.y - start.y) > 4) return;
    const i = scene.current?.pick(p.x, p.y) ?? -1;
    if (i < 0) return;
    if (e.shiftKey && envs[i].track) return onOpen('B', envs[i].id);
    scene.current?.focus(i);
    setFocus(envs[i].id);
  };
  const onDouble = (e: MouseEvent) => {
    const p = local(e);
    const i = scene.current?.pick(p.x, p.y) ?? -1;
    if (i >= 0 && envs[i].track) onOpen('A', envs[i].id);
  };

  const groupOf = useMemo(() => new Map(groups.map((g) => [g.key, g])), [groups]);
  const focused = envs.find((e) => e.id === focus);
  const hovered = hover && envs[hover.i];
  const summary = tallyText(tally(shown, jobs));
  // the canvas stays while the list is empty, so the scene is made once
  return (
    <div ref={box} className="relative h-full overflow-hidden bg-bg">
      <canvas
        ref={canvas}
        className="block size-full"
        aria-label={`ทุ่งจำลอง ${shown.length} รันในฉากเดียว`}
        onPointerDown={(e) => (down.current = local(e))}
        onPointerMove={onMove}
        onPointerUp={onUp}
        onPointerLeave={() => {
          scene.current?.hover(-1);
          setHover(null);
        }}
        onDoubleClick={onDouble}
      />
      {!groups.length && <div className="absolute inset-0"><Empty>{runs.length ? 'ไม่มีรันที่ตรงกับตัวกรอง' : 'ยังไม่มีรัน ลองเริ่มรันที่แท็บ “ทดลอง”'}</Empty></div>}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        {placeLabels(labels).map((l) => {
          const g = groupOf.get(l.key);
          if (!g) return null;
          return (
            <span key={l.key} className="absolute -translate-y-full truncate rounded bg-bg/70 px-1 text-[11px] leading-4" style={{ left: l.x, top: l.y, maxWidth: l.w }}>
              <span className="font-mono font-semibold">{g.scenario}</span> <span className="text-muted">{g.code.id}{g.params && ` · ${g.params}`} · {tallyText(tally(g.runs, jobs))}</span>
            </span>
          );
        })}
        {hovered && hover && <EnvCard env={hovered} run={byId.get(hovered.id)!} job={unfinished(jobs, hovered.id)} style={{ left: hover.x + 14, top: hover.y + 14 }} />}
      </div>

      {groups.length > 0 && <>
      <div className="absolute top-2 left-2 flex max-w-[calc(100%-1rem)] flex-wrap items-center gap-x-3 gap-y-1 rounded border border-line bg-panel/90 px-2 py-1 text-[11px] text-muted">
        <span className="font-semibold text-text">{matched > shown.length ? `${shown.length} รันแรกจาก ${matched} · ` : ''}{summary}</span>
        <Key color={GRID_COLORS.robot}>หุ่น</Key>
        <Key color={GRID_COLORS.target}>เป้า</Key>
        <Key color={GRID_COLORS.other}>คนอื่น</Key>
        <Key color={GRID_COLORS.outOfView}>มุมกล้องแดง = เป้าหลุดมุมกล้อง · ขอบแดง = ไม่ผ่าน</Key>
        {matched > MAX_FIELD && <span>แสดงได้ทีละ {MAX_FIELD} รัน</span>}
      </div>
      <div className="absolute right-2 bottom-2 flex items-center gap-2">
        <span className="rounded bg-panel/90 px-2 py-0.5 text-[11px] text-muted">ลากซ้ายหมุน · ลากขวาเลื่อน · ล้อเมาส์ซูม · W A S D เดินกล้อง · คลิกรันเพื่อบินไปดู · ดับเบิลคลิกเปิดแบบละเอียด</span>
        <button className="icon-btn size-7 bg-panel" title="มองทั้งทุ่ง" onClick={() => {
          scene.current?.home();
          scene.current?.focus(-1);
          setFocus(null);
        }}><Home size={15} /></button>
      </div>
      </>}
      {focused && (
        <div className="absolute bottom-2 left-2 grid w-[280px] gap-1.5 rounded border border-line bg-panel/95 p-2 text-xs">
          <EnvText env={focused} run={byId.get(focused.id)!} job={unfinished(jobs, focused.id)} />
          {focused.track && (
            <div className="flex gap-1.5">
              <button className="btn flex-1" onClick={() => onOpen('A', focused.id)}><Slot slot="A" /> เปิดดูแบบ 3 มิติ{a === focused.id ? ' (เปิดอยู่)' : ''}</button>
              <button className="btn" onClick={() => onOpen('B', focused.id)}><Slot slot="B" /> เทียบ{b === focused.id ? ' (อยู่แล้ว)' : ''}</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** The headings that fit: wide enough to read and not over one already placed, nearest the camera first. */
function placeLabels(labels: FieldLabel[]): FieldLabel[] {
  const kept: FieldLabel[] = [];
  for (const l of [...labels].sort((a, b) => b.y - a.y)) {
    if (l.w < 70) continue;
    const w = Math.min(l.w, 260);
    if (kept.some((k) => Math.abs(k.y - l.y) < 17 && l.x < k.x + Math.min(k.w, 260) && k.x < l.x + w)) continue;
    kept.push(l);
  }
  return kept;
}

function Key({ color, children }: { color: string; children: React.ReactNode }) {
  return <span className="inline-flex items-center gap-1"><span className="inline-block size-2.5 rounded-full" style={{ background: color }} />{children}</span>;
}

function EnvText({ env, run, job }: { env: FieldEnv; run: RunSummary; job: Job | null }) {
  const state = jobText(job ?? (run.updated ? null : 'waiting'));
  return (
    <>
      <span className="flex items-center gap-2">
        <span className="min-w-0 flex-1 truncate font-mono font-semibold">{run.scenario} s{run.seed} #{run.attempt ?? '?'}</span>
        {state ? <span className="text-muted">{state}</span> : env.state === 'broken' ? <span className="text-critical">เปิดรันนี้ไม่ได้</span> : <Verdict passed={run.passed} />}
      </span>
      <span className="text-muted">{run.source === 'recorded' ? 'บันทึกจาก CI' : 'รันในเครื่อง'} (จำลอง) · {run.code.label}{paramText(run.params) && ` · ${paramText(run.params)}`}</span>
      {!state && env.state !== 'broken' && (
        <span className="text-muted">เห็นเป้า {fmt((run.score.target_visible_share ?? NaN) * 100, 1, '%')} · ระยะห่างตอนจบ {fmt(run.score.final_gap_m, 2, ' m')}{run.score.contact ? ' · ชนคน' : ''}</span>
      )}
    </>
  );
}

function EnvCard({ env, run, job, style }: { env: FieldEnv; run: RunSummary; job: Job | null; style: React.CSSProperties }) {
  return (
    <div className="absolute grid w-[260px] gap-0.5 rounded border border-line bg-panel/95 px-2 py-1.5 text-xs shadow" style={style}>
      <EnvText env={env} run={run} job={job} />
    </div>
  );
}
