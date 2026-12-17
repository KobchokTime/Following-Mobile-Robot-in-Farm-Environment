// Every run in one world, the way Isaac Lab clones one environment many times over a ground plane.
// It replays runs that have finished; nothing here runs the simulator or talks to a robot.
//
// A hundred runs cost about twenty draw calls: each kind of thing (robots, people, posts, bushes,
// camera wedges, paths) is one InstancedMesh or one merged line for all runs together.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CAMERA_HALF_DEG, indexAt, poseAt } from '../lib/derive';
import type { FieldLayout, Plot, Track } from '../lib/grid';
import { GRID_COLORS } from './gridPaint';
import { bake, makeClutter, makePerson, makeRobot, sector } from './models';

export type EnvState = 'pass' | 'fail' | 'making' | 'broken' | 'loading';

export interface FieldEnv {
  id: string;
  plot: Plot;
  track: Track | null;
  state: EnvState;
  /** 0 to 1 while the run is being made. */
  progress: number;
}

export interface FieldLabel {
  key: string;
  x: number;
  y: number;
  /** Width on screen of the group's block of plots, px. */
  w: number;
}

const BACKGROUND = '#121b19';
const TILE: Record<EnvState, string> = { pass: '#2b3a35', fail: '#3a2c2e', making: '#1f2a27', broken: '#2a1f21', loading: '#1f2a27' };
const EDGE: Record<EnvState, string> = { pass: '#4b5f59', fail: '#eb6263', making: '#33433f', broken: '#8a4446', loading: '#33433f' };
const PEOPLE_PER_ENV = 4;
const ROBOT = { wheel: 0.085, track: 0.4, camera: 0.5 }; // the twin's robot (run.json scene.robot)
const Z = new THREE.Vector3(0, 0, 1);

/** A line whose points are hidden until the clock reaches the time stored with each of them. */
function trailMaterial(color: string, opacity: number) {
  return new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uColor: { value: new THREE.Color(color) }, uOpacity: { value: opacity } },
    vertexShader: `attribute float aTime; varying float vTime;
      void main() { vTime = aTime; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `uniform float uTime; uniform vec3 uColor; uniform float uOpacity; varying float vTime;
      void main() { if (vTime > uTime) discard; gl_FragColor = vec4(uColor, uOpacity); }`,
    transparent: true,
    depthWrite: false,
  });
}

function instanced(geo: THREE.BufferGeometry, material: THREE.Material, count: number) {
  const m = new THREE.InstancedMesh(geo, material, Math.max(1, count));
  m.count = count;
  m.frustumCulled = false; // the instances spread far past the geometry's own bounds
  return m;
}

export class FieldScene {
  onLabels: (labels: FieldLabel[]) => void = () => {};
  private renderer: THREE.WebGLRenderer;
  private scene = new THREE.Scene();
  private camera = new THREE.PerspectiveCamera(35, 1, 0.1, 4000);
  private controls: OrbitControls;
  private size = { w: 1, h: 1 };
  private raf = 0;
  private dirty = true;
  private steered = false;
  private flight: { from: [THREE.Vector3, THREE.Vector3]; to: [THREE.Vector3, THREE.Vector3]; start: number } | null = null;
  private t = 0;

  private envs: FieldEnv[] = [];
  private layout: FieldLayout = { plots: [], heads: [], width: 0, height: 0 };
  private builtKey = '';
  private sized = '';
  /** Rebuilt whenever the set of runs changes. */
  private built = new THREE.Group();
  private moving: {
    robots: THREE.InstancedMesh;
    arrows: THREE.InstancedMesh;
    wedges: THREE.InstancedMesh;
    target: THREE.InstancedMesh;
    others: THREE.InstancedMesh;
    discs: THREE.InstancedMesh;
    gaps: THREE.LineSegments;
    trail: THREE.ShaderMaterial;
    bars: THREE.InstancedMesh;
  } | null = null;
  private tiles: THREE.InstancedMesh | null = null;
  private hoverBox: THREE.LineLoop;
  private focusBox: THREE.LineLoop;
  private hovered = -1;
  /** By id, since the order of the runs changes as they arrive. */
  private focused: string | null = null;

  // shared shapes, made once
  private shapes = {
    robot: bake(makeRobot(ROBOT.wheel, ROBOT.track, ROBOT.camera).group),
    target: bake(makePerson(GRID_COLORS.target, 1.7, 0.2, false).group),
    other: bake(makePerson(GRID_COLORS.other, 1.7, 0.2, false).group),
    bush: bake(makeClutter(1)),
    post: new THREE.CylinderGeometry(1, 1, 1.1, 12).rotateX(Math.PI / 2).translate(0, 0, 0.55),
    wedge: sector(CAMERA_HALF_DEG, 0.3, 2.2),
    arrow: new THREE.ShapeGeometry(new THREE.Shape([new THREE.Vector2(0.62, 0), new THREE.Vector2(-0.38, 0.34), new THREE.Vector2(-0.38, -0.34)])),
    disc: new THREE.CircleGeometry(1, 24),
    tile: new THREE.PlaneGeometry(1, 1),
    box: new THREE.BoxGeometry(1, 1, 1),
  };
  private paint = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.7, metalness: 0.05 });

  constructor(canvas: HTMLCanvasElement) {
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.scene.background = new THREE.Color(BACKGROUND);
    this.camera.up.set(0, 0, 1);
    this.scene.add(new THREE.HemisphereLight('#e6f2ee', '#33443e', 2.1));
    const sun = new THREE.DirectionalLight('#fff3dc', 2.2);
    sun.position.set(-3, -6, 11);
    this.scene.add(sun, this.built);

    const box = () => {
      const g = new THREE.BufferGeometry().setFromPoints([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]].map(([x, y]) => new THREE.Vector3(x, y, 0)));
      return g;
    };
    this.hoverBox = new THREE.LineLoop(box(), new THREE.LineBasicMaterial({ color: '#c9d6d2' }));
    this.focusBox = new THREE.LineLoop(box(), new THREE.LineBasicMaterial({ color: GRID_COLORS.robot }));
    for (const b of [this.hoverBox, this.focusBox]) {
      b.visible = false;
      b.renderOrder = 5;
      this.scene.add(b);
    }

    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.12;
    this.controls.maxPolarAngle = Math.PI / 2 - 0.04;
    this.controls.minDistance = 1.5;
    this.controls.maxDistance = 1500;
    this.controls.zoomToCursor = true;
    this.controls.addEventListener('start', () => {
      this.steered = true;
      this.flight = null;
    });
    this.controls.addEventListener('change', () => (this.dirty = true));
    this.loop();
  }

  // ------------------------------------------------------------ building
  /** Put these runs on the ground. Cheap when only progress changed. */
  setEnvs(envs: FieldEnv[], layout: FieldLayout) {
    const key = envs.map((e) => `${e.id}:${e.track ? 1 : 0}:${e.state}:${e.plot.x.toFixed(2)},${e.plot.y.toFixed(2)}`).join('|');
    this.envs = envs;
    this.layout = layout;
    if (key !== this.builtKey) {
      this.builtKey = key;
      this.build();
    }
    this.placeBars();
    const sized = `${layout.width.toFixed(1)}x${layout.height.toFixed(1)}`;
    if (sized !== this.sized) {
      this.sized = sized;
      if (!this.steered) this.home(false);
    }
    this.setTime(this.t);
  }

  private build() {
    for (const o of [...this.built.children]) {
      this.built.remove(o);
      o.traverse((c) => {
        const m = c as THREE.Mesh;
        // shared shapes stay; per-build geometry and materials go
        if (m.geometry && !Object.values(this.shapes).includes(m.geometry)) m.geometry.dispose();
        for (const x of [m.material ?? []].flat()) if (x !== this.paint) x.dispose();
      });
    }
    const { envs, layout } = this;
    const n = envs.length;
    const m4 = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const v = new THREE.Vector3();
    const s = new THREE.Vector3();
    const put = (mesh: THREE.InstancedMesh, i: number, x: number, y: number, z: number, sx: number, sy: number, sz: number, yaw = 0) => {
      mesh.setMatrixAt(i, m4.compose(v.set(x, y, z), q.setFromAxisAngle(Z, yaw), s.set(sx, sy, sz)));
    };

    // a ground to the horizon with a 2 m grid, then one tile per run with an edge that says how it ended
    const span = Math.max(layout.width, layout.height, 20);
    const ground = new THREE.Mesh(this.shapes.tile, new THREE.MeshStandardMaterial({ color: '#17211e', roughness: 1 }));
    ground.scale.set(span * 12, span * 12, 1);
    ground.position.set(layout.width / 2, -layout.height / 2, -0.03);
    const cells = Math.ceil((span + 40) / 4) * 2;
    const lines = new THREE.GridHelper(cells * 2, cells, '#34453f', '#34453f');
    lines.rotation.x = Math.PI / 2;
    lines.position.set(Math.round(layout.width / 2 / 2) * 2, Math.round(-layout.height / 2 / 2) * 2, -0.025);
    this.built.add(ground, lines);
    this.scene.fog = new THREE.Fog(BACKGROUND, span * 1.6, span * 5);

    const basic = () => new THREE.MeshBasicMaterial({ color: '#ffffff' });
    const edges = instanced(this.shapes.tile, basic(), n);
    const tiles = instanced(this.shapes.tile, new THREE.MeshStandardMaterial({ color: '#ffffff', roughness: 1 }), n);
    const color = new THREE.Color();
    envs.forEach((e, i) => {
      const { cx, cy, w, h } = e.plot;
      put(edges, i, cx, cy, -0.01, w + 0.36, h + 0.36, 1);
      edges.setColorAt(i, color.set(EDGE[e.state]));
      put(tiles, i, cx, cy, 0, w, h, 1);
      tiles.setColorAt(i, color.set(TILE[e.state]));
    });
    this.built.add(edges, tiles);
    this.tiles = tiles;

    // shade, posts and bushes of each run, clipped to its plot
    const shade: [number, number, number, number, THREE.Color][] = [];
    const posts: [number, number, number][] = [];
    const bushes: [number, number, number][] = [];
    for (const e of envs) {
      if (!e.track) continue;
      const { cx, cy, w, h, x, y } = e.plot;
      for (const [x0, x1, f] of e.track.scene.shade) {
        const a = Math.max(cx - w / 2, x + x0);
        const b = Math.min(cx + w / 2, x + x1);
        if (b > a) shade.push([(a + b) / 2, cy, b - a, h, new THREE.Color(TILE[e.state]).lerp(new THREE.Color('#000000'), 0.55 * (1 - f))]);
      }
      for (const [px, py, r] of e.track.scene.clutter) {
        if (Math.abs(x + px - cx) > w / 2 || Math.abs(y + py - cy) > h / 2) continue;
        (r < 0.15 ? posts : bushes).push([x + px, y + py, r]);
      }
    }
    const shadeMesh = instanced(this.shapes.tile, basic(), shade.length);
    shade.forEach(([sx, sy, sw, sh, c], i) => {
      put(shadeMesh, i, sx, sy, 0.004, sw, sh, 1);
      shadeMesh.setColorAt(i, c);
    });
    const postMesh = instanced(this.shapes.post, new THREE.MeshStandardMaterial({ color: GRID_COLORS.post, roughness: 0.95 }), posts.length);
    posts.forEach(([px, py, r], i) => put(postMesh, i, px, py, 0, r, r, 1));
    const bushMesh = instanced(this.shapes.bush, this.paint, bushes.length);
    bushes.forEach(([px, py, r], i) => put(bushMesh, i, px, py, 0, r, r, r));
    this.built.add(shadeMesh, postMesh, bushMesh);

    // every robot's whole path, faint, and the part already driven, bright
    const points: number[] = [];
    const times: number[] = [];
    for (const e of envs) {
      if (!e.track) continue;
      const { robot, times: ts } = e.track;
      for (let i = 0; i + 1 < robot.length; i++) {
        points.push(e.plot.x + robot[i].x, e.plot.y + robot[i].y, 0.03, e.plot.x + robot[i + 1].x, e.plot.y + robot[i + 1].y, 0.03);
        times.push(ts[i], ts[i + 1]);
      }
    }
    const pathGeo = new THREE.BufferGeometry();
    pathGeo.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
    pathGeo.setAttribute('aTime', new THREE.Float32BufferAttribute(times, 1));
    const faint = new THREE.LineSegments(pathGeo, new THREE.LineBasicMaterial({ color: GRID_COLORS.robot, transparent: true, opacity: 0.16, depthWrite: false }));
    const trail = trailMaterial(GRID_COLORS.robot, 0.95);
    const driven = new THREE.LineSegments(pathGeo, trail);
    for (const l of [faint, driven]) l.frustumCulled = false;
    this.built.add(faint, driven);

    // what moves: robots, people, camera wedges and the line from each robot to its target
    const robots = instanced(this.shapes.robot, this.paint, n);
    const arrows = instanced(this.shapes.arrow, new THREE.MeshBasicMaterial({ color: GRID_COLORS.robot }), n);
    const wedges = instanced(this.shapes.wedge, new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.3, side: THREE.DoubleSide, depthWrite: false }), n);
    const target = instanced(this.shapes.target, this.paint, n);
    const others = instanced(this.shapes.other, this.paint, n * PEOPLE_PER_ENV);
    const discs = instanced(this.shapes.disc, new THREE.MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.85, depthWrite: false }), n * (PEOPLE_PER_ENV + 1));
    const gapGeo = new THREE.BufferGeometry();
    gapGeo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 6), 3));
    const gaps = new THREE.LineSegments(gapGeo, new THREE.LineBasicMaterial({ color: GRID_COLORS.target, transparent: true, opacity: 0.6 }));
    gaps.frustumCulled = false;
    const bars = instanced(this.shapes.box, basic(), n * 2);
    for (const o of [wedges, discs]) o.renderOrder = 2;
    this.built.add(robots, arrows, wedges, target, others, discs, gaps, bars);
    this.moving = { robots, arrows, wedges, target, others, discs, gaps, trail, bars };
    this.hovered = -1;
    this.placeBox(this.hoverBox, -1);
    this.placeBox(this.focusBox, envs.findIndex((e) => e.id === this.focused));
    this.dirty = true;
  }

  /** Progress bars on the plots of runs still being made. */
  private placeBars() {
    const bars = this.moving?.bars;
    if (!bars) return;
    const m4 = new THREE.Matrix4();
    const color = new THREE.Color();
    let k = 0;
    for (const e of this.envs) {
      if (e.state !== 'making') continue;
      const { cx, cy, w } = e.plot;
      const len = w * 0.6;
      bars.setMatrixAt(k, m4.makeScale(len, 0.5, 0.06).setPosition(cx, cy, 0.05));
      bars.setColorAt(k++, color.set('#0d1412'));
      const done = Math.max(0.02, e.progress) * len;
      bars.setMatrixAt(k, m4.makeScale(done, 0.5, 0.08).setPosition(cx - len / 2 + done / 2, cy, 0.06));
      bars.setColorAt(k++, color.set(GRID_COLORS.robot));
    }
    bars.count = k;
    bars.instanceMatrix.needsUpdate = true;
    if (bars.instanceColor) bars.instanceColor.needsUpdate = true;
    this.dirty = true;
  }

  // ------------------------------------------------------------ the clock
  setTime(t: number) {
    this.t = t;
    const mv = this.moving;
    if (!mv) return;
    const m4 = new THREE.Matrix4();
    const q = new THREE.Quaternion();
    const v = new THREE.Vector3();
    const one = new THREE.Vector3(1, 1, 1);
    const flat = new THREE.Vector3();
    const red = new THREE.Color(GRID_COLORS.outOfView);
    const green = new THREE.Color(GRID_COLORS.robot);
    const amber = new THREE.Color(GRID_COLORS.target);
    const grey = new THREE.Color(GRID_COLORS.other);
    const gap = mv.gaps.geometry.getAttribute('position') as THREE.BufferAttribute;
    let robots = 0;
    let others = 0;
    let discs = 0;
    for (const e of this.envs) {
      const tr = e.track;
      if (!tr || e.state === 'making' || e.state === 'broken') continue;
      const at = Math.min(t, tr.duration); // a shorter run stays on its last moment
      const r = poseAt(tr.robot, tr.times, at);
      const x = e.plot.x + r.x;
      const y = e.plot.y + r.y;
      q.setFromAxisAngle(Z, r.yaw);
      mv.robots.setMatrixAt(robots, m4.compose(v.set(x, y, 0), q, one));
      mv.arrows.setMatrixAt(robots, m4.compose(v.set(x, y, 0.015), q, one));
      mv.wedges.setMatrixAt(robots, m4.compose(v.set(x, y, 0.02), q, one));
      mv.wedges.setColorAt(robots, tr.inView[indexAt(tr.times, at)] ? green : red);
      let kept = 0;
      for (const [name, path] of Object.entries(tr.people)) {
        const p = poseAt(path, tr.times, at);
        const px = e.plot.x + p.x;
        const py = e.plot.y + p.y;
        q.setFromAxisAngle(Z, p.yaw);
        if (name === tr.target) {
          mv.target.setMatrixAt(robots, m4.compose(v.set(px, py, 0), q, one));
          gap.setXYZ(robots * 2, x, y, 0.05);
          gap.setXYZ(robots * 2 + 1, px, py, 0.05);
        } else if (kept++ < PEOPLE_PER_ENV) {
          mv.others.setMatrixAt(others++, m4.compose(v.set(px, py, 0), q, one));
        } else continue;
        mv.discs.setMatrixAt(discs, m4.compose(v.set(px, py, 0.012), q.identity(), flat.set(tr.scene.person_radius_m, tr.scene.person_radius_m, 1)));
        mv.discs.setColorAt(discs++, name === tr.target ? amber : grey);
      }
      robots++;
    }
    for (const m of [mv.robots, mv.arrows, mv.wedges, mv.target]) {
      m.count = robots;
      m.instanceMatrix.needsUpdate = true;
    }
    mv.others.count = others;
    mv.others.instanceMatrix.needsUpdate = true;
    mv.discs.count = discs;
    mv.discs.instanceMatrix.needsUpdate = true;
    for (const m of [mv.wedges, mv.discs]) if (m.instanceColor) m.instanceColor.needsUpdate = true;
    mv.gaps.geometry.setDrawRange(0, robots * 2);
    gap.needsUpdate = true;
    mv.trail.uniforms.uTime.value = t;
    this.dirty = true;
  }

  // ------------------------------------------------------------ camera
  /** Camera and target that show this rectangle of ground whole, from the direction `dir`: the nearest distance at which its corners fit. */
  private frame(cx: number, cy: number, w: number, h: number, dir = new THREE.Vector3(-0.3, -0.75, 0.7)) {
    const target = new THREE.Vector3(cx, cy, 0);
    dir.normalize();
    const corners = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sy]) => new THREE.Vector3(cx + (sx * w) / 2, cy + (sy * h) / 2, 0));
    const probe = this.camera.clone();
    const fits = (away: number) => {
      probe.position.copy(target).addScaledVector(dir, away);
      probe.lookAt(target);
      probe.updateMatrixWorld();
      return corners.every((c) => {
        const p = c.clone().project(probe);
        return p.z < 1 && Math.abs(p.x) < 0.9 && Math.abs(p.y) < 0.86;
      });
    };
    let near = 1;
    let far = Math.hypot(w, h) * 4 + 10;
    for (let i = 0; i < 24; i++) {
      const mid = (near + far) / 2;
      if (fits(mid)) far = mid;
      else near = mid;
    }
    return [target.clone().addScaledVector(dir, far), target] as [THREE.Vector3, THREE.Vector3];
  }

  private fly(to: [THREE.Vector3, THREE.Vector3], animate: boolean) {
    if (!animate) {
      this.camera.position.copy(to[0]);
      this.controls.target.copy(to[1]);
      this.controls.update();
      this.dirty = true;
      return;
    }
    this.flight = { from: [this.camera.position.clone(), this.controls.target.clone()], to, start: performance.now() };
  }

  /** The whole field, from a corner, as Isaac Lab opens. */
  home(animate = true) {
    const { width, height } = this.layout;
    if (!width) return;
    this.steered = false;
    this.fly(this.frame(width / 2, -height / 2, width, height), animate);
  }

  /** Fly down to one run. */
  focus(index: number) {
    const e = this.envs[index];
    this.focused = e?.id ?? null;
    this.placeBox(this.focusBox, index);
    if (!e) return;
    this.steered = true;
    this.fly(this.frame(e.plot.cx, e.plot.cy, e.plot.w, e.plot.h, new THREE.Vector3(-0.2, -0.8, 0.75)), true);
  }

  /** Move over the ground with the keyboard: forward is where the camera looks. */
  walk(forward: number, right: number) {
    const look = this.controls.target.clone().sub(this.camera.position).setZ(0);
    if (look.lengthSq() < 1e-6) look.set(0, 1, 0);
    look.normalize();
    const side = new THREE.Vector3(look.y, -look.x, 0);
    const step = Math.max(0.5, this.camera.position.distanceTo(this.controls.target) * 0.04);
    const move = look.multiplyScalar(forward * step).addScaledVector(side, right * step);
    this.camera.position.add(move);
    this.controls.target.add(move);
    this.steered = true;
    this.flight = null;
    this.dirty = true;
  }

  // ------------------------------------------------------------ picking
  /** Which run's plot is under this point of the canvas. */
  pick(x: number, y: number): number {
    if (!this.tiles) return -1;
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2((x / this.size.w) * 2 - 1, 1 - (y / this.size.h) * 2), this.camera);
    const hit = ray.intersectObject(this.tiles, false)[0];
    return hit?.instanceId ?? -1;
  }

  hover(index: number) {
    if (index === this.hovered) return;
    this.hovered = index;
    this.placeBox(this.hoverBox, index);
  }

  private placeBox(box: THREE.LineLoop, index: number) {
    const e = this.envs[index];
    box.visible = Boolean(e);
    if (e) {
      box.position.set(e.plot.cx, e.plot.cy, 0.08);
      box.scale.set(e.plot.w + 0.36, e.plot.h + 0.36, 1);
    }
    this.dirty = true;
  }

  /** Screen point of a ground point, or null when it is off screen. */
  private project(x: number, y: number): { x: number; y: number } | null {
    const p = new THREE.Vector3(x, y, 0).project(this.camera);
    if (p.z > 1 || p.z < -1) return null;
    return { x: ((p.x + 1) / 2) * this.size.w, y: ((1 - p.y) / 2) * this.size.h };
  }

  private labels(): FieldLabel[] {
    const out: FieldLabel[] = [];
    for (const h of this.layout.heads) {
      const a = this.project(h.x, h.y);
      const b = this.project(h.x + h.w, h.y);
      if (!a || !b || a.y < 0 || a.y > this.size.h || b.x < 0 || a.x > this.size.w) continue;
      out.push({ key: h.key, x: a.x, y: a.y, w: Math.hypot(b.x - a.x, b.y - a.y) });
    }
    return out;
  }

  resize(w: number, h: number) {
    if (w < 2 || h < 2) return;
    this.size = { w, h };
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    if (!this.steered) this.home(false);
    this.dirty = true;
  }

  private loop = () => {
    this.raf = requestAnimationFrame(this.loop);
    if (this.flight) {
      const k = Math.min(1, (performance.now() - this.flight.start) / 650);
      const ease = 1 - (1 - k) ** 3;
      this.camera.position.lerpVectors(this.flight.from[0], this.flight.to[0], ease);
      this.controls.target.lerpVectors(this.flight.from[1], this.flight.to[1], ease);
      if (k === 1) this.flight = null;
      this.dirty = true;
    }
    this.controls.update();
    if (!this.dirty) return;
    this.renderer.render(this.scene, this.camera);
    this.onLabels(this.labels());
    this.dirty = false;
  };

  dispose() {
    cancelAnimationFrame(this.raf);
    this.controls.dispose();
    this.scene.traverse((o) => {
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      for (const x of [m.material ?? []].flat()) x.dispose();
    });
    for (const g of Object.values(this.shapes)) g.dispose();
    this.renderer.dispose();
  }
}
