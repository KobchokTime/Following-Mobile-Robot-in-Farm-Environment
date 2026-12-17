import { Bot, Camera, Eye, EyeOff, Globe, Radar, Route, Shrub, SunDim, User, UserX, type LucideIcon } from 'lucide-react';
import type { Run } from '../lib/derive';
import type { ObjectId } from '../scene/TwinScene';
import { cx } from './common';

interface Node {
  id: ObjectId;
  name: string;
  note?: string;
  icon: LucideIcon;
  depth: number;
  group?: ObjectId[]; // the eye of a group row switches all of these
  selectable?: boolean;
}

export function stageNodes(run: Run): Node[] {
  const { people, clutter, shade } = run.run.scene;
  const ids = clutter.map((_, i) => `clutter:${i}`);
  const all = ['robot', 'camera', 'lidar', ...people.map((p) => `person:${p.name}`), 'paths', ...ids, ...(shade.length ? ['shade'] : [])];
  return [
    { id: 'world', name: 'World', note: run.run.scenario, icon: Globe, depth: 0, group: all },
    { id: 'robot', name: 'robot', icon: Bot, depth: 1 },
    { id: 'camera', name: 'camera', note: `${run.run.scene.camera.hfov_deg}°`, icon: Camera, depth: 2 },
    { id: 'lidar', name: 'lidar', note: run.sensors ? undefined : 'ไม่มีข้อมูล', icon: Radar, depth: 2 },
    ...people.map((p): Node => ({
      id: `person:${p.name}`, name: p.name, depth: 1, icon: p.hidden.length ? UserX : User,
      note: p.is_target ? 'เป้าหมาย' : p.hidden.length ? 'กล้องมองไม่เห็น' : 'คนอื่น',
    })),
    { id: 'paths', name: 'paths', note: 'เส้นทาง', icon: Route, depth: 1 },
    ...(shade.length ? [{ id: 'shade', name: 'shade', note: 'ร่มเงา', icon: SunDim, depth: 1 }] : []),
    ...(clutter.length ? [{ id: 'clutter', name: 'clutter', note: 'เสาและพุ่มไม้', icon: Shrub, depth: 1, group: ids, selectable: false }] : []),
    ...clutter.map(([, , r], i): Node => ({ id: `clutter:${i}`, name: `${r < 0.15 ? 'post' : 'bush'}_${i + 1}`, icon: Shrub, depth: 2 })),
  ];
}

interface Props {
  run: Run;
  selected: ObjectId | null;
  onSelect: (id: ObjectId) => void;
  hidden: Set<ObjectId>;
  onHidden: (next: Set<ObjectId>) => void;
}

export function StageTree({ run, selected, onSelect, hidden, onHidden }: Props) {
  return (
    <section className="flex h-full flex-col bg-panel" aria-label="Stage">
      <h2 className="panel-title">Stage <span className="font-normal text-muted">สิ่งที่อยู่ในฉาก</span></h2>
      <div role="tree" className="min-h-0 flex-1 overflow-auto py-1">
        {stageNodes(run).map((n) => {
          const ids = n.group ?? [n.id];
          const off = ids.every((id) => hidden.has(id));
          const Icon = n.icon;
          const pick = () => n.selectable !== false && onSelect(n.id);
          return (
            <div
              key={n.id}
              role="treeitem"
              aria-level={n.depth + 1}
              aria-selected={selected === n.id}
              tabIndex={0}
              className={cx('flex h-[26px] items-center gap-2 pr-1.5 hover:bg-raised', selected === n.id && 'bg-accent/15', off && 'text-muted')}
              style={{ paddingLeft: 12 + n.depth * 16 }}
              onClick={pick}
              onKeyDown={(e) => e.key === 'Enter' && pick()}
            >
              <Icon size={14} className="shrink-0 text-muted" aria-hidden />
              <span className="truncate font-mono text-xs">{n.name}</span>
              <span className="min-w-0 flex-1 truncate text-[11px] text-muted">{n.note}</span>
              <button
                className="icon-btn size-6"
                title={off ? 'แสดง' : 'ซ่อน'}
                aria-label={`${off ? 'แสดง' : 'ซ่อน'} ${n.name}`}
                onClick={(e) => {
                  e.stopPropagation();
                  const next = new Set(hidden);
                  for (const id of ids) if (off) next.delete(id); else next.add(id);
                  onHidden(next);
                }}
              >
                {off ? <EyeOff size={14} /> : <Eye size={14} />}
              </button>
            </div>
          );
        })}
      </div>
    </section>
  );
}
