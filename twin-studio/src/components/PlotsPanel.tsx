import { Table2, TrendingUp } from 'lucide-react';
import { useLayoutEffect, useMemo, useRef, useState, type PointerEvent } from 'react';
import { CAMERA_HALF_DEG, fmt, indexAt, type Run } from '../lib/derive';
import { playback, usePlayback } from '../lib/playback';
import { Slot } from './common';

interface Series {
  name: string;
  color: string;
  times: number[];
  values: number[];
}

interface Chart {
  title: string;
  unit: string;
  digits: number;
  series: Series[];
  limits?: { y: number; label: string }[];
}

const A = 'var(--color-a)';
const B = 'var(--color-b)';
const ACTUAL = 'var(--color-actual)';

function charts(a: Run, b: Run | null): Chart[] {
  const pair = (key: keyof Run['series']): Series[] => [
    { name: 'A', color: A, times: a.times, values: a.series[key] },
    ...(b ? [{ name: 'B', color: B, times: b.times, values: b.series[key] }] : []),
  ];
  // one run: command against what the wheels did; two runs: command against command
  const command = (cmd: 'cmdV' | 'cmdW', real: 'v' | 'w'): Series[] => b ? pair(cmd) : [
    { name: 'คำสั่ง', color: A, times: a.times, values: a.series[cmd] },
    { name: 'ความเร็วจริง', color: ACTUAL, times: a.times, values: a.series[real] },
  ];
  return [
    { title: 'มุมของเป้า', unit: '°', digits: 1, series: pair('bearing'), limits: [{ y: CAMERA_HALF_DEG, label: 'ขอบกล้อง +35' }, { y: -CAMERA_HALF_DEG, label: '−35' }] },
    { title: 'ระยะถึงเป้า', unit: ' m', digits: 2, series: pair('range') },
    { title: b ? 'คำสั่งเดินหน้า linear.x' : 'เดินหน้า linear.x', unit: ' m/s', digits: 2, series: command('cmdV', 'v') },
    { title: b ? 'คำสั่งเลี้ยว angular.z' : 'เลี้ยว angular.z', unit: ' rad/s', digits: 2, series: command('cmdW', 'w') },
  ];
}

export function PlotsPanel({ a, b }: { a: Run; b: Run | null }) {
  const [table, setTable] = useState(false);
  const [hover, setHover] = useState<number | null>(null);
  const list = useMemo(() => charts(a, b), [a, b]);
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-8 shrink-0 items-center gap-4 px-3 text-xs">
        {b ? (
          <>
            <span className="inline-flex items-center gap-1.5"><Slot slot="A" /> {a.label}</span>
            <span className="inline-flex items-center gap-1.5"><Slot slot="B" /> {b.label}</span>
          </>
        ) : (
          <>
            <Key color={A}>มุม ระยะ และคำสั่ง</Key>
            <Key color={ACTUAL}>ความเร็วจริงของล้อ</Key>
          </>
        )}
        <span className="flex-1 truncate text-muted">คลิกหรือลากบนกราฟเพื่อเลื่อนเวลา</span>
        <button className="btn" onClick={() => setTable(!table)}>
          {table ? <TrendingUp size={13} /> : <Table2 size={13} />} {table ? 'ดูกราฟ' : 'ดูตาราง'}
        </button>
      </div>
      {table ? <ValueTable a={a} b={b} /> : (
        <div className="@container min-h-0 flex-1 overflow-auto px-3 pb-2">
          <div className="grid h-full min-h-[150px] grid-cols-4 gap-x-5 gap-y-2 @max-[900px]:h-auto @max-[900px]:grid-cols-2 @max-[900px]:[&>*]:h-[150px]">
            {list.map((c) => <TimeChart key={c.title} chart={c} hover={hover} onHover={setHover} />)}
          </div>
        </div>
      )}
    </div>
  );
}

function Key({ color, children }: { color: string; children: string }) {
  return <span className="inline-flex items-center gap-1.5"><span className="h-0.5 w-4 rounded" style={{ background: color }} />{children}</span>;
}

function niceTicks(lo: number, hi: number, count: number): number[] {
  const raw = (hi - lo) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw)!;
  const out: number[] = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + 1e-9; v += step) out.push(Math.abs(v) < 1e-12 ? 0 : v);
  return out;
}

const PAD = { left: 34, right: 10, top: 6, bottom: 18 };

function TimeChart({ chart, hover, onHover }: { chart: Chart; hover: number | null; onHover: (t: number | null) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 300, h: 140 });
  const [inside, setInside] = useState(false);
  useLayoutEffect(() => {
    const o = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }));
    o.observe(box.current!);
    return () => o.disconnect();
  }, []);

  const duration = Math.max(...chart.series.map((s) => s.times[s.times.length - 1]));
  const plot = useMemo(() => {
    const all = [...chart.series.flatMap((s) => s.values), ...(chart.limits?.map((l) => l.y) ?? []), 0];
    let [lo, hi] = [Math.min(...all), Math.max(...all)];
    const room = (hi - lo || 1) * 0.06;
    [lo, hi] = [lo < 0 ? lo - room : lo, hi + room];
    const iw = Math.max(10, size.w - PAD.left - PAD.right);
    const ih = Math.max(10, size.h - PAD.top - PAD.bottom);
    const x = (t: number) => PAD.left + (t / duration) * iw;
    const y = (v: number) => PAD.top + (1 - (v - lo) / (hi - lo)) * ih;
    return {
      x, y, iw, ih, ticks: niceTicks(lo, hi, ih > 110 ? 4 : 3),
      paths: chart.series.map((s) => s.values.map((v, i) => `${i ? 'L' : 'M'}${x(s.times[i]).toFixed(1)} ${y(v).toFixed(1)}`).join('')),
    };
  }, [chart, size, duration]);

  const timeAt = (e: PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const t = ((e.clientX - r.left - PAD.left) / plot.iw) * duration;
    return Math.round(Math.min(duration, Math.max(0, t)) * 10) / 10;
  };
  const shown = hover;
  const value = (s: Series, t: number) => s.values[indexAt(s.times, t)];

  return (
    <figure className="m-0 flex min-h-0 min-w-0 flex-col">
      <figcaption className="text-xs">{chart.title} <span className="text-muted">({chart.unit.trim()})</span></figcaption>
      <div ref={box} className="relative min-h-0 flex-1">
        <svg
          width={size.w}
          height={size.h}
          className="absolute inset-0 cursor-crosshair touch-none"
          role="img"
          aria-label={`กราฟ${chart.title}ตามเวลา`}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId);
            playback.pause();
            playback.seek(timeAt(e));
          }}
          onPointerMove={(e) => {
            setInside(true);
            onHover(timeAt(e));
            if (e.buttons) playback.seek(timeAt(e));
          }}
          onPointerLeave={() => {
            setInside(false);
            onHover(null);
          }}
        >
          {plot.ticks.map((v) => (
            <g key={v}>
              <line x1={PAD.left} x2={PAD.left + plot.iw} y1={plot.y(v)} y2={plot.y(v)} stroke={v === 0 ? '#4a635d' : '#20322e'} />
              <text x={PAD.left - 5} y={plot.y(v) + 3.5} textAnchor="end" className="num fill-muted text-[10px]">{String(Number(v.toFixed(2))).replace('-', '−')}</text>
            </g>
          ))}
          {niceTicks(0, duration, Math.max(2, Math.floor(plot.iw / 50))).map((t) => (
            <text key={t} x={plot.x(t)} y={size.h - 4} textAnchor="middle" className="num fill-muted text-[10px]">{t}</text>
          ))}
          {chart.limits?.map((l) => (
            <g key={l.y}>
              <line x1={PAD.left} x2={PAD.left + plot.iw} y1={plot.y(l.y)} y2={plot.y(l.y)} stroke="var(--color-muted)" strokeWidth={1.5} strokeDasharray="6 4" />
              <text x={PAD.left + 4} y={plot.y(l.y) - 4} className="fill-muted text-[10px]">{l.label}</text>
            </g>
          ))}
          {plot.paths.map((d, i) => (
            <path key={chart.series[i].name} d={d} fill="none" stroke={chart.series[i].color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          ))}
          {shown !== null && <line x1={plot.x(shown)} x2={plot.x(shown)} y1={PAD.top} y2={PAD.top + plot.ih} stroke="var(--color-muted)" />}
          <Cursor x={plot.x} top={PAD.top} height={plot.ih} />
          {shown !== null && chart.series.map((s) => (
            <circle key={s.name} cx={plot.x(shown)} cy={plot.y(value(s, shown))} r={4} fill={s.color} stroke="var(--color-panel)" strokeWidth={2} />
          ))}
        </svg>
        {inside && shown !== null && (
          <div
            className="num pointer-events-none absolute top-1 z-10 rounded border border-line bg-bg/95 px-2 py-1"
            style={plot.x(shown) > size.w / 2 ? { right: size.w - plot.x(shown) + 8 } : { left: plot.x(shown) + 8 }}
          >
            <div className="text-muted">t {shown.toFixed(1)} s</div>
            {chart.series.map((s) => (
              <div key={s.name} className="flex items-center gap-1.5 whitespace-nowrap">
                <span className="h-0.5 w-3" style={{ background: s.color }} />
                <span className="font-semibold">{fmt(value(s, shown), chart.digits, chart.unit)}</span>
                <span className="text-muted">{s.name}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </figure>
  );
}

function Cursor({ x, top, height }: { x: (t: number) => number; top: number; height: number }) {
  const t = usePlayback((p) => p.t);
  return <line x1={x(t)} x2={x(t)} y1={top} y2={top + height} stroke="var(--color-text)" strokeWidth={1.5} pointerEvents="none" />;
}

function ValueTable({ a, b }: { a: Run; b: Run | null }) {
  const now = usePlayback((p) => indexAt(a.times, p.t));
  const runs = b ? [a, b] : [a];
  const columns = [['มุม °', 'bearing', 1], ['ระยะ m', 'range', 2], ['linear.x', 'cmdV', 3], ['angular.z', 'cmdW', 3], ['v จริง', 'v', 3], ['w จริง', 'w', 3]] as const;
  return (
    <div className="min-h-0 flex-1 overflow-auto">
      <table className="num w-full border-collapse text-right">
        <thead className="sticky top-0 bg-panel">
          <tr>
            <th className="px-3 py-1 font-medium">t (s)</th>
            {runs.flatMap((_, k) => columns.map(([title, key]) => (
              <th key={`${k}${key}`} className="px-3 py-1 font-medium">{b && <Slot slot={k ? 'B' : 'A'} />} {title}</th>
            )))}
          </tr>
        </thead>
        <tbody>
          {a.states.map((s, i) => (
            <tr key={s.t} data-link className={i === now ? 'bg-accent/20' : 'hover:bg-raised'} onClick={() => playback.seek(s.t)}>
              <td className="px-3 py-px">{s.t.toFixed(1)}</td>
              {runs.flatMap((r, k) => columns.map(([, key, digits]) => <td key={`${k}${key}`} className="px-3 py-px">{fmt(r.series[key][i], digits)}</td>))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
