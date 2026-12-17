import { Check, X } from 'lucide-react';
import type { ReactNode } from 'react';

export const cx = (...names: (string | false | null | undefined)[]) => names.filter(Boolean).join(' ');

/** The run's slot: A is the main run, B the one it is compared with. */
export function Slot({ slot }: { slot: 'A' | 'B' }) {
  return (
    <span className={cx('inline-flex size-[18px] shrink-0 items-center justify-center rounded-sm text-[11px] font-bold text-white', slot === 'A' ? 'bg-a' : 'bg-b')}>
      {slot}
    </span>
  );
}

export function Verdict({ passed, children }: { passed: boolean; children?: ReactNode }) {
  const Icon = passed ? Check : X;
  return (
    <span className="inline-flex items-center gap-1 whitespace-nowrap">
      <Icon size={14} strokeWidth={3} className={passed ? 'text-good' : 'text-critical'} aria-hidden />
      {children ?? (passed ? 'ผ่าน' : 'ไม่ผ่าน')}
    </span>
  );
}

/** Says where a run came from. Every screen that shows a run shows this too. */
export function SourceChip({ source, long }: { source: 'recorded' | 'local'; long?: boolean }) {
  const recorded = source === 'recorded';
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded border border-line bg-panel px-1.5 py-0.5 text-[11px] whitespace-nowrap text-text"
      title={recorded ? 'รันจำลองด้วย ROS 2 ใน GitHub Actions แล้วบันทึกไว้' : 'รันจำลองบนเครื่องนี้ ใช้ตัวแทน ROS 2 ผลทางการยังเป็นของ CI'}
    >
      <span className={cx('size-1.5 rounded-full', recorded ? 'bg-text' : 'bg-amber')} />
      {long && 'จำลอง · '}
      {recorded ? 'บันทึกจาก CI' : 'รันในเครื่อง'}
    </span>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <div className="flex h-full items-center justify-center p-6 text-center text-muted">{children}</div>;
}
