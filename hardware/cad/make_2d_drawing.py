#!/usr/bin/env python3
"""Generate 2D CAD drawings (DXF + PDF/PNG preview) of the cargo follower frame.

Layout A: based on the advisor robot (drive wheels at one end, 2 rigid casters).
Layout B: centre drive wheels, 4 sprung casters.

Coordinates follow ROS REP-103, origin on the ground under the drive axle centre
(rotation centre): +X forward, +Y left, +Z up, millimetres.

Usage: python3 make_2d_drawing.py [outdir]
"""
import math
import sys
from pathlib import Path

import ezdxf
from ezdxf.addons.drawing import matplotlib as dxfplot
from ezdxf.enums import TextEntityAlignment

# ---------------- parameters (keep in sync with freecad_frame_prompt.md) ----
P = dict(
    body_L=520, body_W=470, prof=20,
    wheel_D=172, wheel_Wd=60,          # wheel_Wd ASSUMED
    rail_in_Y=155,
    caster_H=125, caster_wheel_D=100, caster_swivel_R=62,  # caster_H ASSUMED
    deck_low_Z=125, deck_up_Z=330, tray_t=3, tray_lip=50,
    lidar_Z=750, cam_Z=620, handle_Z=700, cargo_max_Z=700,
    axle_from_end=100,                 # layout A, ASSUMED: measure advisor robot
    spin_R_code=400, aisle_W=900,
)
ASSUMED = [
    "wheel width 60 (need installation drawing from s2ins)",
    "caster mounting height 125",
    "layout A: drive wheels at REAR, axle 100 from rear end (measure advisor robot)",
    "battery 180x130x170, ZLAC 160x100x45, N100 115x110x45",
    "T-mini Pro body dia 40 x 35",
]


class Sheet:
    def __init__(self, title):
        self.doc = ezdxf.new("R2010", setup=True)
        self.msp = self.doc.modelspace()
        self.doc.header["$LTSCALE"] = 8
        layers = {
            "FRAME": 8, "WHEEL": 7, "CASTER": 7, "SPRING": 1, "CARGO": 3,
            "ELEC": 5, "SENSOR": 30, "ESTOP": 1, "CHECK": 1, "DIM": 7,
            "TEXT": 7, "GROUND": 7, "AXIS": 2,
        }
        for name, color in layers.items():
            self.doc.layers.add(name, color=color)
        self.title = title

    def rect(self, x0, y0, x1, y1, layer, dashed=False):
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        attribs = {"layer": layer, "closed": True}
        if dashed:
            attribs["linetype"] = "DASHED"
        self.msp.add_lwpolyline(pts, dxfattribs=attribs)

    def circle(self, c, r, layer, dashed=False):
        a = {"layer": layer}
        if dashed:
            a["linetype"] = "DASHED"
        self.msp.add_circle(c, r, dxfattribs=a)

    def line(self, p, q, layer, ltype=None):
        a = {"layer": layer}
        if ltype:
            a["linetype"] = ltype
        self.msp.add_line(p, q, dxfattribs=a)

    def text(self, s, p, h=14, layer="TEXT", align=TextEntityAlignment.LEFT):
        self.msp.add_text(s, height=h, dxfattribs={"layer": layer}).set_placement(p, align=align)

    def dim(self, p1, p2, base, angle=0):
        d = self.msp.add_linear_dim(
            base=base, p1=p1, p2=p2, angle=angle, dimstyle="EZDXF",
            override={"dimtxt": 14, "dimasz": 10, "dimexe": 5, "dimexo": 4, "dimgap": 3, "dimlfac": 1.0, "dimdec": 0},
            dxfattribs={"layer": "DIM"})
        d.render()


def build(layout):
    L, W = P["body_L"], P["body_W"]
    if layout == "A":
        x0 = -P["axle_from_end"]
        x1 = x0 + L
    else:
        x0, x1 = -L / 2, L / 2
    ry = P["rail_in_Y"]
    zl, zu = P["deck_low_Z"], P["deck_up_Z"]
    tray_top = zu + 20 + P["tray_t"]
    r_w = P["wheel_D"] / 2
    lidar_z0 = P["lidar_Z"] - 18
    lidar_z1 = P["lidar_Z"] + 17

    # boxes: (name, layer, xmin, xmax, ymin, ymax, zmin, zmax, hidden_in_top)
    B = []
    def box(n, layer, xa, xb, ya, yb, za, zb, hidden=False):
        B.append((n, layer, xa, xb, ya, yb, za, zb, hidden))

    for (za, zb, tag, hid) in ((zl, zl + 20, "low", True), (zu, zu + 20, "up", True)):
        box(f"{tag} cross rear", "FRAME", x0, x0 + 20, -W / 2, W / 2, za, zb, hid)
        box(f"{tag} cross front", "FRAME", x1 - 20, x1, -W / 2, W / 2, za, zb, hid)
        for s in (1, -1):
            box(f"{tag} rail", "FRAME", x0 + 20, x1 - 20, s * ry - 10, s * ry + 10, za, zb, hid)
        fr = (0.3, 0.5, 0.7) if tag == "low" else (0.35, 0.65)
        for f in fr:
            xc = x0 + f * L
            box(f"{tag} mid cross", "FRAME", xc - 10, xc + 10, -ry + 10, ry - 10, za, zb, hid)
    for xa in (x0 + 20, x1 - 40):
        for s in (1, -1):
            box("post", "FRAME", xa, xa + 20, s * ry - 10, s * ry + 10, zl + 20, zu, True)
    # tray + lips
    box("tray", "CARGO", x0, x1, -W / 2, W / 2, zu + 20, tray_top)
    lip = tray_top + P["tray_lip"]
    box("lip side", "CARGO", x0, x1, W / 2 - 3, W / 2, tray_top, lip)
    box("lip side", "CARGO", x0, x1, -W / 2, -W / 2 + 3, tray_top, lip)
    box("lip rear", "CARGO", x0, x0 + 3, -W / 2, W / 2, tray_top, lip)
    box("lip front", "CARGO", x1 - 3, x1, -W / 2, W / 2, tray_top, lip)
    # front mast + lidar + camera
    box("mast", "FRAME", x1 - 20, x1, -10, 10, tray_top, lidar_z0)
    box("OAK-D Lite", "SENSOR", x1, x1 + 17.5, -45.5, 45.5, P["cam_Z"] - 14, P["cam_Z"] + 14)
    # rear handle
    for s in (1, -1):
        box("handle post", "FRAME", x0, x0 + 20, s * ry - 10, s * ry + 10, tray_top, P["handle_Z"] - 20)
    box("handle bar", "FRAME", x0, x0 + 20, -ry - 10, ry + 10, P["handle_Z"] - 20, P["handle_Z"])
    # drive wheels (as boxes for top/front; circles for side)
    for s in (1, -1):
        box("drive wheel", "WHEEL", -r_w, r_w, s * (W / 2 - P["wheel_Wd"] / 2) - P["wheel_Wd"] / 2,
            s * (W / 2 - P["wheel_Wd"] / 2) + P["wheel_Wd"] / 2, 0, P["wheel_D"])
        inner = s * (ry - 10)  # inner face of the rail
        box("motor clamp", "FRAME", -30, 30, min(inner, inner - s * 40), max(inner, inner - s * 40),
            r_w - 30, r_w + 30, True)
    # casters
    if layout == "A":
        cpos = [(x1 - 50, 200), (x1 - 50, -200)]
    else:
        cpos = [(sx * 210, sy * 200) for sx in (1, -1) for sy in (1, -1)]
    cr = P["caster_wheel_D"] / 2
    for cx, cy in cpos:
        box("caster plate", "CASTER", cx - 50, cx + 50, cy - 50, cy + 50, zl - 4, zl)
        box("caster wheel", "CASTER", cx - cr, cx + cr, cy - 16, cy + 16, 0, 2 * cr)
        box("caster fork", "SPRING" if layout == "B" else "CASTER", cx - 8, cx + 8, cy - 20, cy + 20, 2 * cr - 10, zl - 4)
    # electronics on lower deck
    z = zl + 20
    if layout == "A":
        elec = [("BATTERY", -80, 100, -65, 65, 170), ("ZLAC8015D", 120, 280, -50, 50, 45),
                ("N100", 285, 400, -55, 55, 45), ("DC-DC", 290, 380, 60, 120, 40), ("ESP32+RELAY", 290, 370, -125, -65, 30)]
    else:
        elec = [("BATTERY", -245, -65, -65, 65, 170), ("ZLAC8015D", -50, 110, -50, 50, 45),
                ("N100", 125, 240, -55, 55, 45), ("DC-DC", 130, 220, 65, 125, 40), ("ESP32+RELAY", 130, 210, -125, -65, 30)]
    for n, xa, xb, ya, yb, h in elec:
        box(n, "ELEC", xa, xb, ya, yb, z, z + h, True)

    cyl_z = [("LiDAR", "SENSOR", (x1 - 10, 0), 20, lidar_z0, lidar_z1),
             ("E-STOP", "ESTOP", (x0 + 10, 100), 20, P["handle_Z"], P["handle_Z"] + 30)]
    env = (x0 + 20, x1 - 20, -W / 2 + 3, W / 2 - 3, tray_top, P["cargo_max_Z"])
    return dict(x0=x0, x1=x1, boxes=B, cyl_z=cyl_z, casters=cpos, env=env, tray_top=tray_top,
                lidar=(x1 - 10, 0, P["lidar_Z"]))


def checks(m):
    pts = []
    for (_, _, xa, xb, ya, yb, *_r) in m["boxes"]:
        pts += [(xa, ya), (xa, yb), (xb, ya), (xb, yb)]
    sweep = max(math.hypot(x, y) for x, y in pts)
    for cx, cy in m["casters"]:
        sweep = max(sweep, math.hypot(cx, cy) + P["caster_swivel_R"])
    for _, _, (cx, cy), r, *_ in m["cyl_z"]:
        sweep = max(sweep, math.hypot(cx, cy) + r)
    blockers = [b[0] for b in m["boxes"] if b[6] < P["lidar_Z"] < b[7]]
    lx, ly, lz = m["lidar"]
    env = m["env"]
    return dict(sweep=sweep, suggest=math.ceil((sweep + 50) / 10) / 100, aisle=2 * sweep,
                blockers=blockers, tf=(lx, ly, lz), env=(env[1] - env[0], env[3] - env[2], env[5] - env[4]))


def draw(layout, outdir):
    m = build(layout)
    c = checks(m)
    s = Sheet(layout)
    x0, x1 = m["x0"], m["x1"]
    OT = (0, -1100)      # top view offset (x, y)
    OF = (x1 + 900, 0)   # front view offset (horizontal = +Y)

    # ---- side view (X right, Z up), seen from robot's right side
    s.line((x0 - 150, 0), (x1 + 150, 0), "GROUND")
    for (n, lay, xa, xb, ya, yb, za, zb, hid) in m["boxes"]:
        if n in ("drive wheel", "caster wheel"):
            continue
        s.rect(xa, za, xb, zb, lay)
    s.circle((0, P["wheel_D"] / 2), P["wheel_D"] / 2, "WHEEL")
    s.circle((0, P["wheel_D"] / 2), 30, "WHEEL")
    for cx, _ in m["casters"]:
        s.circle((cx, P["caster_wheel_D"] / 2), P["caster_wheel_D"] / 2, "CASTER")
    for (n, lay, (cx, cy), r, za, zb) in m["cyl_z"]:
        s.rect(cx - r, za, cx + r, zb, lay)
    s.line((x0 - 150, P["lidar_Z"]), (x1 + 150, P["lidar_Z"]), "CHECK", "DASHDOT")
    s.text("LIDAR SCAN PLANE Z=750", (x0 - 140, P["lidar_Z"] + 8), 12, "CHECK")
    e = m["env"]
    s.rect(e[0], e[4], e[1], e[5], "CARGO", dashed=True)
    s.text(f"CARGO ENVELOPE {c['env'][0]:.0f}x{c['env'][1]:.0f}x{c['env'][2]:.0f}  max 30 kg",
           ((e[0] + e[1]) / 2, (e[4] + e[5]) / 2), 13, "CARGO", TextEntityAlignment.MIDDLE_CENTER)
    s.line((0, -30), (0, 820), "AXIS", "CENTER")
    s.text("ROTATION CENTRE X=0", (6, 800), 11, "AXIS")
    s.text("FRONT ->", (x1 + 40, 30), 14)
    s.dim((x0, 0), (x1, 0), (0, -70))
    s.dim((x0, 0), (0, 0), (0, -40))
    for zv, lab, xb in ((m["tray_top"], "tray", x1 + 70), (P["cam_Z"], "cam", x1 + 110),
                        (P["handle_Z"], "handle", x0 - 60), (P["lidar_Z"], "lidar", x1 + 150)):
        s.dim((xb, 0), (xb, zv), (xb, 0), angle=90)
    s.text("RIGHT SIDE VIEW", (x0, -130), 20)

    # ---- top view (X right, Y up)
    ox, oy = OT
    for (n, lay, xa, xb, ya, yb, za, zb, hid) in m["boxes"]:
        if n.startswith("low") or n in ("caster fork",):
            continue
        s.rect(xa + ox, ya + oy, xb + ox, yb + oy, lay, dashed=hid)
    for (n, lay, (cx, cy), r, za, zb) in m["cyl_z"]:
        s.circle((cx + ox, cy + oy), r, lay)
    for cx, cy in m["casters"]:
        s.circle((cx + ox, cy + oy), P["caster_swivel_R"], "CASTER", dashed=True)
    s.circle((ox, oy), P["spin_R_code"], "CHECK", dashed=True)
    s.circle((ox, oy), c["sweep"], "CHECK")
    s.line((ox - 20, oy), (ox + 20, oy), "AXIS"); s.line((ox, oy - 20), (ox, oy + 20), "AXIS")
    s.text(f"SPIN SWEEP R={c['sweep']:.0f} (solid)   CODE spin_clear_radius 400 (dashed)",
           (ox - 520, oy - 560), 13, "CHECK")
    s.dim((x0 + ox, oy - P["body_W"] / 2), (x1 + ox, oy - P["body_W"] / 2), (ox, oy - 320))
    s.dim((x1 + ox, oy - P["body_W"] / 2), (x1 + ox, oy + P["body_W"] / 2), (x1 + ox + 120, oy), angle=90)
    s.text("TOP VIEW (lower deck parts dashed)", (x0 + ox, oy - 620), 20)

    # ---- front view (horizontal = +Y, viewer facing robot)
    ox, oy = OF
    s.line((ox - 520, 0), (ox + 520, 0), "GROUND")
    for (n, lay, xa, xb, ya, yb, za, zb, hid) in m["boxes"]:
        if n.startswith(("low cross rear", "up cross rear", "lip rear")):
            continue
        s.rect(ya + ox, za, yb + ox, zb, lay)
    for (n, lay, (cx, cy), r, za, zb) in m["cyl_z"]:
        s.rect(cy - r + ox, za, cy + r + ox, zb, lay)
    tt = m["tray_top"]
    for sgn in (1, -1):
        s.line((ox + sgn * 150, tt), (ox, 560), "FRAME")
        s.line((ox + sgn * P["aisle_W"] / 2, 0), (ox + sgn * P["aisle_W"] / 2, 300), "CHECK", "DASHED")
    s.line((ox - 520, P["lidar_Z"]), (ox + 520, P["lidar_Z"]), "CHECK", "DASHDOT")
    s.dim((ox - P["body_W"] / 2, 0), (ox + P["body_W"] / 2, 0), (ox, -50))
    s.dim((ox - P["aisle_W"] / 2, 0), (ox + P["aisle_W"] / 2, 0), (ox, -90))
    s.text("AISLE 900", (ox - 440, 310), 12, "CHECK")
    s.text("FRONT VIEW", (ox - 230, -130), 20)

    # ---- notes / title block
    nx, ny = OF[0] - 450, -520
    tx, ty, tz = c["tf"]
    name = {"A": "LAYOUT A - based on advisor robot (drive wheels at rear, 2 rigid casters)",
            "B": "LAYOUT B - centre drive wheels, 4 sprung casters"}[layout]
    lines = [
        "FARM CARGO FOLLOWER ROBOT - FRAME 2D",
        name,
        "units mm   scale 1:1   origin = ground under drive axle centre (ROS REP-103)",
        "date 2026-12-08   frame: aluminium 2020 profile",
        "",
        f"spin sweep radius        {c['sweep']:.0f} mm  (code uses 400)",
        (f"fits inside spin_clear_radius_m 0.40 (margin {400 - c['sweep']:.0f} mm), no code change" if c["sweep"] <= P["spin_R_code"]
         else f"suggest spin_clear_radius_m = {c['suggest']:.2f} (sweep+50) -> code change via Codex review"),
        f"in-place turn needs aisle {c['aisle']:.0f} mm  (narrowest aisle 900)",
        f"parts crossing LiDAR plane: {', '.join(c['blockers']) or 'none (360 deg clear)'}",
        f"TF base_link->laser  x={tx:.0f} y={ty:.0f} z={tz:.0f} mm (z from ground)",
        f"cargo envelope {c['env'][0]:.0f} x {c['env'][1]:.0f} x {c['env'][2]:.0f} mm",
        "NOTE std fruit crate 530x350 does NOT fit between mast and handle",
        "",
        "ASSUMED (verify before cutting):",
    ] + [f" - {a}" for a in ASSUMED]
    for i, t in enumerate(lines):
        s.text(t, (nx, ny - i * 26), 16 if i == 0 else 13)
    s.rect(nx - 15, ny - len(lines) * 26 - 10, nx + 1000, ny + 30, "TEXT")

    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    dxf = out / f"frame_2d_{layout}.dxf"
    s.doc.saveas(dxf)
    for ext in ("png", "pdf"):
        dxfplot.qsave(s.msp, str(out / f"frame_2d_{layout}.{ext}"), bg="#FFFFFF", dpi=220, size_inches=(17, 11))
    return c


if __name__ == "__main__":
    outdir = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent
    for lay in ("A", "B"):
        r = draw(lay, outdir)
        print(lay, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()})
