import { useMemo, useState } from 'react';
import { BAR_PASSES, NOT_COUNTED, SET_SEEDS, summarize, type Column } from '../lib/summary';
import type { RunSummary, Version } from '../types';
import { cx, Empty, SourceChip, Verdict } from './common';

interface Props {
  /** Every run, the ones still running included: they are left out of the counts and only named. */
  runs: RunSummary[];
  versions: Version[];
  onShow: (ids: string[], where: 'grid' | 'field') => void;
}

const RECORDED_NOTE = 'มีเฉพาะรันที่นำเข้ามาจาก CI ซึ่งส่วนใหญ่เป็นรันที่ล้ม ตัวเลขนี้จึงไม่ใช่อัตราผ่านของทั้งชุด CI';

export function SummaryPanel({ runs, versions, onShow }: Props) {
  const [source, setSource] = useState<'' | 'recorded' | 'local'>('local');
  const expected = useMemo(() => {
    const names = new Set<string>();
    for (const v of versions) for (const s of v.scenarios ?? []) names.add(s.name);
    return [...names];
  }, [versions]);
  const order = useMemo(() => versions.map((v) => v.id), [versions]);
  const summary = useMemo(() => summarize(runs, expected, order), [runs, expected, order]);
  const columns = summary.columns.filter((c) => !source || c.source === source);
  const running = runs.filter((r) => !r.updated).length;
  const need = expected.filter((s) => !NOT_COUNTED.has(s)).length * SET_SEEDS.length;

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-9 shrink-0 items-center gap-3 px-3 text-xs">
        <select className="field py-0.5" aria-label="กรองที่มา" value={source} onChange={(e) => setSource(e.target.value as typeof source)}>
          <option value="local">รันในเครื่อง</option>
          <option value="recorded">บันทึกจาก CI</option>
          <option value="">ทุกที่มา</option>
        </select>
        <span className="text-muted">
          แต่ละช่องนับรันล่าสุดของแต่ละ seed · เกณฑ์ของโปรเจกต์: ผ่านอย่างน้อย {BAR_PASSES}/110 และไม่ชนเลย ไม่นับ {[...NOT_COUNTED].join(', ')}
          {running ? ` · กำลังรัน ${running} (ยังไม่นับ)` : ''}
        </span>
      </div>
      {!columns.length ? <Empty>ยังไม่มีรันที่เสร็จแล้วจากที่มานี้ ลองรันทั้งชุดที่แท็บ “ทดลอง”</Empty> : (
        <div className="min-h-0 flex-1 overflow-auto">
          <table className="border-collapse text-[13px]">
            <thead className="sticky top-0 z-10 bg-panel text-xs text-muted">
              <tr>
                <th className="sticky left-0 bg-panel px-3 py-1 text-left font-medium">scenario</th>
                {columns.map((c) => <Head key={c.key} column={c} />)}
              </tr>
            </thead>
            <tbody>
              {summary.scenarios.map((scenario) => {
                const left = NOT_COUNTED.has(scenario);
                return (
                  <tr key={scenario} className="border-t border-line/50 hover:bg-raised">
                    <th scope="row" className={cx('sticky left-0 bg-panel px-3 py-1 text-left font-mono text-xs font-normal whitespace-nowrap', left && 'text-muted')}>
                      {scenario}{left && ' (ไม่นับ)'}
                    </th>
                    {columns.map((c) => {
                      const cell = summary.cell(c.key, scenario);
                      if (!cell) return <td key={c.key} className="px-3 py-1 text-center text-muted">–</td>;
                      return (
                        <td key={c.key} className="px-1 py-0.5">
                          <button
                            className="w-full rounded px-2 py-0.5 text-left hover:bg-accent/15"
                            title={`seed ${[...cell.seeds].sort((x, y) => x - y).join(', ')} · ดูในตารางหลายรัน`}
                            onClick={() => onShow(cell.ids, 'grid')}
                          >
                            <Verdict passed={cell.passed === cell.total && !cell.contact}>
                              <span className="num">{cell.passed}/{cell.total}</span>
                              {cell.contact > 0 && <span className="text-critical">ชน {cell.contact}</span>}
                            </Verdict>
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                );
              })}
            </tbody>
            <tfoot className="sticky bottom-0 bg-panel text-xs">
              <tr className="border-t-2 border-line">
                <th scope="row" className="sticky left-0 bg-panel px-3 py-1.5 text-left font-medium whitespace-nowrap">
                  ชุด CI ({need || '?'} รัน)
                </th>
                {columns.map((c) => {
                  const set = summary.set(c.key);
                  return (
                    <td key={c.key} className="px-1 py-1">
                      <button
                        className="w-full rounded px-2 py-0.5 text-left hover:bg-accent/15 disabled:hover:bg-transparent"
                        disabled={!set.ids.length}
                        title={set.ids.length ? `ดู ${set.ids.length} รันที่นับในตารางหลายรัน` : undefined}
                        onClick={() => onShow(set.ids, 'grid')}
                      >
                        <div className={cx('num whitespace-nowrap', !set.have && 'hidden')}>
                          ผ่าน {set.passed}/{set.have}{set.contact > 0 && <span className="text-critical"> · ชน {set.contact}</span>}
                        </div>
                        {set.meets === null
                          ? <div className="whitespace-nowrap text-muted">{set.have ? `ยังไม่ครบชุด · มี ${set.have}/${set.need}` : `ไม่มี seed ${SET_SEEDS[0]}–${SET_SEEDS.at(-1)} ของชุด CI`}</div>
                          : <Verdict passed={set.meets}>{set.meets ? 'ถึงเกณฑ์' : 'ไม่ถึงเกณฑ์'}</Verdict>}
                      </button>
                    </td>
                  );
                })}
              </tr>
            </tfoot>
          </table>
          <p className="m-0 px-3 py-2 text-xs text-muted">
            ทุกตัวเลขมาจาก digital twin (การจำลอง) ไม่ใช่หุ่นจริง · รันในเครื่องเอาไว้คัดกรอง ผลที่ใช้ตัดสินคือ CI
            {columns.some((c) => c.source === 'recorded') && ` · คอลัมน์ “บันทึกจาก CI”: ${RECORDED_NOTE}`}
          </p>
        </div>
      )}
    </div>
  );
}

function Head({ column: c }: { column: Column }) {
  return (
    <th className="min-w-[132px] px-3 py-1 text-left align-bottom font-medium" title={c.source === 'recorded' ? RECORDED_NOTE : undefined}>
      <div className="text-text whitespace-nowrap">{c.code.label}</div>
      <div className="max-w-[180px] truncate font-mono font-normal" title={c.params || undefined}>{c.params || 'ค่าเดิมของรุ่น'}</div>
      <div className="flex items-center gap-1.5 font-normal whitespace-nowrap">
        <SourceChip source={c.source} />
        <span className="num">{c.runs} รัน</span>
      </div>
    </th>
  );
}
