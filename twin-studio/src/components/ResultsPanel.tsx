import type { ReactNode } from 'react';
import { fmt, PASS, type Run } from '../lib/derive';
import { cx, Slot, SourceChip, Verdict } from './common';

const percent = (v: number | undefined) => (v === undefined ? '–' : `${(v * 100).toFixed(1)}%`);

interface Row {
  label: string;
  rule?: string;
  value: (r: Run) => ReactNode;
  pass?: (r: Run) => boolean;
  raw?: (r: Run) => number | undefined;
  digits?: number;
  unit?: string;
  scale?: number;
}

const RULES: Row[] = [
  { label: 'เห็นเป้านานพอ', rule: `≥ ${PASS.visibleShare * 100}% ของเวลา`, value: (r) => percent(r.score.target_visible_share), pass: (r) => (r.score.target_visible_share ?? 0) >= PASS.visibleShare, raw: (r) => r.score.target_visible_share, digits: 1, unit: ' จุด', scale: 100 },
  { label: 'ระยะห่างตอนจบ', rule: `≤ ${PASS.finalGap} m`, value: (r) => fmt(r.score.final_gap_m, 3, ' m'), pass: (r) => r.score.final_gap_m <= PASS.finalGap, raw: (r) => r.score.final_gap_m, digits: 3, unit: ' m' },
  { label: 'เป้าอยู่ในกล้องตอนจบ', rule: 'ไม่เกิน ±35°', value: (r) => fmt(r.score.final_target_bearing_deg, 1, '°'), pass: (r) => r.score.target_in_camera_fov_end, raw: (r) => r.score.final_target_bearing_deg, digits: 1, unit: '°' },
  { label: 'ไม่ชนใคร', rule: 'ไม่มีการแตะตัว', value: (r) => (r.score.contact ? 'ชน' : 'ไม่ชน'), pass: (r) => !r.score.contact },
];

const num = (label: string, raw: (r: Run) => number | undefined, digits: number, unit: string): Row => ({ label, raw, digits, unit, value: (r) => fmt(raw(r), digits, unit) });
const MEASURES: Row[] = [
  num('ระยะห่างกลาง (median)', (r) => r.score.median_gap_m, 3, ' m'),
  num('ระยะห่างมากสุด', (r) => r.score.max_gap_m, 3, ' m'),
  num('มุมเป้ามากสุด', (r) => r.score.max_abs_target_bearing_deg, 1, '°'),
  num('ใกล้คนที่สุด (ถึงกลางตัว)', (r) => r.score.min_person_range_m, 3, ' m'),
  num('ความเร็วสูงสุด', (r) => r.score.max_speed_mps, 2, ' m/s'),
  num('ส่งเป้าให้ controller', (r) => r.score.published, 0, ' ครั้ง'),
  num('ส่งผิดคน', (r) => r.score.published_other, 0, ' ครั้ง'),
  num('หยุดนิ่งนานสุดขณะเป้าเดิน', (r) => r.leftBehind, 1, ' s'),
];

export function ResultsPanel({ a, b }: { a: Run; b: Run | null }) {
  const runs = b ? [a, b] : [a];
  return (
    <div className="flex h-full gap-8 overflow-auto px-4 py-3">
      <div className="flex w-[270px] shrink-0 flex-col gap-3">
        {runs.map((r, k) => {
          const failed = RULES.filter((x) => !x.pass!(r));
          return (
            <div key={r.id}>
              <div className="flex flex-wrap items-center gap-2">
                {b && <Slot slot={k ? 'B' : 'A'} />}
                <span className="text-lg font-semibold"><Verdict passed={r.run.passed} /></span>
                <SourceChip source={r.run.source} long />
              </div>
              <div className="font-mono text-xs text-muted">{r.label} · {r.run.code.label}</div>
              {failed.length > 0 && <p className="m-0 mt-0.5 text-xs">ตกข้อ: {failed.map((x) => x.label).join(', ')}</p>}
              <Check run={r} />
            </div>
          );
        })}
        <p className="m-0 text-xs text-muted">{a.score.doc}</p>
      </div>
      <Table title="เกณฑ์ผ่าน" rows={RULES} runs={runs} />
      <Table title="ค่าอื่น" rows={MEASURES} runs={runs} />
    </div>
  );
}

function Check({ run }: { run: Run }) {
  const off = run.check.filter((c) => !c.same);
  return (
    <p className={cx('m-0 mt-0.5 text-xs', off.length ? 'text-critical' : 'text-muted')} title={run.check.map((c) => `${c.name}: ${c.file} / ${c.recomputed}`).join('\n')}>
      {off.length ? `คำนวณซ้ำจาก state.jsonl แล้วไม่ตรง: ${off.map((c) => c.name).join(', ')}` : `คำนวณซ้ำจาก state.jsonl ตรงกับ score.json ทั้ง ${run.check.length} ค่า`}
    </p>
  );
}

function Table({ title, rows, runs }: { title: string; rows: Row[]; runs: Run[] }) {
  return (
    <table className="h-fit min-w-[300px] flex-1 border-collapse text-[13px]">
      <thead>
        <tr className="border-b border-line text-xs text-muted">
          <th className="py-1 text-left font-medium">{title}</th>
          {runs.map((r, k) => <th key={r.id} className="py-1 pl-4 text-right font-medium">{runs.length > 1 ? <Slot slot={k ? 'B' : 'A'} /> : 'ค่า'}</th>)}
          {runs.length > 1 && <th className="py-1 pl-4 text-right font-medium">B − A</th>}
        </tr>
      </thead>
      <tbody>
        {rows.map((x) => {
          const [p, q] = runs.map((r) => x.raw?.(r));
          return (
            <tr key={x.label} className="border-b border-line/50">
              <td className="py-1">{x.label} {x.rule && <span className="text-xs whitespace-nowrap text-muted">{x.rule}</span>}</td>
              {runs.map((r) => (
                <td key={r.id} className="num py-1 pl-4 text-right whitespace-nowrap">{x.pass ? <Verdict passed={x.pass(r)}>{x.value(r)}</Verdict> : x.value(r)}</td>
              ))}
              {runs.length > 1 && (
                <td className="num py-1 pl-4 text-right whitespace-nowrap text-muted">
                  {p === undefined || q === undefined ? '' : `${q >= p ? '+' : ''}${fmt((q - p) * (x.scale ?? 1), x.digits, x.unit)}`}
                </td>
              )}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
