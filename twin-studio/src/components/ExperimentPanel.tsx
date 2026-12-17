import { LayoutGrid, Play, RotateCcw, Square, Trees } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { api } from '../lib/api';
import { paramText } from '../lib/derive';
import type { Job, Params, ParamSpec, Version } from '../types';
import { cx, Empty, Slot, Verdict } from './common';

// what earlier rounds of this project tuned; every other parameter is one search away
const OFTEN = ['lidar_out_of_view_max_s', 'lidar_out_of_view_hard_max_s', 'lidar_track_max_s', 'lidar_conflict_sep_deg', 'target_distance', 'bearing_gain', 'steer_mode', 'obstacle_stop', 'obstacle_avoid', 'avoid_arc'];

/** The scenario choice that runs every scenario of the code version, as a CI set does. */
export const ALL = '*';
const SEEDS = [0, 1, 2, 3, 4];

export interface Draft {
  code: string;
  /** A scenario name, or ALL. */
  scenario: string;
  seeds: number[];
  attempts: number;
  params: Params;
}

interface Props {
  versions: Version[];
  draft: Draft;
  onDraft: (d: Draft) => void;
  jobs: Job[];
  onStarted: (jobs: Job[]) => void;
  onOpen: (slot: 'A' | 'B', id: string) => void;
  /** Show these runs side by side, in the grid or in the 3D field. */
  onShow: (ids: string[], where: 'grid' | 'field') => void;
}

export function ExperimentPanel({ versions, draft, onDraft, jobs, onStarted, onOpen, onShow }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [limits, setLimits] = useState<{ parallel: number; maxBatch: number } | null>(null);
  useEffect(() => void api.limits().then(setLimits).catch(() => setLimits(null)), []);
  const version = versions.find((v) => v.id === draft.code);
  const every = draft.scenario === ALL;
  const scenario = version?.scenarios?.find((s) => s.name === draft.scenario);
  const scenarios = every ? (version?.scenarios ?? []).map((s) => s.name) : scenario ? [scenario.name] : [];
  const count = scenarios.length * draft.seeds.length * draft.attempts;
  const tooMany = Boolean(limits && count > limits.maxBatch);
  const set = (patch: Partial<Draft>) => onDraft({ ...draft, ...patch });

  async function start() {
    setBusy(true);
    setError(null);
    try {
      // a value kept from another code version may not exist in this one
      const known = version?.params ?? {};
      const params = Object.fromEntries(Object.entries(draft.params)
        .map(([node, kv]) => [node, Object.fromEntries(Object.entries(kv).filter(([k]) => known[node]?.some((p) => p.name === k)))]));
      onStarted(await api.start({ code: draft.code, scenarios, seeds: draft.seeds, params, attempts: Array.from({ length: draft.attempts }, (_, i) => i + 1) }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!versions.length) return <Empty>กำลังอ่าน scenario และพารามิเตอร์จากโค้ดหุ่น…</Empty>;
  return (
    <div className="flex h-full min-h-0 divide-x divide-line">
      <div className="flex w-[330px] shrink-0 flex-col">
        <div className="flex min-h-0 flex-1 flex-col gap-2.5 overflow-auto p-3">
          <label className="grid gap-1 text-xs text-muted">Scenario
            <select className="field" value={draft.scenario} onChange={(e) => set({ scenario: e.target.value })}>
              <option value={ALL}>ทุก scenario ({version?.scenarios?.length ?? 0} ฉาก) เหมือนชุด CI</option>
              {version?.scenarios?.map((s) => <option key={s.name}>{s.name}</option>)}
            </select>
          </label>
          {scenario && <p className="m-0 text-xs text-muted">{scenario.doc} ({scenario.duration_s} s)</p>}
          {every && <p className="m-0 text-xs text-muted">ทุกฉากของโค้ดรุ่นนี้ รวม fast_side_step_left ที่เกณฑ์ของโปรเจกต์ไม่นับ</p>}
          <label className="grid gap-1 text-xs text-muted">โค้ดหุ่น
            <select className="field" value={draft.code} onChange={(e) => set({ code: e.target.value })}>
              {versions.map((v) => <option key={v.id} value={v.id} disabled={!v.available}>{v.label}{v.available ? '' : ' (อ่านไม่ได้)'}</option>)}
            </select>
          </label>
          <div className="grid gap-1 text-xs text-muted">Seed
            <div className="flex gap-1">
              <button
                aria-pressed={draft.seeds.length === SEEDS.length}
                className={cx('h-7 rounded border px-1.5 whitespace-nowrap', draft.seeds.length === SEEDS.length ? 'border-accent bg-accent/20 text-text' : 'border-line hover:border-muted')}
                onClick={() => set({ seeds: draft.seeds.length === SEEDS.length ? [1] : SEEDS })}
              >
                0–4
              </button>
              {SEEDS.map((s) => {
                const on = draft.seeds.includes(s);
                return (
                  <button
                    key={s}
                    aria-pressed={on}
                    className={cx('num size-7 rounded border', on ? 'border-accent bg-accent/20 text-text' : 'border-line hover:border-muted')}
                    onClick={() => set({ seeds: on ? draft.seeds.filter((x) => x !== s) : [...draft.seeds, s].sort() })}
                  >
                    {s}
                  </button>
                );
              })}
              <label className="ml-auto flex items-center gap-1.5" title="แต่ละรอบใช้จังหวะข้อความต่างกัน เหมือนรัน CI ซ้ำ เลขรอบเดิมให้ผลเดิมเสมอ">จำนวนรอบ
                <select className="field" value={draft.attempts} onChange={(e) => set({ attempts: Number(e.target.value) })}>
                  {[1, 2, 3, 5].map((n) => <option key={n}>{n}</option>)}
                </select>
              </label>
            </div>
          </div>
          <p className="m-0 text-xs text-muted">ใช้โค้ดหุ่นตัวจริงกับตัวแทน ROS 2 ในเครื่อง ไม่ได้ต่อกับหุ่น ผลทางการยังต้องยืนยันด้วย CI</p>
          {limits && <p className="m-0 text-xs text-muted">เครื่องนี้รันพร้อมกันทีละ {limits.parallel} รัน (ตั้งได้ด้วย TWIN_STUDIO_JOBS)</p>}
        </div>
        <div className="grid shrink-0 gap-1.5 border-t border-line px-3 py-2">
          {error && <p role="alert" className="m-0 text-xs text-critical">{error}</p>}
          {tooMany && <p role="alert" className="m-0 text-xs text-critical">ครั้งละไม่เกิน {limits!.maxBatch} รัน ลดจำนวนรอบหรือ seed ลง</p>}
          <button className="btn-main" disabled={busy || !count || tooMany} onClick={start}>
            <Play size={15} fill="currentColor" /> รัน {count} ครั้งบนเครื่องนี้
          </button>
        </div>
      </div>
      <ParamEditor specs={version?.params ?? {}} params={draft.params} onChange={(params) => set({ params })} />
      <JobList jobs={jobs} onOpen={onOpen} onShow={onShow} />
    </div>
  );
}

function ParamEditor({ specs, params, onChange }: { specs: Record<string, ParamSpec[]>; params: Params; onChange: (p: Params) => void }) {
  const [query, setQuery] = useState('');
  const changed = Object.values(params).reduce((n, kv) => n + Object.keys(kv).length, 0);
  const list = useMemo(() => {
    const q = query.trim().toLowerCase();
    return Object.entries(specs).flatMap(([node, ps]) => ps.map((p) => ({ node, p }))).filter(({ node, p }) =>
      q ? `${node} ${p.name}`.toLowerCase().includes(q) : OFTEN.includes(p.name) || params[node]?.[p.name] !== undefined);
  }, [specs, query, params]);
  const put = (node: string, p: ParamSpec, value: number | boolean | string | undefined) => {
    const kv = { ...params[node] };
    if (value === undefined || value === p.default) delete kv[p.name];
    else kv[p.name] = value;
    const next = { ...params, [node]: kv };
    if (!Object.keys(kv).length) delete next[node];
    onChange(next);
  };
  return (
    <div className="flex min-w-0 flex-1 flex-col">
      <div className="flex h-10 shrink-0 items-center gap-2 px-3">
        <input className="field min-w-0 flex-1" type="search" placeholder="ค้นหาพารามิเตอร์ของ node ทั้งหมด" value={query} onChange={(e) => setQuery(e.target.value)} />
        <button className="btn" disabled={!changed} onClick={() => onChange({})}><RotateCcw size={13} /> คืนค่าเดิม{changed ? ` (${changed})` : ''}</button>
      </div>
      <div className="min-h-0 flex-1 overflow-auto px-3 pb-2">
        {list.map(({ node, p }) => {
          const value = params[node]?.[p.name] ?? p.default;
          const touched = params[node]?.[p.name] !== undefined;
          const id = `${node}.${p.name}`;
          return (
            <div key={id} className="flex min-h-8 items-center gap-2 border-b border-line/50 py-0.5">
              <label htmlFor={id} className="min-w-0 flex-1 truncate font-mono text-xs" title={id}>{p.name} <span className="text-muted">{node}</span></label>
              {touched && <span className="num text-muted">เดิม {String(p.default)}</span>}
              {p.type === 'bool' ? (
                <input id={id} type="checkbox" checked={Boolean(value)} onChange={(e) => put(node, p, e.target.checked)} />
              ) : (
                <input
                  id={id}
                  key={`${id}${touched}`}
                  className={cx('field num w-24 text-right', touched && 'border-accent')}
                  type={p.type === 'str' ? 'text' : 'number'}
                  step={p.type === 'int' ? 1 : 'any'}
                  defaultValue={String(value)}
                  onBlur={(e) => {
                    const text = e.target.value.trim();
                    const n = Number(text);
                    const ok = text !== '' && (p.type === 'str' || (p.type === 'int' ? Number.isInteger(n) : Number.isFinite(n)));
                    put(node, p, ok ? (p.type === 'str' ? text : n) : undefined);
                    if (!ok) e.target.value = String(p.default);
                  }}
                  onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
                />
              )}
            </div>
          );
        })}
        {!list.length && <p className="text-xs text-muted">ไม่พบพารามิเตอร์ชื่อนี้ในโค้ดรุ่นที่เลือก</p>}
      </div>
    </div>
  );
}

/** From the first run starting to the last one ending, once every run of the batch has ended. */
export function batchSeconds(batch: Job[]): number | null {
  if (!batch.length || batch.some((j) => j.status === 'queued' || j.status === 'running' || !j.startedAt || !j.endedAt)) return null;
  return (Math.max(...batch.map((j) => j.endedAt!)) - Math.min(...batch.map((j) => j.startedAt!))) / 1000;
}

const STATUS: Record<Job['status'], string> = { queued: 'รอคิว', running: 'กำลังรัน', done: 'เสร็จ', failed: 'รันไม่สำเร็จ', cancelled: 'ยกเลิกแล้ว' };

function JobList({ jobs, onOpen, onShow }: { jobs: Job[]; onOpen: Props['onOpen']; onShow: Props['onShow'] }) {
  if (!jobs.length) return <div className="w-[400px] shrink-0"><Empty>รันที่เริ่มจากหน้านี้จะแสดงสถานะตรงนี้</Empty></div>;
  const done = jobs.filter((j) => j.status === 'done');
  const ids = [...new Set(jobs.filter((j) => j.status !== 'cancelled').map((j) => j.planned))];
  const running = jobs.filter((j) => j.status === 'running').length;
  const last = jobs.length ? jobs.filter((j) => j.batch === jobs[jobs.length - 1].batch) : [];
  const took = batchSeconds(last);
  return (
    <div className="flex w-[400px] shrink-0 flex-col">
      <div className="flex h-10 shrink-0 items-center gap-1.5 px-3 text-xs text-muted">
        <span className="min-w-0 flex-1 truncate" title={took === null ? undefined : `ชุดล่าสุด ${last.length} รัน ใช้เวลา ${took.toFixed(0)} วินาทีบนเครื่องนี้`}>
          เสร็จ {done.length}/{jobs.length} · ผ่าน {done.filter((j) => j.passed).length}{running ? ` · กำลังรัน ${running}` : ''}{took !== null && ` · ชุดล่าสุด ${took.toFixed(0)} วินาที`}
        </span>
        {ids.length > 1 && <>
          <button className="btn" title="ดูรันจากหน้านี้ทั้งหมดในทุ่ง 3 มิติ รันที่ยังไม่เสร็จจะขึ้นมาเมื่อเสร็จ" onClick={() => onShow(ids, 'field')}><Trees size={13} /> ทุ่ง</button>
          <button className="btn" title="ดูรันจากหน้านี้ทั้งหมดในตาราง" onClick={() => onShow(ids, 'grid')}><LayoutGrid size={13} /> ตาราง ({ids.length})</button>
        </>}
      </div>
      <div className="min-h-0 flex-1 overflow-auto">
        {[...jobs].reverse().map((j) => (
          <div key={j.id} className="border-t border-line/50 px-3 py-1">
            <div className="flex min-h-6 items-center gap-2">
              <span className="min-w-0 flex-1 truncate font-mono text-xs" title={j.name}>{j.scenario} s{j.seed} #{j.attempt} <span className="text-muted">{j.code}{paramText(j.params) && ` · ${paramText(j.params)}`}</span></span>
              {j.status === 'done' ? <span className="text-xs"><Verdict passed={Boolean(j.passed)} /></span> : <span className={cx('text-xs', j.status === 'failed' ? 'text-critical' : 'text-muted')}>{STATUS[j.status]}</span>}
              {j.runId && (['A', 'B'] as const).map((s) => (
                <button key={s} className="opacity-70 hover:opacity-100" title={s === 'A' ? 'เปิดเป็นรันหลัก' : 'เทียบกับรันหลัก'} onClick={() => onOpen(s, j.runId!)}><Slot slot={s} /></button>
              ))}
              {(j.status === 'queued' || j.status === 'running') && <button className="icon-btn size-6" title="ยกเลิก" onClick={() => void api.cancel(j.id)}><Square size={12} /></button>}
            </div>
            {j.status === 'running' && <div className="h-1 overflow-hidden rounded bg-raised"><div className="h-full bg-accent" style={{ width: `${j.progress * 100}%` }} /></div>}
            {j.error && <p className="m-0 font-mono text-[11px] whitespace-pre-wrap text-critical">{j.error}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
