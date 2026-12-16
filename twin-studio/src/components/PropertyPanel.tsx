import type { ReactNode } from 'react';
import { CAMERA_HALF_DEG, clothingColor, fmt, indexAt, VISIBLE_GAP_M, type Run } from '../lib/derive';
import { usePlayback } from '../lib/playback';
import type { ObjectId } from '../scene/TwinScene';
import { Slot, Verdict } from './common';

interface Props {
  run: Run;
  other: Run | null;
  selected: ObjectId | null;
}

type Row = [label: ReactNode, value: ReactNode];
interface Section {
  title: string;
  source: string;
  rows: Row[];
}

export function PropertyPanel({ run, other, selected }: Props) {
  const id = selected ?? 'world';
  const runs = other ? [run, other] : [run];
  return (
    <section className="flex h-full flex-col bg-panel" aria-label="Property">
      <h2 className="panel-title">Property <span className="font-mono font-normal text-muted">{id}</span></h2>
      <div className="min-h-0 flex-1 overflow-auto">
        {runs.map((r, k) => (
          <div key={r.id}>
            {other && (
              <div className="flex items-center gap-2 border-b border-line bg-raised px-3 py-1.5 text-xs">
                <Slot slot={k ? 'B' : 'A'} /> {r.label}
              </div>
            )}
            <ObjectRows run={r} id={id} />
          </div>
        ))}
      </div>
    </section>
  );
}

function ObjectRows({ run, id }: { run: Run; id: ObjectId }) {
  const i = usePlayback((p) => indexAt(run.times, p.t));
  return (
    <>
      {sections(run, i, id).map((s) => (
        <div key={s.title} className="border-b border-line px-3 py-2">
          <div className="mb-1 flex items-baseline justify-between gap-2 text-[11px]">
            <span className="font-semibold">{s.title}</span>
            <span className="text-right text-muted">{s.source}</span>
          </div>
          <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
            {s.rows.map(([label, value], k) => (
              <div key={k} className="contents">
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="num m-0 text-right break-words">{value}</dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </>
  );
}

function sections(run: Run, i: number, id: ObjectId): Section[] {
  const row = run.states[i];
  const spec = run.run.scene;
  const frame = run.frames[i];
  const measured = `state.jsonl · t ${row.t.toFixed(1)} s`;
  const sensorSource = run.sensors?.origin === 'rebuilt' ? 'คำนวณกลับจาก seed (ตรวจแล้ว)' : 'ที่เซนเซอร์จำลองส่งจริง';

  if (id === 'robot') {
    const r = row.robot;
    return [
      { title: 'ท่าทาง', source: measured, rows: [['x', fmt(r.x, 3, ' m')], ['y', fmt(r.y, 3, ' m')], ['yaw', fmt(r.yaw_deg, 1, '°')]] },
      { title: 'ความเร็วจริง', source: measured, rows: [['เดินหน้า v', fmt(r.v, 3, ' m/s')], ['เลี้ยว w', fmt(r.w, 3, ' rad/s')], ['ล้อซ้าย', fmt(r.rpm_left, 1, ' rpm')], ['ล้อขวา', fmt(r.rpm_right, 1, ' rpm')]] },
      { title: 'คำสั่งล่าสุด /cmd_vel', source: measured, rows: [['linear.x', fmt(row.cmd.linear_x, 3, ' m/s')], ['angular.z', fmt(row.cmd.angular_z, 3, ' rad/s')], ['อายุคำสั่ง', fmt(row.cmd.age_s, 2, ' s')]] },
    ];
  }
  if (id === 'camera') {
    const [near, far] = spec.camera.detect_range_m;
    return [
      { title: 'กล้องจำลอง', source: 'world.py', rows: [['มุมมองแนวนอน', `${spec.camera.hfov_deg}°`], ['ภาพ', `${spec.camera.width} × ${spec.camera.height}`], ['สูงจากพื้น', fmt(spec.camera.height_m, 2, ' m')], ['ระยะตรวจจับ', `${near}–${far} m`]] },
      { title: 'เฟรมนี้', source: run.sensors ? sensorSource : 'ไม่มีข้อมูล', rows: [
        ['กล่องที่ตรวจเจอ', frame ? frame.boxes.length : '–'],
        ['fusion เลือก', row.synced?.length ? row.synced.map((s) => (s === '?' ? 'ไม่ตรงกล่องใด' : s)).join(', ') : 'ไม่ส่งเป้า'],
        ['บังคับปิดการตรวจจับ', row.blackout ? 'ใช่' : 'ไม่'],
      ] },
    ];
  }
  if (id === 'lidar') {
    const ranges = frame?.scan.filter((_, k) => k % 2) ?? [];
    return [
      { title: 'LiDAR จำลอง', source: 'world.py', rows: [['ลำแสง', `${spec.lidar.rays} ต่อรอบ`], ['ระยะไกลสุด', fmt(spec.lidar.range_max_m, 1, ' m')]] },
      { title: 'รอบสแกนนี้', source: run.sensors ? sensorSource : 'ไม่มีข้อมูล', rows: [['จุดที่สะท้อนกลับ', frame ? ranges.length : '–'], ['ใกล้ที่สุด', ranges.length ? fmt(Math.min(...ranges) / 1000, 2, ' m') : '–']] },
    ];
  }
  if (id.startsWith('person:')) {
    const name = id.slice(7);
    const p = row.people[name];
    const person = spec.people.find((q) => q.name === name);
    if (!p || !person) return [{ title: name, source: '', rows: [['', 'ไม่มีคนนี้ในรันนี้']] }];
    const pose = run.people[name][i];
    const gap = p.range_m - spec.person_radius_m;
    const inside = Math.abs(p.bearing_deg) <= CAMERA_HALF_DEG;
    return [
      { title: 'เทียบกับหุ่น', source: measured, rows: [
        ['ระยะถึงกลางตัว', fmt(p.range_m, 3, ' m')],
        ['ระยะห่างถึงตัว', fmt(gap, 3, ' m')],
        ['มุม (ซ้ายเป็นบวก)', fmt(p.bearing_deg, 1, '°')],
        ['อยู่ในมุมกล้อง', <Verdict key="v" passed={inside}>{inside ? 'อยู่' : 'หลุด'}</Verdict>],
        ...(p.is_target ? [[`นับว่าเห็นเป้า (≤ ${VISIBLE_GAP_M} m)`, inside && gap <= VISIBLE_GAP_M ? 'นับ' : 'ไม่นับ'] as Row] : []),
      ] },
      { title: 'ตำแหน่งในโลก', source: 'คำนวณจากท่าหุ่น + ระยะ + มุม', rows: [['x', fmt(pose.x, 3, ' m')], ['y', fmt(pose.y, 3, ' m')], ['ความเร็วเดิน', fmt(pose.speed, 2, ' m/s')]] },
      { title: 'ตั้งค่าในสถานการณ์', source: 'scenarios.py', rows: [
        ['บทบาท', person.is_target ? 'เป้าหมาย' : 'คนอื่น'],
        ['สีเสื้อ', <span key="c" className="inline-block h-3 w-8 rounded-sm align-middle" style={{ background: clothingColor(person.clothing_cbcr) }} />],
        ['กล้องมองไม่เห็น', person.hidden.length ? person.hidden.map(([a, b]) => `${a}–${b} s`).join(', ') : 'ไม่มีช่วงนี้'],
      ] },
    ];
  }
  if (id.startsWith('clutter:')) {
    const c = spec.clutter[Number(id.slice(8))];
    if (!c) return [];
    return [{ title: c[2] < 0.15 ? 'เสา' : 'พุ่มไม้', source: 'world.py (ความสูงในภาพสมมติ)', rows: [['x', fmt(c[0], 2, ' m')], ['y', fmt(c[1], 2, ' m')], ['รัศมี', fmt(c[2], 2, ' m')]] }];
  }
  if (id === 'shade') return [{ title: 'ร่มเงา', source: 'scenarios.py', rows: spec.shade.map(([a, b, f]): Row => [`x ${a}–${b} m`, `สีเหลือ ${Math.round(f * 100)}%`]) }];
  if (id === 'paths') return [{ title: 'เส้นทาง', source: '', rows: [['เส้นประสีเทา', 'ทางที่สถานการณ์กำหนดให้คนเดิน'], ['เส้นเขียว', 'ทางที่หุ่นวิ่งมาแล้ว'], ['เส้นเหลือง', 'ทางที่เป้าเดินมาแล้ว'], ['เส้นประเหลือง', 'หุ่นถึงเป้า ณ ตอนนี้']] }];

  const { origin, code, alignment, sensors_proof } = run.run;
  return [
    { title: 'รันนี้', source: 'score.json', rows: [['scenario', run.run.scenario], ['seed', run.run.seed], ['รอบที่', run.run.attempt ?? '–'], ['ล้อ', run.run.bridge_mode], ['ความไม่สมบูรณ์ของเซนเซอร์', run.run.realism ? 'เปิด' : 'ปิด']] },
    { title: 'โค้ดหุ่นที่ใช้', source: 'git', rows: [['รุ่น', code.label], ['commit', code.commit.slice(0, 10)], ...(origin?.workflow_run ? [['GitHub Actions', origin.workflow_run] as Row] : [])] },
    ...(alignment && sensors_proof ? [{ title: 'ที่มาของข้อมูลที่เติม', source: 'import_recorded.py', rows: [
      ['เวลาใน log', `จับคู่ ${alignment.matched_commands} คำสั่ง คลาดไม่เกิน ${Math.ceil(alignment.residual_p95_s * 1000)} ms (95%)`],
      ['จุด LiDAR', sensors_proof.same_stream ? `คำนวณกลับจาก seed ตรงกับความเร็วล้อที่บันทึกทั้ง ${sensors_proof.moving_steps_checked} ช่วง` : 'คำนวณกลับไม่ได้'],
    ] as Row[] }] : []),
  ];
}
