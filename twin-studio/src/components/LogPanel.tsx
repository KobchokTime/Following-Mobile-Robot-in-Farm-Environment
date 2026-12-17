import { useEffect, useMemo, useRef, useState } from 'react';
import type { LogLine, Run } from '../lib/derive';
import { playback, usePlayback } from '../lib/playback';
import { cx, Empty, Slot } from './common';
import { eventLook } from './Timeline';

export function LogPanel({ a, b }: { a: Run; b: Run | null }) {
  const [routine, setRoutine] = useState(true);
  const [node, setNode] = useState('');
  const [follow, setFollow] = useState(true);
  const nodes = [...new Set([a, b].flatMap((r) => (r ? Object.keys(r.logs) : [])))];
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-8 shrink-0 items-center gap-4 px-3 text-xs">
        <label className="flex items-center gap-1.5">node
          <select className="field py-0" value={node} onChange={(e) => setNode(e.target.value)}>
            <option value="">ทั้งหมด</option>
            {nodes.map((n) => <option key={n}>{n}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-1.5"><input type="checkbox" checked={!routine} onChange={(e) => setRoutine(!e.target.checked)} /> เฉพาะเหตุการณ์สำคัญ</label>
        <label className="flex items-center gap-1.5"><input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} /> เลื่อนตามเวลา</label>
        <span className="flex-1 truncate text-muted">คลิกบรรทัดเพื่อไปที่เวลานั้น</span>
      </div>
      <div className="flex min-h-0 flex-1 divide-x divide-line border-t border-line">
        {[a, b].map((r, k) => r && <Lines key={r.id} run={r} slot={b ? (k ? 'B' : 'A') : null} node={node} routine={routine} follow={follow} />)}
      </div>
    </div>
  );
}

function Lines({ run, slot, node, routine, follow }: { run: Run; slot: 'A' | 'B' | null; node: string; routine: boolean; follow: boolean }) {
  const list = useMemo(() => run.log.filter((l) => (!node || l.node === node) && (routine || !l.routine)), [run, node, routine]);
  // the last line written at or before the current time
  const now = usePlayback((p) => {
    let i = -1;
    while (i + 1 < list.length && (list[i + 1].t ?? Infinity) <= p.t + 1e-6) i++;
    return i;
  });
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = box.current;
    const row = el?.querySelector<HTMLElement>(`[data-i="${now}"]`);
    if (follow && el && row) el.scrollTop = row.offsetTop - el.clientHeight / 2;
  }, [now, follow, list]);
  if (!list.length) return <Empty>ไม่มีบรรทัดที่ตรงกับตัวกรองนี้</Empty>;
  return (
    <div ref={box} className="relative min-w-0 flex-1 overflow-auto py-1 font-mono text-xs">
      {slot && <div className="sticky top-0 z-10 flex items-center gap-2 bg-panel px-3 pb-1"><Slot slot={slot} /> {run.label}</div>}
      {list.map((l, i) => <Line key={l.key} line={l} index={i} current={i === now} future={i > now} />)}
    </div>
  );
}

function Line({ line: l, index, current, future }: { line: LogLine; index: number; current: boolean; future: boolean }) {
  return (
    <div
      data-i={index}
      className={cx('flex gap-3 px-3 leading-[19px] hover:bg-raised', l.t !== null && 'cursor-pointer', current && 'bg-accent/20', future && !current && 'text-muted')}
      title={l.tag ? eventLook(l).label : undefined}
      onClick={() => {
        if (l.t === null) return;
        playback.pause();
        playback.seek(l.t);
      }}
    >
      <span className="w-12 shrink-0 text-right tabular-nums">{l.t === null ? '' : l.t.toFixed(2).replace('-', '−')}</span>
      <span className="w-28 shrink-0 truncate text-muted">{l.node}</span>
      <span className={cx('whitespace-pre-wrap [overflow-wrap:anywhere]', !l.routine && 'font-semibold')}>{l.text}</span>
    </div>
  );
}
