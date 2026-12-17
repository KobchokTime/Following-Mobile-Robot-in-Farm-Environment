import { Box, Grid2x2, Home, LayoutGrid, PictureInPicture2, Rotate3d, Trees, Video, X } from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Group, Panel, Separator } from 'react-resizable-panels';
import { cx, Empty, Slot, SourceChip } from './components/common';
import { ExperimentPanel, type Draft } from './components/ExperimentPanel';
import { FieldView } from './components/FieldView';
import { GridToolbar, GridView } from './components/GridView';
import { LogPanel } from './components/LogPanel';
import { PlotsPanel } from './components/PlotsPanel';
import { PropertyPanel } from './components/PropertyPanel';
import { ResultsPanel } from './components/ResultsPanel';
import { RunsPanel } from './components/RunsPanel';
import { StageTree } from './components/StageTree';
import { SummaryPanel } from './components/SummaryPanel';
import { Timeline } from './components/Timeline';
import { Viewport } from './components/Viewport';
import { api } from './lib/api';
import { buildRun, runLabel, type Run } from './lib/derive';
import { arrange, MAX_FIELD, NO_FILTER, withPlanned, type GridFilter, type TileSize } from './lib/grid';
import { playback } from './lib/playback';
import type { CameraMode, ObjectId, TwinScene } from './scene/TwinScene';
import type { Job, RunSummary, Version } from './types';

const TABS = { runs: 'รันทั้งหมด', summary: 'สรุปผล', experiment: 'ทดลอง', results: 'ผล', plots: 'กราฟ', log: 'Log' } as const;
type Tab = keyof typeof TABS;
const MODES: [CameraMode, string, typeof Box][] = [['orbit', 'หมุนอิสระ', Box], ['follow', 'ตามหุ่น', Video], ['top', 'มองจากบน', Grid2x2]];
const FIRST_RUN = 'recorded/blind_corner_s1_attempt1';
type View = '3d' | 'grid' | 'field';
const VIEWS = [['3d', 'ฉาก 3 มิติ', Rotate3d], ['grid', 'ตารางหลายรัน', LayoutGrid], ['field', 'ทุ่งหลายรัน', Trees]] as const;

const start = new URLSearchParams(location.search);
const startGrid: GridFilter = {
  scenario: start.get('scenario') ?? '',
  code: start.get('code') ?? '',
  source: (['recorded', 'local'].includes(start.get('source') ?? '') ? start.get('source') : '') as GridFilter['source'],
  result: (['pass', 'fail'].includes(start.get('result') ?? '') ? start.get('result') : '') as GridFilter['result'],
  ids: null,
};

export function App() {
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [versions, setVersions] = useState<Version[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [idA, setIdA] = useState<string | null>(start.get('a') ?? FIRST_RUN);
  const [idB, setIdB] = useState<string | null>(start.get('b'));
  const [a, setA] = useState<Run | null>(null);
  const [b, setB] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>((start.get('tab') as Tab) in TABS ? (start.get('tab') as Tab) : 'plots');
  const [selected, setSelected] = useState<ObjectId | null>('person:target');
  const [hidden, setHidden] = useState<Set<ObjectId>>(new Set());
  const [mode, setMode] = useState<CameraMode>('orbit');
  const [homeKey, setHomeKey] = useState(0);
  const [inset, setInset] = useState(true);
  const [view, setView] = useState<View>(VIEWS.some(([v]) => v === start.get('view')) ? (start.get('view') as View) : '3d');
  const [grid, setGrid] = useState<GridFilter>(startGrid);
  const [tileSize, setTileSize] = useState<TileSize>('s');
  const [draft, setDraft] = useState<Draft>({ code: 'r12', scenario: 'blind_corner', seeds: [1], attempts: 1, params: {} });
  const peers = useRef<Set<TwinScene>>(new Set());
  const waiting = useRef<Set<number>>(new Set()); // jobs started here whose result has not been shown yet
  const batch = useRef(0);

  const fail = (e: unknown) => setError((e as Error).message);
  const refreshRuns = useCallback(() => api.runs().then(setRuns).catch(fail), []);

  useEffect(() => {
    void refreshRuns();
    api.versions().then((v) => setVersions(v.versions)).catch(fail);
    api.jobs().then(setJobs).catch(fail);
  }, [refreshRuns]);

  const load = (id: string | null, put: (r: Run | null) => void) => {
    if (!id) return put(null);
    let current = true;
    api.run(id).then((file) => current && put(buildRun(file))).catch((e) => {
      if (!current) return;
      put(null);
      fail(e);
    });
    return () => void (current = false);
  };
  useEffect(() => load(idA, setA), [idA]);
  useEffect(() => load(idB, setB), [idB]);

  const open = useCallback((slot: 'A' | 'B', id: string | null) => {
    setError(null);
    if (slot === 'A') {
      setIdA(id);
      setIdB((other) => (other === id ? null : other));
    } else setIdB(id);
  }, []);

  // a tile opens its run in the 3D view; Shift opens it as B, next to the main run
  const openTile = useCallback((slot: 'A' | 'B', id: string) => {
    open(slot, id);
    setView('3d');
  }, [open]);
  const showMany = useCallback((ids: string[], where: 'grid' | 'field') => {
    setGrid({ ...NO_FILTER, ids });
    setView(where);
  }, []);
  // runs a job is still making have their place from the start, in the grid and in the field
  const labels = useMemo(() => new Map(versions.map((v) => [v.id, v.label])), [versions]);
  const everything = useMemo(() => withPlanned(runs, jobs, labels), [runs, jobs, labels]);
  const latestJob = useMemo(() => new Map(jobs.map((j) => [j.planned, j])), [jobs]);
  const arranged = useMemo(() => arrange(everything, grid, view === 'field' ? MAX_FIELD : undefined), [everything, grid, view]);

  // ------------------------------------------------------------ clock
  useEffect(() => {
    if (a && view === '3d') playback.setDuration(Math.max(a.duration, b?.duration ?? 0));
  }, [a, b, view]);
  const seeked = useRef(false);
  useEffect(() => {
    if (!a || seeked.current) return;
    seeked.current = true;
    if (start.has('t')) playback.seek(Number(start.get('t')) || 0);
  }, [a]);
  useEffect(() => {
    const write = () => {
      if (playback.playing) return;
      const q = new URLSearchParams();
      if (idA) q.set('a', idA);
      if (idB) q.set('b', idB);
      q.set('tab', tab);
      if (view !== '3d') {
        q.set('view', view);
        for (const k of ['scenario', 'code', 'source', 'result'] as const) if (grid[k]) q.set(k, grid[k]);
      }
      q.set('t', playback.t.toFixed(1));
      history.replaceState(null, '', `?${q.toString().replaceAll('%2F', '/')}`);
    };
    let timer = 0;
    const later = () => {
      clearTimeout(timer);
      timer = window.setTimeout(write, 250);
    };
    later();
    const stop = playback.subscribe(later);
    return () => {
      stop();
      clearTimeout(timer);
    };
  }, [idA, idB, tab, view, grid]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (e.ctrlKey || e.metaKey || e.altKey || /^(INPUT|SELECT|TEXTAREA)$/.test(el.tagName)) return;
      if (e.key === ' ' && el.tagName !== 'BUTTON') playback.toggle();
      else if (e.key === 'ArrowRight') playback.step(e.shiftKey ? 10 : 1);
      else if (e.key === 'ArrowLeft') playback.step(e.shiftKey ? -10 : -1);
      else if (e.key === 'Home') playback.seek(0);
      else if (e.key === 'End') playback.seek(playback.duration);
      else return;
      e.preventDefault();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  // ------------------------------------------------------------ jobs
  const active = jobs.some((j) => j.status === 'queued' || j.status === 'running');
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => api.jobs().then(setJobs).catch(fail), 500);
    return () => clearInterval(timer);
  }, [active]);
  const finished = jobs.filter((j) => j.status === 'done').length;
  useEffect(() => {
    if (finished) void refreshRuns();
  }, [finished, refreshRuns]);
  useEffect(() => {
    const mine = jobs.filter((j) => waiting.current.has(j.id));
    if (!mine.length || mine.some((j) => j.status === 'queued' || j.status === 'running')) return;
    waiting.current.clear();
    // one run: show it straight away, as pressing Play in a simulator does
    if (batch.current === 1 && mine[0].runId && view === '3d') {
      open('A', mine[0].runId);
      playback.seek(0);
      playback.play();
    }
  }, [jobs, open, view]);

  const shown = useMemo(() => (a ? (b ? [a, b] : [a]) : []), [a, b]);
  return (
    <div className="flex h-full min-w-[1080px] flex-col">
      <header className="flex h-11 shrink-0 items-center gap-3 border-b border-line bg-panel px-3">
        <h1 className="m-0 text-[15px] font-semibold whitespace-nowrap">Twin Studio</h1>
        <RunPicker slot="A" value={idA} runs={runs} onChange={(id) => open('A', id)} />
        <RunPicker slot="B" value={idB} runs={runs} onChange={(id) => open('B', id)} />
        {idB && <button className="icon-btn" title="เลิกเทียบ" onClick={() => open('B', null)}><X size={15} /></button>}
        <span className="flex-1" />
        <span className="rounded border border-amber/60 px-2 py-0.5 text-xs whitespace-nowrap">ข้อมูลจำลองทั้งหมด · ไม่ได้ต่อกับหุ่นจริง</span>
      </header>
      {error && (
        <div role="alert" className="flex items-center gap-3 border-b border-critical/60 bg-critical/15 px-3 py-1.5 text-xs">
          <span className="flex-1">{error}</span>
          <button className="icon-btn size-6" title="ปิด" onClick={() => setError(null)}><X size={14} /></button>
        </div>
      )}
      <Group orientation="vertical" className="min-h-0 flex-1">
        <Panel defaultSize="58" minSize="25">
          <Group orientation="horizontal">
            <Panel minSize="40">
              <div className="flex h-full flex-col">
                <div className="flex h-8 shrink-0 items-center gap-1 border-b border-line bg-panel px-2">
                  <div role="group" aria-label="มุมมอง" className="mr-1 flex rounded border border-line">
                    {VIEWS.map(([v, label, Icon]) => (
                      <button key={v} aria-pressed={view === v} className={cx('inline-flex h-6 items-center gap-1.5 px-2 text-xs whitespace-nowrap', view === v ? 'bg-accent/20' : 'text-muted hover:text-text')} onClick={() => setView(v)}>
                        <Icon size={13} /> {label}
                      </button>
                    ))}
                  </div>
                  {view !== '3d' ? (
                    <GridToolbar
                      runs={everything}
                      filter={grid}
                      onFilter={setGrid}
                      size={view === 'grid' ? tileSize : null}
                      onSize={setTileSize}
                    />
                  ) : <>
                  {MODES.map(([m, label, Icon]) => (
                    <button key={m} aria-pressed={mode === m} className={cx('inline-flex h-6 items-center gap-1.5 rounded px-2 text-xs whitespace-nowrap', mode === m ? 'bg-accent/20' : 'text-muted hover:text-text')} onClick={() => setMode(m)}>
                      <Icon size={13} /> {label}
                    </button>
                  ))}
                  <button className="icon-btn size-6" title="จัดมุมมองใหม่" onClick={() => setHomeKey(homeKey + 1)}><Home size={14} /></button>
                  <span className="flex-1 truncate px-2 text-[11px] text-muted">ลากซ้ายหมุน · ลากขวาเลื่อน · ล้อเมาส์ซูม · คลิกเลือกวัตถุ</span>
                  <button aria-pressed={inset} className={cx('inline-flex h-6 items-center gap-1.5 rounded px-2 text-xs whitespace-nowrap', inset ? 'bg-accent/20' : 'text-muted hover:text-text')} onClick={() => setInset(!inset)}>
                    <PictureInPicture2 size={13} /> กล้องหุ่น
                  </button>
                  </>}
                </div>
                {view === 'grid' ? (
                  <div className="min-h-0 flex-1">
                    <GridView runs={everything} groups={arranged.groups} matched={arranged.matched} jobs={latestJob} size={tileSize} a={idA} b={idB} onOpen={openTile} />
                  </div>
                ) : view === 'field' ? (
                  <div className="min-h-0 flex-1">
                    <FieldView runs={everything} groups={arranged.groups} matched={arranged.matched} jobs={latestJob} a={idA} b={idB} onOpen={openTile} />
                  </div>
                ) : (
                <div className="flex min-h-0 flex-1 divide-x-2 divide-line">
                  {shown.length ? shown.map((r, k) => (
                    <div key={r.id} className="@container flex min-w-0 flex-1">
                      <Viewport run={r} slot={k ? 'B' : 'A'} compare={shown.length > 1} selected={selected} onSelect={setSelected} hidden={hidden} mode={mode} homeKey={homeKey} inset={inset} peers={peers} />
                    </div>
                  )) : <div className="flex-1"><Empty>{idA && !error ? 'กำลังเปิดรัน…' : 'เลือกรันจากแท็บ “รันทั้งหมด” ด้านล่าง'}</Empty></div>}
                </div>
                )}
              </div>
            </Panel>
            <Separator className="w-[3px] bg-line hover:bg-accent" />
            <Panel defaultSize="23" minSize="16">
              {a ? (
                <Group orientation="vertical">
                  <Panel defaultSize="42" minSize="15"><StageTree run={a} selected={selected} onSelect={setSelected} hidden={hidden} onHidden={setHidden} /></Panel>
                  <Separator className="h-[3px] bg-line hover:bg-accent" />
                  <Panel minSize="20"><PropertyPanel run={a} other={b} selected={selected} /></Panel>
                </Group>
              ) : <div className="h-full bg-panel" />}
            </Panel>
          </Group>
        </Panel>
        <Separator className="h-[3px] bg-line hover:bg-accent" />
        <Panel minSize="20">
          <div className="flex h-full flex-col bg-panel">
            {view !== '3d' ? <Timeline runs={[]} /> : shown.length > 0 && <Timeline runs={shown} />}
            <div role="tablist" className="flex h-8 shrink-0 items-stretch gap-1 border-b border-line px-2">
              {(Object.keys(TABS) as Tab[]).map((k) => (
                <button key={k} role="tab" aria-selected={tab === k} className={cx('border-b-2 px-3 text-xs whitespace-nowrap', tab === k ? 'border-accent' : 'border-transparent text-muted hover:text-text')} onClick={() => setTab(k)}>
                  {TABS[k]}{k === 'experiment' && active && ' · กำลังรัน'}
                </button>
              ))}
            </div>
            <div role="tabpanel" className="min-h-0 flex-1">
              {tab === 'runs' && <RunsPanel runs={runs} a={idA} b={idB} onOpen={open} />}
              {tab === 'summary' && <SummaryPanel runs={everything} versions={versions} onShow={showMany} />}
              {tab === 'experiment' && (
                <ExperimentPanel
                  versions={versions}
                  draft={draft}
                  onDraft={setDraft}
                  jobs={jobs}
                  onOpen={open}
                  onShow={showMany}
                  onStarted={(list) => {
                    waiting.current = new Set(list.map((j) => j.id));
                    batch.current = list.length;
                    setJobs((old) => [...old, ...list]);
                    // many runs: watch them appear in the field as each one finishes
                    if (list.length > 1 && view !== 'grid') showMany(list.map((j) => j.planned), 'field');
                    else if (list.length > 1) showMany(list.map((j) => j.planned), 'grid');
                  }}
                />
              )}
              {a && tab === 'results' && <ResultsPanel a={a} b={b} />}
              {a && tab === 'plots' && <PlotsPanel a={a} b={b} />}
              {a && tab === 'log' && <LogPanel a={a} b={b} />}
            </div>
          </div>
        </Panel>
      </Group>
    </div>
  );
}

function RunPicker({ slot, value, runs, onChange }: { slot: 'A' | 'B'; value: string | null; runs: RunSummary[]; onChange: (id: string | null) => void }) {
  const current = runs.find((r) => r.id === value);
  return (
    <label className="flex min-w-0 items-center gap-1.5">
      <Slot slot={slot} />
      <select className="field max-w-[300px] font-mono text-xs" aria-label={slot === 'A' ? 'รันหลัก' : 'รันที่นำมาเทียบ'} value={value ?? ''} onChange={(e) => onChange(e.target.value || null)}>
        {slot === 'B' && <option value="">เทียบกับรันอื่น…</option>}
        {value && !current && <option value={value}>{value}</option>}
        {runs.map((r) => <option key={r.id} value={r.id}>{runLabel(r)} · {r.code.id}{Object.keys(r.params).length ? ' · ปรับค่า' : ''}</option>)}
      </select>
      {current && <SourceChip source={current.source} />}
    </label>
  );
}
