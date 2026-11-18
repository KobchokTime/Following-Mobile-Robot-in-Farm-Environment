# instrumentation injected after node creation (window W, bag-relative seconds)
import math as _m
W = (586.9, 588.4)
_sf = nodes["sync_fusion"]
_TR = []
def _rel():
    return (CLOCK["ns"] - META["t0"]) * 1e-9 if META.get("t0") else -1
def _g():
    g = _sf.gate
    return f"lcb={round(_m.degrees(_sf.last_camera_bearing),1)} al={None if _sf.assist_last is None else (round((_sf.assist_last[0]*1e9-META["t0"])*1e-9,3), round(_m.degrees(_sf.assist_last[1]),1))} lock={int(g.locked)} gb={'-' if g.bearing is None else round(_m.degrees(g.bearing),1)} gt={'-' if g.t is None else round((g.t*1e9-META['t0'])*1e-9,3)}"
def _boxes():
    return [(round((t*1e9-META['t0'])*1e-9,3), round(_m.degrees(b),1), (round(r,2) if _m.isfinite(r) else 'inf')) for t,b,r in _sf.rejected_camera_boxes]
def _nsyn():
    return len(BUS.out["/synced_target"])
def _wrap(name, fmt):
    orig = getattr(_sf, name)
    def w(*a, **k):
        t = _rel(); before = (_g(), _nsyn(), _sf.last_camera_fix, _sf.camera_lidar_conflict)
        r = orig(*a, **k)
        if W[0] <= t <= W[1]:
            _TR.append(f"{t:.3f} {name:<22} {fmt(a, k, r)} | {before[0]} -> {_g()} pub={_nsyn()-before[1]} fixchg={int(before[2]!=_sf.last_camera_fix)} latch={int(_sf.camera_lidar_conflict)} mem={_boxes()}")
        return r
    setattr(_sf, name, w)
def _fy(a, k, r):
    cx = a[1]
    b = _m.degrees(-(cx - _sf.image_width/2.0)/_sf.image_width*_m.radians(_sf.camera_hfov_deg)) if False else None
    return f"cx={cx}"
_wrap("try_sync_from_yolo", _fy)
_wrap("assist_with_lidar", lambda a,k,r: f"ret={None if r is None else (round(_m.degrees(r[0]),1), round(r[1],2))}")
_wrap("track_with_lidar", lambda a,k,r: f"assisted={None if not a or a[0] is None else (round(_m.degrees(a[0][0]),1), round(a[0][1],2))}")
_orig_c = _sf._rejected_box_conflicts
def _c(now, lidar_bearing, exclude_time=None, lidar_range=None):
    r = _orig_c(now, lidar_bearing, exclude_time=exclude_time, lidar_range=lidar_range)
    t = _rel()
    if W[0] <= t <= W[1]:
        _TR.append(f"{t:.3f}   conflicts(b={_m.degrees(lidar_bearing):.1f}, r={lidar_range}) -> {r if r in (None, False) else (round(_m.degrees(r[0]),1), r[1], round(r[2],3), round(r[3],2), r[4])} mem={_boxes()}")
    return r
_sf._rejected_box_conflicts = _c
_sf.on_track_timer = lambda: _sf.track_with_lidar(_sf.assist_with_lidar())
import atexit
atexit.register(lambda: open(TRACE_OUT, "w", encoding="utf-8").write("\n".join(_TR)))
