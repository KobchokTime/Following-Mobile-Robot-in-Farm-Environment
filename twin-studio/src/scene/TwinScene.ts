import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { clothingColor, fmt, indexAt, poseAt, type Run } from '../lib/derive';
import { lineOf, makeClutter, makePerson, makeRobot, sector, type PersonModel, type RobotModel } from './models';

export type CameraMode = 'orbit' | 'follow' | 'top';
export type ObjectId = string; // robot, camera, lidar, person:<name>, clutter:<i>, paths, shade, boxes

export interface Label {
  id: ObjectId;
  text: string;
  x: number;
  y: number;
}

// layer 0 is the world itself, the only one the robot's camera sees
const HELPERS = 1;
const ROBOT = 2;
const COLORS = { robot: '#59e6a7', target: '#f2bd59', lidar: '#37d6c8', plan: '#c9d6d2', select: '#59e6a7' };
const LIDAR_Z = 0.25; // the simulated scan is 2D; this height is only for drawing
/** Robot-camera picture in the corner: smaller when two scenes share the width. */
export const INSET = { max: 256, share: 0.32, margin: 12 };

/** One run drawn in one canvas. Simulation axes: x forward, y left, z up. */
export class TwinScene {
  readonly run: Run;
  onLabels: (labels: Label[]) => void = () => {};
  onCamera: () => void = () => {};
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(24, 1, 0.05, 160);
  private robotCam: THREE.PerspectiveCamera;
  private controls: OrbitControls;
  private objects = new Map<ObjectId, THREE.Object3D[]>();
  private hidden = new Set<ObjectId>();
  private robot: RobotModel;
  private rig = new THREE.Group(); // moves with the robot
  private people = new Map<string, PersonModel>();
  private points: THREE.Points;
  private trails: { line: THREE.Line; count: (i: number) => number }[] = [];
  private wheelTurn: [number[], number[]];
  private gapLine: THREE.Line;
  private outline: THREE.Mesh;
  private selected: ObjectId | null = null;
  private mode: CameraMode = 'orbit';
  private t = 0;
  private frame = -1;
  private inset = true;
  private size = { w: 1, h: 1 };
  private raf = 0;
  private dirty = true;
  private lastRobot: THREE.Vector3 | null = null;
  private lastYaw = 0;
  private steered = false; // the user moved this camera, so a resize must not reframe it

  constructor(canvas: HTMLCanvasElement, run: Run) {
    this.run = run;
    const spec = run.run.scene;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.autoClear = false;
    this.scene.background = new THREE.Color('#15211f');
    this.scene.fog = new THREE.Fog('#15211f', 24, 60);
    this.camera.up.set(0, 0, 1);
    this.camera.layers.enable(HELPERS);
    this.camera.layers.enable(ROBOT);
    const { hfov_deg, width, height, height_m } = spec.camera;
    const vfov = 2 * Math.atan((Math.tan(THREE.MathUtils.degToRad(hfov_deg / 2)) * height) / width);
    this.robotCam = new THREE.PerspectiveCamera(THREE.MathUtils.radToDeg(vfov), width / height, 0.05, 60);
    this.robotCam.up.set(0, 0, 1);

    this.wheelTurn = (['rpm_left', 'rpm_right'] as const).map((side) => {
      let a = 0;
      return run.states.map((r, i) => (a += ((r.robot[side] * Math.PI * 2) / 60) * (i ? r.t - run.states[i - 1].t : 0)));
    }) as [number[], number[]];
    this.addGround();
    this.robot = makeRobot(spec.robot.wheel_radius_m, spec.robot.track_width_m, height_m);
    this.rig.add(this.robot.group);
    this.scene.add(this.rig);
    this.robot.group.traverse((o) => o.layers.set(ROBOT));
    this.register('robot', this.robot.group);

    const inner = spec.camera.hfov_deg / 2;
    const near = new THREE.Mesh(sector(inner, 0.3, 2.2), new THREE.MeshBasicMaterial({
      color: COLORS.robot, transparent: true, opacity: 0.13, side: THREE.DoubleSide, depthWrite: false }));
    near.position.z = 0.02;
    const a = THREE.MathUtils.degToRad(inner);
    const reach = spec.camera.detect_range_m[1];
    const edges = [1, -1].map((s) => lineOf([new THREE.Vector3(0, 0, 0.02),
      new THREE.Vector3(reach * Math.cos(a), s * reach * Math.sin(a), 0.02)], COLORS.robot, false, 0.55));
    for (const o of [near, ...edges]) {
      this.helper(o);
      this.rig.add(o);
      this.register('camera', o);
    }

    this.points = new THREE.Points(new THREE.BufferGeometry(), new THREE.PointsMaterial({ color: COLORS.lidar, size: 0.075 }));
    this.points.geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(spec.lidar.rays * 3), 3));
    this.points.frustumCulled = false;
    this.helper(this.points);
    this.scene.add(this.points);
    this.register('lidar', this.points);

    for (const p of spec.people) {
      const model = makePerson(clothingColor(p.clothing_cbcr), spec.person_height_m, spec.person_radius_m, p.hidden.length > 0);
      model.group.traverse((o) => {
        if (o.name === 'footprint') this.helper(o);
      });
      this.people.set(p.name, model);
      this.scene.add(model.group);
      this.register(`person:${p.name}`, model.group);
      const plan = p.waypoints.map(([, x, y]) => new THREE.Vector3(x, y, 0.015));
      if (plan.length > 1) this.addPath(lineOf(plan, COLORS.plan, true, 0.6));
      this.addTrail(run.people[p.name].map((q) => new THREE.Vector3(q.x, q.y, 0.025)), p.is_target ? COLORS.target : '#8ba09c');
    }
    this.addTrail(run.robot.map((q) => new THREE.Vector3(q.x, q.y, 0.03)), COLORS.robot);
    this.gapLine = lineOf([new THREE.Vector3(), new THREE.Vector3(1, 0, 0)], COLORS.target, true, 0.9);
    this.gapLine.frustumCulled = false;
    this.addPath(this.gapLine);

    spec.clutter.forEach(([x, y, r], i) => {
      const o = makeClutter(r);
      o.position.x += x;
      o.position.y += y;
      this.scene.add(o);
      this.register(`clutter:${i}`, o);
    });
    for (const [x0, x1, f] of spec.shade) {
      const band = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, 14), new THREE.MeshBasicMaterial({
        color: '#000000', transparent: true, opacity: 0.55 * (1 - f), depthWrite: false }));
      band.position.set((x0 + x1) / 2, 0, 0.008);
      this.scene.add(band);
      this.register('shade', band);
    }

    this.outline = new THREE.Mesh(new THREE.RingGeometry(0.94, 1, 64),
      new THREE.MeshBasicMaterial({ color: COLORS.select, side: THREE.DoubleSide, depthTest: false, transparent: true }));
    this.helper(this.outline);
    this.outline.visible = false;
    this.scene.add(this.outline);

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.02;
    this.controls.minDistance = 0.6;
    this.controls.maxDistance = 50;
    this.controls.addEventListener('start', () => (this.steered = true));
    this.controls.addEventListener('change', () => {
      this.dirty = true;
      this.onCamera();
    });
    this.setTime(0);
    this.setMode('orbit');
    this.loop();
  }

  // ------------------------------------------------------------ building
  private helper(o: THREE.Object3D) {
    o.layers.set(HELPERS);
    o.castShadow = false;
  }

  private register(id: ObjectId, o: THREE.Object3D) {
    o.traverse((c) => (c.userData.id = id));
    this.objects.set(id, [...(this.objects.get(id) ?? []), o]);
  }

  private addPath(o: THREE.Object3D) {
    this.helper(o);
    this.scene.add(o);
    this.register('paths', o);
  }

  private addTrail(points: THREE.Vector3[], color: string) {
    const line = lineOf(points, color, false, 0.95);
    line.frustumCulled = false;
    this.addPath(line);
    this.trails.push({ line, count: (i) => i + 1 });
  }

  private addGround() {
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(120, 120), new THREE.MeshStandardMaterial({ color: '#2b3a35', roughness: 1 }));
    ground.receiveShadow = true;
    this.scene.add(ground);
    const grid = (size: number, n: number, color: string, opacity: number, z: number) => {
      const g = new THREE.GridHelper(size, n, color, color);
      g.rotation.x = Math.PI / 2;
      g.position.z = z;
      Object.assign(g.material, { transparent: true, opacity });
      this.helper(g);
      this.scene.add(g);
    };
    grid(60, 60, '#6b807a', 0.28, 0.003);
    grid(60, 12, '#9db2ab', 0.4, 0.005);
    for (const [dir, color] of [[new THREE.Vector3(1, 0, 0.01), '#eb6263'], [new THREE.Vector3(0, 1, 0.01), '#0aac23']] as const) {
      const axis = lineOf([new THREE.Vector3(0, 0, 0.01), dir], color);
      this.helper(axis);
      this.scene.add(axis);
    }
    this.scene.add(new THREE.HemisphereLight('#e6f2ee', '#33443e', 1.9));
    const sun = new THREE.DirectionalLight('#fff3dc', 2.6);
    sun.position.set(-3, -6, 11);
    sun.target.position.set(4, 1, 0);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 30 });
    sun.shadow.normalBias = 0.02;
    this.scene.add(sun, sun.target);
  }

  // ------------------------------------------------------------ state
  setTime(t: number) {
    const { run } = this;
    this.t = Math.min(t, run.duration);
    const i = indexAt(run.times, this.t);
    const r = poseAt(run.robot, run.times, this.t);
    this.rig.position.set(r.x, r.y, 0);
    this.rig.rotation.z = r.yaw;
    if (i !== this.frame) {
      this.robot.wheels.forEach((w, k) => (w.rotation.y = this.wheelTurn[k][i]));
      this.drawScan(i);
      for (const { line, count } of this.trails) line.geometry.setDrawRange(0, count(i));
      this.frame = i;
    }
    for (const [name, model] of this.people) {
      const p = poseAt(run.people[name], run.times, this.t);
      model.group.position.set(p.x, p.y, 0);
      model.group.rotation.z = p.yaw;
      const swing = Math.min(0.5, p.speed * 0.7) * Math.sin(this.t * (2.5 + p.speed * 5));
      model.swing.forEach((limb, k) => (limb.rotation.y = swing * [1, -1, -0.7, 0.7][k]));
    }
    const target = this.people.get(run.target)!.group.position;
    const ends = this.gapLine.geometry.getAttribute('position') as THREE.BufferAttribute;
    ends.setXYZ(0, r.x, r.y, 0.04);
    ends.setXYZ(1, target.x, target.y, 0.04);
    ends.needsUpdate = true;
    this.gapLine.computeLineDistances();

    const here = new THREE.Vector3(r.x, r.y, 0);
    if (this.mode === 'follow' && this.lastRobot) {
      const turn = r.yaw - this.lastYaw;
      const offset = this.camera.position.clone().sub(this.controls.target).applyAxisAngle(new THREE.Vector3(0, 0, 1), turn);
      this.controls.target.add(here.clone().sub(this.lastRobot));
      this.camera.position.copy(this.controls.target).add(offset);
    }
    this.lastRobot = here;
    this.lastYaw = r.yaw;
    this.robotCam.position.set(r.x, r.y, run.run.scene.camera.height_m);
    this.robotCam.lookAt(r.x + Math.cos(r.yaw), r.y + Math.sin(r.yaw), run.run.scene.camera.height_m);
    this.placeOutline();
    this.dirty = true;
  }

  private drawScan(i: number) {
    const frame = this.run.frames[i];
    const geo = this.points.geometry;
    const pos = geo.getAttribute('position') as THREE.BufferAttribute;
    let n = 0;
    if (frame) {
      // the recorded pose of this scan, not the interpolated one: the points stay where they were measured
      const { x, y, yaw } = this.run.robot[i];
      const rays = this.run.run.scene.lidar.rays;
      for (let k = 0; k < frame.scan.length; k += 2) {
        // world.py: ray 0 is -pi in the LiDAR frame, and the LiDAR is mounted at 180 degrees
        const a = yaw + (frame.scan[k] * 2 * Math.PI) / rays;
        const r = frame.scan[k + 1] / 1000;
        pos.setXYZ(n++, x + r * Math.cos(a), y + r * Math.sin(a), LIDAR_Z);
      }
    }
    geo.setDrawRange(0, n);
    pos.needsUpdate = true;
  }

  private anchor(id: ObjectId): { p: THREE.Vector3; r: number; top: number } | null {
    const spec = this.run.run.scene;
    if (id === 'robot' || id === 'camera' || id === 'lidar') return { p: this.rig.position, r: 0.42, top: 0.62 };
    if (id.startsWith('person:')) return { p: this.people.get(id.slice(7))!.group.position, r: 0.32, top: spec.person_height_m + 0.08 };
    if (id.startsWith('clutter:')) {
      const [x, y, r] = spec.clutter[Number(id.slice(8))];
      return { p: new THREE.Vector3(x, y, 0), r: r + 0.1, top: 1.2 };
    }
    return null;
  }

  private placeOutline() {
    const a = this.selected && this.anchor(this.selected);
    this.outline.visible = Boolean(a);
    if (a) {
      this.outline.position.set(a.p.x, a.p.y, 0.03);
      this.outline.scale.setScalar(a.r);
    }
  }

  select(id: ObjectId | null) {
    this.selected = id;
    this.placeOutline();
    this.dirty = true;
  }

  setHidden(hidden: Set<ObjectId>) {
    this.hidden = hidden;
    for (const [id, list] of this.objects) for (const o of list) o.visible = !hidden.has(id);
    this.dirty = true;
  }

  setInset(on: boolean) {
    this.inset = on;
    this.dirty = true;
  }

  // ------------------------------------------------------------ view
  private area() {
    const box = new THREE.Box3();
    // the robot's own path is left out, so that two runs of one scenario get the same view
    for (const path of [[this.run.robot[0]], ...Object.values(this.run.people)]) for (const p of path) box.expandByPoint(new THREE.Vector3(p.x, p.y, 0));
    return { c: box.getCenter(new THREE.Vector3()), size: box.getSize(new THREE.Vector3()) };
  }

  setMode(mode: CameraMode) {
    this.mode = mode;
    this.steered = false;
    const { c, size } = this.area();
    const { aspect, fov } = this.camera;
    const half = Math.tan(THREE.MathUtils.degToRad(fov / 2));
    const { x, y } = this.rig.position;
    const yaw = this.rig.rotation.z;
    if (mode === 'follow') {
      this.controls.target.set(x + Math.cos(yaw) * 0.8, y + Math.sin(yaw) * 0.8, 0.7);
      this.camera.position.set(x - Math.cos(yaw) * 6, y - Math.sin(yaw) * 6, 3.6);
    } else if (mode === 'top') {
      // x points up on screen; 1.5 m of margin leaves room for the robot and the labels
      const height = Math.max(size.x / 2 + 1.5, (size.y / 2 + 1.5) / aspect) / half;
      this.controls.target.copy(c);
      this.camera.position.set(c.x - 0.02, c.y, height);
    } else {
      const span = Math.max(3.2, size.length());
      const away = Math.max(0.46 * span, (0.64 * span) / aspect) / half;
      this.controls.target.copy(c.setZ(0.6));
      this.camera.position.copy(c).addScaledVector(new THREE.Vector3(-0.56, -0.68, 0.47), away);
    }
    this.controls.update();
    this.dirty = true;
  }

  copyCamera(from: TwinScene) {
    this.camera.position.copy(from.camera.position);
    this.controls.target.copy(from.controls.target);
    this.camera.lookAt(this.controls.target);
    this.steered = true;
    this.dirty = true;
  }

  pick(x: number, y: number): ObjectId | null {
    const ray = new THREE.Raycaster();
    ray.layers.enable(ROBOT);
    ray.setFromCamera(new THREE.Vector2((x / this.size.w) * 2 - 1, 1 - (y / this.size.h) * 2), this.camera);
    const hit = ray.intersectObjects(this.scene.children, true).find((h) => {
      let o: THREE.Object3D | null = h.object;
      while (o) {
        if (!o.visible) return false;
        o = o.parent;
      }
      return h.object.userData.id && h.object.userData.id !== 'shade';
    });
    return hit?.object.userData.id ?? null;
  }

  resize(w: number, h: number) {
    if (w < 2 || h < 2) return;
    this.size = { w, h };
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    if (!this.steered) this.setMode(this.mode);
    this.dirty = true;
    this.render();
  }

  private labels(): Label[] {
    const out: Label[] = [];
    const row = this.run.states[indexAt(this.run.times, this.t)];
    const add = (id: ObjectId, text: string) => {
      const a = this.anchor(id);
      if (!a || this.hidden.has(id)) return;
      const v = new THREE.Vector3(a.p.x, a.p.y, a.top).project(this.camera);
      if (v.z < 1 && Math.abs(v.x) < 1.05 && Math.abs(v.y) < 1.05) out.push({ id, text, x: ((v.x + 1) / 2) * this.size.w, y: Math.max(24, ((1 - v.y) / 2) * this.size.h) });
    };
    add('robot', 'robot');
    for (const [name, p] of Object.entries(row.people)) add(`person:${name}`, `${name} · ${fmt(p.range_m, 2, ' m')} · ${fmt(p.bearing_deg, 0, '°')}`);
    return out;
  }

  private render() {
    const { renderer, size } = this;
    renderer.setScissorTest(false);
    renderer.setViewport(0, 0, size.w, size.h);
    renderer.clear();
    renderer.render(this.scene, this.camera);
    if (this.inset && size.w > 460) {
      const w = Math.min(INSET.max, INSET.share * size.w);
      const box = [size.w - INSET.margin - w, INSET.margin, w, w / this.robotCam.aspect] as const;
      renderer.setScissorTest(true);
      renderer.setScissor(...box);
      renderer.setViewport(...box);
      renderer.clear();
      renderer.render(this.scene, this.robotCam);
    }
    this.onLabels(this.labels());
    this.dirty = false;
  }

  private loop = () => {
    this.raf = requestAnimationFrame(this.loop);
    this.controls.update();
    if (this.dirty) this.render();
  };

  dispose() {
    cancelAnimationFrame(this.raf);
    this.controls.dispose();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      for (const x of [m.material ?? []].flat()) x.dispose();
    });
    this.renderer.dispose();
  }
}
