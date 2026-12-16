import { useEffect, useRef, type RefObject } from 'react';
import { indexAt, type Run } from '../lib/derive';
import { playback, usePlayback } from '../lib/playback';
import { INSET, TwinScene, type CameraMode, type ObjectId } from '../scene/TwinScene';
import { cx, Slot, SourceChip } from './common';

interface Props {
  run: Run;
  slot: 'A' | 'B';
  compare: boolean;
  selected: ObjectId | null;
  onSelect: (id: ObjectId | null) => void;
  hidden: Set<ObjectId>;
  mode: CameraMode;
  homeKey: number;
  inset: boolean;
  /** The scenes on screen, so that moving one camera moves the other. */
  peers: RefObject<Set<TwinScene>>;
}

export function Viewport({ run, slot, compare, selected, onSelect, hidden, mode, homeKey, inset, peers }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const layer = useRef<HTMLDivElement>(null);
  const scene = useRef<TwinScene | null>(null);
  const steering = useRef(false);
  const modeRef = useRef(mode);
  modeRef.current = mode;

  useEffect(() => {
    const s = new TwinScene(canvas.current!, run);
    scene.current = s;
    peers.current.add(s);
    const tags = new Map<string, HTMLDivElement>();
    s.onLabels = (labels) => {
      const seen = new Set<string>();
      for (const l of labels) {
        let el = tags.get(l.id);
        if (!el) {
          el = document.createElement('div');
          el.className = 'absolute top-0 left-0 rounded bg-bg/80 px-1.5 py-0.5 font-mono text-[11px] whitespace-nowrap text-text';
          layer.current!.append(el);
          tags.set(l.id, el);
        }
        if (el.textContent !== l.text) el.textContent = l.text;
        el.style.transform = `translate(calc(${l.x.toFixed(1)}px - 50%), calc(${l.y.toFixed(1)}px - 100%))`;
        el.hidden = false;
        seen.add(l.id);
      }
      for (const [id, el] of tags) if (!seen.has(id)) el.hidden = true;
    };
    s.onCamera = () => {
      if (steering.current && modeRef.current !== 'follow') for (const p of peers.current) if (p !== s) p.copyCamera(s);
    };
    const size = new ResizeObserver(([e]) => s.resize(e.contentRect.width, e.contentRect.height));
    size.observe(box.current!);
    const stop = playback.subscribe(() => s.setTime(playback.t));
    s.setTime(playback.t);
    return () => {
      stop();
      size.disconnect();
      peers.current.delete(s);
      for (const el of tags.values()) el.remove();
      s.dispose();
      scene.current = null;
    };
  }, [run, peers]);

  useEffect(() => scene.current?.setMode(mode), [mode, homeKey, run]);
  useEffect(() => scene.current?.select(selected), [selected, run]);
  useEffect(() => scene.current?.setHidden(hidden), [hidden, run]);
  useEffect(() => scene.current?.setInset(inset), [inset, run]);

  const down = useRef({ x: 0, y: 0 });
  return (
    <div
      ref={box}
      className="group relative h-full min-w-0 flex-1 overflow-hidden bg-[#15211f]"
      onPointerEnter={() => (steering.current = true)}
      onPointerLeave={() => (steering.current = false)}
    >
      <canvas
        ref={canvas}
        className="absolute inset-0 size-full touch-none"
        aria-label={`ภาพ 3 มิติของ ${run.label}`}
        onPointerDown={(e) => (down.current = { x: e.clientX, y: e.clientY })}
        onClick={(e) => {
          if (Math.hypot(e.clientX - down.current.x, e.clientY - down.current.y) > 4) return;
          const r = e.currentTarget.getBoundingClientRect();
          onSelect(scene.current?.pick(e.clientX - r.left, e.clientY - r.top) ?? null);
        }}
      />
      <div ref={layer} className="pointer-events-none absolute inset-0 overflow-hidden" />
      <div className="pointer-events-none absolute bottom-3 left-3 flex items-center gap-2 rounded bg-bg/80 px-2 py-1 text-xs">
        {compare && <Slot slot={slot} />}
        <span className="font-mono">{run.label}</span>
        <SourceChip source={run.run.source} long />
      </div>
      {inset && <RobotCamera run={run} />}
    </div>
  );
}

/** Frame and detection boxes over the robot-camera inset, which the scene draws itself. */
function RobotCamera({ run }: { run: Run }) {
  const i = usePlayback((p) => indexAt(run.times, p.t));
  const frame = run.frames[i];
  const { width, height, hfov_deg } = run.run.scene.camera;
  const dark = run.states[i].blackout;
  return (
    <div
      className="pointer-events-none absolute hidden border border-accent/70 @[460px]:block"
      style={{ right: INSET.margin, bottom: INSET.margin, width: `min(${INSET.max}px, ${INSET.share * 100}cqw)`, aspectRatio: `${width} / ${height}` }}
    >
      <svg viewBox={`0 0 ${width} ${height}`} className="absolute inset-0 size-full">
        {frame?.boxes.map(([x1, y1, x2, y2], k) => (
          <rect key={k} x={x1} y={y1} width={x2 - x1} height={y2 - y1} fill="none" stroke="#f2bd59" strokeWidth={5} />
        ))}
      </svg>
      <div className={cx('absolute inset-x-0 top-0 flex justify-between gap-2 bg-bg/80 px-1.5 py-0.5 text-[11px] whitespace-nowrap', dark && 'text-critical')}>
        <span>กล้องหุ่น {hfov_deg}°</span>
        <span>{dark ? 'ปิดการตรวจจับ' : frame ? `ตรวจเจอ ${frame.boxes.length} กล่อง` : 'ไม่มีข้อมูลกล่อง'}</span>
      </div>
    </div>
  );
}
