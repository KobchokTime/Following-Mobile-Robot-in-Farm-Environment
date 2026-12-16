import { Pause, Play, SkipBack, SkipForward, StepBack, StepForward } from 'lucide-react';
import { useRef, type PointerEvent } from 'react';
import type { LogLine, Motion, Run, Span } from '../lib/derive';
import { playback, usePlayback } from '../lib/playback';
import { cx, Slot } from './common';

const SPEEDS = [0.25, 0.5, 1, 2, 4];

const MOTION: Record<Motion, { label: string; style: string }> = {
  moving: { label: 'กำลังเคลื่อนที่', style: 'bg-actual' },
  coasting: { label: 'คำสั่งเป็นศูนย์ แต่ล้อยังหมุน', style: 'bg-amber' },
  stopped: { label: 'หยุดนิ่ง', style: 'bg-[#4a5d58]' },
};
const VIEW = {
  in: { label: 'เป้าอยู่ในมุมกล้อง', style: 'bg-actual' },
  out: { label: 'เป้าหลุดมุมกล้อง', style: 'bg-critical' },
};

const TAGS: Record<string, string> = {
  INIT: 'ล็อกเป้าแล้ว เริ่มเดินตาม',
  WAIT: 'รอเป้าเข้าระยะเริ่มต้น',
  CROWD: 'มีคนอื่นอยู่ใกล้เป้า',
  CONFLICT: 'กล้องกับ LiDAR บอกคนละที่',
  LIDAR: 'เดินตามด้วย LiDAR อย่างเดียว',
  COVER: 'มีคนบังเป้าจาก LiDAR',
  OCCL: 'เป้าถูกบังบางส่วน',
  OBST: 'มีสิ่งกีดขวาง ลดความเร็ว',
  STALE: 'ไม่มีข้อความเป้า สั่งหยุด',
  STOP: 'ความมั่นใจต่ำ สั่งหยุด',
  AVOID: 'เบี่ยงหลบสิ่งกีดขวาง',
  BACK: 'ถอยหลัง',
  TRAIL: 'เดินตามรอยเป้า',
  ARC: 'อ้อมคนที่ยืนชิดทาง',
};

/** Lines whose tag alone does not say which way the decision went. */
const DETAILS: [string, string, string?][] = [
  ['[CONFLICT] on', 'กล้องเห็นคนคนละที่กับ LiDAR ล็อกให้หยุดตาม', 'bg-critical'],
  ['[CONFLICT] far-box waiting', 'กล่องไกลผิดปกติหนึ่งกล่อง รอกล่องที่สองยืนยัน ยังไม่ล็อก', 'bg-text'],
  ['[CONFLICT] off', 'กล้องยืนยันเป้าแล้ว ปลดล็อก'],
  ['[CONFLICT] edge-exit', 'เป้าเดินออกทางขอบภาพ ให้ LiDAR ตามต่อ'],
  ['[CONFLICT] last-fix', 'จุดจาก LiDAR กระโดดจากตำแหน่งล่าสุดที่กล้องเห็น ไม่ใช้'],
  ['[LIDAR] extended follow', 'เป้าพ้นมุมกล้องเกิน 2 วินาที ตามต่อด้วย LiDAR'],
  ['[LIDAR] out-of-view stop', 'เป้าพ้นมุมกล้อง หยุดตามด้วย LiDAR'],
  ['[ARC] off', 'เลิกอ้อม กลับไปเดินตามปกติ'],
];

export function eventLook(l: LogLine) {
  const d = DETAILS.find(([start]) => l.text.startsWith(start));
  return { label: d?.[1] ?? TAGS[l.tag!] ?? l.tag ?? '', style: d?.[2] ?? 'bg-amber' };
}

export function Timeline({ runs }: { runs: Run[] }) {
  const playing = usePlayback((p) => p.playing);
  const speed = usePlayback((p) => p.speed);
  const t = usePlayback((p) => p.t);
  const duration = usePlayback((p) => p.duration);
  const track = useRef<HTMLDivElement>(null);
  const scrub = (e: PointerEvent) => {
    const r = track.current!.getBoundingClientRect();
    playback.pause();
    playback.seek(Math.round((((e.clientX - r.left) / r.width) * duration) * 10) / 10);
  };
  const left = (v: number) => `${(v / duration) * 100}%`;

  return (
    <div className="flex shrink-0 items-stretch gap-3 border-y border-line bg-panel px-3 py-2">
      <div className="flex items-center gap-0.5">
        <button className="icon-btn" title="ไปต้นรัน (Home)" onClick={() => playback.seek(0)}><SkipBack size={16} /></button>
        <button className="icon-btn" title="ถอย 0.1 วินาที (←)" onClick={() => playback.step(-1)}><StepBack size={16} /></button>
        <button
          className="inline-flex size-9 items-center justify-center rounded bg-accent text-bg hover:brightness-110"
          title={playing ? 'หยุด (Space)' : 'เล่น (Space)'}
          onClick={() => playback.toggle()}
        >
          {playing ? <Pause size={18} fill="currentColor" /> : <Play size={18} fill="currentColor" />}
        </button>
        <button className="icon-btn" title="เดินหน้า 0.1 วินาที (→)" onClick={() => playback.step(1)}><StepForward size={16} /></button>
        <button className="icon-btn" title="ไปท้ายรัน (End)" onClick={() => playback.seek(duration)}><SkipForward size={16} /></button>
      </div>
      <div className="flex w-[92px] flex-col justify-center">
        <span className="num text-base leading-5">{t.toFixed(1)} s</span>
        <span className="num text-muted">/ {duration.toFixed(1)} s</span>
      </div>
      <select className="field self-center" title="ความเร็วเล่น" value={speed} onChange={(e) => playback.setSpeed(Number(e.target.value))}>
        {SPEEDS.map((s) => <option key={s} value={s}>{s}×</option>)}
      </select>
      <div className="flex min-w-0 flex-1 gap-2">
        <div className="flex flex-col justify-end gap-3 text-[11px] leading-[11px] text-muted">
          {runs.map((r, k) => (
            <div key={r.id} className="flex items-center justify-end gap-1.5">
              {runs.length > 1 && <Slot slot={k ? 'B' : 'A'} />}
              <span className="flex flex-col gap-[3px] text-right"><span>มุมกล้อง</span><span>การเคลื่อนที่</span></span>
            </div>
          ))}
        </div>
        <div
          ref={track}
          role="slider"
          tabIndex={0}
          aria-label="เวลาในรัน"
          aria-valuemin={0}
          aria-valuemax={duration}
          aria-valuenow={t}
          className="relative flex min-w-0 flex-1 cursor-ew-resize touch-none flex-col justify-end gap-3 pt-7 select-none"
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId);
            scrub(e);
          }}
          onPointerMove={(e) => e.buttons && scrub(e)}
        >
          <Ruler duration={duration} />
          {runs.map((r) => (
            <div key={r.id} className="relative flex flex-col gap-[3px]">
              <Lane spans={r.view} look={VIEW} left={left} />
              <Lane spans={r.motion} look={MOTION} left={left} />
              <Events events={r.events} left={left} />
            </div>
          ))}
          <div className="pointer-events-none absolute inset-y-0 w-px bg-text" style={{ left: left(t) }}>
            <div className="absolute -top-px -left-[4px] size-[9px] rounded-full bg-text" />
          </div>
        </div>
      </div>
    </div>
  );
}

function Ruler({ duration }: { duration: number }) {
  const marks = Array.from({ length: Math.floor(duration / 5) + 1 }, (_, i) => i * 5);
  return (
    <div className="absolute inset-x-0 top-0 h-4">
      {marks.map((m) => (
        <span key={m} className={cx('num absolute text-[10px] text-muted', m > 0 && '-translate-x-1/2')} style={{ left: `${(m / duration) * 100}%` }}>{m}</span>
      ))}
    </div>
  );
}

function Lane<T extends string>({ spans, look, left }: { spans: Span<T>[]; look: Record<T, { label: string; style: string }>; left: (v: number) => string }) {
  return (
    <div className="relative h-[11px]">
      {spans.map((s) => (
        <div
          key={s.from}
          title={`${look[s.kind].label} ${s.from.toFixed(1)}–${s.to.toFixed(1)} s (${(s.to - s.from).toFixed(1)} s)`}
          className={cx('absolute h-full rounded-[2px] border-r-2 border-panel', look[s.kind].style)}
          style={{ left: left(s.from), width: `calc(${left(s.to)} - ${left(s.from)})` }}
        />
      ))}
    </div>
  );
}

function Events({ events, left }: { events: LogLine[]; left: (v: number) => string }) {
  return (
    <>
      {events.map((e) => (
        <button
          key={e.key}
          className={cx('absolute -top-[9px] h-2 w-[7px] -translate-x-1/2 [clip-path:polygon(0_0,100%_0,50%_100%)] hover:brightness-125', eventLook(e).style)}
          style={{ left: left(e.t!) }}
          title={`${e.t!.toFixed(2)} s · ${eventLook(e).label}\n${e.text}`}
          aria-label={`ไปที่ ${e.t!.toFixed(2)} วินาที ${e.text}`}
          onPointerDown={(ev) => ev.stopPropagation()}
          onClick={() => {
            playback.pause();
            playback.seek(e.t!);
          }}
        />
      ))}
    </>
  );
}
