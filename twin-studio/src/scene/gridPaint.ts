// Draws one run of the grid view on a 2D canvas, seen from above. The 3D scene uses WebGL, and a
// page gets only about 16 WebGL canvases, so the grid draws its maps on plain 2D canvases.
import { indexAt, poseAt } from '../lib/derive';
import { toScreen, type Track, type View } from '../lib/grid';

/** The 3D scene's colours, so a run looks the same in both views. */
export const GRID_COLORS = {
  ground: '#15211f',
  robot: '#59e6a7',
  target: '#f2bd59',
  other: '#8ba09c',
  post: '#8b6b45',
  bush: '#3d7046',
  outOfView: '#eb6263',
};

const NEAR_M = 2.2; // the camera wedge the 3D scene draws on the ground

function line(ctx: CanvasRenderingContext2D, v: View, path: { x: number; y: number }[], upTo = path.length) {
  ctx.beginPath();
  for (let i = 0; i < upTo; i++) {
    const [sx, sy] = toScreen(v, path[i].x, path[i].y);
    if (i) ctx.lineTo(sx, sy);
    else ctx.moveTo(sx, sy);
  }
  ctx.stroke();
}

/** What does not move: ground, shade, posts and bushes, and every path drawn faint. */
export function paintStill(ctx: CanvasRenderingContext2D, track: Track, v: View, width: number, height: number) {
  ctx.fillStyle = GRID_COLORS.ground;
  ctx.fillRect(0, 0, width, height);
  for (const [x0, x1, f] of track.scene.shade) {
    const [a] = toScreen(v, x0, 0);
    const [b] = toScreen(v, x1, 0);
    ctx.fillStyle = `rgba(0,0,0,${0.55 * (1 - f)})`;
    ctx.fillRect(a, 0, b - a, height);
  }
  for (const [x, y, r] of track.scene.clutter) {
    const [sx, sy] = toScreen(v, x, y);
    ctx.fillStyle = r < 0.15 ? GRID_COLORS.post : GRID_COLORS.bush;
    ctx.beginPath();
    ctx.arc(sx, sy, Math.max(1.5, r * v.scale), 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.lineWidth = 1;
  ctx.globalAlpha = 0.3;
  for (const [name, path] of Object.entries(track.people)) {
    ctx.strokeStyle = name === track.target ? GRID_COLORS.target : GRID_COLORS.other;
    line(ctx, v, path);
  }
  ctx.strokeStyle = GRID_COLORS.robot;
  line(ctx, v, track.robot);
  ctx.globalAlpha = 1;
}

/** The moment t: the robot's trail so far, its camera wedge, the people and the gap to the target. */
export function paintMoment(ctx: CanvasRenderingContext2D, track: Track, v: View, t: number) {
  const i = indexAt(track.times, t);
  const robot = poseAt(track.robot, track.times, t);
  const [rx, ry] = toScreen(v, robot.x, robot.y);

  ctx.lineWidth = 1.5;
  ctx.strokeStyle = GRID_COLORS.robot;
  ctx.globalAlpha = 0.85;
  line(ctx, v, [...track.robot.slice(0, i + 1), robot]);
  ctx.globalAlpha = 1;

  // camera wedge: red while the target is outside the camera's angle
  const half = (track.scene.hfov_deg / 2) * (Math.PI / 180);
  const out = !track.inView[i];
  ctx.fillStyle = out ? GRID_COLORS.outOfView : GRID_COLORS.robot;
  ctx.globalAlpha = out ? 0.35 : 0.16;
  ctx.beginPath();
  ctx.moveTo(rx, ry);
  ctx.arc(rx, ry, NEAR_M * v.scale, -robot.yaw - half, -robot.yaw + half);
  ctx.closePath();
  ctx.fill();
  ctx.globalAlpha = 1;

  const radius = Math.max(2.5, track.scene.person_radius_m * v.scale);
  const target = poseAt(track.people[track.target], track.times, t);
  const [tx, ty] = toScreen(v, target.x, target.y);
  ctx.setLineDash([3, 3]);
  ctx.lineWidth = 1;
  ctx.strokeStyle = GRID_COLORS.target;
  ctx.beginPath();
  ctx.moveTo(rx, ry);
  ctx.lineTo(tx, ty);
  ctx.stroke();
  ctx.setLineDash([]);

  for (const name of Object.keys(track.people)) {
    const p = name === track.target ? target : poseAt(track.people[name], track.times, t);
    const [sx, sy] = toScreen(v, p.x, p.y);
    ctx.fillStyle = name === track.target ? GRID_COLORS.target : GRID_COLORS.other;
    ctx.strokeStyle = GRID_COLORS.ground; // a ring keeps a person apart from a path or the wedge under them
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(sx, sy, radius, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }

  // the robot: a triangle that points the way it faces
  const size = Math.max(5, 0.3 * v.scale);
  ctx.save();
  ctx.translate(rx, ry);
  ctx.rotate(-robot.yaw);
  ctx.fillStyle = GRID_COLORS.robot;
  ctx.strokeStyle = GRID_COLORS.ground;
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(size, 0);
  ctx.lineTo(-size * 0.7, size * 0.65);
  ctx.lineTo(-size * 0.7, -size * 0.65);
  ctx.closePath();
  ctx.fill();
  ctx.stroke();
  ctx.restore();
}
