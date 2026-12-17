// Simple shapes for the things the 2D simulator knows as points and circles. Heights are for looks only.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const mat = (color: THREE.ColorRepresentation, roughness = 0.75, metalness = 0.05) =>
  new THREE.MeshStandardMaterial({ color, roughness, metalness });

function mesh(geo: THREE.BufferGeometry, material: THREE.Material, x = 0, y = 0, z = 0): THREE.Mesh {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

export interface RobotModel {
  group: THREE.Group;
  wheels: [THREE.Object3D, THREE.Object3D];
}

/** 0.52 x 0.47 m footprint (follow_stop_node.py), wheels from world.py. Sensors sit at the robot's centre, as simulated. */
export function makeRobot(wheelRadius: number, track: number, cameraHeight: number): RobotModel {
  const group = new THREE.Group();
  const shell = mat('#d9e4e0', 0.5);
  const dark = mat('#1b2422', 0.6);
  const green = mat('#2fb57f', 0.5);
  group.add(mesh(new THREE.BoxGeometry(0.52, 0.33, 0.1), shell, 0, 0, 0.14));
  group.add(mesh(new THREE.BoxGeometry(0.46, 0.29, 0.03), dark, 0, 0, 0.205));
  group.add(mesh(new THREE.BoxGeometry(0.02, 0.33, 0.05), green, 0.265, 0, 0.14));
  const wheels = [1, -1].map((side) => {
    const hub = new THREE.Group();
    hub.position.set(0, (side * track) / 2, wheelRadius);
    const tyre = mesh(new THREE.CylinderGeometry(wheelRadius, wheelRadius, 0.06, 28), dark);
    const spoke = mesh(new THREE.BoxGeometry(wheelRadius * 1.3, 0.064, 0.018), shell);
    hub.add(tyre, spoke);
    group.add(hub);
    return hub;
  }) as unknown as [THREE.Object3D, THREE.Object3D];
  for (const x of [0.2, -0.2]) group.add(mesh(new THREE.SphereGeometry(0.035, 16, 12), dark, x, 0, 0.035));
  const mast = mesh(new THREE.CylinderGeometry(0.012, 0.012, cameraHeight - 0.22, 12), shell, -0.06, 0, (cameraHeight + 0.22) / 2);
  mast.rotation.x = Math.PI / 2;
  group.add(mast);
  const lidar = mesh(new THREE.CylinderGeometry(0.04, 0.045, 0.05, 24), dark, 0.04, 0, 0.245);
  lidar.rotation.x = Math.PI / 2;
  group.add(lidar);
  group.add(mesh(new THREE.BoxGeometry(0.035, 0.1, 0.035), dark, -0.03, 0, cameraHeight));
  const lens = mesh(new THREE.CylinderGeometry(0.011, 0.011, 0.01, 16), green, -0.008, 0, cameraHeight);
  lens.rotation.z = Math.PI / 2;
  group.add(lens);
  return { group, wheels };
}

export interface PersonModel {
  group: THREE.Group;
  swing: THREE.Object3D[]; // left leg, right leg, left arm, right arm
}

export function makePerson(shirt: string, height: number, radius: number, faded: boolean): PersonModel {
  const group = new THREE.Group();
  const look = (color: THREE.ColorRepresentation) => {
    const m = mat(color, 0.85);
    if (faded) Object.assign(m, { transparent: true, opacity: 0.55 });
    return m;
  };
  const top = look(shirt);
  const trousers = look('#33403d');
  const skin = look('#b98e6f');
  const s = height / 1.7;
  const torso = mesh(new THREE.CapsuleGeometry(0.15 * s, 0.34 * s, 6, 18), top, 0, 0, 1.12 * s);
  torso.rotation.x = Math.PI / 2;
  torso.scale.set(0.8, 1, 1.15);
  group.add(torso, mesh(new THREE.SphereGeometry(0.105 * s, 22, 18), skin, 0, 0, 1.59 * s));
  const limb = (y: number, z: number, length: number, r: number, m: THREE.Material) => {
    const pivot = new THREE.Group();
    pivot.position.set(0, y * s, z * s);
    const part = mesh(new THREE.CapsuleGeometry(r * s, length * s, 4, 12), m, 0, 0, (-length / 2 - r / 2) * s);
    part.rotation.x = Math.PI / 2;
    pivot.add(part);
    group.add(pivot);
    return pivot;
  };
  const swing = [
    limb(0.085, 0.84, 0.66, 0.062, trousers), limb(-0.085, 0.84, 0.66, 0.062, trousers),
    limb(0.215, 1.33, 0.46, 0.042, top), limb(-0.215, 1.33, 0.46, 0.042, top),
  ];
  const ring = new THREE.Mesh(new THREE.RingGeometry(radius - 0.012, radius, 48),
    new THREE.MeshBasicMaterial({ color: shirt, transparent: true, opacity: 0.9, side: THREE.DoubleSide }));
  ring.position.z = 0.012;
  ring.name = 'footprint';
  group.add(ring);
  return { group, swing };
}

export function makeClutter(r: number): THREE.Object3D {
  if (r < 0.15) return mesh(new THREE.CylinderGeometry(r, r, 1.1, 16).rotateX(Math.PI / 2), mat('#8b6b45', 0.95), 0, 0, 0.55);
  const bush = new THREE.Group();
  for (const [x, y, z, k] of [[0, 0, 0.7, 1], [0.35, 0.2, 0.45, 0.62], [-0.3, 0.3, 0.4, 0.6], [0.05, -0.4, 0.42, 0.58]]) {
    bush.add(mesh(new THREE.IcosahedronGeometry(r * k, 2), mat('#3d7046', 0.95), x * r, y * r, z * r));
  }
  return bush;
}

/** A flat sector in front of the robot, from r0 to r1. */
export function sector(halfDeg: number, r0: number, r1: number): THREE.BufferGeometry {
  const a = THREE.MathUtils.degToRad(halfDeg);
  return new THREE.RingGeometry(r0, r1, 48, 1, -a, 2 * a);
}

export function lineOf(points: THREE.Vector3[], color: THREE.ColorRepresentation, dashed = false, opacity = 1): THREE.Line {
  const geo = new THREE.BufferGeometry().setFromPoints(points);
  const line = new THREE.Line(geo, dashed
    ? new THREE.LineDashedMaterial({ color, dashSize: 0.14, gapSize: 0.1, transparent: true, opacity })
    : new THREE.LineBasicMaterial({ color, transparent: true, opacity }));
  if (dashed) line.computeLineDistances();
  return line;
}

/**
 * One geometry with the model's colours in its vertices, so that a hundred copies can be drawn as one
 * InstancedMesh. Moving parts (legs, wheels) stay where the model built them.
 */
export function bake(model: THREE.Object3D): THREE.BufferGeometry {
  model.updateMatrixWorld(true);
  const parts: THREE.BufferGeometry[] = [];
  model.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh || o.name === 'footprint') return;
    const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone();
    g.deleteAttribute('uv');
    g.applyMatrix4(m.matrixWorld);
    const c = (m.material as THREE.MeshStandardMaterial).color ?? new THREE.Color('#ffffff');
    const n = g.getAttribute('position').count;
    const colors = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) colors.set([c.r, c.g, c.b], i * 3);
    g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    parts.push(g);
  });
  const out = mergeGeometries(parts);
  for (const p of parts) p.dispose();
  return out;
}
