import { useMemo, useState } from 'react';
import { fmt } from '../lib/derive';
import type { Params, RunSummary } from '../types';
import { cx, Empty, Slot, SourceChip, Verdict } from './common';

export const paramText = (params: Params) =>
  Object.values(params).flatMap((kv) => Object.entries(kv).map(([k, v]) => `${k}=${v}`)).join(', ');

interface Props {
  runs: RunSummary[];
  a: string | null;
  b: string | null;
  onOpen: (slot: 'A' | 'B', id: string | null) => void;
}

export function RunsPanel({ runs, a, b, onOpen }: Props) {
  const [scenario, setScenario] = useState('');
  const [result, setResult] = useState('');
  const scenarios = useMemo(() => [...new Set(runs.map((r) => r.scenario))].sort(), [runs]);
  const list = runs.filter((r) => (!scenario || r.scenario === scenario) && (!result || r.passed === (result === 'pass')));
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-9 shrink-0 items-center gap-3 px-3 text-xs">
        <select className="field py-0.5" aria-label="กรอง scenario" value={scenario} onChange={(e) => setScenario(e.target.value)}>
          <option value="">ทุก scenario</option>
          {scenarios.map((s) => <option key={s}>{s}</option>)}
        </select>
        <select className="field py-0.5" aria-label="กรองผล" value={result} onChange={(e) => setResult(e.target.value)}>
          <option value="">ทุกผล</option>
          <option value="pass">ผ่าน</option>
          <option value="fail">ไม่ผ่าน</option>
        </select>
        <span className="text-muted">{list.length} รัน · ผ่าน {list.filter((r) => r.passed).length}</span>
      </div>
      {!list.length ? <Empty>ยังไม่มีรันที่ตรงกับตัวกรอง ลองเริ่มรันใหม่ที่แท็บ “ทดลอง”</Empty> : (
        <div className="min-h-0 flex-1 overflow-auto">
          <table className="w-full border-collapse text-[13px]">
            <thead className="sticky top-0 z-10 bg-panel text-xs text-muted">
              <tr>{['เปิดเป็น', 'scenario', 'seed', 'รอบ', 'ที่มา', 'โค้ดหุ่น', 'ค่าที่ปรับ', 'ผล', 'เห็นเป้า', 'ระยะห่างตอนจบ'].map((h, i) => (
                <th key={h} className={cx('px-3 py-1 font-medium', i > 7 ? 'text-right' : 'text-left')}>{h}</th>
              ))}</tr>
            </thead>
            <tbody>
              {list.map((r) => (
                <tr key={r.id} className={cx('border-t border-line/50 hover:bg-raised', (r.id === a || r.id === b) && 'bg-accent/10')}>
                  <td className="px-3 py-1">
                    <div className="flex gap-1">
                      {(['A', 'B'] as const).map((slot) => {
                        const on = r.id === (slot === 'A' ? a : b);
                        return (
                          <button
                            key={slot}
                            className={cx('rounded-sm p-0.5', on ? 'ring-1 ring-text' : 'opacity-60 hover:opacity-100')}
                            aria-pressed={on}
                            title={slot === 'A' ? 'เปิดเป็นรันหลัก' : on ? 'เลิกเทียบ' : 'เทียบกับรันหลัก'}
                            onClick={() => onOpen(slot, slot === 'B' && on ? null : r.id)}
                          >
                            <Slot slot={slot} />
                          </button>
                        );
                      })}
                    </div>
                  </td>
                  <td className="px-3 py-1 font-mono text-xs">{r.scenario}</td>
                  <td className="num px-3 py-1">{r.seed}</td>
                  <td className="num px-3 py-1">{r.attempt ?? '–'}</td>
                  <td className="px-3 py-1"><SourceChip source={r.source} /></td>
                  <td className="px-3 py-1 text-xs whitespace-nowrap">{r.code.label}</td>
                  <td className="max-w-[260px] truncate px-3 py-1 font-mono text-xs" title={paramText(r.params)}>{paramText(r.params) || '–'}</td>
                  <td className="px-3 py-1"><Verdict passed={r.passed} /></td>
                  <td className="num px-3 py-1 text-right">{fmt((r.score.target_visible_share ?? NaN) * 100, 1, '%')}</td>
                  <td className="num px-3 py-1 text-right">{fmt(r.score.final_gap_m, 2, ' m')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
